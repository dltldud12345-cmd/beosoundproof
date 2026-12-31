
/* =========================================================================
   #4101 이 사양 링크 복사 (2026-12-26)
   · '지금 고른 사양'(#bsum-card) 머리와 익스프레스 상단 요약 카드(#x-summary) 옆에 버튼을 둔다.
   · 복사 내용 = 등급·규격 · 마감·조명 · 유료 옵션(금액) · 운송 구간 · 합계(부가세 포함) · 복원 링크.
   · 개인정보(성함·연락처·상세 지역·메모 등)는 링크에도 복사 문구에도 담지 않는다.
   · 링크는 quote.html 기존 파서(?grade= ?spec= ?ws= ?wsm=)와 같은 형식에, 옵션은
     ?bb= ?sl= ?lm= ?lt= ?hg= ?pj= ?fm= ?fv= ?sl2= ?sh= ?ac= ?acl= · from=share 로 싣고,
     위 옵션 복원 파서가 그대로 읽는다.
   ========================================================================= */
(function () {
  "use strict";
  var form = document.getElementById("q-form");
  if (!form) return;
  var BASE = "https://beosoundproof.com/quote.html";
  var $ = function (id) { return document.getElementById(id); };
  function val(name) {
    var e = document.querySelector('#q-form input[name="' + name + '"]:checked');
    return e ? e.value : "";
  }
  function vals(name) {
    return Array.prototype.map.call(document.querySelectorAll('#q-form input[name="' + name + '"]:checked'), function (e) { return e.value; });
  }
  function dgt(v) { return String(v || "").replace(/[^0-9]/g, ""); }
  function money(n) { return Math.round(Number(n) || 0).toLocaleString("ko-KR") + "원"; }

  var MIN = { ss: { w: 1500, d: 1800 }, ssp: { w: 2000, d: 2000 }, "double": { w: 2200, d: 2400 } };
  var MAXD = 4000;
  function curDims() {
    var g = val("grade");
    if (!g || !MIN[g]) return { w: 0, d: 0 };
    var sizeKey = val("size");
    if (!sizeKey) return { w: 0, d: 0 };
    var m = MIN[g];
    if (sizeKey === "custom") {
      var cwEl = $("cw"), cdEl = $("cd");
      var w = Number(dgt(cwEl && cwEl.value)) || 0, d = Number(dgt(cdEl && cdEl.value)) || 0;
      return { w: Math.min(MAXD, Math.max(m.w, w || m.w)), d: Math.min(MAXD, Math.max(m.d, d || m.d)) };
    }
    var mm = /^(\d+)x(\d+)$/.exec(sizeKey);
    if (!mm) return { w: 0, d: 0 };
    return { w: Math.min(MAXD, Math.max(m.w, parseInt(mm[1], 10))), d: Math.min(MAXD, Math.max(m.d, parseInt(mm[2], 10))) };
  }
  function gradeName() {
    var e = document.querySelector('#q-form input[name="grade"]:checked');
    var b = e && e.closest("label") ? e.closest("label").querySelector("b") : null;
    return b ? b.textContent.trim() : (e ? e.value : "");
  }
  var LIGHT_KEY = { "COB 매립등 2구 (주백색 4000K)": "cob", "레일등": "rail", "레일등 ㄷ자 (문 쪽 제외 3면)": "rail_u", "상담 후 결정": "consult" };
  var CEN_KEY = { "주백색 (4000K)": "4000", "주광색 (6500K)": "6500", "상담 후 결정": "consult" };
  var HINGE_KEY = { "좌경첩": "left", "우경첩 (기본)": "right", "현장 상담": "consult" };
  var WIN_KEY = { "벽면 시창 (600×800)": "600x800", "벽면 시창 (800×800)": "800x800", "벽면 시창 (1,200×800)": "1200x800", "이중창 (1,200×800)": "double1200", "캐스먼트창 (600×600)": "casement" };
  var SHIP_KEY = { "수도권": "metro", "근거리": "near", "중거리": "mid", "원거리": "far", "초원거리": "far2" };
  var AC_KEY = { "창문·실외기 가까운 방 (일반 벽걸이)": "near", "실외기실과 먼 방 (복도 쪽 방 등)": "far", "신축 아파트 등 외벽 실외기 불가": "noext", "잘 모르겠어요 (상담 시 확인)": "unknown" };
  var PJ_IN = "천장 프로젝트창 1,200×600 (시스템에어컨 연동)";
  var PJ_6 = "천장 프로젝트창 600×600 (시스템에어컨 연동)";
  var AC_LINE = "에어컨 라인 벽체 매설";

  function buildLink() {
    var p = new URLSearchParams();
    var g = val("grade"), dm = curDims();
    if (g) p.set("grade", g);
    if (dm.w && dm.d) p.set("spec", dm.w + "x" + dm.d);
    var board = val("board"); if (board) p.set("bb", board);
    var slat = val("slat"); if (slat) p.set("sl", String(slat).replace(/^\d{3}\s*/, ""));
    /* #4516 — 02 스타일 트림·바닥 마루도 링크에 실어 복원 시 금액·요약이 같게 */
    var trimNow = ((document.getElementById("q-tone") || {}).value || "");
    if (trimNow === "slat" || trimNow === "art"){
      p.set("tone", trimNow);
      var tlNow = ((document.getElementById("q-tl") || {}).value || "");
      if (trimNow === "art" && tlNow) p.set("tl", tlNow);
    }
    /* 기본 마루(멜로우 오크)는 싣지 않고, 3D에서 바꾼 화이트 파인만 fl=pine 으로 싣는다 */
    var matNow = ((document.getElementById("q-flmat") || {}).value || "");
    if (matNow === "화이트 파인") p.set("fl", "pine");
    var light = val("light"); if (light && LIGHT_KEY[light]) p.set("lm", LIGHT_KEY[light]);
    /* 저층 원형 직부등 1구 — lm 대신 높이(h)로 복원 */
    var lowHNow = ((document.getElementById("q-h") || {}).value || "");
    if (light === "원형 직부등 1구" && lowHNow) p.set("h", lowHNow);
    var cen = val("cen"); if (cen && CEN_KEY[cen]) p.set("lt", CEN_KEY[cen]);
    var hinge = val("hinge"); if (hinge && HINGE_KEY[hinge]) p.set("hg", HINGE_KEY[hinge]);
    var win = val("win"); if (win && WIN_KEY[win]) p.set("ws", WIN_KEY[win]);
    var opts = vals("opt");
    if (opts.indexOf(PJ_IN) >= 0) p.set("pj", "in");
    else if (opts.indexOf(PJ_6) >= 0) p.set("pj", "in600");
    if (vals("fire").length) p.set("fm", "1");
    if (vals("vib").length) p.set("fv", "1");
    if (vals("slat2").length) p.set("sl2", "1");
    var reg = val("region"); if (reg && SHIP_KEY[reg]) p.set("sh", SHIP_KEY[reg]);
    var ac = val("ac"); if (ac && AC_KEY[ac]) p.set("ac", AC_KEY[ac]);
    if (opts.indexOf(AC_LINE) >= 0) p.set("acl", "1");
    p.set("from", "share");
    return BASE + "?" + p.toString();
  }

  function paidOpts() {
    return (typeof window.BEOQ_PAID_OPTS === "function") ? window.BEOQ_PAID_OPTS() : [];
  }
  function styleLine() {
    var bits = [];
    var board = val("board"), slat = val("slat"), combo = val("combo");
    if (combo && combo !== "직접 고르기") bits.push(combo);
    else {
      if (board) bits.push("아트보드 " + board);
      if (slat) bits.push("라인타공 " + String(slat).replace(/^\d{3}\s*/, ""));
    }
    var trimNow = ((document.getElementById("q-tone") || {}).value || "");
    if (trimNow === "slat") bits.push("시그니처 트림");
    else if (trimNow === "art") bits.push("투톤 아트보드");
    var matNow = ((document.getElementById("q-flmat") || {}).value || "");
    if (matNow) bits.push("마루 " + matNow);
    var light = val("light"); if (light) bits.push("조명 " + light);
    var cen = val("cen"); if (cen) bits.push((light === "원형 직부등 1구" ? "색온도 " : "중앙등 ") + String(cen).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim());
    return bits.join(" · ");
  }
  function shipLine() {
    var reg = val("region");
    if (!reg) return "";
    var add = 0;
    try {
      (window.BEO_REGIONS && window.BEO_REGIONS.SHIP || []).forEach(function (s) { if (s.l === reg) add = s.add || 0; });
    } catch (e) {}
    return "운송: " + reg + (add ? " +" + money(add) : " (포함)");
  }
  function buildText(dm, total) {
    var lines = [];
    lines.push("베오방음 · 지금 고른 사양");
    lines.push("· 등급·규격: " + gradeName() + " · " + dm.w.toLocaleString("ko-KR") + " × " + dm.d.toLocaleString("ko-KR") + " mm");
    var st = styleLine(); if (st) lines.push("· 마감·조명: " + st);
    var paid = paidOpts();
    if (paid.length) {
      lines.push("· 유료 옵션: " + paid.map(function (o) {
        var tail = o.label.indexOf("천장 프로젝트창") === 0 ? " (시스템에어컨 연동)" : "";
        return o.label + " +" + money(o.amount) + tail;
      }).join(" · "));
    } else {
      lines.push("· 유료 옵션: 없음 (기본 포함 7가지 그대로)");
    }
    var sh = shipLine(); if (sh) lines.push("· " + sh);
    var consult = [];
    if (val("ac")) consult.push("에어컨 상담");
    if (vals("opt").indexOf(AC_LINE) >= 0) consult.push("에어컨 라인 벽체 매설");
    if (consult.length) lines.push("· 별도 협의: " + consult.join(" · "));
    lines.push("· 기본 정가 합계(부가세 포함): " + total);
    lines.push("복원 링크: " + buildLink());
    return lines.join("\n");
  }

  /* ---------- 피드백: 성공 토스트 · 실패 시 선택 가능한 읽기 전용 안내 모달 ---------- */
  var toastEl = null, toastT = 0;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.id = "qshare-toast";
      toastEl.setAttribute("role", "status");
      toastEl.setAttribute("aria-live", "polite");
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.hidden = false;
    toastEl.classList.add("is-on");
    clearTimeout(toastT);
    toastT = setTimeout(function () {
      toastEl.classList.remove("is-on");
      setTimeout(function () { if (!toastEl.classList.contains("is-on")) toastEl.hidden = true; }, 220);
    }, 3200);
  }
  var modal = null;
  function closeModal() { if (modal) modal.hidden = true; }
  function openFallback(text) {
    if (!modal) {
      modal = document.createElement("div");
      modal.className = "qshare-modal";
      modal.id = "qshare-modal";
      modal.hidden = true;
      modal.innerHTML =
        '<div class="qshare-box" role="dialog" aria-modal="true" aria-labelledby="qshare-mt">' +
          '<h2 id="qshare-mt">복사가 막혔어요 — 아래 글을 길게 눌러 복사해 주세요</h2>' +
          '<p>브라우저가 클립보드 복사를 막았습니다. 아래 칸의 내용을 길게 눌러 전체 선택한 뒤 복사해 주세요. 개인정보는 들어 있지 않습니다.</p>' +
          '<textarea id="qshare-fallback" readonly aria-label="복사할 사양 요약과 링크"></textarea>' +
          '<button type="button" class="qshare-close" id="qshare-close">닫기</button>' +
        '</div>';
      document.body.appendChild(modal);
      modal.addEventListener("click", function (e) { if (e.target === modal) closeModal(); });
      modal.querySelector("#qshare-close").addEventListener("click", closeModal);
      document.addEventListener("keydown", function (e) { if (e.key === "Escape" && modal && !modal.hidden) closeModal(); });
    }
    var ta = modal.querySelector("#qshare-fallback");
    ta.value = text;
    modal.hidden = false;
    try { ta.focus(); ta.select(); ta.setSelectionRange(0, ta.value.length); } catch (e) {}
  }
  function legacyCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, text.length);
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) { return false; }
  }
  function markDone(btn) {
    if (!btn) return;
    var orig = btn.getAttribute("data-orig-label") || btn.textContent;
    btn.setAttribute("data-orig-label", orig);
    btn.textContent = "복사했어요 ✓";
    btn.classList.add("is-done");
    clearTimeout(btn._shareT);
    btn._shareT = setTimeout(function () {
      btn.textContent = orig;
      btn.classList.remove("is-done");
    }, 1800);
  }
  function doCopy(btn, placement) {
    var dm = curDims();
    var totalEl = $("bp-total");
    var total = totalEl ? String(totalEl.textContent || "").replace(/\s+/g, " ").trim() : "";
    if (!dm.w || !dm.d || !total || total === "—") { toast("등급과 규격을 먼저 골라 주세요"); return; }
    var text = buildText(dm, total);
    function done(ok) {
      try { if (window.gtag) window.gtag("event", "quote_share_copy", { placement: placement, result: ok ? "ok" : "fail" }); } catch (e) {}
      if (ok) { toast("복사했어요 — 카톡·문자에 붙여넣으면 같은 사양으로 열립니다"); markDone(btn); }
      else openFallback(text);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(legacyCopy(text)); });
    } else {
      done(legacyCopy(text));
    }
  }
  function bind(btn, placement) {
    if (!btn) return;
    btn.addEventListener("click", function () { doCopy(btn, placement); });
  }
  bind($("xsum-copy"), "express");
  bind($("bsum-copy"), "summary");
})();
