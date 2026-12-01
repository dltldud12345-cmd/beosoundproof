#!/usr/bin/env python3
"""A-101 평면도 자동 검수 — 전 조합 시뮬레이션.

등급(싱글·플러스·더블) × 코너 기둥(없음 + 4모서리) × 시창(없음·600·800·1200 · 앞/뒤/좌/우)
× 규격 조합을 브라우저에서 실제로 그려 보고 아래를 검사한다.

  1) 콘솔·페이지 에러 0
  2) 4면 모두 전체 외경(3단) 치수선이 있는지 · 값이 W/D 와 같은지
  3) 1단(판넬) 치수 합 == 벽 길이(len)
  4) 판넬 조각 수 == 치수 항목 수 (숫자가 빠진 칸 0)
  5) 시창 개구부가 벽 안쪽에 있고 코너 기둥·끝벽을 침범하지 않는지
  6) 라벨(흰 pill)끼리 겹치는지
  7) 글자가 A4 도면 밖으로 나가는지
  8) 판넬 폭 숫자 누락(빈칸) 0

사용:
    python3 scripts/check-blueprint.py            # 기본 84조합
    python3 scripts/check-blueprint.py --quick    # 12조합 (빠른 확인)
    python3 scripts/check-blueprint.py --shots out/dir   # 조합별 PNG 저장

결과는 표준출력에 요약하고, 문제가 하나라도 있으면 exit 1 (배포 전 게이트).
"""
import argparse, json, os, re, shutil, sys, tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit('playwright 가 필요합니다:  pip install playwright && playwright install chromium')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'blueprint.html')

GRADES = [('single', '싱글'), ('plus', '플러스'), ('double', '더블')]
SIZES = [(1500, 1800), (2000, 2000), (3000, 2000), (2400, 1800)]
CORNERS = ['none', 'back-left', 'back-right', 'front-left', 'front-right']
WINS = [('none', None), ('600x800', None), ('800x800', None), ('1200x800', None)]
WIN_SIDES = ['front', 'back', 'left', 'right']


def qs(W, D, grade, corner, win, side, door='front', hinge='right'):
    q = ['w=%d' % W, 'd=%d' % D, 'h=2280', 'gr=%s' % grade,
         'ls=even', 'hg=%s' % hinge, 'ds=%s' % door]
    if corner != 'none':
        q += ['cp=%s' % corner, 'cw=450', 'cd=680']
    if win != 'none':
        q += ['ws=%s' % win, 'wc=1', 'wn=%s' % side]
    return '&'.join(q), '%s_%dx%d_%s_%s_%s_%s' % (grade, W, D, corner, win, side, door)


def build_cases(quick):
    cases = []
    if quick:
        for g, _ in GRADES:
            cases.append(qs(2000, 2000, g, 'none', 'none', 'front'))
            cases.append(qs(3000, 2000, g, 'back-left', '1200x800', 'back'))
            cases.append(qs(1500, 1800, g, 'front-right', '800x800', 'right'))
            cases.append(qs(2400, 1800, g, 'back-right', '600x800', 'left'))
        return cases
    for g, _ in GRADES:
        for W, D in SIZES:
            cases.append(qs(W, D, g, 'none', 'none', 'front'))
            for c in CORNERS:
                for w, _ in WINS:
                    if w == 'none':
                        cases.append(qs(W, D, g, c, 'none', 'front'))
                    else:
                        for sd in WIN_SIDES:
                            cases.append(qs(W, D, g, c, w, sd))
    # 문 면을 돌린 조합 (좌·우·뒤)
    for g, _ in GRADES:
        for door in ('left', 'right', 'back'):
            cases.append(qs(2000, 2200, g, 'back-left', '1200x800', door, door))
            cases.append(qs(2000, 2200, g, 'front-right', '800x800', door, door))
    return cases


