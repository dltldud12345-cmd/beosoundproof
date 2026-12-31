
/* ===== GA4 form_start — 첫 입력이 시작된 순간 1회 (2026-12-18) =====
   generate_lead(제출)만 있어서 "폼을 열었는데 아무것도 안 쓴 사람"과
   "쓰다가 멈춘 사람"이 구분되지 않았다. 성함·연락처·칩 선택 어느 것이든
   처음 닿는 순간 form_start 를 1회 보내고, 무엇부터 건드렸는지 first_field 로 남긴다.
   · 허니팟(hp-field)은 봇 전용이라 세지 않는다.
   · 내부 트래픽은 GA4 속성 IP 규칙 + 필터가 거르므로 traffic_type 을 붙이지 않는다. */
(function () {
  "use strict";
  var form = document.getElementById("q-form");
  if (!form || !window.dataLayer) return;
  var fired = false;
  function send(field) {
    if (fired) return;
    fired = true;
    var from = "direct";
    try {
      var q = new URLSearchParams(location.search);
      from = q.get("from") || q.get("src") || "direct";
    } catch (e) {}
    if (window.gtag) {
      window.gtag("event", "form_start", {
        form_id: "quote_new_booth",
        form_variant: "quote",
        first_field: field || "unknown",
        entry_from: from,
        viewport_w: window.innerWidth
      });
    }
  }
  function onFirst(ev) {
    var t = ev && ev.target;
    if (!t) return;
    if (t.id === "hp-field" || t.name === "company_website") return;
    var field = t.id || t.name || t.tagName.toLowerCase();
    if (!ev.isTrusted && t.name === "grade") field = "use_button";
    send(field);
  }
  form.addEventListener("focusin", onFirst, true);
  form.addEventListener("input", onFirst, true);
  form.addEventListener("change", onFirst, true);
})();
