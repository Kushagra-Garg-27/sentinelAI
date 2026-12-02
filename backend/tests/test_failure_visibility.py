"""
Tests for Item 2.2 — Visible LLM/ASR/OCR failure, signal source/model contract,
no Whisper/OCR placeholder strings, and API degraded exposure.
"""

import uuid
from pathlib import Path
from types import SimpleNamespace

import pytesseract
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence import typology as typology_mod
from sentinel.agents.voice_intelligence import signal_detector as detector_mod
from sentinel.agents.voice_intelligence import transcriber as transcriber_mod
from sentinel.models.case import Case
from sentinel.services.analysis_service import analyze_case
from sentinel.services.ocr import extract_text_from_image, extract_text_from_image_with_status


@pytest.mark.asyncio
async def test_whisper_unavailable_leaves_transcript_null_and_marks_partial(
    db_session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """When audio_file_ref is present and Whisper is unavailable, transcript is None and partial_analysis is True."""
    audio_file = tmp_path / "call_sample.wav"
    audio_file.write_bytes(b"RIFF0000WAVEfmt ")

    monkeypatch.setattr(transcriber_mod, "get_whisper_model", lambda: None)

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        audio_file_ref=str(audio_file),
        complaint_text="Victim received threatening call from CBI officer.",
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    assert analyzed.transcript is None
    meta = analyzed.pipeline_metadata
    assert meta["partial_analysis"] is True
    assert meta["degraded"] is True
    assert meta["modules"]["voice_intelligence"]["status"] == "failed"
    assert meta["modules"]["voice_intelligence"]["reason"] == "asr_unavailable"


@pytest.mark.asyncio
async def test_ocr_failure_returns_empty_and_persists_partial_flag(
    client: AsyncClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    """Corrupt or unsupported OCR failure returns empty text, no placeholder string, and surfaces partial_analysis via API."""
    def _raise_tesseract_missing(_img):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr("sentinel.services.ocr.pytesseract.image_to_string", _raise_tesseract_missing)

    # Valid tiny PNG header bytes so PIL opens it before pytesseract fails
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\xf8\xcf"
        b"\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    res = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "See screenshot."},
        files={"screenshot_file": ("shot.png", tiny_png, "image/png")},
    )
    assert res.status_code == 201
    created = res.json()
    assert created["partial_analysis"] is True
    assert created["degraded"] is True
    assert created["pipeline_metadata"]["modules"]["ocr"]["status"] == "failed"
    assert "[OCR" not in (created.get("complaint_text") or "")

    analyze_res = await client.post(f"/cases/{created['id']}/analyze", headers=auth_headers)
    assert analyze_res.status_code == 200
    analyzed = analyze_res.json()
    assert analyzed["degraded"] is True
    assert analyzed["partial_analysis"] is True
    assert analyzed["pipeline_metadata"]["modules"]["ocr"]["status"] == "failed"

    list_res = await client.get("/cases", headers=auth_headers)
    assert list_res.status_code == 200
    listed = next(c for c in list_res.json()["cases"] if c["id"] == created["id"])
    assert listed["degraded"] is True


def test_ocr_missing_and_corrupt_image_specific_errors(tmp_path: Path):
    """OCR helper catches specific errors cleanly without placeholder strings."""
    missing = tmp_path / "missing.png"
    assert extract_text_from_image(missing) == ""
    text, status_meta = extract_text_from_image_with_status(missing)
    assert text == ""
    assert status_meta["status"] == "failed"
    assert status_meta["reason"] == "screenshot_not_found"

    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not-a-valid-png")
    text_c, status_c = extract_text_from_image_with_status(corrupt)
    assert text_c == ""
    assert status_c["status"] == "failed"
    assert status_c["reason"].startswith("ocr_failed:")


@pytest.mark.asyncio
async def test_signal_source_and_explanation_source_in_offline_fallback(db_session: AsyncSession):
    """Offline fallback marks heuristic/deterministic signal sources and degraded metadata."""
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="CBI Inspector threatened digital arrest on Skype call, pay mule@okaxis immediately.",
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    assert analyzed.signals
    for sig in analyzed.signals:
        assert sig["source"] in {"llm", "heuristic_fallback", "deterministic"}
        assert "model" in sig
        if sig["type"] in {"authority_impersonation", "urgency_fear", "typology"}:
            assert sig["source"] == "heuristic_fallback"
            assert sig["model"] is None
        else:
            assert sig["source"] == "deterministic"
            assert sig["model"] is None

    meta = analyzed.pipeline_metadata
    assert meta["degraded"] is True
    assert meta["partial_analysis"] is False
    assert meta["explanation_source"] == "deterministic_template"
    assert meta["modules"]["fraud_intelligence"]["status"] == "degraded"
    assert meta["modules"]["threat_fusion"]["status"] == "degraded"


@pytest.mark.asyncio
async def test_llm_signal_uses_configured_model_not_hardcoded(monkeypatch: pytest.MonkeyPatch):
    """LLM-derived signals carry source='llm' and model=settings.llm_model_name dynamically."""
    custom_settings = SimpleNamespace(llm_model_name="custom-sentinel-qwen:14b")
    monkeypatch.setattr(detector_mod, "get_settings", lambda: custom_settings)
    monkeypatch.setattr(typology_mod, "get_settings", lambda: custom_settings)

    async def _fake_voice_completion(**_kwargs):
        return {
            "signals": [
                {
                    "type": "authority_impersonation",
                    "confidence": 0.91,
                    "excerpt": "I am from CBI cyber branch",
                }
            ]
        }

    async def _fake_typo_completion(**_kwargs):
        return {
            "typology_label": "digital_arrest",
            "confidence": 0.93,
            "rationale": "Caller impersonated CBI officers.",
        }

    monkeypatch.setattr(detector_mod, "generate_completion", _fake_voice_completion)
    monkeypatch.setattr(typology_mod, "generate_completion", _fake_typo_completion)

    voice_sigs, source_mode = await detector_mod.detect_voice_signals_with_source(
        "I am from CBI cyber branch."
    )
    assert source_mode == "llm"
    auth_sig = next(s for s in voice_sigs if s["type"] == "authority_impersonation")
    assert auth_sig["source"] == "llm"
    assert auth_sig["model"] == "custom-sentinel-qwen:14b"

    typo_res = await typology_mod.classify_typology("Caller impersonated CBI officers.")
    assert typo_res["source"] == "llm"
    assert typo_res["model"] == "custom-sentinel-qwen:14b"
