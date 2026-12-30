#!/usr/bin/env python3
"""Produce a read-only MAJORFIT catalog quality report and human-review queues."""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from datetime import date, datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGUES = [
    ROOT / "data/products.json",
    ROOT / "data/products-ably.json",
    ROOT / "data/products-temuali.json",
]
FEMALE_TITLE = re.compile(
    r"여성|여자|우먼즈|\bwomen(?:'s|s)?\b|\bwoman(?:'s)?\b|\blad(?:y|ies)\b|\bgirls?\b|키작녀|키큰녀|(^|[^가-힣])여아(?:용)?($|[^가-힣])",
    re.I,
)
MALE_TITLE = re.compile(
    r"남성|남자|맨즈|\bmen(?:'s|s)?\b|\bman(?:'s)?\b|\bboys?\b|(^|[^가-힣])남아(?:용)?($|[^가-힣])",
    re.I,
)
UNISEX_TITLE = re.compile(
    r"남녀\s*공용|남여\s*공용|공용|유니섹스|\bunisex\b|men\s*(?:and|&)\s*women",
    re.I,
)
VERIFICATION_FIELDS = (
    "price_checked_at",
    "stock_checked_at",
    "url_checked_at",
    "image_checked_at",
)


VERIFICATION_POLICY = {
    "price_checked_at": {"fresh_days": 7, "recheck_after_days": 30},
    "stock_checked_at": {"fresh_days": 1, "recheck_after_days": 3},
    "url_checked_at": {"fresh_days": 7, "recheck_after_days": 30},
    "image_checked_at": {"fresh_days": 180, "recheck_after_days": 365},
}


def evidence_age_days(value, today=None):
    """Return non-negative age in days for a date or timezone-aware ISO datetime."""
    if not isinstance(value, str) or not value.strip():
        return None
    source = value.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", source):
            observed_date = date.fromisoformat(source)
        else:
            observed = datetime.fromisoformat(source.replace("Z", "+00:00"))
            if observed.tzinfo is None or observed.utcoffset() is None:
                return None
            observed_date = observed.astimezone(KST).date()
        age = ((today or datetime.now(KST).date()) - observed_date).days
        return age if age >= 0 else None
    except ValueError:
        return None


def evidence_status(field, value, today=None):
    if not isinstance(value, str) or not value.strip():
        return "missing"
    age = evidence_age_days(value, today=today)
    if age is None:
        return "invalid"
    policy = VERIFICATION_POLICY[field]
    if age <= policy["fresh_days"]:
        return "fresh"
    if age <= policy["recheck_after_days"]:
        return "recheck"
    return "stale"


def load_products(paths=CATALOGUES):
    rows = []
    per_file = {}
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        products = data.get("products", []) if isinstance(data, dict) else data
        per_file[path.name] = len(products)
        for product in products:
            if isinstance(product, dict):
                rows.append((path.name, product))
    return rows, per_file


def gender_title_conflict(product):
    """Only flag a one-sided title marker that contradicts the gender tag."""
    gender = str(product.get("gender", "")).upper()
    title = f"{product.get('name', '')} {product.get('brand', '')}"
    if UNISEX_TITLE.search(title):
        return False
    female = bool(FEMALE_TITLE.search(title))
    male = bool(MALE_TITLE.search(title))
    return (gender == "M" and female and not male) or (gender == "F" and male and not female)


def gender_title_ambiguous(product):
    """Mixed male/female listing copy needs an image review before gendered use."""
    title = f"{product.get('name', '')} {product.get('brand', '')}"
    return not UNISEX_TITLE.search(title) and bool(FEMALE_TITLE.search(title)) and bool(MALE_TITLE.search(title))


