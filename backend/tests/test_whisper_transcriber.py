"""
Tests for Item 5.2 — faster-whisper ASR rewrite, lazy singleton, failure detail,
no placeholder text, and conditional cached-model TTS end-to-end verification.
"""

import builtins
import io
import sys
import types
import uuid
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.voice_intelligence import analyze_voice_with_meta
from sentinel.agents.voice_intelligence import transcriber as transcriber_mod
from sentinel.config import get_settings
from sentinel.models.case import Case
from sentinel.services.analysis_service import analyze_case


def _find_cached_whisper_size() -> str | None:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    for size in ("tiny", "base", "small"):
        try:
            WhisperModel(size, device="cpu", compute_type="int8", local_files_only=True)
        except Exception as exc:  # noqa: BLE001 - HF cache probe
            _ = type(exc).__name__
        else:
            return size
    return None


@pytest.mark.asyncio
async def test_faster_whisper_success_joins_segments_and_caches_singleton(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Fake faster_whisper.WhisperModel is constructed with settings and joins returned segments."""
    transcriber_mod.reset_whisper_model()
    init_calls: list[tuple[tuple, dict]] = []
    transcribe_calls: list[tuple[str, str | None]] = []

    class FakeWhisperModel:
        def __init__(self, *args, **kwargs):
            init_calls.append((args, kwargs))

        def transcribe(self, path: str, language=None):
            transcribe_calls.append((path, language))
            segs = iter([
                SimpleNamespace(text="  This is Inspector Deshmukh  "),
                SimpleNamespace(text=""),
                SimpleNamespace(text="transfer immediately via UPI. "),
            ])
            return segs, SimpleNamespace(language="en")

    fake_mod = types.ModuleType("faster_whisper")
    fake_mod.WhisperModel = FakeWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)

    settings = get_settings()
    monkeypatch.setattr(settings, "whisper_model_size", "small")
    monkeypatch.setattr(settings, "whisper_device", "cpu")
    monkeypatch.setattr(settings, "whisper_compute_type", "int8")
    monkeypatch.setattr(settings, "whisper_local_files_only", True)
    monkeypatch.setattr(settings, "whisper_language", None)

    audio1 = tmp_path / "c1.wav"
    audio2 = tmp_path / "c2.wav"
    audio1.write_bytes(b"RIFF0000WAVEfmt ")
    audio2.write_bytes(b"RIFF0000WAVEfmt ")

    try:
        t1, r1 = await transcriber_mod.transcribe_audio_with_status(audio1)
        t2, r2 = await transcriber_mod.transcribe_audio_with_status(audio2)

        assert r1 is None and r2 is None
        assert t1 == "This is Inspector Deshmukh transfer immediately via UPI."
        assert t2 == t1
        assert len(init_calls) == 1
        assert init_calls[0][0] == ("small",)
        assert init_calls[0][1] == {
            "device": "cpu",
            "compute_type": "int8",
            "local_files_only": True,
        }
        assert transcribe_calls == [(str(audio1), None), (str(audio2), None)]
    finally:
        transcriber_mod.reset_whisper_model()


@pytest.mark.asyncio
async def test_faster_whisper_load_failure_marks_failed_with_exception_detail(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Load failure -> transcript None, voice module failed, reason asr_unavailable + detail class."""
    transcriber_mod.reset_whisper_model()

    class BrokenWhisperModel:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("weights corrupted")

    fake_mod = types.ModuleType("faster_whisper")
    fake_mod.WhisperModel = BrokenWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)

    audio_file = tmp_path / "broken.wav"
    audio_file.write_bytes(b"RIFF0000WAVEfmt ")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        audio_file_ref=str(audio_file),
        complaint_text="Victim received scam threat.",
    )
    db_session.add(case)
    await db_session.commit()

    try:
        analyzed = await analyze_case(case.id, db_session)
        assert analyzed.transcript is None
        meta = analyzed.pipeline_metadata
        assert meta["partial_analysis"] is True
        voice_mod = meta["modules"]["voice_intelligence"]
        assert voice_mod["status"] == "failed"
        assert voice_mod["reason"] == "asr_unavailable"
        assert voice_mod["detail"] == "RuntimeError"
    finally:
        transcriber_mod.reset_whisper_model()


