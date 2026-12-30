# MAJORFIT catalogue quality and verification operations

## Read-only catalogue audit

Run from the repository root:

~~~bash
python fitcode/scripts/catalogue_quality_report.py --output catalogue-quality-report
~~~

The report produces:
- catalogue-quality.json: catalogue totals, duplicate checks, colour gaps, gender-title/tag conflicts, and missing per-product verification timestamps.
- color-review-queue.csv: products whose colour is blank. Verify the seller's product page or inspect a confirmed product photo before entering a colour; never infer a colour from a product name alone.
- gender-conflicts.csv: title/tag conflicts to inspect. The app's production guard should keep these records out of the contradictory gender profile until the catalogue record is reviewed.
- mixed-gender-review.csv: titles without an explicit 남녀공용 or unisex marker that contain both male and female audience terms. A generic '공용' token alone is not enough to override a one-sided gender marker. These are treated as ambiguous rather than definite tag errors, but their image is held out of gendered recommendations until the image review state is explicitly marked matched.

The report does not modify catalogue data.

## Product verification freshness

The app labels individual evidence by its last verified date instead of treating any old timestamp as current:
- Price: recent for 7 days; recheck recommended after 7 days; stale after 30 days.
- Stock: recent for 1 day; recheck recommended after 1 day; stale after 3 days.
- Product URL reachability: recent for 7 days; recheck recommended after 7 days; stale after 30 days.
- Image review: recent for 180 days; recheck recommended after 180 days; stale after 365 days.

All freshness dates are interpreted in Korea Standard Time. Date-only ISO values are accepted. Datetimes must include a timezone offset. Invalid or future-dated values are never treated as verification evidence. Current catalogue baseline has no product-level price, stock, URL, or image verification timestamps, so those fields correctly remain "개별 확인 기록 없음" until an observed check is recorded.

The quality report includes a `verification_freshness` breakdown and `verification-refresh-queue.csv` for stale, aging, or invalid records. Missing evidence is counted separately and is not fabricated.

## Record a manually observed price or stock state

Only after a person opens the exact seller product page and checks its current state:

~~~bash
python fitcode/scripts/record_price_snapshot.py \
  --product-id musinsa-7059357 \
  --availability in_stock \
  --price-krw 34900 \
  --confirm-manual-check \
  --note "상품 상세 페이지에서 판매가와 재고 옵션 확인"
~~~

Use out_of_stock or unknown when appropriate. Do not enter a price for an out-of-stock observation. The command appends an immutable source-linked observation to data/price-history.json; it never overwrites products.json or treats an unobserved price as current. The observation timestamp must include a timezone. API and partner-feed observations require a separate permissions record and are not created by this manual command.

## Incremental URL reachability audit

The audit can persist a state file and check only URLs that have not been checked before or whose last check is older than the refresh window:

~~~bash
python fitcode/scripts/audit_product_urls.py \
  --changed-only \
  --refresh-days 30 \
  --state-file .cache/majorfit-url-audit-state.json \
  --limit 500
~~~

The scheduled GitHub Actions workflow caches this state between runs. Each scheduled pass checks up to 500 due URLs and continues with the remaining unseen/expired URLs on later runs. A 403 or 429 is recorded as blocked/rate-limited, not as a dead link. HTTP reachability does not confirm product identity, current price, stock, or visual image match.

## Regression checks

~~~bash
python fitcode/scripts/test_data_quality.py
python fitcode/scripts/validate_products.py
python fitcode/scripts/validate_price_history.py
~~~
