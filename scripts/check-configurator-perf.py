#!/usr/bin/env python3
"""정식 3D(configurator.html) 드래그 성능·정상 동작 검수.

아이패드 크기(820×1180 · DPR 2)에서 3D 를 2초 동안 돌려 보고
  · 콘솔·페이지 오류 0
  · 한 프레임에 장면을 몇 번 그리는지(반사 패스)
  · 드로우콜/프레임, 행렬 갱신/프레임
  · 드래그 중 그리기 버퍼 재할당(setPixelRatio/setSize) 횟수
  · 프레임 간격(p50·p95)과 가장 긴 프레임
  · 예상 견적(합계) 금액
을 재고, 손을 뗀 뒤 화질·반사·그림자가 복구되었는지(정지 후 프레임) 확인한다.

사용:
    python3 scripts/check-configurator-perf.py http://127.0.0.1:8765/configurator.html
    python3 scripts/check-configurator-perf.py https://beosoundproof.com/configurator.html --label live
"""

import argparse, json, sys

from playwright.sync_api import sync_playwright

SETUP = r"""
() => {
  const r = window.__beo && window.__beo.renderer;
  if (!r) return { err: 'no renderer' };
  const P = window.__perf = { renders: 0, calls: [], realloc: 0, frames: [], last: 0 };
  const oRender = r.render.bind(r);
  r.render = function (s, c) {
    P.renders++;
    oRender(s, c);
    P.calls.push(r.info.render.calls);
  };
  const oPR = r.setPixelRatio.bind(r);
  r.setPixelRatio = function (v) { P.realloc++; return oPR(v); };
  const oSize = r.setSize.bind(r);
  r.setSize = function (w, h, u) { P.realloc++; return oSize(w, h, u); };
  const loop = t => {
    if (P.last) P.frames.push(t - P.last);
    P.last = t;
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
  P.mark = () => { P.renders = 0; P.calls.length = 0; P.realloc = 0; P.frames.length = 0; P.last = 0; };
  return { ok: true };
}
"""

READ = r"""
() => {
  const P = window.__perf;
  const f = P.frames.slice(1).sort((a, b) => a - b);
  const q = p => f.length ? Math.round(f[Math.min(f.length - 1, Math.floor(f.length * p))] * 10) / 10 : null;
  const c = P.calls.slice();
  const avg = a => a.length ? Math.round(a.reduce((x, y) => x + y, 0) / a.length * 10) / 10 : null;
  const tot = document.querySelector('.est-row.total dd');
  return {
    renders: P.renders, frames: f.length,
    callsAvg: avg(c), callsMax: c.length ? Math.max(...c) : null,
    rendersPerFrame: f.length ? Math.round(P.renders / f.length * 100) / 100 : null,
    realloc: P.realloc,
    dtP50: q(0.5), dtP95: q(0.95), dtMax: f.length ? Math.round(f[f.length - 1] * 10) / 10 : null,
    total: tot ? tot.textContent.trim() : null
  };
}
"""


def test(url, label, drag_ms=2000):
    out = {'label': label, 'url': url}
    errs = []
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(
            viewport={'width': 820, 'height': 1180},
            device_scale_factor=2,
            user_agent=('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'),
            is_mobile=True, has_touch=True,
        )
        page = ctx.new_page()
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:160]))
        page.on('console', lambda m: errs.append('console.' + m.type + ': ' + m.text[:160])
                if m.type in ('error',) else None)
        print('[1] goto', flush=True)
        page.goto(url, wait_until='load')
        print('[2] loaded', flush=True)
        # 첫 프레임(포스터 걷힘)까지
        for _ in range(60):
            if page.evaluate("() => !!(window.__beo && window.__beo.renderer) && document.querySelector('#stageLoad') && document.querySelector('#stageLoad').classList.contains('off')"):
                break
            page.wait_for_timeout(250)
        page.wait_for_timeout(1200)
        print('[3] poster off', flush=True)
        st = page.evaluate(SETUP)
        if not st.get('ok'):
            errs.append('계측 실패: %s' % st.get('err'))
            br.close()
            out['errs'] = errs
            return out

        print('[4] instrumented', flush=True)
        box = page.query_selector('#stage').bounding_box()
        cx, cy = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
        page.evaluate("() => window.__perf.mark()")
        page.mouse.move(cx, cy)
        page.mouse.down()
        n = max(12, int(drag_ms / 16))
        for i in range(n):
            page.mouse.move(cx + (i - n / 2) * 2.2, cy + (i % 9 - 4) * 1.5, steps=1)
            page.wait_for_timeout(16)
        page.mouse.up()
        page.wait_for_timeout(80)
        print('[5] drag done', flush=True)
        drag = page.evaluate(READ)
        # 손을 뗀 뒤 — 화질·반사 복구 프레임
        page.wait_for_timeout(900)
        after = page.evaluate(READ)
        out['drag'] = drag
        out['after'] = after
        out['errs'] = errs
        # 3D 가 실제로 그려졌는지(부스 재질·옵션 반영)
        out['scene'] = page.evaluate("""() => {
          const b = window.__beo;
          return { children: b.scene ? b.scene.children.length : 0,
                   hasBooth: !!(b.booth || b.parts) };
        }""")
        print('[6] closing', flush=True)
        br.close()
    print('[7] closed', flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url')
    ap.add_argument('--label', default='page')
    a = ap.parse_args()
    r = test(a.url, a.label)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    bad = list(r.get('errs') or [])
    d = r.get('drag') or {}
    if d and d.get('total') and '3,100,000' not in d['total']:
        bad.append('예상 견적이 3,100,000원이 아님: %s' % d['total'])
    print('\n== %s ==' % ('OK' if not bad else 'FAIL'))
    for b in bad:
        print('   - ' + b)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