@pytest.mark.asyncio
async def test_faster_whisper_import_error_stores_no_placeholder_and_records_detail(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """ImportError -> transcript None, voice module failed/asr_unavailable, detail ImportError."""
    transcriber_mod.reset_whisper_model()
    real_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "faster_whisper":
            raise ImportError("No module named 'faster_whisper'")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.delitem(sys.modules, "faster_whisper", raising=False)
    monkeypatch.setattr(builtins, "__import__", fake_import)

    audio_file = tmp_path / "call.wav"
    audio_file.write_bytes(b"RIFF0000WAVEfmt ")
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        audio_file_ref=str(audio_file),
        complaint_text="",
    )

    try:
        transcript, signals, voice_meta = await analyze_voice_with_meta(case)
        assert transcript is None
        assert signals == []
        assert voice_meta["status"] == "failed"
        assert voice_meta["reason"] == "asr_unavailable"
        assert voice_meta["detail"] == "ImportError"
        assert voice_meta["partial_analysis"] is True
    finally:
        transcriber_mod.reset_whisper_model()


@pytest.mark.asyncio
async def test_cached_whisper_tts_audio_upload_end_to_end(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    """End-to-end TTS WAV -> POST /cases -> analyze produces non-empty transcript if cached."""
    cached_size = _find_cached_whisper_size()
    if cached_size is None:
        pytest.skip("No faster-whisper weights (tiny/base/small) cached locally; skipping live ASR test")

    settings = get_settings()
    monkeypatch.setattr(settings, "whisper_model_size", cached_size)
    monkeypatch.setattr(settings, "whisper_local_files_only", True)
    transcriber_mod.reset_whisper_model()

    from sentinel.scripts.benchmark_whisper import _synthesize_wav

    wav_path = tmp_path / "tts_sample.wav"
    _synthesize_wav(
        "CBI officer demanding urgent digital arrest transfer to scammer@ybl",
        wav_path,
    )
    buf = io.BytesIO(wav_path.read_bytes())
    with wave.open(buf, "rb") as wf:
        assert wf.getnframes() > 0

    try:
        res = await client.post(
            "/cases",
            headers=auth_headers,
            data={"complaint_text": "Audio attached"},
            files={"audio_file": ("tts_sample.wav", wav_path.read_bytes(), "audio/wav")},
        )
        assert res.status_code == 201
        cid = res.json()["id"]
        analyzed = await client.post(f"/cases/{cid}/analyze", headers=auth_headers)
        assert analyzed.status_code == 200
        assert (analyzed.json().get("transcript") or "").strip()
    finally:
        transcriber_mod.reset_whisper_model()


def test_transcribe_sync_pyav_metadata_errors_fallback_uses_decoded_ndarray(tmp_path: Path):
    """When faster-whisper hits PyAV 19 metadata_errors TypeError, fallback decodes float32 ndarray."""
    import numpy as np

    wav_path = tmp_path / "tone.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x01" * 1600)

    seen_inputs: list[tuple[type, object, object]] = []

    class PyAVCompatModel:
        def transcribe(self, audio_input, language=None):
            seen_inputs.append((type(audio_input), audio_input, language))
            if isinstance(audio_input, str):
                raise TypeError("open() got an unexpected keyword argument 'metadata_errors'")
            return ([SimpleNamespace(text="Decoded via PyAV fallback")], None)

    out = transcriber_mod._transcribe_sync(PyAVCompatModel(), str(wav_path), None)
    assert out == "Decoded via PyAV fallback"
    assert len(seen_inputs) == 2
    assert seen_inputs[0][0] is str
    assert isinstance(seen_inputs[1][1], np.ndarray)
    assert seen_inputs[1][1].dtype == np.float32
    assert seen_inputs[1][1].ndim == 1
    assert len(seen_inputs[1][1]) == 1600


def test_transcribe_sync_reraises_unrelated_typeerror(tmp_path: Path):
    """Unrelated TypeError (not mentioning metadata_errors) must propagate cleanly."""
    wav_path = tmp_path / "tone.wav"
    wav_path.write_bytes(b"RIFF0000WAVEfmt ")

    class BrokenModel:
        def transcribe(self, audio_input, language=None):
            raise TypeError("unexpected keyword argument 'language'")

    with pytest.raises(TypeError, match="language"):
        transcriber_mod._transcribe_sync(BrokenModel(), str(wav_path), "hi")
