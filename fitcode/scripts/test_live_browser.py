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
                secondary_folder = page.locator("#mfSecondaryFolder")
                assert secondary_folder.is_visible() and not secondary_folder.evaluate("(el) => el.open"), f"{label}: secondary information folder should start collapsed"
                rail = page.locator("#heroTry .mf-product-strip")
                assert rail.is_visible(), f"{label}: horizontal outfit product rail is missing"
                layout = rail.evaluate("(el) => getComputedStyle(el).gridAutoFlow")
                assert layout == "column", f"{label}: products must appear in one horizontal row, got {layout}"
                secondary_folder.locator(":scope > summary").click()
                assert page.locator("#resultSheetTabs").is_visible(), f"{label}: secondary folder did not reveal result tabs"
                assert page.locator("#resultSheetPersonal").is_visible(), f"{label}: personalized criteria must be the default sheet"
                assert page.locator("#profileSummaryPanel").is_visible(), f"{label}: personal criteria summary is not visible"
                assert not page.locator("#resultSheetPlaces").is_visible(), f"{label}: occasion outfits should not stack below the default sheet"
                page.locator('[data-result-sheet="today"]').click()
                assert page.locator("#todayOutfitContent .hero-title").is_visible(), f"{label}: today's selected outfit is missing from its sheet"
                page.locator('[data-result-sheet="places"]').click()
                page.wait_for_selector("#outfitGrid .look-card", timeout=90000)
                assert page.locator("#outfitSection").is_visible(), f"{label}: occasion outfit list is not in its own sheet"
                assert not page.locator("#weeklyPlan").is_visible(), f"{label}: weekly planner must not be stacked under occasion outfits"
                page.locator('[data-result-sheet="week"]').click()
                assert page.locator("#weeklyPlan").is_visible(), f"{label}: weekly planner is not in its own sheet"
                page.locator('[data-result-sheet="tryon"]').click()
                assert page.locator("#mfTry").is_visible(), f"{label}: photo try-on is not in its own sheet"
                page.locator('[data-result-sheet="products"]').click()
                assert page.locator("#priceWatchPanel").is_visible(), f"{label}: product and price controls are not in their own sheet"
                page.locator('[data-result-sheet="wardrobe"]').click()
                assert page.locator("#wardrobe").is_visible(), f"{label}: wardrobe and fit controls are not in their own sheet"
                fit_controls = page.locator("#heroTry .fit-signal button")
                assert fit_controls.count() >= 3, f"{label}: actual-wear fit feedback controls are missing"
                fit_colors = fit_controls.first.evaluate("""el => {
                  const style = getComputedStyle(el);
                  return {color: style.color, background: style.backgroundColor};
                }""")
                assert fit_colors["color"] == "rgb(36, 35, 31)", f"{label}: fit feedback text lacks dark high contrast: {fit_colors}"
                assert fit_colors["background"] == "rgb(255, 255, 255)", f"{label}: unselected fit feedback background is unclear: {fit_colors}"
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
