#!/usr/bin/env python3
"""Conservative, opt-in HTTP reachability audit for catalogue product and image URLs.

This does not scrape pages, parse prices, infer stock, or verify that an image
visually matches a product. HTTP 403/429 responses are classified as blocked,
not dead. Reports are generated as CI artifacts and never rewrite the catalogue.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOGUES = [ROOT / "data/products.json", ROOT / "data/products-ably.json", ROOT / "data/products-temuali.json"]
HOST_LOCKS: dict[str, threading.Semaphore] = {}
LOCK = threading.Lock()
USER_AGENT = "MAJORFIT-Link-Audit/1.0 (+https://github.com/tobby5300-dev/koseu-app; low-rate quality check)"


def host_lock(url: str) -> threading.Semaphore:
    host = (urlsplit(url).hostname or "").lower()
    with LOCK:
        if host not in HOST_LOCKS:
            HOST_LOCKS[host] = threading.Semaphore(1)
        return HOST_LOCKS[host]


def request_status(url: str, timeout: float) -> tuple[int | None, str, str, float]:
    started = time.monotonic()
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    req = urllib.request.Request(url, headers=headers, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, "head", response.geturl(), time.monotonic() - started
    except urllib.error.HTTPError as exc:
        if exc.code not in (405, 501):
            return exc.code, "head", exc.geturl(), time.monotonic() - started
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, type(reason).__name__, url, time.monotonic() - started

    # A small ranged GET is used only when HEAD is explicitly unsupported.
    headers["Range"] = "bytes=0-0"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            response.read(1)
            return response.status, "range_get", response.geturl(), time.monotonic() - started
    except urllib.error.HTTPError as exc:
        return exc.code, "range_get", exc.geturl(), time.monotonic() - started
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, type(reason).__name__, url, time.monotonic() - started


def classify(status: int | None) -> str:
    if status is None:
        return "network_error"
    if 200 <= status < 400:
        return "reachable"
    if status in (401, 403, 407, 429):
        return "blocked_or_rate_limited"
    if status in (404, 410):
        return "not_found"
    if status >= 500:
        return "server_error"
    return "http_error"


def collect_records() -> list[dict]:
    rows = []
    for path in CATALOGUES:
        data = json.loads(path.read_text(encoding="utf-8"))
        products = data.get("products", []) if isinstance(data, dict) else data
        for item in products:
            if not isinstance(item, dict):
                continue
            for field in ("url", "img"):
                value = item.get(field, "")
                if isinstance(value, str) and value.startswith("https://"):
                    rows.append({
                        "catalogue": path.name,
                        "product_id": item.get("id", ""),
                        "seller": item.get("site", ""),
                        "product_name": item.get("name", ""),
                        "field": field,
                        "url": value,
                    })
    # De-duplicate requests while preserving every product reference in output.
    unique = {}
    for row in rows:
        unique.setdefault((row["field"], row["url"]), []).append(row)
    return [{"field": key[0], "url": key[1], "references": refs} for key, refs in unique.items()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Opt-in, low-rate URL reachability audit")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--limit", type=int, default=0, help="Limit unique URLs; 0 checks all")
    parser.add_argument("--output", type=Path, default=Path("url-audit-report"))
    args = parser.parse_args()
    if not 1 <= args.workers <= 20 or not 2 <= args.timeout <= 30:
        parser.error("workers must be 1..20 and timeout 2..30 seconds")

    records = collect_records()
    if args.limit:
        records = records[:args.limit]
    tasks = []
    for record in records:
        refs = record["references"]
        tasks.append((record, refs[0]["url"]))
    results = []
    def check(task):
        record, url = task
        with host_lock(url):
            status, method, final_url, elapsed = request_status(url, args.timeout)
        return {
            "field": record["field"], "url": url, "status": status,
            "classification": classify(status), "method": method,
            "final_url": final_url, "elapsed_seconds": round(elapsed, 3),
            "reference_count": len(record["references"]),
            "references": record["references"],
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(check, tasks):
            results.append(result)

    args.output.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    summary = Counter(row["classification"] for row in results)
    payload = {
        "generated_at_utc": stamp,
        "unique_urls_checked": len(results),
        "unique_product_and_image_urls_in_catalogues": len(collect_records()),
        "scope": "HTTP reachability only; not a price, inventory, policy, or visual-match verification",
        "summary": dict(summary),
        "results": results,
    }
    json_path = args.output / "url-audit.json"
    csv_path = args.output / "url-audit.csv"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["field", "url", "status", "classification", "method", "final_url", "elapsed_seconds", "reference_count"])
        writer.writeheader()
        for row in results:
            writer.writerow({key: row.get(key) for key in writer.fieldnames})
    print(f"MAJORFIT URL audit: {len(results):,} unique URLs · {dict(summary)}")
    print("HTTP reachability only. Blocked/rate-limited responses are not treated as dead links.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
