/* =========================================================================
   BEO SOUNDPROOF — 현장 날씨 예보 배지 (Open-Meteo · 무료 · 키 없음)
   -------------------------------------------------------------------------
   admin.html · relocation-admin.html 이 이 파일 하나만 본다.

   · 지역명(주소 문자열) → 위경도 매핑은 아래 COORD 표를 쓴다(외부 지오코딩 없음 —
     Open-Meteo 지오코딩은 '전주'를 평안북도로 돌려주는 식이라 쓰지 않는다).
   · 오늘~16일 뒤까지만 조회한다(API 제공 범위 — 오늘 포함 16일). 그 밖의 날짜는 조용히 건너뛴다.
   · 호출이 실패하거나 지역을 못 찾으면 아무것도 그리지 않는다 — 기존 화면을 깨뜨리지 않는다.
   · 좌표가 유효하지 않거나(누락·null·NaN·범위 초과) 응답이 400/429/5xx·JSON 파싱
     실패면 API를 부르지 않거나 '-'로 끝내고 배지를 숨긴다(콘솔 에러·빈칸 없음).
   · 2026-12-15: 조회는 forecast_days만 쓴다. start_date·end_date를 보내면 서버 허용 범위를
     조금만 넘어도 400이 나고 그 400은 브라우저 콘솔에 빨간 오류로 남았다(KST 00~09시 날짜
     경계 문제도 이것으로 사라졌다). 실패는 10분 동안 기억해 화면을 다시 그릴 때 같은
     요청을 반복하지 않는다.

   화면에 놓는 자리(값은 페이지가 채운다):
     <span data-wx-region="서울 송파구" data-wx-date="2026-12-13" data-wx-park="ground" hidden></span>
       data-wx-park : ground(지상 하차) | under(지하주차장) | ""(모름)

   배지 규칙 — 실무에서 바로 판단이 서는 선으로 잡았다
     · 눈(진눈깨비·소나기눈 포함) 예보 + 강수확률 50% 이상 → ❄️ 눈 예보 (n%)
     · 비 예보 + 강수확률 60% 이상                      → 🌧️ 비 예보 (n%)
     · 지상 하차(지하주차장 없음) + 위 예보             → ☔ 우천 시 지상 하차 경고
   ========================================================================= */
