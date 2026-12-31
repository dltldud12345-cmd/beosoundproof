/* =========================================================================
   BEO SOUNDPROOF — 운송 5구간 · 전국 지역명 → 구간  (단일 소스)
   -------------------------------------------------------------------------
   admin.html · quote.html · quote-beta.html · configurator-beta.html 이
   이 파일 하나만 본다. 지역을 추가·이동할 때는 여기만 고치면 된다.

   · SHIP   : 운송 5구간 (김포 구래동 출발 편도 도로 거리 기준 · 2026-12-09 재분류)
   · REGIONS: 시·군·구 이름 → 구간 키

   2026-12-09 — 원거리 옵션을 대구 외 권역까지 확대하고, 지역명으로 바로 구간이 나오게 정리.
   김포시 구래동 출발 편도 실측(TMAP)으로 중거리에 몰려 있던 전북·경북·강원 남부·
   충남 남부를 원거리(220km~)로 올렸다. 초원거리는 광주·전남·경남·부산·울산·제주 그대로.
   ========================================================================= */
(function (root) {
  "use strict";

  /* ---- [1] 운송 5구간 -------------------------------------------------- */
  /*  k 구간 키 · l 이름 · d 거리 · t 대표 지역 · add 추가금(원, 부가세 포함)
      금액은 각 구간의 add 하나만 바꾸면 견적·관리자·3D 가 함께 따라간다. */
  var SHIP = [
    { k: "metro", l: "수도권",   d: "~60km",     t: "서울·인천·경기",             add: 0 },
    { k: "near",  l: "근거리",   d: "60~130km",  t: "천안·춘천·충북",             add: 200000 },
    { k: "mid",   l: "중거리",   d: "130~220km", t: "대전·충남·강원 영서",         add: 300000 },
    { k: "far",   l: "원거리",   d: "220~300km", t: "전주·구미·대구·포항",         add: 400000 },
    { k: "far2",  l: "초원거리", d: "300km~",    t: "광주·전남·경남·부산·울산",     add: 500000 }
  ];

  /* ---- [2] 전국 시·군·구 → 구간 --------------------------------------- */
  /*  같은 이름이 둘 이상이면(고성·광주) 긴 이름이 이긴다:
      "강원 고성"·"경남 고성"처럼 적으면 정확히 잡히고, 그냥 "고성"이면 두 곳을 안내만 한다. */
  var REGIONS = [
    /* ---- 수도권 (~60km) ---- */
    { n: "서울", k: "metro" }, { n: "종로", k: "metro" }, { n: "중구", k: "metro" }, { n: "용산", k: "metro" },
    { n: "성동", k: "metro" }, { n: "광진", k: "metro" }, { n: "동대문", k: "metro" }, { n: "중랑", k: "metro" },
    { n: "성북", k: "metro" }, { n: "강북", k: "metro" }, { n: "도봉", k: "metro" }, { n: "노원", k: "metro" },
    { n: "은평", k: "metro" }, { n: "서대문", k: "metro" }, { n: "마포", k: "metro" }, { n: "양천", k: "metro" },
    { n: "강서", k: "metro" }, { n: "구로", k: "metro" }, { n: "금천", k: "metro" }, { n: "영등포", k: "metro" },
    { n: "동작", k: "metro" }, { n: "관악", k: "metro" }, { n: "서초", k: "metro" }, { n: "강남", k: "metro" },
    { n: "송파", k: "metro" }, { n: "강동", k: "metro" },
    { n: "인천", k: "metro" }, { n: "계양", k: "metro" }, { n: "부평", k: "metro" }, { n: "연수", k: "metro" },
    { n: "남동", k: "metro" }, { n: "미추홀", k: "metro" }, { n: "강화", k: "metro" }, { n: "옹진", k: "metro" },
    { n: "경기", k: "metro" }, { n: "김포", k: "metro" }, { n: "부천", k: "metro" }, { n: "고양", k: "metro" },
    { n: "일산", k: "metro" }, { n: "파주", k: "metro" }, { n: "수원", k: "metro" }, { n: "성남", k: "metro" },
    { n: "분당", k: "metro" }, { n: "판교", k: "metro" }, { n: "안양", k: "metro" }, { n: "안산", k: "metro" },
    { n: "시흥", k: "metro" }, { n: "광명", k: "metro" }, { n: "군포", k: "metro" }, { n: "과천", k: "metro" },
    { n: "구리", k: "metro" }, { n: "남양주", k: "metro" }, { n: "의정부", k: "metro" }, { n: "용인", k: "metro" },
    { n: "수지", k: "metro" }, { n: "화성", k: "metro" }, { n: "평택", k: "metro" }, { n: "오산", k: "metro" },
    { n: "이천", k: "metro" }, { n: "안성", k: "metro" }, { n: "포천", k: "metro" }, { n: "양주", k: "metro" },
    { n: "동두천", k: "metro" }, { n: "여주", k: "metro" }, { n: "연천", k: "metro" }, { n: "가평", k: "metro" },
    { n: "양평", k: "metro" }, { n: "하남", k: "metro" }, { n: "광주시", k: "metro" },
    /* 경기도 광주 — 광주광역시와 이름이 같아 "경기(도) 광주"로 적힌 건을 먼저 잡아 둔다 */
    { n: "경기도광주", k: "metro" }, { n: "경기광주", k: "metro" },

    /* ---- 근거리 (60~130km) — 충북·천안·아산·강원 영서 ---- */
    { n: "충북", k: "near" }, { n: "청주", k: "near" }, { n: "충주", k: "near" }, { n: "제천", k: "near" },
    { n: "음성", k: "near" }, { n: "진천", k: "near" }, { n: "괴산", k: "near" }, { n: "증평", k: "near" },
    { n: "단양", k: "near" }, { n: "보은", k: "near" }, { n: "옥천", k: "near" }, { n: "영동", k: "near" },
    { n: "천안", k: "near" }, { n: "아산", k: "near" },
    { n: "강원", k: "near" }, { n: "춘천", k: "near" }, { n: "원주", k: "near" }, { n: "홍천", k: "near" },
    { n: "횡성", k: "near" }, { n: "화천", k: "near" }, { n: "양구", k: "near" }, { n: "인제", k: "near" },
    { n: "철원", k: "near" },

    /* ---- 중거리 (130~220km) — 충남·대전·세종·강원 영서 남부 ---- */
    { n: "충남", k: "mid" }, { n: "대전", k: "mid" }, { n: "세종", k: "mid" }, { n: "공주", k: "mid" },
    { n: "논산", k: "mid" }, { n: "계룡", k: "mid" }, { n: "당진", k: "mid" }, { n: "서산", k: "mid" },
    { n: "보령", k: "mid" }, { n: "홍성", k: "mid" }, { n: "예산", k: "mid" }, { n: "부여", k: "mid" },
    { n: "청양", k: "mid" }, { n: "태안", k: "mid" },
    { n: "평창", k: "mid" }, { n: "영월", k: "mid" },

    /* ---- 원거리 (220~300km) — 전북·경북·강원 남부·충남 남부 (2026-12-09 재분류) ---- */
    /* 충남 남부 — 실측 김포 구래동 220~230km */
    { n: "서천", k: "far" }, { n: "금산", k: "far" },
    /* 전북 — 실측 223~311km */
    { n: "전북", k: "far" }, { n: "전주", k: "far" }, { n: "익산", k: "far" }, { n: "군산", k: "far" },
    { n: "정읍", k: "far" }, { n: "남원", k: "far" }, { n: "김제", k: "far" }, { n: "완주", k: "far" },
    { n: "무주", k: "far" }, { n: "진안", k: "far" }, { n: "장수", k: "far" }, { n: "임실", k: "far" },
    { n: "순창", k: "far" }, { n: "고창", k: "far" }, { n: "부안", k: "far" },
    /* 경북 — 실측 225~376km (대구 포함) */
    { n: "경북", k: "far" }, { n: "대구", k: "far" }, { n: "포항", k: "far" }, { n: "구미", k: "far" },
    { n: "안동", k: "far" }, { n: "경주", k: "far" }, { n: "김천", k: "far" }, { n: "영주", k: "far" },
    { n: "상주", k: "far" }, { n: "영천", k: "far" }, { n: "경산", k: "far" }, { n: "문경", k: "far" },
    { n: "의성", k: "far" }, { n: "청송", k: "far" }, { n: "영양", k: "far" }, { n: "영덕", k: "far" },
    { n: "청도", k: "far" }, { n: "고령", k: "far" }, { n: "성주", k: "far" }, { n: "칠곡", k: "far" },
    { n: "예천", k: "far" }, { n: "봉화", k: "far" }, { n: "울진", k: "far" },
    /* 강원 남부·영동 — 실측 233~311km */
    { n: "강릉", k: "far" }, { n: "속초", k: "far" }, { n: "양양", k: "far" }, { n: "동해", k: "far" },
    { n: "삼척", k: "far" }, { n: "태백", k: "far" }, { n: "정선", k: "far" }, { n: "강원고성", k: "far" },

    /* ---- 초원거리 (300km~) — 광주·전남·경남·부산·울산 / 제주·도서는 별도 협의 ---- */
    { n: "광주", k: "far2" }, { n: "전남", k: "far2" }, { n: "목포", k: "far2" }, { n: "여수", k: "far2" },
    { n: "순천", k: "far2" }, { n: "나주", k: "far2" }, { n: "광양", k: "far2" }, { n: "담양", k: "far2" },
    { n: "곡성", k: "far2" }, { n: "구례", k: "far2" }, { n: "고흥", k: "far2" }, { n: "보성", k: "far2" },
    { n: "화순", k: "far2" }, { n: "장흥", k: "far2" }, { n: "강진", k: "far2" }, { n: "해남", k: "far2" },
    { n: "영암", k: "far2" }, { n: "무안", k: "far2" }, { n: "함평", k: "far2" }, { n: "영광", k: "far2" },
    { n: "장성", k: "far2" }, { n: "완도", k: "far2" }, { n: "진도", k: "far2" }, { n: "신안", k: "far2" },
    { n: "경남", k: "far2" }, { n: "부산", k: "far2" }, { n: "울산", k: "far2" }, { n: "창원", k: "far2" },
    { n: "김해", k: "far2" }, { n: "진주", k: "far2" }, { n: "양산", k: "far2" }, { n: "거제", k: "far2" },
    { n: "통영", k: "far2" }, { n: "사천", k: "far2" }, { n: "밀양", k: "far2" }, { n: "함안", k: "far2" },
    { n: "거창", k: "far2" }, { n: "합천", k: "far2" }, { n: "창녕", k: "far2" }, { n: "남해", k: "far2" },
    { n: "하동", k: "far2" }, { n: "산청", k: "far2" }, { n: "함양", k: "far2" }, { n: "의령", k: "far2" },
    { n: "경남고성", k: "far2" }, { n: "고성", k: "far" }, { n: "고성", k: "far2" },
    { n: "울릉", k: "far2" },
    { n: "제주", k: "far2" }, { n: "서귀포", k: "far2" }
  ];

  /* 도·광역시 이름 — 시·군 이름이 같이 적혀 있으면 시·군 쪽을 따른다("충남 천안" → 천안 근거리) */
  var PROV = {
    서울: 1, 경기: 1, 인천: 1, 강원: 1, 충북: 1, 충남: 1, 전북: 1, 전남: 1, 경북: 1, 경남: 1,
    제주: 1, 부산: 1, 대구: 1, 광주: 1, 대전: 1, 울산: 1, 세종: 1
  };
  /* 광역시 — "부산 중구"·"부산 강서구"처럼 같은 이름의 구·동(서울 중구·강서구)에 밀리지 않게 */
  var METRO_CITY = { 서울: 1, 부산: 1, 대구: 1, 인천: 1, 광주: 1, 대전: 1, 울산: 1 };
  /* 접수 폼(라이브 빠른 견적)이 보내는 구간 이름 → 구간 키 */
  var SHIP_LABEL = { "수도권": "metro", "근거리": "near", "중거리": "mid", "원거리": "far", "초원거리": "far2" };
  /* 제주·울릉 등 배·항공으로만 닿는 곳 — 금액은 구간표를 쓰되 별도 협의를 함께 안내한다 */
  var ISLAND = ["제주", "서귀포", "울릉"];

  function norm(s) { return String(s == null ? "" : s).replace(/[\s\-.,()]/g, ""); }

  function shipOf(k) {
    for (var i = 0; i < SHIP.length; i++) { if (SHIP[i].k === k) return SHIP[i]; }
    return null;
  }
  function labelToKey(l) { return SHIP_LABEL[l] || ""; }
  function isIsland(q) {
    var t = norm(q);
    for (var i = 0; i < ISLAND.length; i++) { if (t.indexOf(ISLAND[i]) !== -1) return true; }
    return false;
  }
  function addText(add) { return add ? "+" + Number(add).toLocaleString("ko-KR") + "원" : "포함"; }
  function addShort(add) { return add ? "+" + Math.round(add / 10000) + "만" : "+0"; }

  /* 지역 이름 하나 → 구간. 긴 이름·시·군 이름이 이기고(광주시 vs 광주), 구간이 갈리면 안내만 한다(고성). */
  function findOne(q) {
    var t = norm(q);
    if (!t) return { k: "", msg: "" };
    var hits = [];
    REGIONS.forEach(function (x) {
      var n = norm(x.n);
      if (n && t.indexOf(n) !== -1) hits.push(x);
    });
    if (!hits.length) return { k: "", msg: "‘" + q + "’ 지역을 찾지 못했습니다 — 시·군 이름으로 적거나 운송비를 직접 입력하세요." };
    var city = hits.filter(function (x) { return !PROV[norm(x.n)]; });
    var metro = hits.filter(function (x) { return METRO_CITY[norm(x.n)]; });
    var pool = metro.length
      ? hits.filter(function (x) { return METRO_CITY[norm(x.n)] || !PROV[norm(x.n)]; })
      : (city.length ? city : hits);
    var best = 0;
    pool.forEach(function (x) { best = Math.max(best, norm(x.n).length); });
    hits = pool.filter(function (x) { return norm(x.n).length === best; });
    /* 같은 길이면 주소에서 먼저 나온 이름을 따른다 — "경남 창원시 상남동"의 ‘남동’(인천)처럼
       동 이름에 섞인 다른 시·구 이름에 밀리지 않게. 같은 자리에서 갈리면(고성) 그대로 안내만 한다. */
    if (hits.length > 1) {
      var firstAt = Infinity;
      hits.forEach(function (x) { var i = t.indexOf(norm(x.n)); if (i >= 0 && i < firstAt) firstAt = i; });
      var atFirst = hits.filter(function (x) { return t.indexOf(norm(x.n)) === firstAt; });
      if (atFirst.length) hits = atFirst;
    }
    var ks = hits.map(function (x) { return x.k; }).filter(function (k, i, arr) { return arr.indexOf(k) === i; });
    if (ks.length > 1) {
      var amb = {};
      hits.forEach(function (x) { amb[norm(x.n)] = 1; });
      return {
        k: "", amb: true,
        msg: "이 이름은 두 곳 이상이라 임의로 고르지 않았습니다 — 도·시 이름을 함께 적어 주세요 (예: 강원 고성 / 경남 고성)."
      };
    }
    return { k: ks[0], msg: "" };
  }

  /* 한 줄 안내 — "구미 → 원거리(220~300km · +400,000원)" */
  function line(k, q) {
    var row = shipOf(k);
    if (!row) return "";
    var head = q ? norm(q) === norm(row.l) ? "" : String(q).trim() + " → " : "";
    return head + row.l + "(" + row.d + " · " + addText(row.add) + ")" +
      (isIsland(q) ? " · 제주·도서는 별도 협의" : "");
  }

  /* 지역 입력 → 운송 구간. 라이브 접수 폼·견적서는 "지역 구분 · 주소" 형태로 저장되므로
     (예: "충청·강원·지방 · 부산 해운대" · "초원거리 · 광주 북구") 뒤쪽 실제 주소부터 본다 —
     앞의 지역 구분(충청·강원·지방)이 주소의 구간을 덮어쓰지 않게. 한 덩이라면 그대로 찾는다. */
  function find(q) {
    var s = String(q || "");
    var parts = s.split(/[·ㆍ|\/]/).map(function (x) { return x.trim(); }).filter(Boolean);
    if (parts.length > 1) {
      for (var i = parts.length - 1; i >= 0; i--) {
        var r = findOne(parts[i]);
        if (r.k || r.amb) return { k: r.k, amb: !!r.amb, msg: r.msg || (r.k ? line(r.k, parts[i]) : "") };
      }
    }
    for (var m = 0; m < parts.length; m++) {
      var lk = SHIP_LABEL[parts[m]];
      if (lk) return { k: lk, msg: line(lk, "") };
    }
    var one = findOne(s);
    return { k: one.k, amb: !!one.amb, msg: one.msg || (one.k ? line(one.k, s) : "") };
  }

  /* 검색창 datalist — 같은 이름은 한 번만 */
  function datalist() {
    var seen = {};
    return REGIONS.filter(function (x) { if (seen[x.n]) return false; seen[x.n] = 1; return true; });
  }

  var api = {
    SHIP: SHIP, REGIONS: REGIONS, SHIP_LABEL: SHIP_LABEL,
    shipOf: shipOf, labelToKey: labelToKey, isIsland: isIsland,
    addText: addText, addShort: addShort,
    find: find, findOne: findOne, line: line, datalist: datalist, norm: norm
  };
  root.BEO_REGIONS = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
