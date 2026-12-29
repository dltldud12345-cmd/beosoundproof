#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🏥 Slot 1 — clinic.html B2B 품의·직링크·FAQ PR 검증 (2026-12-29).

    python3 scripts/verify-clinic-b2b-20261229.py --out /workspace/deliverables/2026-12-29-night-slot1-clinic
    python3 scripts/verify-clinic-b2b-20261229.py --live --out /workspace/deliverables/2026-12-29-night-slot1-clinic/live

검사 항목
---------
S) 정적
   S1 FAQPage JSON-LD = 화면 FAQ 10문 · 질문/답변 1:1 순서 일치 · 「비용은 어떻게 확인하나요?」 포함 · 금액 숫자 0
   S2 품의용 1장 인쇄 버튼(#clPrintBtn · type=button) 1개 · 인쇄 전용 시트(#clPrintSheet) 핵심 사실 포함
   S3 스토어 링크 — 미확인 상품 직링크(13927730579 등 products/…)를 박지 않음 · 스토어 홈 링크 유지
   S4 check-copy-guard --group strict --strict 0건 · 인라인 스크립트 esprima 파싱 OK
P) Playwright 로컬 (390×844 · 360×800 · 820×1180 · 1440×900)
   P1 콘솔 error/pageerror 0 · 가로 넘침 0
   P2 인쇄 버튼 보임 · 터치 높이 ≥44px · 클릭 시 window.print() 1회 호출
   P3 새 FAQ 항목 펼침 시 답변 표시
   P4 인쇄 미디어 에뮬레이션(print) — 시트 표시 · 나머지 숨김 · 가로 넘침 0 · 캡처
   P5 page.pdf(A4) 페이지 수 == 1 · 1쪽 PNG 렌더 (눈검수용)
   P6 전/후 캡처 — B2B 구역 · FAQ 구역 (390 · 1440)
L) --live
   L1 라이브 clinic.html SHA-256 == 로컬 파일 SHA-256 · 새 FAQ · 인쇄 시트 존재
