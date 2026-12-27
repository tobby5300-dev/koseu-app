# MUSE HANDOFF — MAJORFIT design preservation

**This is a standing instruction for Muse and every AI/code contributor working in this repository.**

The MAJORFIT homepage now has an intentional premium editorial art direction. Do not revert it during product collection, catalogue expansion, data regeneration, or app maintenance.

## Must keep
1. Landing hero image: `fitcode/assets/majorfit-hero-editorial.webp` (photographic fashion campaign image; no cartoon, robot, mascot, sticker, or clip-art).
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
- [ ] The hero uses `assets/majorfit-hero-editorial.webp`.
- [ ] `assets/majorfit-editorial.css` remains linked.
- [ ] No cartoon/robot/mascot illustration has returned.
- [ ] The product database and Muse collection queue were not unintentionally reverted.
- [ ] Existing recommendation, size, wardrobe, fit feedback, and privacy behaviour still works.

If a product-generation tool outputs a whole replacement `index.html`, merge only the product-data delta into the current file. Never accept the generated page wholesale.
