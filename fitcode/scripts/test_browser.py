#!/usr/bin/env python3
"""Real Chromium smoke tests for MAJORFIT's core onboarding and recommendation flow."""
from __future__ import annotations

import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, *_args):
        pass


def main() -> int:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for label, width, height in (("mobile", 390, 844), ("desktop", 1440, 1000)):
                    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.route("**/*", lambda route: route.abort() if route.request.url.startswith(("https://", "http://")) and "127.0.0.1" not in route.request.url and "localhost" not in route.request.url else route.continue_())
                    response = page.goto(f"http://127.0.0.1:{server.server_port}/index.html", wait_until="domcontentloaded", timeout=30000)
                    assert response and response.ok, f"{label}: app entry did not load"
                    page.wait_for_function(
                        "() => window.__mfProductsState && window.__mfProductsState().state === 'ready'",
                        timeout=90000,
                    )
                    state = page.evaluate("window.__mfProductsState()")
                    assert state.get("count", 0) >= 1000, f"{label}: catalogue failed to load: {state}"
                    assert page.locator("#portalView").is_visible(), f"{label}: first onboarding step is not visible"
                    hidden_state = page.locator("#detailsView").evaluate("(el) => ({className: el.className, display: getComputedStyle(el).display, visibility: getComputedStyle(el).visibility})")
                    style_state = page.evaluate("() => Array.from(document.styleSheets).map(s => ({href:s.href, rules:(() => { try { return Array.from(s.cssRules).filter(r => r.selectorText === '.hidden').map(r => r.cssText); } catch(e) { return [String(e)]; } })()}))")
                    print(f"{label} initial details state: {hidden_state}; styles: {style_state}")
                    assert "hidden" in hidden_state["className"].split() and hidden_state["display"] == "none", f"{label}: second step should start hidden: {hidden_state}"
                    page.locator("#inAge").fill("35")
                    page.locator("#inHeight").fill("175")
                    page.locator("#inWeight").fill("72")
                    page.locator("#toDetailsBtn").click()
                    assert page.locator("#detailsView").is_visible(), f"{label}: next step did not open"
                    page.locator("#detailsBackBtn").click()
                    assert page.locator("#portalView").is_visible(), f"{label}: back navigation failed"
                    assert page.locator("#inAge").input_value() == "35", f"{label}: age was not preserved"
                    assert page.locator("#inHeight").input_value() == "175", f"{label}: height was not preserved"
                    assert page.locator("#inWeight").input_value() == "72", f"{label}: weight was not preserved"
                    page.locator("#toDetailsBtn").click()
                    page.locator("#skipDetailsBtn").click()
                    assert page.locator("#resultView").is_visible(), f"{label}: recommendation result did not open"
                    page.wait_for_selector("#outfitGrid .look-card", timeout=90000)
                    assert page.locator("#outfitGrid .look-card").count() >= 1, f"{label}: no outfit cards rendered"
                    assert not page.locator("#portalView").is_visible(), f"{label}: portal remained visible after result"
                    assert not errors, f"{label}: uncaught browser errors: {errors}"
                    print(f"PASS {label}: catalogue {state['count']:,}, 2-step onboarding, back/skip, outfit cards")
                    context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