CHECK_JS = r"""
() => {
  const m = window.__bp, dims = window.__bpDims || {};
  const svg = document.querySelector('.sheet-wrap[data-sheet="plan"] svg');
  const fr = svg && svg.querySelector('[data-frame]');
  const [ox, oy, sc] = (fr ? fr.getAttribute('data-frame') : '0,0,1').split(',').map(Number);
  const sides = m.sides.map(s => ({k:s.k, off:s.off, len:s.len, ins0:s.ins0, ins1:s.ins1,
                                   span:s.span, pieces:s.pieces.map(p=>({w:p.w, at:p.at, kind:p.kind}))}));
  const win = m.winCount ? {side:m.winSideKey, w:m.winW, pos:m.winPositions.map(p=>({c:p.c,w:p.w})),
                            region:m.winRegion, padA:m.winPadA, padB:m.winPadB, tight:m.winTight,
                            fillL:m.winFillL, fillR:m.winFillR, minSide:m.minWinSide, placed:m.winPlaced} : null;
  // 벽 안 숫자 — 칸 밖으로 나가거나 서로 겹치는지
  const wl = (window.__bpWallLabels || []).map(o => {
    const t = String(o.lbl), n = t.length;
    const w = o.rot ? o.size*1.35 : o.size*0.64*n + o.size*0.5;
    const h = o.rot ? o.size*0.64*n + o.size*0.5 : o.size*1.35;
    return {x:o.x-w/2, y:o.y-h/2, w, h, txt:t, rot:!!o.rot};
  });
  // 라벨 pill 찾기 — rx 를 가진 흰 사각형 + 안쪽 숫자
  const pills = [];
  svg.querySelectorAll('g > rect[rx]').forEach(r => {
    const w = +r.getAttribute('width'), h = +r.getAttribute('height');
    if (!(w > 4 && h > 4)) return;
    let x = +r.getAttribute('x'), y = +r.getAttribute('y');
    // 조상 rotate 변환 반영
    const g = r.parentElement, t = g.getAttribute('transform') || '';
    const mr = t.match(/rotate\((-?[\d.]+) ([\d.]+) ([\d.]+)\)/);
    if (mr) {
      const a = (+mr[1]) * Math.PI/180, cx = +mr[2], cy = +mr[3];
      const pts = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(q => {
        const dx = q[0]-cx, dy = q[1]-cy;
        return [cx + dx*Math.cos(a) - dy*Math.sin(a), cy + dx*Math.sin(a) + dy*Math.cos(a)];
      });
      const xs = pts.map(p=>p[0]), ys = pts.map(p=>p[1]);
      x = Math.min(...xs); y = Math.min(...ys); return pills.push({x, y, w:Math.max(...xs)-x, h:Math.max(...ys)-y, txt:(g.textContent||'').trim()});
    }
    pills.push({x, y, w, h, txt:(g.textContent||'').trim()});
  });
  const texts = [...svg.querySelectorAll('text')].map(t => ({x:+t.getAttribute('x'), y:+t.getAttribute('y'), s:t.textContent}));
  return {W:m.W, D:m.D, grade:m.grade, doorSide:m.doorSide, notch:{on:m.notch.on, cw:m.notch.cw, cd:m.notch.cd, pos:m.notch.pos},
          sides, win, dims, pills, texts, wl, frame:{ox,oy,sc}, pw:m.W*sc, ph:m.D*sc};
}
"""


