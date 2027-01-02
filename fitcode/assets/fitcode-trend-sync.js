/* MAJORFIT round92 — explainable trend scoring and immutable outfit/try-on binding.
   This module is local-only: it does not call shopping APIs, scrape stores, or transmit personal data. */
(function (root) {
  'use strict';
  var KINDS = ['outer', 'top', 'bottom', 'shoes'];
  var TRYON_ORDER = ['top', 'outer', 'bottom'];
  function text(value) {
    if (Array.isArray(value)) return value.map(text).join(' ');
    if (value === null || value === undefined) return '';
    return String(value);
  }
  function normalize(value) {
    return text(value).toLowerCase().replace(/[\s·\/, _-]+/g, '').replace(/[\(\)\[\]\{\}\.,:;'"!?]/g, '');
  }
  function parseKstDate(value) {
    var raw = String(value || '');
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
    if (!match) return null;
    var year = Number(match[1]), month = Number(match[2]), day = Number(match[3]);
    var calendar = new Date(Date.UTC(year, month - 1, day));
    if (calendar.getUTCFullYear() !== year || calendar.getUTCMonth() !== month - 1 || calendar.getUTCDate() !== day) return null;
    return Date.parse(raw + 'T00:00:00+09:00');
  }
  function getTrendFreshness(trendData, options) {
    options = options || {};
    var maxAgeDays = Number.isFinite(options.maxAgeDays) ? Math.max(0, options.maxAgeDays) : 30;
    var nowMs = Number.isFinite(options.nowMs) ? options.nowMs : Date.now();
    var updatedAt = trendData && trendData.updated_at;
    var dateMs = parseKstDate(updatedAt);
    if (!dateMs) return { status: updatedAt ? 'invalid' : 'missing', ageDays: null, updatedAt: updatedAt || '' };
    var age = Math.floor((nowMs - dateMs) / 86400000);
    if (age < 0) return { status: 'future', ageDays: age, updatedAt: updatedAt };
    if (age > maxAgeDays) return { status: 'stale', ageDays: age, updatedAt: updatedAt };
    return { status: 'fresh', ageDays: age, updatedAt: updatedAt };
  }
  function bucketKey(value, min, max) {
    if (value === null || value === undefined || value === '') return '';
    var number = Number(value);
    if (!Number.isFinite(number)) return '';
    var low = Math.max(min, Math.min(max, Math.floor(number / 5) * 5));
    return low + '-' + (low + 4);
  }
  function list(value) {
    if (Array.isArray(value)) return value.map(text).filter(Boolean);
    if (typeof value === 'string') return value.split(/[·,\/|+]+/).map(function (item) { return item.trim(); }).filter(Boolean);
    return [];
  }
  function productText(product) {
    product = product || {};
    return normalize([
      product.name, product.brand, product.color, product.kind,
      product.material, product.style, product.category, product.keywords,
      product.tags, product.description
    ].map(text).join(' '));
  }
  function uniqueTerms(items) {
    var seen = {};
    return (items || []).map(text).filter(function (item) {
      var key = normalize(item);
      if (key.length < 2 || seen[key]) return false;
      seen[key] = true;
      return true;
    });
  }
  function matchingTerms(terms, haystack, limit) {
    return uniqueTerms(terms).filter(function (term) {
      return haystack.indexOf(normalize(term)) !== -1;
    }).slice(0, limit || 10);
  }
  function scoreTrendProduct(product, trendData, context) {
    product = product || {};
    context = context || {};
    var freshness = getTrendFreshness(trendData, { nowMs: context.nowMs, maxAgeDays: 30 });
    if (freshness.status !== 'fresh') return { score: 0, freshness: freshness.status, updatedAt: freshness.updatedAt, reasons: [] };
    var season = String(context.season || '').toLowerCase();
    var kind = String(context.kind || product.kind || '').toLowerCase();
    var gender = context.gender === 'F' ? 'f' : 'm';
    var seasonData = trendData.seasons && trendData.seasons[season];
    if (!seasonData || KINDS.indexOf(kind) === -1) return { score: 0, freshness: 'fresh', updatedAt: freshness.updatedAt, reasons: [] };
    var haystack = productText(product), score = 0, reasons = [];
    var seasonHits = matchingTerms(list(seasonData.items).concat(list(seasonData.keywords)), haystack, 3);
    if (seasonHits.length) {
      score += Math.min(9, seasonHits.length * 3);
      reasons.push('계절 트렌드: ' + seasonHits.slice(0, 2).join(', '));
    }
    var ageKey = bucketKey(context.age, 0, 95);
    var ageBucket = ageKey && trendData.age_buckets && trendData.age_buckets[gender] && trendData.age_buckets[gender][ageKey];
    if (ageBucket) {
      var ageHits = matchingTerms(list(ageBucket[kind]).concat(list(ageBucket.keywords)), haystack, 3);
      if (ageHits.length) {
        score += Math.min(6, ageHits.length * 2);
        reasons.push('연령 구간 참고: ' + ageHits.slice(0, 2).join(', '));
      }
      var ageColors = matchingTerms(list(ageBucket.colors), haystack, 2);
      if (ageColors.length) {
        score += Math.min(3, ageColors.length * 1.5);
        reasons.push('연령 구간 컬러: ' + ageColors.join(', '));
      }
    }
    var heightKey = bucketKey(context.height, 0, 195);
    var heightBucket = heightKey && trendData.height_buckets && trendData.height_buckets[gender] && trendData.height_buckets[gender][heightKey];
    if (heightBucket) {
      var heightHits = matchingTerms(list(heightBucket[kind]).concat(list(heightBucket.keywords)), haystack, 2);
      if (heightHits.length) {
        score += Math.min(3, heightHits.length * 1.5);
        reasons.push('키 구간 참고: ' + heightHits[0]);
      }
      if (matchingTerms(list(heightBucket.colors), haystack, 1).length) score += 1;
    }
    var seasonColors = matchingTerms(list(seasonData.colors), haystack, 2);
    if (seasonColors.length) {
      score += Math.min(3, seasonColors.length * 1.5);
      if (!reasons.some(function (reason) { return reason.indexOf('컬러') !== -1; })) reasons.push('시즌 컬러: ' + seasonColors.join(', '));
    }
    var avoid = ageBucket && ageBucket.avoid;
    if (avoid && list(avoid).map(normalize).some(function (term) {
      return term.length > 2 && haystack.indexOf(term) !== -1;
    })) {
      score -= 4;
      reasons.push('연령 구간 비선호 키워드');
    }
    var productSeasons = list(product.season).map(function (value) { return String(value).toLowerCase(); });
    if (productSeasons.length && productSeasons.indexOf(season) !== -1) score += 1;
    score = Math.max(-6, Math.min(22, Math.round(score * 10) / 10));
    return { score: score, freshness: 'fresh', updatedAt: freshness.updatedAt, reasons: reasons.slice(0, 3) };
  }
  function sourceProduct(entry) {
    if (!entry) return null;
    return entry.product && typeof entry.product === 'object' ? entry.product : entry;
  }
  function bindLookSlots(heroPicks) {
    heroPicks = heroPicks || {};
    var slots = {}, signatureParts = [];
    KINDS.forEach(function (kind) {
      var source = sourceProduct(heroPicks[kind]);
      if (!source) {
        slots[kind] = null;
        signatureParts.push(kind + ':-');
        return;
      }
      var product = Object.assign({}, source);
      var id = text(product.id);
      var image = text(product.img || product.image || product.image_url);
      var url = text(product.url || product.productUrl || product.product_url);
      product.id = id; product.img = image; product.url = url;
      try { Object.freeze(product); } catch (e) {}
      slots[kind] = Object.freeze({ kind: kind, id: id, productId: id, imageUrl: image, productUrl: url, product: product });
      signatureParts.push(kind + ':' + id + '|' + image + '|' + url);
    });
    return Object.freeze({ slots: Object.freeze(slots), signature: signatureParts.join('::') });
  }
  function defaultImageResolver(value) {
    var raw = text(value).trim();
    if (/^data:image\/(png|jpeg|jpg|webp);base64,/i.test(raw)) return raw;
    if (/^https?:\/\/[^ \t\r\n]+$/i.test(raw)) return raw;
    return '';
  }
  function buildTryOnPipeline(heroPicks, upperPlan, options) {
    options = options || {};
    var snapshot = bindLookSlots(heroPicks);
    var available = TRYON_ORDER.filter(function (kind) { return !!snapshot.slots[kind]; });
    var plan = String(upperPlan || '');
    if (plan !== 'top' && plan !== 'outer' && plan !== 'layered') plan = available.length > 1 ? 'layered' : (available[0] || '');
    var upperKinds = plan === 'layered' ? ['top', 'outer'] : (plan ? [plan] : []);
    var selectedKinds = upperKinds.concat(['bottom']);
    var resolver = typeof options.imageResolver === 'function' ? options.imageResolver : defaultImageResolver;
    var garments = selectedKinds.map(function (kind) {
      var slot = snapshot.slots[kind];
      if (!slot) return null;
      var image = '';
      try { image = resolver(slot.imageUrl) || ''; } catch (e) { image = ''; }
      if (!image) return null;
      var product = Object.assign({}, slot.product, { img: image });
      try { Object.freeze(product); } catch (e) {}
      return Object.freeze({
        kind: kind, category: kind === 'bottom' ? 'lower' : 'upper',
        productId: slot.productId, sourceImageUrl: slot.imageUrl,
        sellerUrl: slot.productUrl, product: product
      });
    }).filter(Boolean);
    var shoes = snapshot.slots.shoes;
    var referenceOnly = shoes ? [Object.freeze({
      kind: 'shoes', role: 'reference-only', productId: shoes.productId,
      sourceImageUrl: shoes.imageUrl, sellerUrl: shoes.productUrl,
      reason: '현재 무료 Leffa 엔진은 신발 착장을 지원하지 않아 상품 카드에서만 확인합니다.'
    })] : [];
    return Object.freeze({
      version: 1, upperPlan: plan, signature: snapshot.signature + '|upperPlan:' + plan,
      snapshot: snapshot, garments: Object.freeze(garments), referenceOnly: Object.freeze(referenceOnly)
    });
  }
  var api = Object.freeze({
    getTrendFreshness: getTrendFreshness,
    scoreTrendProduct: scoreTrendProduct,
    bindLookSlots: bindLookSlots,
    buildTryOnPipeline: buildTryOnPipeline
  });
  root.MAJORFIT_TREND_SYNC = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
