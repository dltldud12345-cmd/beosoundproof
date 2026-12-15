/* ==========================================================================
   BEO SOUNDPROOF — 고른 사양 → 착수 계약금 주문서(checkout.html) 연결
   --------------------------------------------------------------------------
   2026-12-16 대표 지시: "3D 시뮬레이터에서 고른 사양·금액이 그대로 주문서
   착수 계약금 결제로 이어지게" · "신규 간편견적(quote.html)도 같이".

   페이지는 셋(configurator.html · quote.html · offer-beta.html)인데 주소에
   실리는 이름은 한 곳에서만 정합니다. 한 페이지에서 이름을 바꾸면 주문서가
   못 읽는 일이 생기므로, 파라미터 이름·계약금 표·저장 키를 이 파일 하나에 둡니다.

   넘기는 값
     · 주소     ?from=3d|quote|offer & tier=ss|ssp|db & w= & d= & h= & total= & dep=
                → 주소만 복사해도 등급·규격·금액이 그대로 복원됩니다.
     · 저장소   sessionStorage 'beo_checkout_spec_v1'
                → 옵션 이름 목록(chips)·돌아갈 링크까지. 같은 탭에서만 쓰이고
                  3시간이 지난 값은 주문서가 무시합니다(다른 날 옛 구성 방지).

   쓰는 법
     window.BEO_CHECKOUT.url({ from:'3d', tier:'ss', w:1500, d:1800, h:2280,
                               total:3100000, chips:[...], back:'configurator.html?…' })
   ========================================================================== */
(function () {
  "use strict";

  /* 규격별 착수 계약금 (부가세 포함) — checkout.html 의 상품 카드·약관과 같은 값 */
  var DEPOSIT = { ss: 1500000, ssp: 2000000, db: 2500000 };
  var TIER_NAME = { ss: "슈퍼싱글", ssp: "슈퍼싱글 플러스", db: "더블" };
  var TIER_LABEL = { "3d": "3D 시뮬레이터", quote: "간편 견적", offer: "맞춤 견적 제안" };

  var FILE = "checkout.html";
  var KEY = "beo_checkout_spec_v1";
  var TTL = 1000 * 60 * 180;          // 3시간

  function num(v) {
    var n = Math.round(Number(String(v == null ? "" : v).replace(/[^0-9.-]/g, "")));
    return isFinite(n) && n > 0 ? n : 0;
  }
  function tierOf(v) { return DEPOSIT[v] ? v : "ss"; }
  function depositOf(v) { return DEPOSIT[tierOf(v)]; }
  function fromOf(v) { return TIER_LABEL[v] ? v : "3d"; }

  /* 넘길 값 정리 — 숫자는 반올림, 등급은 셋 중 하나로, 옵션 이름은 8개까지 */
  function normalize(spec) {
    spec = spec || {};
    var tier = tierOf(spec.tier);
    var w = num(spec.w), d = num(spec.d), h = num(spec.h);
    var total = num(spec.total);
    var dep = num(spec.dep) || depositOf(tier);
    var chips = Array.isArray(spec.chips)
      ? spec.chips.filter(function (t) { return t && String(t).trim(); }).slice(0, 8).map(String)
      : [];
    return {
      v: 1,
      from: fromOf(spec.from),
      tier: tier,
      tierName: TIER_NAME[tier],
      w: w, d: d, h: h,
      total: total,
      dep: dep,
      balance: total ? Math.max(0, total - dep) : 0,
      chips: chips,
      back: String(spec.back || "")
    };
  }

  /* 주소 파라미터 — 이름은 여기서만 정한다 */
  function query(spec) {
    var s = normalize(spec);
    var q = new URLSearchParams();
    q.set("from", s.from);
    q.set("tier", s.tier);
    if (s.w) q.set("w", String(s.w));
    if (s.d) q.set("d", String(s.d));
    if (s.h) q.set("h", String(s.h));
    if (s.total) q.set("total", String(s.total));
    q.set("dep", String(s.dep));
    return q.toString();
  }

  /* 같은 탭 저장 — 주소가 잘리거나 옵션 이름이 길어도 카드가 온전히 뜨게 */
  function save(spec) {
    var s = normalize(spec);
    s.ts = Date.now();
    try { sessionStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { /* 저장이 막혀도 주소로 넘어간다 */ }
    return s;
  }

  function url(spec) {
    save(spec);
    return FILE + "?" + query(spec);
  }

  window.BEO_CHECKOUT = {
    DEPOSIT: DEPOSIT,
    TIER_NAME: TIER_NAME,
    TIER_LABEL: TIER_LABEL,
    FILE: FILE,
    KEY: KEY,
    TTL: TTL,
    depositOf: depositOf,
    tierOf: tierOf,
    normalize: normalize,
    query: query,
    save: save,
    url: url
  };
})();
