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

## Avatar-first virtual try-on architecture — user's clarified direction

The intended sequence is **create the user's anonymous virtual model first, then dress that same model in the exact selected products**. Do not replace the person with a collage of product thumbnails.

### 1. Build a Korean-reference body avatar
- Use the latest publicly documented Size Korea 8th anthropometric survey and its 3D standard body-shape references as the source for Korean body proportions, not a randomly generated "fashion body".
- Size Korea announced on 2026-11-02 that 8th-survey 3D standard body shapes for men and women in their 20s, 30s, 40s, 50s and 60s are registered; source file formats include OBJ, STL, PLY, IGS, STP and ASC. Use the appropriate age/sex cohort as the starting body mesh.
- Apply the user's entered height to scale the base mesh. Use weight/BMI only as a cautious body-volume adjustment informed by cohort distribution; height + weight + age cannot determine exact waist, chest, hip, muscle or fat distribution. Where better accuracy is needed, use optional user-entered circumferences/fit measurements already supported by the app. Label inferred details as a visual estimate, never as a scan or exact measurement.
- The currently announced 3D standard-shape cohorts cover adults in their 20s–60s. Do not silently apply an adult body mesh to a minor or a 70+ user. Until a verified suitable shape cohort exists for those ages, use a clearly disclosed generic silhouette or mark the feature unavailable for that age group.
- Generate or select a **fictional, non-identifiable Korean-looking face/model appearance** and keep it consistent for the session. Do not claim there is a scientifically defined "average Korean face": Size Korea is an anthropometric/body-shape source, not a national average-face dataset. Do not copy a real person's face or use identifiable scan images as the avatar face.
- Keep the virtual model's identity, proportions, pose framing and skin/face appearance stable when products change. The user should see the same avatar with different outfits, not a new random person for each try-on.
- Prefer client-side body geometry rendering from properly licensed source-derived parameters when practical. Before bundling or redistributing raw Size Korea 3D files, verify the exact terms for those files. The published general data terms require attribution to the National Institute of Technology and Standards/related operators, prohibit selling the data to other corporations/groups/individuals, and allow anonymized data to be used for commercial and non-commercial R&D. Obtain clarification or separate approval for non-public/bulk 3D-shape data; do not assume raw meshes can be mirrored in a public repository.

### 2. Dress the avatar with the exact selected products
- Build one immutable per-render snapshot from the currently selected `heroPicks`: outer, top, bottom and shoes product IDs plus their exact source image URLs.
- Send that snapshot's reference images to a true multi-reference virtual try-on model and render one coherent, full-body outfit on the already-created avatar. The primary hero must be one person wearing the outfit, not four product tiles.
- Keep the original seller product cards beside/below the model as the commercial source of truth. The generated photo is a visualization; it must never replace the actual source product details, seller URL or price.
- On product swap, candidate selection, alternate outfit, lock/unlock or wardrobe change, invalidate the previous render and regenerate from the new snapshot. While generation is running, show a neutral loading state or the last image with a clearly visible stale-state warning; never imply an old image represents the new SKU selection.
- Do not trust a generated picture as proof that every logo, pattern, material or silhouette is exact. Test the rendered result against all source items; disclose visual simulation limits and retain links to the real product images.

### 3. Model candidates and current blocker
- Oxygen-TryOn (JD/Oxygen AIGC Group, arXiv:2607.21694, July 2026) is a technically relevant candidate: its report/README describes variable multi-item references, clothing, outerwear and footwear, and says it can dress stylized 3D avatars. This matches the intended flow unusually well.
- However, the public GitHub README still lists the online demo, inference code and model weights as roadmap inputs/unreleased. The repository does not provide a confirmed production-ready inference package or an explicit commercial-use license for the full stack. Treat it as a research candidate only; do not describe it as an available, free, commercially approved runtime.
- FastFit remains unsuitable for this commercial shopping app without a commercial license (non-commercial license). FASHN VTON v1.5 alone is not a complete outer/top/bottom/shoes solution because its documented categories do not include shoes.
- Do not add a paid API, paid cloud GPU, subscription or other cost-bearing inference provider without explicit user approval. No API key, access token, user photo or selected-product image may be sent outside the browser before explicit, informed consent identifying the provider, payload, retention/deletion and purpose.
- If no free, commercially compatible runtime is available, deliver the avatar-body prototype separately from the garment-generation stage, and clearly label what is and is not active. Do not fake AI try-on with generic model photographs or product-tile collages.

