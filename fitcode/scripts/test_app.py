#!/usr/bin/env python3
"""Fast, dependency-free regression checks for the MAJORFIT static app."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from validate_products import metadata_count_valid, validate
from audit_product_urls import probe, select_batch, expand_product_triage, audit_batch
from validate_price_history import validate_history
from prepare_image_review_patch import prepare as prepare_image_review_patch, PackageError
from rollback_image_review_patch import rollback as rollback_image_review_patch, RollbackError
from record_image_review_approval import record_decision as record_image_review_decision, verify_audit as verify_image_review_audit, ApprovalError
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
SW = ROOT / "sw.js"
CSS = ROOT / "assets" / "majorfit-editorial.css"
AI_TRYON_JS = ROOT / "assets" / "majorfit-ai-tryon.js"
AI_TRYON_CSS = ROOT / "assets" / "majorfit-ai-tryon.css"


class AppParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.ids: list[str] = []
        self.scripts: list[tuple[str, str]] = []
        self._script_type = ""
        self._script_src = ""
        self._script_data: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        element_id = values.get("id")
        if element_id:
            self.ids.append(element_id)
        if tag.lower() == "script":
            self._script_type = values.get("type", "") or ""
            self._script_src = values.get("src", "") or ""
            self._script_data = []

    def handle_data(self, data: str) -> None:
        if self._script_type is not None and not self._script_src:
            self._script_data.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            if not self._script_src and self._script_type != "application/ld+json":
                self.scripts.append((self._script_type, "".join(self._script_data)))
            self._script_type = ""
            self._script_src = ""
            self._script_data = []


def main() -> int:
    source = INDEX.read_text(encoding="utf-8")
    assert "<noscript>" in source and "브라우저에서 JavaScript를 켜 주세요" in source, "users without JavaScript need a clear accessible fallback message"
    # Store search links must use the requested clothing category, not one shared look-level query.
    shop_helper_start = source.index("function isHttpUrl(u) {")
    shop_helper_end = source.index("\n  function platformLabel", shop_helper_start)
    shop_helpers = source[shop_helper_start:shop_helper_end]
    shop_search_cases = r"""
const CFG = {links:{}, searchUrlTemplates:{
  naver:"https://search.naver.com/search.naver?query={query}",
  coupang:"https://www.coupang.com/np/search?q={query}"
}};
const ITEM_LOOK_KEY = {outer:"아우터",top:"상의",bottom:"하의",shoes:"신발"};
const GENDER_KO = {M:"남성",F:"여성"};
const SEASON_KO = {winter:"겨울"};
const currentProfile = {gender:"M"};
function activeSeason(){return "winter";}
""" + shop_helpers + r"""
const look = {
  id:"test-winter-look",
  baseQuery:"남성 겨울 롱패딩 터틀넥 기모 슬랙스",
  baseCoupangQuery:"남성 롱패딩",
  items:{
    "아우터":"블랙 롱패딩 또는 캐시미어 롱코트",
    "상의":"블랙 터틀넥/메리노울 니트",
    "하의":"블랙 기모 울 슬랙스 (32)",
    "신발":"블랙 방수 레더 부츠 또는 첼시부츠"
  }
};
function decodedQuery(platform,kind){
  const target=shopTarget(platform,look,null,kind);
  const key=platform==="coupang"?"q":"query";
  return new URL(target.url).searchParams.get(key) || "";
}
const expected={
  outer:["남성","겨울","블랙","롱패딩"],
  top:["남성","겨울","블랙","터틀넥"],
  bottom:["남성","겨울","블랙","슬랙스"],
  shoes:["남성","겨울","블랙","부츠"]
};
const seen=[];
for(const [kind,tokens] of Object.entries(expected)){
  const query=decodedQuery("naver",kind);
  seen.push(query);
  for(const token of tokens){
    if(!query.includes(token)) throw new Error(kind+" query missing "+token+": "+query);
  }
}
if(new Set(seen).size!==4) throw new Error("category links still share a query: "+seen.join(" | "));
const coupang=decodedQuery("coupang","shoes");
if(!coupang.includes("블랙")||!coupang.includes("부츠")||!coupang.includes("겨울")){
  throw new Error("Coupang link did not use the item-specific query: "+coupang);
}
const custom=shopTarget("naver",look,"남성 겨울 액세서리","accessory");
if(!new URL(custom.url).searchParams.get("query").includes("액세서리")){
  throw new Error("explicit custom query was overridden");
}
const fallback=shopTarget("naver",{id:"missing",baseQuery:"남성 겨울 롱코트"},null,"outer");
if(!new URL(fallback.url).searchParams.get("query").includes("롱코트")){
  throw new Error("look-level fallback failed when item data was absent");
}
CFG.links[look.id]={naverUrl:"https://partner.example/item"};
const affiliate=shopTarget("naver",look,null,"shoes");
if(!affiliate.affiliate||affiliate.url!=="https://partner.example/item"){
  throw new Error("existing affiliate product link was changed");
}
"""
    shop_test = subprocess.run(
        ["node", "-e", shop_helpers + "\n" + shop_search_cases],
        capture_output=True, text=True
    )
    assert shop_test.returncode == 0, shop_test.stderr
    assert "shopTarget(p, look, queryOverride, kind)" in source
    assert "function shopTarget(platform, look, queryOverride, kind)" in source


    # Product browser filter/sort regressions (pure local functions; no browser/network required).
    catalog_helper_start = source.index("function catalogFilterProducts(")
    catalog_helper_end = source.index("\n  let catalogVisibleCount", catalog_helper_start)
    catalog_helpers = source[catalog_helper_start:catalog_helper_end]
    catalog_cases = r"""
