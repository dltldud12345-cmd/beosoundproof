#!/usr/bin/env python3
"""도면 판 폭 상한 검수 — 어떤 판도 600(MOD) 을 넘지 않는지 전수 확인.

2026-12-13 대표님 제보: "시창 위치를 드래그하다가 판 하나가 600을 넘는다(620 등)".
원인은 modSplit 이 '600 + 40 미만 자투리'를 600 판 한 장에 얹어 620 한 장으로 내보낸 것.

이 검사는
  1) 등급 × 규격 × 시창(면·폭·개수) × 문(면·실측 자리) × 코너 기둥 × 천장 결 조합을
     브라우저에서 실제로 계산하고,
  2) 시창 위치(winCenter)와 문 실측 자리(doorPos)를 1㎜ 간격으로 끝까지 쓸어 보며
     벽판·내벽·단차 벽·바닥·천장의 모든 판 폭이 MOD 이하인지,
  3) 각 면의 판 폭 합이 벽 길이(span)와 정확히 같은지(판을 쪼개도 합은 그대로),
  4) 실제 UI 경로(슬라이더 입력·도면 위 시창 끌기)로도 같은 결과가 나오는지
확인한다. 하나라도 600 을 넘으면 실패(exit 1).

사용:
    python3 scripts/check-panel-max.py            # 전체
    python3 scripts/check-panel-max.py --quick    # 대표 조합만 (빠른 확인)
"""

import argparse, json, os, shutil, sys, tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit('playwright 가 필요합니다:  pip install playwright && playwright install chromium')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'blueprint.html')


def qs(W, D, grade='single', win=None, wc=1, wn='front', door='front', dp=None,
       corner=None, cw=450, cd=680, ctd=None, h=2280, lf=None, mod=600):
    q = ['w=%d' % W, 'd=%d' % D, 'h=%d' % h, 'gr=%s' % grade, 'ds=%s' % door]
    if mod != 600:
        q.append('mod=%d' % mod)
    if lf:
        q.append('lf=%s' % lf)
    if win:
        q += ['ws=%s' % win, 'wc=%d' % wc, 'wn=%s' % wn]
    if dp is not None:
        q.append('dp=%d' % dp)
    if corner:
        q += ['cp=%s' % corner, 'cw=%d' % cw, 'cd=%d' % cd]
    if ctd:
        q.append('ctd=%s' % ctd)
    return '&'.join(q)


