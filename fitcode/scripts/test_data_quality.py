#!/usr/bin/env python3
"""Regression tests for read-only catalogue audits, URL state, and provenance snapshots."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import audit_product_urls
import catalogue_quality_report
import validate_price_history
import validate_products


class DataQualityTests(unittest.TestCase):
    def test_full_catalogue_audit_is_read_only_and_reports_known_gaps(self):
        before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in catalogue_quality_report.CATALOGUES}
        summary, missing_colors, conflicts, duplicate_ids, duplicate_urls, verification_refresh_queue, mixed_gender_titles = catalogue_quality_report.build_report()
        after = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in catalogue_quality_report.CATALOGUES}
        self.assertEqual(before, after, "quality report must never edit catalogue files")
        self.assertEqual(summary["combined_products"], sum(summary["catalogues"].values()))
        self.assertEqual(summary["unique_product_ids"], summary["combined_products"])
        self.assertEqual(summary["unique_product_urls"], summary["combined_products"])
        self.assertEqual(duplicate_ids, [])
        self.assertEqual(duplicate_urls, [])
        self.assertEqual(summary["missing_color_count"], len(missing_colors))
        self.assertEqual(summary["gender_title_tag_conflict_count"], len(conflicts))
        self.assertEqual(summary["verification_refresh_queue_count"], len(verification_refresh_queue))
        self.assertEqual(summary["mixed_gender_title_review_count"], len(mixed_gender_titles))
        for field, buckets in summary["verification_freshness"].items():
            self.assertEqual(sum(buckets.values()), summary["combined_products"], field)
            self.assertEqual(buckets["missing"], summary["combined_products"], field)
        self.assertEqual(verification_refresh_queue, [])
        self.assertTrue(all(row["review_status"] == "needs_visual_or_source_review" for row in missing_colors))

    def test_unknown_product_colour_is_disclosed_without_inference(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        helper_start = source.index("function productColorLabel(product) {")
        helper_end = source.index("\n  window.__mfProductColorLabel", helper_start)
        helper = source[helper_start:helper_end]
        harness = (
            helper + "\n"
            + "global.window = {}; window.__mfProductColorLabel = function(product) { return productColorLabel(product); };\n"
            + "if (window.__mfProductColorLabel({color:'  네이비  '}) !== '네이비') throw new Error('known colour was altered');\n"
            + "if (window.__mfProductColorLabel({color:''}) !== '색상 미확인') throw new Error('blank colour was not disclosed');\n"
            + "if (window.__mfProductColorLabel({}) !== '색상 미확인') throw new Error('missing colour was not disclosed');\n"
        )
        result = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for required in (
            "escHtml(window.__mfProductColorLabel(x))",
            "escHtml(window.__mfProductColorLabel(prod))",
            "window.__mfProductColorLabel(pk.product)",
            "window.__mfProductColorLabel(pick.product)",
        ):
            self.assertIn(required, source, f"missing colour disclosure in UI: {required}")
        self.assertIn("const APP_VERSION = '2026-12-31 · AI89';", source)
        self.assertIn("majorfit-2026-12-31-v38-round89-evidence-freshness", (ROOT / "sw.js").read_text(encoding="utf-8"))

    def test_evidence_freshness_thresholds_and_invalid_dates(self):
        from datetime import date
        today = date(2026, 12, 31)
        self.assertEqual(catalogue_quality_report.evidence_status("price_checked_at", "2026-12-30", today), "fresh")
        self.assertEqual(catalogue_quality_report.evidence_status("price_checked_at", "2026-12-10", today), "recheck")
        self.assertEqual(catalogue_quality_report.evidence_status("price_checked_at", "2026-11-01", today), "stale")
        self.assertEqual(catalogue_quality_report.evidence_status("stock_checked_at", "2026-12-30", today), "fresh")
        self.assertEqual(catalogue_quality_report.evidence_status("stock_checked_at", "2026-12-27", today), "stale")
        self.assertEqual(catalogue_quality_report.evidence_status("url_checked_at", "2026-12-02T09:00:00+09:00", today), "recheck")
        self.assertEqual(catalogue_quality_report.evidence_status("image_checked_at", "2025-01-01", today), "stale")
        self.assertEqual(catalogue_quality_report.evidence_status("price_checked_at", "2026-12-31T09:00:00", today), "invalid")
        self.assertEqual(catalogue_quality_report.evidence_status("price_checked_at", "2035-01-01", today), "invalid")
        self.assertTrue(validate_products.valid_check_date("2026-12-31"))
        self.assertTrue(validate_products.valid_check_date("2026-12-29T09:00:00+09:00"))
        self.assertFalse(validate_products.valid_check_date("2026-12-31T09:00:00"))
        self.assertFalse(validate_products.valid_check_date("2035-01-01"))
        self.assertIsNotNone(validate_price_history.parse_aware_datetime("2026-12-30T09:00:00+09:00"))
        self.assertIsNone(validate_price_history.parse_aware_datetime("2026-12-31T09:00:00"))
        self.assertIsNone(validate_price_history.parse_aware_datetime("2035-01-01T09:00:00+09:00"))

    def test_product_evidence_freshness_labels_and_scores(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        helper_start = source.index("// 검증 근거는 존재 여부뿐 아니라")
        helper_end = source.index("\n  window.__mfProductEvidenceScore", helper_start)
        helper = source[helper_start:helper_end]
        harness = r"""
