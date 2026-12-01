/* ==========================================================================
   BEO ATELIER 서브페이지 공통 스크립트 (2026-12-02)
   · 헤더 스크롤 상태(60px 유리 바) · 상단 진행선 · 모바일 드로어
   · 이 파일을 지워도 페이지 기능(견적·3D)은 그대로 동작합니다.
   ========================================================================== */
(function () {
  "use strict";
  var head = document.querySelector(".site-head");
  if (!head) return;
  var burger = document.getElementById("burger");
  var drawer = document.getElementById("drawer");
  var prog = document.getElementById("progress");

  function onScroll() {
    var y = window.pageYOffset || document.documentElement.scrollTop || 0;
    head.classList.toggle("is-scrolled", y > 8);
    if (prog) {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      prog.style.width = (h > 0 ? Math.min(100, (y / h) * 100) : 0) + "%";
      prog.classList.toggle("on", y > 8);
    }
  }
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);

  function setOpen(open) {
    if (!drawer || !burger) return;
    drawer.classList.toggle("open", open);
    burger.setAttribute("aria-expanded", open ? "true" : "false");
    burger.setAttribute("aria-label", open ? "메뉴 닫기" : "메뉴 열기");
    document.documentElement.classList.toggle("drawer-open", open);
  }
  if (burger) {
    burger.addEventListener("click", function () {
      setOpen(burger.getAttribute("aria-expanded") !== "true");
    });
  }
  if (drawer) {
    drawer.addEventListener("click", function (e) {
      if (e.target.closest("a")) setOpen(false);
    });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") setOpen(false);
  });
  window.addEventListener("resize", function () {
    if (window.innerWidth > 980) setOpen(false);
  });
})();
