#!/usr/bin/env python3
"""blueprint 저층 매립등(COB) 제거 검증 — 2026-12-28
A) H=1,750(저층) → COB 0 · 원형 직부등 1구만 (관리자 전 시트 · 고객용 A-101)
B) H=2,280(표준) → 기존 COB 2구 그대로 (무회귀)
C) 경계 1,850 / 1,860 · 레일등 자동(2,100+)에도 저층은 원형 직부등 고정
D) 고객용 상단 바 820px 말줄임 없음 · 390px 넘침 0
E) 스크린샷 820 · 390 (H=1,750 / H=2,280)
"""
import json, os, sys, threading, functools

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright

import argparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--shots", default=None, help="스크린샷 저장 폴더")
ARGS = ap.parse_args()
OUT = ARGS.shots or os.path.join(ROOT, ".tmp-bp-cob-shots")
os.makedirs(OUT, exist_ok=True)
EXE = "/workspace/.pw-browsers/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
if not os.path.exists(EXE): EXE = None
FAILS = []

def check(cond, msg, detail=""):
    print(("  OK  " if cond else "  FAIL") + " " + msg + (("  [" + str(detail)[:200] + "]") if detail != "" and not cond else ""))
    if not cond:
        FAILS.append(msg)

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % port

STUB = """try { localStorage.setItem('beo_relocation_admin_key','localtest'); } catch(e){}
window.fetch = function(){ return Promise.resolve({ok:true,status:200,text:function(){return Promise.resolve('{"ok":true}');}}); };"""

SHEETS_JS = r"""
() => {
  const m = window.__bp;
  const out = {};
  document.querySelectorAll('.sheet-wrap').forEach(w => {
    const t = [...w.querySelectorAll('svg text')].map(x => x.textContent || '');
    out[w.dataset.sheet] = t;
  });
  return {lightMode: m.lightMode, lowLight: m.lowLight, H: m.H, sheets: out,
          bodyCOB: (document.body.innerText.match(/COB/g) || []).length};
}
"""

