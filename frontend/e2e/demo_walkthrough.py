"""
Live end-to-end Playwright demo walkthrough for SentinelAI.

Runs against a fresh temporary SQLite database seeded via:
    python -m sentinel.scripts.preflight --require-llm --seed-demo
using DECISION_MODEL (qwen3:4b), built Vite bundle (`vite preview`), and headless Chromium.

Captures screenshots in docs/demo/screens/ and writes docs/demo/README.md.

Usage:
    py -3.12 frontend/e2e/demo_walkthrough.py
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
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
DEMO_DIR = REPO_DIR / "docs" / "demo"
SCREENS_DIR = DEMO_DIR / "screens"
DEMO_MODEL = "qwen3:4b"


def wait_http(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Timeout waiting for {url}")


def main() -> None:
    SCREENS_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in SCREENS_DIR.glob("*.png"):
        old_png.unlink()

    step_timings: list[tuple[str, float, str]] = []

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp_path = Path(tmpdir)
        db_file = tmp_path / "demo_walkthrough.db"
        uploads_dir = tmp_path / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env["ENV"] = "dev"
        env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
        env["DATABASE_URL_SYNC"] = f"sqlite:///{db_file.as_posix()}"
        env["SECRET_KEY"] = "demo-walkthrough-secret-key"
        env["SEED_ANALYST_EMAIL"] = "analyst@sentinel.local"
        env["SEED_ANALYST_PASSWORD"] = "DemoPass123!"
        env["UPLOAD_DIR"] = str(uploads_dir)
        env["LLM_ENABLED"] = "true"
        env["LLM_MODEL_NAME"] = DEMO_MODEL
        env["LLM_DISABLE_THINKING"] = "true"
        env["LATENCY_TARGET_SECONDS"] = "120"
        env.pop("OLLAMA_BASE_URL", None)

        # Create schema and stamp Alembic head
        setup_code = f"""
import asyncio
from alembic.config import Config
from alembic import command
from sentinel.database import Base, engine
import sentinel.models

async def run():
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.create_all)
    await engine.dispose()