const products = [
  {id:"a",kind:"outer",gender:"M",brand:"브랜드A",name:"울 코트",color:"블랙",site:"무신사",price:120000},
  {id:"b",kind:"top",gender:"F",brand:"브랜드B",name:"니트 가디건",color:"아이보리",site:"에이블리",price:39000},
  {id:"c",kind:"shoes",gender:"M",brand:"브랜드C",name:"러닝화",color:"화이트",site:"무신사",price:89000},
  {id:"d",kind:"bottom",gender:"F",brand:"브랜드D",name:"와이드 팬츠",color:"블랙",site:"테무",price:19000},
  {id:"e",kind:"top",gender:"M",brand:"브랜드E",name:"블랙 니트",color:"블랙",site:"테무",price:29000}
];
const assert = (value, message) => { if(!value) throw new Error(message); };
assert(catalogFilterProducts(products,{query:"블랙"}).length===3,"search must match product name/color");
assert(catalogFilterProducts(products,{kind:"top",gender:"M"}).map(x=>x.id).join(",")==="e","category and gender filters must combine");
assert(catalogFilterProducts(products,{site:"무신사",minPrice:"80000",maxPrice:"130000"}).map(x=>x.id).join(",")==="a,c","seller and price filters must combine");
assert(catalogFilterProducts(products,{minPrice:"50000",maxPrice:"100000"}).length===1,"numeric price range must work");
assert(catalogFilterProducts(products,{minPrice:"100000",maxPrice:"10"}).length===0,"invalid price range must return no matches");
assert(catalogSortProducts(products,"price-asc").map(x=>x.id).join(",")==="d,e,b,c,a","ascending price sort must work");
assert(catalogSortProducts(products,"price-desc").map(x=>x.id).join(",")==="a,c,b,e,d","descending price sort must work");
assert(catalogSortProducts(products,"name")[0].id==="a","name sort must use Korean locale");
assert(catalogSortProducts(products,"source").map(x=>x.id).join(",")==="a,b,c,d,e","default sort must preserve catalogue order");
assert(products.map(x=>x.id).join(",")==="a,b,c,d,e","sorting must not mutate catalogue input");
"""
    catalog_test = subprocess.run(
        ["node", "-e", catalog_helpers + "\n" + catalog_cases],
        capture_output=True, text=True
    )
    assert catalog_test.returncode == 0, catalog_test.stderr
    for required in (
        'id="resultSheetProductsContent"',
        "function catalogFilterProducts(",
        "function catalogSortProducts(",
        "function initCatalogBrowser()",
        "function renderCatalogBrowser()",
        'id="mfCatalogSearch"',
        'id="mfCatalogKind"',
        'id="mfCatalogGender"',
        'id="mfCatalogSite"',
        'id="mfCatalogMinPrice"',
        'id="mfCatalogMaxPrice"',
        'id="mfCatalogMore"',
        "mf-catalog-grid",
        "mf-catalog-disclaimer",
    ):
        assert required in source, f"product browser element or behavior missing: {required}"
    catalog_css = CSS.read_text(encoding="utf-8")
    for required in (".mf-catalog-browser", ".mf-catalog-filter-grid", ".mf-catalog-grid", ".mf-catalog-card", "@media(max-width:600px)"):
        assert required in catalog_css, f"product browser stylesheet missing: {required}"
    assert "initCatalogBrowser();" in source
    assert "function getStoredBodyMeasurements()" in source
    assert "function syncBodyRatioMeasurementRows(measurements)" in source
    assert "br-bar-source" in source
    assert "fitcode_body_measurements_v1" in source
    assert "function productColorLabel(product)" in source and "색상 미확인" in source, "missing catalogue colours must be disclosed rather than guessed"

    # Full-body AI try-on is a genuine remote inference flow, not the product tile board
    # and not the local CSS overlay used by the optional personal-photo tool.
    assert 'assets/fitcode-trend-sync.js?v=round92-trend-sync' in source
    assert 'assets/majorfit-ai-tryon.js?v=round87-hero-folders' in source
    assert 'assets/majorfit-ai-tryon.css?v=round87-hero-folders' in source
    assert AI_TRYON_JS.is_file() and AI_TRYON_CSS.is_file()
    ai_js = AI_TRYON_JS.read_text(encoding="utf-8")
    ai_css = AI_TRYON_CSS.read_text(encoding="utf-8")
    assert "https://monk7-vtryon-a.hf.space" in ai_js
    assert "/gradio_api/upload" in ai_js and "form.append('files'" in ai_js
    assert "new File([blob]" in ai_js and "new FormData()" in ai_js
    assert "/gradio_api/call/" in ai_js and "event_id" in ai_js
    assert "function profileFingerprint()" in ai_js
    assert "['top', 'outer', 'bottom', 'shoes']" in ai_js, "shoe changes must invalidate a stale try-on result"
    assert "fitcode_body_measurements_v1" in ai_js, "saved body measurements must invalidate old try-on output"
    assert "getReader()" in ai_js and "TextDecoder()" in ai_js, "Gradio SSE must be consumed incrementally"
    assert "timeoutMs = Math.min(540000, 90000 + garments.length * 150000)" in ai_js
    assert "동의를 해제해 진행 중인 AI 서버 요청을 중단했습니다." in ai_js
    assert "callGradio('health', []" in ai_js
    assert "callGradio('validate', [personRef]" in ai_js
    assert "validation.usable !== true" in ai_js
    assert "function personValidationMessage(validation)" in ai_js
    assert "validation.has_legs === false" in ai_js
    assert "기준 전신 사진 확인 중" in ai_js
    assert "callGradio('tryon', [" in ai_js
    assert "{ path: paths[0], meta: { _type: 'gradio.FileData' } }" in ai_js
    assert "cdn.jsdelivr.net" not in ai_js, "do not depend on a runtime third-party JS CDN"
    ordered_payload = [
        "personRef",
        "garmentRef",
        "garment.category",
        "isWorn",
        "'majorfit-' + requestId + '-' + garment.kind",
        "20,",
        "2.5,",
        "42"
    ]
    positions = [ai_js.index(item, ai_js.index("callGradio('tryon', [")) for item in ordered_payload]
    assert positions == sorted(positions), "Gradio API payload order no longer matches app.py inputs"
    assert "event.event === 'complete'" in ai_js and "event.event === 'error'" in ai_js
    assert "garment.category" in ai_js and "20," in ai_js
    assert "window.__mfAiTryOnModelImage" in ai_js
    assert "mfAiTryOnConsent" in ai_js and "mfAiGarmentWorn" in ai_js
    assert "mfPhotoInput" not in ai_js, "user-uploaded personal photos must not be forwarded to remote AI"
    assert "data:image" in ai_js, "AI client must accept generated image data URIs"
    assert "mf-ai-tryon-frame" in ai_css and "mf-ai-tryon-button" in ai_css
    ai_syntax = subprocess.run(["node", "--check", str(AI_TRYON_JS)], capture_output=True, text=True)
    assert ai_syntax.returncode == 0, ai_syntax.stderr
    assert 'id="mfAiTryOn"' in source and 'id="mfAiTryOnImage"' in source
    assert 'id="mfAiTryOnConsent"' in source and 'id="mfAiTryOnButton"' in source
    assert "신발은 이 무료 엔진의 지원 범위가 아니므로" in ai_js or "신발은" in source
    assert "round87-hero-folders" in source
    assert "v42-round94-free-feedback" in SW.read_text(encoding="utf-8")
    assert 'id="mfSecondaryFolder"' in source and 'class="mf-secondary-folder"' in source
    assert 'class="hero-products mf-product-strip"' in source
    assert 'class="mf-look-folder"' in source
    assert "AI 모델이 입은 상품" in source

    # Launch copy and share metadata must describe the real product value without overclaiming.
    for required in (
        'id="portalIntakeTitle">나를 가장 잘 아는<br><span>AI 스타일리스트</span>',
        '체형·취향·예산과 내 옷장을 고려해 코디와 실제 상품을 연결합니다.',
        '<title>MAJORFIT Style | 메이저핏 체형 맞춤 AI 스타일리스트</title>',
        'content="MAJORFIT Style · 메이저핏"',
        '나를 가장 잘 아는 AI 스타일리스트',
        '체형·취향·예산에 맞춘 코디부터 실제 상품, 옷장 활용과 핏 기록까지.',
        '2027-01-02 · AI94',
        '2027-01-02-round94-free-feedback',
    ):
        assert required in source, f"launch value proposition or share metadata missing: {required}"
    assert 'v42-round94-free-feedback' in SW.read_text(encoding="utf-8")

    # Public feedback must clearly disclose visibility and avoid requesting personal/body data.
    feedback_url = "https://github.com/tobby5300-dev/koseu-app/issues/new?template=majorfit-feedback.yml"
    assert feedback_url in source and "서비스 피드백" in source
    assert "공개 GitHub 이슈" in source and "개인정보·키·몸무게·사진은 적지 마세요." in source
    feedback_template = ROOT.parent / ".github" / "ISSUE_TEMPLATE" / "majorfit-feedback.yml"
    assert feedback_template.is_file(), "public feedback issue form template is missing"
    feedback_text = feedback_template.read_text(encoding="utf-8")
    for field in ("used_features", "outfit_match", "product_info", "size_fit", "feedback_detail", "priorities", "revisit"):
        assert f"id: {field}" in feedback_text, f"feedback form field missing: {field}"
    assert "이 글은 공개 GitHub 이슈로 등록되어 누구나 볼 수 있습니다." in feedback_text
    assert "키·몸무게" in feedback_text and "사진" in feedback_text

    parser = AppParser()
    parser.feed(source)

    duplicates = sorted({value for value in parser.ids if parser.ids.count(value) > 1})
    assert not duplicates, f"duplicate HTML ids: {duplicates}"

    portal_start = source.index('id="portalView"')
    details_start = source.index('id="detailsView"')
    first_step = source[portal_start:details_start]
    second_step = source[details_start:source.index('id="resultView"')]
    for required in ("inAge", "inHeight", "inWeight", "toDetailsBtn", "portalBudgetChips"):
        assert f'id="{required}"' in first_step, f"first step missing {required}"
    for forbidden in ("portalOccChips", "portalTasteChips", "mfPhotoInput"):
        assert f'id="{forbidden}"' not in first_step, f"{forbidden} leaked into first step"
    for required in ("portalOccChips", "portalTasteChips", "mfPhotoInput", "calcBtn", "skipDetailsBtn", "detailsBackBtn"):
        assert f'id="{required}"' in second_step, f"second step missing {required}"

    for token in (
        "function showIntakeStep",
        "function renderResultNow",
        "function sizeFitEvidence",
        "function sizeFitEvidenceText",
        "function renderWardrobe",
        "function loadProducts",
    ):
        assert token in source, f"expected app behavior missing: {token}"

    assert "윤곽은 키와 BMI를 바탕으로 그린 참고 실루엣입니다." in source
    assert "직접 입력한 값이 있으면 ‘실측’" in source
    assert "반복 경향을 판단하기에는 기록이 아직 부족합니다" in source
    assert "buy-fit-evidence" in CSS.read_text(encoding="utf-8")
    assert ".portal.hidden{display:none!important}" in CSS.read_text(encoding="utf-8")
    sw_source = SW.read_text(encoding="utf-8")
    assert "round84" in source and "round84" in sw_source
    assert "v42-round94-free-feedback" in sw_source, "hero layout changes must invalidate the cached app shell"
    assert 'id="resultSheetTabs"' in source and 'data-result-sheet="personal"' in source
    expected_result_sheets = {
        "personal": "맞춤 기준",
        "today": "오늘의 코디",
        "places": "자리별 코디",
        "week": "이번 주 코디 계획",
        "tryon": "사진 입혀보기",
        "products": "상품·가격",
        "wardrobe": "옷장·핏 기록",
    }
    for key, label in expected_result_sheets.items():
        assert f'data-result-sheet="{key}"' in source, f"missing result tab: {label}"
    for panel_id in ("resultSheetPersonal","resultSheetToday","resultSheetPlaces","resultSheetWeek","resultSheetTryOn","resultSheetProducts","resultSheetWardrobe"):
        assert f'id="{panel_id}"' in source, f"missing result sheet panel {panel_id}"
    assert "function initResultSheets()" in source and "function setResultSheet(name, focusTab)" in source
    assert "move('weeklyPlan','resultSheetWeekContent')" in source, "weekly plan must move to its own sheet"
    assert "move('outfitSection','resultSheetPlacesContent')" in source, "place-based outfit list must have its own sheet"
    assert "todayOutfitTarget.innerHTML = todayOutfitHtml" in source, "today's selected outfit summary must be separate from the matched-product preview"
    assert "todayOutfitTarget.querySelectorAll('[data-variant-next]')" in source
    assert "todayOutfitTarget.querySelectorAll('[data-cand-kind]')" in source
    css_source = CSS.read_text(encoding="utf-8")
    assert ".result-sheet-tabs" in css_source
    assert ".result-sheet-panel[hidden]{display:none!important}" in css_source
    assert ".result-sheet-count" in css_source and ".result-sheet-scroll-cue.is-visible" in css_source

    # The hero preview must be sourced from the exact product objects rendered in the cards.
    hero_start = source.index("function renderHero(")
    hero_end = source.index("\n  let quickEls", hero_start)
    hero_source = source[hero_start:hero_end]
    for required in (
        'data-outfit-visual="matched"',
        "data-product-visual-id",
        "data-product-visual-image",
        "data-product-card-id",
        "data-product-card-image",
        "판매 상품 그대로 구성한 착장",
    ):
        assert required in hero_source, f"matched outfit preview missing: {required}"
    assert 'id="aiLookImg"' not in hero_source, "the unrelated fixed AI reference image must not be presented as the selected outfit"
    assert "AI 생성 참고 이미지" not in hero_source, "the hero must not label an unrelated static image as the purchased outfit"
    matched_css = CSS.read_text(encoding="utf-8")
    for required in (".mf-outfit-preview", ".mf-op-grid", ".mf-op-item", ".mf-op-image", "#heroTry .prod-card>img"):
        assert required in matched_css, f"matched outfit preview style missing: {required}"

    assert "function refreshResultSheetCounts()" in source
    assert "function updateResultSheetScrollCue()" in source
    assert "scheduleResultSheetRefresh" in source
    assert "products-ably" in sw_source and "products-temuali" in sw_source
    assert "상품별 가격·재고 실시간 검증 아님" in source
    assert "function productEvidenceText" in source and "개별 확인 기록 없음" in source
    assert ".prod-image-fallback" in source and "상품 이미지 확인 필요" in source
    assert "image_match_status" in source and "개별 검증 현황" in source
    assert "function productEvidenceScore" in source
    # Product-card controls use native buttons, without nesting them inside a button wrapper.
    assert "return '<article class=\"prod-card\" role=\"group\" aria-label=\"추천 상품 카드\" data-product-card-id=\"'" in source
    assert "return '<button type=\"button\" class=\"prod-card\"" not in source
    assert "'<button type=\"button\" class=\"fav-star" in source
    assert "aria-pressed=\"'+(favOn?'true':'false')+'" in source
    assert "'<button type=\"button\" class=\"prod-buy\" data-buy-kind=\"'+x[0]+'\">" in source
    for token in ('data-price-watch-id="', 'data-size-fit="small"', 'data-product-check-id="', 'data-product-feedback="like"', 'class="swap-btn"', 'class="lock-btn'):
        assert token in source, f"missing native product action: {token}"
    assert "btn.addEventListener('keydown',recordPrice)" not in source
    assert "btn.addEventListener('keydown',saveFit)" not in source
    assert "btn.addEventListener('keydown',applyFeedback)" not in source
    assert ".prod-card button:focus-visible" in source
    assert "const g = p && p.gender === 'F' ? 'f' : 'm';" in source, "lookbook image gender must follow the active profile, not a template ID"
    assert "productEvidenceScore(x)" in source
    assert "function evidenceAgeDays(value, nowMs)" in source
    assert "function productEvidenceFreshness(prod, nowMs)" in source
    assert "priceAge <= 7 ? 2 : priceAge <= 30 ? 0 : -2" in source
    assert "stockAge <= 1 ? 2 : stockAge <= 3 ? 0 : -3" in source
    assert "urlAge <= 7 ? 3 : urlAge <= 30 ? 0 : -2" in source
    assert "imageAge <= 180 ? 1 : imageAge <= 365 ? 0 : -1" in source
    assert "else if (match === 'unclear') score -= 8" in source
    assert "window.__mfProductEvidenceFreshness" in source and "오래된 기록 · 재확인 필요" in source
    assert "function productTitleGenderAmbiguous(product)" in source and "mixedTitleAudience && imageMatch !== 'matched'" in source, "mixed-audience listings must await a visual gender-image match before gendered recommendation"

    assert "window.__mfProductEvidenceScore" in source
    assert "locallyReviewedMismatch" in source and "localReviews[id] === 'mismatch'" in source

    # Execute the real gender-title and image-review helpers against both profile directions.
    helper_start = source.index("function productTitleGenderConflict(product) {")
    helper_end = source.index("\n  window.__mfProductGenderAllowed", helper_start)
    gender_helper = source[helper_start:helper_end]
    gender_cases = r"""
