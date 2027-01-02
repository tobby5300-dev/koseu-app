/* MAJORFIT round87 — full-body AI virtual try-on using the public Leffa ZeroGPU API.
   Only the app's profile-matched editorial model image and selected catalogue garment images are sent.
   User-uploaded photos are never read by this module. */
(function () {
  'use strict';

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
  function profileFingerprint() {
    var profile = window.__mfProfile || {};
    var measurements = {};
    try {
      var saved = JSON.parse(localStorage.getItem('fitcode_body_measurements_v1') || '{}');
      measurements = {
        chest: saved.bodyChest || '',
        waist: saved.bodyWaist || '',
        hip: saved.bodyHip || ''
      };
    } catch (e) {}
    return JSON.stringify({
      gender: profile.gender || '',
      age: profile.age === undefined || profile.age === null ? '' : profile.age,
      height: profile.height || '',
      weight: profile.weight || '',
      measurements: measurements
    });
  }
  function selectedPlan() {
    var select = byId('mfAiUpperPlan');
    if (select && select.value) return select.value;
    var upper = availableUpper();
    return upper.length > 1 ? 'layered' : (upper[0] || '');
  }
  function fallbackSlotSignature() {
    var kinds = ['top', 'outer', 'bottom', 'shoes'];
    return kinds.map(function (kind) {
      var x = pick(kind);
      return kind + ':' + (x ? [x.id || '', x.img || '', x.url || ''].join('|') : '-');
    }).join('::');
  }
  function buildPipeline() {
    var api = window.MAJORFIT_TREND_SYNC;
    if (api && typeof api.buildTryOnPipeline === 'function') {
      return api.buildTryOnPipeline(window.__mfHeroPicks || {}, selectedPlan(), { imageResolver: imageRef });
    }
    return {
      upperPlan: selectedPlan(), signature: fallbackSlotSignature(),
      garments: selectedGarmentsLegacy(), referenceOnly: []
    };
  }
  function signatureFor(pipeline) {
    var worn = byId('mfAiGarmentWorn') && byId('mfAiGarmentWorn').checked ? 'worn' : 'flat';
    return [modelRef(), profileFingerprint(), pipeline.signature || fallbackSlotSignature(), pipeline.upperPlan || '', worn].join('||');
  }
  function currentSignature() {
    return signatureFor(buildPipeline());
  }
  function availableUpper() {
    return ['top', 'outer'].filter(function (kind) { return !!pick(kind); });
  }
  function planKinds() {
    var plan = selectedPlan();
    if (plan === 'layered') return ['top', 'outer'].filter(function (k) { return !!pick(k); });
    if (plan === 'top' || plan === 'outer') return pick(plan) ? [plan] : [];
    return [];
  }
  function selectedGarmentsLegacy() {
    var list = planKinds().map(function (kind) {
      return { kind: kind, category: 'upper', product: pick(kind) };
    });
    var bottom = pick('bottom');
    if (bottom) list.push({ kind: 'bottom', category: 'lower', product: bottom });
    return list.filter(function (x) { return x.product && imageRef(x.product.img); });
  }
  function selectedGarments() {
    return buildPipeline().garments || [];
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
    var pipeline = buildPipeline();
    var signature = signatureFor(pipeline);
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
    var garments = pipeline.garments || [];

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
    if (img) img.alt = state.result ? 'AI가 생성한 전신 가상 착장 결과' : '성별·연령대 구간에 맞춰 선택된 스타일 레퍼런스 이미지';
    if (badge) badge.textContent = state.result ? 'AI TRY-ON RESULT' : 'AGE-GROUP MODEL';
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
  var API_BASE = 'https://monk7-vtryon-a.hf.space';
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
  async function uploadGradioFile(file, signal) {
    var form = new FormData();
    form.append('files', file, file.name || 'majorfit-image.jpg');
    var response = await fetch(API_BASE + '/gradio_api/upload', {
      method: 'POST',
      mode: 'cors',
      credentials: 'omit',
      cache: 'no-store',
      body: form,
      signal: signal
    });
    if (!response.ok) throw new Error('AI 서버 이미지 업로드 실패 (' + response.status + ')');
    var paths = await response.json();
    if (!Array.isArray(paths) || !paths[0]) throw new Error('AI 서버가 업로드 파일 경로를 반환하지 않았습니다.');
    return { path: paths[0], meta: { _type: 'gradio.FileData' } };
  }
  function parseGradioEventBlock(block) {
    var eventName = '';
    var dataLines = [];
    block.split(/\r?\n/).forEach(function (line) {
      if (line.indexOf('event:') === 0) eventName = line.slice(6).trim();
      else if (line.indexOf('data:') === 0) dataLines.push(line.slice(5).replace(/^ /, ''));
    });
    if (!eventName || !dataLines.length) return null;
    return { event: eventName, data: dataLines.join('\n') };
  }
  function decodeGradioEvent(event) {
    if (!event) return null;
    if (event.event === 'error') {
      var detail = event.data || '알 수 없는 Gradio 작업 오류';
      try {
        var errorData = JSON.parse(detail);
        detail = (errorData && (errorData.message || errorData.error)) || errorData;
      } catch (e) {}
      throw new Error('AI 작업 실패: ' + String(detail));
    }
    if (event.event === 'complete') {
      var parsed;
      try { parsed = JSON.parse(event.data); }
      catch (e) { throw new Error('AI 서버 결과를 해석할 수 없습니다.'); }
      return { done: true, value: Array.isArray(parsed) ? parsed[0] : parsed };
    }
    return null;
  }
  async function readGradioStream(stream) {
    if (!stream.body || typeof stream.body.getReader !== 'function' || typeof TextDecoder === 'undefined') {
      var raw = await stream.text();
      var blocks = raw.split(/\r?\n\r?\n/);
      for (var i = 0; i < blocks.length; i += 1) {
        var fallbackResult = decodeGradioEvent(parseGradioEventBlock(blocks[i]));
        if (fallbackResult && fallbackResult.done) return fallbackResult.value;
      }
      throw new Error('AI 서버가 완료 결과를 보내지 않았습니다.');
    }

    var reader = stream.body.getReader();
    var decoder = new TextDecoder();
    var buffer = '';
    var finished = false;
    while (!finished) {
      var chunk = await reader.read();
      finished = !!chunk.done;
      buffer += decoder.decode(chunk.value || new Uint8Array(), { stream: !finished });
      var separator;
      while ((separator = /\r?\n\r?\n/.exec(buffer))) {
        var block = buffer.slice(0, separator.index);
        buffer = buffer.slice(separator.index + separator[0].length);
        var result;
        try { result = decodeGradioEvent(parseGradioEventBlock(block)); }
        catch (error) {
          try { await reader.cancel(); } catch (cancelError) {}
          throw error;
        }
        if (result && result.done) {
          try { await reader.cancel(); } catch (cancelError) {}
          return result.value;
        }
      }
    }
    if (buffer.trim()) {
      var lastResult = decodeGradioEvent(parseGradioEventBlock(buffer));
      if (lastResult && lastResult.done) return lastResult.value;
    }
    throw new Error('AI 서버가 완료 결과를 보내지 않았습니다.');
  }
  async function callGradio(apiName, data, signal) {
    var response = await fetch(API_BASE + '/gradio_api/call/' + encodeURIComponent(apiName), {
      method: 'POST',
      mode: 'cors',
      credentials: 'omit',
      cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ data: data || [] }),
      signal: signal
    });
    if (!response.ok) throw new Error('AI 서버 요청 실패 (' + response.status + ', ' + apiName + ')');
    var started = await response.json();
    if (!started || !started.event_id) throw new Error('AI 서버가 작업 대기열 ID를 반환하지 않았습니다.');
    var stream = await fetch(
      API_BASE + '/gradio_api/call/' + encodeURIComponent(apiName) + '/' + encodeURIComponent(started.event_id),
      { method: 'GET', mode: 'cors', credentials: 'omit', cache: 'no-store', headers: { 'Accept': 'text/event-stream' }, signal: signal }
    );
    if (!stream.ok) throw new Error('AI 작업 결과 조회 실패 (' + stream.status + ', ' + apiName + ')');
    return await readGradioStream(stream);
  }

  function personValidationMessage(validation) {
    if (!validation || typeof validation !== 'object') {
      return '기준 전신 사진을 확인하지 못했습니다. 머리부터 발끝까지 보이는 사진으로 다시 시도해 주세요.';
    }
    if (Number(validation.person_fraction || 0) < 0.05) {
      return '사진에서 사람을 확인하지 못했습니다. 한 사람의 전신이 선명하게 보이는 사진을 선택해 주세요.';
    }
    if (validation.has_head === false) {
      return '머리까지 모두 보이는 사진이 필요합니다. 얼굴과 머리 위쪽이 잘리지 않게 촬영해 주세요.';
    }
    if (validation.has_torso === false) {
      return '상체가 가려지거나 잘렸습니다. 어깨와 몸통이 보이는 사진을 선택해 주세요.';
    }
    if (validation.has_legs === false) {
      return '다리와 발까지 모두 보이는 전신 사진이 필요합니다. 하체가 잘리지 않게 촬영해 주세요.';
    }
    return '전신을 정확히 확인하지 못했습니다. 정면에서 머리부터 발끝까지 보이는 사진으로 다시 시도해 주세요.';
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
    var pipeline = buildPipeline();
    var garments = pipeline.garments || [];
    if (!model || !garments.length || state.busy) return;

    var signature = signatureFor(pipeline);
    state.signature = signature;
    state.busy = true;
    state.status = '무료 GPU 상태를 확인하고 있습니다…';
    var requestId = ++state.requestId;
    refresh();
    if (button) button.disabled = true;

    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    state.controller = controller;
    // Leffa applies garments sequentially; budget a separate queue window per item.
    var timeoutMs = Math.min(540000, 90000 + garments.length * 150000);
    var timeout = controller ? window.setTimeout(function () { controller.abort(); }, timeoutMs) : null;
    try {
      var health = await callGradio('health', [], controller ? controller.signal : undefined);
      if (!health || health.ready !== true) {
        throw new Error('AI 엔진이 현재 준비되지 않았습니다. 잠시 후 다시 시도해 주세요. ' + (health && health.error ? health.error : ''));
      }
      var person = model;
      var personFile = await asUploadFile(person, 'majorfit-model.png', controller ? controller.signal : undefined);
      var personRef = await uploadGradioFile(personFile, controller ? controller.signal : undefined);
      state.status = '기준 전신 사진 확인 중… GPU를 사용하지 않는 사전 검사입니다.';
      refresh();
      var validation = await callGradio('validate', [personRef], controller ? controller.signal : undefined);
      if (!validation || validation.usable !== true) {
        throw new Error(personValidationMessage(validation));
      }
      var wornControl = byId('mfAiGarmentWorn');
      var isWorn = !!(wornControl && wornControl.checked);
      for (var i = 0; i < garments.length; i += 1) {
        if (requestId !== state.requestId || signature !== currentSignature()) return;
        var garment = garments[i];
        state.status = (i + 1) + '/' + garments.length + ' · ' +
          (garment.kind === 'bottom' ? '하의' : (garment.kind === 'outer' ? '아우터' : '상의')) +
          ' AI 착장 생성 중… 무료 GPU 대기열에 따라 시간이 걸릴 수 있습니다.';
        refresh();
        if (i > 0) {
          personFile = await asUploadFile(person, 'majorfit-model.png', controller ? controller.signal : undefined);
          personRef = await uploadGradioFile(personFile, controller ? controller.signal : undefined);
        }
        var garmentFile = await asUploadFile(imageRef(garment.product.img), 'majorfit-' + garment.kind + '.jpg', controller ? controller.signal : undefined);
        var garmentRef = await uploadGradioFile(garmentFile, controller ? controller.signal : undefined);
        var result = await callGradio('tryon', [
          personRef,
          garmentRef,
          garment.category,
          isWorn,
          'majorfit-' + requestId + '-' + garment.kind,
          20,
          2.5,
          42
        ], controller ? controller.signal : undefined);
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
        ? 'AI 생성 작업이 예상 처리 시간을 넘겨 중단됐습니다. 무료 GPU 대기열이 혼잡할 수 있어요.'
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
    if (target.id === 'mfAiTryOnConsent') {
      if (!target.checked && state.busy) {
        state.requestId += 1;
        state.busy = false;
        state.result = '';
        state.status = '동의를 해제해 진행 중인 AI 서버 요청을 중단했습니다.';
        if (state.controller) {
          try { state.controller.abort(); } catch (e) {}
          state.controller = null;
        }
      }
      refresh();
      return;
    }
    if (target.id === 'mfAiUpperPlan' || target.id === 'mfAiGarmentWorn') refresh();
  });
  document.addEventListener('click', function (event) {
    var target = event.target;
    if (target && target.closest && target.closest('#fitCompareBtn')) refresh();
  });
  document.addEventListener('mf-hero-updated', refresh);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', refresh);
  } else {
    refresh();
  }
})();