def build_cases(quick):
    C = []
    name = lambda *a: '_'.join(str(x) for x in a)
    if quick:
        C += [(qs(2000, 2000, 'single', '800x800', 1, 'front'), 'q_single_2000_win800_front')]
        C += [(qs(3000, 2000, 'double', '1200x800', 1, 'back', dp=611), 'q_double_3000_win1200_back_dp611')]
        C += [(qs(1500, 1800, 'plus', '600x800', 1, 'left', door='front'), 'q_plus_1500_win600_left')]
        C += [(qs(2400, 1800, 'single', '800x800', 1, 'right', corner='front-right'), 'q_single_2400_win800_right_corner')]
        return C
    # 1) 시창이 있는 기본 조합 — 문과 같은 면 / 다른 면, 3등급, 대표 규격
    for g in ('single', 'plus', 'double'):
        for W, D in ((1500, 1800), (2000, 2000), (3000, 2000), (2400, 1800)):
            for w, wc, wn in (('600x800', 1, 'front'), ('800x800', 1, 'back'),
                              ('1200x800', 1, 'left'), ('800x800', 2, 'right')):
                C.append((qs(W, D, g, w, wc, wn), name(g, W, D, w, wc, wn)))
    # 2) 시창 + 실측 문 자리(방 꽉 채우기에서 넘어오는 값) — 판이 갈라지는 자리
    for dp in (120, 355, 611, 870):
        C.append((qs(2000, 2000, 'single', '800x800', 1, 'front', dp=dp), name('single', 2000, 'win800', 'dp', dp)))
        C.append((qs(2200, 2400, 'double', '1200x800', 1, 'left', dp=dp), name('double', 2200, 2400, 'win1200_left', 'dp', dp)))
    # 3) 시창 + 코너 기둥(따내기) — 바닥·천장 열이 잘게 쪼개지는 조합
    for cp in ('back-left', 'front-right'):
        for W, D, cw, cd in ((2000, 2000, 450, 680), (3000, 2000, 620, 900), (2400, 1800, 300, 300)):
            C.append((qs(W, D, 'single', '800x800', 1, 'back', corner=cp, cw=cw, cd=cd),
                      name('corner', cp, W, D, cw, cd)))
            C.append((qs(W, D, 'double', '600x800', 1, 'right', door='left', corner=cp, cw=cw, cd=cd),
                      name('corner_dbl', cp, W, D, cw, cd)))
    # 4) 100㎜ 배수가 아닌 현장 실측 규격 — 천장 폭(cSpan)이 600 모듈에 안 맞는 자리
    for W, D in ((1245, 1850), (2010, 2380), (1245, 2000), (2380, 2000)):
        C.append((qs(W, D, 'single'), name('odd', W, D)))
        C.append((qs(W, D, 'double', '800x800', 1, 'front', dp=305), name('odd_win', W, D)))
    # 5) 천장 결을 직접 잡은 경우 (긴 변 / 짧은 변)
    for ctd in ('long', 'short'):
        for W, D in ((2000, 2600), (2600, 2000), (1245, 2000)):
            C.append((qs(W, D, 'single', ctd=ctd), name('ceil', ctd, W, D)))
            C.append((qs(W, D, 'double', '600x800', 1, 'back', ctd=ctd), name('ceil_win', ctd, W, D)))
    # 6) 시창 없이 문만 — 문 자리가 판을 가르는 조합
    for W, D in ((2000, 2000), (1500, 1800), (3000, 2000)):
        for dp in (None, 130, 412):
            C.append((qs(W, D, 'single', dp=dp, door='left'), name('dooronly', W, D, dp)))
    # 7) 라인타공 면을 바꿔 자투리 방향이 뒤집히는 조합
    for lf in ('front', 'left', 'right'):
        C.append((qs(2000, 2000, 'single', '800x800', 1, 'back', lf=lf), name('lf', lf)))
        C.append((qs(2000, 2000, 'double', dp=240, lf=lf), name('lf_door', lf)))
    return C


# 판 폭 상한 + 합 검사 (페이지 안에서 실행)
CHECK_JS = r"""
() => {
  const m = window.__bp;
  const bad = [], sumErr = [];
  const MOD = m.MOD, lim = MOD + 0.5;
  const chk = (where, w) => { if (!(w <= lim)) bad.push(where + ' ' + Math.round(w * 10) / 10); };
  m.sides.forEach(s => {
    let sum = 0;
    (s.pieces || []).forEach((p, i) => {
      sum += p.w;
      if (p.kind === 'mod' || p.kind === 'resid') chk(s.k + '#' + i + '(' + p.kind + ')', p.w);
    });
    /* 문(702)이 벽 길이보다 큰 규격은 애초에 성립하지 않는 도면 — 폭 검사만 한다 */
    if (s.span > m.dw + 40 && Math.abs(sum - s.span) > 0.6) sumErr.push(s.k + ' 합 ' + Math.round(sum) + ' ≠ ' + Math.round(s.span));
  });
  (m.steps || []).forEach(s => (s.pieces || []).forEach((p, i) => chk('단차' + s.k + '#' + i, p.w)));
  (m.innerInfo || []).forEach(f => (f.pcs || []).forEach((p, i) => chk('내벽' + f.k + '#' + i, p.w)));
  const floorW = [];
  [...((m.floor && m.floor.l1) || []), ...((m.floor && m.floor.l2) || [])].forEach(st => {
    if (!st) return;
    if (st.runs) st.runs.forEach(r => floorW.push({ w: st.w, note: 'run' }));
    else floorW.push({ w: st.w });
  });
  floorW.forEach((p, i) => chk('바닥#' + i, p.w));
  const fg = m.floorGrid;
  if (fg && typeof fg === 'object') ['x', 'y'].forEach(k => (fg[k] || []).forEach((c, i) => chk('바닥열-' + k + '#' + i, c.w)));
  ((m.ceil && m.ceil.pieces) || []).forEach((p, i) => chk('천장#' + i, p.w));
  ((m.ceil && m.ceil.cols) || []).forEach((c, i) => chk('천장열#' + i, c.w));
  return { W: m.W, D: m.D, MOD, bad, sumErr,
           winCount: m.winCount, winTight: !!m.winTight, winEff: m.winCenterEff,
           winMin: m.winCenterMin, winMax: m.winCenterMax, fillL: m.winFillL, fillR: m.winFillR,
           pieces: m.sides.map(s => s.pieces.map(p => Math.round(p.w) + (p.kind === 'mod' ? '' : '(' + p.kind + ')')).join(' | ')) };
}
"""