const PRODUCT_GENDER_IMAGE_EXCLUSIONS = {};
let REAL_PRODUCTS = [];
global.window = {localStorage:{getItem:() => null}};
const cases = [
  [{gender:"M", name:"여성 오버핏 코트"}, true],
  [{gender:"M", name:"남성 울 코트"}, false],
  [{gender:"F", name:"남성 울 코트"}, true],
  [{gender:"F", name:"여성 울 코트"}, false],
  [{gender:"M", name:"남녀공용 여성 오버핏 코트"}, false],
  [{gender:"F", name:"Unisex women and men jacket"}, false]
];
for (const [product, expected] of cases) {
  if (productTitleGenderConflict(product) !== expected) {
    throw new Error("gender conflict regression: " + JSON.stringify(product));
  }
}
const maleUnverified = {id:"male-unverified", gender:"M", kind:"top", image_match_status:"unverified", name:"남성 니트"};
const maleMatched = {id:"male-matched", gender:"M", kind:"top", image_match_status:"matched", name:"남성 셔츠"};
REAL_PRODUCTS = [maleUnverified, maleMatched];
if (productGenderImageAllowed(maleUnverified) !== false) {
  throw new Error("unverified male image remained eligible despite a reviewed match in the same category");
}
if (productGenderImageAllowed(maleMatched) !== true) {
  throw new Error("reviewed matched male image was incorrectly excluded");
}
const femaleUnverified = {id:"female-unverified", gender:"F", kind:"top", image_match_status:"unverified", name:"여성 니트"};
REAL_PRODUCTS = [femaleUnverified];
if (productGenderImageAllowed(femaleUnverified) !== true) {
  throw new Error("fallback should preserve availability when no reviewed match exists for that category");
}
"""
    gender_test = subprocess.run(
        ["node", "-e", "global.window = {localStorage:{getItem:() => null}};\n" + gender_helper + "\n" + gender_cases],
        capture_output=True, text=True
    )
    assert gender_test.returncode == 0, gender_test.stderr

    # Personal size references must flow into the unified product-card and buy-sheet size label.
    size_for_start = source.index("function sizeFor(kind, ev, site) {")
    size_for_end = source.index("\n  function personalAdvice", size_for_start)
    size_for_helper = source[size_for_start:size_for_end]
    size_for_cases = r"""
