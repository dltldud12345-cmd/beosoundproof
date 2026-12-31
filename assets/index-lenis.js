
/* ============ 2026-12-23 · Lenis 1.3.32 — PC 휠만 부드럽게 · 아이패드·모바일 터치는 네이티브 유지 ============ */
(function(){
  "use strict";
  function initLenis(){
    if (window.__lenis || typeof window.Lenis !== "function") return;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var lenis = new window.Lenis({
      autoRaf: true,
      smoothWheel: true,
      syncTouch: false
    });
    window.__lenis = lenis;
    if (document.body.classList.contains("menu-open")) lenis.stop();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initLenis);
  else initLenis();
  window.addEventListener("load", initLenis);
})();
