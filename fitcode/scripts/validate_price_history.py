#!/usr/bin/env python3
"""Validate immutable, provenance-backed MAJORFIT price/availability snapshots."""
from __future__ import annotations
import argparse, json, re, sys
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOGUES = [ROOT / "data/products.json", ROOT / "data/products-ably.json", ROOT / "data/products-temuali.json"]
HISTORY = ROOT / "data/price-history.json"
SOURCE_TYPES = {"manual_check", "official_api", "partner_feed"}
AVAILABILITY = {"in_stock", "out_of_stock", "unknown"}

def parse_aware_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset() is None:
            return None
        if dt.astimezone(KST) > datetime.now(KST) + timedelta(minutes=5):
            return None
        return dt
    except ValueError:
        return None

def valid_https_url(value):
    try:
        parsed = urlsplit(value) if isinstance(value, str) else None
        return bool(parsed and parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password)
    except ValueError:
        return False

def known_product_ids(paths=CATALOGUES):
    ids = set()
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        products = data.get("products", []) if isinstance(data, dict) else data
        ids.update(p.get("id") for p in products if isinstance(p, dict) and isinstance(p.get("id"), str))
    return ids

def validate_history(document, product_ids):
    errors = []
    if not isinstance(document, dict) or document.get("schema_version") != 1 or not isinstance(document.get("snapshots"), list):
        return ["price history must contain schema_version=1 and a snapshots array"]
    seen = set()
    for i, item in enumerate(document["snapshots"]):
        loc = f"snapshots[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{loc}: expected object")
            continue
        for field in ("snapshot_id", "product_id", "seller", "observed_at", "source_type", "source_name", "source_url", "availability"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                errors.append(f"{loc}: missing string {field}")
        sid = item.get("snapshot_id")
        if isinstance(sid, str) and sid:
            if sid in seen:
                errors.append(f"{loc}: duplicate snapshot_id {sid}")
            seen.add(sid)
        pid = item.get("product_id")
        if isinstance(pid, str) and pid and pid not in product_ids:
            errors.append(f"{loc}: unknown product_id {pid}")
        if parse_aware_datetime(item.get("observed_at")) is None:
            errors.append(f"{loc}: observed_at must be a timezone-aware ISO datetime not in the future")
        if item.get("source_type") not in SOURCE_TYPES:
            errors.append(f"{loc}: invalid source_type")
        if item.get("availability") not in AVAILABILITY:
            errors.append(f"{loc}: invalid availability")
        price = item.get("price_krw")
        if price is not None and (not isinstance(price, int) or isinstance(price, bool) or price <= 0):
            errors.append(f"{loc}: price_krw must be a positive integer or null")
        if price is None and item.get("availability") == "in_stock":
            errors.append(f"{loc}: in_stock snapshot requires price_krw")
        if not valid_https_url(item.get("source_url")):
            errors.append(f"{loc}: source_url must be an absolute HTTPS URL")
        if item.get("source_type") in {"official_api", "partner_feed"}:
            if item.get("permission_confirmed") is not True:
                errors.append(f"{loc}: API/feed requires permission_confirmed=true")
            if not isinstance(item.get("permission_reference"), str) or not item["permission_reference"].strip():
                errors.append(f"{loc}: API/feed requires permission_reference")
        if "currency" in item and item["currency"] != "KRW":
            errors.append(f"{loc}: currency must be KRW")
    return errors

def main():
    parser = argparse.ArgumentParser(description="Validate MAJORFIT price history provenance")
    parser.add_argument("--history", type=Path, default=HISTORY)
    args = parser.parse_args()
    try:
        document = json.loads(args.history.read_text(encoding="utf-8"))
        errors = validate_history(document, known_product_ids())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR {exc}")
        return 1
    print(f"Price snapshots: {len(document.get('snapshots', [])) if isinstance(document, dict) else 0}")
    for error in errors:
        print("ERROR " + error)
    print(f"{len(errors)} errors — {'PASS' if not errors else 'FAIL'}")
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