function fmtDateSafe(iso) { return String(iso || "").slice(0, 10) || "확인일 미상"; }
global.window = {};
""" + helper + r"""
const now = Date.parse("2026-12-31T00:00:00Z");
const product = {
  price_checked_at:"2026-12-24",
  stock_checked_at:"2026-12-30",
  url_checked_at:"2026-12-01",
  image_checked_at:"2025-01-01"
};
const ages = productEvidenceFreshness(product, now);
if (ages.price !== 7 || ages.stock !== 1 || ages.url !== 30) {
  throw new Error("verification ages were not calculated exactly: " + JSON.stringify(ages));
}
const labels = productEvidenceText(product, now);
for (const label of ["가격 최근 확인", "재고 최근 확인", "링크 재확인 권장", "이미지 점검"]) {
  if (!labels.includes(label)) throw new Error("freshness label missing: " + label + " in " + labels);
}
const noEvidence = productEvidenceText({}, now);
if (!noEvidence.includes("가격 개별 확인 기록 없음") || !noEvidence.includes("상품 사진 미검증")) {
  throw new Error("missing verification evidence was not disclosed: " + noEvidence);
}
const fresh = {price_checked_at:"2026-12-30",stock_checked_at:"2026-12-31",url_checked_at:"2026-12-30",image_checked_at:"2026-12-30",image_match_status:"matched"};
const stale = {price_checked_at:"2026-11-01",stock_checked_at:"2026-11-01",url_checked_at:"2026-11-01",image_checked_at:"2025-01-01",image_match_status:"matched"};
if (productEvidenceScore(fresh, now) <= productEvidenceScore(stale, now)) {
  throw new Error("stale evidence ranked as highly as current evidence");
}
const future = {price_checked_at:"2035-01-01",stock_checked_at:"2026-12-31T09:00:00",image_match_status:"matched"};
const futureText = productEvidenceText(future, now);
if (!futureText.includes("가격 확인일 오류·미래 날짜") || !futureText.includes("재고 확인일 오류·미래 날짜")) {
  throw new Error("future or timezone-naive evidence was not marked invalid: " + futureText);
}
if (productEvidenceFreshness(future, now).price !== null) throw new Error("future evidence was treated as current");
const matchedWithoutDates = {image_match_status:"matched"};
if (productEvidenceScore(future, now) !== productEvidenceScore(matchedWithoutDates, now)) {
  throw new Error("invalid future evidence contributed to recommendation score");
}
"""
        result = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_every_real_gender_conflict_is_blocked_by_production_javascript(self):
        summary, _, conflicts, _, _, _, mixed_gender_titles = catalogue_quality_report.build_report()
        self.assertEqual(summary["gender_title_tag_conflict_count"], len(conflicts))
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        helper_start = source.index("function productTitleGenderConflict(product) {")
        helper_end = source.index("\n  window.__mfProductGenderAllowed", helper_start)
        helper = source[helper_start:helper_end]
        harness = (
            "const PRODUCT_GENDER_IMAGE_EXCLUSIONS = {};\n"
            "let REAL_PRODUCTS = [];\n"
            "global.window = {localStorage:{getItem:() => null}};\n"
            + helper + "\n"
            + "const conflicts = " + json.dumps(conflicts, ensure_ascii=False) + ";\n"
            + "for (const p of conflicts) {\n"
            + "  if (!productTitleGenderConflict(p)) throw new Error('conflict not detected: ' + p.id);\n"
            + "  if (productGenderImageAllowed(p)) throw new Error('gender conflict leaked: ' + p.id);\n"
            + "}\n"
            + "const mixedTitles = " + json.dumps(mixed_gender_titles, ensure_ascii=False) + ";\n"
            + "for (const p of mixedTitles) {\n"
            + "  if (!productTitleGenderAmbiguous(p)) throw new Error('mixed title not detected: ' + p.id);\n"
            + "  if (productTitleGenderConflict(p)) throw new Error('mixed title counted as one-sided conflict: ' + p.id);\n"
            + "  if (productGenderImageAllowed(p)) throw new Error('unreviewed mixed-audience image leaked: ' + p.id);\n"
            + "  const reviewed = {...p,image_match_status:'matched'}; REAL_PRODUCTS=[reviewed];\n"
            + "  if (!productGenderImageAllowed(reviewed)) throw new Error('reviewed matching image remained blocked: ' + p.id);\n"
            + "}\n"
            + "const validMale = {id:'valid-male',gender:'M',name:'남성 울 코트'};\n"
            + "if (!productGenderImageAllowed(validMale)) throw new Error('valid matching-gender item was blocked');\n"
        )
        result = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_incremental_url_audit_only_selects_new_or_expired_urls(self):
        now = datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)
        recent = (now - timedelta(days=2)).isoformat().replace("+00:00", "Z")
        stale = (now - timedelta(days=40)).isoformat().replace("+00:00", "Z")
        items = [
            (("url", "https://shop.example/a"), []),
            (("img", "https://cdn.example/b"), []),
            (("url", "https://shop.example/c"), []),
            (("url", "https://shop.example/d"), []),
        ]
        state = {"schema_version": 1, "entries": {
            audit_product_urls.state_key("url", "https://shop.example/a"): {"checked_at_utc": recent},
            audit_product_urls.state_key("img", "https://cdn.example/b"): {"checked_at_utc": stale},
            audit_product_urls.state_key("url", "https://shop.example/d"): {"checked_at_utc": recent, "classification": "server_error"},
        }}
        due, skipped, current = audit_product_urls.changed_items(items, state, 30, now=now)
        self.assertEqual([item[0][1] for item in due], ["https://cdn.example/b", "https://shop.example/c", "https://shop.example/d"])
        self.assertEqual(skipped, 1)
        self.assertEqual(len(current), 4)

    def test_url_audit_state_round_trips_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            expected = {"schema_version": 1, "entries": {"url\nhttps://example.com": {"classification": "reachable"}}}
            audit_product_urls.save_state(path, expected)
            self.assertEqual(audit_product_urls.load_state(path), expected)
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_price_history_requires_provenance_and_timezone(self):
        valid = {
            "schema_version": 1,
            "snapshots": [{
                "snapshot_id": "manual-test-1",
                "product_id": "fixture-product",
                "seller": "무신사",
                "observed_at": "2026-12-29T09:00:00+09:00",
                "source_type": "manual_check",
                "source_name": "무신사",
                "source_url": "https://shop.example/product/1",
                "availability": "in_stock",
                "price_krw": 12000,
                "currency": "KRW",
            }]
        }
        self.assertEqual(validate_price_history.validate_history(valid, {"fixture-product"}), [])
        invalid = json.loads(json.dumps(valid))
        invalid["snapshots"][0]["observed_at"] = "2026-12-31T09:00:00"
        errors = validate_price_history.validate_history(invalid, {"fixture-product"})
        self.assertTrue(any("timezone" in error for error in errors))
        future = json.loads(json.dumps(valid))
        future["snapshots"][0]["observed_at"] = "2035-01-01T09:00:00+09:00"
        self.assertTrue(any("future" in error for error in validate_price_history.validate_history(future, {"fixture-product"})))


if __name__ == "__main__":
    unittest.main(verbosity=2)
