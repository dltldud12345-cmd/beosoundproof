/* =========================================================================
   BEO SOUNDPROOF — 부스 판매가 10cm(100mm) 분할 단가 엔진 (공용 모듈)
   -------------------------------------------------------------------------
   · 모든 등급·규격의 판매가를 이 파일 한 곳에서 계산한다
   · 가로 10cm · 세로 10cm 가 각각 따로 오르고, 반올림은 1,000원 단위만 한다
   · 최소 규격에서 확정 기준가(310만 / 480만 / 750만)가 정확히 나온다
   · 금액은 모두 부가세 포함 고객 안내가

   판매가 = 그 등급의 최소 규격 기준가 + (규격이 커진 만큼의 증가분 × 등급 배율)
     · 증가분은 바닥 면적 · 벽 면적 · 규격별 가중치로 계산한다 — 두 축 모두 반영
     · 면적이 늘어난 만큼 비례해서 오르므로, 큰 부스일수록 10cm당 금액도 커진다

   천장 분할 구간 누진 할증
     · 천장 마감재가 원장(2,400mm) 1장으로 넘어가는 규격까지가 기본 — 짧은 변 min(w,d) ≤ 2,400mm
     · 짧은 변 2,500mm부터는 원장을 이어 붙이므로 할증이 붙는다
         짧은 변 2,500mm +10% · 2,600 +11% · 2,700 +12% · 2,800 +13% · 2,900 +14% · 3,000 +15%
         = 2,500mm에서 10%로 시작해 10cm마다 +1%p 누진
     · 2026-12-15: 최대 규격을 4,000×4,000mm까지 넓히면서 할증은 **3,000mm +15%에서 멈춘다(상한 15%)**.
       3,100mm 이상은 기본 면적·벽체 증가분만 오르고 할증률은 15% 고정 — 4,000mm에서 +25%로
       급하게 뛰어 아무도 사지 않는 가격이 되던 것을 막는다.
     · 짧은 변 2,400mm 이하 구간은 손대지 않는다 — 2,200×2,400 = 750만 · 2,400×3,000 = 850만 그대로

   configurator-beta.js(3D 시뮬레이터) · admin.html(단가·견적 스튜디오 · 표준 단가 계산기 ·
   접수 정가 산출) 이 같은 파일의 같은 함수를 쓰므로 시스템 간 1원 오차가 없다.
   care-admin.html 은 접수된 [금액] 문자열을 읽기만 하므로 계산식이 없다.

   값은 아래 BASE(등급 기준가)와 KC(규격 계수)에서만 관리한다.
   ========================================================================= */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;   // node 검증 스크립트용
  if (root) root.PSPricing = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var STEP = 100;               // 10cm — 슬라이더 step·가격 분할 단위(mm)
  var STEP_FINE = 50;           // 5cm — 숫자 직접 입력 단위(mm). 3D 설정의 나눔값·여유 계산도 이 배수로 맞춘다
  var MAX_DIM = 4000;           // 최대 외경(mm) — 2026-12-15 4,000×4,000mm까지 확장
  var H_STD = 2280;             // 단가 기준 높이(mm)
  var ROUND = 1000;             // 반올림 단위(원) — 1,000원
  var SPLIT_LIMIT = 2400;       // 천장 원장 1장 기준(mm) — 짧은 변이 이하면 천장 분할 없음
  var SPLIT_BASE_PCT = 10;      // 천장 분할 첫 구간(2,500mm) 할증(%)
  var SPLIT_STEP_PCT = 1;       // 그 위로 10cm마다 더하는 누진(%p) — 2,600 +11% · 3,000 +15%
  var SPLIT_CAP_PCT = 15;       // 할증 상한(%) — 3,100mm 이상은 이 값에서 멈춘다 (2026-12-15 대표 지시)

  /* 등급(트림) — 최소 제작 규격과 그 규격의 확정 기준가(부가세 포함) */
  var GRADES = {
    value:    { key: 'value',    id: 'ss',  name: '슈퍼싱글',       min: { w: 1500, d: 1800 }, base: 3100000, doors: 1, wall: 'single' },
    standard: { key: 'standard', id: 'ssp', name: '슈퍼싱글 플러스', min: { w: 2000, d: 2000 }, base: 4800000, doors: 2, wall: 'front' },
    premium:  { key: 'premium',  id: 'db',  name: '더블',           min: { w: 2200, d: 2400 }, base: 7500000, doors: 2, wall: 'four' }
  };

  /* 규격 계수 — 규격이 커질 때의 기준값. 판매가 산출에만 쓰는 값이다. */
  var KC = {
    k1: 1412532,
    k2: 568936.5,
    k3: 633204,
    k4: 175890,
    k5: 270600,
    k6: 541200
  };

  /* 등급별 벽면 가중치 — 등급마다 벽 구성이 달라 반영 비율이 다르다 */
  function wallFactor(G, w, d) {
    if (G.wall === 'four') return 2;
    if (G.wall === 'front') {
      var share = w / (2 * (w + d));
      return 1 + Math.min(0.5, Math.max(0.15, share));
    }
    return 1;
  }
  /* 규격의 계수 합계(원) — 두 규격의 차이만 쓰므로 규격과 무관한 상수항은 상쇄된다 */
  function coefSum(G, w, d, h) {
    var aF = (w * d) / 1e6;                        // 바닥 면적(㎡)
    var aW = (2 * (w + d) * h) / 1e6;              // 벽 면적(㎡)
    var rF = aF / 4, rW = aW / 18.24;              // 기준 면적 대비 비율
    var wm = wallFactor(G, w, d);
    var bF = 0.35 * KC.k1 * rF;
    var bW = 0.65 * KC.k1 * rW * wm;
    var bWk = KC.k2 * (0.35 * rF + 0.65 * rW * (1 + (wm - 1) * 0.7));
    return bF + bW + bWk + KC.k3 * G.doors + KC.k4 + KC.k5 + KC.k6;
  }
  function roundWon(v) { return Math.round(v / ROUND) * ROUND; }
  /* 천장 분할 단계 — 짧은 변(min(w,d))이 2,400mm를 넘은 10cm 칸 수. 2,400mm 이하면 0 (할증 없음)
     5cm 직접 입력(2,450mm 등)도 같은 칸으로 계산하도록 올림을 쓴다 */
  function splitStepsOf(w, d) {
    var shortSide = Math.min(Number(w) || 0, Number(d) || 0);
    if (shortSide <= SPLIT_LIMIT) return 0;
    return Math.max(1, Math.ceil((shortSide - SPLIT_LIMIT) / STEP));
  }
  /* 천장 분할 할증률(%) — 2,500mm +10%부터 10cm마다 +1%p, 3,100mm부터는 SPLIT_CAP_PCT(15%) 상한 */
  function splitPctOf(shortSide) {
    var steps = splitStepsOf(shortSide, shortSide);
    if (!steps) return 0;
    return Math.min(SPLIT_CAP_PCT, SPLIT_BASE_PCT + (steps - 1) * SPLIT_STEP_PCT);
  }
  /* 숫자 직접 입력값을 규격으로 다듬는다 — 5cm(50mm) 단위 반올림 + 최소(lo)·최대(4,000mm) 사이로 보정
     lo 를 주지 않으면 등급의 짧은 쪽 최소값을 쓴다(가로·세로 각 축의 최소는 화면이 넘겨 준다) */
  function snapDim(v, lo) {
    var n = Number(v);
    var floor = Number(lo) || 0;
    if (!isFinite(n) || n <= 0) return floor;
    n = Math.round(n / STEP_FINE) * STEP_FINE;
    if (floor && n < floor) n = floor;
    if (n > MAX_DIM) n = MAX_DIM;
    return n;
  }

  /* 등급 배율 — 규격이 커질 때의 증가분에만 곱한다.
     최소 규격 금액은 언제나 정확히 기준가이고, 배율은 아래 기준 규격의 판매가를
     그대로 지나가도록 맞췄다.
       · 슈퍼싱글 2,000×2,000 = 3,600,000 (주력)
       · 더블     2,400×3,000 = 8,500,000 (대형)
     기준 규격이 없는 등급(플러스)은 최소 규격 계수에 기준가를 맞춘다. */
  var REF = {
    value:   { w: 2000, d: 2000, price: 3600000 },
    standard: null,
    premium: { w: 2400, d: 3000, price: 8500000 }
  };
  var SCALE = {};
  Object.keys(GRADES).forEach(function (k) {
    var G = GRADES[k], r = REF[k];
    if (r) {
      var span = coefSum(G, r.w, r.d, H_STD) - coefSum(G, G.min.w, G.min.d, H_STD);
      SCALE[k] = (r.price - G.base) / span;
    } else {
      SCALE[k] = G.base / coefSum(G, G.min.w, G.min.d, H_STD);
    }
  });

  function gradeOf(g) {
    if (!g) return GRADES.value;
    if (GRADES[g]) return GRADES[g];
    for (var k in GRADES) if (GRADES[k].id === g) return GRADES[k];   // 'ss' · 'ssp' · 'db' 도 받는다
    return GRADES.value;
  }
  function minOf(g) {
    var G = gradeOf(g);
    return { w: G.min.w, d: G.min.d };
  }
  /* 최소 규격 아래로는 내려가지 않게 보정 (가로·세로 각각 — 1,500×2,000 처럼 한 쪽만 커도 된다) */
  function clampDims(g, w, d) {
    var m = minOf(g);
    var W = Math.max(m.w, Number(w) || m.w);
    var D = Math.max(m.d, Number(d) || m.d);
    return { w: W, d: D, wClamped: W !== Number(w), dClamped: D !== Number(d) };
  }
  /* 분할 내역 — 화면·검증 스크립트가 같이 쓴다 */
  function parts(g, w, d, h) {
    var G = gradeOf(g);
    var c = clampDims(G.key, w, d);
    var H = Number(h) || H_STD;
    var baseRaw = coefSum(G, G.min.w, G.min.d, H);        // 같은 높이 기준 — 높이만 바꾸면 그 차이도 반영된다
    var nowRaw = coefSum(G, c.w, c.d, H);
    var grow = roundWon((nowRaw - baseRaw) * SCALE[G.key]);
    /* 천장 분할 누진 할증 — 2,400mm 이하는 그대로, 넘으면 2,500mm +10%부터 10cm마다 +1%p */
    var beforeSplitTotal = G.base + grow;
    var splitSteps = splitStepsOf(c.w, c.d);
    var splitPct = splitSteps ? Math.min(SPLIT_CAP_PCT, SPLIT_BASE_PCT + (splitSteps - 1) * SPLIT_STEP_PCT) : 0;
    var total = splitSteps ? roundWon(beforeSplitTotal * (1 + splitPct / 100)) : beforeSplitTotal;
    return {
      key: G.key, grade: G.name,
      base: G.base, w: c.w, d: c.d, h: H,
      wClamped: c.wClamped, dClamped: c.dClamped,
      minW: G.min.w, minD: G.min.d,
      wSteps: Math.round((c.w - G.min.w) / STEP), dSteps: Math.round((c.d - G.min.d) / STEP),
      areaAdd: Math.round(((c.w * c.d) - (G.min.w * G.min.d)) / 1e4) / 100,   // 바닥 면적 증가(㎡)
      grow: grow,
      shortSide: Math.min(c.w, c.d),           // 짧은 변 — 천장 분할 기준
      ceilingSplit: splitSteps > 0,            // 천장 분할 구간인가
      splitSteps: splitSteps,                  // 2,400mm 초과 10cm 칸 수
      splitPct: splitPct,                      // 누진 할증률(%) = 10 + (splitSteps-1)×1, 상한 SPLIT_CAP_PCT(15%)
      splitFee: total - beforeSplitTotal,      // 할증 금액(원)
      beforeSplitTotal: beforeSplitTotal,      // 할증 전 기본 정가(원) = base + grow
      total: total
    };
  }
  function price(g, w, d, h) { return parts(g, w, d, h).total; }

  /* 지금 규격에서 10cm 키웠을 때의 증가분 (화면 안내문·검증용) */
  function stepAdd(g, w, d, axis, h) {
    var c = clampDims(g, w, d);
    var H = Number(h) || H_STD;
    var next = axis === 'd' ? price(g, c.w, c.d + STEP, H) : price(g, c.w + STEP, c.d, H);
    return next - price(g, c.w, c.d, H);
  }
  function man(v) {
    var x = Math.round(Number(v) / 1000) / 10;
    return (x % 1 === 0 ? x.toFixed(0) : x.toFixed(1)) + '만';
  }
  /* 천장 분할 안내 문구 — 3D·빠른견적이 같은 문장을 쓴다 (parts() 결과를 그대로 받는다)
     2026-12-12 A안(뮤즈 #2203 ②): 고객 화면에서는 ‘할증’·‘+%’·‘+금액’을 쓰지 않는다.
     짧은 변이 표준 판재(SPLIT_LIMIT)를 넘었을 때만, 표준 규격을 알려 주는 한 줄만 남긴다.
     요율·금액·연산식은 그대로다(parts() 의 splitPct·splitFee 는 관리자·내부용으로 계속 산다). */
  function splitNotice(p) {
    if (!p || !p.ceilingSplit) return '';
    return '짧은 변 ' + SPLIT_LIMIT.toLocaleString('ko-KR') + 'mm 이하는 표준 판재 규격이라 가장 합리적입니다';
  }
  /* 원장 규격 안내 — A안에서는 표준 판재 안에서 따로 띄우지 않는다(2,500mm 이상 한 줄로 통일) */
  function splitHint(p) {
    return '';
  }
  /* 화면 안내문용 — "가로 +7만 · 세로 +6.5만" (지금 규격에서 10cm 키울 때) */
  function splitText(g, w, d) {
    var m = minOf(g);
    var W = w === undefined ? m.w : w, D = d === undefined ? m.d : d;
    return '가로 +' + man(stepAdd(g, W, D, 'w')) + ' · 세로 +' + man(stepAdd(g, W, D, 'd'));
  }

  return {
    STEP: STEP,
    STEP_FINE: STEP_FINE,
    MAX_DIM: MAX_DIM,
    HEIGHT: H_STD,
    ROUND: ROUND,
    SPLIT_LIMIT: SPLIT_LIMIT,
    SPLIT_BASE_PCT: SPLIT_BASE_PCT,
    SPLIT_STEP_PCT: SPLIT_STEP_PCT,
    SPLIT_CAP_PCT: SPLIT_CAP_PCT,
    snapDim: snapDim,
    splitPctOf: splitPctOf,
    GRADES: GRADES,
    COEF: KC,
    SCALE: SCALE,
    gradeOf: gradeOf,
    minOf: minOf,
    clampDims: clampDims,
    parts: parts,
    price: price,
    splitStepsOf: splitStepsOf,
    stepAdd: stepAdd,
    splitNotice: splitNotice,
    splitHint: splitHint,
    splitText: splitText,
    man: man
  };
});