### 4. Acceptance checks
1. One stable, full-body Korean-reference avatar is created from the user's age cohort and selected body profile; user height affects model scale and weight affects only appropriately qualified body-volume estimates.
2. The hero shows one coherent person wearing the current outfit, not a four-image grid.
3. The same avatar identity and proportions survive outfit changes.
4. Outer/top/bottom/shoes in the inference request match the current seller cards by product ID and source image URL.
5. Changing a product invalidates the old image; the new image is tied to the new outfit snapshot.
6. Users can inspect original product photos, price evidence and seller links independently of the generated image.
7. All seven existing result tabs remain separate and functional on desktop and mobile.
8. Source data attribution, license and redistribution restrictions are satisfied; no paid inference or external personal-data transfer occurs without explicit approval.
9. Results are labeled as visual styling estimates, not size fit guarantees.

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

## Round85 — full-body AI try-on is now the primary hero preview
- The main hero must show one full-body human model image, not a four-tile product board. The profile-matched source image comes from the existing lookImageSrc(look, activeSeason()) routing, which already respects gender, age cohort, height band and BMI/body-shape rules.
- The hero uses the public Leffa ZeroGPU endpoint at https://monk7-vtryon-a.hf.space. Generation is on-demand only and requires the explicit mfAiTryOnConsent checkbox. Never call the remote endpoint automatically on page load or on profile changes.
- The current client sends only the app's selected full-body model image and catalogue garment images. It never reads or sends mfPhotoInput / mfPhotoInput2 user-uploaded photos, and it does not send the age/height/weight fields as separate request values.
- Garment operations are sequential: top → outerwear → bottoms. The model returns one full-body generated image, displayed in #mfAiTryOnImage. Shoe images remain product-card references because this Leffa API does not support footwear try-on.
- Exact seller item IDs, original product image URLs, seller pages, and purchase cards remain the purchase truth; generative output can alter logos, seams, colour and fit and must be described as a visual estimate only.
- A closed '상품 사진 참고 보기' details element can show original product photos for cross-checking. These four separate photos must never be called the AI result.
- The app displays third-party image-transfer consent, and fitcode/privacy.html discloses the external processing. The generated result is held in page memory only by this app; it is not added to localStorage. Third-party processing is still subject to Hugging Face's terms and operating policy.
- Use anonymous/free inference only. ZeroGPU has a daily anonymous GPU quota; never add a paid token, paid inference API, or recurring GPU cost without explicit user approval.
- Do not advertise the feature as an all-category, exact-fidelity outfit engine. Revisit footwear and true single-pass multi-reference try-on only when a free, commercially suitable, technically available model has been verified.
- Preserve all seven result tabs, the product catalog browser, existing lookbook and wardrobe tools, editorial stylesheet, and seller purchase links.

## Round87 — AI look is the visual priority; secondary tools are foldered
- The result screen's primary reading order is: AI full-body try-on image, selected purchasable items in one horizontal rail, and then secondary information folders.
- Weather, occasion and style filters are grouped under the closed-by-default "코디 상황 · 날씨 · 스타일" disclosure. The seven existing result tabs remain intact inside the closed-by-default "다른 정보와 관리 도구" folder.
- The product rail uses the exact same product-card DOM and item IDs as the seller cards. It is a horizontal scroll row on both desktop and mobile; never substitute the reference-photo collage for the AI result.
- The hero labels its age/gender-selected source image as an age-group style reference, not a statistically averaged Korean face or a size-accurate 3D avatar. Current lookbook base assets are cropped around the head/face; validate that a replacement synthetic Korean full-body asset shows head, torso, legs and feet before enabling Leffa inference with it.
- The AI provider must remain free/no-token by default. Leffa's public ZeroGPU endpoint is quota-limited; it supports sequential upper/lower garments but not footwear. Do not describe this as unlimited free service, exact product fidelity, or complete footwear try-on. BFL FLUX VTO is multi-reference but paid and must not be wired in without explicit approval.
- The Size Korea 8th-survey 3D shapes are not bundled or redistributed. The public 3D search requires login and the portal's terms prohibit unauthorized commercial use/redistribution; obtain written permission before using those assets in MAJORFIT.
- Preserve the seven tabs, seller product cards and external link actions, consent gate, local profile-data handling, and editorial visual system.


