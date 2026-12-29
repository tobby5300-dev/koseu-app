# MUSE HANDOFF — MAJORFIT design preservation

**This is a standing instruction for Muse and every AI/code contributor working in this repository.**

The MAJORFIT homepage now has an intentional premium editorial art direction. Do not revert it during product collection, catalogue expansion, data regeneration, or app maintenance.


## Latest round to preserve — round83 product browser
- The existing `상품·가격` result sheet now begins with a multi-store catalogue browser. Keep its `상품 둘러보기` panel and its search, category, gender, seller, minimum/maximum price, sorting, and 24-at-a-time pagination controls.
- Product cards reuse the existing catalogue fields and local favourites store. Keep favourites in the browser's existing local storage; do not add account registration, a server, analytics upload, or a paid API for this feature.
- Preserve the visible disclaimer: catalogue price and stock are not real-time and must be checked at the seller before purchase.
- Round83 code and responsive styles live in `fitcode/index.html` and `fitcode/assets/majorfit-editorial.css`; the service-worker cache key is bumped in `fitcode/sw.js`.
- Regression coverage lives in `fitcode/scripts/test_app.py` and `fitcode/scripts/test_browser.py`. Do not remove these tests when refreshing the UI.
- This round intentionally does not modify any product catalogue, product collection queue, hero image, or editorial design foundation.

## Latest round to preserve — round84 exact product/outfit matching
- The main `#heroTry` visual is now a product-matched board, not a static age/occasion reference image. Do not restore the unrelated `aiLookImg` reference photo as though it showed the selected products.
- Every purchasable visual tile in `[data-outfit-visual="matched"]` uses the same product object, product ID, and image URL as its matching `.prod-card`. Keep `data-product-visual-id/kind/image` and `data-product-card-id/kind/image` paired.
- Product swap and lock controls live in `#heroTry`; their handlers must query `box`, not `todayOutfitTarget`. Candidate selection remains in `todayOutfitTarget`. Any outfit change must rerender both the product-matched preview and the recommendation cards from `heroPicks`.
- Owned wardrobe pieces are represented as owned items in the preview and must not appear as new-purchase cards. When an owned item has no registered photo, show an explicit missing-photo state rather than a catalogue garment.
- The preview is intentionally honest: it is a product-image outfit board, not a newly generated AI try-on. Do not label it AI-generated or substitute unrelated images. A true generated try-on requires a model that receives the exact selected item references, suitable consent and a privacy/cost review.
- Regression tests verify image URL/product ID equality after initial render, item swaps, alternate outfits, candidate selection, and wardrobe ownership. Preserve these in `fitcode/scripts/test_app.py` and `fitcode/scripts/test_browser.py`.

## Must keep
1. Landing hero image: `fitcode/assets/hero-fashion-editorial.webp` (photographic fashion campaign image; no cartoon, robot, mascot, sticker, or clip-art).
2. Editorial design system: `fitcode/assets/majorfit-editorial.css`.
3. The stylesheet link and hero image reference in `fitcode/index.html`.
4. The current profile intake flow, outfit recommendation logic, local privacy protections, wardrobe and fit features, and all current result-page interactions.

## Forbidden accidental regressions
- Do not reconnect `assets/ai-stylist-hero.svg` to the hero.
- Do not replace the hero photo with a flat illustration or an AI-looking robot/mascot graphic.
- Do not remove or override `majorfit-editorial.css`.
- Do not rewrite all of `index.html` just to insert product counts or refresh product records. Make a minimal, context-preserving edit or merge the code changes.
- Do not change the editorial palette back to orange/purple gradients, generic app onboarding cards, or mixed design systems.

## Product-data work protocol
- Catalogue collection and product data updates are welcome; the product database is important.
- Keep data ingestion separate from visual redesign. When a product sync touches `index.html`, preserve the hero block, CSS link, metadata, UX, and scripts exactly; only update the intended product-data section.
- For design-only changes, do not touch `fitcode/data/products.json` or `fitcode/data/product_queue.json`.
- After any catalogue update, compare the homepage with the live editorial design and run a desktop/mobile smoke test before merging.

## Required pre-merge checklist
- [ ] The hero uses `assets/hero-fashion-editorial.webp`.
- [ ] `assets/majorfit-editorial.css` remains linked.
- [ ] No cartoon/robot/mascot illustration has returned.
- [ ] The product database and Muse collection queue were not unintentionally reverted.
- [ ] Existing recommendation, size, wardrobe, fit feedback, and privacy behaviour still works.

If a product-generation tool outputs a whole replacement `index.html`, merge only the product-data delta into the current file. Never accept the generated page wholesale.
