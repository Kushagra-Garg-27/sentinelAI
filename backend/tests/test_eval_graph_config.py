"""
Tests for Item 3.1 — settings.llm_enabled switch and eval_graph evaluation helper.
"""

import pytest

from sentinel.config import Settings
from sentinel.scripts.eval_graph import evaluate_batch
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
