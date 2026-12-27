# Repository-wide AI contributor rules

## Preserve MAJORFIT editorial design
- Before editing the fashion app, read `MUSE_HANDOFF.md` and `fitcode/docs/majorfit-platform-strategy-2027.md`.
- Do not restore `assets/ai-stylist-hero.svg` as the landing hero. The approved hero is `fitcode/assets/majorfit-hero-editorial.webp`.
- Keep the `fitcode/assets/majorfit-editorial.css` stylesheet link in `fitcode/index.html` and keep that stylesheet in place. Do not delete, inline-overwrite, or replace its design system during product-data refreshes.
- Do not replace the whole `fitcode/index.html` merely to update the product count or product array. Apply a narrow patch and preserve the page layout, CSS link, image reference, app logic, and accessibility.
- Data-ingestion tasks may update the product catalogue and queue only within their agreed scope. They must not revert visual or UX work.
- Functional changes must be additive and preserve the latest live behaviour unless an intentional change is described and tested.
- Do not add paid APIs, paid AI models, or services with possible charges without explicit user approval. Keep private body measurements and photos on-device unless separate informed consent is designed and approved.
- Before merging, compare changed paths with the requested scope; verify `products.json` and `product_queue.json` are unchanged for design-only work.
