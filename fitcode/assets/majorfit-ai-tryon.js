/* MAJORFIT round85 — full-body AI virtual try-on using the public Leffa ZeroGPU API.
   Only the app's profile-matched editorial model image and selected catalogue garment images are sent.
   User-uploaded photos are never read by this module. */
(function () {
  'use strict';

  var API = 'https://monk7-vtryon-a.hf.space';
  var state = { signature: '', result: '', busy: false, requestId: 0, status: '', modelFailed: false, controller: null };

  function byId(id) { return document.getElementById(id); }
  function pick(kind) {
    var p = window.__mfHeroPicks || {};
    return p[kind] && p[kind].product ? p[kind].product : null;
  }
  function imageRef(value) {
    var raw = String(value || '').trim();
    if (!raw) return '';
    if (/^data:image\/(png|jpeg|jpg|webp);base64,/i.test(raw)) return raw;
    try {
      var u = new URL(raw, document.baseURI);
      return (u.protocol === 'https:' || u.protocol === 'http:') ? u.href : '';
    } catch (e) { return ''; }
  }
  function modelRef() { return imageRef(window.__mfAiTryOnModelImage || ''); }
  function currentSignature() {
    var kinds = ['top', 'outer', 'bottom'];
    var p = kinds.map(function (kind) {
      var x = pick(kind);
      return kind + ':' + (x ? [x.id || '', x.img || '', x.url || ''].join('|') : '-');
    }).join('::');
    var plan = byId('mfAiUpperPlan') ? byId('mfAiUpperPlan').value : '';
    var worn = byId('mfAiGarmentWorn') && byId('mfAiGarmentWorn').checked ? 'worn' : 'flat';
    return [modelRef(), p, plan, worn].join('||');
  }
  function availableUpper() {
    return ['top', 'outer'].filter(function (kind) { return !!pick(kind); });
  }
  function planKinds() {
    var up = availableUpper();
    var select = byId('mfAiUpperPlan');
    var plan = select ? select.value : (up.length ? up[0] : '');
    if (plan === 'layered') return ['top', 'outer'].filter(function (k) { return !!pick(k); });
    if (plan === 'top' || plan === 'outer') return pick(plan) ? [plan] : [];
    return [];
  }
  function selectedGarments() {
    var list = planKinds().map(function (kind) {
      return { kind: kind, category: 'upper', product: pick(kind) };
    });
    var bottom = pick('bottom');
    if (bottom) list.push({ kind: 'bottom', category: 'lower', product: bottom });
    return list.filter(function (x) { return x.product && imageRef(x.product.img); });
  }
  function messageFor(code, message) {
    var map = {
      NO_PERSON_DETECTED: '기준 모델 사진에서 전신을 인식하지 못했습니다. 다른 기준 모델 사진으로 다시 시도해 주세요.',
      NO_GARMENT_FOUND: '상품 사진에서 옷을 분리하지 못했습니다. 상품 사진에 사람이 보이는지 확인하고 사진 종류 설정을 바꿔 다시 시도해 주세요.',
      BAD_IMAGE: '모델 또는 상품 사진 형식이 맞지 않습니다. 다른 상품 사진을 선택해 주세요.',
      TIMEOUT: 'AI 생성 대기 시간이 초과됐습니다. 잠시 후 다시 시도해 주세요.',
      OUT_OF_MEMORY: '무료 GPU가 혼잡합니다. 잠시 후 다시 시도해 주세요.',
      INTERNAL: '무료 GPU의 일일 사용량 또는 실행 한도에 도달했을 수 있습니다. 내일 다시 시도해 주세요.'
    };
    return map[code] || message || 'AI 착장 생성에 실패했습니다. 잠시 후 다시 시도해 주세요.';
  }
  function refresh() {
    var root = byId('mfAiTryOn');
    if (!root) return;
    var signature = currentSignature();
    if (signature !== state.signature) {
      state.signature = signature;
      state.result = '';
      state.status = '';
      state.modelFailed = false;
      state.requestId += 1;
      state.busy = false;
      if (state.controller) {
        try { state.controller.abort(); } catch (e) {}
        state.controller = null;
      }
    }

    var model = modelRef();
    var img = byId('mfAiTryOnImage');
    var badge = byId('mfAiTryOnImageBadge');
    var select = byId('mfAiUpperPlan');
    var consent = byId('mfAiTryOnConsent');
    var button = byId('mfAiTryOnButton');
    var status = byId('mfAiTryOnStatus');
    var garments = selectedGarments();

    if (img && !img.dataset.fallbackBound) {
      img.dataset.fallbackBound = '1';
      img.addEventListener('error', function () {
        var backup = imageRef(img.dataset.fallback || window.__mfAiTryOnModelImageFallback || '');
        if (!state.result && backup && backup !== img.src) {
          window.__mfAiTryOnModelImage = backup;
          img.src = backup;
          return;
        }
        state.modelFailed = true;
        var failedStatus = byId('mfAiTryOnStatus');
        var failedButton = byId('mfAiTryOnButton');
        if (failedStatus) failedStatus.textContent = '기준 모델 사진을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.';
        if (failedButton) failedButton.disabled = true;
      });
    }
    if (img) img.src = state.result || model;
    if (img) img.alt = state.result ? 'AI가 생성한 전신 가상 착장 결과' : '성별·연령대·키·체중 기준으로 선택된 전신 모델 사진';
    if (badge) badge.textContent = state.result ? 'AI TRY-ON RESULT' : 'PROFILE-MATCHED MODEL';
    if (status) {
      status.textContent = state.status || (state.result
        ? 'AI 착장 이미지가 생성됐습니다. 실제 상품과 옷의 디테일·색상·핏은 차이가 날 수 있습니다.'
        : '아직 생성 전입니다. 기준 모델 사진을 확인한 뒤 동의하고 생성 버튼을 눌러 주세요.');
      status.setAttribute('data-state', state.busy ? 'loading' : (state.status ? 'notice' : 'ready'));
    }
    if (select) {
      var opts = availableUpper();
      var valid = opts.length > 1 ? ['layered', 'top', 'outer'] : opts;
      Array.prototype.forEach.call(select.options, function (o) {
        o.disabled = valid.indexOf(o.value) === -1;
      });
      if (opts.length < 2 && opts.length === 1) select.value = opts[0];
      if (opts.length === 0) select.value = '';
    }
    if (button) {
      button.disabled = state.busy || state.modelFailed || !model || !garments.length || !(consent && consent.checked);
      button.textContent = state.busy ? 'AI 착장 생성 중…' : (state.result ? '다시 생성하기' : '전신 AI 착장 생성');
    }
    var coverage = byId('mfAiTryOnCoverage');
    if (coverage) {
      var hasShoes = !!pick('shoes');
      coverage.textContent = (garments.length
        ? '이번 생성에 적용할 품목: ' + garments.map(function (g) { return g.kind === 'bottom' ? '하의' : (g.kind === 'outer' ? '아우터' : '상의'); }).join(' → ') + '. '
        : '상의 또는 하의의 판매 상품을 선택해야 AI 착장을 생성할 수 있습니다. ') +
        (hasShoes ? '신발은 이 무료 엔진의 지원 범위가 아니므로 상품 카드에서 별도로 확인해 주세요. ' : '') +
        'AI 이미지는 시각적 참고용이며 상품 디테일과 실제 핏을 보증하지 않습니다.';
    }
  }
  var gradioClientPromise = null;
  var gradioAppPromise = null;
  function loadGradioClient() {
    if (!gradioClientPromise) {
      gradioClientPromise = import('https://cdn.jsdelivr.net/npm/@gradio/client@1.13.3/dist/index.min.js')
        .then(function (mod) {
          if (!mod || !mod.Client || !mod.handle_file) throw new Error('Gradio 클라이언트를 불러오지 못했습니다.');
          return mod;
        });
    }
    return gradioClientPromise;
  }
  async function getGradioApp() {
    if (!gradioAppPromise) {
      gradioAppPromise = loadGradioClient().then(function (mod) {
        return mod.Client.connect('monk7/vtryon-a');
      }).catch(function (error) {
        gradioAppPromise = null;
        throw error;
      });
    }
    return gradioAppPromise;
  }
  async function asUploadFile(source, filename, signal) {
    var response = await fetch(source, {
      method: 'GET',
      mode: 'cors',
      credentials: 'omit',
      cache: 'no-store',
      signal: signal
    });
    if (!response.ok) throw new Error('상품 또는 모델 이미지를 AI 서버로 전달하지 못했습니다. 이미지 서버 응답: ' + response.status);
    var blob = await response.blob();
    if (!blob || !blob.size) throw new Error('AI 전송용 이미지 파일이 비어 있습니다.');
    var mime = blob.type && /^image\//i.test(blob.type) ? blob.type : 'image/jpeg';
    return new File([blob], filename, { type: mime, lastModified: Date.now() });
  }
  function unwrapGradioData(response) {
    var data = response && Array.isArray(response.data) ? response.data : [];
    return data.length ? data[0] : null;
  }
  async function createTryOn() {
    var button = byId('mfAiTryOnButton');
    var consent = byId('mfAiTryOnConsent');
    if (!consent || !consent.checked) {
      state.status = '외부 AI 처리 동의가 필요합니다.';
      refresh();
      return;
    }
    var model = modelRef();
    var garments = selectedGarments();
    if (!model || !garments.length || state.busy) return;

    var signature = currentSignature();
    state.signature = signature;
    state.busy = true;
    state.status = '무료 GPU 상태를 확인하고 있습니다…';
    var requestId = ++state.requestId;
    refresh();
    if (button) button.disabled = true;

    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    state.controller = controller;
    var timeout = controller ? window.setTimeout(function () { controller.abort(); }, 180000) : null;
    try {
      var gradioModule = await loadGradioClient();
      var modHandleFile = gradioModule.handle_file;
      var app = await getGradioApp();
      var healthResponse = await app.predict('/health', []);
      var health = unwrapGradioData(healthResponse);
      if (!health || health.ready !== true) {
        throw new Error('AI 엔진이 현재 준비되지 않았습니다. 잠시 후 다시 시도해 주세요. ' + (health && health.error ? health.error : ''));
      }
      var person = model;
      var wornControl = byId('mfAiGarmentWorn');
      var isWorn = !!(wornControl && wornControl.checked);
      for (var i = 0; i < garments.length; i += 1) {
        if (requestId !== state.requestId || signature !== currentSignature()) return;
        var garment = garments[i];
        state.status = (i + 1) + '/' + garments.length + ' · ' +
          (garment.kind === 'bottom' ? '하의' : (garment.kind === 'outer' ? '아우터' : '상의')) +
          ' AI 착장 생성 중… 무료 GPU 대기열에 따라 시간이 걸릴 수 있습니다.';
        refresh();
        var personFile = await asUploadFile(person, 'majorfit-model.png', controller ? controller.signal : undefined);
        var garmentFile = await asUploadFile(imageRef(garment.product.img), 'majorfit-' + garment.kind + '.jpg', controller ? controller.signal : undefined);
        var tryOnResponse = await app.predict('/tryon', [
          modHandleFile(personFile),
          modHandleFile(garmentFile),
          garment.category,
          isWorn,
          'majorfit-' + requestId + '-' + garment.kind,
          20,
          2.5,
          42
        ]);
        var result = unwrapGradioData(tryOnResponse);
        if (!result || result.ok !== true || !result.image) {
          throw Object.assign(new Error(messageFor(result && result.error_code, result && result.message)), {
            code: result && result.error_code,
            stage: result && result.stage
          });
        }
        person = imageRef(result.image);
        if (!person) throw new Error('AI 엔진이 올바른 이미지 결과를 반환하지 않았습니다.');
      }
      if (requestId !== state.requestId || signature !== currentSignature()) return;
      state.result = person;
      state.status = '전신 AI 착장 생성 완료 · ' + garments.length + '개 품목을 순차 적용했습니다.';
    } catch (error) {
      if (requestId !== state.requestId || signature !== currentSignature()) return;
      state.result = '';
      state.status = (error && error.name === 'AbortError')
        ? 'AI 생성 시간이 초과됐습니다. 무료 GPU 대기열이 혼잡할 수 있어요.'
        : (error && error.code ? messageFor(error.code, error.message) : (error && error.message) || 'AI 착장 생성에 실패했습니다.');
      if (error && error.stage) state.status += ' (단계: ' + error.stage + ')';
    } finally {
      if (timeout) window.clearTimeout(timeout);
      if (requestId === state.requestId) {
        state.busy = false;
        state.controller = null;
        refresh();
      }
    }
  }

  document.addEventListener('click', function (event) {
    var button = event.target && event.target.closest ? event.target.closest('#mfAiTryOnButton') : null;
    if (!button) return;
    createTryOn();
  });
  document.addEventListener('change', function (event) {
    var target = event.target;
    if (!target) return;
    if (target.id === 'mfAiTryOnConsent' || target.id === 'mfAiUpperPlan' || target.id === 'mfAiGarmentWorn') refresh();
  });
  document.addEventListener('mf-hero-updated', refresh);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', refresh);
  } else {
    refresh();
  }
})();