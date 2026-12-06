"""Tests for authenticated case evidence attachment serving."""

import uuid
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.config import get_settings
from sentinel.models.case import Case


@pytest.mark.asyncio
async def test_evidence_download_requires_auth(client: AsyncClient):
    cid = uuid.uuid4()
    resp = await client.get(f"/cases/{cid}/evidence/audio")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_evidence_download_audio_and_screenshot_success(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))

    cid = uuid.uuid4()
    audio_path = tmp_path / f"{cid}_audio.wav"
    img_path = tmp_path / f"{cid}_screenshot.png"
    audio_path.write_bytes(b"RIFF0000WAVEfmt ")
    img_path.write_bytes(b"\x89PNG\r\n\x1a\n")

    case = Case(
        id=cid,
        status="submitted",
        complaint_text="Evidence attachment test case",
        audio_file_ref=str(audio_path),
        screenshot_file_ref=str(img_path),
    )
    db_session.add(case)
    await db_session.commit()

    resp_audio = await client.get(f"/cases/{cid}/evidence/audio", headers=auth_headers)
    assert resp_audio.status_code == 200
    assert resp_audio.content == b"RIFF0000WAVEfmt "

    resp_img = await client.get(f"/cases/{cid}/evidence/screenshot", headers=auth_headers)
    assert resp_img.status_code == 200
    assert resp_img.content == b"\x89PNG\r\n\x1a\n"

    resp_bad = await client.get(f"/cases/{cid}/evidence/other", headers=auth_headers)
    assert resp_bad.status_code == 404


@pytest.mark.asyncio
async def test_evidence_download_blocks_outside_upload_dir(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "secret.wav"
    outside.write_bytes(b"SECRET")

    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", str(upload_dir))

    cid = uuid.uuid4()
    case = Case(
        id=cid,
        status="submitted",
        complaint_text="Outside path test",
        audio_file_ref=str(outside),
    )
    db_session.add(case)
    await db_session.commit()

    resp = await client.get(f"/cases/{cid}/evidence/audio", headers=auth_headers)
    assert resp.status_code == 403
