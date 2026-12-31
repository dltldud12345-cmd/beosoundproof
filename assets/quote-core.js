
(function(){
  "use strict";

  /* ============================================================
     Supabase 설정 — 이전설치 페이지(relocation.html)와 같은 프로젝트
     anon(publishable) 키만 넣습니다. service_role 키는 절대 넣지 않습니다.
     ============================================================ */
  var SB = {
    url: "https://jbqilpvxdzizumjvzgvm.supabase.co",
    key: "sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce"
  };
  var MAX_PHOTOS = 4;
  var PHONE = "010-3001-5906";
  /* 이용약관 버전 — terms.html 시행일. 약관을 개정하면 이 값만 바꾼다. */
  var TERMS_VERSION = "2026-12-10";

  /* ---------- 봇·중복 접수 방지 (2026-12-10) ----------
     · 허니팟: 화면 밖 칸(#hp-field)이 채워졌으면 사람이 아니다 — 서버로 보내지 않고 조용히 막는다
     · 초고속 제출: 페이지를 연 뒤 3초 안에 제출되면 봇으로 본다(사람은 칸을 채우는 데 그보다 오래 걸린다)
     · 같은 번호 재접수: 같은 기기에서 10분 안에 같은 번호로 또 접수되면 막는다('새로 접수하기'를 누르면 풀린다)
     정상 접수 흐름·동의 체크박스 1개·문구는 그대로다. */
  var LEAD_T0 = Date.now();
  var LEAD_MIN_MS = 3000;
  var LEAD_GAP_MS = 600000;
  var LEAD_STORE = "beo-lead-q";
  function leadHpFilled(){
    var el = $("hp-field");
    return !!(el && String(el.value || "").trim());
  }
  function leadTooFast(){ return Date.now() - LEAD_T0 < LEAD_MIN_MS; }
  function leadDup(phone){
    try {
      var last = JSON.parse(localStorage.getItem(LEAD_STORE) || "null");
      var d = digits(phone);
      return !!(last && d && last.d === d && Date.now() - Number(last.t || 0) < LEAD_GAP_MS);
    } catch (e) { return false; }
  }
  function leadMark(phone){
    try { localStorage.setItem(LEAD_STORE, JSON.stringify({ d: digits(phone), t: Date.now() })); } catch (e) {}
  }
  function leadForget(){ try { localStorage.removeItem(LEAD_STORE); } catch (e) {} }
  var NEW_MARK = "[신규부스]";

  var state = { picked: [], busy: false };
  var sbReady = /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(SB.url) && SB.key.indexOf("__") !== 0;

  function $(id){ return document.getElementById(id); }
  function esc(v){ return String(v == null ? "" : v).replace(/[&<>"']/g, function(c){
    return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function uid(){
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function(c){
      var r = Math.random()*16|0, v = c === "x" ? r : (r&0x3|0x8);
      return v.toString(16);
    });
  }
  function digits(v){ return String(v || "").replace(/[^0-9]/g, ""); }

  /* ---------- 요청 시간 제한 (2026-12-20) ----------
     숨고·당근·카톡 인앱 브라우저나 LTE 전환 중에는 요청 하나가 끝나지 않고 멈출 수 있다.
     시간 제한이 없으면 버튼이 '접수 중…' 잠김 상태로 영구히 남으므로 모든 요청에 상한을 건다. */
  var TIMEOUT_RPC_MS = 20000;      /* 접수 저장 */
  var TIMEOUT_UPLOAD_MS = 30000;   /* 사진 1장 업로드 */
  var TIMEOUT_COMPRESS_MS = 15000; /* 사진 1장 변환 */
  var FAIL_GUIDE = " 계속 안 되면 010-3001-5906 전화나 카카오톡 채널로 연락 주세요.";
  function failMsg(err){
    var m = (err && err.message) || "접수에 실패했습니다. 잠시 후 다시 시도해 주세요.";
    return m.indexOf("010-3001-5906") === -1 ? m + FAIL_GUIDE : m;
  }
  function fetchT(url, opts, ms, label){
    opts = opts || {};
    function timedOut(){ return new Error(label + " 시간이 초과되었습니다." + FAIL_GUIDE); }
    if (typeof AbortController === "function") {
      var ctrl = new AbortController();
      opts.signal = ctrl.signal;
      var t = setTimeout(function(){ ctrl.abort(); }, ms);
      return fetch(url, opts).then(function(res){ clearTimeout(t); return res; }, function(err){
        clearTimeout(t);
        if (err && err.name === "AbortError") throw timedOut();
        throw err;
      });
    }
    /* AbortController가 없는 구형 인앱 브라우저 — 응답을 기다리지 않고 시간만 재다가 끊는다 */
    return new Promise(function(resolve, reject){
      var done = false;
      var t = setTimeout(function(){ if (done) return; done = true; reject(timedOut()); }, ms);
      fetch(url, opts).then(function(res){ if (done) return; done = true; clearTimeout(t); resolve(res); },
        function(err){ if (done) return; done = true; clearTimeout(t); reject(err); });
    });
  }

  /* ---------- Supabase REST ---------- */
  function api(path, opts){
    opts = opts || {};
    var headers = {"apikey": SB.key, "Authorization": "Bearer " + SB.key};
    if (opts.headers) { for (var k in opts.headers) headers[k] = opts.headers[k]; }
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    return fetchT(SB.url + path, {
      method: opts.method || "GET", headers: headers, body: opts.body, cache: "no-store"
    }, TIMEOUT_RPC_MS, "접수 연결").then(function(res){
      return res.text().then(function(t){
        var data = null;
        try { data = t ? JSON.parse(t) : null; } catch (e) { data = null; }
        if (!res.ok) {
          var m = (data && (data.message || data.error || data.hint)) || ("요청이 처리되지 않았습니다. (" + res.status + ")");
          throw new Error(m);
        }
        return data;
      });
    });
  }
  function rpc(name, body){
    return api("/" + ["rest", "v1", "rpc", name].join("/"), {method: "POST", body: JSON.stringify(body || {})});
  }

  /* ---------- 사진 ---------- */
  function compress(file){
    return new Promise(function(resolve, reject){
      var url = URL.createObjectURL(file);
      var settled = false, guard = 0;
      function ok(b){ if (settled) return; settled = true; clearTimeout(guard); resolve(b); }
      function no(e){ if (settled) return; settled = true; clearTimeout(guard); reject(e); }
      /* HEIC·대용량 사진이 인앱 브라우저에서 onload·toBlob 콜백 없이 멈추는 경우를 끊는다 */
      guard = setTimeout(function(){
        URL.revokeObjectURL(url);
        no(new Error("사진 처리 시간이 초과되었습니다." + FAIL_GUIDE));
      }, TIMEOUT_COMPRESS_MS);
      var img = new Image();
      img.onload = function(){
        try {
          var MAX = 1600, w = img.naturalWidth, h = img.naturalHeight;
          var s = Math.min(1, MAX / Math.max(w, h));
          var cv = document.createElement("canvas");
          cv.width = Math.max(1, Math.round(w * s));
          cv.height = Math.max(1, Math.round(h * s));
          var ctx = cv.getContext("2d");
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, cv.width, cv.height);
          ctx.drawImage(img, 0, 0, cv.width, cv.height);
          cv.toBlob(function(blob){
            URL.revokeObjectURL(url);
            blob ? ok(blob) : no(new Error("사진 변환에 실패했습니다."));
          }, "image/jpeg", 0.82);
        } catch (err) { URL.revokeObjectURL(url); no(err); }
      };
      img.onerror = function(){ URL.revokeObjectURL(url); no(new Error("사진을 읽지 못했습니다.")); };
      img.src = url;
    });
  }
  function uploadPhoto(blob){
    var path = "quote/" + new Date().getFullYear() + "/" + uid() + ".jpg";
    return fetchT(SB.url + "/" + ["storage", "v1", "object", "listing-photos"].join("/") + "/" + path, {
      method: "POST",
      headers: {
        "apikey": SB.key,
        "Authorization": "Bearer " + SB.key,
        "Content-Type": "image/jpeg",
        "x-upsert": "false"
      },
      body: blob
    }, TIMEOUT_UPLOAD_MS, "사진 업로드").then(function(res){
      if (!res.ok) {
        return res.text().then(function(){ throw new Error("사진 업로드에 실패했습니다. (" + res.status + ")"); });
      }
      return SB.url + "/" + ["storage", "v1", "object", "public", "listing-photos"].join("/") + "/" + path;
    });
  }

  /* ---------- 사진 고르기 ---------- */
  function renderShots(){
    var box = $("shots");
    if (!box) return;
    var html = state.picked.map(function(p, i){
      return '<figure><img src="' + esc(p.url) + '" alt="설치 공간 사진 ' + (i+1) + '" width="96" height="96" loading="lazy" decoding="async">'
        + '<button type="button" class="rm" data-rm="' + i + '" aria-label="사진 삭제">×</button></figure>';
    }).join("");
    if (state.picked.length < MAX_PHOTOS) {
      html += '<button type="button" class="add' + (state.picked.length ? "" : " wide") + '" id="add-shot"><b>+</b>사진 추가<div>' + state.picked.length + "/" + MAX_PHOTOS + '</div></button>';
    }
    box.innerHTML = html;
    var add = $("add-shot");
    if (add) add.addEventListener("click", function(){ $("file").click(); });
    Array.prototype.forEach.call(box.querySelectorAll("[data-rm]"), function(b){
      b.addEventListener("click", function(){
        var i = Number(b.getAttribute("data-rm"));
        var p = state.picked.splice(i, 1)[0];
        if (p && p.url) URL.revokeObjectURL(p.url);
        renderShots();
      });
    });
  }
  var fileEl = $("file");
  if (fileEl) {
    fileEl.addEventListener("change", function(){
      var files = Array.prototype.slice.call(fileEl.files || []);
      var skipped = 0;
      files.forEach(function(f){
        if (state.picked.length >= MAX_PHOTOS) { skipped++; return; }
        /* 인앱 브라우저·파일 앱은 사진 종류(type)를 빈 값으로 넘기기도 한다 — 확장자로도 사진인지 본다 */
        var isImg = f.type ? /^image\//.test(f.type) : /\.(jpe?g|png|gif|webp|bmp|heic|heif|tiff?)$/i.test(f.name || "");
        if (!isImg) { skipped++; return; }
        state.picked.push({file: f, url: URL.createObjectURL(f)});
      });
      fileEl.value = "";
      renderShots();
      if (skipped) msg(skipped + "장은 사진 파일이 아니거나 최대 " + MAX_PHOTOS + "장을 넘어 빠졌습니다.", "err");
    });
  }

  /* ---------- 에어컨 상담 접이식 (기본 접힘) ---------- */
  var acBox = $("ac-box"), acToggle = $("ac-toggle"), acPanel = $("ac-panel"), acTimer = 0;
  function acOpenState(){
    return !!(acBox && acBox.classList.contains("open"));
  }
  function openAc(){
    if (!acBox || !acPanel || !acToggle) return;
    clearTimeout(acTimer);
    acBox.classList.add("open");
    acToggle.setAttribute("aria-expanded", "true");
    var ic = acToggle.querySelector(".ic");
    if (ic) ic.textContent = "–";
    acPanel.hidden = false;
    acPanel.removeAttribute("inert");
    requestAnimationFrame(function(){
      acPanel.style.maxHeight = acPanel.scrollHeight + "px";
      acPanel.style.opacity = "1";
    });
  }
  function closeAc(clearPick){
    if (!acBox || !acPanel || !acToggle) return;
    acBox.classList.remove("open");
    acToggle.setAttribute("aria-expanded", "false");
    acPanel.style.maxHeight = "0px";
    acPanel.style.opacity = "0";
    acPanel.setAttribute("inert", "");
    var icOff = acToggle.querySelector(".ic");
    if (icOff) icOff.textContent = "+";
    clearTimeout(acTimer);
    acTimer = setTimeout(function(){ if (!acOpenState()) acPanel.hidden = true; }, 320);
    if (clearPick) Array.prototype.forEach.call(document.querySelectorAll('input[name="ac"]'), function(r){ r.checked = false; });
  }
  if (acToggle) acToggle.addEventListener("click", function(){
    if (acOpenState()) closeAc(true); else openAc();
  });
  window.addEventListener("resize", function(){
    if (acOpenState() && acPanel) acPanel.style.maxHeight = acPanel.scrollHeight + "px";
  });

  /* ---------- 등급 · 규격은 서로 다른 축 ----------
     등급(grade)은 벽체 구조·도어 수만, 규격(size)은 가로×세로만 정한다.
     한쪽을 바꿔도 다른 쪽 선택은 그대로 둔다 — 2,200×2,400 이 곧 더블은 아니다. */
  var GRADE = {
    ss:     {label: "슈퍼싱글",        type: "슈퍼싱글"},
    ssp:    {label: "슈퍼싱글 플러스",  type: "슈퍼싱글 플러스"},
    double: {label: "더블",            type: "더블"}
  };
  var SIZE = {
    "1500x1800": {w: 1500, d: 1800, label: "1,500 × 1,800"},
    "2000x2000": {w: 2000, d: 2000, label: "2,000 × 2,000"},
    "2200x2400": {w: 2200, d: 2400, label: "2,200 × 2,400"},
    "2400x3000": {w: 2400, d: 3000, label: "2,400 × 3,000"},
    "3000x3000": {w: 3000, d: 3000, label: "3,000 × 3,000"},
    "4000x4000": {w: 4000, d: 4000, label: "4,000 × 4,000"},
    custom:      {w: null, d: null, label: "직접 입력"}
  };
  Array.prototype.forEach.call(document.querySelectorAll('input[name="grade"]'), function(r){
    r.addEventListener("change", function(){
      if (!r.checked) return;
      syncVibOption();   /* 더블 전용 칸만 따라 움직인다 — 규격은 건드리지 않는다 */
      syncLightRule();   /* 조명 규칙은 등급(벽 두께)·규격을 따로 본다 */
      syncPeriodBadge(); /* 히어로 시공 기간 배지 — 더블 2~4일, 그 외 1~2일 (#3867) */
    });
  });
  /* 시공 기간 배지 — 홈 등급 카드·llms 기준(더블 2~4일, 그 외 1~2일 · 규격·현장에 따라) */
  function syncPeriodBadge(){
    var el = document.getElementById("period-days");
    if (!el) return;
    el.textContent = checkedValue("grade") === "double" ? "2~4일 시공" : "1~2일 시공";
  }
  var qFormEarly = document.getElementById("q-form");
  if (qFormEarly) qFormEarly.addEventListener("reset", function(){ setTimeout(syncPeriodBadge, 0); });
  syncPeriodBadge();
  Array.prototype.forEach.call(document.querySelectorAll('input[name="size"]'), function(r){
    r.addEventListener("change", function(){
      if (!r.checked) return;
      var wrap = $("custom-wrap");
      if (wrap) wrap.hidden = r.value !== "custom";
      if (r.value === "custom") { var el = $("cw"); if (el) el.focus(); }
      syncLightRule();   /* 조명은 규격(라인타공 면 길이)만 본다 */
    });
  });
  /* 바닥 방진·고출력은 더블 전용 — 등급을 다른 것으로 바꾸면 칸을 숨기고 선택도 해제한다 */
  function syncVibOption(){
    var wrap = $("vib-wrap");
    if (!wrap) return;
    var isDouble = checkedValue("grade") === "double";
    wrap.hidden = !isDouble;
    if (!isDouble){
      var list = document.querySelectorAll('input[name="vib"]');
      for (var i = 0; i < list.length; i++) list[i].checked = false;
    }
  }

  /* ---------- 조명 규칙: 매립등은 주백색 4000K 고정 · 라인타공 면 내부 2,100mm 이상은 레일등 필수 ---------- */
  var LIGHT_RAIL_MIN_MM = 2100;
  var FIN_MM = 110;
  var LIGHT_COB = "COB 매립등 2구 (주백색 4000K)";
  var LIGHT_RAIL = "레일등";
  var LIGHT_RAIL_U = "레일등 ㄷ자 (문 쪽 제외 3면)";   /* 문 쪽 제외 3면 · 도면 rail_u */
  var lightAuto = true;   // 규격 때문에 자동으로 정해진 선택인지(사용자가 직접 누르면 false)

  function lightInputs(){
    return {
      cob: document.querySelector('input[name="light"][value="' + LIGHT_COB + '"]'),
      rail: document.querySelector('input[name="light"][value="' + LIGHT_RAIL + '"]'),
      railU: document.querySelector('input[name="light"][value="' + LIGHT_RAIL_U + '"]')
    };
  }
  function selectedLight(){
    var list = document.querySelectorAll('input[name="light"]');
    for (var i = 0; i < list.length; i++){ if (list[i].checked) return list[i].value; }
    return LIGHT_COB;
  }
  /* #3671: 조명 가능 여부는 입력 방식(프리셋/직접입력)이 아니라 최종 가로·세로 값으로만 정한다.
     가격 계산(dims)과 같은 기준 — 직접 입력은 등급 최소~4,000mm 안으로 보정한 값을 쓴다. */
  var LIGHT_MIN = { ss: {w: 1500, d: 1800}, ssp: {w: 2000, d: 2000}, double: {w: 2200, d: 2400} };
  function selectedDims(){
    var key = checkedValue("size");
    if (!key) return null;
    var g = checkedValue("grade");
    var m = LIGHT_MIN[g] || LIGHT_MIN.ss;
    var M = 4000;
    if (key === "custom"){
      var cw = $("cw"), cd = $("cd");
      var w = Number(digits(cw && cw.value)) || m.w;
      var d = Number(digits(cd && cd.value)) || m.d;
      return {w: Math.min(M, Math.max(m.w, w)), d: Math.min(M, Math.max(m.d, d))};
    }
    var s = SIZE[key];
    if (!s || !s.w) return null;
    return {w: Math.max(m.w, s.w), d: Math.max(m.d, s.d)};
  }
  /* 라인타공 면(기본 뒷면) 내부 유효 길이 — 양 끝 벽 두께를 뺀다.
     싱글·플러스와 맞춤 규격은 110+110, 더블만 외벽 110 + 내벽 110 = 220씩.
     configurator.js 의 slatLineLen 과 같은 기준입니다. */
  function lineLenOf(dim){
    if (!dim) return 0;
    var grade = checkedValue("grade");
    var fin = (grade === "double") ? 220 : FIN_MM;   /* 더블만 양 끝 220, 싱글·플러스·맞춤은 110 */
    return Math.max(0, dim.w - fin*2);
  }
  /* #4516 저층 공간(외고 ≤1,850mm) — 3D에서 ?h= 로 넘어오면 원형 직부등 1구(slim1) 고정.
     숨김 라디오를 같은 name="light" 로 두어 요약·금액 내역·접수 메모·SIM_SPEC 이 모두 이 값을 본다. */
  var LIGHT_SLIM = "원형 직부등 1구";
  function lowCeilH(){
    var el = document.getElementById("q-h");
    var h = Number(el && el.value) || 0;
    return (h >= 1200 && h <= 1850) ? h : 0;
  }
  function applyLowCeilLight(){
    var slim = document.querySelector('input[name="light"][value="' + LIGHT_SLIM + '"]');
    if (!slim) return false;
    var low = !!lowCeilH();
    var chip = slim.closest("label");
    var others = [LIGHT_COB, LIGHT_RAIL, LIGHT_RAIL_U, "상담 후 결정"];
    var lb = document.getElementById("light-lb");
    if (low){
      if (chip) chip.hidden = false;
      slim.disabled = false;
      if (!slim.checked) slim.checked = true;
      others.forEach(function(v){
        var r = document.querySelector('input[name="light"][value="' + v + '"]');
        if (!r) return;
        r.disabled = true; r.checked = false;
        var l = r.closest("label"); if (l) l.classList.add("is-locked");
      });
      if (lb) lb.textContent = "조명 — 원형 직부등 1구 (저층 전용)";
      var rule = $("light-rule");
      if (rule) rule.innerHTML = "저층 공간(외고 1,850mm 이하)은 <b>원형 직부등 1구</b>로 시공합니다. 색온도는 아래에서 고르신 값 그대로 적용됩니다.";
    } else {
      if (chip) chip.hidden = true;
      slim.disabled = true; slim.checked = false;
      others.forEach(function(v){
        var r = document.querySelector('input[name="light"][value="' + v + '"]');
        if (!r) return;
        r.disabled = false;
        var l = r.closest("label"); if (l) l.classList.remove("is-locked");
      });
      if (lb) lb.textContent = "조명 — COB 매립등 2구 · 레일등 · 레일등\u00a0ㄷ자";
    }
    return low;
  }
  window.BEOQ_APPLY_LOW_CEIL = applyLowCeilLight;
  function syncLightRule(){
    var inp = lightInputs();
    if (!inp.cob || !inp.rail) return;
    if (applyLowCeilLight()) return;   /* 저층은 규격과 무관하게 원형 직부등 1구 고정 */
    var dim = selectedDims();
    var lineLen = lineLenOf(dim);
    var needRail = lineLen >= LIGHT_RAIL_MIN_MM;
    var lbl = inp.cob.closest("label");
    var cur = selectedLight();
    /* 레일등과 레일등 ㄷ자는 같은 레일 계열 — 규격이 커져도 고른 쪽을 그대로 둡니다 */
    var railLike = cur === LIGHT_RAIL || cur === LIGHT_RAIL_U;
    if (needRail){
      inp.cob.disabled = true;
      if (lbl) lbl.classList.add("off");
      if (!railLike){ inp.rail.checked = true; lightAuto = true; }
    } else {
      inp.cob.disabled = false;
      if (lbl) lbl.classList.remove("off");
      if (lightAuto && railLike) inp.cob.checked = true;
    }
    var rule = $("light-rule");
    if (rule) rule.innerHTML = needRail
      ? "라인타공 면 내부 <b>" + lineLen.toLocaleString("ko-KR") + "mm(2,100mm 이상)</b> 규격은 천장 트랙을 따라 길게 배치하는 <b>레일등</b>으로 시공합니다. COB 매립등은 이 규격에서 선택할 수 없습니다."
      : "매립등은 <b>주백색(4000K)</b> 2구로 시공합니다. 원하시면 <b>레일등</b>으로 바꾸실 수 있습니다.";
  }
  Array.prototype.forEach.call(document.querySelectorAll('input[name="light"]'), function(r){
    r.addEventListener("change", function(){ if (r.checked) lightAuto = false; });
  });
  ["cw", "cd"].forEach(function(id){
    var el = $(id);
    if (el) el.addEventListener("input", syncLightRule);
  });
  /* 값이 프로그램으로 채워지는 경로(프리셋→직접입력·실속 추천·등급 전환)는 change 뒤에
     render()가 다시 그린다 — render()에서도 이 판정을 부른다(#3671). */
  window.BEOQ_SYNC_LIGHT = syncLightRule;
  syncLightRule();

  /* ---------- 홈 제품 카드·비교표 → 등급·규격 미리 선택 (#3972) ----------
     받는 형식:
       ?spec=ss | ssp | double                 — 기존 홈 카드(등급 + 카드의 예시 규격)
       ?grade=single|plus|double + ?spec=1500x1800 — 등급과 규격을 각각
       ?spec=ssp-2000x2400 · double-3000x3000   — 등급-가로x세로
       ?spec=1500x1800                          — 규격만(등급은 grade 또는 직접 선택)
     등급을 고르고, 규격을 출발점으로만 둔다. 들어온 뒤 등급을 바꿔도 규격은 그대로 남는다(두 축은 독립). */
  (function(){
    function param(name){
      var m = new RegExp("[?&]" + name + "=([^&#]*)", "i").exec(location.search);
      if (!m) return "";
      try { return decodeURIComponent(m[1].replace(/\+/g, " ")).trim(); } catch (e) { return m[1].trim(); }
    }
    var GQ = { single: "ss", plus: "ssp", "double": "double", value: "ss", standard: "ssp", premium: "double", ss: "ss", ssp: "ssp", db: "double" };
    var SEED = { ss: "1500x1800", ssp: "2000x2000", "double": "2200x2400" };
    var rawGrade = param("grade").toLowerCase();
    var rawSpec = param("spec").toLowerCase();
    var gradeKey = GQ[rawGrade] || "";
    var dims = "";
    var seedOnly = false;
    var rawFrom = param("from").toLowerCase();
    var isClinic = rawFrom.indexOf("clinic") === 0;

    if (/^\d{3,4}x\d{3,4}$/.test(rawSpec)){
      dims = rawSpec;
    } else {
      var sm = /^([a-z]+)[-_](\d{3,4})x(\d{3,4})$/.exec(rawSpec);
      if (sm && GQ[sm[1]]){
        gradeKey = GQ[sm[1]];
        dims = sm[2] + "x" + sm[3];
      } else if (rawSpec && GQ[rawSpec]){
        gradeKey = GQ[rawSpec];
        seedOnly = true;
      }
    }

    if (gradeKey){
      var grade = document.querySelector('input[name="grade"][value="' + gradeKey + '"]');
      if (grade){
        grade.checked = true;
        grade.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
    /* 청력검사실 표준 구성은 슈퍼싱글 2,000×2,000 + 800×800 검사시창(388만 원) — clinic 유입에서
       규격을 지정하지 않은 링크(?spec=ss · ?grade=single · ?from=clinic-*)도 2,000×2,000으로 연다 */
    if (seedOnly && gradeKey) dims = (isClinic && gradeKey === "ss") ? "2000x2000" : (SEED[gradeKey] || "");
    else if (isClinic && !dims && gradeKey === "ss") dims = "2000x2000";

    if (dims){
      var dm = /^(\d{3,4})x(\d{3,4})$/.exec(dims);
      if (dm){
        var w = parseInt(dm[1], 10), d = parseInt(dm[2], 10);
        var preset = document.querySelector('input[name="size"][value="' + w + 'x' + d + '"]');
        if (preset){
          if (!seedOnly || !checkedValue("size")){
            preset.checked = true;
            preset.dispatchEvent(new Event("change", { bubbles: true }));
          }
        } else {
          var cu = document.querySelector('input[name="size"][value="custom"]');
          if (cu){
            cu.checked = true;
            cu.dispatchEvent(new Event("change", { bubbles: true }));
            var cwEl = document.getElementById("cw"), cdEl = document.getElementById("cd");
            if (cwEl) cwEl.value = String(w);
            if (cdEl) cdEl.value = String(d);
            if (cwEl) cwEl.dispatchEvent(new Event("input", { bubbles: true }));
          }
        }
      }
    } else if (rawSpec === "custom"){
      var cus = document.querySelector('input[name="size"][value="custom"]');
      if (cus){ cus.checked = true; cus.dispatchEvent(new Event("change", { bubbles: true })); }
    }

    /* ---------- 시창 선택 파라미터(?ws=800x800 · ?wsm=…) · clinic 유입 (#4009) ----------
       3D 인수(sim=1) 파서와 같은 시창 키를 직접 진입에서도 읽는다.
       clinic.html 유입(from=clinic-*)은 표준 구성(슈퍼싱글 2,000×2,000 + 800×800 검사시창)으로
       열리도록, 시창 파라미터가 없으면 800×800 시창을 기본 선택한다. */
    var WINP = { "600x800": "벽면 시창 (600×800)", "800x800": "벽면 시창 (800×800)", "1200x800": "벽면 시창 (1,200×800)",
                 "double1200": "이중창 (1,200×800)", "casement": "캐스먼트창 (600×600)" };
    var rawWs = param("ws").toLowerCase();
    var rawWsm = param("wsm").toLowerCase();
    if (!rawWs && !rawWsm && isClinic) rawWs = "800x800";
    var wkeys = (rawWs ? [rawWs] : []).concat(rawWsm ? rawWsm.split(",") : []);
    /* 벽 창은 한 면에 하나만 (#4063-2) — 주소에 창이 여러 개 실려 오면 첫 번째 창만 선택한다 */
    var winApplied = false;
    wkeys.forEach(function(k){
      if (winApplied) return;
      var label = WINP[String(k || "").trim()];
      if (!label) return;
      var cb = document.querySelector('#q-form input[name="win"][value="' + label + '"]');
      if (cb){ winApplied = true; cb.checked = true; cb.dispatchEvent(new Event("change", { bubbles: true })); }
    });

  })();

  /* ---------- 추천 조합 → 개별 칩 동기화 ---------- */
  var COMBO = {
    "스튜디오 베스트": ["연베이지", "005 메이플"],
    "클린 화이트": ["화이트", "004 화이트워시"],
    "블랙 & 화이트": ["블랙", "003 화이트"],
    "모던 다크": ["연그레이", "008 다크 월넛"]
  };
  /* 옛 12색 이름이 링크·이전 저장값으로 넘어와도 칩을 못 찾아 멈추지 않게 지금 6색으로 잇는다 */
  /* 예전 표기로 저장된 선택값·링크를 새 실물 정본 이름으로 잇는다 (구 라벨 → 새 라벨) */
  var LEGACY_BOARD = { "\uB77C\uC774\uD2B8\uADF8\uB808\uC774":"연그레이", "\uCC28\uCF5C":"진그레이" };
  function checkRadio(name, value){
    var hit = null;
    Array.prototype.forEach.call(document.querySelectorAll('input[name="' + name + '"]'), function(r){
      if (r.value === value) { r.checked = true; hit = r; }
    });
    if (!hit && name === "board" && LEGACY_BOARD[value]) return checkRadio(name, LEGACY_BOARD[value]);
    if (hit) hit.dispatchEvent(new Event("change"));
    return !!hit;
  }
  var applyingCombo = false;
  Array.prototype.forEach.call(document.querySelectorAll('input[name="combo"]'), function(r){
    r.addEventListener("change", function(){
      if (!r.checked) return;
      var pair = COMBO[r.value];
      if (pair) {
        applyingCombo = true;
        checkRadio("board", pair[0]);
        checkRadio("slat", pair[1]);
        applyingCombo = false;
      }
      setRef(r.value);
    });
  });
  /* 개별 칩을 직접 바꾸면 추천 조합 표시는 '직접 고르기'로 */
  function markManual(){
    if (applyingCombo) return;
    var manual = document.querySelector('input[name="combo"][value="직접 고르기"]');
    if (manual) manual.checked = true;
    setRef("직접 고르기");
  }
  ["board", "slat"].forEach(function(name){
    Array.prototype.forEach.call(document.querySelectorAll('input[name="' + name + '"]'), function(r){
      r.addEventListener("change", function(){ if (r.checked) markManual(); });
    });
  });

  /* ---------- 결제·증빙 칩은 하나만 고르고, 한 번 더 누르면 해제 ---------- */
  Array.prototype.forEach.call(document.querySelectorAll("#pay-chips input"), function(r){
    r.addEventListener("change", function(){
      if (!r.checked) return;
      Array.prototype.forEach.call(document.querySelectorAll("#pay-chips input"), function(o){
        if (o !== r) o.checked = false;
      });
    });
  });

  /* ---------- 추천 조합별 실제 시공 레퍼런스 ---------- */
  var REF = {
    "default": {
      img: "assets/studio-best-1000.webp",
      alt: "피아노와 바이올린이 놓인 음악 스튜디오 내부. 연베이지 아트보드 세 면과 005 메이플 라인타공 한 면, 중앙 LED등과 매립등으로 마감한 실제 시공",
      pill: "대표 시공 컷",
      name: "스튜디오 베스트",
      sub: "연베이지 3면 · 005 메이플 1면",
      point: "가장 많이 찾는 조합입니다. 조합을 고르시면 그 조합의 실제 시공 사진으로 바뀝니다."
    },
    "스튜디오 베스트": {
      img: "assets/studio-best-1000.webp",
      alt: "피아노와 바이올린이 놓인 음악 스튜디오 내부. 연베이지 아트보드 세 면과 005 메이플 라인타공 한 면, 중앙 LED등과 매립등으로 마감한 실제 시공",
      pill: "실제 시공 사진",
      name: "스튜디오 베스트",
      sub: "연베이지 3면 · 005 메이플 1면",
      point: "가장 많이 찾는 조합입니다. 피아노와 바이올린이 놓인 음악 스튜디오 시공 컷으로, 연베이지 아트보드 세 면에 005 메이플 라인타공 한 면이 따뜻하게 이어집니다. 먼지나 자국이 눈에 덜 띄어 관리도 무난합니다."
    },
    "클린 화이트": {
      img: "assets/clean-white-1000.webp",
      alt: "천장까지 화이트로 마감한 내부와 화이트 라인타공 한 면, 천장 중앙등과 COB 매립등 2구의 실제 시공",
      pill: "실제 시공 사진",
      name: "클린 화이트",
      sub: "화이트 3면 · 004 화이트워시 1면",
      point: "밝은 톤이라 좁은 방도 한결 넓어 보입니다. 흰 계열은 자국이 잘 보여 주기적인 관리가 필요합니다."
    },
    "블랙 & 화이트": {
      img: "assets/interior-door-1000.webp",
      alt: "블랙 아트보드 세 면과 화이트 라인타공 한 면의 실제 시공 내부",
      pill: "실제 시공 사진",
      name: "블랙 & 화이트",
      sub: "블랙 3면 · 003 화이트 1면",
      point: "검은 벽체에 흰 라인타공 한 면을 대비시킨 모노톤입니다. 조명을 켜면 라인 사이 그림자가 또렷하게 살아납니다."
    },
    "모던 다크": {
      img: "assets/modern-dark-1000.webp",
      alt: "연그레이 아트보드 세 면과 008 다크 월넛 라인타공 한 면, 천장 중앙등과 COB 매립등 2구의 실제 시공 내부",
      pill: "실제 시공 사진",
      name: "모던 다크",
      sub: "연그레이 3면 · 008 다크 월넛 1면",
      point: "실제 시공한 컷입니다. 연그레이 아트보드 세 면에 008 다크 월넛 라인타공 한 면을 세우고, 천장 중앙등과 COB 매립등 2구 불빛이 라인 사이를 따라 떨어집니다. 차분하고 묵직한 작업실 분위기입니다."
    }
  };
  var REF_GALLERY = [
    {img: "assets/interior-slat-1000.webp", alt: "베이지 아트보드와 내추럴 오크 라인타공의 실제 시공 내부", cap: "베이지 · 내추럴 오크"},
    {img: "assets/clinic-interior-slat-1000.webp", alt: "화이트 라인타공과 시스템도어의 실제 시공 내부", cap: "화이트 · 시스템도어"},
    {img: "assets/interior-lab-1000.webp", alt: "연그레이 아트보드와 내추럴 오크 라인타공의 실제 시공 내부", cap: "연그레이 · 내추럴 오크"}
  ];
  var refBox = $("combo-ref");
  var refImgs = refBox ? refBox.querySelectorAll(".stage img") : [];
  var refCv = refBox ? refBox.querySelector(".cv") : null;
  var refActive = 0, refCur = "", refGalleryBuilt = false;

  function refSwatch(name, value){
    if (!value) return null;
    var inputs = document.querySelectorAll('input[name="' + name + '"]');
    for (var i = 0; i < inputs.length; i++){
      if (inputs[i].value !== value) continue;
      var c = inputs[i].parentNode.querySelector(".c");
      if (!c) return null;
      return {hex: (c.style.getPropertyValue("--c") || "").trim(), wood: c.classList.contains("wood")};
    }
    return null;
  }
  function refPhoto(item){
    if (!refImgs.length) return;
    if (refCv) refCv.classList.remove("on");
    var next = 1 - refActive;
    var img = refImgs[next];
    if (!img) return;
    var fired = false;
    function done(){
      if (fired) return;
      fired = true;
      img.classList.add("on");
      if (refImgs[refActive] && refImgs[refActive] !== img) refImgs[refActive].classList.remove("on");
      refActive = next;
    }
    img.onload = function(){ img.onload = null; done(); };
    img.alt = item.alt || "";
    var low = item.img.replace("-1000.webp", "-700.webp");
    img.srcset = low !== item.img ? low + " 700w, " + item.img + " 1000w" : "";
    img.src = item.img;
    if (img.complete && img.naturalWidth) done();
  }
  function refColorView(){
    var b = checkedValue("board"), s = checkedValue("slat");
    if (!refCv) return {b: b, s: s};
    var bi = refCv.querySelectorAll("i")[0], si = refCv.querySelectorAll("i")[1];
    var bs = refSwatch("board", b), ss = refSwatch("slat", s);
    if (bi) bi.style.setProperty("--c", (bs && bs.hex) || "#EFEAE1");
    if (si){
      si.style.setProperty("--c", (ss && ss.hex) || "#EFEAE1");
      si.classList.toggle("wood", !!(ss && ss.wood));
    }
    refCv.classList.add("on");
    return {b: b, s: s};
  }
  function refGallery(){
    var g = $("ref-gallery");
    if (!g) return;
    if (!refGalleryBuilt){
      g.innerHTML = REF_GALLERY.map(function(it){
        var low = it.img.replace("-1000.webp", "-700.webp");
        return '<figure><img src="' + low + '" srcset="' + low.replace("-700.webp", "-400.webp") + ' 400w, ' + low + ' 700w" sizes="(min-width:900px) 100px, 30vw" alt="' + esc(it.alt) + '" width="400" height="300" loading="lazy" decoding="async"><figcaption>'
          + esc(it.cap) + '</figcaption></figure>';
      }).join("");
      refGalleryBuilt = true;
    }
    g.hidden = false;
  }
  function setRef(key){
    if (!refBox) return;
    var item = REF[key] || REF["default"];
    var isManual = key === "직접 고르기";
    var g = $("ref-gallery"), btn = $("ref-3d"), pill = $("ref-pill");
    var name = $("ref-name"), sub = $("ref-sub"), point = $("ref-point");
    var subText = item.sub, pointText = item.point, titleText = item.name;
    if (isManual){
      var picked = refColorView();
      titleText = "직접 고르기";
      subText = "아트보드 " + (picked.b || "선택 전") + " · 라인타공 " + (picked.s || "선택 전");
      pointText = "6색 아트보드와 8종 라인타공을 각각 고르실 수 있습니다. 색을 고르시면 이 자리에 두 면의 색이 그대로 나옵니다.";
      if (pill) pill.textContent = "선택한 색 미리보기";
      refGallery();
      if (btn) btn.hidden = false;
    } else {
      refPhoto(item);
      if (pill) pill.textContent = item.pill;
      if (g) g.hidden = true;
      if (btn) btn.hidden = false;
    }
    if (name) name.textContent = titleText;
    if (sub) sub.textContent = subText;
    if (point) point.textContent = pointText;
    if (refCur !== key){
      refBox.classList.remove("swap");
      void refBox.offsetWidth;
      refBox.classList.add("swap");
    }
    refCur = key;
  }
  /* 색 조합(아트보드·라인타공)에 맞춰 추천 조합 칩·기준 사진을 다시 맞춘다 —
     '원래 사양으로 되돌리기'처럼 프로그램으로 색을 되돌릴 때 change 이벤트가 없어 칩만 남던 불일치 */
  window.BEOQ_SYNC_COMBO = function(){
    var bEl = document.querySelector('#q-form input[name="board"]:checked');
    var sEl = document.querySelector('#q-form input[name="slat"]:checked');
    var b = bEl ? bEl.value : "", s = sEl ? sEl.value : "";
    var lbl = "직접 고르기";
    Object.keys(COMBO).forEach(function(k){ if (COMBO[k][0] === b && COMBO[k][1] === s) lbl = k; });
    var cEl = document.querySelector('#q-form input[name="combo"][value="' + lbl + '"]');
    if (cEl) cEl.checked = true;
    setRef(lbl);
    return lbl;
  };

  /* ---------- 메시지 ---------- */
  var _toastT = null;
  function toast(text){
    var t = document.getElementById("beo-toast");
    if (!t) return;
    t.hidden = !text;
    t.textContent = text || "";
    clearTimeout(_toastT);
    if (text) _toastT = setTimeout(function(){ t.hidden = true; }, 7000);
  }
  function msg(text, kind){
    var el = $("msg");
    if (!el) return;
    el.textContent = text || "";
    el.className = "msg " + (kind || "");
    el.hidden = !text;
    /* 오류는 화면을 옮긴 뒤에도 눈앞에 남게 — 맨 아래 문구를 상단 토스트로 한 번 더 */
    if (kind === "err" && text) toast(text);
    else if (kind !== "err") toast("");
  }
  /* 잘못된 칸 표시 — 값을 고치면 바로 지운다 */
  function flagInvalid(target){
    var el = (typeof target === "string") ? document.getElementById(target) : target;
    if (!el) return;
    el.classList.add("is-invalid");
    el.setAttribute("aria-invalid", "true");
  }
  function clearInvalid(){
    Array.prototype.forEach.call(document.querySelectorAll("#q-form .is-invalid"), function(el){
      el.classList.remove("is-invalid"); el.removeAttribute("aria-invalid");
    });
  }
  (function(){
    var f = document.getElementById("q-form");
    if (!f) return;
    var soften = function(e){
      var t = e.target;
      if (!t) return;
      if (t.classList) t.classList.remove("is-invalid");
      if (t.removeAttribute) t.removeAttribute("aria-invalid");
      var p = t.closest ? t.closest(".is-invalid") : null;
      if (p) { p.classList.remove("is-invalid"); p.removeAttribute("aria-invalid"); }
    };
    f.addEventListener("input", soften);
    f.addEventListener("change", soften);
  })();

  function checkedValue(name){
    var el = document.querySelector('input[name="' + name + '"]:checked');
    return el ? el.value : "";
  }
  function checkedList(name){
    return Array.prototype.map.call(document.querySelectorAll('input[name="' + name + '"]:checked'), function(el){
      return el.value;
    });
  }

  /* ============================================================
     3D 사양을 접수 메모에 구조적으로 남긴다 (2026-12-10)
     admin.html · care-admin.html · care-doc.html 이 이미 읽는 [SIM_SPEC] JSON 과
     100% 같은 규격으로 쓴다 — 소비자만 있고 생산자가 없어서 관리자·케어의 3D/도면 링크가
     고객이 고른 것과 다른 부스를 열던 끊김의 근원이었다.
     키: model(ss/ssp/db) w d ab sl sp light lt fl door hg win wp pr (+ mo sh sl2)
     · 폼에 고른 값(등급·규격·아트보드·라인타공·조명·중앙등·창문·경첩)은 항상 지금 화면이 이긴다.
     · 폼에 칸이 없는 값(문 위치·시창 벽·라인타공 벽·마루·몰딩·운송)은 3D에서 넘어온 값(window.BEOQ_SIM)을 쓴다.
     ============================================================ */
  var AB_KEY = { "연베이지":"beige", "진베이지":"beige_d", "화이트":"white", "연그레이":"gray_l", "진그레이":"gray_d", "블랙":"black" };
  var AB_LABEL = { beige:"연베이지", beige_d:"진베이지", white:"화이트", gray_l:"연그레이", gray_d:"진그레이", black:"블랙", charcoal:"진그레이" };
  var SL_KEY = { "내추럴 오크":"oak", "미디엄 월넛":"walnut", "화이트":"white", "화이트워시":"whitewash",
                 "메이플":"maple", "티크":"teak", "애쉬 오크":"ash", "다크 월넛":"dark" };
  var SL_LABEL = { oak:"내추럴 오크", walnut:"미디엄 월넛", white:"화이트", whitewash:"화이트워시",
                   maple:"메이플", teak:"티크", ash:"애쉬 오크", dark:"다크 월넛" };
  var FL_LABEL = { oak:"멜로우 오크", pine:"화이트 파인" };
  var WIN_KEY = { "벽면 시창 (600×800)":"600x800", "벽면 시창 (800×800)":"800x800",
                  "벽면 시창 (1,200×800)":"1200x800", "이중창 (1,200×800)":"double1200",
                  "캐스먼트창 (600×600)":"casement" };
  var WIN_TXT = { "600x800":"600×800 시창", "800x800":"800×800 시창", "1200x800":"1,200×800 시창",
                  double1200:"이중창 1,200", casement:"여닫이창 600×600 (캐스먼트)" };
  var LIGHT_KEY = { "COB 매립등 2구 (주백색 4000K)":"cob", "레일등":"rail", "레일등 ㄷ자 (문 쪽 제외 3면)":"rail_u", "원형 직부등 1구":"slim1" };
  var MODEL_KEY = { ss:"ss", ssp:"ssp", double:"db" };
  var MODEL_GR = { ss:"single", ssp:"plus", db:"double" };
  var WALL_TXT = { left:"좌측", back:"후면", right:"우측" };
  var DOOR_TXT = { left:"좌측 구석", center:"가운데", right:"우측 구석" };
  var SHIP_TXT = { metro:"수도권", near:"근거리", mid:"중거리", far:"원거리", far2:"초원거리" };
  /* 운송 라디오 값(한글) → 3D 구간 키 · 몰딩 키↔표시 이름 (2026-12-21 #3387) */
  var SHIP_KEY = { "수도권":"metro", "근거리":"near", "중거리":"mid", "원거리":"far", "초원거리":"far2" };
  var MOLD_KEY = { "화이트":"white", "메이플":"maple", "블랙":"black", white:"white", maple:"maple", black:"black" };
  var MOLD_TXT = { white:"화이트", maple:"메이플", black:"블랙" };
  var WALL3 = ["back", "left", "right"];
  function simExtra(){
    return (window.BEOQ_SIM && typeof window.BEOQ_SIM === "object") ? window.BEOQ_SIM : {};
  }
  function simHidden(id){ var e = document.getElementById(id); return e ? String(e.value || "").trim() : ""; }
  /* '005 메이플' → maple — 접수 메모의 3자리 접두를 도면(blueprint)이 색으로 못 읽던 원인 */
  function slatKey(v){ return SL_KEY[String(v || "").replace(/^\d{3}\s*/, "").trim()] || ""; }
  function simSpecNow(){
    var ex = simExtra();
    var gk = checkedValue("grade") || "";
    var sizeKey = checkedValue("size") || "";
    var w = 0, d = 0;
    if (sizeKey === "custom"){
      w = Number(digits($("cw") ? $("cw").value : ""));
      d = Number(digits($("cd") ? $("cd").value : ""));
    } else if (sizeKey && SIZE[sizeKey]){
      w = Number(SIZE[sizeKey].w) || 0; d = Number(SIZE[sizeKey].d) || 0;
    }
    if (!w || !d){ w = Number(ex.w) || 0; d = Number(ex.d) || 0; }
    var o = { model: MODEL_KEY[gk] || ex.model || "ss", w: w, d: d };
    var ab = AB_KEY[checkedValue("board") || ""]; if (ab) o.ab = ab;
    var sl = slatKey(checkedValue("slat")); if (sl) o.sl = sl;
    var lk = LIGHT_KEY[checkedValue("light") || ""]; if (lk) o.light = lk;
    var cen = checkedValue("cen") || "";
    if (/6500/.test(cen)) o.lt = "6500";
    else if (/4000/.test(cen)) o.lt = "4000";
    var wins = checkedList("win"), winKey = "", winAll = [];
    for (var i = 0; i < wins.length; i++){ var wkk = WIN_KEY[wins[i]]; if (wkk){ winAll.push(wkk); if (!winKey) winKey = wkk; } }
    o.win = winKey || "none";
    o.wins = winAll;
    var optNow = checkedList("opt").join(" ");
    if (optNow.indexOf("프로젝트창 600×600") >= 0) o.pr = "in600";
    else if (optNow.indexOf("프로젝트창") >= 0) o.pr = "in";
    var hgTxt = checkedValue("hinge") || "";
    if (/좌경첩/.test(hgTxt)) o.hg = "left";
    else if (/우경첩/.test(hgTxt)) o.hg = "right";
    /* 상담 폼에 칸이 없는 값 — 3D에서 넘어온 사양 그대로 */
    if (ex.door) o.door = ex.door;
    if (!o.hg && ex.hg) o.hg = ex.hg;
    if (o.sl && ex.sp) o.sp = ex.sp;
    if (o.win !== "none" && ex.wp) o.wp = ex.wp;
    if (ex.fl) o.fl = ex.fl;
    /* #4516 3D에서 넘어온 02 스타일 트림·저층 높이 — 접수 SIM_SPEC 과 3D 복귀 링크에 그대로 */
    var toneNow = simHidden("q-tone");
    if (toneNow === "slat" || toneNow === "art") o.tone = toneNow;
    if (toneNow === "art") { var tlNow = simHidden("q-tl"); if (tlNow) o.tl = tlNow; }
    var hNow = Number(simHidden("q-h")) || 0;
    if (hNow) o.h = hNow;
    var moNow = MOLD_KEY[ex.mo || ""]; if (moNow) o.mo = moNow;
    /* 운송은 지금 견적서에서 고른 지역이 기준 — 3D에서 넘어온 옛 구간을 쓰지 않는다 */
    var shNow = SHIP_KEY[checkedValue("region") || ""] || ex.sh || "";
    if (shNow) o.sh = shNow;
    /* 방염·바닥 방진은 견적서 체크박스가 기준 — 3D 복귀·SIM_SPEC에도 같이 넘긴다 */
    if (checkedList("fire").length) o.fm = true;
    if (checkedList("vib").length) o.fv = true;
    if (checkedList("slat2").length){
      var spBase = o.sp || "back";
      var wpBase = (o.win !== "none") ? (o.wp || "") : "";
      var sl2Now = (ex.sl2 && WALL3.indexOf(ex.sl2) >= 0 && ex.sl2 !== spBase) ? ex.sl2 : "";
      if (!sl2Now){
        for (var wi = 0; wi < WALL3.length; wi++){
          if (WALL3[wi] !== spBase && WALL3[wi] !== wpBase){ sl2Now = WALL3[wi]; break; }
        }
      }
      if (sl2Now) o.sl2 = sl2Now;
    }
    return o;
  }
  function simParamsOf(spec){
    var p = [], add = function(k, v){ if (v !== undefined && v !== null && v !== "") p.push(k + "=" + encodeURIComponent(v)); };
    add("sim", "1"); add("w", spec.w); add("d", spec.d);
    add("gr", MODEL_GR[spec.model] || "single");
    add("da", spec.door); add("hg", spec.hg); add("lf", spec.sp);
    /* 저층 원형 직부등 1구(slim1)는 lm 을 싣지 않는다 — configurator 와 같은 규칙(COB 누출 0) */
    if (spec.light && spec.light !== "slim1") add("lm", spec.light);
    if (spec.win && spec.win !== "none"){ add("ws", spec.win); add("wc", "1"); add("wn", spec.wp); if (spec.wins && spec.wins.length > 1) add("wsm", spec.wins.slice(1).join(",")); }
    if (spec.pr === "in") add("pj", "in");
    else if (spec.pr === "in600") add("pj", "in600");
    add("bb", AB_LABEL[spec.ab] || spec.ab);
    add("sl", SL_LABEL[spec.sl] || spec.sl);
    if (spec.sl2) add("sl2", spec.sl2);
    add("fl", FL_LABEL[spec.fl] || spec.fl);
    add("mo", MOLD_TXT[spec.mo] || spec.mo);
    if (spec.lt === "6500") add("lt", "6500");
    if (spec.tone === "slat" || spec.tone === "art"){ add("tone", spec.tone); if (spec.tone === "art" && spec.tl) add("tl", spec.tl); }
    if (spec.h) add("h", spec.h);
    if (spec.fm) add("fm", "1");
    if (spec.fv) add("fv", "1");
    add("sh", spec.sh);
    return p.join("&");
  }
  function bpParamsOf(spec){
    var p = [], add = function(k, v){ if (v !== undefined && v !== null && v !== "") p.push(k + "=" + encodeURIComponent(v)); };
    add("w", spec.w); add("d", spec.d); add("ds", "front");
    add("gr", MODEL_GR[spec.model] || "single");
    add("da", spec.door); add("hg", spec.hg); add("lf", spec.sp);
    /* 저층 원형 직부등 1구(slim1)는 lm 을 싣지 않는다 — 도면은 외고(h)로 저층을 판정한다 */
    if (spec.light && spec.light !== "slim1") add("lm", spec.light);
    if (spec.win && spec.win !== "none"){ add("ws", spec.win); add("wc", "1"); add("wn", spec.wp); }
    if (spec.pr === "in") add("pj", "in");
    else if (spec.pr === "in600") add("pj", "in600");
    add("bb", AB_LABEL[spec.ab] || spec.ab);
    add("sl", SL_LABEL[spec.sl] || spec.sl);   /* 3자리 접두 없이 — 도면은 '005 메이플'을 색으로 못 읽는다 */
    add("fl", FL_LABEL[spec.fl] || spec.fl);
    if (spec.lt === "6500") add("lt", "6500");
    /* 몰딩은 도면 정본 표기 — 3D '화이트' → 도면 '백색' (연그레이·화이트 아트보드 정본) */
    if (spec.mo) add("mc", spec.mo === "white" ? "백색" : (MOLD_TXT[spec.mo] || spec.mo));
    /* 02 투톤(fin=art · 하단 low) · 03 시그니처(fin=slat) — 도면 트림·발주표에 그대로 */
    if (spec.tone === "slat" || spec.tone === "art"){
      add("fin", spec.tone);
      if (spec.tone === "art" && spec.tl) add("low", AB_LABEL[spec.tl] || spec.tl);
    }
    /* 저층 외고 · 방염 아트보드 — 도면 높이 판정(≤1,850 원형 직부등)과 발주표 방염 표기 */
    if (spec.h) add("h", spec.h);
    if (spec.fm) add("fm", "1");
    add("from", "quote");
    return p.join("&");
  }
  function simLinkOf(spec){
    var base = (simExtra().sv === "b") ? "configurator-beta.html" : "configurator.html";
    return "https://beosoundproof.com/" + base + "?" + simParamsOf(spec);
  }
  function bpLinkOf(spec){
    return "https://beosoundproof.com/blueprint.html?" + bpParamsOf(spec);
  }
  /* "3D에서 넘어온 사양" 한 줄 — 폼을 고치면 이 값도 같이 바뀐다 */
  function simBitsOf(spec){
    var out = [];
    if (spec.w && spec.d) out.push(Number(spec.w).toLocaleString("ko-KR") + "×" + Number(spec.d).toLocaleString("ko-KR"));
    if (spec.ab) out.push(AB_LABEL[spec.ab] || spec.ab);
    if (spec.sl) out.push((SL_LABEL[spec.sl] || spec.sl) + (spec.sp ? "·" + (WALL_TXT[spec.sp] || "") : ""));
    if (spec.tone === "slat") out.push("시그니처 트림");
    else if (spec.tone === "art") out.push("투톤 아트보드");
    if (spec.sl2 && typeof spec.sl2 === "string") out.push("라인타공 추가 1면·" + (WALL_TXT[spec.sl2] || ""));
    if (spec.light) out.push(spec.light === "slim1" ? "원형 직부등 1구" : (spec.light === "rail_u" ? "레일등 ㄷ자(문 쪽 제외 3면)" : (spec.light === "rail" ? "레일등" : "COB 2구")));
    if (spec.lt) out.push((spec.light === "slim1" ? "색온도 " : "중앙등 ") + (spec.lt === "6500" ? "6500K" : "4000K"));
    if (spec.fl) out.push("마루 " + (FL_LABEL[spec.fl] || spec.fl));
    if (spec.mo) out.push("몰딩 " + (MOLD_TXT[spec.mo] || spec.mo));
    if (spec.win && spec.win !== "none") out.push((WIN_TXT[spec.win] || spec.win) + (spec.wp ? "·" + (WALL_TXT[spec.wp] || "") : ""));
    if (spec.door) out.push("문 " + (DOOR_TXT[spec.door] || spec.door));
    if (spec.hg) out.push(spec.hg === "left" ? "좌경첩" : "우경첩");
    if (spec.pr === "in") out.push("프로젝트창 1,200×600");
    else if (spec.pr === "in600") out.push("프로젝트창 600×600");
    out.push("운송 " + (SHIP_TXT[spec.sh] || "수도권"));
    return out.filter(Boolean);
  }
  /* '추가 메모'에 자동으로 넣는 한 줄 — 폼에 칸이 없는 3D 값과 지금 고른 값이 같은 기준을 따른다.
     고객이 직접 쓴 문장은 건드리지 않고 이 자동 줄만 갈아 끼운다(2026-12-21 #3387). */
  function simMemoLine(spec){
    var out = [];
    if (spec.fl) out.push("마루 " + (FL_LABEL[spec.fl] || spec.fl));
    if (spec.tone === "slat") out.push("시그니처 트림(하단 세로결 800 + 상단 아트보드 1,200)");
    else if (spec.tone === "art") out.push("투톤 아트보드");
    if (spec.mo) out.push("몰딩 " + (MOLD_TXT[spec.mo] || spec.mo));
    if (spec.sl) out.push("라인타공 " + (SL_LABEL[spec.sl] || spec.sl) + (spec.sp ? "(" + (WALL_TXT[spec.sp] || "") + " 벽)" : ""));
    if (spec.sl2 && typeof spec.sl2 === "string") out.push("라인타공 추가 1면(" + (WALL_TXT[spec.sl2] || spec.sl2) + " 벽)");
    if (spec.win && spec.win !== "none") out.push("시창 위치 " + (WALL_TXT[spec.wp] || "좌측") + " 벽");
    if (spec.door) out.push("문 위치 " + (DOOR_TXT[spec.door] || spec.door));
    if (spec.pr === "in") out.push("천장 프로젝트창 1,200×600");
    else if (spec.pr === "in600") out.push("천장 프로젝트창 600×600");
    out.push("운송 " + (SHIP_TXT[spec.sh] || "수도권"));
    out.push("3D에서 고른 사양 그대로 접수");
    return out.filter(Boolean).join(" · ");
  }
  window.BEOQ_SIM_SPEC = simSpecNow;
  window.BEOQ_SIM_BITS = function(){ return simBitsOf(simSpecNow()); };
  window.BEOQ_SIM_URL = function(){ return simLinkOf(simSpecNow()); };
  window.BEOQ_SIM_QUERY = function(){ return simParamsOf(simSpecNow()); };
  window.BEOQ_SIM_MEMO = function(){ return simMemoLine(simSpecNow()); };

  /* ---------- 접수 ---------- */
  function submitForm(e){
    e.preventDefault();
    if (state.busy) return;
    /* 봇·중복 접수 차단 — 걸리면 서버로 아무것도 보내지 않는다 */
    if (leadHpFilled()){ msg("접수를 마무리하지 못했습니다. 잠시 뒤 다시 시도하시거나 " + PHONE + " 으로 전화 주세요.", "err"); return; }
    if (leadTooFast()){ msg("아직 접수 내용을 확인하는 중입니다. 잠시 뒤 다시 눌러 주세요.", "err"); return; }

    clearInvalid();
    var gradeKey = checkedValue("grade");
    if (!gradeKey || !GRADE[gradeKey]) {
      if (document.documentElement.classList.contains("is-quick")) {
        flagInvalid("qk-uses");
        msg("부스 용도를 골라 주세요. (상세 사양에서 등급을 직접 고르셔도 됩니다.)", "err");
        var qkUsesEl = document.getElementById("qk-uses");
        if (qkUsesEl) qkUsesEl.scrollIntoView({block:"center"});
      } else {
        flagInvalid("grade-chips");
        msg("등급을 골라 주세요.", "err");
        document.getElementById("grade-chips").scrollIntoView({block:"center"});
      }
      return;
    }
    var sizeKey = checkedValue("size");
    if (!sizeKey || !SIZE[sizeKey]) { flagInvalid("size-chips"); msg("규격을 골라 주세요.", "err"); document.getElementById("size-chips").scrollIntoView({block:"center"}); return; }
    var grade = GRADE[gradeKey];
    var w = SIZE[sizeKey].w, d = SIZE[sizeKey].d;
    if (sizeKey === "custom") {
      w = Number(digits($("cw").value));
      d = Number(digits($("cd").value));
      if (!w || !d) { flagInvalid($("cw")); flagInvalid($("cd")); msg("맞춤 규격은 가로·세로를 mm로 입력해 주세요.", "err"); $("cw").focus(); return; }
      if (Math.min(w, d) < 1500 || Math.max(w, d) < 1800) { flagInvalid($("cw")); flagInvalid($("cd")); msg("최소 규격은 가로 1,500 × 세로 1,800입니다. 가로가 1,500mm보다 짧거나 세로가 1,800mm보다 짧으면 제작할 수 없습니다.", "err"); $("cw").focus(); return; }
      if (w > 5000 || d > 5000) { flagInvalid($("cw")); flagInvalid($("cd")); msg("가로·세로는 5,000mm까지 입력하실 수 있습니다. 그보다 크면 전화로 상담해 주세요.", "err"); $("cw").focus(); return; }
    }

    var region = checkedValue("region");
    if (!region) { flagInvalid("region-chips"); msg("설치 지역을 골라 주세요.", "err"); document.getElementById("region-chips").scrollIntoView({block:"center"}); return; }
    var area = ($("area").value || "").trim();
    if (area.length < 2) { flagInvalid($("area")); msg("상세 지역을 입력해 주세요. (동·구까지)", "err"); $("area").focus(); return; }

    var name = ($("name").value || "").trim();
    var phone = ($("phone").value || "").trim();
    if (!name) { flagInvalid($("name")); msg("성함을 입력해 주세요.", "err"); $("name").focus(); return; }
    if (digits(phone).length < 8) { flagInvalid($("phone")); msg("연락처를 정확히 입력해 주세요.", "err"); $("phone").focus(); return; }
    if (leadDup(phone)){ flagInvalid($("phone")); msg("이미 같은 연락처로 접수된 내용이 있습니다. 중복 접수는 저장되지 않으니, 내용을 고치시려면 " + PHONE + " 으로 전화 주세요.", "err"); $("phone").focus(); return; }
    if (!$("agree").checked) { flagInvalid($("agree").closest(".agree") || $("agree")); msg("개인정보 수집·이용 및 이용약관 동의에 체크해 주세요.", "err"); $("agree").focus(); return; }
    if (!sbReady) { msg("지금은 접수 연결을 준비 중입니다. " + PHONE + " 으로 전화 주세요.", "err"); return; }

    var board = checkedValue("board") || "상담 후 결정";
    var slat = checkedValue("slat") || "상담 후 결정";
    var light = checkedValue("light") || "상담 후 결정";
    var cen = checkedValue("cen") || "상담 후 결정";
    var hinge = checkedValue("hinge") || "우경첩 (기본)";
    var wins = checkedList("win");
    var opts = checkedList("opt");
    var vibs = checkedList("vib");
    var fires = checkedList("fire");
    var pays = checkedList("pay");
    var floorTxt = ($("floor").value || "").trim();
    var when = ($("when").value || "").trim();
    var memoText = ($("memo").value || "").trim();

    /* 등급과 규격을 각자의 축으로 접수한다 — admin.html 은 booth_type(등급)과 width/depth(규격)를 따로 읽는다 */
    var sizeLabel = (sizeKey === "custom")
      ? w.toLocaleString("ko-KR") + " × " + d.toLocaleString("ko-KR")
      : SIZE[sizeKey].label;

    var lines = [];
    lines.push("[등급] " + grade.type);
    /* 간편 접수에서 고른 부스 용도(#4228) — 등급을 바꿔도 고른 용도 그대로 접수에 남긴다 */
    var useNow = document.querySelector(".qk-use[aria-pressed='true'] b");
    if (useNow) lines.push("[용도] " + String(useNow.textContent || "").trim());
    lines.push("[규격] " + sizeLabel);
    lines.push("[문] " + hinge);
    lines.push("[아트보드 3면] " + board);
    lines.push("[라인타공 1면] " + slat);
    if (checkedList("slat2").length) lines.push("[라인타공 추가 1면] 적용");
    lines.push("[조명] " + light);
    lines.push("[중앙등] " + cen);
    if (wins.length) lines.push("[창문] " + wins.join(", "));
    if (opts.length) lines.push("[추가 옵션] " + opts.join(", "));
    if (vibs.length) lines.push("[바닥 방진·고출력] " + vibs.join(", "));
    if (acOpenState()){
      var acPick = checkedValue("ac");
      lines.push("[에어컨 상담] " + (acPick || "필요 · 현장 조건은 상담 때 확인"));
    }
    if (fires.length) lines.push("[방염 자재] " + fires.join(", "));   /* 대괄호 키 [방염 자재]는 admin.html apxOptKeys·memoField 가 읽는 접수 키 — 문구만 방염 아트보드로 통일 (2026-12-24) */
    lines.push("[지역] " + region);
    if (floorTxt) lines.push("[층수·엘리베이터] " + floorTxt);
    if (when) lines.push("[희망 시기] " + when);
    if (pays.length) lines.push("[결제·증빙] " + pays.join(", "));
    /* 접수 화면에 보인 금액을 함께 남긴다 — admin.html 대표 승인 패널이 사양 자동 산출과
       나란히 보여 주고, 어긋나면 바로 보이게 (2026-12-09) */
    var bpTotalEl = $("bp-total");
    var bpTotalTxt = bpTotalEl ? String(bpTotalEl.textContent || "").replace(/\s+/g, "").trim() : "";
    var bpNum = Number((bpTotalTxt.match(/[0-9,]+/) || [""])[0].replace(/,/g, ""));
    if (bpNum > 0) lines.push("[예상 견적] " + bpTotalTxt + " (부가세 포함)");
    /* 3D 사양 — admin.html·care-admin.html·care-doc.html 이 읽는 [SIM_SPEC] 과 고객에게 보낼 링크 두 줄.
       3D에서 오지 않은 직접 견적도 지금 화면 값으로 같은 JSON 을 만든다. */
    var simSpec = simSpecNow();
    if (simSpec.w && simSpec.d){
      lines.push("[SIM_SPEC] " + JSON.stringify(simSpec));
      lines.push("[설계도] " + bpLinkOf(simSpec));
      lines.push("[시뮬레이터] " + simLinkOf(simSpec));
    }
    var memo = lines.join("\n");
    if (memoText) memo += "\n\n" + memoText;
    if (memo.length > 2000) memo = memo.slice(0, 2000);
    /* 동의 기록 — 체크한 시각(UTC ISO)과 약관 버전을 메모 메타 [동의] 한 줄로 남긴다.
       admin.html·care-admin.html 이 이 줄을 읽어 접수 상세에 표시하고,
       같은 값을 서버 인자(agree_at·terms_version)로도 보낸다. 동의 문구·체크박스는 그대로 1개. */
    var agreeAt = new Date().toISOString();
    var agreeLine = "[동의] {\"agree_at\":\"" + agreeAt + "\",\"terms_version\":\"" + TERMS_VERSION + "\"}";
    if (memo.length > 2000 - agreeLine.length - 1) memo = memo.slice(0, Math.max(0, 2000 - agreeLine.length - 1));
    memo = memo ? memo + "\n" + agreeLine : agreeLine;

    var toRegion = region + " · " + area;
    if (toRegion.length > 60) toRegion = toRegion.slice(0, 60);

    var btn = $("submit");
    state.busy = true;
    btn.disabled = true;
    btn.textContent = "접수 중…";

    /* 무슨 일이 있어도 버튼·busy 잠금을 풀어 준다 */
    function finish(){
      state.busy = false;
      btn.disabled = false;
      btn.textContent = "견적 신청하기";
    }

    try {
    var photos = [];
    var chain = Promise.resolve();
    state.picked.forEach(function(p, i){
      chain = chain.then(function(){
        msg("사진 올리는 중… (" + (i+1) + "/" + state.picked.length + ")", "ok");
        return compress(p.file).then(uploadPhoto).then(function(url){ photos.push(url); });
      });
    });

    /* 접수 규약 — admin.html은 brand에서 '[신규부스]'를 뗀 나머지를 등급으로 읽고,
       서버 RPC(relocation_submit)는 booth_type 화이트리스트에서 '싱글'·'더블'만 그대로 저장하고
       나머지는 '기타'로 바꾼다. 그래서 등급은 brand 뒤에 붙이고(권위),
       booth_type은 슈퍼싱글 계열(플러스 포함)을 '싱글', 더블을 '더블'로 보낸다.
       (플러스를 '기타'로 보내면 서버에 계열 정보가 아예 사라진다 — 2026-12-09 교정) */
    var boothType = (gradeKey === "double") ? "더블" : "싱글";

    chain.then(function(){
      msg("접수 내용을 저장하는 중…", "ok");
      return rpc("relocation_submit", {p: {
        customer_name: name,
        customer_phone: phone,
        booth_type: boothType,
        brand: NEW_MARK + " " + grade.type,
        width_mm: w,
        depth_mm: d,
        height_mm: "",
        from_region: "신규설치",
        from_floor: "",
        from_elevator: "",
        to_region: toRegion,
        to_floor: floorTxt.slice(0, 40),
        to_elevator: "",
        desired_date: "",
        date_flexible: true,
        photos: photos,
        memo: memo,
        agree_at: agreeAt,
        terms_version: TERMS_VERSION
      }});
    }).then(function(res){
      if (!res || !res.ok) throw new Error((res && res.error) || "접수에 실패했습니다.");
      var no = "접수번호 " + String(res.id || "").slice(0, 8).toUpperCase();
      $("done-no").textContent = no;
      leadMark(phone);   /* 이 기기에서 같은 번호 재접수 차단 (10분) */
      $("q-form").hidden = true;
      $("intro").hidden = true;
      $("done").hidden = false;
      /* 전환 측정 — 견적 접수 완료 (측정 스크립트 오류가 접수 완료 화면을 깨지 않게 격리) */
      try {
        if (window.gtag) gtag('event', 'generate_lead', {
          method: 'quote_form',
          grade: grade.type,
          value: 1,
          currency: 'KRW'
        });
      } catch (e) {}
      try { if (window.karrotPixel) window.karrotPixel.track('SubmitApplication'); } catch (e) {}
      msg("", "");
      window.scrollTo({top: 0, behavior: "smooth"});
    }).catch(function(err){
      msg(failMsg(err), "err");
    }).then(finish, finish);
    } catch (err) {
      msg(failMsg(err), "err");
      finish();
    }
  }
  var form = $("q-form");
  if (form) form.addEventListener("submit", submitForm);

  var again = $("again");
  if (again) again.addEventListener("click", function(){
    leadForget();   /* 새로 접수하기 — 일부러 다시 쓰는 것이므로 중복 기록을 지운다 */
    form.reset();
    closeAc(true);
    state.picked.forEach(function(p){ if (p.url) URL.revokeObjectURL(p.url); });
    state.picked = [];
    renderShots();
    setRef("");
    $("custom-wrap").hidden = true;
    $("done").hidden = true;
    $("intro").hidden = false;
    form.hidden = false;
    window.scrollTo({top: 0, behavior: "smooth"});
  });

  /* ---------- #4101 공유 링크 복원 — 사양 옵션 파라미터
     (?bb= ?sl= ?lm= ?lt= ?hg= ?pj= ?fm= ?fv= ?sl2= ?sh= ?ac= ?acl=)
     '이 사양 링크 복사'가 만든 주소를 새 탭에서 열었을 때, 등급·규격(위 파서)에 이어
     마감·조명·창·유료 옵션·운송 구간까지 같은 값으로 되돌린다.
     · sim=1(3D 인수) 링크는 아래 3D 인수 파서가 맡으므로 건드리지 않는다.
     · 개인정보(성함·연락처·상세 지역·메모) 파라미터는 읽지도 쓰지도 않는다. */
  (function(){
    var q;
    try { q = new URLSearchParams(location.search); } catch (e) { return; }
    if (q.get("sim") === "1") return;
    if (!q.get("grade") && !q.get("spec")) return;
    function p(name){ return String(q.get(name) || "").trim(); }
    function radio(name, value){
      var list = document.querySelectorAll('input[name="' + name + '"]');
      for (var i = 0; i < list.length; i++){
        if (list[i].value === value){
          if (list[i].disabled) return false;
          list[i].checked = true;
          list[i].dispatchEvent(new Event("change", { bubbles: true }));
          return true;
        }
      }
      if (name === "board" && LEGACY_BOARD[value]) return radio(name, LEGACY_BOARD[value]);
      return false;
    }
    function checkValue(name, value){
      var list = document.querySelectorAll('input[name="' + name + '"]');
      for (var i = 0; i < list.length; i++){
        if (list[i].value === value){ list[i].checked = true; list[i].dispatchEvent(new Event("change", { bubbles: true })); return true; }
      }
      return false;
    }
    function checkFirst(name){
      var el = document.querySelector('input[name="' + name + '"]');
      if (!el) return false;
      el.checked = true; el.dispatchEvent(new Event("change", { bubbles: true })); return true;
    }
    var AB = { beige:"연베이지", beige_d:"진베이지", white:"화이트", gray_l:"연그레이", gray_d:"진그레이", charcoal:"진그레이", black:"블랙" };
    var SL = { oak:"내추럴 오크", walnut:"미디엄 월넛", white:"화이트", whitewash:"화이트워시", maple:"메이플", teak:"티크", ash:"애쉬 오크", dark:"다크 월넛" };
    var LIGHT = { cob:"COB 매립등 2구 (주백색 4000K)", rail:"레일등", rail_u:"레일등 ㄷ자 (문 쪽 제외 3면)", consult:"상담 후 결정" };
    var CEN = { "4000":"주백색 (4000K)", "6500":"주광색 (6500K)", consult:"상담 후 결정" };
    var HINGE = { right:"우경첩 (기본)", left:"좌경첩", consult:"현장 상담" };
    var PJ = { "in":"천장 프로젝트창 1,200×600 (시스템에어컨 연동)", in600:"천장 프로젝트창 600×600 (시스템에어컨 연동)" };
    var SHIP = { metro:"수도권", near:"근거리", mid:"중거리", far:"원거리", far2:"초원거리" };
    var AC = { near:"창문·실외기 가까운 방 (일반 벽걸이)", far:"실외기실과 먼 방 (복도 쪽 방 등)", noext:"신축 아파트 등 외벽 실외기 불가", unknown:"잘 모르겠어요 (상담 시 확인)" };

    /* #4516 — 공유 링크에 실린 02 스타일 트림(tone)과 바닥 마루(fl) 복원 */
    var toneQ = p("tone");
    if (toneQ === "slat" || toneQ === "art"){
      var tEl = document.getElementById("q-tone"); if (tEl) tEl.value = toneQ;
      /* 구 링크 호환 — 화이트리스트 검사 전에 charcoal → gray_d 로 정규화 (#408 구 별칭) */
      var tlRawQ = p("tl");
      var tlQ = (tlRawQ === "charcoal") ? "gray_d" : tlRawQ;
      if (toneQ === "art" && ["beige","beige_d","white","gray_l","gray_d","black"].indexOf(tlQ) >= 0){
        var tlEl = document.getElementById("q-tl"); if (tlEl) tlEl.value = tlQ;
      }
    }
    var flQ = p("fl");
    if (flQ === "pine" || flQ === "oak"){
      var fmEl = document.getElementById("q-flmat"); if (fmEl) fmEl.value = (flQ === "pine" ? "화이트 파인" : "멜로우 오크");
    }

    var bb = p("bb");
    if (bb) radio("board", AB[bb] || bb);
    var sl = p("sl");
    if (sl){
      var wantSl = SL[sl] || sl;
      var slats = document.querySelectorAll('input[name="slat"]');
      for (var si = 0; si < slats.length; si++){
        if (slats[si].value.replace(/^\d{3}\s*/, "") === wantSl){
          slats[si].checked = true;
          slats[si].dispatchEvent(new Event("change", { bubbles: true }));
          break;
        }
      }
    }
    /* 추천 조합과 같은 색 조합이면 조합 칩까지 그대로 — 아니면 개별 선택 그대로 둔다 */
    if (bb || sl){
      var bNow = document.querySelector('input[name="board"]:checked');
      var sNow = document.querySelector('input[name="slat"]:checked');
      if (bNow && sNow){
        var comboNames = Object.keys(COMBO);
        for (var ci = 0; ci < comboNames.length; ci++){
          var pair = COMBO[comboNames[ci]];
          if (bNow.value === pair[0] && sNow.value === pair[1]){
            var cEl = document.querySelector('input[name="combo"][value="' + comboNames[ci] + '"]');
            if (cEl){ cEl.checked = true; setRef(comboNames[ci]); }
            break;
          }
        }
      }
    }
    var lm = p("lm");
    if (lm) radio("light", LIGHT[lm] || lm);
    var lt = p("lt");
    if (lt) radio("cen", CEN[lt] || lt);
    var hg = p("hg");
    if (hg) radio("hinge", HINGE[hg] || hg);
    var pj = p("pj");
    if (pj && PJ[pj]) checkValue("opt", PJ[pj]);
    if (p("fm") === "1") checkFirst("fire");
    if (p("fv") === "1") checkFirst("vib");
    var sl2 = p("sl2");
    if (sl2 && sl2 !== "0" && sl2 !== "none") checkFirst("slat2");
    var sh = p("sh");
    if (sh) radio("region", SHIP[sh] || sh);
    var ac = p("ac");
    if (ac) radio("ac", AC[ac] || ac);
    if (p("acl") === "1") checkValue("opt", "에어컨 라인 벽체 매설");
    /* #4516 — 저층 높이(h)가 실린 공유 링크는 원형 직부등 1구로 복원 */
    var hQ = parseInt(p("h"), 10);
    if (hQ >= 1200 && hQ <= 1850){
      var hQEl = document.getElementById("q-h"); if (hQEl) hQEl.value = String(hQ);
      applyLowCeilLight();
    }
  })();

  renderShots();
})();
