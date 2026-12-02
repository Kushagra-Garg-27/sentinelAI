"""
Headless Playwright UI conformance check for Item 3.3.

Verifies checks a, b, c, d, f, g, h, ArchitecturePage dynamic LLM model,
and zero browser console/page errors against the built Vite bundle (`vite preview`).

Usage:
    py -3.12 frontend/e2e/verify_modal_conformance.py
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

FRONTEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = FRONTEND_DIR.parent
BACKEND_DIR = REPO_DIR / "backend"
BACKEND_PYTHON = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
CASE_ID = "11111111-2222-3333-4444-555555555555"

MOCK_CASE = {
    "id": CASE_ID,
    "status": "submitted",
    "submitted_at": "2026-12-02T07:00:00Z",
    "complaint_text": "Caller from +91 9810011223 posed as CBI and demanded ₹1,00,000 to syndicate.mule@ybl.",
    "transcript": None,
    "transaction_data": {"upi_id": "syndicate.mule@ybl", "beneficiary_account": "987654321012", "amount": 100000},
    "signals": [
        {
            "type": "authority_impersonation",
            "confidence": 0.9,
            "excerpt": "posed as CBI",
            "source": "heuristic_fallback",
            "model": None,
            "metadata": {"matched_terms": ["cbi"]},
        },
        {
            "type": "typology",
            "confidence": 0.94,
            "excerpt": "Classified as 'digital_arrest'",
            "source": "heuristic_fallback",
            "model": None,
            "metadata": {"typology_label": "digital_arrest"},
        },
    ],
    "risk_score": 88,
    "priority_tier": "HIGH",
    "explanation": "### Executive Summary\n**Critical Threat Detected (Risk Score: 88/100 — Priority: HIGH)** citing CBI impersonation and syndicate.mule@ybl.",
    "pipeline_metadata": {
        "orchestrator": "LangGraph StateGraph v1.2",
        "degraded": True,
        "partial_analysis": False,
        "explanation_source": "deterministic_template",
    },
    "degraded": True,
    "partial_analysis": False,
    "cluster_id": None,
    "entities": [
        {"id": "e1", "type": "phone", "value": "9810011223", "on_watchlist": False},
        {"id": "e2", "type": "upi", "value": "syndicate.mule@ybl", "on_watchlist": False},
        {"id": "e3", "type": "bank_account", "value": "987654321012", "on_watchlist": False},
    ],
    "actions": [],
}


def _wait_for_preview(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Preview server did not start at {url} within {timeout}s")


def run_verification() -> None:
    preview_proc = subprocess.Popen(
        ["npm", "run", "preview", "--", "--port", "4173", "--strictPort"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=True,
    )
    console_errors: list[str] = []
    page_errors: list[str] = []
    case_state = json.loads(json.dumps(MOCK_CASE))
    decision_calls = 0

    try:
        base_url = "http://localhost:4173"
        _wait_for_preview(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            health_override = None

            def handle_api(route):
                nonlocal decision_calls, health_override
                req = route.request
                path = req.url.split("http://localhost:8000", 1)[-1].split("?")[0]
                if path == "/health/ready":
                    llm_payload = health_override or {
                        "status": "offline_heuristic_fallback",
                        "model": "qwen2.5:3b",
                        "reachable": False,
                        "model_available": False,
                        "reason": "llm_offline",
                    }
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps({
                            "status": "degraded",
                            "app": "SentinelAI",
                            "version": "0.1.0",
                            "components": {
                                "database": {"status": "up", "dialect": "postgresql"},
                                "llm": llm_payload,
                                "storage": {"status": "up", "path": "/app/uploads"},
                            },
                        }),
                    )
                elif path == "/auth/me":
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps({"id": "analyst-1", "name": "Arjun Rao", "email": "arjun@sentinel.local", "role": "analyst"}),
                    )
                elif path == "/cases" and req.method == "GET":
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps({"total": 1, "cases": [case_state]}),
                    )
                elif path == f"/cases/{CASE_ID}" and req.method == "GET":
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps(case_state),
                    )
                elif path == f"/cases/{CASE_ID}/graph":
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps({
                            "case_id": CASE_ID,
                            "cluster_id": None,
                            "cluster_size": 1,
                            "nodes": [
                                {"id": CASE_ID, "type": "case", "label": f"Case #{CASE_ID[:8]}", "is_current": True},
                                {"id": "entity_e1", "type": "entity", "entity_type": "phone", "value": "9810011223", "label": "PHONE: 9810011223", "on_watchlist": False},
                            ],
                            "edges": [{"source": CASE_ID, "target": "entity_e1", "relation": "references"}],
                        }),
                    )
                elif path == f"/cases/{CASE_ID}/provenance":
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body=json.dumps({
                            "final_risk_score": 88,
                            "priority_tier": "HIGH",
                            "score_waterfall": [
                                {"step": "Voice Authority Impersonation", "delta": 30, "total": 30},
                                {"step": "Typology: Digital Arrest", "delta": 58, "total": 88},
                            ],
                        }),
                    )
                elif path == f"/cases/{CASE_ID}/decision" and req.method == "POST":
                    decision_calls += 1
                    if decision_calls == 1:
                        route.fulfill(
                            status=500,
                            content_type="application/json",
                            body=json.dumps({"detail": "Simulated watchlist write failure"}),
                        )
                    else:
                        case_state["status"] = "confirmed"
                        case_state["actions"] = [
                            {"id": "act-1", "action": "confirm", "created_at": "2026-12-02T07:05:00Z", "analyst_name": "Arjun Rao", "analyst_role": "analyst"}
                        ]
                        route.fulfill(
                            status=200,
                            content_type="application/json",
                            body=json.dumps(case_state),
                        )
                else:
                    route.fulfill(status=200, content_type="application/json", body="{}")

            page.route("http://localhost:8000/**", handle_api)

            # Seed auth session before loading /queue
            page.goto(f"{base_url}/login")
            page.evaluate("""() => {
                localStorage.setItem('sentinel_token', 'e2e-mock-token');
                localStorage.setItem('sentinel_user', JSON.stringify({id: 'analyst-1', name: 'Arjun Rao', email: 'arjun@sentinel.local', role: 'analyst'}));
            }""")

            page.goto(f"{base_url}/queue")
            page.wait_for_selector(".queue-row")

            # PRD §12: Tier badge must display both text label and visual color
            tier_badge = page.locator(".queue-row .badge-tier.tier-high")
            assert tier_badge.count() == 1
            assert "HIGH" in tier_badge.inner_text()
            badge_styles = tier_badge.evaluate(
                "el => { const s = getComputedStyle(el); return { color: s.color, bg: s.backgroundColor }; }"
            )
            assert badge_styles["bg"] != "rgba(0, 0, 0, 0)" and badge_styles["color"] != "rgb(0, 0, 0)", (
                f"Tier badge missing non-default color styling: {badge_styles}"
            )

            # Open modal
            page.click(".queue-row .btn-outline")
            page.wait_for_selector(".modal-dialog-large")

            modal = page.locator(".modal-dialog-large")
            modal_text = modal.inner_text()

            # Check a & b: explanation on same screen as risk score and tier (color class + text label)
            tier_pill = modal.locator(".threat-score-high")
            assert tier_pill.count() == 1
            tier_text = tier_pill.inner_text()
            assert "88" in tier_text and "/100" in tier_text and "HIGH" in tier_text, f"Missing score/tier: {tier_text}"
            assert "Critical Threat Detected" in modal_text, "Missing Threat Fusion explanation in modal"
            assert "syndicate.mule@ybl" in modal_text, "Missing explanation citation"

            # Check c (pending review)
            assert "AI assessment — pending review" in modal_text

            # Check h: degraded badge
            assert "Degraded: heuristic fallback" in modal_text
            assert "Degraded: heuristic fallback" in page.locator(".queue-row").inner_text()

            # Check g: Score breakdown collapsed by default, opens and shows waterfall
            toggle = modal.locator(".score-breakdown-toggle")
            assert toggle.get_attribute("aria-expanded") == "false"
            assert modal.locator(".score-breakdown-panel").count() == 0
            toggle.click()
            assert toggle.get_attribute("aria-expanded") == "true"
            modal.locator(".score-waterfall-row").first.wait_for()
            assert "Voice Authority Impersonation" in modal.locator(".score-breakdown-panel").inner_text()

            # Check Graph tab opens cleanly and has zero console errors so far
            modal.get_by_role("button", name="Syndicate Entity Graph").click()
            modal.locator(".entity-graph-panel").wait_for()
            assert not console_errors, f"Console errors during normal flow: {console_errors}"
            assert not page_errors, f"Page errors during normal flow: {page_errors}"

            # Check Architecture page dynamic model + Normalized exact match
            page.goto(f"{base_url}/architecture")
            page.wait_for_selector(".architecture-page")
            arch_text = page.locator(".architecture-page").inner_text()
            assert "qwen2.5:3b" in arch_text
            assert "Normalized exact match" in arch_text
            assert "Qwen3-8B" not in arch_text
            assert "Fuzzy Match" not in arch_text
            assert not console_errors, f"Console errors after architecture page: {console_errors}"

            # Check d: Confirm requires 1 click + confirmation step; simulated error shows Retry; Retry succeeds -> Check c confirmed
            page.goto(f"{base_url}/queue")
            page.wait_for_selector(".queue-row")
            page.click(".queue-row .btn-outline")
            page.wait_for_selector(".modal-dialog-large")
            modal = page.locator(".modal-dialog-large")
            modal.get_by_role("button", name="Confirm Fraud").click()
            assert decision_calls == 0, "Confirm clicked once must NOT fire request before confirmation step"
            modal.locator(".modal-decision-confirm-bar").wait_for()
            modal.get_by_role("button", name="Yes, Confirm Fraud").click()
            modal.locator(".modal-decision-error-bar").wait_for()
            assert "Simulated watchlist write failure" in modal.locator(".modal-decision-error-bar").inner_text()
            modal.locator(".modal-decision-error-bar").get_by_role("button", name="Retry").click()
            page.wait_for_timeout(300)
            assert "Analyst confirmed by Arjun Rao" in modal.inner_text()

            # Item 5.5: Verify Sidebar shows "model not pulled" when Ollama is reachable without configured model tag
            health_override = {
                "status": "offline_heuristic_fallback",
                "model": "qwen2.5:3b",
                "reachable": True,
                "model_available": False,
                "reason": "model_not_pulled",
            }
            page.goto(f"{base_url}/queue")
            page.wait_for_selector(".sidebar-footer-card")
            sidebar_text = page.locator(".sidebar-footer-card").inner_text()
            assert "model not pulled" in sidebar_text.lower(), f"Expected 'model not pulled' in sidebar: {sidebar_text}"

            # Item 4.4: Live end-to-end /intake submit with llm_enabled=false -> processing indicator appears & clears
            page.unroute("http://localhost:8000/**", handle_api)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
                tmp_path = Path(tmpdir)
                db_url = f"sqlite+aiosqlite:///{(tmp_path / 'e2e_intake.db').as_posix()}"
                uploads_dir = tmp_path / "uploads"
                uploads_dir.mkdir(parents=True, exist_ok=True)
                backend_env = {
                    **os.environ,
                    "ENV": "dev",
                    "DATABASE_URL": db_url,
                    "LLM_ENABLED": "false",
                    "SECRET_KEY": "playwright-e2e-secret-key",
                    "SEED_ANALYST_EMAIL": "e2e@sentinel.local",
                    "SEED_ANALYST_PASSWORD": "e2epass123",
                    "UPLOAD_DIR": str(uploads_dir),
                }
                backend_proc = subprocess.Popen(
                    [str(BACKEND_PYTHON), "-m", "uvicorn", "sentinel.main:app", "--host", "127.0.0.1", "--port", "8000"],
                    cwd=str(BACKEND_DIR),
                    env=backend_env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                try:
                    _wait_for_preview("http://127.0.0.1:8000/health", timeout=25.0)
                    page.goto(f"{base_url}/login")
                    page.evaluate("() => { localStorage.clear(); }")
                    page.goto(f"{base_url}/login")
                    page.fill('input[type="email"]', "e2e@sentinel.local")
                    page.fill('input[type="password"]', "e2epass123")
                    page.click('button[type="submit"]')
                    page.wait_for_url(lambda u: "/login" not in u, timeout=10000)

                    page.goto(f"{base_url}/intake")
                    page.wait_for_selector("textarea")
                    page.fill(
                        "textarea",
                        "Caller posing as CBI inspector ordered immediate transfer to e2e.mule@ybl under digital arrest threat.",
                    )
                    page.click('button[type="submit"]')

                    indicator = page.locator('[data-testid="processing-indicator"]')
                    indicator.wait_for(state="visible", timeout=8000)
                    indicator.wait_for(state="detached", timeout=15000)
                    banner_text = page.locator(".intake-success-banner").inner_text()
                    assert "/100" in banner_text, f"Expected analyzed score after polling cleared: {banner_text}"
                finally:
                    backend_proc.terminate()
                    try:
                        backend_proc.wait(timeout=5)
                    except Exception:
                        backend_proc.kill()

            browser.close()

        assert not page_errors, f"Page errors observed: {page_errors}"
        print("E2E_UI_CONFORMANCE_PASS")
    finally:
        preview_proc.terminate()
        try:
            preview_proc.wait(timeout=5)
        except Exception:
            preview_proc.kill()


if __name__ == "__main__":
    try:
        run_verification()
    except Exception as exc:
        print(f"E2E_UI_CONFORMANCE_FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
