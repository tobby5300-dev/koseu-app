#!/usr/bin/env python3
"""Real Chromium smoke tests for MAJORFIT's onboarding, wardrobe and PWA."""
from __future__ import annotations

import base64
import http.server
import json
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def gender_test_favourites() -> tuple[dict[str, str], dict[str, str]]:
    """Pick stable, gender-tagged catalogue records for the favourite-bar regression."""
    import re

    products = []
    for filename in ("products.json", "products-ably.json", "products-temuali.json"):
        with (ROOT / "data" / filename).open(encoding="utf-8") as handle:
            payload = json.load(handle)
        products.extend(payload.get("products", []))

    female_markers = re.compile(r"여성|여자|woman|women|womens|female", re.IGNORECASE)
    male_markers = re.compile(r"남성|남자|man|men|mens|male", re.IGNORECASE)
    male = next((p for p in products if p.get("id") == "musinsa-7059357" and p.get("gender") == "M"), None)
    female = next((p for p in products if p.get("gender") == "F" and p.get("url", "").startswith("https://")
                   and not female_markers.search(str(p.get("name", "")) + " " + str(p.get("brand", "")))
                   and not male_markers.search(str(p.get("name", "")) + " " + str(p.get("brand", "")))
                   and not p.get("image_match_status") == "mismatch"), None)
    if not male or not female:
        raise AssertionError("Could not find stable male/female catalogue products for favourite regression")
    return male, female


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, *_args):
        pass


def block_external(route):
    url = route.request.url
    if url.startswith(("https://", "http://")) and "127.0.0.1" not in url and "localhost" not in url:
        route.abort()
    else:
        route.continue_()



def assert_matched_product_preview(page, label: str, phase: str) -> None:
    # Capture the preview tiles and seller cards in one synchronous DOM read.
    # renderResult() replaces both regions; separate evaluate_all() calls can straddle
    # that replacement and report a false mismatch from two different renders.
    snapshot = page.locator("#heroTry").evaluate("""root => {
      const previewNodes = Array.from(root.querySelectorAll('[data-product-visual-id]'));
      const cardNodes = Array.from(root.querySelectorAll('.prod-card[data-product-card-id]'));
      return {
        previewRows: previewNodes.map(node => {
          const id = node.getAttribute('data-product-visual-id');
          const card = root.querySelector('.prod-card[data-product-card-id="' + id + '"]');
          return {
            id,
            kind: node.getAttribute('data-product-visual-kind'),
            image: node.getAttribute('data-product-visual-image') || '',
            previewSrc: node.querySelector('img')?.getAttribute('src') || null,
            cardSrc: card?.querySelector(':scope > img')?.getAttribute('src') || null
          };
        }),
        cardRows: cardNodes.map(node => ({
          id: node.getAttribute('data-product-card-id'),
          kind: node.getAttribute('data-product-card-kind'),
          image: node.getAttribute('data-product-card-image') || ''
        }))
      };
    }""")
    preview_rows = snapshot["previewRows"]
    card_rows = snapshot["cardRows"]
    assert preview_rows, f"{label}/{phase}: no selected product images appear in the outfit preview"
    expected_preview = [
        {"id": row["id"], "kind": row["kind"], "image": row["image"]}
        for row in preview_rows
    ]
    assert sorted(expected_preview, key=lambda row: row["kind"]) == sorted(card_rows, key=lambda row: row["kind"]), (
        f"{label}/{phase}: preview products do not match the product cards in one DOM snapshot: "
        f"preview={expected_preview}, cards={card_rows}"
    )
    for row in preview_rows:
        # CI intentionally blocks external seller hosts; compare image elements when both
        # are present. IDs and original image URLs are always checked in the snapshot above.
        if row["image"] and row["previewSrc"] and row["cardSrc"]:
            assert row["previewSrc"] == row["cardSrc"] == row["image"], (
                f"{label}/{phase}: preview and sales card use different image URLs: {row}"
            )
    assert page.locator("#heroTry #aiLookImg").count() == 0, (
        f"{label}/{phase}: unrelated static AI reference image still shown as outfit"
    )
    assert "같은 상품 ID·이미지 주소" in (page.locator("#heroTry .mf-op-foot").text_content() or ""), (
        f"{label}/{phase}: exact-match explanation is missing"
    )

