/* =========================================================================
   BEO SOUNDPROOF — 부스 판매가 10cm(100mm) 분할 단가 엔진 (공용 모듈)
   -------------------------------------------------------------------------
   2026-12-08 대표 지시(#14428 · #14668):
   "모든 부스 가격 10cm 간격으로 달라져야 하는데 사이즈 커지는데도 고정이 있네
    분할로 계산하고 각각 그리고 모든 시스템에 반영해 점검"
   "가로세로 포함이야 각각 면적 10cm 커질 때마다 분할적으로 상승해야 해.
    꼭 십만원단위 아니어도 되니까"

   왜 고정됐나 (수정 전)
     · 고객가를 10만 원 단위로 반올림(psRound = Math.round(v/100000)*100000)해서
       가로·세로 10cm 증가분(5~13만 원)이 반올림에 먹혀 같은 금액이 2~3칸씩 반복됐다.
     · 더블은 면적(sqrt(w*d))만으로 계산해 모양이 달라져도 금액이 같았다.
     · 확정가 하한(psMinFloor)이 표에 없는 규격의 증가분을 다시 눌러 버렸다.

   어떻게 바꿨나 (이 파일이 유일한 계산처)
     판매가 = 최소 규격 기준가 + (자재·공임 계수로 계산한 증가분 × 등급 배율)
       증가분 = 바닥 면적 증가분 + 벽 면적 증가분 + (그에 따른 재단·제작 공임 증가분)
     · 가로 10cm, 세로 10cm 각각이 따로 계산된다 — 두 축 모두 반영
     · 면적·벽체가 늘어난 만큼 비례해서 오르므로, 큰 부스일수록 10cm당 금액도 커진다
     · 반올림은 **1,000원 단위**만 한다 (10만 원 반올림 없음 → 10cm마다 반드시 달라진다)
     · 최소 규격에서 확정 기준가가 정확히 나온다 — 310만 / 480만 / 750만
     · 금액은 모두 부가세 포함(고객 안내가)

   configurator-beta.js(3D 시뮬레이터) · admin.html(단가·견적 스튜디오 · 표준 단가 계산기 ·
   접수 정가 산출) 이 같은 파일의 같은 함수를 쓰므로 시스템 간 1원 오차가 없다.
   care-admin.html 은 접수된 [금액] 문자열을 읽기만 하므로 계산식이 없다.

   천장 분할 구간 누진 할증 (2026-12-08 대표 확정 #15020 · #15032 · #15037 · #15069 · #15081 · #15104 · #15116)
     · 천장 마감재는 원장(2,400mm) 1장으로 넘어가는 규격까지가 기본 — 짧은 변 min(w,d) ≤ 2,400mm
     · 짧은 변이 2,500mm부터는 원장을 이어 붙이고 보강이 들어가므로 할증이 붙는다
         짧은 변 2,500mm +10% · 2,600 +11% · 2,700 +12% · 2,800 +13% · 2,900 +14% · 3,000 +15%
         = 2,500mm에서 10%로 시작해 **10cm마다 +1%p 누진**
       (2,400→2,500 한 칸의 일이 천지 차이라 시작 할증을 크게 두고, 그 뒤로는 1%p씩 더한다 —
        3,000×3,000 더블 1,072.5만으로 대형도 가격 경쟁력을 유지)
     · 짧은 변 2,400mm 이하 구간은 손대지 않는다 — 2,200×2,400 = 750만 · 2,400×3,000 = 850만 그대로

   단가를 고칠 때는 아래 BASE(등급 기준가)나 COEF(계수)만 고치면 세 시스템에 동시에 반영된다.
   ========================================================================= */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;   // node 검증 스크립트용
  if (root) root.PSPricing = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var STEP = 100;               // 10cm — 슬라이더 step·가격 분할 단위(mm)
  var H_STD = 2280;             // 단가 기준 높이(mm)
  var ROUND = 1000;             // 반올림 단위(원) — 1,000원
  var SPLIT_LIMIT = 2400;       // 천장 원장 1장 기준(mm) — 짧은 변이 이하면 천장 분할 없음
  var SPLIT_BASE_PCT = 10;      // 천장 분할 첫 구간(2,500mm) 할증(%)
  var SPLIT_STEP_PCT = 1;       // 그 위로 10cm마다 더하는 누진(%p) — 2,600 +11% · 3,000 +15%

  /* 등급(트림) — 최소 제작 규격과 그 규격의 확정 기준가(부가세 포함) */
  var GRADES = {
    value:    { key: 'value',    id: 'ss',  name: '슈퍼싱글',       min: { w: 1500, d: 1800 }, base: 3100000, doors: 1, wall: 'single' },
    standard: { key: 'standard', id: 'ssp', name: '슈퍼싱글 플러스', min: { w: 2000, d: 2000 }, base: 4800000, doors: 2, wall: 'front' },
    premium:  { key: 'premium',  id: 'db',  name: '더블',           min: { w: 2200, d: 2400 }, base: 7500000, doors: 2, wall: 'four' }
  };

  /* 자재·공임 계수 — admin.html psBasePrice 와 같은 값 (판매가 산출의 기준 계수) */
  var COEF = {
    PSB: 1412532,    // 판·마감재 (㎡)
    PSW: 568936.5,   // 재단·제작 공임
    PSD: 633204,     // 방음도어 1짝
    PSP: 175890,     // 합판·부자재
    PSS: 270600,     // 운송 기본(수도권)
    PSDY: 541200     // 현장 시공 1일
  };

  /* 등급별 벽 자재 배수 — 슈퍼싱글 1중 / 플러스는 문 면(정면)만 2중 / 더블은 4면 2중 */
  function wallMul(G, w, d) {
    if (G.wall === 'four') return 2;
    if (G.wall === 'front') {
      var share = w / (2 * (w + d));
      return 1 + Math.min(0.5, Math.max(0.15, share));
    }
    return 1;
  }
  /* 규격의 자재·공임 계수 합계(원) — 두 규격의 차이만 쓰므로 고정비(합판·운송·시공일)는 상쇄된다 */
  function rawCost(G, w, d, h) {
    var aF = (w * d) / 1e6;                        // 바닥 면적(㎡)
    var aW = (2 * (w + d) * h) / 1e6;              // 벽 면적(㎡)
    var rF = aF / 4, rW = aW / 18.24;              // 기준 규격(4㎡ · 18.24㎡) 대비 비율
    var wm = wallMul(G, w, d);
    var matF = 0.35 * COEF.PSB * rF;               // 바닥 판·마감재
    var matW = 0.65 * COEF.PSB * rW * wm;          // 벽 판·마감재 (2중 벽이면 배수)
    var work = COEF.PSW * (0.35 * rF + 0.65 * rW * (1 + (wm - 1) * 0.7));   // 재단·제작 공임
    var door = COEF.PSD * G.doors;
    return matF + matW + work + door + COEF.PSP + COEF.PSS + COEF.PSDY;
  }
  function roundWon(v) { return Math.round(v / ROUND) * ROUND; }
  /* 천장 분할 단계 — 짧은 변(min(w,d))이 2,400mm를 넘은 10cm 칸 수. 2,400mm 이하면 0 (할증 없음) */
  function splitStepsOf(w, d) {
    var shortSide = Math.min(Number(w) || 0, Number(d) || 0);
    if (shortSide <= SPLIT_LIMIT) return 0;
    return Math.max(1, Math.round((shortSide - SPLIT_LIMIT) / STEP));
  }

  /* 등급 배율 — 10cm 분할 증가분에 곱하는 등급별 배율(마진).
     최소 규격 금액은 언제나 정확히 기준가이고, 배율은 **확정 참고가를 그대로 지나가도록** 맞췄다.
       · 슈퍼싱글 2,000×2,000 = 3,600,000 (주력)
       · 더블     2,400×3,000 = 8,500,000 (대형)
     참고가가 없는 등급(플러스)은 최소 규격 계수에 기준가를 맞춘다. */
  var REF = {
    value:   { w: 2000, d: 2000, price: 3600000 },
    standard: null,
    premium: { w: 2400, d: 3000, price: 8500000 }
  };
  var SCALE = {};
  Object.keys(GRADES).forEach(function (k) {
    var G = GRADES[k], r = REF[k];
    if (r) {
      var span = rawCost(G, r.w, r.d, H_STD) - rawCost(G, G.min.w, G.min.d, H_STD);
      SCALE[k] = (r.price - G.base) / span;
    } else {
      SCALE[k] = G.base / rawCost(G, G.min.w, G.min.d, H_STD);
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
    var baseRaw = rawCost(G, G.min.w, G.min.d, H);        // 같은 높이 기준 — 높이만 바꾸면 그 차이도 반영된다
    var nowRaw = rawCost(G, c.w, c.d, H);
    var grow = roundWon((nowRaw - baseRaw) * SCALE[G.key]);
    /* 천장 분할 누진 할증 — 2,400mm 이하는 그대로, 넘으면 2,500mm +10%부터 10cm마다 +1%p */
    var beforeSplitTotal = G.base + grow;
    var splitSteps = splitStepsOf(c.w, c.d);
    var splitPct = splitSteps ? SPLIT_BASE_PCT + (splitSteps - 1) * SPLIT_STEP_PCT : 0;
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
      ceilingSplit: splitSteps > 0,            // 천장 분할·보강 구간인가
      splitSteps: splitSteps,                  // 2,400mm 초과 10cm 칸 수
      splitPct: splitPct,                      // 누진 할증률(%) = 10 + (splitSteps-1)×1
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
  /* 천장 분할 안내 문구 — 3D·빠른견적이 같은 문장을 쓴다 (parts() 결과를 그대로 받는다) */
  function splitNotice(p) {
    if (!p || !p.ceilingSplit) return '';
    return '⚡ 천장 분할·보강 구간 (+' + p.splitPct + '%, +' + man(p.splitFee) + ') — 한 변을 '
      + SPLIT_LIMIT.toLocaleString('ko-KR') + 'mm 이하로 맞추면 분할 할증이 빠집니다';
  }
  /* 원장 규격 안내 — 짧은 변이 2,300~2,400mm일 때만 (분할 직전 구간) */
  function splitHint(p) {
    if (!p || p.ceilingSplit || p.shortSide < SPLIT_LIMIT - 100) return '';
    return '✓ ' + SPLIT_LIMIT.toLocaleString('ko-KR') + 'mm까지 천장 원장 규격 (분할 할증 없음)';
  }
  /* 화면 안내문용 — "가로 +7만 · 세로 +6.5만" (지금 규격에서 10cm 키울 때) */
  function splitText(g, w, d) {
    var m = minOf(g);
    var W = w === undefined ? m.w : w, D = d === undefined ? m.d : d;
    return '가로 +' + man(stepAdd(g, W, D, 'w')) + ' · 세로 +' + man(stepAdd(g, W, D, 'd'));
  }

  return {
    STEP: STEP,
    HEIGHT: H_STD,
    ROUND: ROUND,
    SPLIT_LIMIT: SPLIT_LIMIT,
    SPLIT_BASE_PCT: SPLIT_BASE_PCT,
    SPLIT_STEP_PCT: SPLIT_STEP_PCT,
    GRADES: GRADES,
    COEF: COEF,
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