"""
import argparse
import functools
import hashlib
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import urllib.request

LIB_CANDIDATES = [
    "/workspace/sysroot/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIVE_URL = "https://beosoundproof.com/clinic.html"
STORE_HOME = "https://smartstore.naver.com/beosoundproof"
NEW_Q = "비용은 어떻게 확인하나요?"
WON_RE = re.compile(r"\d[\d,]{2,}\s*원")
CLINIC_CSS = ROOT + "/clinic.html"

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + detail if detail else ""))
    return bool(cond)


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def attach_errors(pg):
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
    return errs


def block_external(pg):
    """로컬 정적 서버 밖(GA4 등) 요청은 비워서 응답 — 콘솔 노이즈·대기 방지."""
    def handler(route, request):
        u = request.url
        if u.startswith("http://127.0.0.1") or u.startswith("http://localhost"):
            route.continue_()
        else:
            route.fulfill(status=200, content_type="text/plain", body="")
    pg.route("**/*", handler)


# ── S) 정적 ────────────────────────────────────────────────────────────
def parse_jsonld(html):
    blocks = re.findall(r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I)
    nodes = []
    for b in blocks:
        data = json.loads(b)
        nodes.append(data)
    return nodes


def find_faq(nodes):
    for n in nodes:
        g = n.get("@graph") if isinstance(n, dict) else None
        for item in (g or [n]):
            if isinstance(item, dict) and item.get("@type") == "FAQPage":
                return item
    return None


def screen_faq(html):
    m = re.search(r'<div class="cl-faq-list">(.*?)<div class="cl-faq-more">', html, re.S)
    if not m:
        return []
    body = m.group(1)
    out = []
    for sm in re.finditer(r"<details[^>]*>\s*<summary>(.*?)</summary>\s*<div class=\"cl-a\">(.*?)</div>\s*</details>", body, re.S):
        q = norm(re.sub(r"<[^>]+>", "", sm.group(1)))
        a = norm(re.sub(r"<[^>]+>", "", sm.group(2)))
        out.append((q, a))
    return out


def static_checks(html):
    nodes = parse_jsonld(html)
    faq = find_faq(nodes)
    check("S1a FAQPage JSON-LD 파싱", faq is not None)
    jq = [(norm(x.get("name")), norm((x.get("acceptedAnswer") or {}).get("text"))) for x in (faq or {}).get("mainEntity", [])]
    sq = screen_faq(html)
    check("S1b FAQ 문항 수 10 = JSON-LD 10", len(sq) == 10 and len(jq) == 10, f"screen {len(sq)} · jsonld {len(jq)}")
    check("S1c 질문·답변 1:1 순서 일치", sq == jq,
          "" if sq == jq else str([(i, a[0], b[0]) for i, (a, b) in enumerate(zip(sq, jq)) if a != b][:3]))
    idx = [i for i, (q, _) in enumerate(sq) if q == NEW_Q]
    check("S1d 새 문항 「비용은 어떻게 확인하나요?」 위치 6번째", idx == [5], f"idx={idx}")
    ans = sq[idx[0]][1] if idx else ""
    check("S1e 답변 — 스토어/견적 상담 안내 · 금액 숫자 0", "금액은 네이버 스마트스토어" in ans and "견적 상담" in ans and not WON_RE.search(ans), ans[:60])
    check("S1f FAQ 전체 금액 숫자 0", not any(WON_RE.search(a) or WON_RE.search(q) for q, a in sq))

    # S2 인쇄 버튼 · 시트
    check("S2a 인쇄 버튼 1개", len(re.findall(r'id="clPrintBtn"', html)) == 1 and 'id="clPrintBtn"' in html and "품의용 1장 인쇄" in html)
    bc = len(re.findall(r'id="clPrintSheet"', html))
    sheet = re.search(r'<div class="cl-psheet" id="clPrintSheet".*?\n</div>\n\n<script src="assets/atelier-sub\.js', html, re.S)
    sheet_html = sheet.group(0) if sheet else ""
    check("S2b 인쇄 전용 시트 1개", bc == 1 and len(sheet_html) > 1000, f"chars={len(sheet_html)}")
    facts = ["2,000 × 2,000 × 2,195", "800 × 800", "최대 21영업일", "412-29-01799", "010-3001-5906",
             "세금계산서", "3020179301", "학교장터(S2B)", "품질보증 1년", "금액은 네이버 스마트스토어"]
    missing = [f for f in facts if f not in sheet_html]
    check("S2c 시트 핵심 사실 10종", not missing, f"missing={missing}")
    plain = norm(re.sub(r"<[^>]+>", " ", sheet_html))
    check("S2d 시트 금액 숫자 0", not WON_RE.search(plain))
    check("S2e @media print 규칙 · @page A4 · body>*:not(.cl-psheet) 숨김",
          "@page{size:A4 portrait" in html and "body > *:not(.cl-psheet){display:none !important}" in html and ".cl-psheet{display:none}" in html)
    check("S2f window.print() 핸들러", "window.print();" in html and 'getElementById("clPrintBtn")' in html)

    # S3 링크
    check("S3a 상품 직링크(products/) 미삽입 — 미확인 추정 URL 금지", "smartstore.naver.com/beosoundproof/products" not in html and "13927730579" not in html)
    check("S3b 스토어 홈 링크 유지", f'href="{STORE_HOME}"' in html)

    # S4 가드 · JS 구문
    r = subprocess.run([sys.executable, os.path.join(HERE, "check-copy-guard.py"), "--group", "strict", "--strict"],
                       cwd=ROOT, capture_output=True, text=True)
    check("S4a copy-guard strict 0건", r.returncode == 0, (r.stdout or "").strip().splitlines()[-1] if r.stdout else "")
    try:
        import esprima
        scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>(.*?)</script>", html, re.S | re.I)
        bad = []
        for i, s in enumerate(scripts):
            try:
                esprima.parseScript(s)
            except Exception as e:  # noqa: BLE001
                bad.append((i, str(e)[:80]))
        check("S4b 인라인 스크립트 esprima 파싱 (블록 %d)" % len(scripts), not bad, str(bad))
    except ImportError:
        check("S4b esprima 미설치 — 건너뜀", True, "skipped")
    return sq


# ── P) Playwright ─────────────────────────────────────────────────────
def goto(pg, url):
    pg.goto(url, wait_until="load", timeout=30000)
    try:
        pg.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass
    pg.wait_for_timeout(500)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-29-night-slot1-clinic")
    ap.add_argument("--port", type=int, default=8963)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--only-live", action="store_true")
    args = ap.parse_args()
    out = args.out
    os.makedirs(out, exist_ok=True)
    html = open(CLINIC_CSS, encoding="utf-8").read()
    before_html = subprocess.run(["git", "-C", ROOT, "show", "origin/main:clinic.html"], capture_output=True, text=True, check=True).stdout
    sha_local = hashlib.sha256(html.encode("utf-8")).hexdigest()

    if not args.only_live:
        static_checks(html)

        handler = functools.partial(Quiet, directory=ROOT)
        try:
            srv = Server(("127.0.0.1", args.port), handler)
        except OSError:
            srv = Server(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}/clinic.html"
        result = {"local_sha256": sha_local, "viewports": {}, "checks": {}}

        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            for (w, h) in [(390, 844), (360, 800), (820, 1180), (1440, 900)]:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                pg = ctx.new_page()
                block_external(pg)
                errs = attach_errors(pg)
                goto(pg, base)
                m = pg.evaluate("""() => {
                    const b = document.getElementById('clPrintBtn');
                    const r = b ? b.getBoundingClientRect() : null;
                    const cs = b ? getComputedStyle(b) : null;
                    return {sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                            btn: r ? {w: r.width, h: r.height, x: r.x, y: r.y} : null,
                            disp: cs ? cs.display : null,
                            sheet: getComputedStyle(document.getElementById('clPrintSheet')).display,
                            faqCount: document.querySelectorAll('.cl-faq-list details').length};
                }""")
                ov = m["sw"] - m["iw"]
                check(f"P1 {w}px 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:3]))
                check(f"P1 {w}px 가로 넘침 0", ov <= 0, f"scrollWidth {m['sw']} vs {m['iw']}")
                check(f"P2 {w}px 인쇄 버튼 보임 · 터치 44px↑", bool(m["btn"]) and m["disp"] != "none" and m["btn"]["h"] >= 44 and m["btn"]["w"] >= 44,
                      f"{m['btn'] and round(m['btn']['w'],1)}×{m['btn'] and round(m['btn']['h'],1)}")
                check(f"P2 {w}px 화면에서 시트 숨김", m["sheet"] == "none")
                check(f"P3 {w}px FAQ 10문 렌더", m["faqCount"] == 10, str(m["faqCount"]))
                result["viewports"][f"{w}x{h}"] = {"overflow": ov, "btn": m["btn"], "console_errors": len(errs)}

                if w == 390:
                    # 클릭 → window.print 1회
                    pg.evaluate("window.__printed = 0; window.print = function(){ window.__printed++; }; 0;")
                    pg.locator("#clPrintBtn").scroll_into_view_if_needed()
                    pg.locator("#clPrintBtn").click()
                    pg.wait_for_timeout(150)
                    pr = pg.evaluate("window.__printed")
                    check("P2 390px 클릭 → window.print() 1회 호출", pr == 1, str(pr))
                    # 새 FAQ 펼침
                    d6 = pg.locator(".cl-faq-list details").nth(5)
                    d6.locator("summary").scroll_into_view_if_needed()
                    d6.locator("summary").click()
                    pg.wait_for_timeout(150)
                    hgt = d6.evaluate("el => el.querySelector('.cl-a').getBoundingClientRect().height")
                    txt = d6.evaluate("el => el.querySelector('summary').textContent.trim()")
                    check("P3 새 FAQ 펼침 답변 표시", hgt > 0 and txt == NEW_Q, f"h={hgt:.1f} q={txt}")

                # 전/후 캡처 (390 · 1440만)
                if (w, h) in ((390, 844), (1440, 900)):
                    tag = "390" if w == 390 else "1440"
                    for name, src in (("before", before_html), ("after", html)):
                        pg2 = ctx.new_page()
                        block_external(pg2)
                        pg2.route("**/clinic.html", lambda route, req, s=src: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=s))
                        goto(pg2, base)
                        pg2.locator("#b2b").scroll_into_view_if_needed()
                        pg2.wait_for_timeout(300)
                        pg2.locator("#b2b").screenshot(path=os.path.join(out, f"{name}-b2b-{tag}.png"))
                        if name == "after":
                            faq_el = pg2.locator("#faq")
                            faq_el.scroll_into_view_if_needed()
                            pg2.locator(".cl-faq-list details").nth(5).locator("summary").click()
                            pg2.wait_for_timeout(200)
                            pg2.locator("#faq").screenshot(path=os.path.join(out, f"{name}-faq-{tag}.png"))
                        pg2.close()
                ctx.close()

            # P4·P5 인쇄 — 794×1123 (A4 @96dpi)
            ctx = browser.new_context(viewport={"width": 794, "height": 1123}, device_scale_factor=2)
            pg = ctx.new_page()
            block_external(pg)
            errs2 = attach_errors(pg)
            goto(pg, base)
            pg.emulate_media(media="print")
            pg.wait_for_timeout(300)
            pm = pg.evaluate("""() => {
                const s = document.getElementById('clPrintSheet');
                const cs = getComputedStyle(s);
                const vis = el => { const c = getComputedStyle(el); return c.display !== 'none' && c.visibility !== 'hidden'; };
                return {display: cs.display, sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                        sh: document.documentElement.scrollHeight,
                        headerVis: vis(document.querySelector('.site-head')),
                        mainVis: vis(document.querySelector('main')),
                        footVis: vis(document.querySelector('.site-foot')),
                        mctaVis: vis(document.querySelector('.cl-mcta')),
                        sheetH: s.getBoundingClientRect().height};
            }""")
            check("P4 인쇄 미디어 — 시트만 표시", pm["display"] == "block" and not pm["headerVis"] and not pm["mainVis"] and not pm["footVis"] and not pm["mctaVis"], json.dumps(pm, ensure_ascii=False))
            check("P4 인쇄 미디어 가로 넘침 0", pm["sw"] - pm["iw"] <= 0, f"{pm['sw']} vs {pm['iw']}")
            check("P4 인쇄 미디어 콘솔 에러 0", len(errs2) == 0, "; ".join(errs2[:3]))
            pg.screenshot(path=os.path.join(out, "print-emulated-794.png"), full_page=True)
            result["print_emulated"] = pm
            ctx.close()

            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            pg = ctx.new_page()
            block_external(pg)
            goto(pg, base)
            pdf_path = os.path.join(out, "clinic-approval-a4.pdf")
            pg.pdf(path=pdf_path, format="A4", print_background=True, prefer_css_page_size=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
            ctx.close()
            browser.close()

        from pypdf import PdfReader
        rd = PdfReader(pdf_path)
        npages = len(rd.pages)
        check("P5 page.pdf(A4) 페이지 수 == 1", npages == 1, f"pages={npages}")
        try:
            import pymupdf
            doc = pymupdf.open(pdf_path)
            pix = doc[0].get_pixmap(dpi=150)
            pix.save(os.path.join(out, "print-a4-p1.png"))
            result["pdf_pages"] = npages
        except Exception as e:  # noqa: BLE001
            print("pymupdf render skip:", e)

        srv.shutdown()

    if args.live or args.only_live:
        try:
            req = urllib.request.Request(LIVE_URL, headers={"User-Agent": "Mozilla/5.0 (beo verify)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                live = r.read().decode("utf-8", "replace")
            live_sha = hashlib.sha256(live.encode("utf-8")).hexdigest()
            check("L1 라이브 SHA-256 == 로컬", live_sha == sha_local, f"live {live_sha[:12]} · local {sha_local[:12]}")
            check("L2 라이브 새 FAQ 반영", NEW_Q in live and live.count('"@type": "Question"') == 10, f"q={live.count('\"@type\": \"Question\"')}")
            check("L3 라이브 인쇄 시트·버튼 반영", 'id="clPrintSheet"' in live and 'id="clPrintBtn"' in live)
            result_live = {"live_sha256": live_sha, "local_sha256": sha_local}
            with open(os.path.join(out, "live-check.json"), "w", encoding="utf-8") as f:
                json.dump(result_live, f, ensure_ascii=False, indent=2)
        except Exception as e:  # noqa: BLE001
            check("L1 라이브 조회", False, str(e))

    if not args.only_live:
        result.update({
            "passed": PASS, "failed": FAIL,
            "counts": {"pass": len(PASS), "fail": len(FAIL)},
        })
        with open(os.path.join(out, "verify-result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n=== PASS {len(PASS)} · FAIL {len(FAIL)} ===")
    if FAIL:
        print("FAILED:", FAIL)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