(function (root) {
  "use strict";

  /* ---- [1] 전국 시·군·구 대표 좌표 (위도,경도) ------------------------- */
  /*  값은 시·군·구청 부근의 대략 중심. 일 단위 강수 예보에는 이 정도면 충분하다. */
  var RAW =
    /* 서울 */
    "서울:37.5665,126.9780|종로:37.5735,126.9790|중구:37.5636,126.9970|용산:37.5326,126.9905" +
    "|성동:37.5633,127.0368|광진:37.5384,127.0823|동대문:37.5744,127.0396|중랑:37.6063,127.0925" +
    "|성북:37.5894,127.0167|강북:37.6396,127.0257|도봉:37.6688,127.0471|노원:37.6542,127.0568" +
    "|은평:37.6027,126.9291|서대문:37.5791,126.9368|마포:37.5663,126.9019|양천:37.5170,126.8664" +
    "|강서:37.5509,126.8495|구로:37.4954,126.8874|금천:37.4569,126.8955|영등포:37.5264,126.8962" +
    "|동작:37.5124,126.9393|관악:37.4784,126.9516|서초:37.4837,127.0324|강남:37.5172,127.0473" +
    "|송파:37.5145,127.1059|강동:37.5301,127.1238" +
    /* 인천 · 경기 */
    "|인천:37.4563,126.7052|계양:37.5374,126.7377|부평:37.5070,126.7218|연수:37.4102,126.6786" +
    "|남동:37.4468,126.7319|미추홀:37.4636,126.6503|강화:37.7466,126.4878|옹진:37.4466,126.6367" +
    "|경기:37.4138,127.5183|김포:37.6153,126.7156|부천:37.5034,126.7660|고양:37.6584,126.8320" +
    "|일산:37.6587,126.7707|파주:37.7599,126.7800|수원:37.2636,127.0286|성남:37.4200,127.1265" +
    "|분당:37.3597,127.1052|판교:37.3948,127.1112|안양:37.3943,126.9568|안산:37.3219,126.8309" +
    "|시흥:37.3800,126.8030|광명:37.4786,126.8644|군포:37.3614,126.9352|과천:37.4292,126.9876" +
    "|구리:37.5943,127.1296|남양주:37.6360,127.2165|의정부:37.7380,127.0337|용인:37.2411,127.1776" +
    "|수지:37.3223,127.0964|화성:37.1995,126.8312|평택:36.9921,127.1129|오산:37.1498,127.0772" +
    "|이천:37.2720,127.4350|안성:37.0078,127.2797|포천:37.8949,127.2002|양주:37.7853,127.0458" +
    "|동두천:37.9034,127.0605|여주:37.2982,127.6372|연천:38.0966,127.0748|가평:37.8315,127.5095" +
    "|양평:37.4917,127.4874|하남:37.5393,127.2148|광주시:37.4294,127.2550|경기광주:37.4294,127.2550" +
    /* 충북 · 충남 · 대전 · 세종 */
    "|충북:36.8000,127.7000|청주:36.6421,127.4890|충주:36.9910,127.9259|제천:37.1326,128.1910" +
    "|음성:36.9403,127.6900|진천:36.8550,127.4356|괴산:36.8150,127.7867|증평:36.7853,127.5814" +
    "|단양:36.9847,128.3654|보은:36.4894,127.7297|옥천:36.3063,127.5710|영동:36.1749,127.7837" +
    "|천안:36.8151,127.1139|아산:36.7898,127.0044" +
    "|충남:36.5000,126.8000|대전:36.3504,127.3845|세종:36.4800,127.2890|공주:36.4465,127.1190" +
    "|논산:36.1872,127.0987|계룡:36.2742,127.2486|당진:36.8899,126.6459|서산:36.7848,126.4503" +
    "|보령:36.3334,126.6128|홍성:36.6010,126.6608|예산:36.6827,126.8489|부여:36.2757,126.9097" +
    "|청양:36.4590,126.8017|태안:36.7456,126.2980|서천:36.0803,126.6919|금산:36.1088,127.4880" +
    /* 강원 */
    "|강원:37.7500,128.0000|춘천:37.8813,127.7298|원주:37.3422,127.9202|홍천:37.6970,127.8888" +
    "|횡성:37.4917,127.9850|화천:38.1061,127.7082|양구:38.1100,127.9897|인제:38.0698,128.1707" +
    "|철원:38.1467,127.3134|평창:37.3707,128.3900|영월:37.1836,128.4614|강릉:37.7519,128.8760" +
    "|속초:38.2070,128.5918|양양:38.0755,128.6190|동해:37.5245,129.1140|삼척:37.4500,129.1650" +
    "|태백:37.1640,128.9856|정선:37.3807,128.6608|강원고성:38.3800,128.4676" +
    /* 전북 */
    "|전북:35.7000,127.1000|전주:35.8242,127.1480|익산:35.9483,126.9576|군산:35.9676,126.7367" +
    "|정읍:35.5699,126.8559|남원:35.4164,127.3905|김제:35.8034,126.8809|완주:35.9047,127.1620" +
    "|무주:36.0069,127.6608|진안:35.7917,127.4249|장수:35.6473,127.5212|임실:35.6178,127.2890" +
    "|순창:35.3744,127.1375|고창:35.4353,126.7020|부안:35.7316,126.7331" +
    /* 경북 · 대구 */
    "|경북:36.5000,128.5000|대구:35.8714,128.6014|포항:36.0190,129.3435|구미:36.1195,128.3440" +
    "|안동:36.5684,128.7294|경주:35.8562,129.2247|김천:36.1398,128.1136|영주:36.8058,128.6240" +
    "|상주:36.4109,128.1591|영천:35.9734,128.9387|경산:35.8250,128.7415|문경:36.5865,128.1868" +
    "|의성:36.3525,128.6970|청송:36.4357,129.0570|영양:36.6667,129.1124|영덕:36.4152,129.3657" +
    "|청도:35.6473,128.7340|고령:35.7263,128.2628|성주:35.9192,128.2830|칠곡:36.0153,128.4014" +
    "|예천:36.6576,128.4530|봉화:36.8931,128.7324|울진:36.9930,129.4004" +
    /* 광주 · 전남 */
    "|광주:35.1595,126.8526|전남:34.9000,126.9000|목포:34.8118,126.3922|여수:34.7604,127.6622" +
    "|순천:34.9506,127.4872|나주:35.0160,126.7107|광양:34.9407,127.6959|담양:35.3212,126.9882" +
    "|곡성:35.2820,127.2920|구례:35.2024,127.4629|고흥:34.6112,127.2849|보성:34.7715,127.0800" +
    "|화순:35.0645,126.9866|장흥:34.6816,126.9070|강진:34.6420,126.7672|해남:34.5735,126.5989" +
    "|영암:34.8001,126.6968|무안:34.9904,126.4817|함평:35.0659,126.5166|영광:35.2772,126.5120" +
    "|장성:35.3019,126.7848|완도:34.3109,126.7551|진도:34.4868,126.2635|신안:34.8335,126.3516" +
    /* 부산 · 울산 · 경남 */
    "|부산:35.1796,129.0756|울산:35.5384,129.3114|경남:35.2000,128.5000|창원:35.2279,128.6819" +
    "|김해:35.2342,128.8896|진주:35.1800,128.1076|양산:35.3350,129.0373|거제:34.8806,128.6211" +
    "|통영:34.8544,128.4331|사천:35.0035,128.0642|밀양:35.5038,128.7466|함안:35.2725,128.4065" +
    "|거창:35.6866,127.9095|합천:35.5666,128.1658|창녕:35.5446,128.4922|남해:34.8376,127.8925" +
    "|하동:35.0673,127.7513|산청:35.4155,127.8734|함양:35.5205,127.7252|의령:35.3222,128.2617" +
    "|경남고성:34.9730,128.3223" +
    /* 제주 · 도서 */
    "|제주:33.4996,126.5312|서귀포:33.2541,126.5600|울릉:37.4844,130.9057";

  var COORD = {};
  RAW.split("|").forEach(function (pair) {
    var p = pair.split(":");
    if (p.length === 2) COORD[p[0]] = p[1];
  });
  /* 긴 이름부터 맞춘다 — '광주시'(경기)가 '광주'(광주광역시)에 밀리지 않게 */
  var NAMES = Object.keys(COORD).sort(function (a, b) { return b.length - a.length; });
  var METRO = { "서울": 1, "부산": 1, "대구": 1, "인천": 1, "광주": 1, "대전": 1, "울산": 1 };
  var PROV = { "경기": 1, "강원": 1, "충북": 1, "충남": 1, "전북": 1, "전남": 1, "경북": 1, "경남": 1, "제주": 1 };

  function norm(s) { return String(s == null ? "" : s).replace(/[\s\-.,()]/g, ""); }

  /* "위도,경도" 두 좌표 사이 거리(km) — 이름이 갈릴 때 어느 쪽이 그 동네인지 가른다 */
  function kmBetween(a, b) {
    var pa = String(a == null ? "" : a).split(","), pb = String(b == null ? "" : b).split(",");
    if (pa.length !== 2 || pb.length !== 2) return Infinity;
    var la1 = Number(pa[0]), lo1 = Number(pa[1]), la2 = Number(pb[0]), lo2 = Number(pb[1]);
    if (!isFinite(la1) || !isFinite(lo1) || !isFinite(la2) || !isFinite(lo2)) return Infinity;
    var R = 6371;
    var dLa = (la2 - la1) * Math.PI / 180, dLo = (lo2 - lo1) * Math.PI / 180;
    var h = Math.sin(dLa / 2) * Math.sin(dLa / 2)
          + Math.cos(la1 * Math.PI / 180) * Math.cos(la2 * Math.PI / 180) * Math.sin(dLo / 2) * Math.sin(dLo / 2);
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  /* 주소 문자열 → "위도,경도". 못 찾으면 "" (그때는 배지를 그리지 않는다) */
  function coordOf(text) {
    var t = norm(text);
    if (!t) return "";
    /* 고성 — 강원·경남 두 곳이라 도 이름이 같이 적혔을 때만 고른다 */
    if (t.indexOf("고성") !== -1) {
      if (t.indexOf("강원") !== -1) return COORD["강원고성"];
      if (t.indexOf("경남") !== -1) return COORD["경남고성"];
    }
    var hits = [], best = 0;
    for (var i = 0; i < NAMES.length; i++) {
      var n = NAMES[i];
      if (t.indexOf(n) === -1) continue;
      if (n.length > best) { hits = [n]; best = n.length; }
      else if (n.length === best) hits.push(n);
    }
    if (hits.length === 1) return COORD[hits[0]] || "";
    if (hits.length > 1) {
      var cs = hits.map(function (n) { return COORD[n]; }).filter(function (c, i, a) { return a.indexOf(c) === i; });
      if (cs.length === 1) return cs[0];
      /* 같은 길이로 갈리면(서울 + 송파구 등) 구 단위를 먼저 믿는다 — 광역시 이름만 쓰면
         구가 빠진 중심 좌표가 잡혀 현장과 20~30km 어긋난다. 다만 그 구 좌표가 광역시에서
         60km 넘게 떨어져 있으면(부산 중구 ↔ 표에 있는 서울 중구) 도시 이름 쪽을 따른다. */
      var metroHit = "", distHit = "";
      for (var j = 0; j < hits.length; j++) { if (METRO[hits[j]]) { metroHit = hits[j]; break; } }
      for (var j2 = 0; j2 < hits.length; j2++) {
        if (!METRO[hits[j2]] && !PROV[hits[j2]]) { distHit = hits[j2]; break; }
      }
      if (distHit && metroHit && kmBetween(COORD[metroHit], COORD[distHit]) <= 60) return COORD[distHit];
      if (metroHit) return COORD[metroHit];
      /* 도 이름(충남)과 시 이름(천안)이 같이 잡히면 시 쪽을 따른다 */
      for (var k2 = 0; k2 < hits.length; k2++) { if (!PROV[hits[k2]]) return COORD[hits[k2]]; }
      return "";
    }
    /* 시·군 이름이 없으면 도 이름만으로도 본다 */
    var provs = ["경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"];
    for (var k = 0; k < provs.length; k++) {
      if (t.indexOf(provs[k]) !== -1) return COORD[provs[k]];
    }
    return "";
  }

  /* ---- [2] 예보 조회 --------------------------------------------------- */
  var API = "https://api.open-meteo.com/v1/forecast";
  var TTL = 30 * 60 * 1000;          /* 30분 캐시 */
  var FAIL_TTL = 10 * 60 * 1000;     /* 실패 기억 10분 */
  var MEM = {};                      /* key(좌표) → { at, days:{날짜:{p,c}} } */
  var SKEY = "beo_wx_v1";

  function cacheGet(key) {
    var c = MEM[key];
    if (c && Date.now() - c.at < (c.fail ? FAIL_TTL : TTL)) return c;
    try {
      var all = JSON.parse(sessionStorage.getItem(SKEY) || "{}");
      var s = all[key];
      if (s && Date.now() - s.at < (s.fail ? FAIL_TTL : TTL)) { MEM[key] = s; return s; }
    } catch (e) {}
    return null;
  }
  /* 실패(400·429·5xx·오프라인)는 10분만 기억한다 — 관리자 화면은 다시 그릴 때마다 mount가
     불리므로, 기억하지 않으면 같은 실패 요청을 반복해 콘솔에 오류만 쌓인다. */
  function failPut(key) {
    var rec = { at: Date.now(), fail: 1, days: {} };
    MEM[key] = rec;
    try {
      var all = JSON.parse(sessionStorage.getItem(SKEY) || "{}");
      all[key] = rec;
      sessionStorage.setItem(SKEY, JSON.stringify(all));
    } catch (e) {}
  }

  function cachePut(key, data) {
    MEM[key] = data;
    try {
      var all = JSON.parse(sessionStorage.getItem(SKEY) || "{}");
      var now = Date.now();
      Object.keys(all).forEach(function (k) { if (now - (all[k].at || 0) > TTL) delete all[k]; });
      all[key] = data;
      sessionStorage.setItem(SKEY, JSON.stringify(all));
    } catch (e) {}
  }

  /* ---- [2-1] 좌표·조회 범위 방어 ----------------------------------------- */
  /* 실패는 모두 이 모양으로 끝난다 — mount는 days만 읽으므로 배지가 그려지지 않는다 */
  var EMPTY = { at: 0, days: {} };

  /* "위도,경도" → { lat, lon }. 유한한 숫자이면서 실제 범위 안일 때만 통과. */
  function parseCoord(coord) {
    var parts = String(coord == null ? "" : coord).split(",");
    if (parts.length !== 2) return null;
    var a = parts[0].trim(), b = parts[1].trim();
    if (!a || !b) return null;
    var lat = Number(a), lon = Number(b);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
    if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return null;
    return { lat: lat, lon: lon };
  }

  /* 이제 조회에는 쓰지 않는다(호환용) — 화면 날짜 한계는 mount가 today+15로 직접 잡는다.
     KST 00~09시에 end_date가 서버 범위를 넘던 계산은 forecast_days 전환으로 사라졌다. */
  function safeEnd(startIso, endIso) {
    var s = String(startIso || ""), e = String(endIso || "");
    if (!s || !e) return "";
    var limit = addDays(new Date().toISOString().slice(0, 10), 15);
    if (!limit) return "";
    var fixed = (e > limit) ? limit : e;
    return (fixed < s) ? "" : fixed;
  }

  /* 예보는 언제나 forecast_days로만 받는다 — 날짜 범위(start_date·end_date)를 보내면 서버의
     허용 범위를 조금만 넘어도 400이 나고, 그 400은 브라우저 콘솔에 빨간 오류로 남는다.
     forecast_days는 0~16이면 언제나 정상 응답이라 날짜 경계(KST 00~09시)도 함께 사라졌다.
     화면에 쓸 날짜는 mount가 today~+15일로 직접 자른다. */
  function buildUrl(lat, lon, days) {
    return API + "?latitude=" + lat + "&longitude=" + lon
      + "&daily=precipitation_probability_max,weathercode&timezone=Asia%2FSeoul"
      + "&forecast_days=" + (days || 16);
  }

  /* 400·429·5xx·JSON 파싱 실패·네트워크 실패를 모두 null로 — 던지지 않는다 */
  function getJson(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok) return null;
      return r.json().catch(function () { return null; });
    }).catch(function () { return null; });
  }

  function readDaily(j) {
    var d = (j && j.daily) || {};
    var t = d.time || [];
    if (!t.length) return null;
    var pp = d.precipitation_probability_max || [], wc = d.weathercode || [];
    var days = {};
    for (var i = 0; i < t.length; i++) {
      days[t[i]] = { p: (pp[i] == null ? NaN : Number(pp[i])),
                     c: (wc[i] == null ? NaN : Number(wc[i])) };
    }
    return { at: Date.now(), days: days };
  }

  function fetchCoord(coord) {
    var pos = parseCoord(coord);
    if (!pos) return Promise.resolve(EMPTY);      /* 유효하지 않은 좌표 — 호출하지 않는다 */
    var hit = cacheGet(coord);
    if (hit) return Promise.resolve(hit.fail ? EMPTY : hit);
    return getJson(buildUrl(pos.lat, pos.lon, 16)).then(function (j) {
      /* 16일이 막히면 7일로 한 번만 더 — 그보다 짧은 범위는 언제나 허용된다 */
      return j || getJson(buildUrl(pos.lat, pos.lon, 7));
    }).then(function (j) {
      var data = readDaily(j);
      if (!data) { failPut(coord); return EMPTY; }  /* 실패는 10분 기억 — 같은 요청 반복 없음 */
      cachePut(coord, data);
      return data;
    });
  }

  /* WMO weather code → 눈/비 */
  var SNOW = { 71: 1, 73: 1, 75: 1, 77: 1, 85: 1, 86: 1 };
  var RAIN = { 51: 1, 53: 1, 55: 1, 56: 1, 57: 1, 61: 1, 63: 1, 65: 1, 66: 1, 67: 1, 80: 1, 81: 1, 82: 1, 95: 1, 96: 1, 99: 1 };

  function kindOf(day) {
    if (!day) return null;
    var p = day.p, c = day.c;
    if (!isFinite(p)) return null;
    if (SNOW[c] && p >= 50) return { k: "snow", p: p, icon: "❄️", text: "눈 예보" };
    if (p >= 60 && (RAIN[c] || !isFinite(c) || c === 3)) return { k: "rain", p: p, icon: "🌧️", text: "비 예보" };
    if (p >= 60) return { k: "rain", p: p, icon: "🌧️", text: "비 예보" };
    return null;
  }

  /* ---- [3] 화면 그리기 ------------------------------------------------- */
  var CSS_ONCE = false;
  function ensureCss(doc) {
    if (CSS_ONCE || !doc) return;
    CSS_ONCE = true;
    var st = doc.createElement("style");
    st.setAttribute("data-beo-wx", "1");
    st.textContent =
      ".beo-wx{display:inline-flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:8px}" +
      ".beo-wx-b{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:800;" +
      "padding:3px 8px;border-radius:8px;border:1px solid #BFDBFE;background:#EFF6FF;color:#1D4ED8;line-height:1.3}" +
      ".beo-wx-b.snow{border-color:#C7D2FE;background:#EEF2FF;color:#3730A3}" +
      ".beo-wx-w{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:800;" +
      "padding:3px 8px;border-radius:8px;border:1px solid #F3CFC6;background:#FDF0EC;color:#B94A2F;line-height:1.3}";
    (doc.head || doc.documentElement).appendChild(st);
  }

  function todayKst() {
    return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
  }
  function addDays(iso, n) {
    var p = String(iso || "").split("-").map(Number);
    if (p.length !== 3 || !p[0]) return "";
    var d = new Date(Date.UTC(p[0], p[1] - 1, p[2]));
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }

  /* root 안의 [data-wx-region][data-wx-date] 를 찾아 예보 배지를 채운다.
     실패는 조용히 넘긴다(기존 화면 유지). opts.doc 으로 문서를 넘길 수 있다. */
  function mount(rootEl, opts) {
    opts = opts || {};
    if (!rootEl || !rootEl.querySelectorAll) return;
    var doc = rootEl.ownerDocument || opts.doc || root.document;
    var els = Array.prototype.slice.call(rootEl.querySelectorAll("[data-wx-region][data-wx-date]"));
    if (!els.length) return;
    var today = opts.today || todayKst();
    /* forecast_days=16이라 오늘부터 15일 뒤까지 들어온다 — 화면에 쓰는 날짜도 같은 선으로 자른다 */
    var last = addDays(today, 15) || today;

    var jobs = {};   /* 좌표 → [요소들] */
    els.forEach(function (el) {
      var date = String(el.getAttribute("data-wx-date") || "").slice(0, 10);
      if (!date || date < today || date > last) { el.hidden = true; return; }
      var coord = coordOf(el.getAttribute("data-wx-region"));
      if (!coord) { el.hidden = true; return; }
      el.setAttribute("data-wx-coord", coord);
      (jobs[coord] = jobs[coord] || []).push(el);
    });

    Object.keys(jobs).forEach(function (coord) {
      fetchCoord(coord).then(function (data) {
        var days = (data && data.days) || {};   /* 실패·빈 응답이면 그냥 배지를 숨긴다 */
        ensureCss(doc);
        jobs[coord].forEach(function (el) {
          var date = String(el.getAttribute("data-wx-date") || "").slice(0, 10);
          var day = days[date];
          var kind = kindOf(day);
          var park = el.getAttribute("data-wx-park") || "";
          var html = "";
          if (kind) {
            html += '<span class="beo-wx-b' + (kind.k === "snow" ? " snow" : "") + '">'
              + kind.icon + " " + kind.text + " (" + Math.round(kind.p) + "%)</span>";
            if (park === "ground") {
              html += '<span class="beo-wx-w">☔ 우천 시 지상 하차 — 필로티/일정 조율 확인</span>';
            }
          }
          if (!html) { el.innerHTML = ""; el.hidden = true; return; }
          el.className = "beo-wx";
          el.innerHTML = html;
          el.hidden = false;
        });
      }).catch(function () { /* 예보 실패는 화면을 건드리지 않는다 */ });
    });
  }

  var api = { coordOf: coordOf, mount: mount, todayKst: todayKst, addDays: addDays, kindOf: kindOf,
              parseCoord: parseCoord, safeEnd: safeEnd, kmBetween: kmBetween, fetchCoord: fetchCoord, COORD: COORD };
  root.BEO_WEATHER = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
