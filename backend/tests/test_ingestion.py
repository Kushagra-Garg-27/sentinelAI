"""
Case Ingestion and Management API tests.
"""

import io
import json

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_submit_case_with_text_and_transaction(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test submitting a case with complaint text and transaction JSON."""
    tx_data = {
        "amount": 150000,
        "upi_id": "suspect@paytm",
        "beneficiary_account": "987654321000",
        "bank": "HDFC",
    }
    response = await client.post(
        "/cases",
        headers=auth_headers,
        data={
            "complaint_text": "Victim received call claiming to be Mumbai Police regarding drug courier. Threatened with immediate digital arrest.",
            "transaction_data": json.dumps(tx_data),
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "submitted"
    assert "Mumbai Police" in data["complaint_text"]
    assert data["transaction_data"]["amount"] == 150000
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_submit_case_no_evidence_fails(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test submitting a case without any evidence fails with 400."""
    response = await client.post("/cases", headers=auth_headers, data={})
    assert response.status_code == 400
    assert "At least one evidence item" in response.json()["detail"]


@pytest.mark.asyncio
async def test_submit_case_with_audio_file(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test submitting a case with an audio file."""
    dummy_audio = io.BytesIO(b"FAKE_AUDIO_SAMPLE_BYTES_FOR_TESTING")
    response = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Audio recording from suspect call."},
        files={"audio_file": ("recording.mp3", dummy_audio, "audio/mpeg")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "submitted"
    assert data["audio_file_ref"] is not None
    assert "recording.mp3" in data["audio_file_ref"] or ".mp3" in data["audio_file_ref"]


@pytest.mark.asyncio
async def test_submit_case_invalid_audio_format_fails(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test submitting an invalid audio extension fails with 400."""
    dummy_file = io.BytesIO(b"NOT_AN_AUDIO")
    response = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Call evidence"},
        files={"audio_file": ("malicious.exe", dummy_file, "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "Unsupported audio format" in response.json()["detail"]


@pytest.mark.asyncio
async def test_list_and_get_case(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test listing cases and fetching details of a specific case."""
    # 1. Create a case
    create_res = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Test complaint for list and detail verification."},
    )
    assert create_res.status_code == 201
    created_case = create_res.json()
    case_id = created_case["id"]

    # 2. List cases
    list_res = await client.get("/cases", headers=auth_headers)
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] >= 1
    assert any(c["id"] == case_id for c in list_data["cases"])

    # 3. Get single case
    get_res = await client.get(f"/cases/{case_id}", headers=auth_headers)
    assert get_res.status_code == 200
    detail_data = get_res.json()
    assert detail_data["id"] == case_id
    assert "Test complaint" in detail_data["complaint_text"]


@pytest.mark.asyncio
async def test_case_decision_confirm_and_reject(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test analyst decision endpoint confirming a case."""
    # 1. Create a case
    create_res = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Case to be confirmed by analyst."},
    )
    case_id = create_res.json()["id"]

    # 2. Confirm case
    decision_res = await client.post(
        f"/cases/{case_id}/decision",
        headers=auth_headers,
        json={"action": "confirm"},
    )
    assert decision_res.status_code == 200
    assert decision_res.json()["status"] == "confirmed"

    # 3. Attempt to modify already confirmed case should return 409 Conflict
    second_decision = await client.post(
        f"/cases/{case_id}/decision",
        headers=auth_headers,
        json={"action": "reject"},
    )
    assert second_decision.status_code == 409
    assert second_decision.json()["detail"]["existing_outcome"] == "confirmed"
