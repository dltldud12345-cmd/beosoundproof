
/* =========================================================================
   직접 진입 간편 4항목 + 상세 사양 아코디언 (2026-12-25 PR-5)
   · 익스프레스(sim=1 · spec · grade)가 아닌 직접 진입에만 적용한다.
   · 기존 8단계 입력·정가 계산·제출(submitForm)·payload 는 그대로 두고
     자리만 "상세 사양 더 보기" 아코디언 안으로 옮긴다.
   ========================================================================= */
(function () {
  "use strict";
  var q;
  try { q = new URLSearchParams(location.search); } catch (e) { return; }
  if (q.get("sim") === "1" || q.get("spec") || q.get("grade")) return;   /* 익스프레스가 맡는다 */

  var root = document.documentElement;
  root.classList.add("is-quick");
  var form = document.getElementById("q-form");
  if (!form) return;
  var $ = function (id) { return document.getElementById(id); };
  function mv(el, to) { if (el && to && el.parentNode !== to) to.appendChild(el); }
  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  /* ---------- 1) 인트로 압축 ---------- */
  var intro = $("intro");
  if (intro) {
    var eb = intro.querySelector(".eyebrow"); if (eb) eb.textContent = "Quote · 30 sec";
    var h1 = intro.querySelector("h1"); if (h1) h1.innerHTML = "새 방음부스 견적,<br>4개만 채우면 접수됩니다";
    var lead = intro.querySelector(".lead");
    if (lead) lead.textContent = "성함·연락처·설치 지역·부스 용도만 알려 주시면 접수됩니다. 규격·마감·옵션은 상세 사양에서 고르시거나 상담 때 함께 정합니다.";

    /* 2027-01-01 — 12초 CF·숏폼 유입(?from=yt) 첫 문장. 다른 유입은 위 기본 문구 그대로.
       quote.html 하단 인라인 스크립트가 DOMContentLoaded 때 lead 를 기본 문구로 다시 쓰므로
       같은 이벤트에서 인라인 다음 순서로 한 번 더 덮어쓴다. */
    if (String(q.get("from") || "").toLowerCase() === "yt") {
      var applyYtIntro = function () {
        if (h1) h1.innerHTML = "영상에서 보신 그 부스,<br>내 방 견적은 30초";
        if (lead) lead.textContent = "부스 용도·설치 지역·성함·연락처만 알려 주시면 접수됩니다. 영상에서 보신 우드 톤 라인타공도 상담 때 함께 정합니다.";
      };
      applyYtIntro();
      /* defer 실행 시 readyState 는 'interactive' — DOMContentLoaded 는 아직 안 터졌다(인라인 리스너가 먼저 등록됨) */
      if (document.readyState !== "complete") document.addEventListener("DOMContentLoaded", applyYtIntro);
    }
  }

  /* ---------- 2) 간편 4항목 카드 ---------- */
  var qcard = el("section", "qcard",
    '<div class="qk-top">' +
      '<span class="qk-badge">간편 접수</span>' +
      '<p class="qk-t" id="qk-title">4개만 채우면 끝 · 30초</p>' +
      '<span class="qk-legend"><i aria-hidden="true">*</i> 필수</span>' +
    '</div>' +
    '<div class="qk-2up" id="qk-who"></div>' +
    '<span class="qk-lb">설치 지역 <span class="req">*</span></span>' +
    '<div class="qk-2up" id="qk-region"></div>' +
    '<div id="qk-region-extra"></div>' +
    '<div class="qk-uses" id="qk-uses">' +
      '<span class="qk-lb">부스 용도 <span class="req">*</span></span>' +
      '<div class="qk-use-row" role="group" aria-label="부스 용도">' +
        '<button type="button" class="qk-use" data-use="ss" aria-pressed="false"><b>보컬·방송</b><i>통화·더빙·성악·기타</i></button>' +
        '<button type="button" class="qk-use" data-use="ssp" aria-pressed="false"><b>피아노·현악</b><i>피아노·현악기·목관</i></button>' +
        '<button type="button" class="qk-use" data-use="double" aria-pressed="false"><b>관악·심야</b><i>큰 금관·심야·그랜드</i></button>' +
      '</div>' +
      '<p class="qk-msg" id="qk-msg">용도를 고르면 등급·규격이 자동으로 잡힙니다 · 상담에서 확정</p>' +
      '<button type="button" class="qk-rec-apply" id="qk-rec-apply" hidden>추천 사양으로 맞추기</button>' +
    '</div>' +
    '<div id="qk-slot"></div>');
  qcard.id = "q-quick";
  qcard.setAttribute("aria-labelledby", "qk-title");
  form.insertBefore(qcard, form.firstChild);

  mv($("name") && $("name").closest(".field"), $("qk-who"));
  mv($("phone") && $("phone").closest(".field"), $("qk-who"));

  /* 설치 지역 — 검색칸(rq)은 테두리만 벗기고 상세 지역과 나란히 둔다 */
  var rqInput = $("region-q");
  if (rqInput) rqInput.placeholder = "시·군·구 검색";
  var areaInput = $("area");
  if (areaInput) areaInput.placeholder = "예: 덕양구 화정동";
  mv($("rq"), $("qk-region"));
  mv($("area") && $("area").closest(".field"), $("qk-region"));
  mv($("region-q-msg"), $("qk-region-extra"));
  mv($("region-chips"), $("qk-region-extra"));

  var slot = $("qk-slot");
  /* 2027-01-02 — 핵심 4항목(용도·지역·성함·연락처)만 남기고 선택 항목 ‘희망 설치 시기’는 상세 아코디언으로 내린다 */
  mv($("agree") && $("agree").closest(".agree"), slot);
  mv(document.querySelector("#sec-contact details.privacy"), slot);
  var subHint = $("msg") ? $("msg").nextElementSibling : null;
  mv($("submit"), slot);
  mv($("msg"), slot);
  if (subHint && subHint.classList && subHint.classList.contains("hint")) mv(subHint, slot);
  slot.appendChild(el("p", "qk-note",
    '규격·마감·옵션은 아직 몰라도 됩니다. 아래 <b class="nw">상세 사양 더 보기</b>에서 고르시면 기본 정가가 바로 계산됩니다.'));

  /* ---------- 3) 상세 사양 아코디언 ---------- */
  var qmore = el("details", "qmore",
    '<summary>' +
      '<span class="qdt-ic" aria-hidden="true"></span>' +
      '<span class="qdt-t"><b>상세 사양 더 보기 (선택)</b><em>규격 · 스타일 · 옵션 · 결제·증빙 · 사진 · <span class="nw">추가 메모 · 금액 내역</span></em></span>' +
      '<span class="qdt-chev" aria-hidden="true">▾</span>' +
    '</summary>' +
    '<div class="qmore-body" id="q-more-body"></div>');
  qmore.id = "q-more";
  form.insertBefore(qmore, qcard.nextSibling);
  var mbody = $("q-more-body");

  /* 기본 포함 안내 → 등급 → 규격 → 정가 미리보기 → 스타일 → 옵션 → 결제·증빙 → 사진 → 층수·메모 → 최종 정가 */
  var noticeCard = form.querySelector("section.card .notice");
  if (noticeCard) mv(noticeCard.closest("section.card"), mbody);
  mv($("sec-grade"), mbody);
  mv($("sec-size"), mbody);
  mv($("bp-card"), mbody);
  mv($("sec-style"), mbody);
  mv($("sec-opt"), mbody);
  mv($("sec-pay"), mbody);
  mv($("sec-photo"), mbody);

  var extra = el("section", "qmore-extra",
    '<div class="step-h"><span class="n">5</span><b>층수 · 희망 시기 · 추가 메모</b><span class="opt">선택</span></div>');
  mv($("floor") && $("floor").closest(".field"), extra);
  mv($("when") && $("when").closest(".field"), extra);
  mv($("memo") && $("memo").closest(".field"), extra);
  mbody.appendChild(extra);
  mv(document.querySelector("#sec-region .notice"), mbody);
  mv($("bsum-card"), mbody);
  mv($("bp-card-bottom"), mbody);

  var moreSubmit = el("button", "submit", "상세 사양 포함해 견적 신청하기");
  moreSubmit.type = "submit";
  moreSubmit.id = "submit-more";
  mbody.appendChild(moreSubmit);

  /* ---------- 4) 부스 용도 → 등급·실속 규격 (실속 추천 버튼과 같은 로직) ----------
     #4228: 용도는 고객이 고른 그대로 유지한다. 등급·규격을 따로 바꿔도 용도 선택을
     등급에 맞춰 옮기지 않고, 추천과 달라지면 아래 한 줄 안내만 바꿔 준다. */
  var AUTO = { grade: false, size: false };
  var usePick = "";   /* 고객이 고른 용도(data-use) — 등급 변경과 무관하게 유지 */
  var useKept = false;   /* #4234: 직접 잡은 사양을 지키며 용도만 바꾼 상태 */
  var useRow = document.querySelector(".qk-use-row");
  var useMsg = $("qk-msg");
  var recBtn = $("qk-rec-apply");
  var USE_TXT = {
    ss: "슈퍼싱글 · 2,000 × 2,000",
    ssp: "슈퍼싱글 플러스 · 2,000 × 2,400",
    double: "더블 · 2,400 × 3,000"
  };
  var USE_NAME = { ss: "보컬·방송", ssp: "피아노·현악", double: "관악·심야" };
  var USE_SPEC = { ss: { w: 2000, d: 2000 }, ssp: { w: 2000, d: 2400 }, double: { w: 2400, d: 3000 } };
  var USE_BASE = useMsg ? useMsg.textContent : "";
  function gradeNow() {
    var hit = document.querySelector('#q-form input[name="grade"]:checked');
    return hit ? hit.value : "";
  }
  function gradeLabel(g) {
    var hit = document.querySelector('#q-form input[name="grade"][value="' + g + '"]');
    var b = hit && hit.closest("label") ? hit.closest("label").querySelector("b") : null;
    return b ? String(b.textContent || "").trim() : g;
  }
  function sizeNow() {
    var hit = document.querySelector('#q-form input[name="size"]:checked');
    if (!hit) return null;
    if (hit.value === "custom") {
      var cwEl = $("cw"), cdEl = $("cd");
      var w = Number(String(cwEl && cwEl.value || "").replace(/[^0-9]/g, ""));
      var d = Number(String(cdEl && cdEl.value || "").replace(/[^0-9]/g, ""));
      if (!w || !d) return null;
      /* 입력값이 등급 최소보다 짧으면 화면 금액과 같은 기준(렌더된 규격)으로 보여 준다 */
      var sub = String((document.getElementById("bp2-sub") || {}).textContent || "");
      var fm = /규격\s*([\d,]+)\s*×\s*([\d,]+)\s*\(최소/.exec(sub);
      if (fm) return { w: Number(fm[1].replace(/,/g, "")), d: Number(fm[2].replace(/,/g, "")) };
      return { w: w, d: d };
    }
    var mm = /^(\d+)x(\d+)$/.exec(hit.value);
    return mm ? { w: Number(mm[1]), d: Number(mm[2]) } : null;
  }
  function numTx(n) { return Number(n).toLocaleString("ko-KR"); }
  function sizePicked() {
    var hit = document.querySelector('#q-form input[name="size"]:checked');
    return hit ? hit.value : "";
  }
  /* #4234: 등급·규격이 이미 잡혀 있으면(직접 선택·뒤로가기 복원 등) 용도 클릭으로 덮어쓰지 않는다 */
  function hasSpec() { return !!gradeNow() || !!sizePicked(); }
  function useMatchesRec() {
    if (!usePick) return false;
    var g = gradeNow(), dim = sizeNow(), spec = USE_SPEC[usePick];
    return g === usePick && !!dim && dim.w === spec.w && dim.d === spec.d;
  }
  /* 지금 용도·등급·규격이 맞는지 한 줄로 — 용도는 바꾸지 않고 안내만 한다 */
  function useLine() {
    if (!usePick) return USE_BASE;
    var g = gradeNow(), dim = sizeNow(), spec = USE_SPEC[usePick];
    if (useMatchesRec()) return USE_TXT[usePick] + "으로 잡았습니다 · 상담에서 확정";
    if (!g) return "용도 " + USE_NAME[usePick] + " 선택 · " + USE_TXT[usePick] + " 추천 · 상담에서 확정";
    var cur = gradeLabel(g) + (dim ? " " + numTx(dim.w) + " × " + numTx(dim.d) : "");
    /* #4234: 사양은 그대로 두고 용도만 바꾼 직후의 안내 */
    if (useKept) return "용도는 " + USE_NAME[usePick] + "으로 바꿨습니다 · 지금 사양 " + cur + "은 그대로 유지됩니다 (추천: " + USE_TXT[usePick] + ") · 상담에서 확정";
    return "용도는 " + USE_NAME[usePick] + " 그대로 유지됩니다 · 지금 사양 " + cur + " (용도 추천: " + USE_TXT[usePick] + ") · 상담에서 확정";
  }
  function paintUse() {
    if (!useRow) return;
    Array.prototype.forEach.call(useRow.querySelectorAll("[data-use]"), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-use") === usePick ? "true" : "false");
    });
    if (typeof window.BEOQ_PAINT_SUMMARY === "function") window.BEOQ_PAINT_SUMMARY();   /* '지금 고른 사양' 용도 줄 */
  }
  function sayUse(text) {
    if (!useMsg) return;
    useMsg.textContent = text;
    useMsg.className = "qk-msg" + (text && text !== USE_BASE ? " on" : "");
    /* #4234: '추천 사양으로 맞추기' 보조 버튼은 사양을 지킨 채 용도만 바꿨고 추천과 다를 때만 */
    if (recBtn) {
      var showRec = !!(useKept && usePick && !useMatchesRec() && gradeNow());
      recBtn.hidden = !showRec;
      if (showRec) recBtn.setAttribute("aria-label", "용도 추천 사양(" + USE_TXT[usePick] + ")으로 맞추기");
    }
  }
  if (useRow) {
    useRow.addEventListener("click", function (e) {
      var b = e.target && e.target.closest ? e.target.closest("[data-use]") : null;
      if (!b) return;
      var id = b.getAttribute("data-use");
      /* #4234: 아직 등급·규격이 없는 최초 용도 클릭만 추천 등급·규격을 자동 세팅.
         이미 사양이 잡혀 있으면 용도·요약·접수 메모만 바꾸고 사양·옵션·지역·합계는 그대로 둔다. */
      if (!hasSpec()) {
        var pick = document.querySelector('.cp-b[data-cost-pick="' + id + '"]');
        if (pick) { pick.click(); AUTO.grade = true; AUTO.size = true; }
        useKept = false;
      } else {
        useKept = true;
        var noteEl = document.getElementById("cp-note");   /* 옛 추천 배너는 내림 */
        if (noteEl) { noteEl.hidden = true; noteEl.textContent = ""; }
      }
      usePick = id;
      paintUse();
      var uk = $("qk-uses");
      if (uk) { uk.classList.remove("is-invalid"); uk.removeAttribute("aria-invalid"); }
      sayUse(useLine());
    });
  }
  if (recBtn) recBtn.addEventListener("click", function () {
    if (!usePick) return;
    var pick = document.querySelector('.cp-b[data-cost-pick="' + usePick + '"]');
    if (pick) pick.click();   /* 명시적으로 추천 사양 적용 */
    useKept = false;
    paintUse(); sayUse(useLine());
  });
  form.addEventListener("change", function (e) {
    if (!e.isTrusted) return;
    var n = e.target && e.target.name;
    if (n === "grade") {
      AUTO.grade = false; AUTO.size = false; useKept = false; paintUse(); sayUse(useLine());
      var uk2 = $("qk-uses");
      if (uk2) { uk2.classList.remove("is-invalid"); uk2.removeAttribute("aria-invalid"); }
    } else if (n === "size") { AUTO.size = false; useKept = false; sayUse(useLine()); }
  });
  form.addEventListener("input", function (e) {
    if (!e.isTrusted) return;
    var id = e.target && e.target.id;
    if (id === "cw" || id === "cd") { AUTO.size = false; useKept = false; sayUse(useLine()); }
  });
  /* 실속 추천 버튼을 직접 눌러 등급·규격이 바뀔 때도 안내를 지금 사양으로 맞춘다 (용도는 그대로) */
  form.addEventListener("click", function (e) {
    if (!e.isTrusted) return;
    var cp = e.target && e.target.closest ? e.target.closest("[data-cost-pick]") : null;
    if (!cp) return;
    useKept = false;
    setTimeout(function () { paintUse(); sayUse(useLine()); }, 0);
  });
  var again = $("again");
  if (again) again.addEventListener("click", function () {
    AUTO.grade = AUTO.size = false;
    usePick = ""; useKept = false;
    if (recBtn) recBtn.hidden = true;
    setTimeout(function () { paintUse(); sayUse(USE_BASE); }, 60);
  });

  /* 규격 없이 접수되면 상세 아코디언을 펼쳐 규격 칸이 보이게 (본 검증보다 먼저) */
  form.addEventListener("submit", function () {
    var g = document.querySelector('#q-form input[name="grade"]:checked');
    var sz = document.querySelector('#q-form input[name="size"]:checked');
    if (g && !sz && !qmore.open) qmore.open = true;
  }, true);

  /* 상세 안의 '지금 고른 사양' → 신청자 칸은 간편 카드로 연결 */
  var bsum = $("bsum-list");
  if (bsum) bsum.addEventListener("click", function (e) {
    var b = e.target && e.target.closest ? e.target.closest("[data-goto]") : null;
    if (!b || b.getAttribute("data-goto") !== "#sec-contact") return;
    var nm = $("name");
    if (!nm) return;
    var blk = nm.closest(".qk-2up") || nm;
    var rm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    blk.scrollIntoView({ behavior: rm ? "auto" : "smooth", block: "center" });
  }, true);

  paintUse();
})();
/* 2026-12-31 · #quote-quick-js 뒤 인라인 한 줄(q-ready)을 이 파일 끝으로 병합 — 실행 순서 동일 */
if(document.documentElement.classList.contains("is-quick"))document.documentElement.classList.add("q-ready");