const LOVED_TOPS = ["S","M","L","XL","2XL"];
const currentProfile = {lovedTop:"M",lovedBottom:"32"};
""" + size_for_helper + r"""
const top = sizeFor("top",{topLabel:"100 (L)",bottomLabel:"32~33"},"무신사");
if(!top.includes("개인 기준 상의 M 우선 확인") || !top.includes("체형 추정 100 (L)") || !top.includes("브랜드별 실측 비교")){
  throw new Error("the usual well-fitting top size must appear beside the body estimate");
}
const bottom = sizeFor("bottom",{topLabel:"100 (L)",bottomLabel:"30~31"},"무신사");
if(!bottom.includes("개인 기준 하의 32인치 우선 확인") || !bottom.includes("체형 추정 30~31인치")){
  throw new Error("the usual well-fitting bottom size must appear beside the body estimate");
}
const shoes = sizeFor("shoes",{topLabel:"100 (L)",bottomLabel:"30~31"},"무신사");
if(shoes.includes("개인 기준")) throw new Error("top/bottom preferences must not alter shoe guidance");
currentProfile.lovedTop = "";
currentProfile.lovedBottom = "";
const plain = sizeFor("top",{topLabel:"105 (XL)"},"무신사");
if(plain!=="105 (XL)") throw new Error("no saved preference must preserve the existing estimate");
currentProfile.lovedTop = "L";
const overseas = sizeFor("top",{topLabel:"100 (L)"},"테무");
if(!overseas.includes("개인 기준 상의 L 우선 확인") || !overseas.includes("상세 실측·사이즈표 확인")){
  throw new Error("overseas seller sizing caution must coexist with personal references");
}
"""
    size_for_test = subprocess.run(
        ["node", "-e", size_for_cases],
        capture_output=True, text=True
    )
    assert size_for_test.returncode == 0, size_for_test.stderr
    assert "'개인 기준 ' + personal + ' 우선 확인 · 체형 추정 ' + base" in source
    assert "escHtml(pick.sizeLabel)" in source, "product cards must show the unified size label"
    assert "const sizeLabel = overrideSize || pick.sizeLabel;" in source, "buy sheet must reuse the same unified size label"

    # Fit feedback controls must have high-contrast labels and expose the saved choice accessibly.
    assert ".fit-signal button[aria-pressed=\"true\"]{background:#24231f!important;color:#fff!important" in source
    assert ".fit-signal button:focus-visible{outline:3px solid #1f5fae!important" in source
    assert ".fit-signal-note{flex:0 0 100%;font-size:11px;line-height:1.5;color:#49443a;font-weight:650}" in source
    assert "const sizeFitRecord = getSizeFitLogs().filter(function(row){return row.id===prod.id&&row.profileKey===currentFitProfileKey();}).slice(-1)[0];" in source
    assert "aria-pressed=\"'+(sizeFitValue==='small'?'true':'false')+'\"" in source
    assert "aria-pressed=\"'+(sizeFitValue==='good'?'true':'false')+'\"" in source
    assert "aria-pressed=\"'+(sizeFitValue==='large'?'true':'false')+'\"" in source

    # Fresh, user-confirmed availability must influence local product recommendations only.
    availability_start = source.index("function getProductChecks()")
    availability_end = source.index("function renderProductChecks()", availability_start)
    availability_helpers = source[availability_start:availability_end]
    availability_cases = r"""
global.window = {};
const store = new Map();
global.localStorage = {
  getItem:key => store.has(key) ? store.get(key) : null,
  setItem:(key,value) => store.set(key,String(value)),
  removeItem:key => store.delete(key)
};
const STORE_PRODUCT_CHECKS = "fitcode_product_checks_v1";
""" + availability_helpers + r"""
const product = {id:"sku-available"};
const put = record => localStorage.setItem(STORE_PRODUCT_CHECKS,JSON.stringify({"sku-available":record}));
if(localProductStatusScore(product)!==0) throw new Error("no manual status record must remain neutral");
put({status:"pending",checkedAt:new Date().toISOString()});
if(localProductStatusScore(product)!==0) throw new Error("pending checks must remain neutral");
put({status:"available",checkedAt:new Date().toISOString()});
if(localProductStatusScore(product)!==20) throw new Error("fresh user-confirmed availability must be preferred");
put({status:"soldout",checkedAt:new Date().toISOString()});
if(localProductStatusScore(product)!==-1000) throw new Error("fresh user-confirmed sold-out items must be strongly demoted");
put({status:"linkerror",checkedAt:new Date().toISOString()});
if(localProductStatusScore(product)!==-1000) throw new Error("fresh user-confirmed broken links must be strongly demoted");
put({status:"soldout",checkedAt:new Date(Date.now()-15*86400000).toISOString()});
if(localProductStatusScore(product)!==0) throw new Error("old status records must not suppress recommendations");
put({status:"soldout",checkedAt:new Date(Date.now()+86400000).toISOString()});
if(localProductStatusScore(product)!==0) throw new Error("future-dated status records must be treated as invalid");
put({status:"soldout",checkedAt:"not-a-date"});
if(localProductStatusScore(product)!==0) throw new Error("invalid status dates must be treated as unknown");
if(localProductStatusScore({})!==0) throw new Error("products without IDs must remain neutral");
localStorage.setItem(STORE_PRODUCT_CHECKS,"{broken");
if(localProductStatusScore(product)!==0) throw new Error("corrupt local records must fail safely");
"""
    availability_test = subprocess.run(
        ["node", "-e", availability_cases],
        capture_output=True, text=True
    )
    assert availability_test.returncode == 0, availability_test.stderr
    assert "+ localProductStatusScore(x)" in source, "product ranking must consume locally confirmed availability"
    assert "localProductStatusScore(x) > -100" in source, "confirmed unavailable items must leave recommendation candidates"
    assert source.count("localProductStatusScore(pr) > -100") >= 2, "manually selected or locked products must respect confirmed availability"

    # Target-price alerts must only trigger on recorded prices at or below a valid target, once per distinct observation.
    target_alert_start = source.index("const PRICE_OBSERVATION_FRESH_DAYS = 30;")
    target_alert_end = source.index("function priceWatchSellerComparisons(items)", target_alert_start)
    target_alert_helpers = source[target_alert_start:target_alert_end]
    target_alert_cases = r"""
