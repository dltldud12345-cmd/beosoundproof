#!/usr/bin/env python3
"""3D 베타 '꾸민 상태 한 줄 공유'(?s=) 검수.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.

  1) 1440px — 등급·규격·아트보드·라인타공·마루·창호·조명·문·악기 배치·배경·시점을 바꾼 뒤
     '공유 링크 복사' 로 만든 주소(길이·복사 내용·토스트)를 확인
  2) 그 주소를 **새 브라우저 컨텍스트**에서 열어 36개 항목이 모두 같은지 비교
     (state·lab·시점·문 열림·직접 넣은 악기 규격·기본 정가까지)
  3) 콘솔 오류 0건 · 가로 넘침(scrollX) 0px (1440 / 390)
  4) 390px 모바일 캡처 → browser/3d-share-url-mobile.png
  5) 깨진 주소(?s=zzzz)·잘린 주소는 기본값으로 안전하게 폴백
  6) 예전 링크(?sim=1&w=…)는 그대로 열리는지(호환)

사용:
    python3 scripts/verify-share-url-3d.py
    python3 scripts/verify-share-url-3d.py --shots /tmp/shots
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_SHARE_TEST_PORT", "8801"))
FILE = "configurator-beta.html"
# 스위프트셰이더로 WebGL 을 여는 데 필요한 라이브러리 (검수 환경마다 경로가 달라 자동 탐색)
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
FIELDS = ["w", "d", "model", "ab", "sl", "sp", "sl2", "mo", "light", "lt", "fl", "door", "hg",
          "win", "wp", "pr", "fm", "fv", "sh", "acu", "acp", "acb", "acd", "acc", "view", "open",
          "labOn", "inst", "h", "motion", "charOn", "bg", "px", "pz", "rot", "dims"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def snap(pg):
    return pg.evaluate("() => window.__share.snapshot()")


def diff(a, b):
    return {k: [a.get(k), b.get(k)] for k in FIELDS if a.get(k) != b.get(k)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/browser", help="캡처 저장 폴더")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/{FILE}"

    logs, out = [], {}

    def hook(pg, tag):
        pg.on("console", lambda m: logs.append([tag, m.type, m.text[:240]]) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: logs.append([tag, "pageerror", str(e)[:240]]))

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])
        # ---------- 1440px: 꾸미기 ----------
        ctx = b.new_context(viewport={"width": 1440, "height": 900},
                            permissions=["clipboard-read", "clipboard-write"])
        pg = ctx.new_page()
        hook(pg, "desktop-edit")
        pg.goto(base, wait_until="load")
        pg.wait_for_function("() => !!window.__share", timeout=90000)
        pg.wait_for_timeout(1500)

        steps = ['[data-grade="ssp"]',
                 '[data-group="artboard"][data-value="charcoal"]',
                 '[data-group="slat"][data-value="walnut"]',
                 '[data-group="slatPos"][data-value="left"]',
                 '[data-group="floor"][data-value="pine"]',
                 '[data-group="window"][data-value="1200x800"]',
                 '[data-group="winPos"][data-value="back"]',
                 '[data-group="light"][data-value="rail"]',
                 '[data-group="ledTemp"][data-value="6500"]',
                 '[data-group="door"][data-value="center"]',
                 '[data-group="hinge"][data-value="left"]',
                 '[data-opt-toggle="flame"]',
                 '[data-group="project"][data-value="in"]',
                 '[data-ac-pkg="studio"]',
                 '[data-lab-inst="digital"]',
                 '[data-lab-bg="room"]',
                 '#doorToggle']
        missing = [s for s in steps
                   if not pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return false; el.click(); return true; }", s)]
        pg.evaluate("() => { window.__labNudge('left', 150); window.__labSetHeight(181); }")
        pg.evaluate("() => { document.querySelector('[data-lab-motion=\"sit\"]').click(); }")
        pg.evaluate("""() => { const w = document.querySelector('#labSizeW'); const d = document.querySelector('#labSizeD');
            if (w){ w.value = '1400'; w.dispatchEvent(new Event('input', {bubbles:true})); }
            if (d){ d.value = '420'; d.dispatchEvent(new Event('input', {bubbles:true})); } }""")
        pg.evaluate("() => document.querySelector('#subViews button[data-view=\"interior\"]').click()")
        pg.wait_for_timeout(2600)

        before = snap(pg)
        price_before = pg.inner_text("#topPrice")
        btn = pg.query_selector("#ctaShare")
        btn.click()
        pg.wait_for_timeout(500)
        clip = pg.evaluate("() => navigator.clipboard.readText()")
        out["button"] = {"label": btn.inner_text().strip(), "toast": pg.inner_text("#toast"),
                         "clipboard_equals_address": clip == pg.evaluate("() => location.href")}
        out["url"] = {"sample": clip, "length": len(clip), "missing_selectors": missing}
        out["desktop_scrollx"] = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        pg.screenshot(path=os.path.join(args.shots, "3d-share-url-desktop.png"))
        ctx.close()

        # ---------- 새 컨텍스트에서 그 주소 열기 ----------
        ctx2 = b.new_context(viewport={"width": 1440, "height": 900})
        pg2 = ctx2.new_page()
        hook(pg2, "desktop-restore")
        pg2.goto(clip, wait_until="load")
        pg2.wait_for_function("() => !!window.__share", timeout=90000)
        pg2.wait_for_timeout(3500)
        after = snap(pg2)
        out["restore"] = {
            "diff": diff(before, after),
            "view": [before.get("view"), after.get("view")],
            "price": [price_before, pg2.inner_text("#topPrice")],
            "ui_pressed": pg2.evaluate("""() => {
                const on = s => { const el = document.querySelector(s); if (!el) return null;
                  const v = el.getAttribute('aria-pressed'); return v != null ? v : el.getAttribute('aria-checked'); };
                return { grade: on('[data-grade="ssp"]'), artboard: on('[data-group="artboard"][data-value="charcoal"]'),
                  slat: on('[data-group="slat"][data-value="walnut"]'), floor: on('[data-group="floor"][data-value="pine"]'),
                  window: on('[data-group="window"][data-value="1200x800"]'), light: on('[data-group="light"][data-value="rail"]'),
                  door: on('[data-group="door"][data-value="center"]'), flame: on('[data-opt-toggle="flame"]'),
                  project: on('[data-group="project"][data-value="in"]'), acPkg: on('[data-ac-pkg="studio"]'),
                  bg: on('[data-lab-bg="room"]'), view: on('#subViews button[data-view="interior"]'),
                  inst: on('[data-lab-inst="digital"]'), doorBtn: (document.querySelector('#doorToggle')||{}).textContent }; }"""),
            "space_section_open": pg2.evaluate("() => { const s = document.querySelector('[data-xsec=\"space\"]'); return s ? s.classList.contains('open') : null; }"),
            "scrollx": pg2.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"),
            "canvas_ok": pg2.evaluate("() => { const c = document.querySelector('#scene'); return !!(c && c.width > 100); }"),
        }
        ctx2.close()

        # ---------- 390px 모바일 ----------
        ctx3 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True)
        pg3 = ctx3.new_page()
        hook(pg3, "mobile")
        pg3.goto(clip, wait_until="load")
        pg3.wait_for_function("() => !!window.__share", timeout=90000)
        pg3.wait_for_timeout(4000)
        pg3.evaluate("() => { const t = document.querySelector('.pf-tail'); if (t) t.scrollIntoView({block:'center'}); }")
        pg3.wait_for_timeout(700)
        pg3.screenshot(path=os.path.join(args.shots, "3d-share-url-mobile.png"))
        out["mobile"] = {
            "diff_from_desktop": diff(after, snap(pg3)),
            "scrollx": pg3.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"),
            "share_btn": pg3.evaluate("""() => { const el = document.querySelector('#ctaShare'); if (!el) return null;
                const r = el.getBoundingClientRect(); const l = document.querySelector('.pf-links').getBoundingClientRect();
                return { w: Math.round(r.width), own_row: Math.round(r.width) >= Math.round(l.width) - 1,
                         text: el.innerText.trim(), visible: r.width > 0 && r.height > 0 }; }"""),
        }
        ctx3.close()

        # ---------- 깨진 주소 · 예전 링크 ----------
        ctx4 = b.new_context(viewport={"width": 1440, "height": 900})
        pg4 = ctx4.new_page()
        hook(pg4, "edge")
        edge = {}
        for name, q in (("broken", "?s=zzzz-not-a-real-code"),
                        ("truncated", "?s=" + clip.split("?s=", 1)[1][:25])):
            pg4.goto(base + q, wait_until="load")
            pg4.wait_for_function("() => !!window.__share", timeout=90000)
            pg4.wait_for_timeout(1800)
            s = snap(pg4)
            edge[name] = {"w": s["w"], "d": s["d"], "model": s["model"], "is_default": s["w"] == 1500 and s["d"] == 1800 and s["model"] == "ss"}
        pg4.goto(base + "?sim=1&sv=b&w=2200&d=2400&gr=double&da=left&hg=left&lf=back&lm=rail"
                        "&bb=%EB%B8%94%EB%9E%99&sl=%EB%8B%A4%ED%81%AC%20%EC%9B%94%EB%84%9B"
                        "&fl=%ED%99%94%EC%9D%B4%ED%8A%B8%20%ED%8C%8C%EC%9D%B8&mo=%EB%B8%94%EB%9E%99", wait_until="load")
        pg4.wait_for_function("() => !!window.__share", timeout=90000)
        pg4.wait_for_timeout(1800)
        s = snap(pg4)
        edge["legacy"] = {"w": s["w"], "d": s["d"], "model": s["model"], "ab": s["ab"], "sl": s["sl"], "door": s["door"]}
        out["edge"] = edge
        ctx4.close()
        out["console"] = [x for x in logs if x[1] in ("error", "pageerror")]
        b.close()

    httpd.shutdown()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    checks = [
        ("복사한 주소 = 주소창", out["button"]["clipboard_equals_address"]),
        ("36개 항목 복원 일치", not out["restore"]["diff"]),
        ("기본 정가 일치", out["restore"]["price"][0] == out["restore"]["price"][1]),
        ("콘솔 오류 0건", not out["console"]),
        ("가로 넘침 0px(1440)", out["desktop_scrollx"] == 0),
        ("가로 넘침 0px(390)", out["mobile"]["scrollx"] == 0),
        ("모바일 공유 버튼 한 줄", bool(out["mobile"]["share_btn"] and out["mobile"]["share_btn"]["own_row"])),
        ("깨진 주소 → 기본값", out["edge"]["broken"]["is_default"]),
        ("잘린 주소 → 기본값", out["edge"]["truncated"]["is_default"]),
        ("예전 링크 호환", out["edge"]["legacy"]["model"] == "db" and out["edge"]["legacy"]["w"] == 2200),
    ]
    print("\n=== 검수 결과 ===")
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
    raise SystemExit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main()
