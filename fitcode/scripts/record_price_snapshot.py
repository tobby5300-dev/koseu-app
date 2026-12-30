#!/usr/bin/env python3
"""Append a manually observed product price/availability snapshot.

This command never changes product catalogue prices or availability. It only
records an immutable, source-linked observation after an explicit human check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATALOGUES = [
    DATA / "products.json",
    DATA / "products-ably.json",
    DATA / "products-temuali.json",
]
HISTORY = DATA / "price-history.json"


def find_product(product_id):
    matches = []
    for path in CATALOGUES:
        document = json.loads(path.read_text(encoding="utf-8"))
        products = document.get("products", []) if isinstance(document, dict) else document
        matches.extend((path, item) for item in products if isinstance(item, dict) and item.get("id") == product_id)
    if len(matches) != 1:
        raise ValueError(f"expected exactly one catalogue record for {product_id!r}; found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description="Append a manually verified price/availability snapshot")
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--availability", required=True, choices=("in_stock", "out_of_stock", "unknown"))
    parser.add_argument("--price-krw", type=int, help="Observed current KRW price; required for in_stock")
    parser.add_argument("--source-url", help="Exact product detail URL; defaults to the catalogue URL")
    parser.add_argument("--observed-at", help="Timezone-aware ISO datetime; defaults to the current local time")
    parser.add_argument("--note", default="", help="Optional factual note about the observation")
    parser.add_argument("--confirm-manual-check", action="store_true", help="A human has opened the product page and checked the displayed state")
    args = parser.parse_args()

    if not args.confirm_manual_check:
        parser.error("recording requires --confirm-manual-check after a human has checked the seller page")
    if args.price_krw is not None and args.price_krw <= 0:
        parser.error("--price-krw must be a positive integer")
    if args.availability == "in_stock" and args.price_krw is None:
        parser.error("--price-krw is required when availability=in_stock")
    if args.availability == "out_of_stock" and args.price_krw is not None:
        parser.error("do not record a current price for out_of_stock; use a separate note if needed")

    try:
        _, product = find_product(args.product_id)
        source_url = args.source_url or product.get("url", "")
        if source_url != product.get("url"):
            raise ValueError("source URL must exactly match the product URL stored in the catalogue")
        observed_at = args.observed_at or datetime.now().astimezone().isoformat(timespec="seconds")
        parsed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("--observed-at must include a timezone offset")
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            raise ValueError("product source URL must be HTTPS")

        document = json.loads(HISTORY.read_text(encoding="utf-8"))
        canonical = json.dumps(
            {
                "product_id": args.product_id,
                "observed_at": observed_at,
                "price_krw": args.price_krw,
                "availability": args.availability,
                "source_url": source_url,
            },
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        snapshot_id = "manual-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:20]
        if any(item.get("snapshot_id") == snapshot_id for item in document.get("snapshots", []) if isinstance(item, dict)):
            raise ValueError(f"identical observation already recorded: {snapshot_id}")
        snapshot = {
            "snapshot_id": snapshot_id,
            "product_id": args.product_id,
            "seller": product.get("site", ""),
            "observed_at": observed_at,
            "source_type": "manual_check",
            "source_name": product.get("site", "판매처"),
            "source_url": source_url,
            "availability": args.availability,
            "price_krw": args.price_krw,
            "currency": "KRW",
            "verification_note": args.note.strip(),
        }
        document.setdefault("snapshots", []).append(snapshot)

        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from validate_price_history import known_product_ids, validate_history

        errors = validate_history(document, known_product_ids())
        if errors:
            raise ValueError("snapshot validation failed: " + "; ".join(errors))
        temporary = HISTORY.with_suffix(HISTORY.suffix + ".tmp")
        temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(HISTORY)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Recorded {snapshot_id} for {args.product_id}; catalogue price was not changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