global.window = {};
""" + target_alert_helpers + r"""
const fixedNow = Date.parse("2026-12-31T03:00:00.000Z");
const atTarget = {id:"p1",targetPrice:12000,history:[{date:"2026-12-01",price:12000}]};
if(!priceTargetStatus(atTarget,undefined,undefined,fixedNow).reached) throw new Error("fresh price equal to target must count as reached");
const underTarget = {id:"p2",targetPrice:12000,history:[{date:"2026-12-01",price:11000}]};
if(!priceTargetStatus(underTarget,undefined,undefined,fixedNow).reached) throw new Error("fresh price below target must count as reached");
const aboveTarget = {id:"p3",targetPrice:12000,history:[{date:"2026-12-01",price:12001}]};
if(priceTargetStatus(aboveTarget,undefined,undefined,fixedNow).reached) throw new Error("price above target must not count as reached");
if(priceTargetStatus({id:"p4",history:[{date:"2026-12-01",price:9000}]},undefined,undefined,fixedNow).reached) throw new Error("missing target must not alert");
if(priceTargetStatus({id:"p5",targetPrice:999,history:[{date:"2026-12-01",price:900}]},undefined,undefined,fixedNow).reached) throw new Error("invalid target or price must not alert");
const fallback = {id:"p6",targetPrice:8000,price:7000,history:[]};
if(priceTargetStatus(fallback,undefined,undefined,fixedNow).reached) throw new Error("undated legacy prices must not trigger a target alert");
const stale = {id:"p6b",targetPrice:8000,history:[{date:"2026-11-30",price:7000}]};
if(priceTargetStatus(stale,undefined,undefined,fixedNow).reached) throw new Error("stale prices must not trigger a target alert");
const once = {id:"p7",targetPrice:10000,history:[{date:"2026-12-01",price:9000}]};
if(!markPriceTargetAlert(once,undefined,undefined,fixedNow)) throw new Error("first fresh qualifying observation must trigger");
if(markPriceTargetAlert(once,undefined,undefined,fixedNow)) throw new Error("the same observation must not trigger twice");
if(!markPriceTargetAlert(once,8000,"2026-12-02",fixedNow)) throw new Error("a new fresh qualifying observation must trigger again");
once.targetPrice=7500;
if(!markPriceTargetAlert(once,7000,"2026-12-02",fixedNow)) throw new Error("changing the target must create a distinct alert condition");
if(markPriceTargetAlert({id:"p8",targetPrice:10000},undefined,undefined,fixedNow)) throw new Error("missing observation must not trigger");
"""
    target_alert_test = subprocess.run(
        ["node", "-e", target_alert_cases],
        capture_output=True, text=True
    )
    assert target_alert_test.returncode == 0, target_alert_test.stderr
    assert "function renderPriceAlertControls()" in source, "price-watch panel needs an explicit notification opt-in control"
    assert "NotificationApi.requestPermission()" in source, "browser notification permission must only be requested from the user's click"
    assert "data-price-alert-toggle" in source
    assert "announcePriceTargetReached(item,value)" in source, "new manual price observations must announce target hits"
    assert "자동 가격 수집·백그라운드 감시는 제공하지 않습니다" in source, "UI must disclose that alerts are not background price monitoring"
    assert "targetAlertLastKey" in source, "the same target observation must not repeatedly notify"

    # Personal fit records must influence ranking only for the same local profile.
    fit_helper_start = source.index("const STORE_SIZE_FIT=")
    fit_helper_end = source.index("function renderBrandFitRecords", fit_helper_start)
    fit_helpers = source[fit_helper_start:fit_helper_end]
    fit_cases = r"""
