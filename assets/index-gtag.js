
  (function () {
    var gtagLoading = false;
    function loadGtag() {
      if (gtagLoading) return;
      gtagLoading = true;
      var s = document.createElement("script");
      s.async = true;
      s.src = "https://www.googletagmanager.com/gtag/js?id=G-R6BJY75WQN";
      s.setAttribute("fetchpriority", "low");
      document.head.appendChild(s);
    }
    function scheduleGtag() {
      if (typeof requestIdleCallback === "function") requestIdleCallback(loadGtag, { timeout: 2500 });
      else setTimeout(loadGtag, 1200);
    }
    if (document.readyState === "complete") scheduleGtag();
    else window.addEventListener("load", scheduleGtag, { once: true });
    /* 탭을 닫거나 백그라운드로 가면 즉시 내려받아 page_view 가 빠지지 않게 한다 */
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden") loadGtag();
    });
  })();
