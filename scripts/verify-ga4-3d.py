#!/usr/bin/env python3
"""3D 시뮬레이터 GA4 이벤트 실측 (2026-12-16).

로컬 저장소를 http 로 띄워 configurator.html / configurator-beta.html 을 열고,
· window.dataLayer 에 다섯 가지 이벤트가 실제로 쌓이는지
· 콘솔 에러가 0건인지
· 개인정보가 파라미터에 섞이지 않았는지
를 확인한다. GA4·GTM 요청은 막아 실제 속성에 테스트 트래픽이 들어가지 않게 한다.

사용: python3 verify-ga4-3d.py live-desktop | live-mobile | beta-desktop
"""
import json
import os
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8899
BASE = f"http://127.0.0.1:{PORT}"
BLOCK = ["**googletagmanager.com**", "**google-analytics.com**", "**analytics.google.com**"]

SCENARIOS = {
    'live-desktop': ('configurator.html', {'width': 1440, 'height': 900}),
    'live-mobile': ('configurator.html', {'width': 390, 'height': 844}),
    'beta-desktop': ('configurator-beta.html', {'width': 1440, 'height': 900}),
    'beta-mobile': ('configurator-beta.html', {'width': 390, 'height': 844}),
    'deep-live-desktop': ('configurator.html', {'width': 1440, 'height': 900}),
}


def read_layer(page):
    return page.evaluate("""() => (window.dataLayer || []).map(a => {
        try { return Array.from(a); } catch (e) { return ['<unreadable>']; }
    })""")


def ga_events(layer):
    out = []
    for row in layer:
        if len(row) >= 2 and row[0] == 'event':
            out.append({'name': row[1], 'params': row[2] if len(row) > 2 else {}})
    return out