CLIENT_JS = r"""
() => {
  const m = window.__bp;
  const svg = document.querySelector('#clientViewer svg') || document.querySelector('.sheet-wrap[data-sheet="plan"] svg');
  const texts = svg ? [...svg.querySelectorAll('text')].map(x => x.textContent || '') : [];
  const sub = document.querySelector('#clientHeadSub');
  const r = sub ? sub.getBoundingClientRect() : null;
  return {lightMode: m.lightMode, lowLight: m.lowLight,
          subTxt: sub ? sub.textContent : '',
          subClip: sub ? (sub.scrollWidth - sub.clientWidth) : null,
          subSmClip: (()=>{const e=document.querySelector('#clientHeadSubSm'); return e && getComputedStyle(e).display !== 'none' ? (e.scrollWidth - e.clientWidth) : null;})(),
          subSmTxt: (document.querySelector('#clientHeadSubSm')||{}).textContent||'',
          subW: r ? Math.round(r.width) : null,
          overX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          cobN: texts.filter(t => /COB/.test(t)).length,
          slimN: texts.filter(t => /원형 직부등 1구/.test(t)).length,
          slashN: texts.filter(t => /라인타공 1면/.test(t)).length,
          legendCOB: texts.some(t => /COB 매립등/.test(t)),
          legendSlim: texts.some(t => /원형 직부등 1구 —/.test(t)),
          texts};
}
"""

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": EXE} if EXE else {}))

    def new_page(w=820, h=1180, dsf=2):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=dsf)
        ctx.add_init_script(STUB)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda mm: errs.append("console: " + mm.text) if mm.type == "error" else None)
        return ctx, pg, errs

    def load_admin(pg, q):
        pg.goto(BASE + "blueprint.html?" + q, wait_until="load")
        pg.wait_for_function("() => window.__bp && window.__beo && window.__beo.model", timeout=20000)
        pg.wait_for_timeout(450)
        return pg.evaluate(SHEETS_JS)

    print("\n== A) H=1,750 저층 — 전 시트 COB 0 · 원형 직부등 1구")
    ctx, pg, errs = new_page()
    d = load_admin(pg, "w=1300&d=2000&h=1750&gr=single&ds=front&da=center&hg=right&dw=600")
    check(d["lightMode"] == "slim" and d["lowLight"] is True, "A1 모델 lightMode=slim · lowLight=true", (d["lightMode"], d["lowLight"]))
    allTxt = {k: " | ".join(v) for k, v in d["sheets"].items()}
    for sid in ("plan", "ele", "flr", "fld", "tbl", "bom"):
        check("COB" not in allTxt.get(sid, ""), "A2 %s 시트 COB 0건" % sid, [t for t in d["sheets"].get(sid, []) if "COB" in t][:3])
    plan = d["sheets"]["plan"]
    check("원형 직부등 1구" in plan, "A3 A-101 '원형 직부등 1구' 표시")
    check("라인타공 1면" in plan and not any("라인타공 1면 · COB" in t for t in plan), "A4 A-101 라벨 = '라인타공 1면'만 (COB 2구 삭제)")
    dashN = pg.evaluate("""() => [...document.querySelectorAll('.sheet-wrap[data-sheet=\"plan\"] svg circle')].filter(c => c.getAttribute('stroke-dasharray') === '2.4 1.3').length""")
    check(not any(t == "360" for t in plan) and dashN == 0, "A5 A-101 COB 점선 원 0 · 360 치수 삭제", dashN)
    check(any("원형 직부등 1구 —" in t for t in plan) and not any("COB 매립등" in t for t in plan), "A6 범례 COB 항목 제거 · 원형 직부등 1구 명확 표기")
    flr = d["sheets"]["flr"]
    check(sum(1 for t in flr if "원형 직부등 1구" in t) >= 2, "A7 A-102 천장 패널 · 가이드 원형 직부등 1구")
    fld = d["sheets"]["fld"]
    check(any("현장 시공 가이드 · 원형 직부등 1구" in t for t in fld) and not any("타공 가이드" in t and "원형 직부등" not in t for t in fld),
          "A8 A-105 원형 직부등 시공 가이드로 대체 (타공 가이드 아님)")
    bom = d["sheets"]["bom"]
    check("원형 직부등 1구" in bom, "A9 A-104B 발주표 조명 = 원형 직부등 1구")
    # 왼쪽 패널: 조명 버튼 잠금 · 안내
    pan = pg.evaluate("""() => ({dis: [...document.querySelectorAll('#lightMode button')].map(b=>b.disabled),
        pressed: [...document.querySelectorAll('#lightMode button')].map(b=>b.getAttribute('aria-pressed')),
        note: (document.querySelector('#cobNote')||{}).innerText||'', cobRow: getComputedStyle(document.querySelector('#cobRow')).display,
        railRow: getComputedStyle(document.querySelector('#railRow')).display,
        fg: (document.querySelector('#fieldGuide')||{}).innerText||''})""")
    check(pan["dis"] == [True, True, True] and pan["pressed"] == ["false", "false", "false"], "A10 조명 방식 버튼 3종 잠금", pan)
    check("원형 직부등 1구" in pan["note"] and "선택 불가" in pan["note"], "A11 좌측 조명 안내 = 원형 직부등 1구 고정", pan["note"])
    check(pan["cobRow"] == "none" and pan["railRow"] == "none", "A12 COB · 레일 입력줄 숨김", (pan["cobRow"], pan["railRow"]))
    check("천장 매립등" in pan["fg"] and "없음" in pan["fg"], "A13 좌측 현장 가이드 = 천장 매립등 없음", pan["fg"][:120])
    check(not errs, "A14 콘솔·페이지 에러 0", errs[:3])
    ctx.close()

    print("\n== B) H=2,280 표준 — 기존 COB 2구 무회귀")
    ctx, pg, errs = new_page()
    d = load_admin(pg, "w=1300&d=2000&h=2280&gr=single&ds=front&da=center&hg=right&dw=600")
    check(d["lightMode"] == "cob" and d["lowLight"] is False, "B1 모델 lightMode=cob · lowLight=false", (d["lightMode"], d["lowLight"]))
    plan = d["sheets"]["plan"]
    check(any("라인타공 1면 · COB 2구 Ø55" in t for t in plan), "B2 A-101 라벨 '라인타공 1면 · COB 2구 Ø55' 유지")
    check("360" in plan and "200" in plan, "B3 A-101 COB 치수 200 · 360 유지")
    check(any("COB 매립등 2구 Ø55" in t for t in plan) and any("중앙등 1구 —" in t for t in plan), "B4 범례 COB · 중앙등 1구 유지")
    flr = d["sheets"]["flr"]
    check(any("COB 2구" in t for t in flr), "B5 A-102 천장 패널 COB 2구 유지")
    fld = d["sheets"]["fld"]
    check(any("현장 타공 가이드" in t for t in fld) and any("COB 매립등 2구 Ø55" in t for t in fld), "B6 A-105 현장 타공 가이드 유지")
    bom = d["sheets"]["bom"]
    check(any("COB 매립등 2구" in t for t in bom), "B7 A-104B 발주표 COB 매립등 2구 유지")
    pan = pg.evaluate("""() => ({dis: [...document.querySelectorAll('#lightMode button')].map(b=>b.disabled),
        pressed: [...document.querySelectorAll('#lightMode button')].map(b=>b.getAttribute('aria-pressed')),
        cobRow: getComputedStyle(document.querySelector('#cobRow')).display})""")
    check(pan["dis"] == [False, False, False] and pan["pressed"] == ["true", "false", "false"] and pan["cobRow"] != "none",
          "B8 조명 버튼 활성 · COB 선택 · COB 입력줄 표시", pan)
    check(not errs, "B9 콘솔·페이지 에러 0", errs[:3])
    ctx.close()

    print("\n== C) 경계 1,850 / 1,860 · 레일등 자동 길이(2,100+)")
    for h, want in [(1850, "slim"), (1860, "cob"), (1750, "slim"), (2280, "rail")]:
        ctx, pg, errs = new_page()
        d = load_admin(pg, "w=3000&d=2000&h=%d&gr=single&ds=front&da=center&hg=right" % h)
        check(d["lightMode"] == want or (want == "cob" and d["lightMode"] in ("cob", "rail")),
              "C1 3000×2000 H=%d → %s (실제 %s)" % (h, want, d["lightMode"]), d["lightMode"])
        if h <= 1850:
            check(not any("COB" in " ".join(v) for v in d["sheets"].values()), "C2 H=%d 저층 전 시트 COB 0" % h)
            check(any("원형 직부등 1구" in " ".join(d["sheets"]["plan"]) for _ in [0]), "C3 H=%d A-101 원형 직부등 1구" % h)
        ctx.close()
    for h, want in [(1850, "slim"), (1860, "rail"), (2280, "rail")]:
        ctx, pg, errs = new_page()
        d = load_admin(pg, "w=3000&d=2000&h=%d&gr=single&ds=front&da=center&hg=right" % h)
        check(d["lightMode"] == want, "C4 3000×2000 H=%d → %s (실제 %s)" % (h, want, d["lightMode"]), d["lightMode"])
        ctx.close()

    print("\n== D) 고객용 ?client=1 — H=1,750 vs H=2,280 · 820 / 390")
    for (vw, vh, dsf, lab) in [(820, 1180, 2, "820"), (390, 844, 3, "390")]:
        for h, islow in [(1750, True), (2280, False)]:
            ctx, pg, errs = new_page(vw, vh, dsf)
            q = "client=1&w=1300&d=2000&h=%d&gr=single&ds=front&da=center&hg=right&dw=600&cu=%s&dt=2026-12-28&site=%s" % (
                h, "전용우", "방음부스 제작 설계")
            pg.goto(BASE + "blueprint.html?" + q, wait_until="load")
            pg.wait_for_function("() => window.__bp && (document.querySelector('#clientViewer svg') || document.querySelector('.sheet-wrap[data-sheet=\"plan\"] svg'))", timeout=20000)
            pg.wait_for_timeout(500)
            d = pg.evaluate(CLIENT_JS)
            tag = "%s_H%d" % (lab, h)
            if islow:
                check(d["lightMode"] == "slim" and d["cobN"] == 0, "D1[%s] 고객용 저층 COB 0건 · lightMode slim" % tag, (d["lightMode"], d["cobN"], [t for t in d["texts"] if "COB" in t]))
                check(d["slimN"] >= 2 and d["slashN"] >= 1, "D2[%s] 원형 직부등 1구 + 라인타공 1면 표시" % tag, (d["slimN"], d["slashN"]))
                check(d["legendSlim"] and not d["legendCOB"], "D3[%s] 범례 = 원형 직부등 1구만" % tag, (d["legendSlim"], d["legendCOB"]))
            else:
                check(d["lightMode"] == "cob" and d["cobN"] >= 2, "D4[%s] 고객용 표준 COB 2구 유지" % tag, (d["lightMode"], d["cobN"]))
                check(d["slimN"] == 0 and d["legendCOB"], "D5[%s] 표준은 원형 직부등 없음 · 범례 COB 유지" % tag, (d["slimN"], d["legendCOB"]))
            check(d["overX"] == 0, "D6[%s] 가로 넘침 0" % tag, d["overX"])
            if lab == "820":
                check(d["subClip"] == 0, "D7[%s] 상단 바 말줄임 없음 (scroll-clip 0)" % tag, (d["subClip"], d["subTxt"], d["subW"]))
            else:
                check(d["subSmClip"] == 0, "D7[%s] 폰 상단 바 말줄임 없음 (짧은 규격)" % tag, (d["subSmClip"], d["subSmTxt"]))
            print("     [%s] sub='%s' clip=%s | sm='%s' clip=%s" % (tag, d["subTxt"], d["subClip"], d["subSmTxt"], d["subSmClip"]))
            pg.screenshot(path=os.path.join(OUT, "client_%s.png" % tag), full_page=False)
            # A-101 시트 전체 캡처
            el = pg.query_selector("#clientViewer") or pg.query_selector(".sheet-wrap[data-sheet='plan']")
            if el:
                el.screenshot(path=os.path.join(OUT, "client_%s_sheet.png" % tag))
            check(not errs, "D8[%s] 콘솔·페이지 에러 0" % tag, errs[:3])
            ctx.close()

    # E) 관리자 시트 스크린샷 (저층 · 표준)
    for h, islow in [(1750, True), (2280, False)]:
        ctx, pg, errs = new_page(1440, 1000, 1)
        load_admin(pg, "w=1300&d=2000&h=%d&gr=single&ds=front&da=center&hg=right&dw=600" % h)
        for sid in ("plan", "flr", "fld"):
            el = pg.query_selector(".sheet-wrap[data-sheet='%s'] svg" % sid)
            if el:
                el.screenshot(path=os.path.join(OUT, "admin_H%d_%s.png" % (h, sid)))
        ctx.close()
    br.close()

srv.shutdown()
print("\n== FAIL %d건 ==" % len(FAILS))
for f in FAILS:
    print("  - " + f)
sys.exit(1 if FAILS else 0)