const store = new Map();
global.localStorage = {
  getItem:key => store.has(key) ? store.get(key) : null,
  setItem:(key,value) => store.set(key,String(value)),
  removeItem:key => store.delete(key)
};
global.window = {};
const currentProfile = {gender:"M",height:175,weight:72};
const ITEM_KO = {outer:"아우터",top:"상의",bottom:"하의",shoes:"신발"};
""" + fit_helpers + r"""
const key = currentFitProfileKey();
const product = {id:"sku-1",brand:"브랜드A",kind:"top"};
const score = p => sizeFitPersonalizationScore(p);
const write = rows => localStorage.setItem(STORE_SIZE_FIT,JSON.stringify(rows));
if(score(product)!==0) throw new Error("no fit records should have no effect");
write([{id:"sku-1",brand:"브랜드A",kind:"top",fit:"good",profileKey:key}]);
if(score(product)!==180) throw new Error("exact good-fit record must strongly promote the same SKU");
write([{id:"sku-1",brand:"브랜드A",kind:"top",fit:"small",profileKey:key}]);
if(score(product)!==-240) throw new Error("exact small-fit record must demote the same SKU");
write([{id:"sku-1",brand:"브랜드A",kind:"top",fit:"large",profileKey:key}]);
if(score(product)!==-240) throw new Error("exact large-fit record must demote the same SKU");
write([{id:"sku-1",brand:"브랜드A",kind:"top",fit:"good",profileKey:"F-35-14"}]);
if(score(product)!==0) throw new Error("records from another profile must not leak into recommendations");
write([
  {id:"other-1",brand:"브랜드A",kind:"top",fit:"small",profileKey:key},
  {id:"other-2",brand:"브랜드A",kind:"top",fit:"small",profileKey:key}
]);
if(score(product)!==-48) throw new Error("repeated brand/category small-fit evidence must be applied conservatively");
write([
  {id:"other-1",brand:"브랜드A",kind:"top",fit:"good",profileKey:key},
  {id:"other-2",brand:"브랜드A",kind:"top",fit:"good",profileKey:key}
]);
if(score(product)!==32) throw new Error("repeated brand/category good-fit evidence must be applied conservatively");
write([{id:"other-1",brand:"브랜드A",kind:"top",fit:"small",profileKey:key}]);
if(score(product)!==0) throw new Error("a single other-product record must not generalize to the brand");
write([
  {id:"other-1",brand:"브랜드A",kind:"bottom",fit:"small",profileKey:key},
  {id:"other-2",brand:"브랜드A",kind:"bottom",fit:"small",profileKey:key}
]);
if(score(product)!==0) throw new Error("fit evidence must not cross item categories");
"""
    fit_test = subprocess.run(
        ["node", "-e", fit_cases],
        capture_output=True, text=True
    )
    assert fit_test.returncode == 0, fit_test.stderr
    assert "sizeFitPersonalizationScore(x)" in source
    assert "window.__mfSizeFitPersonalizationScore" in source
    assert source.count("productGenderImageAllowed(pr)") >= 3 and source.count("productGenderImageAllowed(x)") >= 2, "manual picks, locked items and favourites must reject locally reviewed mismatches"
    assert '<option value="M" selected>남성 태그</option>' in source, "image review workbench should open on male-tagged products"
    assert "genderRank(a)-genderRank(b)" in source and "productTitleGenderConflict(b))-Number(productTitleGenderConflict(a))" in source, "image review queue must prioritize male-tagged candidates and title/tag conflicts"
    assert "maleImageReviewPending" in source and "남성 이미지 검토 대기" in source, "ops dashboard must report unverified male image review backlog"
    assert "femaleImageReviewPending" in source and "여성 이미지 검토 대기" in source, "ops dashboard must report unverified female image review backlog"
    assert "titleGenderConflictCount" in source and "성별 제목-태그 충돌" in source, "ops dashboard must report title/catalogue gender conflicts"
    assert "mixedGenderTitleReviewCount" in source and "혼합 성별 이미지 검토" in source, "ops dashboard must report mixed-audience image review backlog"
    assert "이미지 시각 검증 작업대" in source
    assert "majorfit_ops_image_review_v1" in source
    assert "검토 결과 JSON 내보내기" in source
    assert "카탈로그 원본·다른 사용자의 추천에는 반영되지 않습니다" in source
    assert "opsImageReviewSearch" in source
    assert "opsImageReviewSeller" in source
    assert "opsImageReviewGender" in source
    assert "opsImageReviewStatus" in source
    assert "opsImageReviewLoadMore" in source and "opsImageReviewLimit+=100" in source, "image review queue must let reviewers reach candidates beyond the first 100"
    assert "검토 결과 "+"" in source
    assert "opsImageReviewLimit" in source and "화면 표시" in source, "image review queue should report progressive result count"
    assert "opsImageReviewImportFile" in source
    assert "opsImageReviewImportPreview" in source
    assert "majorfit-image-review-v2" in source
    assert "현재 카탈로그에 없는 상품 ID" in source
    assert "상품 정보가 현재 카탈로그와 다릅니다" in source
    assert "image_url:p&&p.img||''" in source and "current_image_url:String(product.img||'')" in source
    assert "중복 상품 ID" in source
    assert "검증된 검토 기록 반영" in source
    assert "카탈로그 원본은 변경하지 않았습니다" in source
    assert "file.size>2*1024*1024" in source
    assert "payload.reviews.length>5000" in source
    assert "opsImageReviewApprovalExport" in source
    assert "majorfit-image-review-approval-v1" in source
    assert "pending_human_approval" in source
    assert "manual_review_required" in source
    assert "current_image_match_status" in source
    assert "proposed_image_match_status" in source
    assert "approved_by" in source and "approved_at" in source
    assert "rollback_required:true" in source
    assert "majorfit-image-review-approval.json" in source
    assert "카탈로그 원본은 변경하지 않았습니다" in source
    assert "실제 확인된 상품만 추천합니다" not in source
    assets_match = re.search(r"const ASSETS = \[(.*?)\];", sw_source, re.S)
    assert assets_match, "service worker ASSETS list missing"
    precached = re.findall(r"""['"]([^'"]+)['"]""", assets_match.group(1))
    missing_assets = [
        asset for asset in precached
        if asset not in ("./", "./index.html") and not (ROOT / asset.removeprefix("./")).is_file()
    ]
    assert not missing_assets, f"service worker references missing assets: {missing_assets[:20]}"
    audit_script = ROOT / "scripts" / "audit_product_urls.py"
    compile(audit_script.read_text(encoding="utf-8"), str(audit_script), "exec")
    assert "const purchaseDefs = defs.filter" in source
    assert "옷장 보유 품목은 먼저 활용" in source
    assert "closet_mix_changed" in source
    assert 'id="closetMaterial"' in source and 'id="closetOcc"' in source
    assert "material:box.querySelector('#closetMaterial').value" in source
    assert "occ:box.querySelector('#closetOcc').value" in source
    assert "계절 미지정" in source
    assert 'data-closet-filter="season"' in source and 'data-closet-filter="material"' in source and 'data-closet-filter="occ"' in source
    assert "applyClosetFilters" in source and "data-closet-season" in source
    assert (ROOT / "data" / "products.json").is_file()
    assert (ROOT / "data" / "products-ably.json").is_file()
    assert (ROOT / "data" / "products-temuali.json").is_file()

    # An empty season tag means the catalogue has no season-specific evidence.
    # It is a warning, not a fabricated all-season assignment or a schema failure.
    valid_product = {
        "id": "musinsa-1234567", "kind": "top", "gender": "M",
        "brand": "테스트", "name": "테스트 상품", "site": "무신사",
        "url": "https://www.musinsa.com/products/1234567", "img": "https://example.com/image.webp",
        "price": 10000, "color": "블랙", "occ": ["daily"], "season": []
    }
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp) / "catalogue.json"
        fixture.write_text(json.dumps([valid_product], ensure_ascii=False), encoding="utf-8")
        count, errors, warnings = validate(fixture, {}, {})
        assert count == 1 and not errors, f"empty season tag should be a warning: {errors}"
        assert any("season untagged" in warning for warning in warnings), warnings
        evidence = dict(valid_product, price_checked_at="2026-12-27", stock_checked_at="2026-12-27T09:30:00Z", url_checked_at="2026-12-27", image_checked_at="2026-12-27", image_match_status="matched")
        fixture.write_text(json.dumps([evidence], ensure_ascii=False), encoding="utf-8")
        _, errors, _ = validate(fixture, {}, {})
        assert not errors, errors
        invalid_evidence = dict(valid_product, price_checked_at="not-a-date", image_match_status="guess")
        fixture.write_text(json.dumps([invalid_evidence], ensure_ascii=False), encoding="utf-8")
        _, errors, _ = validate(fixture, {}, {})
        assert any("price_checked_at" in error for error in errors), errors
        assert any("image_match_status" in error for error in errors), errors
        invalid = dict(valid_product, season=["monsoon"])
        fixture.write_text(json.dumps([invalid], ensure_ascii=False), encoding="utf-8")
        _, errors, _ = validate(fixture, {}, {})
        assert any("invalid season" in error for error in errors), errors
        legacy = dict(valid_product, season=["autumn", "winter"])
        fixture.write_text(json.dumps([legacy], ensure_ascii=False), encoding="utf-8")
        _, errors, warnings = validate(fixture, {}, {})
        assert not errors and any("legacy season alias" in warning for warning in warnings), (errors, warnings)
    assert metadata_count_valid(Path("products.json"), {"count":12640}, 8388, 12640, True)
    assert metadata_count_valid(Path("products.json"), {"count":8388}, 8388, 12640, True)
    assert not metadata_count_valid(Path("products.json"), {"count":9999}, 8388, 12640, True)
    assert not metadata_count_valid(Path("products-ably.json"), {"count":12640}, 2012, 12640, True)
    assert select_batch(list(range(10)), 3, 8) == [8, 9]
    assert select_batch(list(range(5)), 0, 2) == [2, 3, 4, 0, 1]
    # URL audit classifications must not mislabel anti-bot responses as dead links.
    from audit_product_urls import classify
    assert classify(200) == "reachable"
    assert classify(302) == "reachable"
    assert classify(403) == "blocked_or_rate_limited"
    assert classify(429) == "blocked_or_rate_limited"
    assert classify(404) == "not_found"
    assert classify(410) == "not_found"
    assert classify(500) == "server_error"
    assert classify(501, "RANGE_GET") == "inconclusive"
    assert classify(501, "HEAD") == "server_error"
    assert classify(None) == "network_error"
    assert classify(400) == "http_error"
    class FakeImageResponse:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def geturl(self): return "https://image.example/item.jpg"
        def read(self, size=-1): return b"x"
    head_404 = HTTPError("https://image.example/item.jpg", 404, "Not Found", {}, None)
    with patch("audit_product_urls.urllib.request.urlopen", side_effect=[head_404, FakeImageResponse()]) as mocked:
        status, method, _, _ = probe("https://image.example/item.jpg", 2, retry_not_found=True)
        assert (status, method) == (200, "RANGE_GET")
        assert mocked.call_count == 2
    with patch("audit_product_urls.urllib.request.urlopen", side_effect=[head_404]) as mocked:
        status, method, _, _ = probe("https://shop.example/product", 2)
        assert (status, method) == (404, "HEAD")
        assert mocked.call_count == 1
    # Rotating scheduled batches should cover every URL exactly once per cycle.
    rotating = list(range(11))
    covered = [item for offset in (0, 4, 8) for item in select_batch(rotating, 4, offset)]
    assert len(covered) == len(set(covered)) == len(rotating), covered
    assert select_batch(rotating, 20, 7) == select_batch(rotating, 0, 7)
    # Exercise the real scheduler: one in-flight request per host and
    # round-robin progress to other hosts while a busy host has queued URLs.
    import threading, time
    from urllib.parse import urlsplit
    active_hosts = set()
    host_guard = threading.Lock()
    started_hosts = []
    def fake_probe(url, timeout, retry_not_found=False):
        host = (urlsplit(url).hostname or "").lower()
        with host_guard:
            assert host not in active_hosts, f"concurrent requests escaped host limiter: {host}"
            active_hosts.add(host)
            started_hosts.append(host)
        time.sleep(0.01)
        with host_guard:
            active_hosts.remove(host)
        return 200, "HEAD", url, 0.01
    fair_items = [
        (("url", "https://a.example/1"), [{"id":"a1"}]),
        (("url", "https://a.example/2"), [{"id":"a2"}]),
        (("url", "https://a.example/3"), [{"id":"a3"}]),
        (("url", "https://b.example/1"), [{"id":"b1"}]),
        (("url", "https://c.example/1"), [{"id":"c1"}]),
    ]
    with patch("audit_product_urls.probe", side_effect=fake_probe):
        fair_rows = audit_batch(fair_items,workers=2,timeout=2,host_delay=0,show_progress=False)
    assert [row["url"] for row in fair_rows] == [item[0][1] for item in fair_items]
    assert set(started_hosts[:2]) == {"a.example","b.example"}, started_hosts
    assert started_hosts.index("c.example") < started_hosts.index("a.example", 1), started_hosts

    triage = expand_product_triage([{
        "field":"img","url":"https://cdn.example/item.jpg","status":403,
        "classification":"blocked_or_rate_limited","method":"HEAD","final_url":"https://cdn.example/item.jpg",
        "references":[{"catalogue":"products.json","id":"musinsa-1234567","site":"무신사","name":"테스트 상품"},
                      {"catalogue":"products-ably.json","id":"ably-1234567","site":"에이블리","name":"테스트 상품 2"}]
    }])
    assert len(triage) == 2
    assert triage[0]["product_id"] == "musinsa-1234567"
    assert triage[1]["seller"] == "에이블리"
    assert all(row["classification"] == "blocked_or_rate_limited" for row in triage)

    valid_snapshot = {
        "snapshot_id":"snap-001","product_id":"musinsa-1234567","seller":"무신사",
        "observed_at":"2026-12-27T10:00:00+09:00","price_krw":59000,
        "availability":"in_stock","source_type":"manual_check","source_name":"manual product page review",
        "source_url":"https://shop.example/products/1234567","currency":"KRW"
    }
    history = {"schema_version":1,"snapshots":[valid_snapshot]}
    assert validate_history(history, {"musinsa-1234567"}) == []
    assert any("timezone" in e for e in validate_history({"schema_version":1,"snapshots":[dict(valid_snapshot, observed_at="2026-12-27T10:00:00")]}, {"musinsa-1234567"}))
    assert any("unknown product_id" in e for e in validate_history({"schema_version":1,"snapshots":[dict(valid_snapshot, product_id="missing-123")]}, {"musinsa-1234567"}))
    assert any("positive integer" in e for e in validate_history({"schema_version":1,"snapshots":[dict(valid_snapshot, price_krw=0)]}, {"musinsa-1234567"}))
    api_snapshot = dict(valid_snapshot, source_type="official_api", permission_confirmed=False, permission_reference="")
    api_errors = validate_history({"schema_version":1,"snapshots":[api_snapshot]}, {"musinsa-1234567"})
    assert any("permission_confirmed=true" in e for e in api_errors)
    assert any("permission_reference" in e for e in api_errors)
    duplicate_history = {"schema_version":1,"snapshots":[valid_snapshot, valid_snapshot]}
    assert any("duplicate snapshot_id" in e for e in validate_history(duplicate_history, {"musinsa-1234567"}))

    # Image review patch preparation must validate provenance and never mutate source catalogues.
    with tempfile.TemporaryDirectory() as temporary:
        base = Path(temporary)
        catalog_dir = base / "catalogues"
        catalog_dir.mkdir()
        output_dir = base / "output"
        sample = {
            "id": "musinsa-1234567", "name": "테스트 상품", "site": "무신사",
            "gender": "M", "url": "https://shop.example/item/1234567",
            "image_match_status": "unverified"
        }
        for filename in ("products.json", "products-ably.json", "products-temuali.json"):
            payload = {"count": 1, "products": [dict(sample)]} if filename == "products.json" else {"products": []}
            (catalog_dir / filename).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        package = {
            "format": "majorfit-image-review-approval-v1",
            "repository": "tobby5300-dev/koseu-app",
            "change_count": 1,
            "changes": [{
                "product_id": "musinsa-1234567", "product_name": "테스트 상품",
                "seller": "무신사", "gender": "M",
                "product_url": "https://shop.example/item/1234567",
                "current_image_match_status": "unverified",
                "proposed_image_match_status": "matched",
                "operation": "manual_review_required"
            }],
            "approval": {"status": "pending_human_approval", "rollback_required": True}
        }
        package_path = base / "approval.json"
        package_path.write_text(json.dumps(package, ensure_ascii=False), encoding="utf-8")
        original_bytes = {name: (catalog_dir / name).read_bytes() for name in ("products.json", "products-ably.json", "products-temuali.json")}
        manifest = prepare_image_review_patch(package_path, catalog_dir, output_dir)
        assert manifest["status"] == "prepared_for_human_review_not_applied"
        assert manifest["total_change_count"] == 1 and manifest["catalogue_file_count"] == 1
        assert manifest["source_catalogues_modified"] is False
        assert all((catalog_dir / name).read_bytes() == data for name, data in original_bytes.items())
        preview = json.loads((output_dir / "preview" / "products.json").read_text(encoding="utf-8"))
        assert preview["products"][0]["image_match_status"] == "matched"
        assert (output_dir / "backups" / "products.json").read_bytes() == original_bytes["products.json"]
        assert (output_dir / "diffs" / "products.json.diff").exists()
        duplicate = dict(package)
        duplicate["changes"] = package["changes"] + [dict(package["changes"][0])]
        duplicate["change_count"] = 2
        package_path.write_text(json.dumps(duplicate, ensure_ascii=False), encoding="utf-8")
        try:
            prepare_image_review_patch(package_path, catalog_dir, base / "duplicate-output")
            raise AssertionError("duplicate package IDs must be rejected")
        except PackageError as error:
            assert "duplicate product_id" in str(error)
        stale = dict(package)
        stale["changes"] = [dict(package["changes"][0], current_image_match_status="mismatch")]
        package_path.write_text(json.dumps(stale, ensure_ascii=False), encoding="utf-8")
        try:
            prepare_image_review_patch(package_path, catalog_dir, base / "stale-output")
            raise AssertionError("stale source status must be rejected")
        except PackageError as error:
            assert "stale status" in str(error)
        (catalog_dir / "products-ably.json").write_text(json.dumps({"products": [dict(sample)]}), encoding="utf-8")
        package_path.write_text(json.dumps(package, ensure_ascii=False), encoding="utf-8")
        try:
            prepare_image_review_patch(package_path, catalog_dir, base / "ambiguous-output")
            raise AssertionError("duplicate cross-catalogue IDs must be rejected")
        except PackageError as error:
            assert "ambiguous across catalogues" in str(error)

        # Rollback is dry-run by default, checks hashes, and records every operation.
        manifest_path = output_dir / "manifest.json"
        prepared_preview = (output_dir / "preview" / "products.json").read_bytes()
        (catalog_dir / "products.json").write_bytes(prepared_preview)
        preflight = rollback_image_review_patch(manifest_path, catalog_dir)
        assert preflight["status"] == "rollback_preflight_passed"
        assert preflight["applied"] is False
        assert (catalog_dir / "products.json").read_bytes() == prepared_preview
        audit_path = output_dir / "rollback-audit.jsonl"
        audit_lines = audit_path.read_text(encoding="utf-8").splitlines()
        assert json.loads(audit_lines[-1])["event"] == "rollback_preflight_passed"
        applied = rollback_image_review_patch(manifest_path, catalog_dir, apply=True)
        assert applied["status"] == "rollback_applied" and applied["applied"] is True
        assert (catalog_dir / "products.json").read_bytes() == original_bytes["products.json"]
        assert json.loads(audit_path.read_text(encoding="utf-8").splitlines()[-1])["verified_after_restore"] is True
        (catalog_dir / "products.json").write_text('{"products": []}', encoding="utf-8")
        try:
            rollback_image_review_patch(manifest_path, catalog_dir, apply=True)
            raise AssertionError("unexpected current catalogue must block rollback")
        except RollbackError as error:
            assert "current SHA-256 does not match" in str(error)
        traversal_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        traversal_manifest["files"][0]["backup"] = "../../outside.json"
        bad_manifest = output_dir / "bad-manifest.json"
        bad_manifest.write_text(json.dumps(traversal_manifest), encoding="utf-8")
        try:
            rollback_image_review_patch(bad_manifest, catalog_dir)
            raise AssertionError("path traversal must be rejected")
        except RollbackError as error:
            assert "escapes rollback package" in str(error)

        # Human approval decisions are immutable, package-bound, and do not apply catalogue changes.
        approval_audit = base / "approval-audit.jsonl"
        decision = record_image_review_decision(
            package_path, approval_audit, approver="QA reviewer",
            decision="approved", reason="Visual evidence checked against seller page.",
            reference="review-ticket-001", manifest_path=manifest_path
        )
        assert decision["decision"] == "approved"
        assert decision["applied"] is False
        recorded = json.loads(approval_audit.read_text(encoding="utf-8").splitlines()[0])
        assert recorded["package_sha256"] == decision["package_sha256"]
        assert recorded["manifest_sha256"] == decision["manifest_sha256"]
        assert recorded["manifest_sha256"] == __import__("hashlib").sha256(manifest_path.read_bytes()).hexdigest()
        assert recorded["approver"] == "QA reviewer"
        assert recorded["reason"] == "Visual evidence checked against seller page."
        assert recorded["reference"] == "review-ticket-001"
        verified_audit = verify_image_review_audit(package_path, approval_audit, manifest_path=manifest_path)
        assert verified_audit["status"] == "audit_record_verified"
        assert verified_audit["authenticated_identity"] is False
        assert verified_audit["tamper_proof"] is False
        assert verified_audit["applied"] is False
        altered_manifest = base / "altered-manifest.json"
        altered_manifest.write_text('{"format":"majorfit-image-review-patch-preview-v1"}', encoding="utf-8")
        try:
            verify_image_review_audit(package_path, approval_audit, manifest_path=altered_manifest)
            raise AssertionError("modified manifest must fail audit verification")
        except ApprovalError as error:
            assert "manifest SHA-256" in str(error)
        try:
            record_image_review_decision(
                package_path, base / "stale-package-audit.jsonl", approver="QA reviewer",
                decision="approved", reason="Stale package snapshot",
                expected_package_sha256="0" * 64
            )
            raise AssertionError("stale package hash must be rejected")
        except ApprovalError as error:
            assert "package SHA-256" in str(error)
        try:
            record_image_review_decision(
                package_path, base / "stale-manifest-audit.jsonl", approver="QA reviewer",
                decision="approved", reason="Stale manifest snapshot",
                manifest_path=manifest_path, expected_manifest_sha256="0" * 64
            )
            raise AssertionError("stale manifest hash must be rejected")
        except ApprovalError as error:
            assert "manifest SHA-256" in str(error)
        try:
            record_image_review_decision(
                package_path, approval_audit, approver="Another reviewer",
                decision="approved", reason="Second approval"
            )
            raise AssertionError("duplicate decision for same package must be rejected")
        except ApprovalError as error:
            assert "already been recorded" in str(error)
        try:
            record_image_review_decision(
                package_path, approval_audit, approver="",
                decision="approved", reason="Missing approver"
            )
            raise AssertionError("missing approver must be rejected")
        except ApprovalError as error:
            assert "approver is required" in str(error)
        rejected_package = dict(package)
        rejected_package["approval"] = {"status": "approved", "rollback_required": True}
        rejected_path = base / "already-decided.json"
        rejected_path.write_text(json.dumps(rejected_package), encoding="utf-8")
        try:
            record_image_review_decision(
                rejected_path, base / "rejected-audit.jsonl", approver="QA reviewer",
                decision="rejected", reason="Already processed"
            )
            raise AssertionError("non-pending package must be rejected")
        except ApprovalError as error:
            assert "not pending" in str(error)

    # Exercise the live gender guard with representative metadata and review states.
    gender_guard_start = source.index("const PRODUCT_GENDER_IMAGE_EXCLUSIONS")
    gender_guard_end = source.index("\n  window.__mfProductGenderAllowed", gender_guard_start)
    gender_guard = source[gender_guard_start:gender_guard_end]
    # Ensure the same guard is applied to recommendation, manual-pick, lock, and favourite paths.
    required_gender_paths = {
        "recommendation candidates": "x.kind===kind && x.gender===p.gender && productGenderImageAllowed(x)",
        "manual item picks": "pr.url === url && pr.kind === x[0] && pr.gender === p.gender && productGenderImageAllowed(pr)",
        "locked item picks": "pr.url === url && pr.kind === x[0] && pr.gender === p.gender && productGenderImageAllowed(pr)",
        "favourite rendering": "pr.url === u && productGenderImageAllowed(pr)",
        "favourite opening": "x.url === btn.dataset.favOpen && productGenderImageAllowed(x)",
    }
    for path_name, expression in required_gender_paths.items():
        assert expression in source, f"gender guard missing from {path_name}"
    gender_cases = [
        {"product": {"id": "m-female-title", "gender": "M", "name": "여성용 니트"}, "expected": False},
        {"product": {"id": "f-male-title", "gender": "F", "name": "남성용 셔츠"}, "expected": False},
        {"product": {"id": "m-unisex", "gender": "M", "name": "남녀공용 맨투맨"}, "expected": True},
        {"product": {"id": "m-valid", "gender": "M", "name": "남성용 셔츠"}, "expected": True},
        {"product": {"id": "f-valid", "gender": "F", "name": "여성용 니트"}, "expected": True},
        {"product": {"id": "image-mismatch", "gender": "M", "name": "남성용 셔츠", "image_match_status": "mismatch"}, "expected": False},
        {"product": {"id": "zigzag-173855135", "gender": "M", "name": "남성용 셔츠"}, "expected": False},
    ]
    # Feed every explicitly gender-conflicting real catalogue record through the same JS guard.
    female_title = re.compile(r"여성|여자|우먼즈|\bwomen(?:'s|s)?\b|\bwoman(?:'s)?\b|\blad(?:y|ies)\b|\bgirls?\b|키작녀|키큰녀|여아", re.I)
    male_title = re.compile(r"남성|남자|맨즈|\bmen(?:'s|s)?\b|\bman(?:'s)?\b|\bboys?\b|남아", re.I)
    unisex_title = re.compile(r"남녀공용|남여공용|공용|유니섹스|\bunisex\b|men\s*(?:and|&)\s*women", re.I)
    real_conflicts = []
    for catalogue_name in ("products.json", "products-ably.json", "products-temuali.json"):
        catalogue = json.loads((ROOT / "data" / catalogue_name).read_text(encoding="utf-8"))
        products = catalogue.get("products", []) if isinstance(catalogue, dict) else catalogue
        for product in products:
            if not isinstance(product, dict):
                continue
            name = f"{product.get('name', '')} {product.get('brand', '')}"
            gender = str(product.get("gender", "")).upper()
            conflict = not unisex_title.search(name) and (
                (gender == "M" and female_title.search(name) and not male_title.search(name))
                or (gender == "F" and male_title.search(name) and not female_title.search(name))
            )
            if conflict:
                real_conflicts.append(product)
                gender_cases.append({
                    "product": {"id": product.get("id", ""), "gender": gender, "name": name,
                                "image_match_status": product.get("image_match_status", product.get("imageMatchStatus", ""))},
                    "expected": False,
                })
    assert real_conflicts, "expected at least one real catalogue gender-conflict regression case"

    gender_harness = """
