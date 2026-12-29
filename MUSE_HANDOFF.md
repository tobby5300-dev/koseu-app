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

## Historical implementation — round84 product-image board (not the final user requirement)
- The main `#heroTry` visual is now a product-matched board, not a static age/occasion reference image. Do not restore the unrelated `aiLookImg` reference photo as though it showed the selected products.
- Every purchasable visual tile in `[data-outfit-visual="matched"]` uses the same product object, product ID, and image URL as its matching `.prod-card`. Keep `data-product-visual-id/kind/image` and `data-product-card-id/kind/image` paired.
- Product swap and lock controls live in `#heroTry`; their handlers must query `box`, not `todayOutfitTarget`. Candidate selection remains in `todayOutfitTarget`. Any outfit change must rerender both the product-matched preview and the recommendation cards from `heroPicks`.
- Owned wardrobe pieces are represented as owned items in the preview and must not appear as new-purchase cards. When an owned item has no registered photo, show an explicit missing-photo state rather than a catalogue garment.
- The preview is intentionally honest: it is a product-image outfit board, not a newly generated AI try-on. Do not label it AI-generated or substitute unrelated images. A true generated try-on requires a model that receives the exact selected item references, suitable consent and a privacy/cost review.
- Regression tests verify image URL/product ID equality after initial render, item swaps, alternate outfits, candidate selection, and wardrobe ownership. Preserve these in `fitcode/scripts/test_app.py` and `fitcode/scripts/test_browser.py`.

## Current non-negotiable requirement — full-body AI outfit try-on (supersedes the round84 hero layout)

The user's actual request is **not** to replace the full-body model photo with four separate product pictures. The round84 four-tile board is not an acceptable final hero and must not be treated as completion.

- Keep a prominent, full-body human model image in the main outfit experience. The image must show a coherent head-to-toe outfit, not a grid/collage of individual catalog pictures.
- The selected outer/top/bottom/shoes product references must come from one frozen `heroPicks` snapshot. A genuine virtual try-on model must use those exact product image references to render the model wearing the selected outfit. Keep original seller product cards as the purchase evidence beside/below the model.
- When any product is swapped, replaced, locked/unlocked, or a different outfit is selected, invalidate the old try-on result. The visible model photo may only be shown as the generated result for the current product snapshot. Never leave a stale model image beside new product cards.
- Product cards remain linked to the exact selected product IDs, source image URLs, names, and seller links. The generated try-on image is a visualization, not the source of product truth; seller photos and details remain the purchase reference.
- Do not use a generic model/lookbook image and claim it is wearing the selected SKUs. A generic fallback must be clearly labeled as a style reference, not exact try-on.
- Do not use a four-tile product board as the main outfit picture. Individual product thumbnails remain useful in product cards and the catalogue, but are secondary to the full-body model image.
- Keep all seven result tabs separate and functional: 맞춤 기준, 오늘의 코디, 자리별 코디, 이번 주 코디 계획, 사진 입혀보기, 상품·가격, 옷장·핏 기록. Do not flatten them into one long page or restore all panels to a single screen. Keep mobile tab navigation usable.
- No paid API, subscription, or GPU spend without the user's explicit approval. Check the exact model, weights, and all third-party component licenses before integration. FastFit supports multi-reference outfits including shoes but its code and weights are under a non-commercial license; do not use it in this commerce-oriented platform without a commercial license. FASHN VTON v1.5 is Apache-2.0, but its documented categories are tops, bottoms, and one-pieces (no shoes) and practical inference requires a GPU; it is not by itself a complete four-item solution.
- Do not send user-uploaded body photos or product images to an external service without a clear opt-in explaining what leaves the device, the provider, retention, and deletion path.
- If a compliant no-cost multi-item model/backend is not available, state the blocker. Do not fake the result, silently omit the model photo, or call a product collage an AI fit image.

### Acceptance checks before calling this feature complete
1. The hero contains one full-body person/model image and not a product-tile grid.
2. The inference request and rendered product cards reference the same current snapshot for outer/top/bottom/shoes.
3. After each product change, the former generated image is invalidated and the new image is generated for the updated snapshot.
4. A visual browser test confirms the model is wearing the selected categories; the original product cards remain available to inspect and buy.
5. All seven result tabs remain separate and working on desktop and mobile.
6. No external image transfer occurs before an explicit consent action; free-only and license requirements pass.
7. The app does not describe model output as a size/fit guarantee; it is a visual estimate.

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
