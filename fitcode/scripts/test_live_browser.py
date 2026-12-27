#!/usr/bin/env python3
"""Smoke-test the actually published MAJORFIT GitHub Pages site."""
# This runs against the public URL after each live-QA workflow update.
from __future__ import annotations
import os
from playwright.sync_api import sync_playwright
BASE_URL = os.environ.get("MAJORFIT_URL", "https://tobby5300-dev.github.io/koseu-app/fitcode/")
def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for label, width, height in (("mobile", 390, 844), ("desktop", 1440, 1000)):
                context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                page = context.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                response = page.goto(BASE_URL, wait_until="domcontentloaded", timeout=45000)
                assert response and response.ok, f"{label}: published site did not respond"
                assert page.locator("#portalView").is_visible(), f"{label}: new first-step portal is missing"
                assert page.locator("#detailsView").count() == 1, f"{label}: second onboarding step is missing"
                assert page.locator("#detailsView").is_hidden(), f"{label}: second step is not initially hidden"
                assert "필수" in page.locator("label[for='inAge']").inner_text(), f"{label}: age is not required on step one"
                assert page.locator("#genderToggle button").count() == 2, f"{label}: gender choice missing"
                assert page.locator("#portalBudgetChips button").count() == 5, f"{label}: budget choice missing"
                page.locator("#genderToggle button[data-g='F']").click()
                assert page.locator("#genderToggle button[data-g='F']").get_attribute("aria-pressed") == "true", f"{label}: gender choice did not update"
                page.locator("#portalBudgetChips button[data-tier='low']").click()
                assert page.locator("#portalBudgetChips button[data-tier='low']").get_attribute("aria-pressed") == "true", f"{label}: budget choice did not update"
                assert "어떤 상황에 입을까요?" not in page.locator("#portalView").inner_text(), f"{label}: optional questions leaked into first screen"
                page.locator("#toDetailsBtn").click()
                assert page.locator("#inAgeError").inner_text().strip(), f"{label}: required-field validation failed"
                page.locator("#inAge").fill("35")
                page.locator("#inHeight").fill("175")
                page.locator("#inWeight").fill("72")
                page.locator("#toDetailsBtn").click()
                assert page.locator("#detailsView").is_visible(), f"{label}: step two did not open"
                page.locator("#detailsBackBtn").click()
                assert page.locator("#inAge").input_value() == "35", f"{label}: age was not preserved"
                page.locator("#toDetailsBtn").click()
                page.locator("#skipDetailsBtn").click()
                assert page.locator("#resultView").is_visible(), f"{label}: result screen did not open"
                page.wait_for_function("() => window.__mfProductsState && window.__mfProductsState().state === 'ready'", timeout=90000)
                page.wait_for_selector("#outfitGrid .look-card", timeout=90000)
                state = page.evaluate("window.__mfProductsState()")
                assert state.get("count", 0) >= 10000, f"{label}: unexpected published catalogue size {state}"
                assert not errors, f"{label}: browser errors: {errors}"
                print(f"PASS LIVE {label}: 2-step onboarding, required validation, recommendation cards, catalogue {state['count']:,}")
                context.close()
        finally:
            browser.close()
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
