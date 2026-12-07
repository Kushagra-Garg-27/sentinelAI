"""
Headless Playwright UI & Integration Conformance Verification (Task 2).

Separates:
1. Mocked UI component conformance (Queue, CaseDetailPage `/cases/:id`, CaseDetailModal,
   EntityGraphPanel, ArchitecturePage dynamic model, Sidebar `model not pulled`,
   and `/intake` -> `/cases/:id` redirect) against the production `vite preview` bundle.
2. Live backend integration verification against an isolated ephemeral SQLite Uvicorn
   instance (`LLM_ENABLED=false`, random free port) covering real Login, Intake,
   redirect to `/cases/:caseId`, `Start Analysis` polling, and DB persistence.

Usage:
    py -3.12 frontend/e2e/verify_modal_conformance.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

FRONTEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = FRONTEND_DIR.parent
BACKEND_DIR = REPO_DIR / "backend"
BACKEND_PYTHON = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
CASE_ID = "11111111-2222-3333-4444-555555555555"
INTAKE_CASE_ID = "22222222-3333-4444-5555-666666666666"
RUNTIME_MODEL = os.environ.get("LLM_MODEL_NAME", "qwen3:4b").strip() or "qwen3:4b"

MOCK_CASE = {
    "id": CASE_ID,
    "status": "submitted",
    "submitted_at": "2026-12-02T07:00:00Z",
    "complaint_text": "Caller from +91 9810011223 posed as CBI and demanded ₹1,00,000 to syndicate.mule@ybl.",
    "transcript": None,
    "transaction_data": {
        "upi_id": "syndicate.mule@ybl",
        "beneficiary_account": "987654321012",
        "amount": 100000,
    },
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
        "modules": {
            "voice_intelligence": {"status": "ok", "reason": None},
            "fraud_intelligence": {"status": "fallback", "reason": "llm_offline"},
            "entity_correlation": {"status": "ok", "reason": None},
            "threat_fusion": {"status": "fallback", "reason": "llm_offline"},
        },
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

MOCK_INTAKE_CASE = {
    "id": INTAKE_CASE_ID,
    "status": "submitted",
    "submitted_at": "2026-12-05T10:00:00Z",
    "complaint_text": "Synthetic intake redirect check targeting test.mule@okaxis",
    "transcript": None,
    "transaction_data": {"upi_id": "test.mule@okaxis", "amount": 50000},
    "signals": [],
    "risk_score": None,
    "priority_tier": None,
    "explanation": None,
    "pipeline_metadata": None,
    "degraded": False,
    "partial_analysis": False,
    "cluster_id": None,
    "entities": [],
    "actions": [],
}


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_http(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Service did not start at {url} within {timeout}s")


def run_mocked_component_conformance(browser, base_url: str) -> None:
    """Verify Queue, CaseDetailPage, CaseDetailModal, Graph, Sidebar, Architecture, and Intake redirect."""
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    console_errors: list[str] = []
    page_errors: list[str] = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    case_state = json.loads(json.dumps(MOCK_CASE))
    decision_calls = 0
    health_override = None

    def handle_api(route):
        nonlocal decision_calls, health_override
        req = route.request
        path = req.url.split("http://localhost:8000", 1)[-1].split("?")[0]
        if path == "/health/ready":
            llm_payload = health_override or {
                "status": "up",
                "model": RUNTIME_MODEL,
                "reachable": True,
                "model_available": True,
                "reason": None,
            }
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "status": "healthy" if llm_payload.get("model_available") else "degraded",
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
        elif path == "/stats":
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"total_cases": 1, "high_risk_count": 1, "confirmed_count": 0, "cluster_count": 0, "watchlist_count": 0}),
            )
        elif path == "/command-center":
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"priority_cases": [case_state], "clusters": [], "feed": [], "since_last_visit": {}}),
            )
        elif path == "/cases" and req.method == "GET":
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"total": 1, "cases": [case_state]}),
            )
        elif path == "/cases" and req.method == "POST":
            route.fulfill(
                status=201,
                content_type="application/json",
                body=json.dumps(MOCK_INTAKE_CASE),
            )
        elif path == f"/cases/{CASE_ID}" and req.method == "GET":
            route.fulfill(status=200, content_type="application/json", body=json.dumps(case_state))
        elif path == f"/cases/{INTAKE_CASE_ID}" and req.method == "GET":
            route.fulfill(status=200, content_type="application/json", body=json.dumps(MOCK_INTAKE_CASE))
        elif path in (f"/cases/{CASE_ID}/graph", f"/cases/{INTAKE_CASE_ID}/graph"):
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
        elif path == f"/cases/{CASE_ID}/playbook":
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"steps": []}))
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
                route.fulfill(status=200, content_type="application/json", body=json.dumps(case_state))
        else:
            route.fulfill(status=200, content_type="application/json", body="{}")

    page.route("http://localhost:8000/**", handle_api)

    try:
        # Seed mock session
        page.goto(f"{base_url}/login")
        page.evaluate("""() => {
            localStorage.setItem('sentinel_token', 'e2e-mock-token');
            localStorage.setItem('sentinel_user', JSON.stringify({id: 'analyst-1', name: 'Arjun Rao', email: 'arjun@sentinel.local', role: 'analyst'}));
        }""")

        # 1. Queue tier styling + degraded badge
        page.goto(f"{base_url}/queue")
        page.wait_for_selector(".queue-row")
        tier_badge = page.locator(".queue-row .badge-tier.tier-high")
        assert tier_badge.count() == 1
        assert "HIGH" in tier_badge.inner_text()
        badge_styles = tier_badge.evaluate(
            "el => { const s = getComputedStyle(el); return { color: s.color, bg: s.backgroundColor }; }"
        )
        assert badge_styles["bg"] != "rgba(0, 0, 0, 0)" and badge_styles["color"] != "rgb(0, 0, 0)", (
            f"Tier badge missing non-default color styling: {badge_styles}"
        )
        assert "Degraded: heuristic fallback" in page.locator(".queue-row").inner_text()

        # 2. Dedicated Case Detail Page (/cases/:id) verification via 'Open'
        page.locator(".queue-row").get_by_role("button", name="Open").click()
        page.wait_for_url(f"**/{CASE_ID}")
        page.get_by_text("Why this case was prioritized").wait_for()
        case_body = page.locator(".ws-main-content").inner_text()
        assert "88" in case_body and "HIGH" in case_body
        assert "Critical Threat Detected" in case_body
        assert "syndicate.mule@ybl" in case_body
        assert "Degraded: heuristic fallback" in case_body
        page_toggle = page.locator(".score-breakdown-toggle")
        assert page_toggle.get_attribute("aria-expanded") == "false"
        page_toggle.click()
        assert page_toggle.get_attribute("aria-expanded") == "true"
        page.locator(".score-breakdown-panel").get_by_text("Voice Authority Impersonation").wait_for()

        # 3. Case Detail Modal verification via Queue -> 'Inspect' (Checks a, b, c, d, g, h, Graph tab)
        page.goto(f"{base_url}/queue")
        page.wait_for_selector(".queue-row")
        page.click(".queue-row .btn-outline")
        page.wait_for_selector(".modal-dialog-large")

        modal = page.locator(".modal-dialog-large")
        modal_text = modal.inner_text()
        tier_pill = modal.locator(".threat-score-high")
        assert tier_pill.count() == 1
        tier_text = tier_pill.inner_text()
        assert "88" in tier_text and "/100" in tier_text and "HIGH" in tier_text
        assert "Critical Threat Detected" in modal_text
        assert "syndicate.mule@ybl" in modal_text
        assert "AI assessment — pending review" in modal_text
        assert "Degraded: heuristic fallback" in modal_text

        toggle = modal.locator(".score-breakdown-toggle")
        assert toggle.get_attribute("aria-expanded") == "false"
        assert modal.locator(".score-breakdown-panel").count() == 0
        toggle.click()
        assert toggle.get_attribute("aria-expanded") == "true"
        modal.locator(".score-waterfall-row").first.wait_for()
        assert "Voice Authority Impersonation" in modal.locator(".score-breakdown-panel").inner_text()

        modal.get_by_role("button", name="Syndicate Entity Graph").click()
        modal.locator(".entity-graph-panel").wait_for()

        # Normal flow up through CaseDetailPage & Modal Graph must have zero console/page errors
        assert not console_errors, f"Console errors before simulated 500 test: {console_errors}"
        assert not page_errors, f"Page errors before simulated 500 test: {page_errors}"

        # Check d: Confirm requires 2-step confirmation + simulated 500 error recovery via Retry
        modal.get_by_role("button", name="Confirm Fraud").click()
        assert decision_calls == 0, "Confirm clicked once must NOT fire request before confirmation step"
        modal.locator(".modal-decision-confirm-bar").wait_for()
        modal.get_by_role("button", name="Yes, Confirm Fraud").click()
        modal.locator(".modal-decision-error-bar").wait_for()
        assert "Simulated watchlist write failure" in modal.locator(".modal-decision-error-bar").inner_text()
        modal.locator(".modal-decision-error-bar").get_by_role("button", name="Retry").click()
        page.wait_for_timeout(300)
        assert "Analyst confirmed by Arjun Rao" in modal.inner_text()
        console_errors.clear()

        # 4. Architecture page dynamic model (wait for async /health/ready update)
        page.goto(f"{base_url}/architecture")
        page.wait_for_selector(".architecture-page")
        page.locator(".architecture-page").get_by_text(f"{RUNTIME_MODEL} Prompting").wait_for(timeout=5000)
        arch_text = page.locator(".architecture-page").inner_text()
        assert RUNTIME_MODEL in arch_text
        assert "Normalized exact match" in arch_text
        assert "Qwen3-8B" not in arch_text
        assert "Fuzzy Match" not in arch_text

        # 5. Sidebar Item 5.5: model not pulled
        health_override = {
            "status": "offline_heuristic_fallback",
            "model": RUNTIME_MODEL,
            "reachable": True,
            "model_available": False,
            "reason": "model_not_pulled",
        }
        page.goto(f"{base_url}/queue")
        page.wait_for_selector(".sidebar-footer-card")
        page.locator(".sidebar-footer-card").get_by_text("model not pulled").wait_for(timeout=5000)

        # 6. Mocked /intake -> /cases/:id redirect check
        page.goto(f"{base_url}/intake")
        page.wait_for_selector("#complaint-title")
        page.fill("#complaint-title", "Mocked Intake Redirect Check")
        page.fill("#incident-description", "Caller demanded immediate transfer to test.mule@okaxis")
        page.click('button[type="submit"]')
        page.wait_for_url(f"**/cases/{INTAKE_CASE_ID}", timeout=8000)
        page.get_by_role("button", name="Start Analysis").wait_for()

        assert not console_errors, f"Console errors in mocked conformance: {console_errors}"
        assert not page_errors, f"Page errors in mocked conformance: {page_errors}"
        print("E2E_MOCKED_CONFORMANCE_PASS")
    finally:
        context.close()


def run_live_intake_integration(browser, base_url: str) -> None:
    """Verify real Login -> /intake -> /cases/:id redirect -> Start Analysis -> DB persistence on isolated SQLite."""
    live_port = _find_free_port()
    live_base = f"http://127.0.0.1:{live_port}"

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
            "OLLAMA_BASE_URL": "http://127.0.0.1:9",
            "SECRET_KEY": "playwright-e2e-secret-key",
            "SEED_ANALYST_EMAIL": "e2e@sentinel.local",
            "SEED_ANALYST_PASSWORD": "e2epass123",
            "UPLOAD_DIR": str(uploads_dir),
            "FRONTEND_ORIGIN": base_url,
        }
        log_file = open(tmp_path / "uvicorn.log", "w", encoding="utf-8")
        backend_proc = subprocess.Popen(
            [str(BACKEND_PYTHON), "-m", "uvicorn", "sentinel.main:app", "--host", "127.0.0.1", "--port", str(live_port)],
            cwd=str(BACKEND_DIR),
            env=backend_env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        console_errors: list[str] = []
        page_errors: list[str] = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        def forward_to_isolated_backend(route):
            req = route.request
            target_url = req.url.replace("http://localhost:8000", live_base, 1)
            fwd_headers = {
                k: v
                for k, v in req.headers.items()
                if k.lower() not in ("host", "content-length", "connection")
            }
            payload = req.post_data_buffer
            if payload is None and req.method.upper() in ("POST", "PUT", "PATCH"):
                payload = b""
            urllib_req = urllib.request.Request(
                target_url,
                data=payload,
                headers=fwd_headers,
                method=req.method,
            )
            try:
                with urllib.request.urlopen(urllib_req, timeout=15) as resp:
                    body = resp.read()
                    resp_headers = {
                        k: v for k, v in resp.getheaders() if k.lower() not in ("transfer-encoding", "connection", "content-encoding")
                    }
                    route.fulfill(status=resp.status, headers=resp_headers, body=body)
            except urllib.error.HTTPError as err:
                body = err.read()
                resp_headers = {
                    k: v for k, v in err.headers.items() if k.lower() not in ("transfer-encoding", "connection", "content-encoding")
                }
                route.fulfill(status=err.code, headers=resp_headers, body=body)
            except Exception as exc:
                print(f"PROXY_FORWARD_ERR {req.method} {target_url}: {exc}", file=sys.stderr)
                route.abort()

        page.route("http://localhost:8000/**", forward_to_isolated_backend)

        try:
            _wait_for_http(f"{live_base}/health", timeout=25.0)
            page.goto(f"{base_url}/login")
            page.evaluate("() => { localStorage.clear(); }")
            page.goto(f"{base_url}/login")
            page.fill("#email-input", "e2e@sentinel.local")
            page.fill("#password-input", "e2epass123")
            page.click('button[type="submit"]')
            page.wait_for_url(lambda u: "/login" not in u, timeout=10000)

            page.goto(f"{base_url}/intake")
            page.wait_for_selector("#incident-description")
            page.fill("#complaint-title", "E2E Isolated Intake Test")
            page.fill(
                "#incident-description",
                "Caller posing as CBI inspector ordered immediate transfer of Rs 150000 to e2e.mule@ybl under digital arrest threat.",
            )
            page.fill("#id-upi", "e2e.mule@ybl")
            page.click('button[type="submit"]')

            page.wait_for_url("**/cases/*", timeout=10000)
            start_btn = page.get_by_role("button", name="Start Analysis")
            start_btn.wait_for(timeout=8000)
            start_btn.click()

            # Wait for analysis completion and Risk Assessment score rendering
            page.locator(".ws-main-content").get_by_text("/ 100").wait_for(timeout=25000)
            page.locator('[data-testid="processing-indicator"]').wait_for(state="detached", timeout=15000)

            page.reload()
            page.wait_for_selector(".ws-main-content")
            page.locator(".ws-main-content").get_by_text("/ 100").wait_for(timeout=8000)
            body_text = page.locator(".ws-main-content").inner_text()
            assert "e2e.mule@ybl" in body_text

            assert not console_errors, f"Console errors in live integration: {console_errors}"
            assert not page_errors, f"Page errors in live integration: {page_errors}"
            print("E2E_LIVE_INTEGRATION_PASS")
        finally:
            page.unroute_all(behavior="ignoreErrors")
            context.close()
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except Exception:
                backend_proc.kill()
            log_file.close()


def run_verification() -> None:
    preview_proc = subprocess.Popen(
        ["npm", "run", "preview", "--", "--port", "4173", "--strictPort"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=True,
    )
    try:
        base_url = "http://localhost:4173"
        _wait_for_http(base_url)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                run_mocked_component_conformance(browser, base_url)
                run_live_intake_integration(browser, base_url)
            finally:
                browser.close()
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
