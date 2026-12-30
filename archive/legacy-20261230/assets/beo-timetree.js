/* =========================================================================
   BEO SOUNDPROOF — 이전설치 참고 기준가 (타임트리 '인투더박스' 2026년 중앙값)
   -------------------------------------------------------------------------
   admin.html · relocation-admin.html 이 이 파일 하나만 본다.

   근거: deliverables/2026-12-11-timetree-relocation-avg/REPORT.md §12
     · 2025-02~2026-12 이전설치 192건 전수 분석
     · 2026년 중앙값이 2025년과 같거나 조금 낮다 → 올해 인상 근거 없음
     · 값을 정하는 것은 면적(㎡) 하나 — 등급(싱글/더블) 이름보다 정확하다
     · 거리는 130km까지 사실상 무가산, 그 위로만 가산

   기준가 = 크기(㎡) 기준가 + 이전설치 전용 거리 가산
     크기 기준가(수도권 · 2026 중앙값)   S 60 · M 75 · L 100 · XL 155 (만 원)
     거리 가산(신규 설치 5구간표와 완전히 분리)
       ~130km +0 · 130~220km +20 · 220~300km +30 · 300km~ +40 (만 원)
     → REPORT 표의 '중거리' 열 = 기준가+20, '장거리' 열 = 기준가+35.
        실제 적용은 위 4단계 가산을 쓴다(220~300km는 +30이 실측에 더 가깝다).

   하한 가드 — 실측에서 이 아래로는 내려가지 않았다
     같은 방·같은 층 45만 · 일반 최저 55만 · 같은 단지(같은 지역) 60만

   ⚠ 이 값은 관리자 화면 전용이다. 고객 화면(relocation.html)에는 절대 내보내지 않는다.
   ========================================================================= */
