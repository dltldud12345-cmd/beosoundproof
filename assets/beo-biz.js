/* =========================================================================
   BEO SOUNDPROOF — 사업자 표기 공용 스크립트
   -------------------------------------------------------------------------
   통신판매업 신고번호를 한 곳에서 관리합니다.
   · 신고번호가 확정되면 아래 reportNo 문자열만 채우면, 이 스크립트를 넣은
     모든 페이지의 [data-biz-report] 줄이 보이고 그 안의
     [data-biz-report-no] 자리에 신고번호가 들어갑니다.
   · 비어 있으면 아무것도 그리지 않습니다(빈 줄·미완성 표기 노출 없음).
   ========================================================================= */
(function () {
  "use strict";
  window.BEO_BIZ = window.BEO_BIZ || {
    reportNo: "제2026-경기김포-7317호",  /* 2026-12-15 김포시 신고·등록 (공정위 조회 확인) */
    reportAgency: "김포시청"
  };

  function render() {
    var no = String((window.BEO_BIZ && window.BEO_BIZ.reportNo) || "").trim();
    if (!no) return;
    var slots = document.querySelectorAll("[data-biz-report]");
    if (!slots.length) return;
    for (var i = 0; i < slots.length; i++) {
      var el = slots[i];
      var noEls = el.querySelectorAll("[data-biz-report-no]");
      if (noEls.length) {
        for (var j = 0; j < noEls.length; j++) noEls[j].textContent = no;
      } else {
        el.textContent = no;
      }
      el.style.display = "";
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", render);
  } else {
    render();
  }
})();
