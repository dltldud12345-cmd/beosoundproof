#!/usr/bin/env python3
"""중앙등 규격 자동 검수 — 실내(내경) 4.0㎡ 기준 원형 / 정사각 640×640 단일 규격.

2026-12-13 대표 확정(#43251 · 「그냥 정사각으로 가자 우리가 개별로 사기 어려워」 /
#43254 · 「640 640 짜리로 가던지」)을 도면이 계속 지키는지 본다.

  · 4.0㎡ 미만 : 원형 Ø370 · 18~20W
  · 4.0㎡ 이상 : 정사각 640×640 · 50W  (직사각 300×1,200 분기는 폐기)

검사 항목 (조합마다)
  1) 페이지·콘솔 에러 0
  2) window.__bp.cen 의 type·w·d·watt·label 이 기준과 같은지
  3) A-101 평면도 글자에 중앙등 이름이 실렸는지
  4) A-102 산출 근거 카드의 '중앙등 분기 검산' 줄이 같은 이름인지
  5) A-104B 자재 발주표 조명 행에 '중앙등 정사각 640×640 50W' / '중앙등 원형 Ø370 18~20W'
  6) A-105 현장 타공 가이드에 중앙등 이름
  7) 어느 시트에도 폐기한 '300×1,200' 이 남아 있지 않은지

사용:
    python3 scripts/check-ceiling-light.py            # 기본 8조합
    python3 scripts/check-ceiling-light.py --shots out/dir
"""
import argparse, os, sys, tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit('playwright 가 필요합니다:  pip install playwright && playwright install chromium')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'blueprint.html')

# (W, D, 등급) — 경계 2개(내경 4.00㎡ / 3.96㎡)를 싱글로 함께 본다
CASES = [
    (1500, 1800, 'single'),   # 내경 1280×1580 = 2.02㎡ → 원형
    (2000, 2000, 'single'),   # 1780×1780 = 3.17㎡ → 원형
    (2210, 2210, 'single'),   # 1990×1990 = 3.96㎡ → 원형 (경계 아래)
    (2220, 2220, 'single'),   # 2000×2000 = 4.00㎡ → 정사각 (경계 위)
    (2200, 2400, 'single'),   # 1980×2180 = 4.32㎡ → 정사각
    (2400, 3000, 'single'),   # 2180×2780 = 6.06㎡ → 정사각
    (2000, 2000, 'double'),   # 1560×1560 = 2.43㎡ → 원형
    (3000, 3000, 'double'),   # 2560×2560 = 6.55㎡ → 정사각
]

TEXT_JS = r"""
() => {
  const out = {};
  document.querySelectorAll('.sheet-wrap').forEach(w => {
    const svg = w.querySelector('svg');
    out[w.getAttribute('data-sheet')] = svg ? (svg.textContent || '') : '';
  });
  const rc = document.querySelector('.rules-card');
  const m = window.__bp;
  return { sheets: out, rules: rc ? (rc.textContent || '') : '', cen: m ? m.cen : null };
}
"""


def cen_expect(W, D, grade):
    fin = 220 if grade != 'single' else 110
    inner = (W - 2 * fin) * (D - 2 * fin)
    if inner < 4.0e6 - 1e-6:
        return dict(type='round', w=370, d=370, watt='18~20W', name='원형',
                    short='원형', label='원형 Ø370 · 18~20W')
    return dict(type='square', w=640, d=640, watt='50W', name='정사각 640×640',
                short='정사각 640×640', label='정사각 640×640 · 50W')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shots', default=None, metavar='DIR')
    a = ap.parse_args()

    html = open(SRC, encoding='utf-8').read()
    if 'gateStart();' in html:
        html = html.replace('gateStart();', 'unlock();')
    tmpdir = tempfile.mkdtemp(prefix='cencheck')
    test = os.path.join(tmpdir, 'bp.html')
    open(test, 'w', encoding='utf-8').write(html)
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)

    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for (W, D, grade) in CASES:
            ctx = br.new_context(viewport={'width': 1600, 'height': 1200}, device_scale_factor=2)
            page = ctx.new_page()
            errs = []
            page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: errs.append(str(e)))
            q = 'w=%d&d=%d&h=2280&gr=%s&ls=even&hg=right&ds=front' % (W, D, grade)
            page.goto('file://' + test + '?' + q)
            page.wait_for_timeout(1100)
            d = page.evaluate(TEXT_JS)
            cen = d['cen'] or {}
            exp = cen_expect(W, D, grade)
            tag = '%s_%dx%d' % (grade, W, D)
            fails = []

            if errs:
                fails.append('에러 %d건: %s' % (len(errs), errs[0][:120]))
            if cen.get('type') != exp['type']:
                fails.append('cen.type %r != %r' % (cen.get('type'), exp['type']))
            if cen.get('w') != exp['w'] or cen.get('d') != exp['d']:
                fails.append('cen.w×d %s×%s != %s×%s' % (cen.get('w'), cen.get('d'), exp['w'], exp['d']))
            if cen.get('watt') != exp['watt']:
                fails.append('cen.watt %r != %r' % (cen.get('watt'), exp['watt']))

            sh = d['sheets']
            if '중앙등 ' + exp['short'] not in sh.get('plan', ''):
                fails.append('A-101 에 %r 없음' % exp['short'])
            if '중앙등 분기 검산' not in d['rules'] or exp['label'] not in d['rules']:
                fails.append('검산 줄에 중앙등 분기·%r 없음' % exp['label'])
            bom_row = '중앙등 정사각 %d×%d %s' % (exp['w'], exp['d'], exp['watt']) if exp['type'] != 'round' \
                else '중앙등 원형 Ø370 18~20W'
            if bom_row not in sh.get('bom', ''):
                fails.append('A-104B 발주표에 %r 없음' % bom_row)
            fld_want = '중앙등' if exp['type'] == 'round' else '중앙등 ' + exp['short']
            if fld_want not in sh.get('fld', ''):
                fails.append('A-105 현장 가이드에 %r 없음' % fld_want)
            for k, txt in sh.items():
                if '300×1,200' in txt:
                    fails.append('%s 시트에 폐기 규격 300×1,200 남음' % k)

            if a.shots:
                for kind in ('plan', 'bom', 'fld'):
                    page.locator('[data-sheet="%s"]' % kind).screenshot(
                        path=os.path.join(a.shots, '%s_%s.png' % (tag, kind)))

            mark = 'OK ' if not fails else 'FAIL'
            inner_m2 = (W - (440 if grade != 'single' else 220)) * (D - (440 if grade != 'single' else 220)) / 1e6
            print('[%s] %-18s %s 내경 %.2f㎡ %s' % (
                mark, tag, exp['name'], inner_m2, '' if not fails else ' · ' + ' / '.join(fails)))
            if fails:
                bad += 1
            ctx.close()
        br.close()

    print('\n== %d 조합 중 %d 조합 실패 ==' % (len(CASES), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
