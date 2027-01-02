'use strict';
const assert = require('node:assert/strict');
const sync = require('../assets/fitcode-trend-sync.js');
const nowMs = Date.parse('2027-01-02T12:00:00+09:00');
const trendData = {
  updated_at: '2027-01-01',
  seasons: { winter: { colors: ['차콜', '네이비'], items: ['시어링 재킷', '미드웨이트 패딩'], keywords: ['겨울 아우터'] } },
  age_buckets: { m: { '25-29': { outer: '미드웨이트 패딩·시어링', colors: ['차콜'], keywords: ['모크넥 니트'], avoid: '과한 스트릿 룩' } } },
  height_buckets: { m: { '175-179': { outer: '롱코트', colors: ['네이비'], keywords: ['스트레이트'] } } }
};
const product = {
  id: 'test-outer-1', kind: 'outer', gender: 'M', name: '차콜 시어링 재킷', color: '차콜',
  season: ['winter'], img: 'https://cdn.example.test/outer.webp', url: 'https://shop.example.test/item/1'
};
const scored = sync.scoreTrendProduct(product, trendData, { season: 'winter', gender: 'M', age: 27, height: 177, kind: 'outer', nowMs });
assert.ok(scored.score > 0, 'fresh seasonal/demographic trends should add a positive score');
assert.equal(scored.freshness, 'fresh');
assert.ok(scored.reasons.length > 0, 'score should provide explainable reasons');
const stale = sync.scoreTrendProduct(product, trendData, {
  season: 'winter', gender: 'M', age: 27, height: 177, kind: 'outer',
  nowMs: Date.parse('2027-03-15T12:00:00+09:00')
});
assert.equal(stale.score, 0, 'stale trend data must not influence ranking');
assert.equal(stale.freshness, 'stale');
assert.equal(sync.getTrendFreshness({ updated_at: '2027-02-31' }, { nowMs }).status, 'invalid');
assert.equal(sync.getTrendFreshness({ updated_at: '2027-01-03' }, { nowMs }).status, 'future');
const noAge = sync.scoreTrendProduct(product, trendData, {
  season: 'winter', gender: 'M', age: null, height: null, kind: 'outer', nowMs
});
assert.equal(noAge.score, 5.5, 'missing age/height must not fall into the 0-4 bucket; only season and season-color signals apply');
const picks = {
  outer: { product: product },
  top: { product: { id: 'top-1', kind: 'top', name: '니트', img: 'https://cdn.example.test/top.webp', url: 'https://shop.example.test/top' } },
  bottom: { product: { id: 'bottom-1', kind: 'bottom', name: '슬랙스', img: 'https://cdn.example.test/bottom.webp', url: 'https://shop.example.test/bottom' } },
  shoes: { product: { id: 'shoes-1', kind: 'shoes', name: '더비 슈즈', img: 'https://cdn.example.test/shoes.webp', url: 'https://shop.example.test/shoes' } }
};
const bound = sync.bindLookSlots(picks);
assert.equal(bound.slots.outer.productId, 'test-outer-1');
assert.equal(bound.slots.shoes.productUrl, 'https://shop.example.test/shoes');
assert.ok(Object.isFrozen(bound.slots.outer.product));
assert.equal(picks.outer.product.id, 'test-outer-1', 'binding must not mutate original picks');
const layered = sync.buildTryOnPipeline(picks, 'layered');
assert.deepEqual(layered.garments.map(function (item) { return item.kind; }), ['top', 'outer', 'bottom']);
assert.equal(layered.garments[1].productId, 'test-outer-1');
assert.equal(layered.garments[1].sourceImageUrl, product.img);
assert.equal(layered.referenceOnly[0].kind, 'shoes');
assert.equal(layered.referenceOnly[0].productId, 'shoes-1');
const topOnly = sync.buildTryOnPipeline(picks, 'top');
assert.deepEqual(topOnly.garments.map(function (item) { return item.kind; }), ['top', 'bottom']);
assert.notEqual(layered.signature, topOnly.signature);
const changedPicks = Object.assign({}, picks, {
  outer: { product: Object.assign({}, product, { id: 'test-outer-2', img: 'https://cdn.example.test/outer-new.webp' }) }
});
assert.notEqual(layered.signature, sync.buildTryOnPipeline(changedPicks, 'layered').signature);
const unsafe = sync.buildTryOnPipeline({ top: { product: { id: 'bad', kind: 'top', img: 'javascript:alert(1)' } } }, 'top');
assert.equal(unsafe.garments.length, 0);
console.log('MAJORFIT trend sync and try-on pipeline tests passed.');