def run(label):
    url_path, viewport = SCENARIOS[label]
    errors = []
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--disable-gpu-sandbox",
            "--mute-audio",
        ])
        ctx = browser.new_context(viewport=viewport, device_scale_factor=1,
                                  is_mobile=viewport["width"] < 500,
                                  has_touch=viewport["width"] < 500,
                                  reduced_motion="reduce")
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"{r.url} :: {r.failure}"))
        for pat in BLOCK:
            page.route(pat, lambda route: route.abort())
        # 상담 신청서 실제 접수 방지 — supabase 호출은 막고 오류 경로만 본다
        page.route("**supabase.co/**", lambda route: route.abort())
        # 계약금 결제 버튼은 주문서로 이동한다 — 같은 출처의 빈 문서로 받아 sessionStorage 미러를 유지한다
        page.route("**/checkout-beta.html*", lambda route: route.fulfill(
            status=200, content_type="text/html; charset=utf-8",
            body="<!doctype html><meta charset=utf-8><title>checkout stub</title>ok"))
        # dataLayer 미러 — 계약금 결제처럼 페이지를 옮기는 클릭 뒤에도 이벤트를 잃지 않게 함께 적는다
        page.add_init_script("""
            (() => {
              const store = () => {
                try { sessionStorage.setItem('__ga_events', JSON.stringify(window.__gaMirror || [])); } catch (e) {}
              };
              window.__gaMirror = (() => {
                try { return JSON.parse(sessionStorage.getItem('__ga_events') || '[]'); } catch (e) { return []; }
              })();
              const dl = [];
              const rawPush = Array.prototype.push;
              dl.push = function(){
                try {
                  const a = Array.from(arguments);
                  // gtag 는 arguments 객체를 넣으므로 첫 항목 안에서 이벤트 이름을 본다
                  const row = Array.from(a[0] || []);
                  if (row[0] === 'event') { window.__gaMirror.push(row); store(); }
                } catch (e) {}
                return rawPush.apply(this, arguments);
              };
              window.dataLayer = dl;
            })();
        """)

        # tel:/sms:/quote.html 이동만 막아 클릭 측정을 확인한다 (이동 자체는 검증 대상이 아님)
        page.add_init_script("""
            window.addEventListener('click', e => {
              const a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
              if (!a) return;
              const h = a.getAttribute('href') || '';
              if (/^(tel:|sms:)/i.test(h) || /quote(-\\w+)?\\.html|relocation(-\\w+)?\\.html|checkout(-\\w+)?\\.html/i.test(h)) {
                e.preventDefault();
              }
            }, true);
        """)

        t0 = time.time()
        page.goto(f"{BASE}/{url_path}", wait_until="load", timeout=60000)
        page.wait_for_function("() => !!document.querySelector('.trim')", timeout=60000)
        page.wait_for_timeout(4000)          # 첫 프레임 + 지연 초기화

        steps = []

        def js_click(sel):
            ok = page.evaluate("""(sel) => {
                const el = document.querySelector(sel);
                if (!el) return false;
                el.scrollIntoView({ block: 'center' });
                el.click();
                return true;
            }""", sel)
            if not ok:
                raise RuntimeError(f'no element: {sel}')
            page.wait_for_timeout(700)

        def step(name, fn):
            t = time.time()
            try:
                fn()
                steps.append({'step': name, 'result': 'ok', 's': round(time.time() - t, 1)})
            except Exception as e:                # noqa: BLE001
                steps.append({'step': name, 'result': f'fail: {str(e).splitlines()[0][:160]}'})
            print(f"  {name}: {steps[-1]['result']}", file=sys.stderr, flush=True)

        step('tier_db', lambda: js_click('[data-grade="db"]'))
        step('size_slider', lambda: (page.evaluate("""() => {
                const s = document.querySelector('#slW');
                for (const v of [2600, 2800, 3000]) {
                  s.value = String(v);
                  s.dispatchEvent(new Event('input', { bubbles: true }));
                }
            }"""), page.wait_for_timeout(300)))
        step('opt_window', lambda: js_click('[data-group="window"][data-value="600x800"]'))
        step('opt_artboard', lambda: js_click('[data-group="artboard"][data-value="black"]'))
        step('opt_light', lambda: js_click('[data-group="light"][data-value="rail"]'))
        step('opt_toggle_flame', lambda: js_click('[data-opt-toggle="flame"]'))
        step('view_cut', lambda: js_click('#subViews [data-view="cut"]'))
        step('preset', lambda: js_click('[data-preset]'))
        step('background', lambda: js_click('#bgSwitch [data-lab-bg="studio"]'))
        step('cta_modal', lambda: js_click('#ctaMain'))
        page.wait_for_timeout(400)
        step('cta_quote_link', lambda: js_click('#ctaQuote'))
        step('cta_kakao', lambda: js_click('#ctaKakao'))
        page.wait_for_timeout(1800)          # 디바운스 마지막 전송까지

        if label.startswith('deep'):
            # ③ 내 공간 체험 · 문 열기 · 전화 · 상담 신청서 제출(실서버는 막고 오류 경로만)
            step('door_toggle', lambda: js_click('#doorToggle'))
            step('lab_open', lambda: js_click('.xsec-space .xsec-h'))
            page.wait_for_timeout(2500)
            step('lab_instrument', lambda: js_click('[data-lab-inst="upright"]'))
            page.wait_for_timeout(2500)
            step('lab_height', lambda: (page.evaluate("""() => {
                    const s = document.querySelector('#labH');
                    for (const v of [168, 172, 180]) {
                      s.value = String(v);
                      s.dispatchEvent(new Event('input', { bubbles: true }));
                    }
                }"""), page.wait_for_timeout(400)))
            step('lab_background', lambda: js_click('[data-lab-bg="room"]'))
            step('modal_tel', lambda: js_click('#modalTel'))
            # 상담 신청서 — 실제 DB에 들어가지 않게 supabase 요청을 막고 오류 경로만 확인한다
            step('lead_fill', lambda: (js_click('#ctaMain'), page.wait_for_timeout(600),
                 page.fill('#leadName', '검증'), page.fill('#leadPhone', '01000000000'),
                 page.fill('#leadAddr', '검증용'), page.check('#leadAgree')))
            step('lead_submit', lambda: (js_click('#leadSend'), page.wait_for_timeout(2500)))
            page.wait_for_timeout(1500)

        if label.startswith('beta'):
            # 계약금 결제하기 — 실제 주문서로 넘어가므로 마지막에 누른다
            step('cta_deposit', lambda: js_click('[data-checkout-3d]'))
            page.wait_for_timeout(1500)

        # 페이지가 바뀌었을 수 있으니 sessionStorage 미러와 현재 dataLayer 를 합쳐 읽는다
        layer = page.evaluate("""() => {
            let mirror = [];
            try { mirror = JSON.parse(sessionStorage.getItem('__ga_events') || '[]'); } catch (e) {}
            const live = (window.dataLayer || []).map(a => { try { return Array.from(a); } catch (e) { return []; } })
                .filter(a => a[0] === 'event');
            const seen = new Set();
            const out = [];
            for (const row of mirror.concat(live)) {
              const k = JSON.stringify(row);
              if (seen.has(k)) continue;
              seen.add(k);
              out.push(row);
            }
            return out;
        }""")
        events = ga_events(layer)
        counts = {}
        for ev in events:
            counts[ev['name']] = counts.get(ev['name'], 0) + 1

        blob = json.dumps(events, ensure_ascii=False)
        pii_hits = [t for t in ['010-3001-5906', '01030015906', 'leesiyeong', '@'] if t in blob]

        shot = os.path.join(ROOT, 'browser', f'ga4-{label}.png')
        os.makedirs(os.path.dirname(shot), exist_ok=True)
        page.screenshot(path=shot)

        out = {
            'label': label, 'url': url_path,
            'viewport': f"{viewport['width']}x{viewport['height']}",
            'elapsed_s': round(time.time() - t0, 1),
            'counts': counts, 'steps': steps, 'events': events,
            'console_errors': errors, 'failed_requests': failed, 'pii_hits': pii_hits, 'screenshot': shot,
        }
        browser.close()
    return out


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else 'live-desktop'
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.2)
        out = run(label)
    finally:
        srv.terminate()
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
