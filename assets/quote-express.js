
/* =========================================================================
   1화면 익스프레스 접수 (sim=1 · ?spec= · ?grade= · 2026-12-25 #3965 / PR-2)
   · 직접 진입(파라미터 없음)은 첫 줄에서 바로 끝난다 — 간편 4항목(quote-quick-js)이 맡는다.
   · 금액 계산(ps-pricing.js)·제출(submitForm)은 원래 코드를 그대로 쓴다.
   · sim=1·spec·grade 진입에서 기존 입력(등급·규격·지역·연락처/동의)을 한 카드로 묶고
     나머지 세부 옵션은 "세부 옵션 더 보기 / 상담 때 정하기" 아코디언으로 접는다.
   ========================================================================= */
(function () {
  "use strict";
  var q;
  try { q = new URLSearchParams(location.search); } catch (e) { return; }
  /* PR-2: sim=1 뿐 아니라 ?spec=·?grade= 진입(홈 등급 카드·clinic 등)도 익스프레스로 연다 */
  var simOn = q.get("sim") === "1";
  if (!simOn && !q.get("spec") && !q.get("grade")) return;

  var root = document.documentElement;
  root.classList.add("is-express");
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

  var fromKey = (q.get("from") || "").toLowerCase();
  var fromCompare = fromKey === "home_compare";
  var fromHomeGrade = fromKey === "home_grade";
  var fromClinic = fromKey.indexOf("clinic") === 0;
  var fromShare = fromKey === "share";   /* #4101 '이 사양 링크 복사'로 들어온 공유 링크 */
  var fromCase = fromKey === "case";     /* 2027-01-01 시공사례 뷰어의 '이 사례처럼 견적 보기' */
  /* 어디서 고른 사양인지 — 3D · 비교표 · 홈 등급 카드 · clinic · 공유 링크 · 시공사례 · 직접 링크 */
  var SRC = fromCompare ? "비교표에서 고른 사양"
          : fromHomeGrade ? "홈에서 고른 사양"
          : fromClinic ? "청력검사실 표준 구성"
          : fromShare ? "공유받은 사양"
          : fromCase ? "시공사례에서 고른 사양"
          : simOn ? "3D에서 고른 사양" : "선택하신 사양";
  var WHERE = fromCompare ? "비교표에서" : fromHomeGrade ? "홈에서" : fromShare ? "공유 링크에서" : fromCase ? "시공사례에서" : simOn ? "3D에서" : "처음";
  var CLEAN_LEAD = fromCompare
    ? "등급·규격·마감은 비교표에서 고른 값으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : fromHomeGrade
    ? "등급·규격은 홈에서 고른 값으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : fromClinic
    ? "청력검사실 표준 구성(슈퍼싱글 2,000 × 2,000 · 800×800 검사시창)으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : fromShare
    ? "공유받은 사양 그대로 열었습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : fromCase
    ? "시공사례에서 보신 등급·규격으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : simOn
    ? "등급·규격·마감은 3D에서 고른 값으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다."
    : "등급·규격은 고르신 값으로 채워져 있습니다. 설치 지역과 연락처만 확인해 주시면 접수 끝 — 세부 옵션과 결제·증빙은 상담 때 함께 정합니다.";
  var XD_NOTE = fromCompare
    ? "비교표에서 고른 마감·옵션이 그대로 접수되고, 남은 세부 사항은 상담 때 함께 정합니다."
    : fromHomeGrade
    ? "홈에서 고른 등급·규격 그대로 접수되고, 마감·옵션과 남은 세부 사항은 상담 때 함께 정합니다."
    : fromClinic
    ? "청력검사실 표준 구성 그대로 접수되고, 남은 세부 사항은 상담 때 함께 정합니다."
    : fromShare
    ? "공유받은 사양 그대로 접수되고, 남은 세부 사항은 상담 때 함께 정합니다."
    : fromCase
    ? "시공사례에서 보신 등급·규격 그대로 접수되고, 마감·옵션과 남은 세부 사항은 상담 때 함께 정합니다."
    : simOn
    ? "3D에서 고른 마감·옵션이 그대로 접수되고, 남은 세부 사항은 상담 때 함께 정합니다."
    : "고르신 등급·규격 그대로 접수되고, 마감·옵션과 남은 세부 사항은 상담 때 함께 정합니다.";

  /* ---------- 1) 인트로 문구를 익스프레스용으로 압축 ---------- */
  var intro = $("intro");
  if (intro) {
    var eb = intro.querySelector(".eyebrow"); if (eb) eb.textContent = "Quote · Express";
    var h1 = intro.querySelector("h1"); if (h1) h1.innerHTML = SRC + " 그대로,<br>접수하시면 됩니다";
    var lead = intro.querySelector(".lead");
    if (lead) lead.textContent = CLEAN_LEAD;
  }

  /* ---------- clinic 유입 — 표준 구성 안내 + 메모 (#4009) ----------
     clinic.html(quote.html?spec=ss-2000x2000&ws=800x800&from=clinic-*)과 홈 #clinic-check
     (quote.html?sim=1…&from=clinic-check) 모두, 등급·규격·시창 프리필이 끝난 뒤에 안내를 그린다. */
  if (fromClinic) {
    var cmemo = $("memo");
    if (cmemo) {
      var cmemoCur = String(cmemo.value || "").trim();
      if (!cmemoCur) cmemo.value = "용도: 청력검사실";
      else if (cmemoCur.indexOf("청력검사실") < 0) cmemo.value = "용도: 청력검사실\n" + cmemoCur;
      if (cmemo.value.indexOf("3D에서 고른 사양 그대로 접수") >= 0) {
        cmemo.value = cmemo.value.replace("3D에서 고른 사양 그대로 접수", "청력검사실 표준 구성으로 접수");
      }
    }
    if (!document.querySelector(".clinicnote")) {
      var cGrade = document.querySelector('#q-form input[name="grade"]:checked');
      var cSize = document.querySelector('#q-form input[name="size"]:checked');
      var cBits = [];
      if (cGrade && cGrade.closest("label")) {
        var cgb = cGrade.closest("label").querySelector("b");
        if (cgb) cBits.push(cgb.textContent.trim());
      }
      if (cSize) {
        if (cSize.value === "custom") {
          var cwI = $("cw"), cdI = $("cd");
          var cwV = parseInt(String((cwI && cwI.value) || "").replace(/[^0-9]/g, ""), 10) || 0;
          var cdV = parseInt(String((cdI && cdI.value) || "").replace(/[^0-9]/g, ""), 10) || 0;
          if (cwV && cdV) cBits.push(cwV.toLocaleString("ko-KR") + " × " + cdV.toLocaleString("ko-KR") + " mm");
        } else if (cSize.closest("label")) {
          var csb = cSize.closest("label").querySelector("b");
          if (csb) cBits.push(csb.textContent.trim() + " mm");
        }
      }
      var cWin = Array.prototype.map.call(document.querySelectorAll('#q-form input[name="win"]:checked'), function (e) {
        return String(e.value).replace(/^벽면 시창 \(/, "").replace(/\)$/, "").replace(/^이중창.*/, "이중창 1,200×800").replace(/^캐스먼트창.*/, "여닫이창 600×600");
      }).filter(Boolean);
      if (cWin.length) cBits.push("검사시창 " + cWin.join(", "));
      var cnote = document.createElement("div");
      cnote.className = "clinicnote";
      cnote.innerHTML = '<b>청력검사실 표준 구성으로 열었습니다</b>' +
        '<span>' + cBits.join(" · ") + '</span>' +
        '<em>추가 메모에 ‘청력검사실’ 용도를 미리 적어 두었습니다. 등급·규격·시창은 아래에서 바꿀 수 있습니다.</em>';
      cnote.style.cssText = "display:grid;gap:4px;margin:0 0 12px;padding:13px 15px;border-radius:14px;" +
        "background:#EEF7F4;border:1px solid #CBE5DD;font-size:12px;line-height:1.5;color:#3F4B49";
      cnote.querySelector("b").style.cssText = "font-size:13px;font-weight:800;color:#14171A;letter-spacing:-.02em";
      cnote.querySelector("span").style.cssText = "font-weight:700;color:#2E353B";
      cnote.querySelector("em").style.cssText = "font-style:normal;font-weight:600;color:#58635F";
      form.parentNode.insertBefore(cnote, form);
    }
  }

  /* ---------- 2) 상단 고정 요약 카드 ---------- */
  var xsum = el("section", "xsum",
    '<div class="xsum-h"><span class="xsum-k" id="xsum-k"><i aria-hidden="true"></i><span id="xsum-k-t">' + SRC + '</span></span>' +
    '<div class="xsum-tools"><button type="button" class="xsum-copy" id="xsum-copy" aria-label="이 사양 링크와 사양 요약 복사">이 사양 링크 복사</button>' +
    '<a class="xsum-back" id="xsum-back" href="configurator.html">3D에서 다시 보기 <span aria-hidden="true">↗</span></a></div></div>' +
    '<dl class="xsum-rows">' +
      '<div class="xsum-row"><dt>등급·규격</dt><dd id="xsum-gs">—</dd></div>' +
      '<div class="xsum-row"><dt>마감·옵션</dt><dd id="xsum-opt">—</dd></div>' +
    '</dl>' +
    '<div class="xsum-tot"><span>기본 정가 <em>부가세 포함</em></span><b id="xsum-total" class="is-empty" aria-live="polite">—</b></div>');
  xsum.id = "x-summary";
  xsum.setAttribute("aria-labelledby", "xsum-k");
  form.parentNode.insertBefore(xsum, form);

  /* ---------- 3) 익스프레스 카드 ---------- */
  var xcard = el("section", "xcard",
    '<header class="xhead">' +
      '<p class="xk"><span>Express</span> 1화면 접수</p>' +
      '<h2 id="x-express-title">필수 4가지만 확인해 주세요</h2>' +
    '</header>' +
    '<div class="xsteps">' +
      '<div class="xstep" id="x-step-grade">' +
        '<div class="xsh"><span class="xn">1</span><h3>등급</h3><span class="xreq">필수</span>' +
        '<button type="button" class="xchg" id="x-chg-grade" aria-expanded="false" aria-controls="x-grade-body">변경 <i aria-hidden="true">▾</i></button></div>' +
        '<p class="xval" id="x-grade-val"><b>—</b><span></span></p>' +
        '<div class="xbody" id="x-grade-body" hidden></div>' +
      '</div>' +
      '<div class="xstep" id="x-step-size">' +
        '<div class="xsh"><span class="xn">2</span><h3>규격</h3><span class="xreq">필수</span>' +
        '<button type="button" class="xchg" id="x-chg-size" aria-expanded="false" aria-controls="x-size-body">변경 <i aria-hidden="true">▾</i></button></div>' +
        '<p class="xval" id="x-size-val"><b>—</b><span></span></p>' +
        '<div class="xbody" id="x-size-body" hidden></div>' +
      '</div>' +
      '<div class="xstep" id="x-step-region">' +
        '<div class="xsh"><span class="xn">3</span><h3>설치 지역</h3><span class="xreq">필수</span></div>' +
        '<div class="xbody" id="x-region-body"></div>' +
      '</div>' +
      '<div class="xstep" id="x-step-contact">' +
        '<div class="xsh"><span class="xn">4</span><h3>연락처 · 동의</h3><span class="xreq">필수</span></div>' +
        '<div class="xbody" id="x-contact-body"></div>' +
      '</div>' +
    '</div>' +
    '<div class="xsubmit" id="x-submit-zone"></div>');
  xcard.id = "x-express";
  xcard.setAttribute("aria-labelledby", "x-express-title");
  form.insertBefore(xcard, form.firstChild);

  /* 사양이 3D 원본과 달라졌을 때 보이는 안내 + 원래 사양으로 되돌리기 (#4009) */
  var xnotice = el("div", "xnotice",
    '<p class="xn-t"><b id="x-changed-t">' + SRC + '과 달라졌습니다</b><span id="x-changed-what"></span></p>' +
    '<button type="button" class="xn-btn" id="x-restore">원래 사양으로 되돌리기</button>');
  xnotice.id = "x-changed";
  xnotice.setAttribute("role", "status");
  xnotice.hidden = true;
  var xstepsEl = xcard.querySelector(".xsteps");
  if (xstepsEl) xcard.insertBefore(xnotice, xstepsEl); else xcard.appendChild(xnotice);

  /* ---------- 4) 세부 옵션 아코디언 ---------- */
  var det = el("details", "xdetails",
    '<summary>' +
      '<span class="xdt-ic" aria-hidden="true"></span>' +
      '<span class="xdt-t"><b>세부 옵션 더 보기 / 상담 때 정하기</b><em>마감 세부 · 추가 옵션 · 결제·증빙 · 사진 · 금액 내역</em></span>' +
      '<span class="xdt-chev" aria-hidden="true">▾</span>' +
    '</summary>' +
    '<div class="xd-body" id="x-details-body">' +
      '<p class="xd-note">지금 정하지 않아도 됩니다. ' + XD_NOTE + '</p>' +
    '</div>');
  det.id = "x-details";
  form.insertBefore(det, xcard.nextSibling);
  var dbody = $("x-details-body");

  /* ---------- 5) 기존 입력을 익스프레스 카드·아코디언으로 재배치 ---------- */
  mv($("grade-chips"), $("x-grade-body"));
  mv($("size-chips"), $("x-size-body"));
  mv($("custom-wrap"), $("x-size-body"));

  mv($("region-chips"), $("x-region-body"));
  mv($("rq"), $("x-region-body"));
  mv($("area") ? $("area").closest(".field") : null, $("x-region-body"));

  var cbody = $("x-contact-body");
  mv($("name") ? $("name").closest(".field") : null, cbody);
  mv($("phone") ? $("phone").closest(".field") : null, cbody);
  mv($("agree") ? $("agree").closest(".agree") : null, cbody);
  mv(document.querySelector("#sec-contact details.privacy"), cbody);

  /* 세부 아코디언으로 — 금액 내역 → 인테리어 → 추가 옵션 → 결제·증빙 → 사진 → 여분 입력 → 기본 포함 안내 */
  mv($("bp-card"), dbody);
  mv($("sec-style"), dbody);
  mv($("sec-opt"), dbody);
  mv($("sec-pay"), dbody);
  mv($("sec-photo"), dbody);

  var xextra = el("section", "xextra",
    '<h4 class="xh">추가로 알려주실 내용 <span class="xsub">선택 · 상담 때 정해도 됩니다</span></h4>');
  mv($("floor") ? $("floor").closest(".field") : null, xextra);
  mv($("when") ? $("when").closest(".field") : null, xextra);
  mv(document.querySelector("#sec-size .subopt"), xextra);
  mv($("memo") ? $("memo").closest(".field") : null, xextra);
  dbody.appendChild(xextra);
  mv(document.querySelector("#sec-region .notice"), dbody);

  var noticeCard = form.querySelector("section.card .notice");
  if (noticeCard) mv(noticeCard.closest("section.card"), dbody);

  /* ---------- 6) 접수 버튼·안내·낮은 문턱 보조 버튼 ---------- */
  var szone = $("x-submit-zone");
  var subHint = $("msg") ? $("msg").nextElementSibling : null;
  if (subHint && subHint.classList && subHint.classList.contains("hint")) subHint.style.display = "none";
  mv($("submit"), szone);
  mv($("msg"), szone);
  szone.appendChild(el("div", "xnote postnote",
    '<span class="pn-l1"><b>접수 후 10년+ 직영 시공팀 대표가 직접 확인하고 연락드립니다.</b></span>' +
    '<span class="pn-l2">급하시면 <a class="xtel" href="tel:01030015906">010-3001-5906</a>으로 전화 주시거나 <a class="xkakao" href="https://pf.kakao.com/_xgjLvX" target="_blank" rel="noopener">카카오톡 채널</a>로 바로 문의하셔도 됩니다.</span>' +
    '<span class="pn-l3">설치 공간 사진 1장만 있어도 더 정확한 견적이 빨라집니다.</span>'));
  szone.appendChild(el("a", "xlow",
    '<span class="xlow-k">무료 체크</span>' +
    '<span class="xlow-t"><b>배치 가능 여부 무료 체크</b><em>카톡으로 가볍게 먼저 물어보기</em></span>' +
    '<span class="xlow-a" aria-hidden="true">→</span>'));
  var xlow = szone.querySelector(".xlow");
  if (xlow) { xlow.href = "https://pf.kakao.com/_xgjLvX"; xlow.target = "_blank"; xlow.rel = "noopener"; }

  /* ---------- 7) 값 표시·요약 갱신 ---------- */
  function val(name) {
    var e = document.querySelector('#q-form input[name="' + name + '"]:checked');
    return e ? e.value : "";
  }
  function vals(name) {
    return Array.prototype.map.call(document.querySelectorAll('#q-form input[name="' + name + '"]:checked'), function (e) { return e.value; });
  }
  var WIN_SHORT = {
    "벽면 시창 (600×800)": "시창 600×800",
    "벽면 시창 (800×800)": "시창 800×800",
    "벽면 시창 (1,200×800)": "시창 1,200×800",
    "이중창 (1,200×800)": "이중창 1,200×800",
    "캐스먼트창 (600×600)": "여닫이창 600×600"
  };
  function gradeEl() { return document.querySelector('#q-form input[name="grade"]:checked'); }
  function sizeEl() { return document.querySelector('#q-form input[name="size"]:checked'); }

  /* ---------- 0) 3D에서 들어온 원래 사양 기억 (#4009) ----------
     등급을 바꿨다 되돌리면 원래 규격으로 복원하고, 사양이 3D 원본과 달라진 동안에는
     제목·배지가 '그대로'라고 말하지 않도록 지금 선택과 비교한다. */
  var SPEC_RADIO = ["grade", "size", "board", "slat", "light", "cen", "hinge"];
  var SPEC_CHECK = ["win", "opt", "fire", "vib", "slat2"];
  function curDims() {
    if (val("size") === "custom") {
      var cwe = $("cw"), cde = $("cd");
      return {
        w: parseInt(String((cwe && cwe.value) || "").replace(/[^0-9]/g, ""), 10) || 0,
        d: parseInt(String((cde && cde.value) || "").replace(/[^0-9]/g, ""), 10) || 0
      };
    }
    var mm = /^(\d+)x(\d+)$/.exec(val("size") || "");
    return mm ? { w: parseInt(mm[1], 10), d: parseInt(mm[2], 10) } : { w: 0, d: 0 };
  }
  function specSig() {
    var out = [], i;
    for (i = 0; i < SPEC_RADIO.length; i++) out.push(SPEC_RADIO[i] + "=" + val(SPEC_RADIO[i]));
    for (i = 0; i < SPEC_CHECK.length; i++) out.push(SPEC_CHECK[i] + "=" + vals(SPEC_CHECK[i]).slice().sort().join("|"));
    /* #4604 — 운송 구간(설치 지역)도 3D 원본과 비교해 달라진 사양으로 본다 */
    out.push("region=" + val("region"));
    var dm = curDims();
    out.push("dims=" + dm.w + "x" + dm.d);
    return out.join("~");
  }
  function specSnap() {
    var s = {};
    SPEC_RADIO.forEach(function (n) { s[n] = val(n); });
    SPEC_CHECK.forEach(function (n) { s[n] = vals(n).slice(); });
    var cwe = $("cw"), cde = $("cd");
    s.cw = cwe ? cwe.value : ""; s.cd = cde ? cde.value : "";
    /* #4604 — 설치 지역 구간과 검색어·상세 지역·안내 문구도 원래 값으로 되돌리기 위해 함께 기억 */
    s.region = val("region");
    var rqE = $("region-q"), areaE = $("area"), rmsgE = $("region-q-msg");
    s.regionQ = rqE ? rqE.value : "";
    s.area = areaE ? areaE.value : "";
    s.regionMsg = rmsgE ? rmsgE.textContent : null;
    s.regionMsgCls = rmsgE ? rmsgE.className : null;
    return s;
  }
  var ORIG = { sig: specSig(), snap: specSnap(), dims: curDims() };
  /* 원래 등급에서 고른 마지막 규격 — 등급을 되돌릴 때 이 값으로 복원한다 */
  var origGradeSize = { size: ORIG.snap.size, cw: ORIG.snap.cw, cd: ORIG.snap.cd };
  var sizeEditedAway = false;   /* 원래 등급이 아닌 곳에서 규격을 직접 고쳤는지 */

  function setRadioValue(name, value) {
    var list = document.querySelectorAll('#q-form input[name="' + name + '"]');
    for (var i = 0; i < list.length; i++) if (list[i].value === value) { list[i].checked = true; return list[i]; }
    return null;
  }
  function clearCustomNote() {
    var cn = $("custom-note");
    if (cn) { cn.hidden = true; cn.textContent = ""; }
  }
  function sizeSnapNow() {
    var cwe = $("cw"), cde = $("cd");
    return { size: val("size"), cw: cwe ? cwe.value : "", cd: cde ? cde.value : "" };
  }
  function dimsFromSizeSnap(snap) {
    if (snap.size === "custom") {
      return { w: parseInt(String(snap.cw || "").replace(/[^0-9]/g, ""), 10) || 0,
               d: parseInt(String(snap.cd || "").replace(/[^0-9]/g, ""), 10) || 0 };
    }
    var mm = /^(\d+)x(\d+)$/.exec(snap.size || "");
    return mm ? { w: parseInt(mm[1], 10), d: parseInt(mm[2], 10) } : { w: 0, d: 0 };
  }
  /* 규격만 지정한 값으로 (등급을 원래 등급으로 되돌렸을 때).
     규격 change 핸들러가 직접 입력칸을 '직전 프리셋' 값으로 먼저 채우므로
     change를 띄운 뒤에 가로·세로를 다시 넣고 input을 띄운다. */
  function restoreSizeSnap(snap) {
    var si = setRadioValue("size", snap.size);
    if (!si) return;
    clearCustomNote();
    si.dispatchEvent(new Event("change", { bubbles: true }));
    if (snap.size === "custom") {
      var cwe = $("cw"), cde = $("cd");
      if (cwe) cwe.value = snap.cw;
      if (cde) cde.value = snap.cd;
      if (cwe) cwe.dispatchEvent(new Event("input", { bubbles: true }));
    }
    clearCustomNote();
  }
  /* '원래 사양으로 되돌리기' — 등급·규격·옵션을 3D에서 들어온 값 그대로 */
  function restoreOrig() {
    var s = ORIG.snap;
    if (typeof window.BEOQ_CLEAR_PRECLAMP === "function") window.BEOQ_CLEAR_PRECLAMP();
    SPEC_RADIO.forEach(function (n) { setRadioValue(n, s[n]); });
    SPEC_CHECK.forEach(function (n) {
      var list = document.querySelectorAll('#q-form input[name="' + n + '"]');
      var want = s[n] || [];
      for (var i = 0; i < list.length; i++) list[i].checked = want.indexOf(list[i].value) >= 0;
    });
    var cwe = $("cw"), cde = $("cd");
    if (s.size === "custom") { if (cwe) cwe.value = s.cw; if (cde) cde.value = s.cd; }
    clearCustomNote();
    var ge = gradeEl();
    if (ge) ge.dispatchEvent(new Event("change", { bubbles: true }));
    var se = sizeEl();
    if (se) se.dispatchEvent(new Event("change", { bubbles: true }));
    if (s.size === "custom") {
      if (cwe) cwe.value = s.cw;
      if (cde) cde.value = s.cd;
      if (cwe) cwe.dispatchEvent(new Event("input", { bubbles: true }));
    }
    clearCustomNote();
    /* #4604 — 운송 구간(설치 지역)도 3D에서 들어온 원래 값 그대로 복원.
       원래 지역이 비어 있었으면 라디오를 모두 풀고, 바뀐 라디오에 change 를 띄워
       운송비·총액·하단 지역 칩·주소의 sh 파라미터가 한 번에 따라오게 한다. */
    var regList = document.querySelectorAll('#q-form input[name="region"]');
    var regNow = val("region");
    if (regNow !== s.region) {
      var regPicked = null;
      for (var ri = 0; ri < regList.length; ri++) {
        regList[ri].checked = !!s.region && regList[ri].value === s.region;
        if (regList[ri].checked) regPicked = regList[ri];
      }
      var regEvtEl = regPicked || regList[0];
      if (regEvtEl) regEvtEl.dispatchEvent(new Event("change", { bubbles: true }));
    }
    /* 검색어·상세 지역은 3D에서 넘어온 원래 값이 있을 때만 되돌린다(없으면 고객이 직접 적은
       상세 지역을 지우지 않는다 — 검색으로 자동 채워진 값은 위 change 가 이미 비운다). */
    var rqE = $("region-q"), areaE = $("area"), rmsgE = $("region-q-msg");
    if (s.area && areaE && areaE.value !== s.area) {
      areaE.value = s.area;
      areaE.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (s.regionQ) {
      if (rqE && rqE.value !== s.regionQ) rqE.value = s.regionQ;
      if (rmsgE && s.regionMsg != null) {
        rmsgE.textContent = s.regionMsg;
        if (s.regionMsgCls != null) rmsgE.className = s.regionMsgCls;
      }
    }
    /* 추천 조합 칩·기준 사진도 되돌린 색 조합에 맞춘다 — 조합을 골랐다가 되돌리면
       칩과 '스타일·조명' 줄만 바뀐 조합 이름으로 남던 불일치 */
    if (typeof window.BEOQ_SYNC_COMBO === "function") window.BEOQ_SYNC_COMBO();
    if (typeof window.BEOQ_PAINT_SUMMARY === "function") window.BEOQ_PAINT_SUMMARY();
    origGradeSize = { size: s.size, cw: s.cw, cd: s.cd };
    sizeEditedAway = false;
    paintCard();
  }
  function gradeLabel(v) {
    var e = document.querySelector('#q-form input[name="grade"][value="' + v + '"]');
    var lb = e && e.closest("label") ? e.closest("label").querySelector("b") : null;
    return lb ? lb.textContent.trim() : v;
  }
  function diffBits() {
    var bits = [], i;
    var g = val("grade");
    if (g !== ORIG.snap.grade) bits.push("등급 " + gradeLabel(g));
    var dm = curDims();
    if (dm.w !== ORIG.dims.w || dm.d !== ORIG.dims.d) {
      bits.push("규격 " + (dm.w ? dm.w.toLocaleString("ko-KR") : "?") + " × " + (dm.d ? dm.d.toLocaleString("ko-KR") : "?") + " mm");
    }
    /* #4604 — 설치 지역(운송 구간) 변경도 '바꾼 내용'에 함께 표시 */
    var reg = val("region");
    if (reg !== ORIG.snap.region) {
      if (!reg) {
        bits.push("지역 미선택");
      } else {
        var shipAdd = 0;
        try {
          (window.BEO_REGIONS && window.BEO_REGIONS.SHIP || []).forEach(function (sh) { if (sh.l === reg) shipAdd = sh.add || 0; });
        } catch (e) {}
        bits.push("지역 " + reg + (shipAdd ? " (운송 +" + Math.round(shipAdd).toLocaleString("ko-KR") + "원)" : " (운송 포함)"));
      }
    }
    var optN = 0;
    for (i = 0; i < SPEC_CHECK.length; i++) {
      var n = SPEC_CHECK[i];
      if (vals(n).slice().sort().join("|") !== (ORIG.snap[n] || []).slice().sort().join("|")) optN++;
    }
    ["board", "slat", "light", "cen", "hinge"].forEach(function (n) { if (val(n) !== ORIG.snap[n]) optN++; });
    if (optN) bits.push("옵션 " + optN + "건");
    return bits;
  }
  var lastDirty = null;
  function paintChanged() {
    var dirty = specSig() !== ORIG.sig;
    if (dirty !== lastDirty) {
      lastDirty = dirty;
      if (xsum) xsum.classList.toggle("is-changed", dirty);
      var kt = $("xsum-k-t");
      if (kt) kt.textContent = dirty ? SRC + "과 다름" : SRC;
      if (intro) {
        var h1e = intro.querySelector("h1");
        if (h1e) h1e.innerHTML = dirty
          ? SRC + "을 바꿨어요,<br>바꾼 내용을 확인해 주세요"
          : SRC + " 그대로,<br>접수하시면 됩니다";
        var lde = intro.querySelector(".lead");
        if (lde) lde.textContent = dirty
          ? "등급·규격·마감·지역 일부를 " + WHERE + " 고른 값과 다르게 바꿨습니다. 바꾼 사양으로 접수되며, ‘원래 사양으로 되돌리기’를 누르면 처음 값으로 돌아갑니다."
          : CLEAN_LEAD;
      }
      var notice = $("x-changed");
      if (notice) notice.hidden = !dirty;
      var ct = $("x-changed-t");
      if (ct) ct.textContent = SRC + "과 달라졌습니다";
    }
    var cw2 = $("x-changed-what");
    if (cw2) {
      var bits = dirty ? diffBits() : [];
      var nextTxt = bits.length ? "바꾼 내용: " + bits.join(" · ") + " — 이 사양으로 접수됩니다." : "";
      if (cw2.textContent !== nextTxt) cw2.textContent = nextTxt;
    }
  }

  function paintVals() {
    var gv = $("x-grade-val");
    if (gv) {
      var ge = gradeEl();
      if (ge) {
        var gl = ge.closest("label");
        var gb = gl ? gl.querySelector("b") : null;
        var gs = gl ? gl.querySelector(".s") : null;
        gv.querySelector("b").textContent = gb ? gb.textContent : ge.value;
        gv.querySelector("span").textContent = gs ? gs.textContent : "";
      }
    }
    var sv = $("x-size-val");
    if (sv) {
      var se = sizeEl();
      if (se) {
        var txt = "", sub = "";
        if (se.value === "custom") {
          var wv = Number(String(($("cw") || {}).value || "").replace(/[^0-9]/g, "")) || 0;
          var dv = Number(String(($("cd") || {}).value || "").replace(/[^0-9]/g, "")) || 0;
          txt = (wv && dv) ? (wv.toLocaleString("ko-KR") + " × " + dv.toLocaleString("ko-KR") + " mm") : "가로·세로 입력";
          sub = "직접 입력 규격";
        } else {
          var sl = se.closest("label");
          var sb = sl ? sl.querySelector("b") : null;
          var sss = sl ? sl.querySelector(".s") : null;
          txt = (sb ? sb.textContent : se.value) + " mm";
          sub = sss ? sss.textContent : "";
        }
        sv.querySelector("b").textContent = txt;
        sv.querySelector("span").textContent = sub;
      } else {
        sv.querySelector("b").textContent = "선택 전";
        sv.querySelector("span").textContent = "‘변경’을 눌러 규격을 골라 주세요";
      }
    }
  }

  function paintCard() {
    paintChanged();
    paintVals();
    var gsEl = $("xsum-gs"), optEl = $("xsum-opt"), totEl = $("xsum-total");
    if (gsEl) {
      var ge = gradeEl();
      var gl = ge ? ge.closest("label") : null;
      var gname = gl && gl.querySelector("b") ? gl.querySelector("b").textContent : "";
      var svb = $("x-size-val") ? $("x-size-val").querySelector("b").textContent : "";
      gsEl.textContent = [gname, svb].filter(Boolean).join(" · ") || "선택 전";
    }
    if (optEl) {
      var bits = [];
      /* 금액에 포함된 유료 옵션 — 하단 요약과 같이 options() 목록을 그대로 쓰고 금액도 함께 (#4063-2) */
      var paidBits = (typeof window.BEOQ_PAID_OPTS === "function") ? window.BEOQ_PAID_OPTS() : [];
      var sigAmt = 0;
      paidBits.forEach(function (o) { if (o.label === "시그니처 트림") sigAmt = o.amount; });
      var board = val("board"); if (board) bits.push("아트보드 " + board);
      var slat = val("slat"); if (slat) bits.push("라인타공 " + String(slat).replace(/^\d{3}\s*/, ""));
      /* #4516: 3D에서 넘어온 02 스타일 트림(시그니처 +금액 · 투톤)과 바닥 마루 */
      var trimNow = ((document.getElementById("q-tone") || {}).value || "");
      if (trimNow === "slat") bits.push("시그니처 트림" + (sigAmt ? " +" + Math.round(sigAmt).toLocaleString("ko-KR") + "원" : ""));
      else if (trimNow === "art") bits.push("투톤 아트보드");
      var matNow = ((document.getElementById("q-flmat") || {}).value || "");
      if (matNow) bits.push("마루 " + matNow);
      var light = val("light");
      /* 레일등 ㄷ자 (문 쪽 제외 3면) → '레일등 ㄷ자' — 라벨에 이미 'ㄷ자'가 있어 괄호만 떼고 'ㄷ자'를 덧붙이지 않는다 (지금 고른 사양 shortLight와 같은 표기) */
      if (light && light !== "상담 후 결정") bits.push(String(light).replace(/\s*\(주백색 4000K\)\s*$/, "").replace(/\s*\(문 쪽 제외 3면\)\s*$/, ""));
      /* #4239: 중앙 LED등 색온도 — 기본 주백색 4000K, 고른 값 그대로 */
      var cenNow = val("cen");
      var slimNow = light === "원형 직부등 1구";
      if (cenNow && slimNow) bits[bits.length - 1] = bits[bits.length - 1] + " (" + String(cenNow).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim() + ")";
      else if (cenNow) bits.push("중앙등 " + String(cenNow).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim());
      paidBits.forEach(function (o) {
        if (o.label.indexOf("레일등 ㄷ자") === 0) return;   /* 조명 자리에 이미 표시 */
        if (o.label === "시그니처 트림") return;             /* 스타일 자리에 금액과 함께 표시 (#4516) */
        /* 천장 프로젝트창은 '시스템에어컨 연동' 안내를 같은 줄 괄호로만 붙인다 — 별도 협의 줄을 따로 만들지 않는다 (#4079) */
        var tail = o.label.indexOf("천장 프로젝트창") === 0 ? " (시스템에어컨 연동)" : "";
        bits.push(o.label + " +" + Math.round(o.amount).toLocaleString("ko-KR") + "원" + tail);
      });
      if (!paidBits.length) {
        vals("win").forEach(function (w) { bits.push(WIN_SHORT[w] || w); });
        vals("opt").forEach(function (o) {
          if (o.indexOf("에어컨") >= 0) return;   /* 에어컨 항목은 아래 별도 협의 줄에서 한 번만 */
          if (o.indexOf("프로젝트창 600×600") >= 0) bits.push("프로젝트창 600×600");
          else if (o.indexOf("프로젝트창") >= 0) bits.push("프로젝트창 1,200×600");
          else bits.push(o);
        });
        if (vals("slat2").length) bits.push("라인타공 +1면");
        if (vals("fire").length) bits.push("방염 아트보드");
        if (vals("vib").length) bits.push("바닥 방진·고출력");
      }
      /* 별도 협의 항목은 실제로 고른 것만 — '에어컨 상담'·'에어컨 라인 벽체 매설' 두 가지뿐 (#4079)
         (천장 프로젝트창 라벨의 '시스템에어컨 연동' 문구를 '에어컨' 부분 일치로 잡지 않는다) */
      if (val("ac")) bits.push("에어컨 상담 (별도 협의)");
      if (vals("opt").indexOf("에어컨 라인 벽체 매설") >= 0) bits.push("에어컨 라인 벽체 매설 (별도 협의)");
      var reg = val("region");
      if (reg) {
        var shipAdd = 0;
        try {
          (window.BEO_REGIONS && window.BEO_REGIONS.SHIP || []).forEach(function (s) { if (s.l === reg) shipAdd = s.add || 0; });
        } catch (e) {}
        bits.push("운송 " + reg + (shipAdd ? " +" + Math.round(shipAdd).toLocaleString("ko-KR") + "원" : ""));
      }
      optEl.textContent = bits.join(" · ");
    }
    if (totEl) {
      var t = $("bp-total");
      var tx = t ? String(t.textContent || "").replace(/\s+/g, " ").trim() : "";
      var ok = tx && tx !== "—";
      if (totEl.textContent !== tx) totEl.textContent = tx || "—";
      totEl.classList.toggle("is-empty", !ok);
    }
    var back = $("xsum-back");
    if (back && typeof window.BEOQ_SIM_URL === "function") {
      try { back.href = window.BEOQ_SIM_URL(); } catch (e) {}
    }
  }

  /* 등급·규격 '변경' 토글 */
  function setOpen(btnId, bodyId, open) {
    var b = $(btnId), body = $(bodyId);
    if (!b || !body) return;
    b.setAttribute("aria-expanded", open ? "true" : "false");
    body.hidden = !open;
    b.innerHTML = (open ? "접기 " : "변경 ") + '<i aria-hidden="true">▾</i>';
  }
  function wireToggle(btnId, bodyId) {
    var b = $(btnId);
    if (!b) return;
    b.addEventListener("click", function () { setOpen(btnId, bodyId, b.getAttribute("aria-expanded") !== "true"); });
  }
  wireToggle("x-chg-grade", "x-grade-body");
  wireToggle("x-chg-size", "x-size-body");

  /* 원래 사양으로 되돌리기 버튼 (#4009) */
  var restoreBtn = $("x-restore");
  if (restoreBtn) restoreBtn.addEventListener("click", function () { restoreOrig(); });

  /* 규격을 직접 바꾼 경우를 기억한다 — 원래 등급이면 '원래 등급의 마지막 규격'을 갱신,
     다른 등급이면 그 등급에서 규격을 손댄 것으로 본다(자동 복원하지 않음). */
  form.addEventListener("change", function (e) {
    var t = e.target;
    if (!t || !e.isTrusted || t.name !== "size") return;
    var onOrig = val("grade") === ORIG.snap.grade;
    setTimeout(function () {
      if (val("grade") !== ORIG.snap.grade) return;
      if (onOrig) origGradeSize = sizeSnapNow(); else sizeEditedAway = true;
    }, 0);
  }, true);
  form.addEventListener("input", function (e) {
    var t = e.target;
    if (!t || !e.isTrusted || (t.id !== "cw" && t.id !== "cd")) return;
    if (val("grade") === ORIG.snap.grade) origGradeSize = sizeSnapNow();
    else sizeEditedAway = true;
  }, true);

  /* 등급을 원래 등급으로 되돌리면 직전에 그 등급에서 고른 규격으로 복원 */
  form.addEventListener("change", function (e) {
    var t = e.target;
    if (!t || !e.isTrusted || t.name !== "grade") return;
    setTimeout(function () {
      if (val("grade") === ORIG.snap.grade) {
        if (!sizeEditedAway) {
          var dm = curDims();
          var target = dimsFromSizeSnap(origGradeSize);
          if (dm.w !== target.w || dm.d !== target.d) restoreSizeSnap(origGradeSize);
        }
        sizeEditedAway = false;
      }
      paintCard();
    }, 0);
  });

  /* 접수 메모의 '3D에서 고른 사양 그대로 접수' 문구도 실제 상태에 맞춘다 */
  var origMemoFn = window.BEOQ_SIM_MEMO;
  if (typeof origMemoFn === "function") {
    window.BEOQ_SIM_MEMO = function () {
      var line = origMemoFn();
      if (specSig() !== ORIG.sig && line && line.indexOf("3D에서 고른 사양 그대로 접수") >= 0) {
        line = line.replace("3D에서 고른 사양 그대로 접수", "3D에서 고른 사양에서 바꿔 접수");
      }
      return line;
    };
  }

  /* 접수 검증에 걸리면 접혀 있던 등급·규격 칸을 펼쳐 보여 준다(입력칸이 숨은 채로 멈추지 않게).
     본 검증(submitForm)보다 먼저 돌아야 scrollIntoView·focus 가 숨은 칸을 가리키지 않는다. */
  form.addEventListener("submit", function () {
    if (!gradeEl()) setOpen("x-chg-grade", "x-grade-body", true);
    var se = sizeEl();
    if (!se) setOpen("x-chg-size", "x-size-body", true);
    else if (se.value === "custom" && $("x-size-body").hidden) {
      var wv = String(($("cw") || {}).value || "").replace(/[^0-9]/g, "");
      var dv = String(($("cd") || {}).value || "").replace(/[^0-9]/g, "");
      if (!wv || !dv) setOpen("x-chg-size", "x-size-body", true);
    }
  }, true);

  /* 하단 바 '다음 단계'가 접힌 등급·규격 칸을 가리키면 펼쳐서 그 칸으로 이동 */
  var qbarBtn = $("qbar-cta");
  if (qbarBtn) qbarBtn.addEventListener("click", function () {
    var opened = false;
    if (!gradeEl()) {
      var gb = $("x-grade-body");
      if (gb && gb.hidden) { setOpen("x-chg-grade", "x-grade-body", true); opened = true; }
    } else if (!sizeEl()) {
      var sb = $("x-size-body");
      if (sb && sb.hidden) { setOpen("x-chg-size", "x-size-body", true); opened = true; }
    }
    if (opened) setTimeout(function () {
      var tgt = !gradeEl() ? $("grade-chips") : $("size-chips");
      if (tgt) tgt.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 0);
  });

  /* 값이 바뀌면 요약 카드·단계 값 갱신 */
  form.addEventListener("change", function () { requestAnimationFrame(paintCard); });
  form.addEventListener("input", function (e) {
    var t = e.target;
    if (t && (t.id === "cw" || t.id === "cd" || t.id === "name" || t.id === "phone" || t.id === "area")) requestAnimationFrame(paintCard);
  });
  form.addEventListener("reset", function () { setTimeout(paintCard, 60); });
  var bpTotal = $("bp-total");
  if (bpTotal && window.MutationObserver) {
    new MutationObserver(function () { paintCard(); }).observe(bpTotal, { childList: true, characterData: true, subtree: true });
  }

  /* 헤더 높이에 맞춰 고정 요약 카드 위치 보정 */
  var head = $("siteHead");
  function syncTop() {
    var t = head && head.classList.contains("is-scrolled") ? 60 : (window.innerWidth <= 980 ? 64 : 68);
    root.style.setProperty("--exp-top", t + "px");
  }
  if (head && window.MutationObserver) {
    new MutationObserver(syncTop).observe(head, { attributes: true, attributeFilter: ["class"] });
  }
  window.addEventListener("resize", syncTop);
  syncTop();

  /* 접수 완료 화면에서는 고정 요약 카드를 함께 숨긴다(다시 접수하면 되살아남) */
  var done = $("done");
  if (done && window.MutationObserver) {
    new MutationObserver(function () { xsum.hidden = !done.hidden; }).observe(done, { attributes: true, attributeFilter: ["hidden"] });
  }

  paintCard();
})();
/* 2026-12-31 · #quote-express-js 뒤 인라인 한 줄(x-ready)을 이 파일 끝으로 병합 — 실행 순서 동일 */
if(document.documentElement.classList.contains("is-express"))document.documentElement.classList.add("x-ready");
