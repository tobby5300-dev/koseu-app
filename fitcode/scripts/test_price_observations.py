#!/usr/bin/env python3
"""Deterministic tests for MAJORFIT's local price-observation trust rules."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"


def main() -> int:
    source = INDEX.read_text(encoding="utf-8")
    start = source.index("  const PRICE_OBSERVATION_FRESH_DAYS = 30;")
    end = source.index("  const STORE_MONTHLY_PURCHASE_LIMIT", start)
    helpers = source[start:end]

    checks = r"""
const assert = (condition, message) => {
  if (!condition) throw new Error(message);
};
const now = Date.parse("2026-12-31T03:00:00.000Z"); // 2026-12-31 12:00 KST

const history = window.__mfPriceHistoryAudit({
  history: [
    {date:"2026-12-30", price:55000},
    {date:"2026-12-01", price:50000},
    {date:"2026-12-01", price:50000},
    {date:"2026-02-30", price:40000},
    {date:"2027-01-01", price:40000},
    {date:"2026-12-31T00:00:00Z", price:40000},
    {date:"2026-12-29", price:999}
  ]
}, now);
assert(history.valid_count === 2, "only valid, dated, in-range prices should be retained");
assert(history.duplicate_count === 1, "same-day duplicate observations should be counted once");
assert(history.invalid_count === 4, "invalid dates, future dates and invalid prices should be rejected");
assert(history.latest.date === "2026-12-30" && history.latest.price === 55000,
  "the latest observation must be chosen by date, not array position");

const boundary = window.__mfPriceHistoryAudit({
  history:[{date:"2026-12-01", price:42000}]
}, now).latest;
assert(boundary.ageDays === 30 && boundary.isFresh === true,
  "the 30-day freshness boundary should be inclusive");
const stale = window.__mfPriceHistoryAudit({
  history:[{date:"2026-11-30", price:42000}]
}, now).latest;
assert(stale.ageDays === 31 && stale.status === "stale",
  "observations older than 30 days must be stale");

const legacy = window.__mfPriceHistoryAudit({price:39000, history:[]}, now).latest;
assert(legacy.status === "unknown" && legacy.isFresh === false,
  "undated legacy prices must not be treated as fresh");
assert(latestManualPrice({price:39000, history:[]}) === 0,
  "undated legacy prices must not enter purchase estimates");

const targetFresh = window.__mfPriceTargetStatus({
  targetPrice:50000, history:[{date:"2026-12-01", price:49000}]
}, undefined, undefined, now);
assert(targetFresh.reached === true, "a fresh observation at or below target should trigger target status");
const targetStale = window.__mfPriceTargetStatus({
  targetPrice:50000, history:[{date:"2026-11-30", price:49000}]
}, undefined, undefined, now);
assert(targetStale.reached === false, "a stale observation must not trigger target status");
const targetFuture = window.__mfPriceTargetStatus({
  targetPrice:50000, history:[]
}, 49000, "2027-01-01", now);
assert(targetFuture.reached === false, "a future-dated manual entry must not trigger target status");

const alertItem = {
  id:"alert-1", targetPrice:50000,
  history:[{date:"2026-12-31", price:49000}]
};
assert(window.__mfMarkPriceTargetAlert(alertItem, undefined, undefined, now) === true,
  "a fresh qualifying target should alert once");
assert(window.__mfMarkPriceTargetAlert(alertItem, undefined, undefined, now) === false,
  "the same target observation must not alert twice");

const staleSignal = window.__mfPriceWatchSignal({
  history:[
    {date:"2026-09-01", price:70000},
    {date:"2026-10-01", price:75000},
    {date:"2026-11-30", price:60000}
  ]
}, now);
assert(staleSignal.status === "stale" && staleSignal.label === "가격 재확인 필요",
  "stale histories must not produce a buy-timing signal");
const invalidSignal = window.__mfPriceWatchSignal({
  history:[{date:"2027-01-01", price:30000}]
}, now);
assert(invalidSignal.status === "invalid",
  "future-only history must be identified as invalid");

const checkoutUnsorted = latestFreshCheckout({
  checkoutHistory:[
    {date:"2026-12-30", totalPrice:57000, itemPrice:55000, shippingFee:3000, discount:1000},
    {date:"2026-10-30", totalPrice:53000},
    {date:"2026-12-10", totalPrice:59000},
    {date:"2027-01-01", totalPrice:45000}
  ]
}, now);
assert(checkoutUnsorted && checkoutUnsorted.date === "2026-12-30" &&
  checkoutUnsorted.totalPrice === 57000,
  "checkout history must select the newest valid date even when rows are unsorted");
assert(latestFreshCheckout({
  checkoutHistory:[{date:"2026-11-30", totalPrice:57000}]
}, now) === null,
  "stale checkout totals must be excluded");
assert(latestFreshCheckout({
  checkoutHistory:[{date:"2027-01-01", totalPrice:45000}]
}, now) === null,
  "future checkout totals must be excluded");

console.log("MAJORFIT price-observation freshness tests passed");
"""

    js = (
        "const localStorage = {getItem:() => null, setItem:() => {}};\n"
        "const window = {};\n"
        + helpers
        + checks
    )
    result = subprocess.run(
        ["node", "-e", js],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    print(result.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
