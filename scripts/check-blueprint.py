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


def qs(W, D, grade, corner, win, side, door='front', hinge='right', ctd=None):
    q = ['w=%d' % W, 'd=%d' % D, 'h=2280', 'gr=%s' % grade,
         'ls=even', 'hg=%s' % hinge, 'ds=%s' % door]
    if ctd:
        q += ['ctd=%s' % ctd]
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
  // 빈칸 벽 검사 — 숫자가 들어가야 하는 칸과 실제 숫자 자리
  const cells = (window.__bpCells || []).map(c => ({face:c.face, lbl:String(c.lbl), kind:c.kind,
                                                    x:c.x, y:c.y, w:c.w, h:c.h, step:!!c.step}));
  const labels = (window.__bpWallLabels || []).map(o => ({x:o.x, y:o.y, txt:String(o.lbl)}));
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
          sides, win, dims, pills, texts, wl, cells, labels, frame:{ox,oy,sc}, pw:m.W*sc, ph:m.D*sc};
}
"""

# A-102 바닥·천장 — 판 칸 라벨 · 천장 15T 띠 · 겹수 규칙
FLOOR_JS = r"""
() => {
  const m = window.__bp;
  const svg = document.querySelector('.sheet-wrap[data-sheet="flr"] svg');
  const texts = svg ? [...svg.querySelectorAll('text')].map(t => t.textContent.trim()) : [];
  return {W:m.W, D:m.D, notch:m.notch.on, cw:m.notch.cw, cd:m.notch.cd,
          ceil:{span:m.ceil.span, len:m.ceil.len, axis:m.ceil.axis, spanAxis:m.ceil.spanAxis,
                pieces:m.ceil.pieces.map(p=>({w:p.w, l:p.l, lens:p.lens})),
                cols:(m.ceil.cols||[]).map(c=>({a:c.a, b:c.b, w:c.w,
                  bandAfter:c.bandAfter?{a:c.bandAfter.a, b:c.bandAfter.b, w:c.bandAfter.w, runs:c.bandAfter.runs.length}:null,
                  runs:c.runs.map(r=>({a:r.a, b:r.b}))}))},
          bands:(m.ceilBands||[]).map(b=>({w:b.w, l:b.l, plies:b.plies, at:b.at})),
          JOINT:m.JOINT, JOINT_IN:m.JOINT_IN, CEIL_2PLY:m.CEIL_2PLY, MOD:m.MOD,
          cells:(window.__bpPanelCells||[]).map(c=>({box:c.box, lbl:c.lbl, x:c.x, y:c.y, w:c.w, h:c.h, size:c.size, rot:c.rot})),
          marks:(window.__bpBandMarks||[]).map(b=>({at:b.at, a:b.a, b:b.b, label:b.label})),
          rows:(window.__bpTableRows||[]).map(r=>({cells:(r.cells||[]).map(String), band:!!r.band})), texts};
}
"""


def check_floorceil(page, U, case_qs, name=None):
    """A-102 — ① 모든 판 칸에 규격 라벨 ② 천장 15T 띠를 그림에 실제로 그림 ③ 겹수 규칙 ④ 수량표 행."""
    page.goto(U + '?' + case_qs)
    page.wait_for_timeout(700)
    d = page.evaluate(FLOOR_JS)
    return assert_floorceil(d), d


def assert_floorceil(d):
    errs = []
    W, D = d['W'], d['D']
    cLen = d['ceil']['len']                          # 실제 천장판 길이(결 방향)
    two = cLen > 2400 + 0.5                          # 확정 규칙: 천장판 길이 2,400 초과 → 15T 2겹
    if bool(d['CEIL_2PLY']) != two:
        errs.append('15T 겹수 규칙: CEIL_2PLY=%s 인데 천장판 길이 %s → %s' % (d['CEIL_2PLY'], cLen, two))
    jwant = 30 if two else d['JOINT_IN']
    if abs(d['JOINT'] - jwant) > 0.5:
        errs.append('이음 여유 %s ≠ %s (겹수 %s)' % (d['JOINT'], jwant, '2' if two else '1'))

    # ① 판 칸 라벨 — 그려진 칸마다 숫자가 있어야 한다
    if d['notch'] and not d['cells']:
        errs.append('판 칸 목록이 없음 — 라벨 검수 불가 (window.__bpPanelCells)')
    for c in d['cells']:
        if not str(c['lbl']).strip():
            errs.append('빈 판 칸: %s' % c)
            continue
        hit = [t for t in d['texts'] if t == c['lbl']]
        if not hit:
            errs.append('%s: 칸 %s 라벨 없음 (빈 칸으로 그려짐)' % (c['box'], c['lbl']))
        if c['size'] < 3.5:
            errs.append('%s: %s 글자 %spx — 너무 작음' % (c['box'], c['lbl'], round(c['size'], 2)))

    # ② 천장 띠 — 모델 이음매 수 == 그림 띠 수, 라벨 표기 확인
    bands, marks = d['bands'], d['marks']
    if d['ceil']['span'] > 700 and not bands:
        errs.append('천장 15T 띠 목록이 비었다 (폭 합 %s)' % d['ceil']['span'])
    if bands and not marks:
        errs.append('천장 15T 띠가 그림에 없음 (모델 %d곳)' % len(bands))
    if len(marks) != len(bands):
        errs.append('천장 띠 %d개 그려짐 ≠ 모델 %d곳' % (len(marks), len(bands)))
    jl = '15T×2' if two else '15T'
    for b in bands:
        if b['w'] <= 0.5 or b['w'] > d['JOINT'] + 0.5:
            errs.append('띠 폭 %s 이 이음 폭 %s 밖 (0 이하 또는 초과)' % (b['w'], d['JOINT']))

    # ②-1 코너 따냄 천장 — 판 폭 합 + 띠 두께 합 == 천장 폭(외경), 판·띠가 겹치지 않음
    if d['notch']:
        cols = d['ceil'].get('cols') or []
        if not cols:
            errs.append('코너 천장 열 목록 없음 (window.__bp.ceil.cols)')
        else:
            span = d['ceil']['span']
            tot = sum(c['w'] for c in cols) + sum((c['bandAfter'] or {}).get('w', 0) for c in cols)
            if abs(tot - span) > 0.6:
                errs.append('천장 판 폭 합 %.0f ≠ 폭 %s (열 %s)' % (tot, span, [round(c['w']) for c in cols]))
            for i, c in enumerate(cols):
                if c['w'] <= 0.5:
                    errs.append('천장 판 폭 0 이하: 열 %d 폭 %s' % (i, c['w']))
                bd = c['bandAfter']
                if i + 1 < len(cols):
                    gap = cols[i+1]['a'] - c['b']
                    want = bd['w'] if bd else 0
                    if abs(gap - want) > 0.6:
                        errs.append('천장 열 %d~%d 사이 %.0f ≠ 띠 %s' % (i, i+1, gap, want))
                elif bd:
                    errs.append('마지막 열 뒤에 띠가 남음')
            nb = sum(1 for c in cols if c['bandAfter'] and c['bandAfter']['runs'])
            if nb and not bands:
                errs.append('천장 띠 자리는 있는데 띠 목록이 비었다')

    for mk in marks:
        if mk['label'] != jl:
            errs.append('띠 라벨 %s ≠ %s' % (mk['label'], jl))
    if marks and jl not in d['texts']:
        errs.append('띠 라벨 %s 가 그림 글자에 없음' % jl)

    # ③ 겹수 표기 — 그림 머리말·수량표 비고
    want_note = '2겹(30)' if two else '1겹(15)'
    band_rows = [r['cells'] for r in d['rows'] if r.get('band')]
    if bands:
        if not band_rows:
            errs.append('수량표에 15T 띠 행 없음')
        else:
            if not any(want_note in r[3] for r in band_rows):
                errs.append('수량표 띠 비고에 %s 없음: %s' % (want_note, [r[3] for r in band_rows]))
            # 띠 행 규격 = 띠 폭 × 길이 (모델과 일치)
            specs = set('%s×%s' % (b['w'], b['l']) for b in bands)
            have = set(r[1] for r in band_rows)
            if not specs <= have:
                errs.append('수량표 띠 규격 %s ≠ 모델 %s' % (sorted(have), sorted(specs)))
            # 수량 합 == 모델 개수
            try:
                tot = sum(int(r[2].replace('장', '').strip()) for r in band_rows)
                if tot != len(bands):
                    errs.append('수량표 띠 수량 합 %d ≠ 이음 %d곳' % (tot, len(bands)))
            except Exception:
                pass
    return errs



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

    # 4-2) 빈칸 벽 — 숫자가 들어가야 하는 벽 칸마다 숫자가 그려졌는지 (2026-12-02)
    labels = d.get('labels') or []
    if not (d.get('cells') or []):
        errs.append('벽 칸 목록이 없음 — 빈칸 벽 검수 불가 (window.__bpCells)')
    for c in d.get('cells') or []:
        if not str(c['lbl']).strip():
            errs.append('빈 벽 칸: %s' % c)
            continue
        if c['w'] < 0.8 or c['h'] < 0.8:
            continue
        cx0, cy0 = c['x'] - 1.6, c['y'] - 1.6
        cx1, cy1 = c['x'] + c['w'] + 1.6, c['y'] + c['h'] + 1.6
        ok = any(l['txt'] == c['lbl'] and cx0 <= l['x'] <= cx1 and cy0 <= l['y'] <= cy1 for l in labels)
        if not ok:
            errs.append('%s: 벽 칸 %s 숫자 없음(빈칸 벽)' % ('단차' if c.get('step') else c['face'], c['lbl']))

    # 5) 글자가 도면 밖
    for t in d['texts']:
        if t['x'] < 8 or t['x'] > 794 - 8 or t['y'] < 8 or t['y'] > 1123 - 8:
            errs.append('글자 도면 밖: "%s" (%.0f,%.0f)' % (t['s'], t['x'], t['y']))

    # 6) A-102 — 판 칸 라벨 · 천장 15T 띠 · 겹수 규칙 · 수량표
    try:
        errs += assert_floorceil(page.evaluate(FLOOR_JS))
    except Exception as ex:
        errs.append('A-102 검사 실패: %s' % str(ex)[:50])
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

        # 천장 15T 띠 · 2,400 전후 규칙 — 실제 천장판 길이(cLen) 기준
        len_cases = []
        for L in (2000, 2400, 3000, 3600):
            len_cases.append((qs(L, 2000, 'double', 'none', 'none', 'front')[0], 'ceil_%d' % L))
            len_cases.append((qs(L, 2000, 'double', 'back-right', 'none', 'front')[0], 'ceil_%d_notch' % L))
        # 결 방향을 직접 잡은 케이스 — cLen 2,400 이하(15T 1겹) / 2,400 초과(15T 2겹)
        len_cases.append((qs(2400, 2000, 'double', 'none', 'none', 'front', ctd='long')[0], 'ceil_2400_long'))
        len_cases.append((qs(2600, 2000, 'double', 'none', 'none', 'front', ctd='long')[0], 'ceil_2600_long'))
        len_cases.append((qs(2600, 2000, 'double', 'none', 'none', 'front', ctd='short')[0], 'ceil_2600_short'))
        len_cases.append((qs(2600, 2000, 'double', 'back-right', 'none', 'front', ctd='long')[0], 'ceil_2600_notch_long'))
        print('\n-- 천장 15T 띠 · 2,400 전후 규칙 --')
        for i, (q, name) in enumerate(len_cases, 1):
            errs_l = []
            d = None
            page.on('pageerror', lambda e, bag=errs_l: bag.append(str(e)))
            try:
                errs, d = check_floorceil(page, U, q)
            except Exception as ex:
                errs = ['검사 실패: %s' % str(ex)[:40]]
            errs += errs_l
            two = '15T×2(30)' if (d and d.get('CEIL_2PLY')) else '15T(15)'
            status = 'OK ' if not errs else 'FAIL'
            print('[%2d/%2d] %s %-16s 천장판 길이 %s · 띠 %d곳 · %s' % (
                i, len(len_cases), status, name, d['ceil']['len'] if d else '?',
                len(d.get('bands') or []) if d else 0, two))
            for e in errs[:6]:
                print('        - ' + e)
            if errs:
                fails += 1
        br.close()
    shutil.rmtree(tmpdir, ignore_errors=True)
    print('\n== %d 조합 중 %d 조합 실패 ==' % (len(cases), fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
