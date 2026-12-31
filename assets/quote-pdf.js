
/* ==========================================================================
   빠른 견적 PDF 저장 — 버튼을 누를 때만 html2pdf.js(v0.14.0) 를 불러온다
   · 평소 페이지 로딩 0KB 추가 (동적 로드)
   · 값은 화면의 최종 정가 카드(#bp-card-bottom)에 그려진 그대로만 읽는다 — 새 수치 없음
   · 모듈 로드 실패 시 같은 요약을 인쇄 전용으로 띄우고 window.print() 로 넘긴다
   ========================================================================== */
(function () {
  "use strict";
  var btns = document.querySelectorAll("[data-pdf-quote]");
  if (!btns.length) return;
  var msgs = document.querySelectorAll(".bp-pdf-msg");
  var busy = false;
  var libPromise = null;
  var LIB_SRC = "assets/vendor/html2pdf.bundle.min.js?v=0.14.0";
  var LOGO_SRC = "assets/logo-horizontal.png";

  function ensureLib() {
    if (window.html2pdf) return Promise.resolve(window.html2pdf);
    if (libPromise) return libPromise;
    libPromise = new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = LIB_SRC;
      s.async = true;
      s.onload = function () {
        if (window.html2pdf) resolve(window.html2pdf);
        else { libPromise = null; reject(new Error("html2pdf missing")); }
      };
      s.onerror = function () { libPromise = null; reject(new Error("html2pdf load failed")); };
      document.head.appendChild(s);
    });
    return libPromise;
  }

  function say(text) {
    Array.prototype.forEach.call(msgs, function (m) { m.textContent = text || ""; m.hidden = !text; });
  }
  function setBusy(on) {
    Array.prototype.forEach.call(btns, function (b) {
      b.setAttribute("aria-busy", on ? "true" : "false");
      b.textContent = on ? "📄 PDF 만드는 중…" : "📄 이 견적 PDF로 저장";
    });
  }
  function checkedEl(name) { return document.querySelector('#q-form input[name="' + name + '"]:checked'); }
  function checkedVal(name) { var el = checkedEl(name); return el ? el.value : ""; }
  function checkedVals(name) {
    return Array.prototype.map.call(
      document.querySelectorAll('#q-form input[name="' + name + '"]:checked'),
      function (el) { return el.value; });
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c];
    });
  }
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function kv(label, value) {
    if (!value) return "";
    return '<div class="pdf-kv"><span>' + esc(label) + '</span><b>' + esc(value) + '</b></div>';
  }
  function kvWide(label, value) {
    if (!value) return "";
    return '<div class="pdf-kv pdf-kv-wide"><span>' + esc(label) + '</span><b>' + esc(value) + '</b></div>';
  }

  function buildSheet() {
    var gEl = checkedEl("grade");
    var total = String((document.getElementById("bp2-total") || {}).textContent || "").trim();
    if (!gEl || !checkedVal("size") || !total || total === "—") return null;

    var gradeName = (gEl.closest("label") && gEl.closest("label").querySelector("b"))
      ? gEl.closest("label").querySelector("b").textContent.trim() : checkedVal("grade");
    var subTx = String((document.getElementById("bp2-sub") || {}).textContent || "");
    var sizeTx = "";
    var m = subTx.match(/규격\s*([0-9,]+)\s*×\s*([0-9,]+)/);
    if (m) sizeTx = m[1] + " × " + m[2] + " mm";
    if (!sizeTx) {
      var sv = checkedVal("size");
      if (sv === "custom") {
        var cw = document.getElementById("cw"), cd = document.getElementById("cd");
        if (cw && cd && cw.value && cd.value) sizeTx = Number(String(cw.value).replace(/[^0-9]/g, "") || 0).toLocaleString("ko-KR") + " × " + Number(String(cd.value).replace(/[^0-9]/g, "") || 0).toLocaleString("ko-KR") + " mm";
      } else if (sv.indexOf("x") > 0) {
        var p = sv.split("x");
        sizeTx = Number(p[0]).toLocaleString("ko-KR") + " × " + Number(p[1]).toLocaleString("ko-KR") + " mm";
      }
    }

    var board = checkedVal("board");
    var slat = checkedVal("slat");
    if (checkedVals("slat2").length) slat = (slat ? slat + " + " : "") + "추가 1면";
    var light = checkedVal("light");
    var cen = checkedVal("cen");
    var trimNow = ((document.getElementById("q-tone") || {}).value || "");
    var matNow = ((document.getElementById("q-flmat") || {}).value || "");
    var hinge = checkedVal("hinge");
    var combo = checkedVal("combo");
    var wins = checkedVals("win");
    var opts = checkedVals("opt");
    if (checkedVals("fire").length) opts.push("방염 아트보드 적용");
    if (checkedVals("vib").length) opts.push("바닥 방진·고출력");
    var ac = checkedVal("ac");
    var region = checkedVal("region");
    var area = ((document.getElementById("area") || {}).value || "").trim();
    var floor = ((document.getElementById("floor") || {}).value || "").trim();
    var when = ((document.getElementById("when") || {}).value || "").trim();
    var pay = checkedVals("pay");

    /* 화면의 금액 내역(#bp2-lines)을 그대로 표로 옮긴다 */
    var lineRows = "";
    var lis = document.querySelectorAll("#bp2-lines li");
    Array.prototype.forEach.call(lis, function (li) {
      var a = li.querySelector("span"), b = li.querySelector("b");
      if (!a && !b) return;
      var cls = String(li.className || "");
      var trCls = cls.indexOf("bp-sum") >= 0 ? "pdf-sum" : ((cls.indexOf("bp-sub-line") >= 0 || cls.indexOf("bp-consult-line") >= 0) ? "pdf-sub" : "");
      lineRows += "<tr" + (trCls ? ' class="' + trCls + '"' : "") + "><td>" +
        (a ? a.innerHTML : "") + "</td><td>" + (b ? b.innerHTML : "") + "</td></tr>";
    });
    if (!lineRows) return null;

    var splitEl = document.getElementById("bp2-split");
    var splitTx = splitEl && !splitEl.hidden ? String(splitEl.textContent || "").trim() : "";
    var bigEl = document.getElementById("bp-bignote");
    var bigTx = bigEl && !bigEl.hidden ? String(bigEl.textContent || "").trim() : "";
    var noteEl = document.querySelector("#bp-card-bottom .bp-note");
    var noteHtml = noteEl ? noteEl.innerHTML : "";

    var now = new Date();
    var ymd = now.getFullYear() + "." + pad2(now.getMonth() + 1) + "." + pad2(now.getDate());
    var fileDate = "" + now.getFullYear() + pad2(now.getMonth() + 1) + pad2(now.getDate());

    /* 선택 사양 — 두 칸 격자 */
    var grid = "";
    grid += kv("등급", gradeName);
    grid += kv("규격", sizeTx);
    grid += kv("아트보드 3면", board);
    grid += kv("라인타공 1면", slat);
    var cenTx = cen ? String(cen).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim() : "";
    var slimNow = light === "원형 직부등 1구";
    grid += kv("조명", slimNow ? (light + (cenTx ? " (" + cenTx + ")" : "")) : (light + (cenTx ? " · 중앙등 " + cenTx : "")));
    if (trimNow === "slat") grid += kv("마감 트림", "시그니처 · 하단 세로결 800 + 상단 아트보드 1,200");
    else if (trimNow === "art") grid += kv("마감 트림", "02 투톤 · 상·하 아트보드");
    if (matNow) grid += kv("바닥 마루", matNow);
    grid += kv("문 경첩", hinge);
    grid += kv("인테리어 스타일", combo);
    grid += kv("설치 지역", region ? region + (area ? " · " + area : "") : (area || ""));

    var wide = "";
    wide += kvWide("창문", wins.join(" / "));
    wide += kvWide("추가 옵션", opts.join(" / "));
    wide += kvWide("에어컨 상담", ac);
    wide += kvWide("층수 · 엘리베이터", floor);
    wide += kvWide("희망 설치 시기", when);
    wide += kvWide("결제 · 증빙 희망", pay.join(" / "));

    var sheet = document.createElement("div");
    sheet.className = "pdf-sheet";
    sheet.setAttribute("aria-hidden", "true");
    sheet.innerHTML =
      '<div class="pdf-top">' +
        '<div class="pdf-brand"><img src="' + LOGO_SRC + '" alt="베오방음 BEO SOUNDPROOF">' +
          '<p class="pdf-ttl">QUICK QUOTE · 빠른 견적 요약</p></div>' +
        '<div class="pdf-date">' + esc(ymd) + '<br>beosoundproof.com</div>' +
      '</div>' +
      '<h1 class="pdf-h1">' + esc(gradeName) + ' 방음부스 <span>' + esc(sizeTx) + '</span></h1>' +
      '<p class="pdf-lead">홈페이지 빠른 견적에서 고르신 사양과 예상 금액을 화면 그대로 정리한 요약입니다.</p>' +
      '<div class="pdf-sec"><p class="pdf-h">선택 사양</p>' +
        '<div class="pdf-grid">' + grid + '</div>' + wide + '</div>' +
      '<div class="pdf-sec"><p class="pdf-h">금액 내역 · 부가세 포함</p>' +
        '<table class="pdf-table">' + lineRows + '</table>' +
        (splitTx ? '<p class="pdf-alert">' + esc(splitTx) + '</p>' : '') +
        (bigTx ? '<p class="pdf-alert">' + esc(bigTx) + '</p>' : '') +
      '</div>' +
      '<div class="pdf-notes">' + noteHtml +
        '<br>이 요약은 화면에 표시된 예상 금액이며, 현장 조건과 사양을 확인한 뒤 최종 견적을 안내드립니다. 선택하신 값은 저장되지 않으니 문의 시 이 파일을 함께 보내 주세요.' +
      '</div>' +
      '<div class="pdf-foot">' +
        '<div><b>베오방음 BEO SOUNDPROOF</b><br>대표 이시영 · 사업자등록번호 412-29-01799<br>통신판매업 신고번호 제2026-경기김포-7317호</div>' +
        '<div class="r">전화 상담 <b>010-3001-5906</b> · 카카오톡 채널<br>경기 김포시 김포한강10로133번길 127, 530-AC06호 (구래동)<br>danielee96@naver.com</div>' +
      '</div>';

    return { el: sheet, gradeName: gradeName, size: (sizeTx || "").replace(/[\s,]/g, "").replace("mm", "").replace("×", "x"), fileDate: fileDate };
  }

  function waitForLogo(sheet) {
    var img = sheet.querySelector("img");
    if (!img || img.complete) return Promise.resolve();
    return new Promise(function (resolve) {
      img.onload = resolve;
      img.onerror = resolve;
      setTimeout(resolve, 2500);
    });
  }

  function stashSheet(sheet) {
    var stash = document.getElementById("pdf-stash");
    if (!stash) {
      stash = document.createElement("div");
      stash.id = "pdf-stash";
      stash.className = "pdf-stash";
      stash.setAttribute("aria-hidden", "true");
      document.body.appendChild(stash);
    }
    stash.appendChild(sheet);
  }

  function runPrintFallback(sheet, keepMessage) {
    if (sheet.parentNode) sheet.parentNode.removeChild(sheet);
    document.body.appendChild(sheet);
    document.body.classList.add("pdf-printing");
    var cleaned = false;
    function cleanup() {
      if (cleaned) return; cleaned = true;
      document.body.classList.remove("pdf-printing");
      if (sheet.parentNode) sheet.parentNode.removeChild(sheet);
      window.removeEventListener("afterprint", cleanup);
    }
    window.addEventListener("afterprint", cleanup);
    say(keepMessage || "인쇄 창이 열리면 대상에서 'PDF로 저장'을 골라 주세요.");
    try { window.print(); } catch (e) {}
    setTimeout(cleanup, 120000);
  }

  function makePdf() {
    if (busy) return;
    var built = buildSheet();
    if (!built) { say("등급과 규격을 먼저 골라 주세요."); return; }
    var sheet = built.el;
    busy = true; setBusy(true); say("PDF를 준비하고 있어요…");
    stashSheet(sheet);

    waitForLogo(sheet).then(function () {
      return ensureLib();
    }).then(function (html2pdf) {
      var fname = "베오방음_빠른견적_" + built.gradeName + "_" + (built.size || "") + "_" + built.fileDate + ".pdf";
      return html2pdf().set({
        margin: [10, 0, 10, 0],
        filename: fname,
        image: { type: "jpeg", quality: 0.96 },
        html2canvas: { scale: 3, useCORS: true, backgroundColor: "#ffffff", logging: false, scrollX: 0, scrollY: 0 },
        jsPDF: { unit: "mm", format: "a4", orientation: "portrait" },
        pagebreak: { mode: ["css"] }
      }).from(sheet).save();
    }).then(function () {
      say("PDF 파일을 저장했어요. 다운로드 폴더에서 확인해 주세요.");
    }).catch(function () {
      runPrintFallback(sheet, "PDF 모듈을 불러오지 못해 인쇄 창으로 열었어요. 대상에서 'PDF로 저장'을 골라 주세요.");
    }).then(function () {
      busy = false; setBusy(false);
      if (sheet.parentNode && !document.body.classList.contains("pdf-printing")) sheet.parentNode.removeChild(sheet);
    });
  }

  Array.prototype.forEach.call(btns, function (b) {
    b.addEventListener("click", function (e) { e.preventDefault(); makePdf(); });
  });
})();