def main() -> int:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for label, width, height, profile_gender in (("mobile", 390, 844, "M"), ("desktop", 1440, 1000, "F")):
                    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
                    male_fav, female_fav = gender_test_favourites()
                    seeded_favourites = json.dumps([male_fav["url"], female_fav["url"]], ensure_ascii=False)
                    context.add_init_script("localStorage.setItem('fitcode_profile_v2', JSON.stringify({gender:" + json.dumps(profile_gender) + "})); localStorage.setItem('fitcode_favs_v1', " + json.dumps(seeded_favourites) + ");")
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.route("**/*", block_external)
                    response = page.goto(f"http://127.0.0.1:{server.server_port}/index.html?ops=1", wait_until="domcontentloaded", timeout=30000)
                    assert response and response.ok, f"{label}: app entry did not load"
                    page.wait_for_function(
                        "() => window.__mfProductsState && window.__mfProductsState().state === 'ready'",
                        timeout=90000,
                    )
                    assert page.locator("#opsDashboard").is_visible(), f"{label}: image review workbench did not open"
                    assert page.locator("#opsImageReviewGender").input_value() == "M", f"{label}: image review did not default to male-tagged products"
                    assert "남성 이미지 검토 대기" in page.locator("#opsMetrics").inner_text(), f"{label}: male image review backlog metric missing"
                    ops_metrics_text = page.locator("#opsMetrics").inner_text()
                    assert "여성 이미지 검토 대기" in ops_metrics_text, f"{label}: female image review backlog metric missing"
                    assert "성별 제목-태그 충돌" in ops_metrics_text, f"{label}: title/catalogue gender conflict metric missing"
                    review_rows = page.locator("#opsImageReviewList article")
                    load_more = page.locator("#opsImageReviewLoadMore")
                    if load_more.count():
                        before_count = review_rows.count()
                        load_more.click()
                        assert page.locator("#opsImageReviewList article").count() > before_count, f"{label}: load-more did not reveal additional review candidates"
                        review_rows = page.locator("#opsImageReviewList article")
                    for row_index in range(review_rows.count()):
                        row = review_rows.nth(row_index)
                        row_text = row.inner_text()
                        assert "남성" in row_text, f"{label}: non-male product leaked into default male review queue: {row_text}"
                        assert "이미지 미확인" in row_text, f"{label}: review queue does not distinguish product gender tag from image verification"
                        preview_image = row.locator("img")
                        assert preview_image.count() == 1, f"{label}: review card image preview is missing"
                        assert "112px" in (preview_image.get_attribute("style") or ""), f"{label}: review image preview was not enlarged"
                        image_link = row.locator("a[data-ops-image-preview]")
                        assert image_link.count() == 1, f"{label}: explicit full-size image preview link is missing"
                        assert image_link.get_attribute("href") == preview_image.get_attribute("src"), f"{label}: full-size image link does not target the exact preview image"

                    if review_rows.count():
                        review_item = review_rows.nth(0).evaluate("""article => {
                          const image = article.querySelector('img');
                          const title = article.querySelector('strong');
                          const meta = article.querySelector('small');
                          const link = article.querySelector('a');
                          const selector = article.querySelector('select[data-ops-image-review]');
                          const parts = (meta?.textContent || '').split(' · ');
                          return {
                            id: selector?.getAttribute('data-ops-image-review'),
                            name: title?.textContent || '',
                            site: parts[0] === '판매처 미상' ? '' : (parts[0] || ''),
                            gender: parts[1] === '남성' ? 'M' : parts[1] === '여성' ? 'F' : '',
                            url: (link?.getAttribute('href') || '') === '#' ? '' : (link?.getAttribute('href') || ''),
                            image_url: image?.getAttribute('src') || ''
                          };
                        }""")
                        assert review_item["id"] and review_item["image_url"], f"{label}: review row lacks stable product/image identity"
                        import_record = {
                          "format": "majorfit-image-review-v2",
                          "reviews": [{
                            **review_item,
                            "status": "matched",
                            "reviewed_at": "2026-12-27T00:00:00Z"
                          }]
                        }
                        upload = page.locator("#opsImageReviewImportFile")
                        upload.set_input_files({
                          "name": "review.json",
                          "mimeType": "application/json",
                          "buffer": json.dumps(import_record, ensure_ascii=False).encode("utf-8")
                        })
                        import_preview = page.locator("#opsImageReviewImportPreview")
                        page.wait_for_function("""() => {
                          const text = document.querySelector('#opsImageReviewImportPreview')?.textContent || '';
                          return text.includes('검증 통과') || text.includes('가져오기 거부') || text.includes('파일을 읽지 못했습니다.');
                        }""", timeout=5000)
                        import_preview_text = import_preview.text_content() or ""
                        assert "검증 통과" in import_preview_text, f"{label}: exact image URL review import was rejected: {import_preview_text}"
                        review_storage_before_invalid_import = page.evaluate("localStorage.getItem('majorfit_ops_image_review_v1')")
                        import_record["reviews"][0]["image_url"] += "?changed=1"
                        upload.set_input_files({
                          "name": "review-tampered.json",
                          "mimeType": "application/json",
                          "buffer": json.dumps(import_record, ensure_ascii=False).encode("utf-8")
                        })
                        page.wait_for_function("""() => {
                          const text = document.querySelector('#opsImageReviewImportPreview')?.textContent || '';
                          return text.includes('가져오기 거부') || text.includes('검증 통과') || text.includes('파일을 읽지 못했습니다.');
                        }""", timeout=5000)
                        preview_text = import_preview.text_content() or ""
                        assert "가져오기 거부" in preview_text and "image_url" in preview_text, f"{label}: changed image URL was not rejected: {preview_text}"
                        assert page.evaluate("localStorage.getItem('majorfit_ops_image_review_v1')") == review_storage_before_invalid_import, f"{label}: rejected import partially changed local review state"
                    assert page.evaluate("window.__mfProductGenderAllowed('zigzag-173855135')") is False, f"{label}: female-model image mismatch was not excluded"
                    for conflicted_product_id in (
                        "ably-33244234", "ably-52568589", "ably-37275068",
                        "ably-76616854", "29cm-4278754", "wconcept-304472210",
                    ):
                        assert page.evaluate("(id) => window.__mfProductGenderAllowed(id)", conflicted_product_id) is False, f"{label}: confirmed gender-mismatched product was not excluded: {conflicted_product_id}"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-explicit-mismatch', 'mismatch')") is False, f"{label}: explicitly mismatched catalogue image was not excluded"
                    local_review_excluded = page.evaluate("""() => {
                      localStorage.setItem('majorfit_ops_image_review_v1', JSON.stringify({'test-local-review-mismatch':'mismatch'}));
                      return window.__mfProductGenderAllowed('test-local-review-mismatch', 'unverified');
                    }""")
                    assert local_review_excluded is False, f"{label}: locally reviewed mismatch was not immediately excluded"
                    page.evaluate("localStorage.removeItem('majorfit_ops_image_review_v1')")
                    assert page.evaluate("window.__mfProductGenderAllowed('test-unverified-image', 'unverified')") is True, f"{label}: unverified image was incorrectly excluded"
                    assert page.evaluate("window.__mfProductGenderAllowed('musinsa-7059357')") is True, f"{label}: valid product was incorrectly excluded"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-m-tag-female-title', 'unverified', 'M', '여성용 블라우스')") is False, f"{label}: female-only title leaked into male recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-f-tag-male-title', 'unverified', 'F', '남성용 셔츠')") is False, f"{label}: male-only title leaked into female recommendations"
                    assert page.evaluate("window.__mfProductCanOpenForGender('M', 'F', '여성용 블라우스')") is False, f"{label}: direct product-detail opening bypassed the male profile gender filter"
                    assert page.evaluate("window.__mfProductCanOpenForGender('M', 'M', '남성용 셔츠')") is True, f"{label}: valid male product detail was blocked"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-f-title-dongnam', 'unverified', 'F', '동남아 여성 원피스')") is True, f"{label}: the substring '남아' in '동남아' incorrectly excluded a women's product"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-f-tag-boy-title', 'unverified', 'F', '남아용 주니어 후드')") is False, f"{label}: a boys-only title leaked into female recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-unisex-title', 'unverified', 'M', '남녀 공용 오버핏 후드')") is True, f"{label}: explicitly unisex product was incorrectly excluded"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-generic-shared-female-title', 'unverified', 'M', '여성용 공용 블라우스')") is False, f"{label}: generic shared-use wording overrode a female-only title"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-mixed-gender-title', 'unverified', 'M', '남성 여성 공용 오버핏 후드')") is False, f"{label}: mixed-gender wording without an explicit unisex marker was accepted for male recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-mixed-gender-title-f', 'unverified', 'F', '남성 여성 공용 오버핏 후드')") is False, f"{label}: mixed-gender wording without an explicit unisex marker was accepted for female recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-en-f-title', 'unverified', 'M', 'Womens running jacket')") is False, f"{label}: English female-only title leaked into male recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-en-m-title', 'unverified', 'F', 'Mens relaxed fit shirt')") is False, f"{label}: English male-only title leaked into female recommendations"
                    assert page.evaluate("window.__mfProductGenderAllowed('test-en-unisex-title', 'unverified', 'M', 'Unisex hoodie for men and women')") is True, f"{label}: English unisex product was incorrectly excluded"
                    evidence_texts = page.evaluate("""() => ({
                      unverified: window.__mfProductEvidenceText({image_match_status:'unverified'}),
                      matched: window.__mfProductEvidenceText({image_match_status:'matched'}),
                      mismatch: window.__mfProductEvidenceText({image_match_status:'mismatch'}),
                      unclear: window.__mfProductEvidenceText({image_match_status:'unclear'})
                    })""")
                    assert "상품 사진 미검증" in evidence_texts["unverified"], f"{label}: unverified image status was not explicit"
                    assert "상품 사진 일치 확인" in evidence_texts["matched"], f"{label}: matched image evidence label missing"
                    assert "상품 사진 불일치 · 추천 제외" in evidence_texts["mismatch"], f"{label}: mismatch image warning missing"
                    assert "검토 필요" in evidence_texts["unclear"], f"{label}: unclear image review status missing"
                    evidence_scores = page.evaluate("""() => ({
                      matched: window.__mfProductEvidenceScore({image_match_status:'matched'}),
                      unverified: window.__mfProductEvidenceScore({image_match_status:'unverified'}),
                      unclear: window.__mfProductEvidenceScore({image_match_status:'unclear'}),
                      mismatch: window.__mfProductEvidenceScore({image_match_status:'mismatch'})
                    })""")
                    assert evidence_scores["matched"] > evidence_scores["unverified"] > evidence_scores["unclear"] > evidence_scores["mismatch"], f"{label}: verified image evidence ranking is incorrect: {evidence_scores}"
                    state = page.evaluate("window.__mfProductsState()")
                    assert state.get("count", 0) >= 1000, f"{label}: catalogue failed to load: {state}"
                    gender_audit = page.evaluate("window.__mfProductGenderAudit()")
                    assert gender_audit.get("total", 0) == state.get("count", 0), f"{label}: gender audit did not cover the complete loaded catalogue: {gender_audit}"
                    assert not gender_audit.get("leaked"), f"{label}: gender-tag conflicts leaked through the recommendation guard: {gender_audit}"
                    assert gender_audit.get("mixed_titles", 0) > 0 and not gender_audit.get("mixed_leaked"), f"{label}: unreviewed mixed-audience titles leaked into gendered recommendations: {gender_audit}"
                    assert page.locator("#portalView").is_visible(), f"{label}: first onboarding step is not visible"
                    hidden_state = page.locator("#detailsView").evaluate("(el) => ({className: el.className, display: getComputedStyle(el).display})")
                    assert "hidden" in hidden_state["className"].split() and hidden_state["display"] == "none", f"{label}: second step should start hidden: {hidden_state}"

                    page.locator("#toDetailsBtn").click()
                    assert page.locator("#inAgeError").inner_text().strip(), f"{label}: required age validation did not show an error"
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
                    secondary_folder = page.locator("#mfSecondaryFolder")
                    assert secondary_folder.is_visible(), f"{label}: secondary information folder is missing"
                    assert not secondary_folder.evaluate("(el) => el.open"), f"{label}: secondary information should start collapsed"
                    product_rail = page.locator("#heroTry .mf-product-strip")
                    assert product_rail.is_visible(), f"{label}: horizontal selected-product rail is missing"
                    rail_layout = product_rail.evaluate("(el) => ({flow:getComputedStyle(el).gridAutoFlow,columns:getComputedStyle(el).gridAutoColumns,scroll:el.scrollWidth,client:el.clientWidth})")
                    assert rail_layout["flow"] == "column", f"{label}: selected products must display in one horizontal row: {rail_layout}"
                    assert page.locator("#heroTry #mfAiTryOn").is_visible(), f"{label}: AI model must remain the focal hero"
                    secondary_folder.locator(":scope > summary").click()
                    assert page.locator("#resultSheetTabs").is_visible(), f"{label}: expanding secondary folder should reveal the workbook tabs"
                    scroll_cue = page.locator("#resultSheetScrollCue")
                    if label == "mobile":
                        page.wait_for_function("() => document.querySelector('#resultSheetScrollCue')?.classList.contains('is-visible')", timeout=15000)
                        assert scroll_cue.is_visible(), f"{label}: horizontal tab overflow should be discoverable"
                    else:
                        assert not scroll_cue.is_visible(), f"{label}: scroll hint should stay hidden when tabs fit"
                    assert page.locator("#resultSheetPersonal").is_visible(), f"{label}: personalized criteria should be the default sheet"
                    assert page.locator("#profileSummaryPanel").is_visible(), f"{label}: personal body and size summary should be visible on the first sheet"
                    assert not page.locator("#resultSheetToday").is_visible(), f"{label}: today's outfit must not appear below the AI image in the personal sheet"
                    page.locator('[data-result-sheet="today"]').click()
                    assert page.locator("#todayOutfitContent .hero-title").is_visible(), f"{label}: selected outfit narrative did not open in today's sheet"
                    ai_panel = page.locator("#heroTry #mfAiTryOn")
                    assert ai_panel.is_visible(), f"{label}: full-body AI try-on panel did not appear in the hero"
                    assert page.locator("#heroTry #mfAiTryOnImage").is_visible(), f"{label}: full-body profile model image is missing"
                    assert page.locator("#heroTry #mfAiTryOnImage").get_attribute("src"), f"{label}: profile model image source is empty"
                    ai_button = page.locator("#heroTry #mfAiTryOnButton")
                    ai_consent = page.locator("#heroTry #mfAiTryOnConsent")
                    assert ai_consent.is_visible() and not ai_consent.is_checked(), f"{label}: remote AI consent must be off by default"
                    assert ai_button.is_disabled(), f"{label}: AI generation must be disabled until consent"
                    ai_consent.check()
                    assert ai_button.is_enabled(), f"{label}: consenting to AI processing should enable generation"

                    # Mock Gradio's REST upload/queue endpoints. The real browser
                    # flow is exercised without contacting Hugging Face or uploading images.
                    mock_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j2ioAAAAASUVORK5CYII="
                    mocked_ai_calls = []
                    validation_call_count = {"value": 0}
                    def mock_external(route):
                        url = route.request.url
                        if url.endswith("/gradio_api/upload") and route.request.method == "POST":
                            mocked_ai_calls.append(("upload", route.request.method))
                            route.fulfill(status=200, content_type="application/json", body='["/tmp/majorfit-mock.png"]')
                        elif url.endswith("/gradio_api/call/health") and route.request.method == "POST":
                            mocked_ai_calls.append(("health", route.request.method))
                            route.fulfill(status=200, content_type="application/json", body='{"event_id":"evt-health"}')
                        elif url.endswith("/gradio_api/call/health/evt-health"):
                            route.fulfill(status=200, content_type="text/event-stream",
                                          body='event: complete\ndata: [{"ready":true}]\n\n')
                        elif url.endswith("/gradio_api/call/validate") and route.request.method == "POST":
                            validation_call_count["value"] += 1
                            mocked_ai_calls.append(("validate", route.request.method))
                            event_id = "evt-validate-" + str(validation_call_count["value"])
                            route.fulfill(status=200, content_type="application/json", body=json.dumps({"event_id": event_id}))
                        elif url.endswith("/gradio_api/call/validate/evt-validate-1"):
                            route.fulfill(status=200, content_type="text/event-stream",
                                          body='event: complete\ndata: [{"ok":true,"usable":true,"error_code":"OK","person_fraction":0.8,"has_head":true,"has_torso":true,"has_legs":true}]\n\n')
                        elif url.endswith("/gradio_api/call/validate/evt-validate-2"):
                            route.fulfill(status=200, content_type="text/event-stream",
                                          body='event: complete\ndata: [{"ok":true,"usable":false,"error_code":"NO_PERSON_DETECTED","person_fraction":0.12,"has_head":true,"has_torso":true,"has_legs":false}]\n\n')
                        elif url.endswith("/gradio_api/call/tryon") and route.request.method == "POST":
                            mocked_ai_calls.append(("tryon", route.request.method))
                            route.fulfill(status=200, content_type="application/json", body='{"event_id":"evt-tryon"}')
                        elif url.endswith("/gradio_api/call/tryon/evt-tryon"):
                            route.fulfill(status=200, content_type="text/event-stream",
                                          body='event: complete\ndata: [{"ok":true,"image":"data:image/png;base64,' + mock_png + '"}]\n\n')
                        elif route.request.method == "GET" and route.request.resource_type == "fetch":
                            route.fulfill(status=200, content_type="image/png", body=base64.b64decode(mock_png))
                        else:
                            route.abort()
                    page.route("https://**/*", mock_external)
                    model_src = page.locator("#heroTry #mfAiTryOnImage").evaluate("(el) => el.src")
                    ai_button.click()
                    page.wait_for_function(
                        "() => document.querySelector('#heroTry #mfAiTryOnImageBadge')?.textContent === 'AI TRY-ON RESULT'",
                        timeout=15000,
                    )
                    assert ("health", "POST") in mocked_ai_calls, f"{label}: mocked Gradio health endpoint was not called"
                    assert ("validate", "POST") in mocked_ai_calls, f"{label}: CPU-only full-body validation was not called before inference"
                    assert ("tryon", "POST") in mocked_ai_calls, f"{label}: mocked Gradio try-on endpoint was not called"
                    assert len([call for call in mocked_ai_calls if call[0] == "upload"]) >= 2, (
                        f"{label}: model and garment images were not uploaded through the mocked Gradio endpoint"
                    )
                    assert page.locator("#heroTry #mfAiTryOnImage").evaluate("(el) => el.src.startsWith('data:image/png') && el.complete && el.naturalWidth > 0"), (
                        f"{label}: mocked Gradio result image failed to render"
                    )

                    # Changing selected footwear invalidates the old result even
                    # though the current free model cannot render shoes.
                    shoe_changed = page.evaluate("""() => {
                      const picks = window.__mfHeroPicks || {};
                      if (!picks.shoes || !picks.shoes.product) return false;
                      const current = picks.shoes.product;
                      picks.shoes.product = Object.assign({}, current, {id: String(current.id || '') + '-signature-test'});
                      document.dispatchEvent(new CustomEvent('mf-hero-updated'));
                      return true;
                    }""")
                    if shoe_changed:
                        page.wait_for_function(
                            """(expectedModel) => {
                              const image = document.querySelector('#heroTry #mfAiTryOnImage');
                              const badge = document.querySelector('#heroTry #mfAiTryOnImageBadge');
                              return image && badge && badge.textContent === 'AGE-GROUP MODEL' && image.src === expectedModel;
                            }""",
                            arg=model_src,
                            timeout=10000,
                        )

                    # Profile edits must also retire a previously generated image.
                    page.evaluate("""() => {
                      const profile = window.__mfProfile || {};
                      window.__mfProfile = Object.assign({}, profile, {height: Number(profile.height || 175) + 1});
                      document.dispatchEvent(new CustomEvent('mf-hero-updated'));
                    }""")
                    page.wait_for_function(
                        """(expectedModel) => {
                          const image = document.querySelector('#heroTry #mfAiTryOnImage');
                          const badge = document.querySelector('#heroTry #mfAiTryOnImageBadge');
                          return image && badge && badge.textContent === 'AGE-GROUP MODEL' && image.src === expectedModel;
                        }""",
                        arg=model_src,
                        timeout=10000,
                    )
                    assert "아직 생성 전입니다" in page.locator("#heroTry #mfAiTryOnStatus").inner_text(), (
                        f"{label}: a changed profile left a stale generated image visible"
                    )

                    tryon_calls_before_invalid_profile = len([call for call in mocked_ai_calls if call[0] == "tryon"])
                    ai_button.click()
                    page.wait_for_function(
                        "() => document.querySelector('#heroTry #mfAiTryOnStatus')?.textContent.includes('다리와 발까지')",
                        timeout=15000,
                    )
                    assert len([call for call in mocked_ai_calls if call[0] == "tryon"]) == tryon_calls_before_invalid_profile, (
                        f"{label}: invalid full-body photo must be stopped before GPU inference"
                    )
                    ai_consent.uncheck()
                    assert ai_button.is_disabled(), f"{label}: withdrawing consent should disable generation"
                    page.locator("#heroTry .mf-ai-reference-details summary").click()
                    assert page.locator('#heroTry [data-outfit-visual="matched"]').is_visible(), f"{label}: collapsed product reference images did not open"
                    assert_matched_product_preview(page, label, "initial")

                    swap_button = page.locator("#heroTry [data-swap-kind]").first
                    if swap_button.count():
                        swap_kind = swap_button.get_attribute("data-swap-kind")
                        before_swap_card = page.locator('#heroTry .prod-card[data-product-card-kind="' + swap_kind + '"]').first
                        before_swap_id = before_swap_card.get_attribute("data-product-card-id")
                        swap_button.click()
                        page.wait_for_function("""(args) => {
                          const preview = document.querySelector('#heroTry [data-product-visual-kind="' + args.kind + '"]');
                          const card = document.querySelector('#heroTry .prod-card[data-product-card-kind="' + args.kind + '"]');
                          return preview && card &&
                            preview.dataset.productVisualId === card.dataset.productCardId &&
                            card.dataset.productCardId !== args.beforeId;
                        }""", arg={"kind":swap_kind,"beforeId":before_swap_id}, timeout=15000)
                        page.wait_for_function(
                            """(expectedModel) => {
                              const image = document.querySelector('#heroTry #mfAiTryOnImage');
                              const badge = document.querySelector('#heroTry #mfAiTryOnImageBadge');
                              return image && badge && badge.textContent === 'AGE-GROUP MODEL' &&
                                image.src === expectedModel;
                            }""",
                            arg=model_src,
                            timeout=15000,
                        )
                        assert "아직 생성 전입니다" in page.locator("#heroTry #mfAiTryOnStatus").inner_text(), (
                            f"{label}: changing a selected product did not invalidate the previous AI result"
                        )
                        assert_matched_product_preview(page, label, "after individual item swap")
                        page.wait_for_timeout(260)  # match the app's 220ms duplicate-action guard

                        # Lock/unlock is covered by its own control test; this suite focuses
                        # on the cross-view identity guarantee when purchasable items change.

                    page.wait_for_timeout(260)  # allow the previous outfit action guard to release
                    next_outfit = page.locator("#todayOutfitContent [data-variant-next]")
                    if next_outfit.count():
                        next_outfit.click()
                        page.wait_for_function("""() => {
                          const p = Array.from(document.querySelectorAll('#heroTry [data-product-visual-id]')).map(n => n.dataset.productVisualId + '|' + n.dataset.productVisualKind + '|' + n.dataset.productVisualImage).sort().join(';;');
                          const c = Array.from(document.querySelectorAll('#heroTry .prod-card[data-product-card-id]')).map(n => n.dataset.productCardId + '|' + n.dataset.productCardKind + '|' + n.dataset.productCardImage).sort().join(';;');
                          return p && p === c;
                        }""", timeout=15000)
                        assert_matched_product_preview(page, label, "after different outfit")

                    page.wait_for_timeout(260)
                    candidate_choice = page.locator("#todayOutfitContent [data-cand-apply-kind]").first
                    if candidate_choice.count():
                        candidate_choice.click()
                        page.wait_for_function("""() => {
                          const p = Array.from(document.querySelectorAll('#heroTry [data-product-visual-id]')).map(n => n.dataset.productVisualId + '|' + n.dataset.productVisualKind + '|' + n.dataset.productVisualImage).sort().join(';;');
                          const c = Array.from(document.querySelectorAll('#heroTry .prod-card[data-product-card-id]')).map(n => n.dataset.productCardId + '|' + n.dataset.productCardKind + '|' + n.dataset.productCardImage).sort().join(';;');
                          return p && p === c;
                        }""", timeout=15000)
                        assert_matched_product_preview(page, label, "after selecting candidate")

                    # The fit comparator lives in the wardrobe sheet, so open that sheet
                    # before interacting with the panel (it is intentionally hidden in the today sheet).
                    page.locator('[data-result-sheet="wardrobe"]').click()
                    # A single matched body/garment measurement pair is sufficient.
                    fit_panel = page.locator("#fitComparePanel")
                    fit_panel.locator("summary").click()
                    page.locator("#bodyChest").fill("98")
                    page.locator("#garmentChest").fill("56")
                    page.locator("#fitCompareBtn").click()
                    assert "가슴 여유분" in page.locator("#fitCompareResult").inner_text(), (
                        f"{label}: chest-only fit comparison should produce a result"
                    )
                    assert "허리 여유분" not in page.locator("#fitCompareResult").inner_text(), (
                        f"{label}: empty measurements should not produce fabricated fit comparisons"
                    )
                    saved_measurements = page.evaluate("() => JSON.parse(localStorage.getItem('fitcode_body_measurements_v1') || '{}')")
                    assert saved_measurements.get("bodyChest") == 98, f"{label}: measured body data was not saved locally"
                    assert saved_measurements.get("bodyWaist") is None, f"{label}: blank body measurements should remain unset"
                    page.locator('[data-result-sheet="personal"]').click()
                    chest_summary = page.locator('#bodyRatio [data-body-measurement="bodyChest"]')
                    assert chest_summary.locator(".br-bar-value").inner_text() == "98cm", (
                        f"{label}: personal summary should immediately reflect the saved chest measurement"
                    )
                    assert chest_summary.locator(".br-bar-source").inner_text() == "실측", (
                        f"{label}: a manually entered measurement must be labelled as measured"
                    )
                    hip_summary = page.locator('#bodyRatio [data-body-measurement="bodyHip"]')
                    assert hip_summary.locator(".br-bar-source").inner_text() == "추정", (
                        f"{label}: an unentered hip measurement must remain labelled as estimated"
                    )

                    page.locator('[data-result-sheet="places"]').click()
                    page.wait_for_selector("#outfitGrid .look-card", timeout=90000)
                    assert page.locator("#outfitGrid .look-card").count() >= 1, f"{label}: no place-based outfit cards rendered"
                    page.wait_for_function("""() => {
                      const badge = document.querySelector('#resultTabPlaces .result-sheet-count');
                      const count = document.querySelectorAll('#outfitGrid .look-card').length;
                      return count > 0 && badge && Number(badge.textContent) === count;
                    }""", timeout=15000)
                    assert page.locator("#outfitSection").is_visible(), f"{label}: place-based outfits did not open in their own sheet"
                    assert page.locator("#weeklyPlan").count() == 1 and not page.locator("#weeklyPlan").is_visible(), f"{label}: weekly plan should be separated from place-based outfits"
                    page.locator('[data-result-sheet="week"]').click()
                    assert page.locator("#weeklyPlan").is_visible(), f"{label}: weekly outfit planner did not open in its own sheet"
                    page.wait_for_function("""() => {
                      const badge = document.querySelector('#resultTabWeek .result-sheet-count');
                      const count = document.querySelectorAll('#weeklyGrid .weekly-day').length;
                      return count === 7 && badge && Number(badge.textContent) === count;
                    }""", timeout=15000)
                    page.locator('[data-result-sheet="tryon"]').click()
                    assert page.locator("#mfTry").is_visible(), f"{label}: photo try-on did not open in its own sheet"
                    page.locator('[data-result-sheet="personal"]').click()
                    # Verification evidence belongs to the individual product cards in the hero recommendation,
                    # not the separate lookbook cards rendered inside #outfitGrid.
                    evidence_rows = page.locator("#heroTry .prod-card .prod-checked")
                    assert evidence_rows.count() >= 1, f"{label}: individual recommended product cards must show verification evidence"
                    evidence_texts = [evidence_rows.nth(i).inner_text() for i in range(evidence_rows.count())]
                    assert any("상품 사진 미검증" in value for value in evidence_texts), f"{label}: unverified image status is not clearly disclosed on product cards: {evidence_texts}"
                    assert not page.locator("#portalView").is_visible(), f"{label}: portal remained visible after result"

                    # A male profile may show male favourites only, even when local storage contains both genders.
                    fav_bar = page.locator("#favBar")
                    fav_buttons = fav_bar.locator("[data-fav-open]")
                    expected_favourite = male_fav if profile_gender == "M" else female_fav
                    excluded_favourite = female_fav if profile_gender == "M" else male_fav
                    profile_label = "male" if profile_gender == "M" else "female"
                    assert fav_buttons.count() == 1, f"{label}: opposite-gender favourite leaked into {profile_label} profile: {fav_bar.inner_text()}"
                    assert fav_buttons.first.get_attribute("data-fav-open") == expected_favourite["url"], f"{label}: {profile_label} favourite was not retained or favourite URL changed"
                    assert excluded_favourite["name"] not in fav_bar.inner_text(), f"{label}: opposite-gender favourite title leaked into {profile_label} profile"
                    fav_buttons.first.click()
                    assert page.locator("#buyOverlay").is_visible(), f"{label}: clicking the allowed {profile_label} favourite did not open its product detail"
                    assert expected_favourite["name"] in page.locator("#buySheet").inner_text(), f"{label}: favourite detail opened a different product"
                    page.locator("#buyCancel").click()
                    assert not page.locator("#buyOverlay").is_visible(), f"{label}: favourite detail overlay did not close"

                    page.locator('[data-result-sheet="wardrobe"]').click()
                    page.locator("#wardrobe summary").click()
                    owned_top = page.locator("#wardrobeBody input[data-wid='top']")
                    owned_top.check()
                    assert owned_top.is_checked(), f"{label}: wardrobe owned-item checkbox did not persist"
                    assert "보유" in page.locator("#wardrobeBody").inner_text(), f"{label}: wardrobe budget did not update"
                    assert "구매 우선순위" in page.locator("#wardrobeBody").inner_text(), f"{label}: wardrobe-aware purchase priority missing"

                    page.wait_for_function("""() => {
                      const owned = document.querySelector('#heroTry [data-closet-visual-kind="top"]');
                      const soldCard = document.querySelector('#heroTry .prod-card[data-product-card-kind="top"]');
                      return !!owned && !soldCard;
                    }""", timeout=15000)
                    assert page.locator('#heroTry [data-closet-visual-kind="top"]').count() == 1, f"{label}: owned top missing from outfit preview"
                    assert page.locator('#heroTry .prod-card[data-product-card-kind="top"]').count() == 0, f"{label}: owned top incorrectly shown as new purchase"


                    # Price observations must be explicitly entered by the user; target-price state stays local.
                    price_button = page.locator("[data-price-watch-id]").first
                    assert price_button.count() == 1, f"{label}: no product price-record action"
                    page.once("dialog", lambda dialog: dialog.accept("59000"))
                    price_button.click()
                    page.locator('[data-result-sheet="products"]').click()
                    catalog = page.locator("#mfCatalogBrowser")
                    assert catalog.is_visible(), f"{label}: product browser did not open in the product sheet"
                    catalog_cards = page.locator("#mfCatalogGrid .mf-catalog-card")
                    initial_catalog_count = catalog_cards.count()
                    assert initial_catalog_count >= 1, f"{label}: catalogue cards were not rendered"
                    assert "개 검색" in page.locator("#mfCatalogMeta").inner_text(), f"{label}: catalogue result count missing"

                    # Search matches a real catalogue brand, and a guaranteed miss produces a clear empty state.
                    first_catalog_brand = page.locator("#mfCatalogGrid .mf-catalog-brand").first.inner_text()
                    page.locator("#mfCatalogSearch").fill(first_catalog_brand)
                    assert catalog_cards.count() >= 1, f"{label}: search could not find a visible catalogue brand"
                    page.locator("#mfCatalogSearch").fill("__majorfit_no_such_item_83__")
                    assert catalog_cards.count() == 0, f"{label}: impossible search term returned products"
                    assert "0개 검색" in page.locator("#mfCatalogMeta").inner_text(), f"{label}: empty search count was not announced"
                    page.locator("#mfCatalogReset").click()
                    assert catalog_cards.count() >= 1, f"{label}: clearing filters did not restore catalogue cards"

                    page.locator("#mfCatalogGender").select_option("M")
                    for card_index in range(catalog_cards.count()):
                        assert "남성" in catalog_cards.nth(card_index).locator(".mf-catalog-tags").inner_text(), f"{label}: gender filter leaked a non-male product"
                    page.locator("#mfCatalogKind").select_option("top")
                    for card_index in range(catalog_cards.count()):
                        assert "상의" in catalog_cards.nth(card_index).locator(".mf-catalog-tags").inner_text(), f"{label}: category filter leaked a non-top product"
                    page.locator("#mfCatalogReset").click()

                    # Sorting operates across the filtered result set, not only within the visible cards.
                    page.locator("#mfCatalogSort").select_option("price-asc")
                    sorted_prices = page.locator("#mfCatalogGrid .mf-catalog-price").evaluate_all(
                        "nodes => nodes.map(el => Number((el.textContent || '').replace(/[^0-9]/g, '')))"
                    )
                    assert sorted_prices and sorted_prices == sorted(sorted_prices), f"{label}: ascending catalogue price sort is incorrect: {sorted_prices}"

                    page.locator("#mfCatalogMinPrice").fill("10000")
                    page.locator("#mfCatalogMaxPrice").fill("50000")
                    range_prices = page.locator("#mfCatalogGrid .mf-catalog-price").evaluate_all(
                        "nodes => nodes.map(el => Number((el.textContent || '').replace(/[^0-9]/g, '')))"
                    )
                    assert range_prices and all(10000 <= price <= 50000 for price in range_prices), f"{label}: catalogue price range filter is incorrect: {range_prices}"
                    page.locator("#mfCatalogReset").click()

                    # Seller options are discovered from the loaded catalog and keep the choice after redraw.
                    seller = page.locator("#mfCatalogGrid .mf-catalog-tags span").first.inner_text()
                    page.locator("#mfCatalogSite").select_option(label=seller)
                    for card_index in range(catalog_cards.count()):
                        assert catalog_cards.nth(card_index).locator(".mf-catalog-tags span").first.inner_text() == seller, f"{label}: seller filter leaked another storefront"

                    page.locator("#mfCatalogReset").click()
                    more_catalog = page.locator("#mfCatalogMore")
                    assert more_catalog.is_visible(), f"{label}: large catalogue did not expose progressive loading"
                    before_more = catalog_cards.count()
                    more_catalog.click()
                    assert catalog_cards.count() > before_more, f"{label}: catalogue load-more did not append the next page"

                    # Favourite changes use the existing local store and toggle back without changing other entries.
                    favourite_button = page.locator("#mfCatalogGrid [data-catalog-fav-url]").first
                    favourite_url = favourite_button.get_attribute("data-catalog-fav-url")
                    original_pressed = favourite_button.get_attribute("aria-pressed")
                    original_favs = page.evaluate("JSON.parse(localStorage.getItem('fitcode_favs_v1') || '[]')")
                    favourite_button.click()
                    current_pressed = favourite_button.get_attribute("aria-pressed")
                    current_favs = page.evaluate("JSON.parse(localStorage.getItem('fitcode_favs_v1') || '[]')")
                    assert current_pressed != original_pressed, f"{label}: catalogue favourite button did not toggle"
                    assert (favourite_url in current_favs) == (current_pressed == "true"), f"{label}: catalogue favourite did not persist locally"
                    favourite_button.click()
                    restored_favs = page.evaluate("JSON.parse(localStorage.getItem('fitcode_favs_v1') || '[]')")
                    assert restored_favs == original_favs, f"{label}: toggling catalogue favourite back changed other saved favourites"

                    page.locator("#priceWatchPanel summary").click()
                    assert "59,000원" in page.locator("#priceWatchBody").inner_text(), f"{label}: manual price snapshot was not rendered"
                    page.wait_for_function("""() => {
                      const badge = document.querySelector('#resultTabProducts .result-sheet-count');
                      return badge && Number(badge.textContent) >= 1;
                    }""", timeout=15000)
                    target_button = page.locator("[data-price-watch-target]").first
                    page.evaluate("""() => {
                      const key = 'fitcode_price_watch_v1';
                      const all = JSON.parse(localStorage.getItem(key) || '{}');
                      const id = Object.keys(all)[0];
                      const item = all[id];
                      item.history = [
                        {date:'2026-12-01', price:65000},
                        {date:'2026-12-10', price:62000},
                        {date:'2026-12-27', price:59000}
                      ];
                      item.price = 59000;
                      item.checkoutHistory = [{date:'2026-12-27',totalPrice:59000}];
                      item.comparisonKey = 'brand-model-black-medium';
                      item.bundleSelected = true;
                      item.purchasePlanned = true;
                      item.purchaseMonth = new Date().getFullYear() + '-' + String(new Date().getMonth()+1).padStart(2,'0');
                      localStorage.setItem('fitcode_monthly_purchase_limit_v1','100000');
                      all['comparison-test'] = {
                        id:'comparison-test', name:item.name, url:'https://example.com/item',
                        site:'테스트 판매처', price:61000, history:[{date:'2026-12-27',price:61000}], comparisonKey:'brand-model-black-medium', checkoutHistory:[{date:'2026-12-27',totalPrice:61500}]
                      };
                      localStorage.setItem('fitcode_bundle_rules_v1', JSON.stringify({
                        [item.site]: {shippingFee:'5000',freeShippingThreshold:'',discount:'0'},
                        '테스트 판매처': {shippingFee:'5000',freeShippingThreshold:'60000',discount:'0'}
                      }));
                      localStorage.setItem(key, JSON.stringify(all));
                    }""")
                    page.once("dialog", lambda dialog: dialog.accept("60000"))
                    target_button.click()
                    price_text = page.locator("#priceWatchBody").inner_text()
                    assert "목표가 도달" in price_text, f"{label}: target price threshold was not applied"
                    assert "관측 최저가" in price_text, f"{label}: observed low price missing"
                    assert "기록상 최저가권" in price_text, f"{label}: purchase timing signal was not rendered"
                    assert "최종 결제액 비교" in price_text and "테스트 판매처" in price_text, f"{label}: confirmed identical-product checkout comparison was not rendered"
                    assert "판매처 묶음 구매 계산기" in price_text, f"{label}: seller bundle calculator was not rendered"
                    assert "구매 의사결정 우선순위" in price_text, f"{label}: purchase decision engine was not rendered"
                    assert "구매 검토 우선" in price_text, f"{label}: target-price and low-price signals did not raise purchase priority"
                    assert "내 구매 실행 계획" in price_text and "예상 합계" in price_text, f"{label}: spending plan total was not rendered"
                    assert "구매 계획" in price_text, f"{label}: per-item purchase plan selection missing"
                    assert "월별 지출 배분" in price_text and "월 구매 한도" in price_text, f"{label}: monthly spending allocation was not rendered"
                    assert "월 한도 초과" not in price_text, f"{label}: monthly limit warning appeared below the configured limit"
                    month_select = page.locator("[data-purchase-month]").first
                    next_month = month_select.locator("option").nth(1).get_attribute("value")
                    month_select.select_option(value=next_month)
                    saved_month = page.evaluate("""() => {
                      const all = JSON.parse(localStorage.getItem('fitcode_price_watch_v1') || '{}');
                      return Object.values(all).find(x => x.purchasePlanned === true)?.purchaseMonth || '';
                    }""")
                    assert saved_month == next_month, f"{label}: selected purchase month was not persisted"
                    page.locator("[data-monthly-purchase-limit]").fill("50000")
                    page.locator("[data-monthly-purchase-limit]").dispatch_event("change")
                    assert "월 한도 초과" in page.locator("#priceWatchBody").inner_text(), f"{label}: monthly spending limit warning was not applied"
                    assert "무료배송 적용" in price_text and "61,000원" in price_text, f"{label}: free-shipping threshold was not applied to seller bundle total"
                    assert "최저 예상액" in price_text, f"{label}: lowest complete seller basket was not identified"
                    assert "최근 최종 결제액" in price_text and "59,000원" in price_text, f"{label}: saved checkout total was not rendered"
                    checkout_button = page.locator("[data-checkout-total]").first
                    checkout_dialog_values = iter(["60000", "3000", "5000"])
                    checkout_dialog_handler = lambda dialog: dialog.accept(next(checkout_dialog_values))
                    page.on("dialog", checkout_dialog_handler)
                    checkout_button.click()
                    checkout_text = page.locator("#priceWatchBody").inner_text()
                    assert "58,000원" in checkout_text, f"{label}: item + shipping - discount total was not calculated"
                    assert "상품 60,000원 + 배송 3,000원 − 할인 5,000원" in checkout_text, f"{label}: checkout cost breakdown was not rendered"
                    assert not errors, f"{label}: uncaught browser errors: {errors}"
                    print(f"PASS {label}: catalogue {state['count']:,}, validation, 2-step flow, wardrobe and outfit cards")
                    context.close()

                pwa = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="allow")
                page = pwa.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.route("**/*", block_external)
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_function("() => window.__mfProductsState && window.__mfProductsState().state === 'ready'", timeout=90000)
                page.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.ready.then(r => !!r.active)", timeout=90000)
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("() => !!navigator.serviceWorker.controller", timeout=90000)
                page.wait_for_function("() => window.__mfProductsState && window.__mfProductsState().state === 'ready'", timeout=90000)
                pwa.set_offline(True)
                page.reload(wait_until="domcontentloaded", timeout=30000)
                page.wait_for_function("() => window.__mfProductsState && window.__mfProductsState().state === 'ready'", timeout=90000)
                offline_state = page.evaluate("window.__mfProductsState()")
                assert offline_state.get("count", 0) >= 1000, f"PWA offline catalogue unavailable: {offline_state}"
                assert page.locator("#portalView").is_visible(), "PWA offline reload did not show the app"
                assert not errors, f"PWA: uncaught browser errors: {errors}"
                print(f"PASS PWA offline: cached catalogue {offline_state['count']:,}")
                pwa.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
