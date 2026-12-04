#!/usr/bin/env python3
"""admin.html 매입가·마진 카드 검수 — price_admin RPC 를 모의 응답으로 대체해 화면을 찍는다.

실제 서버 원가는 관리자 키가 있어야만 내려오므로, 이 스크립트는 계산·표기 로직이
새 벽체 구성 계수로 도는지만 확인한다(숫자는 모의 계수 기준).
"""
import json, os, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'admin.html')

BASE = {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200}
OPT = {}

def handler(route, request):
    url = request.url
    if 'price_admin' in url:
        body = json.dumps({"ok": True, "base": BASE, "opt": OPT})
    elif 'relocation_admin' in url:
        body = json.dumps({"ok": True, "quotes": []})
    elif 'market_admin' in url:
        body = json.dumps({"ok": True, "listings": [], "inquiries": []})
    else:
        body = json.dumps({"ok": True})
    route.fulfill(status=200, content_type='application/json', body=body)

def main():
    out = sys.argv[1]
    grade = sys.argv[2] if len(sys.argv) > 2 else 'db'
    html = open(SRC, encoding='utf-8').read()
    t = tempfile.mkdtemp(prefix='adm')
    p = os.path.join(t, 'admin.html')
    open(p, 'w', encoding='utf-8').write(html)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 1280, 'height': 1400}, device_scale_factor=2)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/rest/v1/rpc/**', handler)
        pg.goto('file://' + p + '?gr=' + grade)
        pg.wait_for_timeout(800)
        # 관리자 키 입력 → 모의 응답으로 통과
        inp = pg.query_selector('#key-in')
        if inp:
            inp.fill('TESTKEY-FOR-SCREENSHOT')
            pg.click('#login-form button[type=submit]')
            pg.wait_for_timeout(1500)
        pg.wait_for_timeout(1200)
        # '단가·견적' 탭으로 이동
        for txt in ('단가·견적', '단가 · 견적', '💵 단가'):
          try:
            el = pg.get_by_text(txt, exact=False).first
            el.click(timeout=2500)
            pg.wait_for_timeout(1200)
            if pg.query_selector('[data-ps-wall]'): break
          except Exception:
            pass
        # 단가·견적 스튜디오가 접혀 있으면 펼친다
        pg.evaluate("""() => {
          document.querySelectorAll('details').forEach(d=>{ if((d.textContent||'').includes('스튜디오')) d.open = true; });
          const t = document.querySelector('[data-ps-wall]');
          if (t){ let n=t; while(n){ if(n.style){n.style.display='block'; n.style.visibility='visible'; n.style.maxHeight='none'; n.style.overflow='visible';} n=n.parentElement; } }
          if (t) t.scrollIntoView({block:'center'});
        }""")
        pg.wait_for_timeout(600)
        # 더블 등급 선택 (매입가 카드가 새 벽 구성 계수로 바뀌는지)
        try:
          pg.get_by_role('button', name='더블').first.click(timeout=2500)
          pg.wait_for_timeout(900)
        except Exception as e:
          print('grade click fail', e)
        card = pg.query_selector('[data-ps-cost="cost"]')
        info = pg.evaluate("""() => {
          const q = s => { const e = document.querySelector(s); return e ? e.textContent.trim() : null; };
          const card = document.querySelector('[data-ps-wall]');
          return {cost:q('[data-ps-cost="cost"]'), margin:q('[data-ps-cost="margin"]'), rate:q('[data-ps-cost="rate"]'),
                  wall: card ? card.getAttribute('data-ps-wall') + ' | ' + card.textContent.trim() : null};
        }""")
        print(json.dumps(info, ensure_ascii=False))
        os.makedirs(out, exist_ok=True)
        pg.screenshot(path=os.path.join(out, 'admin_studio_%s.png' % grade), full_page=True)
        box = pg.query_selector('.ps-card:has([data-ps-wall])')
        if box:
            box.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
            box.screenshot(path=os.path.join(out, 'admin_costcard_%s.png' % grade))
        for e in errs[:5]:
            print('JSERR', e[:300])
        br.close()

if __name__ == '__main__':
    main()