def build_report(paths=CATALOGUES):
    rows, per_file = load_products(paths)
    ids = Counter()
    urls = Counter()
    missing_colors = []
    gender_conflicts = []
    mixed_gender_titles = []
    verification_missing = Counter()
    verification_coverage = {field: Counter() for field in VERIFICATION_FIELDS}
    verification_refresh_queue = []
    for filename, product in rows:
        pid = str(product.get("id", ""))
        url = str(product.get("url", ""))
        if pid:
            ids[pid] += 1
        if url:
            urls[url] += 1
        base = {
            "catalogue": filename,
            "product_id": pid,
            "gender": product.get("gender", ""),
            "kind": product.get("kind", ""),
            "seller": product.get("site", ""),
            "brand": product.get("brand", ""),
            "product_name": product.get("name", ""),
            "price_krw": product.get("price", ""),
            "url": url,
        }
        if not isinstance(product.get("color"), str) or not product.get("color", "").strip():
            missing_colors.append({**base, "review_status": "needs_visual_or_source_review"})
        if gender_title_conflict(product):
            gender_conflicts.append({
                **base,
                "id": pid,
                "name": product.get("name", ""),
                "conflict_reason": "title gender marker contradicts catalogue gender tag",
                "image_match_status": product.get("image_match_status", product.get("imageMatchStatus", "unverified")),
            })
        if gender_title_ambiguous(product):
            mixed_gender_titles.append({
                **base,
                "id": pid,
                "name": product.get("name", ""),
                "review_reason": "title targets both male and female audiences; hold from gendered recommendations until image match is reviewed",
                "image_match_status": product.get("image_match_status", product.get("imageMatchStatus", "unverified")),
            })
        refresh_reasons = []
        for field in VERIFICATION_FIELDS:
            status = evidence_status(field, product.get(field))
            verification_coverage[field][status] += 1
            if status == "missing":
                verification_missing[field] += 1
            elif status in {"recheck", "stale", "invalid"}:
                refresh_reasons.append(f"{field}:{status}")
        if refresh_reasons:
            verification_refresh_queue.append({
                **base,
                "refresh_reasons": "; ".join(refresh_reasons),
            })
    duplicate_ids = sorted(value for value, count in ids.items() if count > 1)
    duplicate_urls = sorted(value for value, count in urls.items() if count > 1)
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "catalogues": per_file,
        "combined_products": len(rows),
        "unique_product_ids": len(ids),
        "unique_product_urls": len(urls),
        "duplicate_id_count": len(duplicate_ids),
        "duplicate_url_count": len(duplicate_urls),
        "missing_color_count": len(missing_colors),
        "gender_title_tag_conflict_count": len(gender_conflicts),
        "mixed_gender_title_review_count": len(mixed_gender_titles),
        "verification_timestamp_missing_counts": dict(verification_missing),
        "verification_freshness": {field: {status: verification_coverage[field].get(status, 0) for status in ("fresh", "recheck", "stale", "invalid", "missing")} for field in VERIFICATION_FIELDS},
        "verification_refresh_queue_count": len(verification_refresh_queue),
        "important_limits": [
            "Color is never inferred from the product name or an unverified thumbnail.",
            "A one-sided title/tag gender conflict is a definite review signal; it does not prove which image is displayed.",
            "Mixed male/female listing titles are a separate ambiguity class and stay out of gendered recommendations until a human confirms the image match.",
            "Missing timestamps mean no per-product verification evidence is recorded.",
            "Freshness windows: price 7/30 days, stock 1/3 days, URL 7/30 days, image 180/365 days (fresh/recheck threshold).",
            "Timezone-naive datetimes and future dates are invalid evidence; date-only ISO values remain supported.",
            "This report is read-only and does not modify catalogue data."
        ],
    }
    return summary, missing_colors, gender_conflicts, duplicate_ids, duplicate_urls, verification_refresh_queue, mixed_gender_titles


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Read-only MAJORFIT catalogue quality report")
    parser.add_argument("--output", type=Path, default=Path("catalogue-quality-report"))
    args = parser.parse_args()
    try:
        summary, missing_colors, conflicts, duplicate_ids, duplicate_urls, verification_refresh_queue, mixed_gender_titles = build_report()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 1
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "catalogue-quality.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    color_fields = ["catalogue", "product_id", "gender", "kind", "seller", "brand", "product_name", "price_krw", "url", "review_status"]
    conflict_fields = color_fields + ["conflict_reason", "image_match_status"]
    write_csv(args.output / "color-review-queue.csv", missing_colors, color_fields)
    write_csv(args.output / "gender-conflicts.csv", conflicts, conflict_fields)
    mixed_fields = color_fields[:-1] + ["review_reason", "image_match_status"]
    write_csv(args.output / "mixed-gender-review.csv", mixed_gender_titles, mixed_fields)
    refresh_fields = color_fields[:-1] + ["refresh_reasons"]
    write_csv(args.output / "verification-refresh-queue.csv", verification_refresh_queue, refresh_fields)
    (args.output / "duplicate-keys.json").write_text(
        json.dumps({"duplicate_ids": duplicate_ids, "duplicate_urls": duplicate_urls}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Catalogues: {summary['combined_products']:,} products · "
        f"missing color: {len(missing_colors):,} · "
        f"gender title/tag conflicts: {len(conflicts):,} · "
        f"duplicate IDs/URLs: {len(duplicate_ids):,}/{len(duplicate_urls):,} · verification refresh queue: {len(verification_refresh_queue):,} · mixed-gender image review: {len(mixed_gender_titles):,}"
    )
    print(f"Read-only review queues written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
