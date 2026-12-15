/* 10cm(100mm) 분할 단가 전수 검증 — 2026-12-08 대표 지시(#14428 · #14668)

   실행 (브라우저: 이 저장소에는 node 가 없습니다)
     LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \
       python3 scripts/check-ps-pricing.py
   이 파일은 assets/ps-pricing.js 를 불러온 페이지에서 그대로 돌아가고,
   결과를 window.__psCheck 에 담습니다. (node 가 있는 환경에서는 require 로도 동작)

   검사 항목
   1) 최소 규격 기준가가 정확한가 — 310만 / 480만 / 750만
   2) 최소 규격부터 가로·세로를 10cm씩 키울 때, 연속된 두 10cm 구간의 금액이 같은 경우 0건
   3) 금액이 절대 내려가지 않는가 (단조 증가)
   4) 10cm 증가분이 면적·벽체 증가에 비례하는가 — 큰 규격일수록 10cm당 증가분이 크다
   5) 모든 금액이 1,000원 단위 정수인가 (10만 원 반올림 없음)
   6) 최소 규격 아래로 내려간 입력이 최소 규격 금액으로 보정되는가
   7) 10cm 증가분이 최소 1만 원 이상인가 (반올림에 먹히는 구간 0건)
   8) 천장 분할 누진 할증 — 2,400mm 이하 0%, 2,500 +10%부터 10cm마다 +1%p, 3,100mm부터 15% 상한
   9) 4,000×4,000mm 확장 — 전 격자 검증 + 5cm(50mm) 직접 입력
*/
(function () {
  'use strict';
  var P = (typeof module !== 'undefined' && typeof require === 'function')
    ? require('../assets/ps-pricing.js') : window.PSPricing;

  var MIN = { ss: P.GRADES.value, ssp: P.GRADES.standard, db: P.GRADES.premium };
  var MAX = P.MAX_DIM || 4000, STEP = P.STEP;
  var WANT_MIN = { ss: 3100000, ssp: 4800000, db: 7500000 };
  /* 확정 단가표의 참고 규격 — 이 값들은 10cm 분할 단가가 만들어 내는 금액이다(값이 바뀌면 문서도 같이 고친다) */
  var REF = [['ss', 2000, 2000], ['db', 2200, 2400], ['db', 2400, 2400], ['db', 2400, 3000], ['db', 3000, 3000],
    ['ss', 3500, 3500], ['ss', 4000, 4000], ['ssp', 4000, 4000], ['db', 3500, 3500], ['db', 4000, 4000]];
  var out = [], fail = 0;
  function log(s) { out.push(s); }
  function won(v) { return Number(v).toLocaleString('ko-KR'); }
  function bad(s) { log('  ❌ ' + s); fail++; }

  log('■ 10cm 분할 단가 전수 검증');
  log('  모듈: assets/ps-pricing.js · step ' + STEP + 'mm · 반올림 ' + won(P.ROUND) + '원 · 범위 최소~' + won(MAX) + 'mm');
  log('');
  log('1) 최소 규격 기준가');
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id], p = P.price(g.key, g.min.w, g.min.d), ok = p === WANT_MIN[id];
    log('  ' + (ok ? '✅' : '❌') + ' ' + g.name + ' ' + won(g.min.w) + '×' + won(g.min.d) + ' → ' + won(p) + '원 (기준 ' + won(WANT_MIN[id]) + '원)');
    if (!ok) fail++;
  });

  log('');
  log('2) 연속된 두 10cm 구간 금액 동일 0건 · 3) 단조 증가 · 5) 1,000원 단위 · 7) 10cm당 최소 1만 원');
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id], cells = 0, sameW = [], sameD = [], down = 0, nonRound = 0, smallStep = [], grid = [];
    for (var w = g.min.w; w <= MAX; w += STEP) {
      var row = [];
      for (var d = g.min.d; d <= MAX; d += STEP) {
        var p = P.price(g.key, w, d);
        row.push(p); cells++;
        if (p % P.ROUND !== 0) nonRound++;
        if (p < WANT_MIN[id]) nonRound++;
      }
      grid.push({ w: w, row: row });
    }
    for (var wi = 0; wi < grid.length; wi++) {
      for (var di = 0; di < grid[wi].row.length; di++) {
        var cur = grid[wi].row[di];
        if (wi > 0) {
          var pw = grid[wi - 1].row[di], dw = cur - pw;
          if (cur === pw) sameW.push(won(grid[wi - 1].w) + '→' + won(grid[wi].w) + ' (세로 ' + won(g.min.d + di * STEP) + ')');
          if (cur < pw) down++;
          if (dw > 0 && dw < 10000) smallStep.push('가로 ' + won(grid[wi].w) + ' +' + won(dw));
        }
        if (di > 0) {
          var pd = grid[wi].row[di - 1], dd = cur - pd;
          if (cur === pd) sameD.push('세로 ' + won(g.min.d + (di - 1) * STEP) + '→' + won(g.min.d + di * STEP) + ' (가로 ' + won(grid[wi].w) + ')');
          if (cur < pd) down++;
          if (dd > 0 && dd < 10000) smallStep.push('세로 ' + won(g.min.d + di * STEP) + ' +' + won(dd));
        }
      }
    }
    var ok = !sameW.length && !sameD.length && !down && !nonRound && !smallStep.length;
    log('  ' + (ok ? '✅' : '❌') + ' ' + g.name + ': ' + won(cells) + '칸 · 가로 동일 ' + sameW.length + '건 · 세로 동일 ' + sameD.length + '건 · 금액 하락 ' + down + '건 · 1,000원 단위 아님 ' + nonRound + '건 · 1만원 미만 증가 ' + smallStep.length + '건');
    if (sameW.length) bad(g.name + ' 가로 동일 예: ' + sameW.slice(0, 5).join(', '));
    if (sameD.length) bad(g.name + ' 세로 동일 예: ' + sameD.slice(0, 5).join(', '));
    if (down) bad(g.name + ' 금액 하락 ' + down + '건');
    if (nonRound) bad(g.name + ' 1,000원 단위 아님 ' + nonRound + '건');
    if (smallStep.length) bad(g.name + ' 1만원 미만 증가 예: ' + smallStep.slice(0, 5).join(', '));
  });

  log('');
  log('4) 면적·벽체 비례 — 큰 규격일수록 10cm당 증가분이 크다');
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id];
    /* 가로 10cm 증가분은 '세로 길이'에, 세로 10cm 증가분은 '가로 길이'에 비례한다 (늘어나는 바닥·벽 면적) */
    var w0 = P.stepAdd(g.key, g.min.w, g.min.d, 'w');
    var d0 = P.stepAdd(g.key, g.min.w, g.min.d, 'd');
    var w1 = P.stepAdd(g.key, g.min.w, 2900, 'w');
    var d1 = P.stepAdd(g.key, 2900, g.min.d, 'd');
    var ok = w1 > w0 && d1 > d0;
    log('  ' + (ok ? '✅' : '❌') + ' ' + g.name + ' 가로 10cm: 세로 ' + won(g.min.d) + '에서 ' + won(w0) + '원 → 세로 2,900에서 ' + won(w1) + '원');
    log('     ' + (ok ? '   ' : '   ') + g.name + ' 세로 10cm: 가로 ' + won(g.min.w) + '에서 ' + won(d0) + '원 → 가로 2,900에서 ' + won(d1) + '원');
    if (!ok) fail++;
  });

  log('');
  log('6) 최소 규격 미만 입력 보정');
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id], low = P.parts(g.key, 900, 900);
    var ok = low.total === WANT_MIN[id] && low.w === g.min.w && low.d === g.min.d;
    log('  ' + (ok ? '✅' : '❌') + ' ' + g.name + ' 900×900 입력 → ' + won(low.w) + '×' + won(low.d) + ' · ' + won(low.total) + '원');
    if (!ok) fail++;
  });

  log('');
  log('8) 참고 규격 금액 (10cm 분할 단가가 만든 값 — 문서·관리자 표와 같은 숫자여야 한다)');
  REF.forEach(function (x) {
    var g = MIN[x[0]];
    log('  · ' + g.name + ' ' + won(x[1]) + '×' + won(x[2]) + ' → ' + won(P.price(g.key, x[1], x[2])) + '원');
  });

  log('');
  log('9) 지금 규격 기준 10cm 안내문 (화면 표기)');
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id];
    log('  · ' + g.name + ' 최소: ' + P.splitText(g.key));
  });

  /* 8) 천장 분할 누진 할증 — 2026-12-08 대표 확정(#15020·#15032·#15037·#15069·#15081)
     짧은 변 2,400mm 이하 0% · 2,500 +10% · 2,600 +11% · 2,700 +12% · 2,800 +13% · 2,900 +14% · 3,000 +15% */
  log('');
  log('10) 천장 분할 누진 할증 (2,400mm 원장 기준 · 2,500mm +10%부터 10cm당 +1%p)');
  var SPLIT_WANT = [
    ['db', 2400, 3000, 0, 8500000],
    ['db', 2500, 3000, 10, 9502000],
    ['db', 3000, 3000, 15, 10725000],
    ['ss', 2400, 4000, 0, 5534000],
    ['ss', 2500, 4000, 10, 6212000],
    ['ss', 3500, 3500, 15, 7197000],
    ['ss', 4000, 4000, 15, 8436000],
    ['ssp', 4000, 4000, 15, 9983000],
    ['db', 3500, 3500, 15, 12367000],
    ['db', 4000, 4000, 15, 14130000]
  ];
  SPLIT_WANT.forEach(function (x) {
    var g = MIN[x[0]], q = P.parts(g.key, x[1], x[2]);
    var ok = q.splitPct === x[3] && q.total === x[4] && q.ceilingSplit === (x[3] > 0)
      && q.splitFee === q.total - q.beforeSplitTotal;
    log('  ' + (ok ? '✅' : '❌') + ' ' + g.name + ' ' + won(x[1]) + '×' + won(x[2]) + ' → ' + won(q.total) +
      '원' + (x[3] ? ' (+' + q.splitPct + '% · +' + won(q.splitFee) + '원)' : ' (분할 없음)') +
      ' · 기준 ' + won(x[4]) + '원' + (x[3] ? ' +' + x[3] + '%' : ''));
    if (!ok) fail++;
  });
  /* 전 규격 할증률 검산 — 짧은 변 2,400mm 이하는 무조건 0, 넘으면 10 + (칸수-1)×3 */
  var leak = 0;
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id];
    for (var w = g.min.w; w <= MAX; w += STEP) {
      for (var d = g.min.d; d <= MAX; d += STEP) {
        var q = P.parts(g.key, w, d), short = Math.min(w, d);
        var steps = short <= 2400 ? 0 : Math.max(1, Math.ceil((short - 2400) / STEP));
        /* 2,500 +10%부터 10cm당 +1%p, 3,000mm(=15%)에서 상한 — 2026-12-15 A안 */
        var want = steps ? Math.min(15, 10 + (steps - 1) * 1) : 0;
        if (q.splitPct !== want) leak++;
        if (short <= 2400 && q.splitFee !== 0) leak++;
      }
    }
  });
  log('  ' + (leak ? '❌' : '✅') + ' 전 규격 할증률 검산 — 어긋난 칸 ' + leak + '건');
  if (leak) fail++;

  /* 11) 5cm(50mm) 직접 입력 — 슬라이더는 10cm, 숫자 입력은 5cm 단위까지 (2026-12-15) */
  log('');
  log('11) 5cm(50mm) 직접 입력');
  var snapOk = P.STEP_FINE === 50 && P.MAX_DIM === 4000;
  log('  ' + (snapOk ? '✅' : '❌') + ' 입력 단위 ' + P.STEP_FINE + 'mm · 최대 ' + won(P.MAX_DIM) + 'mm');
  if (!snapOk) fail++;
  var FINE = [
    ['db', 2250, 2350, 0], ['db', 2450, 3000, 10], ['db', 3950, 3950, 15],
    ['ss', 2050, 2050, 0], ['ssp', 2050, 2050, 0], ['ss', 1750, 1850, 0]
  ];
  FINE.forEach(function (x) {
    var g = MIN[x[0]], q = P.parts(g.key, x[1], x[2]);
    var okFine = q.w % 50 === 0 && q.d % 50 === 0 && q.w <= P.MAX_DIM && q.d <= P.MAX_DIM && q.total % P.ROUND === 0;
    log('  ' + (okFine ? '✅' : '❌') + ' ' + g.name + ' ' + won(x[1]) + '×' + won(x[2]) + ' → ' + won(q.w) + '×' + won(q.d) + ' · ' + won(q.total) + '원');
    if (!okFine) fail++;
  });
  var snapWant = [[1525, 1500, 1550], [1526, 1500, 1550], [4200, 1500, 4000], [2440, 2200, 2450], [0, 1500, 1500]];
  snapWant.forEach(function (x) {
    var got = P.snapDim(x[0], x[1]);
    var ok2 = got === x[2];
    log('  ' + (ok2 ? '✅' : '❌') + ' snapDim(' + x[0] + ', 최소 ' + x[1] + ') → ' + got + ' (기대 ' + x[2] + ')');
    if (!ok2) fail++;
  });
  /* 50mm 입력에서도 금액은 절대 내려가지 않는다 */
  var fineDown = 0;
  Object.keys(MIN).forEach(function (id) {
    var g = MIN[id];
    for (var w = g.min.w; w < P.MAX_DIM; w += 50) {
      for (var d = g.min.d; d < P.MAX_DIM; d += 50) {
        if (P.price(g.key, w, d + 50) < P.price(g.key, w, d)) fineDown++;
        if (P.price(g.key, w + 50, d) < P.price(g.key, w, d)) fineDown++;
      }
    }
  });
  log('  ' + (fineDown ? '❌' : '✅') + ' 5cm 격자 금액 하락 ' + fineDown + '건');
  if (fineDown) fail++;

  log('');
  log(fail ? '❌ 실패 ' + fail + '건' : '✅ 전부 통과 — 고정 구간 0건 · 시스템 공용 모듈');
  window.__psCheck = { fail: fail, lines: out };

  if (typeof module !== 'undefined' && typeof require === 'function') {
    console.log(out.join('\n'));
    if (fail) process.exit(1);
  }
})();
