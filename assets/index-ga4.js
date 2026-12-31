
/* ===== GA4 구간 도달(home_section_view) · CTA 클릭(cta_click) — index.html 과 같은 기준 =====
   · index.html 의 home_section_view 와 같은 파라미터(section_id · section_name · page_id · view_order · elapsed_ms · spa_path)를 보낸다.
     page_id 는 "home" — 정식 홈과 같은 기준으로 쌓는다.
   · CTA 는 tel / quote / configurator / relocation / checkout / floorplan / kakao / smartstore / channel / formal_route 로 나눠 cta_click 하나로 쌓는다.
     GA4 관리자 > 맞춤 측정기준에 cta_type · section_id · placement 를 같은 이름으로 등록하면 보고서에 뜬다.
   · gtag.js 가 막혀(광고 차단) window.gtag 가 없어도 화면 동작은 그대로다. */
(function () {
  "use strict";
  if (!window.dataLayer) return;

  /* 구간 도달 — 화면 가운데 띠(위 15%~아래 30% 제외)에 처음 걸린 순간 1회 */
  if ("IntersectionObserver" in window) {
    var nodes = document.querySelectorAll("[data-ga-sec]");
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var seen = {}, order = 0;
    var nowMs = function () { return (window.performance && performance.now) ? performance.now() : Date.now(); };
    var fire = function (el) {
      var id = el.getAttribute("data-ga-sec");
      if (!id || seen[id]) return;
      seen[id] = 1; order += 1;
      if (!window.gtag) return;
      window.gtag("event", "home_section_view", {
        section_id: id,
        section_name: el.getAttribute("data-ga-name") || id,
        page_id: "home",
        view_order: order,
        elapsed_ms: Math.round(nowMs() - t0),
        spa_path: (location.hash || "#home"),
        viewport_w: window.innerWidth
      });
    };
    var io = new IntersectionObserver(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].isIntersecting) { fire(entries[i].target); io.unobserve(entries[i].target); }
      }
    }, { root: null, rootMargin: "-15% 0px -30% 0px", threshold: 0 });
    for (var i = 0; i < nodes.length; i++) io.observe(nodes[i]);
  }

  /* CTA 클릭 */
  document.addEventListener("click", function (e) {
    if (typeof window.gtag !== "function") return;
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var href = a.getAttribute("href") || "";
    var type = "";
    if (/^tel:/.test(href)) type = "tel";
    else if (href.indexOf("configurator") === 0) type = "configurator";
    else if (href.indexOf("quote.html") === 0) type = "quote";
    else if (href.indexOf("relocation.html") === 0) type = "relocation";
    else if (href.indexOf("checkout.html") === 0) type = "checkout";
    else if (href.indexOf("floorplan-beta.html") === 0) type = "floorplan";
    else if (href.indexOf("https://pf.kakao.com") === 0) type = "kakao";
    else if (href.indexOf("https://smartstore.naver.com") === 0) type = "smartstore";
    else if (/^https:\/\/(blog\.naver|www\.instagram|www\.youtube|www\.daangn|www\.soomgo|m\.bunjang)/.test(href)) type = "channel";
    else if (href.indexOf("index.html#") === 0) type = "formal_route";
    if (!type) return;
    var sec = a.closest("[data-ga-sec]");
    window.gtag("event", "cta_click", {
      cta_type: type,
      cta_href: href,
      cta_text: (a.textContent || "").replace(/\s+/g, " ").trim().slice(0, 60),
      section_id: sec ? sec.getAttribute("data-ga-sec") : "",
      placement: a.closest(".site-head") ? "header" : a.closest(".menu") ? "menu" : a.closest(".mbar") ? "mbar" : a.closest(".site-foot") ? "footer" : a.closest(".modal") ? "modal" : "body",
      page_id: "home"
    }, { transport_type: "beacon" });
  }, { passive: true });
})();
