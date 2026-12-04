"""
Tests for Item 3.1 — settings.llm_enabled switch and eval_graph evaluation helper.
"""

import pytest

from sentinel.config import Settings
from sentinel.scripts.eval_graph import _classify_miss, evaluate_batch
from sentinel.services import llm as llm_mod


@pytest.mark.asyncio
async def test_llm_enabled_false_short_circuits_ollama_check(monkeypatch: pytest.MonkeyPatch):
    """When settings.llm_enabled is False, check_ollama_alive immediately returns False."""
    llm_mod.reset_ollama_status_cache()
    s = Settings(environment="test", secret_key="test-secret", llm_enabled=False)
    monkeypatch.setattr(llm_mod, "get_settings", lambda: s)

    assert await llm_mod.check_ollama_alive() is False


@pytest.mark.asyncio
async def test_eval_graph_batch_3_heuristic_mode():
    """eval_graph evaluates Batch 3 via production analyze_case without forwarding hints."""
    settings = llm_mod.get_settings()
    prev = settings.llm_enabled
    settings.llm_enabled = False
    try:
        res = await evaluate_batch(3)
    finally:
        settings.llm_enabled = prev

    assert res["batch"] == 3
    assert res["cases_total"] == 100
    assert res["extraction_by_type"]["phone"]["precision"] == 1.0


def test_classify_miss_synthetic_id_spelled_out_literal_examples():
    """Verify synthetic_id_spelled_out matches spaced SYN_* ASR variants and ignores unrelated OTPs."""
    # Literal Batch 6 SYN_CASE_000488 (digits spaced after s y n u p i)
    bkt1, fld1 = _classify_miss(
        "upi",
        "SYN_UPI_06137",
        "syn_upi_06137",
        "",
        "payment s y n u p i 06137 par kijiye aur screenshot isi number number pe bhej dijiye",
        None,
    )
    assert bkt1 == "synthetic_id_spelled_out"
    assert fld1 == "transcript"

    # Literal Batch 6 SYN_CASE_000505 (spelled English digit words after s y n u p i)
    bkt2, fld2 = _classify_miss(
        "upi",
        "SYN_UPI_06154",
        "syn_upi_06154",
        "",
        "भुगतान s y n u p i zero six one five four पर कीजिए",
        None,
    )
    assert bkt2 == "synthetic_id_spelled_out"
    assert fld2 == "transcript"

    # Literal Batch 9 SYN_CASE_000799 (space-separated synthetic identifier in complaint_text)
    bkt3, fld3 = _classify_miss(
        "phone",
        "SYN_PHONE_B9D0002",
        "SYN_PHONE_B9D0002",
        "Retained identifier syn phone b9d0002 tha; meaning sequence se aaya.",
        "",
        None,
    )
    assert bkt3 == "synthetic_id_spelled_out"
    assert fld3 == "complaint_text"

    # Literal Batch 6 SYN_CASE_000453 OTP does NOT trigger false present_in_evidence for unmentioned SYN_PHONE_06102
    bkt4, _ = _classify_miss(
        "phone",
        "SYN_PHONE_06102",
        "SYN_PHONE_06102",
        "",
        "जो ओटीपी ओटीपी one seven five eight three eight आया है वह बताइए, सत्यापन के लिए आवश्यक है।",
        None,
    )
    assert bkt4 == "not_in_evidence"
