"""
Voice Intelligence module automated tests.
"""

import pytest

from sentinel.agents.voice_intelligence.signal_detector import detect_voice_signals
from sentinel.agents.voice_intelligence.transcriber import transcribe_audio


@pytest.mark.asyncio
async def test_detect_authority_impersonation_signal():
    """Test detecting authority impersonation indicators with exact excerpt quotes."""
    text = (
        "I am DCP Ramesh Shinde from Crime Branch Mumbai Police. "
        "An official arrest warrant has been issued against your Aadhaar card."
    )
    signals = await detect_voice_signals(text)
    assert len(signals) >= 1
    auth_signal = next((s for s in signals if s["type"] == "authority_impersonation"), None)
    assert auth_signal is not None
    assert auth_signal["confidence"] > 0.5
    assert len(auth_signal["excerpt"]) > 0
    assert "DCP" in auth_signal["excerpt"] or "Police" in auth_signal["excerpt"] or "Crime Branch" in auth_signal["excerpt"]


@pytest.mark.asyncio
async def test_detect_urgency_and_fear_signal():
    """Test detecting urgency and fear coercion language."""
    text = (
        "You are in digital arrest. Do not disconnect this Skype video call and do not tell anyone. "
        "Transfer ₹1,00,000 immediately to the clearance account within 1 hour or police will reach your house."
    )
    signals = await detect_voice_signals(text)
    assert len(signals) >= 1
    urgency_signal = next((s for s in signals if s["type"] == "urgency_fear"), None)
    assert urgency_signal is not None
    assert urgency_signal["confidence"] > 0.5
    assert len(urgency_signal["excerpt"]) > 0


@pytest.mark.asyncio
async def test_detect_both_signals_combined():
    """Test combined speech containing both authority impersonation and urgency/fear."""
    text = (
        "This is CBI Inspector Verma. We have seized 16 contraband passports under your name. "
        "Keep the call active immediately, this is a confidential national security investigation."
    )
    signals = await detect_voice_signals(text)
    types = [s["type"] for s in signals]
    assert "authority_impersonation" in types
    assert "urgency_fear" in types


@pytest.mark.asyncio
async def test_benign_text_no_signals():
    """Test that ordinary non-fraud statement produces no false positive signals."""
    text = "Hello, I called to inquire about opening a fixed deposit account with your bank branch."
    signals = await detect_voice_signals(text)
    assert len(signals) == 0


@pytest.mark.asyncio
async def test_transcribe_audio_missing_file():
    """Test transcribing non-existent audio file returns None."""
    result = await transcribe_audio("non_existent_audio_path.mp3")
    assert result is None