## Round91 — dated price observation trust and purchase planning
- Price records are manual, device-local observations only; do not introduce scraping, background monitoring, server uploads, or paid APIs as part of this feature.
- Accept only integer prices from 1,000 to 2,000,000 KRW with a valid `YYYY-MM-DD` date interpreted in Korea Standard Time. Reject malformed dates, impossible calendar dates, future dates, and date-time strings.
- A manual observation is fresh for 30 calendar days inclusive. An undated legacy price may be shown as unverified context but must not be used in purchase estimates, target-price alerts, or buy-timing signals.
- Duplicate same-product observations with the same date and price are counted once. Invalid and duplicate rows are disclosed in the record audit; do not silently promote them to fresh evidence.
- Purchase timing signals require at least three valid observations across at least seven days, and a stale latest observation suppresses the timing signal until the user records a fresh price.
- Purchase totals and seller comparisons use only dated checkout totals that are valid and no more than 30 days old. Choose the newest valid checkout date, not merely the last array entry, because locally stored or restored records may be out of order.
- Keep the user's manual price, checkout, target-price and monthly-budget records in browser localStorage. This is not automatic price collection, a live price feed, or a guaranteed alert service.
- Regression tests: `fitcode/scripts/test_price_observations.py`, executed by `.github/workflows/majorfit-quality.yml`. Keep fixed-clock boundary tests for KST date handling, malformed/future dates, stale records, duplicate history, target alerts and unordered checkout rows.
- The service-worker cache key is bumped to `majorfit-2027-01-02-v41-round93-launch-copy` so clients fetch the updated HTML. Keep this cache version in sync with future front-end changes.
- This round does not change product catalogues, recommendation ranking data, AI try-on requests, the seven result sheets, image-consent rules, or the editorial homepage.


## Round92 — Gemini-inspired trend scoring and immutable try-on binding
- Added fitcode/assets/fitcode-trend-sync.js as a local, dependency-free helper exposing scoreTrendProduct(), bindLookSlots(), and buildTryOnPipeline().
- scoreTrendProduct() adds a bounded, explainable trend relevance score from the already-curated data/trends.json season, age-band, height-band and color fields. It only affects ranking when updated_at is a valid KST date no more than 30 days old; missing, malformed, future or stale trend data contributes zero.
- Trend scoring remains a small ranking signal and does not override gender, occasion, body/fit, budget, product-evidence, personal-feedback or availability constraints. Existing catalogues are not altered.
- bindLookSlots() creates a frozen snapshot of selected outer/top/bottom/shoes products, preserving exact catalogue IDs, image sources and seller URLs without mutating heroPicks.
- buildTryOnPipeline() creates the matching frozen Leffa request snapshot. Only selected top/outer/bottom garments with valid image sources are inference steps; shoes remain reference-only purchase items because the current free Leffa endpoint does not support footwear.
- The try-on client builds one snapshot at the start of a render and keeps using it through all sequential garment steps. Existing product/profile/plan signature checks still cancel stale work; a changed product ID or image source invalidates the old result.
- No additional API, scraping, paid GPU, token, background service, analytics upload or personal-photo transfer was introduced. Existing explicit AI image-transfer consent remains mandatory. The app still never forwards mfPhotoInput/mfPhotoInput2 user-uploaded photos to Leffa.
- Tests: fitcode/scripts/test_trend_sync.js, run by majorfit-quality.yml, covers trend freshness, invalid/future dates, score reasons, immutable slot snapshots, selected upper plan, exact product references, shoe reference-only handling, SKU/image invalidation and unsafe image rejection.
- DATA_VERSION and the PWA shell cache are bumped to 2027-01-02-round92-trend-sync and majorfit-2027-01-02-v41-round93-launch-copy.
- This round does not change product catalogue files, the editorial hero, the seven result tabs, or the no-paid-services policy.


