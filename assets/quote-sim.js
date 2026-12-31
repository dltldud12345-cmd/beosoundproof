
/* ==========================================================================
   3D 시뮬레이터 → 상담 신청서 인수
   configurator.html 이 넘긴 쿼리(sim=1)를 읽어 규격·마감·조명·창·옵션을
   그대로 골라 두고, 한 줄 요약과 함께 돌아갈 링크를 보여 줍니다.
   사용자가 고른 값을 덮어쓰지 않습니다 — 쿼리가 있을 때만, 빈 칸만 채웁니다.
   ========================================================================== */
(function () {
  "use strict";
  var q = new URLSearchParams(location.search);
  if (q.get("sim") !== "1") return;

  /* #4516 — 3D에서 넘어온 02 스타일 트림·마감 마루·저층 높이를 숨김 칸에 먼저 심는다.
     아래 pickRadio 가 change 를 띄우면 정가·요약이 이 값을 읽은 채 바로 다시 계산된다. */
  var toneIn = q.get("tone") || "";
  if (toneIn === "slat" || toneIn === "art") {
    var toneEl = document.getElementById("q-tone"); if (toneEl) toneEl.value = toneIn;
    if (toneIn === "art") {
      /* 구 링크 호환 — 화이트리스트 검사 전에 charcoal → gray_d 로 정규화 (#408 구 별칭) */
      var tlRawIn = q.get("tl") || "";
      var tlIn = (tlRawIn === "charcoal") ? "gray_d" : tlRawIn;
      if (["beige","beige_d","white","gray_l","gray_d","black"].indexOf(tlIn) >= 0) {
        var tlEl = document.getElementById("q-tl"); if (tlEl) tlEl.value = tlIn;
      }
    }
  }
  var flIn = String(q.get("fl") || "");
  var flKey = /화이트\s*파인/.test(flIn) ? "pine" : (/오크/.test(flIn) ? "oak" : "");
  if (flKey) { var flEl = document.getElementById("q-flmat"); if (flEl) flEl.value = (flKey === "pine" ? "화이트 파인" : "멜로우 오크"); }
  var hRaw = parseInt(q.get("h"), 10), lowH = 0;
  if (hRaw >= 1200 && hRaw <= 3000) {
    var h10 = Math.round(hRaw / 10) * 10;
    if (Math.abs(h10 - 2280) >= 10 && h10 <= 1850) lowH = h10;
  }
  if (lowH) {
    var hEl = document.getElementById("q-h"); if (hEl) hEl.value = String(lowH);
    var slimIn = document.querySelector('input[name="light"][value="원형 직부등 1구"]');
    if (slimIn) { slimIn.disabled = false; slimIn.checked = true; var slimLb = slimIn.closest("label"); if (slimLb) slimLb.hidden = false; }
  }

  function pickRadio(name, val) {
    if (!val) return false;
    var list = document.querySelectorAll('input[name="' + name + '"]');
    for (var i = 0; i < list.length; i++) {
      if (list[i].value === val) {
        list[i].checked = true;
        list[i].dispatchEvent(new Event("change", { bubbles: true }));
        return true;
      }
    }
    return false;
  }
  function setChk(name, val) {
    var list = document.querySelectorAll('input[name="' + name + '"]');
    for (var i = 0; i < list.length; i++) {
      if (list[i].value === val) {
        list[i].checked = true;
        list[i].dispatchEvent(new Event("change", { bubbles: true }));
        return true;
      }
    }
    return false;
  }

  /* 등급(gr)과 규격(w·d)은 따로 넘어온다 — 각자 그 칸만 고른다.
     3D '커스텀' 진입은 등급을 보내지 않는데, 3D 화면도 그때 슈퍼싱글 기준으로 계산하므로
     신청서도 같은 등급을 골라 두어야 금액이 어긋나지 않는다. */
  var GQ = { single: "ss", plus: "ssp", double: "double", ss: "ss", ssp: "ssp", db: "double" };
  var gr = GQ[q.get("gr") || ""] || "ss";
  pickRadio("grade", gr);

  var w = parseInt(q.get("w"), 10), d = parseInt(q.get("d"), 10);
  if (w && d) {
    var key = (w === 1500 && d === 1800) ? "1500x1800"
      : (w === 2000 && d === 2000) ? "2000x2000"
      : (w === 2200 && d === 2400) ? "2200x2400"
      : "custom";
    pickRadio("size", key);
    if (key === "custom") {
      /* #3655: '직접 입력' 전환 핸들러가 최소 규격으로 채우기 전에 3D에서 넘어온 값이 이깁니다 */
      var cw = document.getElementById("cw"), cd = document.getElementById("cd");
      if (cw) cw.value = w;
      if (cd) cd.value = d;
      if (cw) cw.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }

  pickRadio("hinge", q.get("hg") === "left" ? "좌경첩" : "우경첩 (기본)");

  /* #4559 — LEGACY_BOARD 는 앞 스크립트 IIFE 안에만 있어 여기서는 ReferenceError 를 내고
     바로 아래 lm·lt·pj 적용까지 통째로 멈췄다. 같은 구→신 아트보드 매핑을 이 블록 안에 둔다. */
  var LEGACY_BOARD_Q = { "\uB77C\uC774\uD2B8\uADF8\uB808\uC774":"연그레이", "\uCC28\uCF5C":"진그레이" };
  var bb = q.get("bb"), sl = q.get("sl");
  if (bb) pickRadio("board", LEGACY_BOARD_Q[bb] || bb);
  if (sl) {
    var slatInputs = document.querySelectorAll('input[name="slat"]');
    for (var i = 0; i < slatInputs.length; i++) {
      var nm = slatInputs[i].value.replace(/^\d{3}\s*/, "");
      if (nm === sl) {
        slatInputs[i].checked = true;
        slatInputs[i].dispatchEvent(new Event("change", { bubbles: true }));
        break;
      }
    }
  }

  var lm = q.get("lm");
  var LM = { rail_u: "레일등 ㄷ자 (문 쪽 제외 3면)", rail: "레일등", center: "중앙등만 (요청 시)", cob: "COB 매립등 2구 (주백색 4000K)" };
  if (!lowH && lm) pickRadio("light", LM[lm] || LM.cob);   /* 저층은 slim1 고정 — lm 이 와도 COB 를 고르지 않는다 */
  pickRadio("cen", q.get("lt") === "6500" ? "주광색 (6500K)" : "주백색 (4000K)");

  var WIN = {
    "600x800": "벽면 시창 (600×800)",
    "800x800": "벽면 시창 (800×800)",
    "1200x800": "벽면 시창 (1,200×800)",
    "double1200": "이중창 (1,200×800)",
    "casement": "캐스먼트창 (600×600)"
  };
  var ws = q.get("ws");
  var wsm = q.get("wsm") || "";
  /* 시창은 한 면에 하나만 (#4063-2) — 첫 창은 ws(3D 링크와 호환), 예전 링크가 wsm=a,b 로 여러 창을 보내도 첫 창만 선택한다 */
  var wkeys = (ws ? [ws] : []).concat(wsm ? wsm.split(",") : []);
  var simWinApplied = false;
  wkeys.forEach(function(k){ if (!simWinApplied && WIN[k]) simWinApplied = setChk("win", WIN[k]); });
  var pj = q.get("pj");
  if (pj === "in600") setChk("opt", "천장 프로젝트창 600×600 (시스템에어컨 연동)");
  else if (pj === "in") setChk("opt", "천장 프로젝트창 1,200×600 (시스템에어컨 연동)");

  /* 방염·바닥 방진·라인타공 추가 1면 — 3D에서 켠 옵션은 금액까지 같은 값으로 넘어옵니다 */
  var fm = q.get("fm") === "1";
  if (fm) setChk("fire", "적용");
  var fv = q.get("fv") === "1" || q.get("iso") === "1";   /* fv=3D 베타 · iso=라이브 3D */
  if (fv) setChk("vib", "바닥 방진·고출력 옵션 (더블 전용 · 2,400 이하 +45만 / 초과 +60만)");
  var sl2Wall = q.get("sl2") || "";
  if (sl2Wall) setChk("slat2", "라인타공 추가 1면");

  /* 운송 — 3D는 구간 키(metro·near·mid·far·far2)로 넘깁니다. 키가 없으면 3D 기본값(수도권)
     이므로 3D 화면의 금액과 같은 기준(운송 0원)으로 맞춰 둡니다. */
  var SHIPNAME = { metro: "수도권", near: "근거리", mid: "중거리", far: "원거리", far2: "초원거리" };
  var shKey = q.get("sh") || "metro";
  var shName = SHIPNAME[shKey] || "수도권";
  pickRadio("region", shName);

  /* 3D에서 온 값 중 상담 폼에 칸이 없는 것(문 위치·시창 벽·라인타공 벽·마루·몰딩·운송)은
     접수 메모 [SIM_SPEC] 에 함께 남도록 견적서 수집기(window.BEOQ_SIM)로 넘긴다. */
  window.BEOQ_SIM = {
    w: w || 0, d: d || 0,
    model: gr === "ssp" ? "ssp" : (gr === "double" ? "db" : "ss"),
    door: q.get("da") || "",
    hg: q.get("hg") || "",
    sp: q.get("lf") || "",
    wp: q.get("wn") || "",
    fl: (function(){ var t = String(q.get("fl") || ""); if (/화이트\s*파인/.test(t)) return "pine"; if (/오크/.test(t)) return "oak"; return ""; })(),
    mo: q.get("mo") || "",
    sl2: sl2Wall,
    sh: shKey,
    sv: q.get("sv") || ""
  };

  /* 한 줄 요약 — 지금 화면에서 고른 값 기준(옵션을 바꾸면 같이 바뀐다) */
  var form = document.getElementById("q-form");
  var memoEl = document.getElementById("memo");
  var autoMemo = "";
  var SIM_KEYS = ["sim","w","d","gr","da","hg","lf","lm","ws","wsm","wc","wn","pj","bb","sl","fl","lt","sh","mo","sl2","fm","fv","d2","tone","tl","h"];

  /* 자동 메모 한 줄 — 고객이 직접 쓴 문장은 남기고 자동 줄만 지금 선택에 맞춰 바꾼다 */
  var syncAutoMemo = function(){
    if (!memoEl || !window.BEOQ_SIM_MEMO) return;
    var next = window.BEOQ_SIM_MEMO();
    if (!next) return;
    var cur = memoEl.value;
    if (!autoMemo){
      if (!cur.trim()) { memoEl.value = next; autoMemo = next; }
      return;
    }
    if (cur === autoMemo){ memoEl.value = next; autoMemo = next; return; }
    if (cur.indexOf(autoMemo) === 0){ memoEl.value = next + cur.slice(autoMemo.length); autoMemo = next; }
  };
  /* 주소창의 sim 파라미터도 지금 선택으로 맞춰 둔다 — 뒤로가기·새로고침에서 옛 값이 되살아나지 않게 */
  var syncSimQuery = function(){
    try {
      if (!window.BEOQ_SIM_QUERY) return;
      var qs = window.BEOQ_SIM_QUERY();
      if (!qs) return;
      var p = new URLSearchParams(location.search);
      var keep = new URLSearchParams();
      p.forEach(function(v, k){ if (SIM_KEYS.indexOf(k) < 0 && !keep.has(k)) keep.append(k, v); });
      new URLSearchParams(qs).forEach(function(v, k){ keep.set(k, v); });
      var next = location.pathname + "?" + keep.toString() + location.hash;
      if (next !== location.pathname + location.search + location.hash) history.replaceState(history.state, "", next);
    } catch (e) {}
  };
  /* 실속 추천처럼 값을 프로그램으로 채우는 경로에서도 주소창을 바로 맞추도록 내보낸다 (#3825) */
  window.BEOQ_SYNC_QUERY = syncSimQuery;

  if (form) {
    /* 홈 3등급 비교표(#3921)에서 넘어온 경우에만 배너 제목을 바꾼다 — 3D 시뮬레이터 진입은 그대로 */
    var fromHomeCompare = q.get("from") === "home_compare";
    var note = document.createElement("div");
    note.className = "simnote";
    note.innerHTML = '<b>' + (fromHomeCompare ? '홈 3등급 비교표에서 선택한 사양입니다' : '3D 시뮬레이터에서 넘어온 사양입니다') + '</b>' +
      '<span></span>' +
      '<em>문 위치·시창 위치·라인타공 위치·바닥·몰딩은 3D에서 바꿀 수 있습니다. 여기서 바꾼 값은 3D 복귀와 접수 메모에도 그대로 반영됩니다.</em>' +
      '<a href="#">3D에서 다시 보기</a>';
    note.style.cssText = "display:grid;gap:4px;margin:0 0 12px;padding:13px 15px;border-radius:14px;" +
      "background:#F4F0E7;border:1px solid #E5DFD4;font-size:12px;line-height:1.5;color:#4F585F";
    note.querySelector("b").style.cssText = "font-size:13px;font-weight:800;color:#14171A;letter-spacing:-.02em";
    note.querySelector("span").style.cssText = "font-weight:700;color:#2E353B";
    note.querySelector("em").style.cssText = "font-style:normal;font-weight:600;color:#6B6F72";
    note.querySelector("a").style.cssText = "justify-self:start;margin-top:2px;font-size:11.5px;font-weight:800;color:#1F7A69;text-decoration:underline";
    form.insertBefore(note, form.firstChild);

    var paintSimNote = function(){
      var bits = window.BEOQ_SIM_BITS ? window.BEOQ_SIM_BITS() : [];
      note.querySelector("span").textContent = bits.filter(Boolean).join(" · ");
      var a = note.querySelector("a");
      if (a && window.BEOQ_SIM_URL) a.href = window.BEOQ_SIM_URL();
      syncAutoMemo();
      syncSimQuery();
    };
    paintSimNote();
    form.addEventListener("change", paintSimNote);
    form.addEventListener("input", function(e){
      var t = e.target;
      if (t && (t.id === "cw" || t.id === "cd")) paintSimNote();
    });
    /* 뒤로가기(bfcache)로 돌아왔을 때도 배너·메모가 지금 값을 가리키게 */
    window.addEventListener("pageshow", function(){ paintSimNote(); });
  }
})();