(function (root) {
  "use strict";

  /* ---- [1] 크기 기준가 (2026년 중앙값 · 만 원) ------------------------- */
  var SIZES = [
    { k: "S",  label: "S",  range: "~2.5㎡",   max: 2.5,      base: 60,  n: "n=27" },
    { k: "M",  label: "M",  range: "2.5~3.5㎡", max: 3.5,     base: 75,  n: "n=31" },
    { k: "L",  label: "L",  range: "3.5~5㎡",  max: 5,        base: 100, n: "n=21" },
    { k: "XL", label: "XL", range: "5㎡~",     max: Infinity, base: 155, n: "n=16" }
  ];

  /* ---- [2] 이전설치 전용 거리 가산 (만 원) ----------------------------- */
  /* BEO_REGIONS 구간 키 5개를 이전설치 실측 4단계로 다시 묶는다. */
  var BAND = {
    metro: { add: 0,  rank: 0, label: "수도권(~130km)",     short: "수도권" },
    near:  { add: 0,  rank: 0, label: "수도권(~130km)",     short: "수도권" },
    mid:   { add: 20, rank: 1, label: "중거리(130~220km)",  short: "중거리" },
    far:   { add: 30, rank: 2, label: "장거리(220~300km)",  short: "장거리" },
    far2:  { add: 40, rank: 3, label: "초원거리(300km~)",   short: "초원거리" }
  };

  /* ---- [3] 하한 가드 (만 원) ------------------------------------------ */
  var FLOOR = { room: 45, general: 55, complex: 60 };

  /* REPORT §12-1 표 — 배지 설명(title)에 그대로 보여 준다 */
  var TABLE = {
    S:  [60, 80, 95],
    M:  [75, 95, 110],
    L:  [100, 120, 135],
    XL: [155, 175, 190]
  };
  var TABLE_HEAD = ["수도권(~80km)", "중거리(80~220km)", "장거리(220km~)"];

  function norm(s) { return String(s == null ? "" : s).replace(/[\s\-.,()]/g, ""); }

  /* 가로·세로(mm) → ㎡. 외곽 치수 기준(REPORT와 같은 기준). 없으면 0 */
  function areaOf(w, d) {
    var W = Number(w) || 0, D = Number(d) || 0;
    if (W <= 0 || D <= 0) return 0;
    return Math.round((W / 1000) * (D / 1000) * 100) / 100;
  }
  function sizeOf(m2) {
    var a = Number(m2) || 0;
    if (a <= 0) return null;
    for (var i = 0; i < SIZES.length; i++) { if (a <= SIZES[i].max) return SIZES[i]; }
    return SIZES[SIZES.length - 1];
  }

  /* 지역 문자열 → 운송 구간 키 (ps-regions.js 단일 소스). 모르면 "" */
  function segOf(text) {
    var R = root.BEO_REGIONS;
    if (!R || !text) return "";
    try { return R.find(String(text)).k || ""; } catch (e) { return ""; }
  }

  /* 해체지·설치지 중 먼 쪽을 거리 기준으로 쓴다 */
  function bandOf(fromRegion, toRegion) {
    var a = BAND[segOf(fromRegion)] || null;
    var b = BAND[segOf(toRegion)] || null;
    if (!a && !b) return null;
    if (!a) return b;
    if (!b) return a;
    return a.rank >= b.rank ? a : b;
  }

  /* 하한 — 같은 지역(같은 단지) 60 · 같은 층 45 · 그 밖 55.
     from/to 지역이 같고 층 표기가 다르면 55, 층까지 같으면 45. */
  function floorOf(fromRegion, toRegion, fromFloor, toFloor) {
    var same = norm(fromRegion) && norm(fromRegion) === norm(toRegion);
    if (!same) return { v: FLOOR.general, label: "일반 최저" };
    var f1 = norm(fromFloor), f2 = norm(toFloor);
    if (!f1 && !f2) return { v: FLOOR.complex, label: "같은 단지" };
    if (f1 && f2 && f1 === f2) return { v: FLOOR.room, label: "같은 방·같은 층" };
    if (f1 && f2) return { v: FLOOR.general, label: "일반 최저" };
    return { v: FLOOR.complex, label: "같은 단지" };
  }

  /* 메인 — 이전설치 참고가
     o = { w, d, from, to, fromFloor, toFloor }  (mm · 지역 문자열)
     → { amount(만 원), size, band, floor, floored, title, short } 또는 null */
  function ref(o) {
    o = o || {};
    var m2 = areaOf(o.w, o.d);
    var size = sizeOf(m2);
    if (!size) return null;
    var band = bandOf(o.from, o.to);
    var add = band ? band.add : 0;
    var raw = size.base + add;
    var fl = floorOf(o.from, o.to, o.fromFloor, o.toFloor);
    var amount = Math.max(raw, fl.v);
    var floored = amount > raw;
    var row = TABLE[size.k] || [];
    var title = "타임트리 2026년 중앙값 · " + size.k + "(" + size.range + ") " + size.n
      + "\n표: " + TABLE_HEAD.map(function (h, i) { return h + " " + row[i] + "만"; }).join(" · ")
      + "\n적용: 기준 " + size.base + "만" + (add ? " + 거리 " + add + "만" : " (거리 가산 없음)")
      + (floored ? " → 하한 " + fl.v + "만 적용" : "")
      + "\n거리 미확인 시 수도권 기준으로 계산합니다.";
    return {
      m2: m2,
      amount: amount,
      raw: raw,
      size: size,
      band: band,
      bandUnknown: !band,
      floor: fl.v,
      floorLabel: fl.label,
      floored: floored,
      title: title,
      short: (band ? band.short + " " : "") + size.k + " · 참고 " + amount + "만 전후"
    };
  }

  /* 금액(만 원) → 원 */
  function won(amount) { return Math.round(Number(amount) || 0) * 10000; }

  /* 이전설치 건인지 — 판매·철거(철거만)는 참고가를 쓰지 않는다 */
  function applies(q, sale) {
    if (!q) return false;
    if (sale) return false;
    if (String(q.to_region || "").trim() === "철거만") return false;
    return areaOf(q.width_mm, q.depth_mm) > 0;
  }

  var api = {
    SIZES: SIZES, BAND: BAND, FLOOR: FLOOR, TABLE: TABLE, TABLE_HEAD: TABLE_HEAD,
    areaOf: areaOf, sizeOf: sizeOf, segOf: segOf, bandOf: bandOf, floorOf: floorOf,
    ref: ref, won: won, applies: applies
  };
  root.BEO_TIMETREE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