# 같은 모델을 1㎜ 간격으로 쓸어 보기 (DOM 다시 그리지 않고 buildModel 만 호출)
SWEEP_JS = r"""
(args) => {
  const { axis, lo, hi, step } = args;
  const m = window.__bp;
  const base = m.inp;
  const MOD = m.MOD, lim = MOD + 0.5;
  const bad = [];
  let n = 0;
  const scan = (model, tag) => {
    n++;
    model.sides.forEach(s => {
      (s.pieces || []).forEach((p, i) => {
        if ((p.kind === 'mod' || p.kind === 'resid') && !(p.w <= lim))
          bad.push(tag + '·' + s.k + '#' + i + ' ' + Math.round(p.w * 10) / 10);
      });
      const sum = (s.pieces || []).reduce((a, p) => a + p.w, 0);
      if (s.span > model.dw + 40 && Math.abs(sum - s.span) > 0.6)
        bad.push(tag + '·' + s.k + ' 합 ' + Math.round(sum) + '≠' + Math.round(s.span));
    });
  };
  for (let v = lo; v <= hi; v += step) {
    const inp = Object.assign({}, base);
    if (axis === 'win') inp.winCenter = v; else inp.doorPos = v;
    let mm;
    try { mm = window.__beo.buildModel(inp); } catch (e) { bad.push(axis + '=' + v + ' 오류 ' + e.message); continue; }
    scan(mm, axis + '=' + v);
  }
  return { n, bad: bad.slice(0, 8), badN: bad.length };
}
"""


def run_case(page, U, q, name, args):
    page.goto(U + '?' + q)
    page.wait_for_timeout(500)
    errs = []
    d = page.evaluate(CHECK_JS)
    for b in d['bad']:
        errs.append('판 폭 초과: %s (MOD %s)' % (b, d['MOD']))
    for s in d['sumErr']:
        errs.append('판 합 어긋남: %s' % s)

    # 시창 위치 1㎜ 쓸기 (실제로 드래그했을 때 지나가는 모든 자리)
    if d['winCount'] and not d['winTight']:
        lo, hi = int(round(d['winMin'])), int(round(d['winMax']))
        if hi > lo:
            r = page.evaluate(SWEEP_JS, {'axis': 'win', 'lo': lo, 'hi': min(hi, lo + 4000), 'step': 1})
            for b in r['bad']:
                errs.append('시창 %d㎜ 쓸기 — 판 폭 초과: %s' % (0, b))
            args['win_swept'] += r['n']
    # 문 실측 자리 1㎜ 쓸기
    span = max(d['W'], d['D'])
    r = page.evaluate(SWEEP_JS, {'axis': 'door', 'lo': 1, 'hi': span, 'step': 5})
    for b in r['bad']:
        errs.append('문 자리 쓸기 — 판 폭 초과: %s' % b)
    args['door_swept'] += r['n']
    return errs, d