## Round93 — public launch copy and share-preview clarity
- Updated the portal headline to the agreed MAJORFIT positioning, “나를 가장 잘 아는 AI 스타일리스트”, and made the subheading explain body/preferences/budget/wardrobe plus real-product linking in one sentence.
- Rewrote page description and Open Graph/Twitter share metadata around the concrete user value: body-aware outfits, real products, wardrobe use and fit records. Existing 1200×630 social preview image is unchanged pending a branded creative review.
- Added app regression assertions for the hero value proposition, social metadata, app version and service-worker cache version.
- No catalogue, personal data, AI model, API, analytics collection, paid service or layout structure changed. No social account posts were published by this PR.
- DATA_VERSION is 2027-01-02-round93-launch-copy; app version is 2027-01-02 · AI93; service-worker cache is majorfit-2027-01-02-v41-round93-launch-copy.
- Public sharing metadata uses `MAJORFIT Style` as a fashion-category descriptor to distinguish the service from unrelated fitness and other same-name results. Do not claim trademark availability; check KIPRIS by relevant NICE classes before commercial brand expansion.


## Round94 — free, public feedback channel
- The site footer includes a clearly labeled "서비스 피드백" link to `.github/ISSUE_TEMPLATE/majorfit-feedback.yml` through the repository's public Issues page.
- This channel is intentionally public: a submitted report is visible to visitors and may be indexed. The form warns users not to submit names, contact details, age, sex, height, weight, photos, order IDs or other personal data. Do not describe this channel as private or anonymous.
- The form collects feature usage, perceived outfit match, product-information usefulness, fit-information usefulness, free-text friction reports, improvement priorities and reuse intent. It does not request account credentials or body measurements.
- This is a no-cost fallback that uses the existing GitHub connection, not TinyFish metered browser automation. Never change the GitHub account identity to work around a separate automation-wallet balance.
- DATA_VERSION is `2027-01-02-round94-free-feedback`; app version is `2027-01-02 · AI94`; service-worker cache is `majorfit-2027-01-02-v42-round94-free-feedback`.
- Preserve the existing product catalogue, AI try-on/privacy consent, seven result sheets, wardrobe data, editorial layout, and all no-paid-service constraints.


## Round95 — organic discovery and service guide
- Added `fitcode/guide.html`, a crawlable, Korean-language public guide describing the real profile-to-outfit flow, wardrobe use, product/fit references, privacy controls, and the limits of size, live price/stock, and free AI try-on.
- Added guide links from the existing first-screen helper links and site footer without changing the editorial hero, intake steps, product data, recommendation logic, AI try-on consent, or the seven result sheets.
- Updated `fitcode/sitemap.xml` with the homepage and the guide, both using the actual release date 2027-01-02. `robots.txt` already points to that sitemap and remains unchanged.
- Added `fitcode/scripts/test_public_discovery.py` and wired it into `.github/workflows/majorfit-quality.yml` to validate canonical/meta/social tags, honest disclosures, homepage navigation, sitemap URL uniqueness and robots linkage.
- This is an organic-discovery improvement, not a promise of ranking or indexing. Search Console ownership verification is still a manual owner step; do not claim that a sitemap submission or indexing request occurred.
- No analytics, cookies, trackers, external SEO SaaS, paid APIs, ads, paid browser automation, or personal-data collection were added. Preserve the existing catalogue and privacy boundaries.


## Round95 — organic discovery and repository entry point
- The root `README.md` now introduces the public MAJORFIT Style web app first, with direct links to the live app, the Korean usage guide, and the public feedback form.
- The prior Koseu FastAPI/SQLite project documentation remains below the MAJORFIT section and is not deleted.
- Keep the README honest about size recommendations and catalogue price/stock limitations. Do not add invented user counts, testimonials, conversion rates, rankings, or endorsements.


## Round96 — public beta launch and free search discovery
- Keep `fitcode/beta.html` as the shareable MAJORFIT public beta landing page. It is separate from the core app and links to app start, the service guide, privacy information and public feedback.
- Keep the beta page in `fitcode/sitemap.xml`, linked from the guide and featured in the root README.
- Keep `fitcode/7f3c9a2d5e614b8c9d0f2a6e4b1c7d83.txt` and `.github/workflows/majorfit-indexnow.yml`. The text file is a public IndexNow verification key (not a password or private credential). The workflow uses its exact key location to notify participating search engines about changed HTML pages under the MAJORFIT path. Do not relocate the key file unless the workflow's keyLocation is updated too.
- IndexNow notifications do not guarantee indexing and do not include Google. Never claim a URL is indexed just because a submission was accepted.
- No paid ads, APIs, browser automation, or private user-data collection are part of this round.
