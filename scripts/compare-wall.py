#!/usr/bin/env python3
"""더블 벽체 변경 전/후 비교표 — 이전 커밋(HEAD)과 현재 작업본의 계산값을 나란히."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu')

CASES = [
    ('1500×1800 더블', 'w=1500&d=1800&h=2280&gr=double&ls=even&hg=right&ds=front'),
    ('2000×2000 더블', 'w=2000&d=2000&h=2280&gr=double&ls=even&hg=right&ds=front'),
    ('2200×2400 더블', 'w=2200&d=2400&h=2280&gr=double&ls=even&hg=right&ds=front'),
    ('2400×2000 더블 + 뒤-좌 기둥', 'w=2400&d=2000&h=2280&gr=double&ls=even&hg=right&ds=front&cp=back-left&cw=450&cd=680'),
    ('2000×2000 플러스', 'w=2000&d=2000&h=2280&gr=plus&ls=even&hg=right&ds=front'),
    ('2000×2000 싱글', 'w=2000&d=2000&h=2280&gr=single&ls=even&hg=right&ds=front'),
]

def dump(src, q):
    env = dict(ENV, BP_SRC=src)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'dump-model.py'), q],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-500:])
    return json.loads(r.stdout)

def inner_len(d):
    return ' / '.join('%s %s' % (i['k'], sum(p['w'] for p in i['pcs'])) for i in d['innerInfo'])

def bom_rows(d):
    out = {}
    for b in d['bom']:
        out[b[0]] = (b[2], b[3], b[4])
    return out

def main():
    old = sys.argv[1]
    new = os.path.join(ROOT, 'blueprint.html')
    for name, q in CASES:
        a, b = dump(old, q), dump(new, q)
        print('=' * 78)
        print(name)
        print('  내벽 판 길이(합):  전 %s' % inner_len(a))
        print('                     후 %s' % inner_len(b))
        oa, ob = bom_rows(a), bom_rows(b)
        keys = [k for k in list(ob.keys()) if ('내벽' in k or '마블폼' in k or '벽판' in k)]
        for k in keys:
            print('  %-28s 전 %-22s 후 %s' % (k, oa.get(k), ob.get(k)))
        if '외벽 110 + 공기층 30 + 내벽 80' or True:
            f1 = a.get('field') if isinstance(a.get('field'), dict) else None

if __name__ == '__main__':
    main()