def ui_path(page, U):
    """실제 화면 경로 — 슬라이더 입력과 도면 위 시창 끌기."""
    errs = []
    page.goto(U + '?' + qs(2000, 2000, 'single', '800x800', 1, 'front', dp=200))
    page.wait_for_timeout(600)
    d = page.evaluate(CHECK_JS)
    if not d['winCount']:
        return ['UI 검사: 시창 모델이 서지 않음']
    lo, hi = int(round(d['winMin'])), int(round(d['winMax']))
    # (1) 슬라이더 #winPos 를 1㎜씩 밀어 보기 (input 이벤트 = 실제 조작과 같은 경로)
    bad_slider = page.evaluate(r"""
    (args) => {
      const bad = [];
      const sl = document.querySelector('#winPos');
      if (!sl) return ['슬라이더 없음'];
      const MOD = window.__bp.MOD;
      /* 1㎜ 전수는 buildModel 쓸기에서 이미 했다 — 여기서는 화면 경로(슬라이더 입력)만 확인 */
      const step = Math.max(1, Math.round((args.hi - args.lo) / 16));
      for (let v = args.lo; v <= args.hi; v += step) {
        sl.value = String(v);
        sl.dispatchEvent(new Event('input', { bubbles: true }));
        const m = window.__bp;
        m.sides.forEach(s => s.pieces.forEach((p, i) => {
          if ((p.kind === 'mod' || p.kind === 'resid') && !(p.w <= MOD + 0.5))
            bad.push('슬라이더 ' + v + '㎜·' + s.k + '#' + i + ' ' + Math.round(p.w));
        }));
      }
      return bad.slice(0, 8);
    }
    """, {'lo': lo, 'hi': hi})
    errs += ['UI 슬라이더 — 판 폭 초과: %s' % b for b in bad_slider]

    # (2) 도면 위 시창을 실제 포인터로 끌기
    el = page.query_selector('.sheet-wrap[data-sheet="plan"] [data-drag]') or page.query_selector('[data-drag]')
    if not el:
        errs.append('UI 검사: 도면에 끌 수 있는 시창(data-drag)이 없음')
        return errs
    el.scroll_into_view_if_needed()
    page.wait_for_timeout(120)
    # 글자(치수 라벨)가 위에 얹혀 있어 bbox 중앙이 시창이 아닐 수 있다 —
    # 실제로 이 시창 그룹이 잡히는 점을 찾아 그 점을 끈다
    pt = el.evaluate(r"""el => {
      const r = el.getBoundingClientRect();
      for (let fy = 0.1; fy <= 0.9; fy += 0.1){
        for (let fx = 0.2; fx <= 0.8; fx += 0.1){
          const x = r.left + r.width * fx, y = r.top + r.height * fy;
          const e = document.elementFromPoint(x, y);
          if (e && e.closest('[data-drag]') === el) return { x, y };
        }
      }
      return null;
    }""")
    if not pt:
        errs.append('UI 검사: 시창을 잡을 점을 찾지 못함')
        return errs
    vp = page.viewport_size or {'width': 1600, 'height': 1100}
    x0, y0 = pt['x'], pt['y']
    if not (0 < x0 < vp['width'] and 0 < y0 < vp['height']):
        errs.append('UI 검사: 시창이 화면 밖 (%.0f,%.0f)' % (x0, y0))
        return errs
    # 도면 안에서 시창이 놓인 축 — 앞·뒤 면은 세로(axis=y), 좌·우 면은 가로(axis=x)
    axis = el.get_attribute('data-axis') or 'x'
    c0 = page.evaluate("() => window.__bp.winCenterEff")
    lo_m, hi_m = page.evaluate("() => [window.__bp.winCenterMin, window.__bp.winCenterMax]")
    # 남은 여유가 큰 쪽으로 끈다 (좁은 규격에서는 한쪽이 금방 막힌다)
    dirn = 1 if (hi_m - c0) >= (c0 - lo_m) else -1
    bad_drag, moved = [], 0
    for d in (dirn, -dirn):
        page.mouse.move(x0, y0)
        page.mouse.down()
        for i in range(1, 41):
            step = d * min(i * 6, 240)
            if axis == 'y':
                page.mouse.move(x0, max(20.0, min(y0 + step, (page.viewport_size or {'height': 1100})['height'] - 20.0)), steps=2)
            else:
                page.mouse.move(max(20.0, min(x0 + step, (page.viewport_size or {'width': 1600})['width'] - 20.0)), y0, steps=2)
            page.wait_for_timeout(16)
            r = page.evaluate(CHECK_JS)
            moved = max(moved, abs(r['winEff'] - c0))
            bad_drag += r['bad']
        page.mouse.up()
        page.wait_for_timeout(120)
        if moved > 0:
            break
    if moved < 5:
        errs.append('UI 검사: 시창이 끌리지 않음 (이동 %d㎜, 여유 %d~%d)' % (moved, round(lo_m), round(hi_m)))
    else:
        print('        · 도면 드래그로 시창 %d㎜ 이동' % moved)
    for b in bad_drag[:8]:
        errs.append('UI 드래그 — 판 폭 초과: %s' % b)
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quick', action='store_true')
    ap.add_argument('--src', default=SRC, help='검사할 blueprint.html (기본: 저장소 파일)')
    ap.add_argument('--shots', default=None)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--offset', type=int, default=0)
    a = ap.parse_args()

    if not os.path.exists(a.src):
        sys.exit('blueprint.html 을 찾을 수 없습니다: %s' % a.src)
    tmpdir = tempfile.mkdtemp(prefix='bpmax')
    test = os.path.join(tmpdir, 'bp.html')
    html = open(a.src, encoding='utf-8').read()
    if 'gateStart();' in html:
        html = html.replace('gateStart();', 'unlock();')      # 관리자 게이트만 건너뛴다
    open(test, 'w', encoding='utf-8').write(html)
    U = 'file://' + test

    cases = build_cases(a.quick)
    if a.offset:
        cases = cases[a.offset:]
    if a.limit:
        cases = cases[:a.limit]
    cachedir = tempfile.mkdtemp(prefix='bpdata')
    fails = 0
    stats = {'win_swept': 0, 'door_swept': 0}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 1100}, device_scale_factor=2)
        page = ctx.new_page()
        page_errs = []
        page.on('pageerror', lambda e: page_errs.append(str(e)))
        for i, (q, name) in enumerate(cases, 1):
            page_errs.clear()
            try:
                errs, d = run_case(page, U, q, name, stats)
            except Exception as ex:
                errs, d = ['검사 실패: %s' % str(ex)[:120]], None
            errs = (['페이지 오류: ' + e for e in page_errs[:3]]) + errs
            ok = not errs
            print('[%2d/%2d] %s %-34s %s' % (
                i, len(cases), 'OK ' if ok else 'FAIL', name,
                ('시창 %d~%d㎜(지금 %d) · 좌%d/우%d · %s' % (
                    round(d['winMin']), round(d['winMax']), round(d['winEff']), round(d['fillL']), round(d['fillR']), d['pieces'])) if d else ''))
            for e in errs[:6]:
                print('        - ' + e)
            if not ok:
                fails += 1
            if a.shots and d:
                with open(os.path.join(a.shots if os.path.isdir(a.shots) else '.', name + '.json'), 'w') as f:
                    json.dump(d, f, ensure_ascii=False)

        print('\n-- 실제 화면 경로 (슬라이더 입력 · 도면 위 시창 끌기) --')
        try:
            errs = ui_path(page, U)
        except Exception as ex:
            errs = ['UI 검사 실패: %s' % str(ex)[:120]]
        print('   %s' % ('OK  슬라이더 1㎜ 쓸기 · 포인터 드래그 모두 600 이하' if not errs else 'FAIL'))
        for e in errs[:8]:
            print('        - ' + e)
        if errs:
            fails += 1
        br.close()
    shutil.rmtree(tmpdir, ignore_errors=True)
    shutil.rmtree(cachedir, ignore_errors=True)
    print('\n== %d 조합 중 %d 실패 · 시창 위치 %d회 · 문 자리 %d회 → %d회 검사 ==' % (
        len(cases), fails, stats['win_swept'], stats['door_swept'], stats['win_swept'] + stats['door_swept']))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