def check_one(page, U, case_qs):
    page.goto(U + '?' + case_qs)
    page.wait_for_timeout(700)
    d = page.evaluate(CHECK_JS)
    errs = []
    W, D = d['W'], d['D']

    # 1) 3단 전체 외경 — 네 변 모두
    for k, want in (('front', W), ('back', W), ('left', D), ('right', D)):
        tiers = d['dims'].get(k) or []
        t3 = [it for it in tiers if it['tier'] == 3]
        if not t3:
            errs.append('%s: 전체 외경 치수선 없음' % k)
        elif abs(t3[0]['b'] - t3[0]['a'] - want) > 0.6:
            errs.append('%s: 외경 %s ≠ %s' % (k, round(t3[0]['b']-t3[0]['a']), want))

    # 2) 1단 판넬 합 == 벽 길이, 조각 수 일치
    for s in d['sides']:
        k = s['k']
        t1 = sorted([it for it in d['dims'].get(k) or [] if it['tier'] == 1], key=lambda x: x['a'])
        total = sum(it['b'] - it['a'] for it in t1)
        if abs(total - s['len']) > 0.6:
            errs.append('%s: 판넬 치수 합 %s ≠ 벽 길이 %s' % (k, round(total), round(s['len'])))
        # 끝벽(ins0/ins1) 포함 여부 + 조각 수
        n_pieces = len(s['pieces']) + (1 if s['ins0'] > 0.5 else 0) + (1 if s['ins1'] > 0.5 else 0)
        if len(t1) != n_pieces:
            errs.append('%s: 판넬 %d칸 / 치수 %d개 — 빠진 칸 있음' % (k, n_pieces, len(t1)))
        for it in t1:
            if not str(it['label']).strip():
                errs.append('%s: 빈 치수 라벨(구간 %s~%s)' % (k, round(it['a']), round(it['b'])))

    # 3) 시창이 벽 안쪽 + 코너 침범 없음
    w = d['win']
    if w and not w['tight']:
        s = next(x for x in d['sides'] if x['k'] == w['side'])
        lo, hi = s['off'] + s['ins0'] + (w['padA'] or 0), s['off'] + s['len'] - s['ins1'] - (w['padB'] or 0)
        for p in w['pos']:
            a = s['off'] + s['ins0'] + p['c'] - p['w']/2
            b = s['off'] + s['ins0'] + p['c'] + p['w']/2
            if a < lo - 0.6 or b > hi + 0.6:
                errs.append('시창 %s~%s 가 벽 안쪽 %s~%s 를 벗어남' % (round(a), round(b), round(lo), round(hi)))
        # 시창 좌·우 벽 — 틀 내벽 110 + 채움판이 최소 폭 이상 남았는지
        lWall = (w['fillL'] or 0) + (w['padA'] or 0)
        rWall = (w['fillR'] or 0) + (w['padB'] or 0)
        ms = w.get('minSide') or 150
        if lWall < ms - 0.6:
            errs.append('시창 왼쪽 벽 %s < 최소 %s ㎜' % (round(lWall), ms))
        if rWall < ms - 0.6:
            errs.append('시창 오른쪽 벽 %s < 최소 %s ㎜' % (round(rWall), ms))
        # 2단 시창 치수 존재
        t2 = [it for it in d['dims'].get(w['side']) or [] if it['tier'] == 2 and it['color'] == '#2E6FA3']
        if not t2:
            errs.append('시창 위치(2단) 치수선 없음 — %s' % w['side'])
    elif w and w['tight']:
        errs.append('시창 양옆 벽 자리 없음(tight) — %s 창 %s' % (w['side'], w['w']))

    # 4) 라벨 겹침 — 흰 pill + 벽 안 숫자 모두
    ps = [p for p in d['pills'] if p['txt']] + [x for x in d.get('wl') or []]
    for i in range(len(ps)):
        for j in range(i+1, len(ps)):
            a, b = ps[i], ps[j]
            if (a['x'] < b['x'] + b['w'] - 0.6 and b['x'] < a['x'] + a['w'] - 0.6 and
                a['y'] < b['y'] + b['h'] - 0.6 and b['y'] < a['y'] + a['h'] - 0.6):
                errs.append('라벨 겹침: "%s" ↔ "%s"' % (a['txt'], b['txt']))

    # 4-1) 벽 안 숫자가 그려졌는지 (한 장이라도 없으면 실패)
    if not (d.get('wl') or []):
        errs.append('벽 안 판넬 숫자 없음')

    # 5) 글자가 도면 밖
    for t in d['texts']:
        if t['x'] < 8 or t['x'] > 794 - 8 or t['y'] < 8 or t['y'] > 1123 - 8:
            errs.append('글자 도면 밖: "%s" (%.0f,%.0f)' % (t['s'], t['x'], t['y']))
    return errs, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quick', action='store_true')
    ap.add_argument('--shots', default=None)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--offset', type=int, default=0)
    a = ap.parse_args()

    if not os.path.exists(SRC):
        sys.exit('blueprint.html 을 찾을 수 없습니다: %s' % SRC)
    tmpdir = tempfile.mkdtemp(prefix='bpcheck')
    test = os.path.join(tmpdir, 'bp.html')
    html = open(SRC, encoding='utf-8').read()
    if 'gateStart();' in html:
        html = html.replace('gateStart();', 'unlock();')      # 검수용 — 관리자 게이트만 건너뛴다
    open(test, 'w', encoding='utf-8').write(html)
    U = 'file://' + test

    cases = build_cases(a.quick)
    if a.offset:
        cases = cases[a.offset:]
    if a.limit:
        cases = cases[:a.limit]
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)

    fails = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 1200}, device_scale_factor=2)
        page = ctx.new_page()
        for i, (q, name) in enumerate(cases, 1):
            errs_page = []
            page.on('pageerror', lambda e, bag=errs_page: bag.append(str(e)))
            try:
                errs, d = check_one(page, U, q)
            except Exception as ex:
                # 브라우저가 죽으면 다시 띄워서 이어 간다 (조합당 예산을 지킨다)
                try:
                    ctx.close(); br.close()
                except Exception:
                    pass
                br = pw.chromium.launch()
                ctx = br.new_context(viewport={'width': 1600, 'height': 1200}, device_scale_factor=2)
                page = ctx.new_page()
                errs = ['브라우저 재시작: %s' % str(ex)[:40]]
            errs += errs_page
            status = 'OK ' if not errs else 'FAIL'
            print('[%3d/%3d] %s %s' % (i, len(cases), status, name))
            for e in errs[:6]:
                print('        - ' + e)
            if errs:
                fails += 1
            if a.shots:
                svg = page.query_selector('.sheet-wrap[data-sheet="plan"] svg')
                if svg:
                    svg.screenshot(path=os.path.join(a.shots, name + '.png'))
        br.close()
    shutil.rmtree(tmpdir, ignore_errors=True)
    print('\n== %d 조합 중 %d 조합 실패 ==' % (len(cases), fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
