#!/usr/bin/env python3
"""내벽(80) 고리 기하 검수 — 코너 기둥·문·시창 조합에서 내벽 층이 겹치거나 비지 않는지.

innerRect 규칙(blueprint.html A-101)과 같은 식으로 내벽 사각형을 만들어,
  · 서로 겹치는 면적 (0 이어야 함)
  · 전체 합 == ㄱ자 고리 면적 (외곽에서 140 ~ 220 띠)
을 본다. 문·시창 개구부는 빼고 계산한다.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AIR, IN_T, FIN = 30, 80, 110

def lshape(pos, W, D, cw, cd, a):
    """외곽선을 안쪽으로 a 만큼 들인 폴리곤. 오목 모서리(코너 기둥)는 a 만큼 더 파인다."""
    if pos == 'back-right': return [[a,a],[W-cw-a,a],[W-cw-a,cd+a],[W-a,cd+a],[W-a,D-a],[a,D-a]]
    if pos == 'back-left':  return [[cw+a,a],[W-a,a],[W-a,D-a],[a,D-a],[a,cd+a],[cw+a,cd+a]]
    if pos == 'front-left': return [[a,a],[W-a,a],[W-a,D-a],[cw+a,D-a],[cw+a,D-cd-a],[a,D-cd-a]]
    return [[a,a],[W-a,a],[W-a,D-cd-a],[W-cw-a,D-cd-a],[W-cw-a,D-a],[a,D-a]]

def area(pts):
    s = 0
    for i in range(len(pts)):
        p, q = pts[i], pts[(i+1) % len(pts)]
        s += p[0]*q[1] - q[0]*p[1]
    return abs(s)/2

def rects(d):
    W, D = d['W'], d['D']
    out = []
    for i in d['innerInfo']:
        k, a0, a1 = i['k'], i['a0'], i['a1']
        # 개구부(문·시창)는 잘라 낸다
        holes = sorted([(h['a'], h['b']) for h in (i.get('holes') or [])])
        segs, cur = [], a0
        for h in holes:
            if h[0] - cur > 0.5: segs.append((cur, h[0]))
            cur = max(cur, h[1])
        if a1 - cur > 0.5: segs.append((cur, a1))
        for (s0, s1) in segs:
            if k == 'back':   out.append((s0, FIN+AIR, s1, FIN+AIR+IN_T))
            elif k == 'front':out.append((s0, D-FIN-AIR-IN_T, s1, D-FIN-AIR))
            elif k == 'left': out.append((FIN+AIR, s0, FIN+AIR+IN_T, s1))
            elif k == 'right':out.append((W-FIN-AIR-IN_T, s0, W-FIN-AIR, s1))
            else:
                st = [x for x in d['steps'] if x['k'] == k][0]
                if k == 'stepV':
                    if st['bandSide'] == 'right': out.append((st['at']-FIN-AIR-IN_T, s0, st['at']-FIN-AIR, s1))
                    else:                          out.append((st['at']+FIN+AIR, s0, st['at']+FIN+AIR+IN_T, s1))
                else:
                    if st['bandSide'] == 'top':   out.append((s0, st['at']+FIN+AIR, s1, st['at']+FIN+AIR+IN_T))
                    else:                          out.append((s0, st['at']-FIN-AIR-IN_T, s1, st['at']-FIN-AIR))
    return out

def ring_area(d):
    W, D = d['W'], d['D']
    n = d.get('notch') or {}
    if d['innerInfo'] and any(i['k'].startswith('step') for i in d['innerInfo']):
        pass
    # 노치 정보는 모델에 없으므로 조합에서 되짚는다 (아래 CASES 에서 넘겨준다)
    return None

CASES = []
for gr in ('double',):
    for (W, D) in ((1500, 1800), (2000, 2000), (2400, 2000), (3000, 2000)):
        for cp in ('none', 'back-left', 'back-right', 'front-left', 'front-right'):
            for extra in ('', '&ws=800x800&wc=1&wn=back', '&ws=1200x800&wc=1&wn=left'):
                CASES.append((W, D, cp, extra))

def main():
    bad = 0
    for (W, D, cp, extra) in CASES:
        q = 'w=%d&d=%d&h=2280&gr=double&ls=even&hg=right&ds=front' % (W, D)
        if cp != 'none': q += '&cp=%s&cw=450&cd=680' % cp
        q += extra
        env = dict(os.environ, LD_LIBRARY_PATH='/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'dump-model.py'), q],
                           capture_output=True, text=True, env=env)
        if r.returncode != 0:
            print('FAIL dump', q, r.stderr[-300:]); bad += 1; continue
        d = json.loads(r.stdout)
        rs = rects(d)
        # 겹침
        ov = 0
        for i in range(len(rs)):
            for j in range(i+1, len(rs)):
                a, b = rs[i], rs[j]
                dx = min(a[2], b[2]) - max(a[0], b[0]); dy = min(a[3], b[3]) - max(a[1], b[1])
                if dx > 0.6 and dy > 0.6: ov += dx*dy
        tot = sum((r[2]-r[0])*(r[3]-r[1]) for r in rs)
        # 문·시창 개구부는 내벽에서도 비므로 기대 면적에서 뺀다
        hole = sum((h['b']-h['a'])*IN_T for i in d['innerInfo'] for h in (i.get('holes') or []))
        # 고리 면적 — 외곽을 140 / 220 으로 들인 ㄱ자 면적 차
        if cp == 'none':
            want = area(lshape('back-right', W, D, 0, 0, FIN+AIR)) - area(lshape('back-right', W, D, 0, 0, FIN+AIR+IN_T))
        else:
            want = area(lshape(cp, W, D, 450, 680, FIN+AIR)) - area(lshape(cp, W, D, 450, 680, FIN+AIR+IN_T))
        want -= hole
        st = 'OK ' if (ov < 1 and abs(tot-want) < 1) else 'FAIL'
        if st == 'FAIL':
            bad += 1
            print('%s %-46s 합 %.0f · 기대 %.0f · 겹침 %.0f' % (st, q, tot, want, ov))
    print('== %d 조합 중 %d 실패 ==' % (len(CASES), bad))
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