asyncio.run(run())
cfg = Config('alembic.ini')
cfg.set_main_option('sqlalchemy.url', 'sqlite:///{db_file.as_posix()}')
command.stamp(cfg, 'head')
"""
        subprocess.run([str(BACKEND_PYTHON), "-c", setup_code], cwd=BACKEND_DIR, env=env, check=True)

        t_pf = time.perf_counter()
        print(f"Running preflight --require-llm --seed-demo ({DEMO_MODEL}) on fresh DB...", flush=True)
        pf = subprocess.run(
            [str(BACKEND_PYTHON), "-m", "sentinel.scripts.preflight", "--require-llm", "--seed-demo"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
        )
        preflight_s = time.perf_counter() - t_pf
        print(pf.stdout, flush=True)
        if pf.returncode != 0:
            raise RuntimeError(f"Preflight failed ({pf.returncode}): {pf.stderr}")
        step_timings.append(("0. Preflight & Demo Seed (5 synthetic cases)", preflight_s, "01-seed"))

        # Inspect seeded ring cases BEFORE analyst confirmation
        conn = sqlite3.connect(str(db_file))
        rows = conn.execute(
            "SELECT id, complaint_text, risk_score, priority_tier, pipeline_metadata FROM cases"
        ).fetchall()
        conn.close()
        assert len(rows) == 5, f"Expected 5 demo cases, got {len(rows)}"
        ring_before: dict[str, int] = {}
        for cid, txt, score, tier, meta_raw in rows:
            meta = json.loads(meta_raw)
            assert meta.get("degraded") is False, f"Case {cid} was degraded: {meta}"
            assert meta.get("explanation_source") in ("llm", "llm+top_signal_appended"), (
                f"Case {cid} expl_src={meta.get('explanation_source')}"
            )
            if "demo.ring01@okaxis" in (txt or ""):
                ring_before[str(cid)] = int(score or 0)
        assert len(ring_before) == 3, f"Expected 3 ring cases, got {ring_before}"

        b_out_f = (tmp_path / "backend.out").open("w", encoding="utf-8")
        b_err_f = (tmp_path / "backend.err").open("w", encoding="utf-8")
        p_out_f = (tmp_path / "preview.out").open("w", encoding="utf-8")
        p_err_f = (tmp_path / "preview.err").open("w", encoding="utf-8")
        backend_proc = subprocess.Popen(
            [str(BACKEND_PYTHON), "-m", "uvicorn", "sentinel.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=b_out_f,
            stderr=b_err_f,
        )
        preview_proc = subprocess.Popen(
            ["npm", "run", "preview", "--", "--port", "4173", "--strictPort"],
            cwd=str(FRONTEND_DIR),
            stdout=p_out_f,
            stderr=p_err_f,
            shell=True,
        )
        console_errors: list[str] = []
        page_errors: list[str] = []
        try:
            wait_http("http://127.0.0.1:8000/health/ready", timeout=30.0)
            wait_http("http://localhost:4173", timeout=20.0)
            base_url = "http://localhost:4173"

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                page = context.new_page()
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                # Step 1: Login screen BEFORE entering credentials
                t0 = time.perf_counter()
                page.goto(f"{base_url}/login")
                email_in = page.locator('input[type="email"]')
                pass_in = page.locator('input[type="password"]')
                email_in.wait_for()
                assert email_in.input_value() == "", "Login email input was prefilled before screenshot"
                assert pass_in.input_value() == "", "Login password input was prefilled before screenshot"
                page.screenshot(path=str(SCREENS_DIR / "01_login.png"))
                step_timings.append(("1. Analyst Login Screen (empty form)", time.perf_counter() - t0, "01_login.png"))

                # Step 2: Sign in & Command Center
                t0 = time.perf_counter()
                email_in.fill("analyst@sentinel.local")
                pass_in.fill("DemoPass123!")
                page.click('button[type="submit"]')
                page.wait_for_url(lambda u: "/login" not in u, timeout=15000)
                page.wait_for_selector(".sidebar-footer-card")
                page.wait_for_timeout(800)
                sidebar_text = page.locator(".sidebar-footer-card").inner_text()
                assert "qwen3:4b" in sidebar_text.lower() or "online" in sidebar_text.lower(), sidebar_text
                page.screenshot(path=str(SCREENS_DIR / "02_dashboard.png"))
                step_timings.append(("2. Command Center Dashboard", time.perf_counter() - t0, "02_dashboard.png"))

                # Step 3: Triage Queue
                t0 = time.perf_counter()
                page.goto(f"{base_url}/queue")
                page.wait_for_selector(".queue-row")
                page.wait_for_timeout(500)
                queue_text = page.locator("body").inner_text()
                assert "Degraded: heuristic fallback" not in queue_text, "Unexpected degraded fallback in queue"
                page.screenshot(path=str(SCREENS_DIR / "03_queue.png"))
                step_timings.append(("3. Incident Triage Queue", time.perf_counter() - t0, "03_queue.png"))

                # Step 4: Open first HIGH ring case modal + score breakdown
                t0 = time.perf_counter()
                ring_row = page.locator(".queue-row", has_text="demo.ring01@okaxis").first
                if ring_row.count() == 0:
                    ring_row = page.locator(".queue-row").first
                first_row_text = ring_row.inner_text()
                ring_row.locator(".btn-outline").click()
                page.wait_for_selector(".modal-dialog-large")
                modal = page.locator(".modal-dialog-large")
                modal_text = modal.inner_text()
                assert "AI assessment — pending review" in modal_text
                assert "Degraded: heuristic fallback" not in modal_text
                confirmed_snippet = "CBI" if "CBI" in first_row_text else ("Mumbai Police" if "Mumbai Police" in first_row_text else "Enforcement Directorate")
                toggle = modal.locator(".score-breakdown-toggle")
                if toggle.count() > 0:
                    toggle.click()
                    page.wait_for_timeout(300)
                page.screenshot(path=str(SCREENS_DIR / "04_modal_briefing.png"))
                step_timings.append(("4. Case Modal & Score Breakdown", time.perf_counter() - t0, "04_modal_briefing.png"))

                # Step 5: Syndicate Entity Graph
                t0 = time.perf_counter()
                modal.get_by_role("button", name="Syndicate Entity Graph").click()
                modal.locator(".entity-graph-panel").wait_for()
                page.wait_for_timeout(600)
                page.screenshot(path=str(SCREENS_DIR / "05_modal_graph.png"))
                step_timings.append(("5. Syndicate Entity Graph", time.perf_counter() - t0, "05_modal_graph.png"))

                # Step 6: Fast Confirm Path (< 10s UI completion)
                modal.get_by_role("button", name="Confirm Fraud").click()
                modal.locator(".modal-decision-confirm-bar").wait_for()
                t_confirm = time.perf_counter()
                modal.get_by_role("button", name="Yes, Confirm Fraud").click()
                deadline = time.time() + 10.0
                while time.time() < deadline:
                    if modal.locator(".review-confirmed").count() > 0:
                        break
                    if modal.locator(".modal-decision-error-bar").count() > 0:
                        raise RuntimeError("Decision UI error: " + modal.locator(".modal-decision-error-bar").inner_text())
                    page.wait_for_timeout(150)
                else:
                    raise TimeoutError("Confirm UI did not complete within 10s fast-confirm SLA")
                confirm_elapsed_s = time.perf_counter() - t_confirm
                assert confirm_elapsed_s < 10.0, f"Confirm took {confirm_elapsed_s:.2f}s >= 10s"
                assert "Analyst confirmed" in modal.inner_text()
                page.screenshot(path=str(SCREENS_DIR / "06_confirm_done.png"))
                step_timings.append((f"6. Fast Analyst Confirmation ({confirm_elapsed_s:.2f}s)", confirm_elapsed_s, "06_confirm_done.png"))

                # Step 7: Watchlist enrollment check
                t0 = time.perf_counter()
                page.goto(f"{base_url}/watchlist")
                page.wait_for_timeout(600)
                wl_text = page.locator("body").inner_text()
                assert "demo.ring01@okaxis" in wl_text, f"demo.ring01@okaxis missing from watchlist: {wl_text[:300]}"
                page.screenshot(path=str(SCREENS_DIR / "07_watchlist.png"))
                step_timings.append(("7. Watchlist Auto-Enrollment", time.perf_counter() - t0, "07_watchlist.png"))

                # Step 8: Reopen peer ring case & verify Watchlist Hit + score >= previous
                t0 = time.perf_counter()
                page.goto(f"{base_url}/queue")
                page.wait_for_selector(".queue-row")
                page.wait_for_timeout(800)

                # Wait briefly if background explanation refresh is finishing so peer shows fresh state too
                peer_row = None
                all_rows = page.locator(".queue-row")
                for idx in range(all_rows.count()):
                    txt = all_rows.nth(idx).inner_text()
                    if (
                        ("Mumbai Police" in txt or "Enforcement Directorate" in txt or "CBI" in txt)
                        and confirmed_snippet not in txt
                    ):
                        peer_row = all_rows.nth(idx)
                        break
                if peer_row is None:
                    # Fallback: any non-confirmed HIGH row
                    for idx in range(all_rows.count()):
                        txt = all_rows.nth(idx).inner_text()
                        if "CONFIRMED" not in txt.upper():
                            peer_row = all_rows.nth(idx)
                            break
                assert peer_row is not None, "Could not locate peer ring case row in queue"
                peer_row.locator(".btn-outline").click()
                page.wait_for_selector(".modal-dialog-large")
                peer_modal = page.locator(".modal-dialog-large")
                peer_toggle = peer_modal.locator(".score-breakdown-toggle")
                if peer_toggle.count() > 0:
                    peer_toggle.click()
                    page.wait_for_timeout(400)
                # Poll DB for peer watchlist_match & score >= min_before
                conn = sqlite3.connect(str(db_file))
                peer_rows_db = conn.execute(
                    "SELECT id, status, risk_score, signals, pipeline_metadata FROM cases"
                ).fetchall()
                conn.close()
                min_prev = min(ring_before.values())
                verified_peer = False
                for p_cid, p_stat, p_score, p_sigs_raw, p_meta_raw in peer_rows_db:
                    if str(p_stat) != "confirmed" and str(p_cid) in ring_before:
                        p_sigs = json.loads(p_sigs_raw or "[]")
                        has_wl = any(isinstance(s, dict) and s.get("type") == "watchlist_match" for s in p_sigs)
                        if has_wl and int(p_score or 0) >= ring_before[str(p_cid)]:
                            verified_peer = True
                            break
                assert verified_peer, f"No peer ring case showed watchlist_match and score >= {min_prev}"
                peer_modal_text = peer_modal.inner_text()
                assert "Watchlist Hit" in peer_modal_text or "watchlist_match" in peer_modal_text.lower(), (
                    "Peer modal did not display Watchlist Hit / watchlist_match"
                )
                page.screenshot(path=str(SCREENS_DIR / "08_peer_reopened.png"))
                step_timings.append(("8. Reopened Peer Ring Case (Watchlist Hit)", time.perf_counter() - t0, "08_peer_reopened.png"))

                assert not console_errors, f"Console errors: {console_errors}"
                assert not page_errors, f"Page errors: {page_errors}"
                browser.close()
                print(
                    f"DEMO WALKTHROUGH PASS ({DEMO_MODEL}, confirm={confirm_elapsed_s:.2f}s, "
                    "0 console errors, 0 page errors, 8 screenshots saved).",
                    flush=True,
                )
        finally:
            preview_proc.terminate()
            backend_proc.terminate()
            try:
                preview_proc.wait(timeout=5)
            except Exception:
                preview_proc.kill()
            try:
                backend_proc.wait(timeout=5)
            except Exception:
                backend_proc.kill()
            b_out_f.close()
            b_err_f.close()
            p_out_f.close()
            p_err_f.close()
            b_err = (tmp_path / "backend.err").read_text(encoding="utf-8", errors="replace")
            if b_err.strip():
                print("BACKEND STDERR TAIL:\n" + "\n".join(b_err.splitlines()[-15:]), flush=True)

    # Generate docs/demo/README.md
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# SentinelAI Live Demo Walkthrough",
        "",
        f"> **Model**: `{DEMO_MODEL}` (`LLM_DISABLE_THINKING=true`, `LATENCY_TARGET_SECONDS=120`) | **Captured**: `{date_str}` | **Scope**: **synthetic data only** (`backend/sentinel/data/demo_scenario.json`).",
        "",
        "Generated automatically by [`frontend/e2e/demo_walkthrough.py`](../../frontend/e2e/demo_walkthrough.py) against a fresh SQLite database seeded via `python -m sentinel.scripts.preflight --require-llm --seed-demo` (`0` console errors, `0` page errors).",
        "",
        "## Walkthrough Steps & Measured Elapsed Times",
        "",
        "| Step | Elapsed (s) | Screenshot |",
        "|---|---:|---|",
    ]
    for label, sec, fname in step_timings:
        link = f"[{fname}](screens/{fname})" if fname.endswith(".png") else "—"
        lines.append(f"| {label} | {sec:.2f} | {link} |")
    lines.extend(["", "## Screens", ""])
    for label, sec, fname in step_timings:
        if fname.endswith(".png"):
            lines.append(f"### {label} ({sec:.2f}s)")
            lines.append(f"![{label}](screens/{fname})")
            lines.append("")
    (DEMO_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {DEMO_DIR / 'README.md'}", flush=True)


if __name__ == "__main__":
    main()