let reviewValue = "{}";
const window = { localStorage: { getItem: () => reviewValue } };
""" + gender_guard + """
const cases = JSON.parse(process.argv[2]);
for (const item of cases) {
  reviewValue = JSON.stringify(item.review || {});
  const actual = productGenderImageAllowed(item.product);
  if (actual !== item.expected) {
    throw new Error("gender guard mismatch for " + item.product.id + ": expected " + item.expected + ", got " + actual);
  }
}
"""
    gender_cases.append({"product": {"id": "locally-reviewed", "gender": "M", "name": "남성용 셔츠"}, "review": {"locally-reviewed": "mismatch"}, "expected": False})

    node = subprocess.run(["node", "--version"], capture_output=True, text=True)
    if node.returncode == 0:
        checked = 0
        for _, script in parser.scripts:
            if not script.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as handle:
                handle.write(script)
                handle.flush()
                result = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            checked += 1
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as handle:
            handle.write(gender_harness)
            handle.flush()
            result = subprocess.run(["node", handle.name, json.dumps(gender_cases, ensure_ascii=False)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        print(f"PASS: HTML ids, two-step onboarding, feature guards, assets, {checked} inline JS block(s), and {len(gender_cases)} gender-guard cases")
    else:
        print("PASS: HTML ids, two-step onboarding, feature guards and assets (Node.js unavailable; JS syntax check skipped)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
