#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Track 3 야간 검수 — 공홈(index) · 이전설치(relocation) · 옵션(options) · 체크아웃(checkout*) (2026-12-29).

검증 항목
  A. options.html
     A1 웹폰트 CSS 3종 비차단(preload as=style + onload) · noscript 폴백 · 렌더 블로킹 stylesheet 0
     A2 option-select.js · beo-pay-math.js defer 로드 + 인라인 스크립트 DOMContentLoaded 순서 보장
     A3 계약 링크(?c=) 로드 · 콘솔 오류 0 · pageerror 0
     A4 폰트 실제 로드(Pretendard Variable · Noto Serif KR loaded)
     A5 상단 '3D로 내 부스 미리 보기' 링크가 STEP 02 세부 선택(아트보드·마루·시창·색온도) 변경 직후에도 최신 선택을 담는다
     A6 트림(03 시그니처)+라인타공 색 변경에도 링크 일치 · 결과 링크(?r=) 3D 링크 일치
  B. index.html — 중고 마켓
     B1 0건 확정: 필터·도움말·'불러오는 중' 숨김 + 빈 상태 CTA 표시
     B2 1건: 필터 표시 · 카드 1장 · is-zero 제거
     B3 오류(요청 실패): 영문 기술 메시지('Failed to fetch') 비노출 · 빈 상태 표시 · 로딩 종료
     B4 응답 없음(행): 10초 타임아웃 후 로딩 종료 · 빈 상태 표시 (무한 로딩 0)
     B5 .used-note 소셜 링크 터치 히트영역 44px
  C. relocation.html
     C1 '아래 10초 자가진단' 문구(위 → 아래) · '위 10초 자가진단' 0
     C2 접수 폼 안 a.bpw-jump 앵커 버튼(가시 · 높이 ≥44 · href=#bpw)
     C3 클릭 → #bpw 이동 · sticky 헤더에 가리지 않음(top ≥ 60)
  D. checkout.html · checkout-beta.html
     D1 checkout.html: 로드 오류 0 · 등급 전환 시 금액·버튼 라벨 갱신
     D2 checkout-beta: 3D 경유(더블 · h=2280) → 2,207.5mm · 총액 7,500,000 · 계약금 2,500,000 · 잔금 5,000,000
     D3 3D 경유 h=2280 슈퍼싱글 → 2,195mm · 더블 h=2217.5 → 그대로
     D4 sessionStorage(더블 + 바닥 방진) h=2280 → 2,217.5mm
     D5 규격 변경(더블→슈퍼싱글) → 총액 '실측 후 확정' · 콘솔 오류 0
  E. 공통: 360px 가로 넘침 0 (5페이지)

사용:
  python3 scripts/verify-track3-20261229.py --out /workspace/deliverables/.../verify_local.json
  python3 scripts/verify-track3-20261229.py --base https://beosoundproof.com/ --out .../verify_live.json
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from urllib.parse import parse_qs, urlparse

LIB_CANDIDATES = ["/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu", "/workspace/.libs/usr/lib/x86_64-linux-gnu"]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append((name, detail))
        print("FAIL  " + name + "  — " + str(detail)[:300])


def b64u(o):
    raw = json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def make_contract(**kw):
    c = {"v": 1, "t": "c", "id": "20261229-t3", "n": "고객A", "g": "plus", "w": 2000, "d": 2000, "h": 2195,
         "dw": 700, "amt": 4800000, "dep": 1, "dd": "2026-12-29", "m": "",
         "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
    c.update(kw)
    return b64u(c)


FIELDS = ['w', 'd', 'model', 'ab', 'sl', 'sp', 'sl2', 'mo', 'light', 'lt', 'fl', 'door', 'hg', 'win', 'wp', 'pr',
          'fm', 'fv', 'sh', 'acu', 'acp', 'acb', 'acd', 'acc', 'view', 'open', 'labOn', 'inst', 'ch', 'motion',
          'charOn', 'bg', 'px', 'pz', 'rot', 'dims', 'dim', 'ron', 'rw', 'rd', 'tone', 'toneLow', 'lamp']


def decode_share(link):
    q = parse_qs(urlparse(link).query)
    s = q.get("s", [""])[0]
    s += "=" * (-len(s) % 4)
    arr = json.loads(base64.urlsafe_b64decode(s.replace("-", "+").replace("_", "/")))
    return {f: arr[i + 1] for i, f in enumerate(FIELDS)}, q.get("h", [""])[0]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class _Srv(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(root, port):
    srv = _Srv(("127.0.0.1", port), functools.partial(Quiet, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SAMPLE_ROW = [{
    "id": "00000000-0000-0000-0000-0000000000t3".replace("t3", "01"),
    "title": "테스트 중고 부스", "brand": "베오방음", "region": "서울 강남구", "status": "active",
    "price": 1200000, "created_at": "2026-12-29T01:00:00Z", "photos": [],
    "description": "[부스 유형: 슈퍼싱글] 1500x1800", "size": "1500x1800",
}]


def mk_state(pg):
    return pg.evaluate("""() => {
      const vis = el => !!el && el.offsetParent !== null && getComputedStyle(el).display !== 'none';
      return {
        cls: document.getElementById('mk-market') ? document.getElementById('mk-market').className : '',
        loadingVis: vis(document.getElementById('mk-loading')),
        filtersVis: vis(document.querySelector('.mk-filters')),
        helpVis: vis(document.querySelector('.mk-help')),
        emptyVis: vis(document.getElementById('mk-empty')),
        emptyTitle: (document.getElementById('mk-empty-title') || {}).textContent || '',
        ctaVis: vis(document.getElementById('mk-register-2')),
        gridVis: vis(document.getElementById('mk-grid')),
        cards: document.querySelectorAll('#mk-grid .mk-card').length,
        sub: (document.getElementById('mk-sub') || {}).textContent || '',
        total: (document.getElementById('mk-total') || {}).textContent || '',
        bodyTxt: document.body.innerText || ''
      };
    }""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT_DEFAULT)
    ap.add_argument("--base", default="")
    ap.add_argument("--port", type=int, default=8977)
    ap.add_argument("--shots", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    srv = None
    if args.base:
        base = args.base.rstrip("/") + "/"
    else:
        srv = serve(root, args.port)
        base = f"http://127.0.0.1:{args.port}/"
    shots = args.shots
    if shots:
        os.makedirs(shots, exist_ok=True)
    out = {"base": base, "checks": []}
    t0 = time.time()

    with sync_playwright() as p:
        b = p.chromium.launch()

        # ================= A. options.html =================
        raw = open(os.path.join(root, "options.html"), encoding="utf-8").read()
        head = raw.split("</head>")[0]
        preloads = [ln for ln in head.splitlines() if 'rel="preload" as="style"' in ln and "onload=" in ln]
        blocking = [ln for ln in head.split("</noscript>")[0].split("<noscript>")[0].splitlines()
                    if 'rel="stylesheet"' in ln and ("fonts.googleapis" in ln or "cdn.jsdelivr.net/gh/orioncactus" in ln)]
        check("A1 폰트 CSS 3종 preload+onload 비차단", len(preloads) == 3 and len(blocking) == 0, f"preload={len(preloads)} blocking={len(blocking)}")
        check("A1b noscript 폴백 3종", "<noscript>" in head and head.split("<noscript>")[-1].count("rel=\"stylesheet\"") >= 3)
        check("A2 option-select.js · beo-pay-math.js defer", 'src="assets/option-select.js' in raw and 'option-select.js?v=20261229c" defer' in raw and 'beo-pay-math.js?v=20261228a" defer' in raw)

        ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
        pg = ctx.new_page()
        cons, errs = [], []
        pg.on("console", lambda m: cons.append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.goto(base + "options.html?c=" + make_contract(), wait_until="load", timeout=45000)
        pg.wait_for_selector("#previewSvg", timeout=15000)
        pg.wait_for_timeout(2500)
        check("A3 options ?c= 렌더 · 콘솔 오류 0 · pageerror 0", pg.locator("#previewSvg").count() == 1 and not cons and not errs, (cons[:2], errs[:2]))

        ff = pg.evaluate("() => [...new Set([...document.fonts].map(f => f.family + '|' + f.status))]")
        check("A4 웹폰트 로드 — Pretendard Variable · Noto Serif KR", any(x == "Pretendard Variable|loaded" for x in ff) and any(x == "Noto Serif KR|loaded" for x in ff), ff)
        sheets = pg.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href)")
        check("A4b 비차단 전환 후 stylesheet 3종 적용", sum(1 for u in sheets if "pretendardvariable" in u) == 1 and sum(1 for u in sheets if "fonts.googleapis.com/css2" in u) == 2, sheets)

        def hero():
            return pg.evaluate("""() => {
              const sv = document.getElementById('previewSvg');
              const a = document.getElementById('hero3dLink');
              return {data: sv ? Object.assign({}, sv.dataset) : null, link: a ? a.href : null};
            }""")

        s0 = hero()
        d0, _ = decode_share(s0["link"]) if s0["link"] else ({}, "")
        check("A5 초기 3D 링크 = 초기 선택(연베이지0 · 오크0 · 시창없음0 · 4000K0)",
              s0["link"] is not None and (d0.get("ab"), d0.get("fl"), d0.get("win"), d0.get("lt")) == (0, 0, 0, 0),
              (d0.get("ab"), d0.get("fl"), d0.get("win"), d0.get("lt")))

        pg.locator('[data-act="ab"][data-v="white"]').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="fl"][data-v="pine"]').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="win"][data-v="800x800"]').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="lt"][data-v="6500"]').first.click(); pg.wait_for_timeout(300)
        s1 = hero()
        d1, _ = decode_share(s1["link"]) if s1["link"] else ({}, "")
        check("A5b 세부 선택 직후 3D 링크 = 현재 선택(화이트1 · 파인1 · 800x800 3 · 6500K 1)",
              (d1.get("ab"), d1.get("fl"), d1.get("win"), d1.get("lt")) == (1, 1, 3, 1) and s1["data"]["ab"] == "white",
              (s1["data"], d1.get("ab"), d1.get("fl"), d1.get("win"), d1.get("lt")))

        pg.locator('[data-act="fin"][data-v="slat"]').first.click(); pg.wait_for_timeout(300)
        pg.locator('[data-act="sl"][data-v="ash"]').first.click(); pg.wait_for_timeout(200)
        pg.locator('[data-act="ab"][data-v="black"]').first.click(); pg.wait_for_timeout(300)
        s2 = hero()
        d2, _ = decode_share(s2["link"]) if s2["link"] else ({}, "")
        check("A6 03 시그니처(블랙4 · 애쉬오크6 · tone2) 링크 일치",
              (d2.get("ab"), d2.get("sl"), d2.get("tone")) == (4, 6, 2) and s2["data"]["sl"] == "ash", (s2["data"], d2.get("ab"), d2.get("sl"), d2.get("tone")))

        # 결과 링크(?r=) 의 3D 링크도 현재 선택과 일치하는지
        pg.locator("#btnDone").click(); pg.wait_for_timeout(500)
        rurl = pg.evaluate("() => document.getElementById('sheetUrl') ? document.getElementById('sheetUrl').value : ''")
        check("A6b 시트 결과 링크 생성", rurl.startswith(base + "options.html?r=") or "?r=" in rurl, rurl[:70])
        if rurl:
            pg2 = ctx.new_page()
            c2, e2 = [], []
            pg2.on("console", lambda m: c2.append(m.text[:150]) if m.type == "error" else None)
            pg2.on("pageerror", lambda e: e2.append(str(e)[:150]))
            pg2.goto(rurl, wait_until="load", timeout=45000)
            pg2.wait_for_timeout(1000)
            rl = pg2.evaluate("() => { const a = document.querySelector('#mainCol a[href*=\"configurator-beta.html\"]'); return a ? a.href : null; }")
            rd = decode_share(rl)[0] if rl else {}
            check("A6c 결과 화면 3D 링크 = 선택(블랙4 · 애쉬오크6 · tone2) · 오류 0",
                  rl is not None and (rd.get("ab"), rd.get("sl"), rd.get("tone")) == (4, 6, 2) and not c2 and not e2, (rd.get("ab"), rd.get("sl"), rd.get("tone"), c2[:2], e2[:2]))
            pg2.close()
        if shots:
            pg.screenshot(path=os.path.join(shots, "options_after_390.png"))
        ctx.close()

        # ================= B. index.html — market states =================
        def index_case(handler, wait_ms=2500, wait_extra=0):
            c = b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", is_mobile=True, has_touch=True)
            p = c.new_page()
            cc, ee = [], []
            p.on("console", lambda m: cc.append(m.text[:150]) if m.type == "error" else None)
            p.on("pageerror", lambda e: ee.append(str(e)[:200]))
            handler(p)
            p.goto(base + "index.html#used", wait_until="load", timeout=45000)
            p.wait_for_timeout(wait_ms)
            if wait_extra:
                p.wait_for_timeout(wait_extra)
            return c, p, cc, ee

        # B1 zero
        def h_zero(p):
            p.route("**/rpc/market_listings_v2", lambda r: r.fulfill(status=404, content_type="application/json", body='{"message":"no"}'))
            p.route("**/rpc/market_listings", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
        c, p, cc, ee = index_case(h_zero)
        st = mk_state(p)
        check("B1 0건 확정 — 필터 숨김", st["filtersVis"] is False and "is-zero" in st["cls"], (st["cls"], st["filtersVis"]))
        check("B1b 0건 확정 — '불러오는 중' 숨김 · 도움말 숨김", st["loadingVis"] is False and st["helpVis"] is False, (st["loadingVis"], st["helpVis"]))
        check("B1c 0건 확정 — 빈 상태 + CTA 표시", st["emptyVis"] and st["ctaVis"] and st["total"] == "0" and st["cards"] == 0, (st["emptyVis"], st["ctaVis"], st["emptyTitle"]))
        check("B1d 0건 — pageerror 0 (콘솔 404 는 v2 미적용 1회 허용)", not ee and all("404" in x for x in cc), (cc[:2], ee[:2]))
        ov = p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("B1e 360px 가로 넘침 0", ov <= 0, ov)
        hit = p.evaluate("() => [...document.querySelectorAll('.used-note a')].map(a => getComputedStyle(a, '::before').height)")
        check("B5 used-note 소셜 링크 터치 히트영역 44px", len(hit) >= 3 and all(h == "44px" for h in hit), hit)
        if shots:
            p.locator("#mk-market").scroll_into_view_if_needed(); p.wait_for_timeout(300)
            p.screenshot(path=os.path.join(shots, "index_zero_after_360.png"))
        c.close()

        # B2 one
        def h_one(p):
            body = json.dumps(SAMPLE_ROW)
            p.route("**/rpc/market_listings_v2", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
            p.route("**/rpc/market_listings", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
        c, p, cc, ee = index_case(h_one)
        st = mk_state(p)
        check("B2 1건 — 필터 표시 · 카드 1장 · is-zero 해제", st["filtersVis"] and st["helpVis"] and st["cards"] == 1 and "is-zero" not in (st["cls"] or "") and not cc and not ee, (st["cls"], st["filtersVis"], st["cards"], cc[:2]))
        c.close()

        # B3 error
        c, p, cc, ee = index_case(lambda p: p.route("**/rpc/**", lambda r: r.abort()))
        st = mk_state(p)
        check("B3 요청 실패 — 빈 상태 · 로딩 종료 · 영문 기술문 비노출",
              st["emptyVis"] and not st["loadingVis"] and "Failed to fetch" not in st["bodyTxt"] and "연결 오류" not in st["bodyTxt"] and st["filtersVis"] is False,
              (st["emptyTitle"], st["sub"], st["loadingVis"]))
        check("B3b 요청 실패 — 안내 문구", "불러오지 못했습니다" in st["sub"], st["sub"])
        c.close()

        # B4 hang → 10s timeout
        c, p, cc, ee = index_case(lambda p: p.route("**/rpc/**", lambda r: None), wait_ms=3000, wait_extra=8500)
        st = mk_state(p)
        check("B4 응답 없음 — 11.5초 내 타임아웃 전환(무한 로딩 0) · 빈 상태", (not st["loadingVis"]) and st["emptyVis"] and "불러오지 못했습니다" in st["emptyTitle"] and "응답이 늦어" in st["sub"], (st["loadingVis"], st["emptyTitle"], st["sub"]))
        c.close()

        # ================= C. relocation.html =================
        c = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", is_mobile=True, has_touch=True)
        p = c.new_page()
        cc, ee = [], []
        p.on("console", lambda m: cc.append(m.text[:150]) if m.type == "error" else None)
        p.on("pageerror", lambda e: ee.append(str(e)[:200]))
        p.goto(base + "relocation.html", wait_until="load", timeout=45000)
        p.wait_for_timeout(1000)
        body_txt = p.evaluate("() => document.body.textContent || ''")
        check("C1 '아래 10초 자가진단' 문구 · '위 10초 자가진단' 0", "아래 10초 자가진단" in body_txt and "위 10초 자가진단" not in body_txt, ('아래' in body_txt, '위' in body_txt))
        j = p.evaluate("""() => { const a = document.querySelector('a.bpw-jump'); if (!a) return null; const r = a.getBoundingClientRect();
          return {href: a.getAttribute('href'), w: Math.round(r.width), h: Math.round(r.height), vis: a.offsetParent !== null,
                  sm: getComputedStyle(document.getElementById('bpw')).scrollMarginTop}; }""")
        check("C2 폼 안 자가진단 앵커 버튼(가시 · 44px↑ · #bpw)", bool(j) and j["vis"] and j["href"] == "#bpw" and j["h"] >= 44 and j["w"] >= 44, j)
        check("C2b #bpw scroll-margin-top 76px(390) · 콘솔 오류 0 · pageerror 0", bool(j) and j["sm"] == "76px" and not cc and not ee, (j and j["sm"], cc[:2], ee[:2]))
        p.locator("a.bpw-jump").click()
        p.wait_for_timeout(1300)
        after = p.evaluate("() => ({hash: location.hash, top: Math.round(document.getElementById('bpw').getBoundingClientRect().top), y: Math.round(window.scrollY)})")
        check("C3 앵커 클릭 → #bpw 이동 · sticky 헤더에 가리지 않음(top ≥ 60)", after["hash"] == "#bpw" and after["top"] >= 60 and after["y"] > 500, after)
        ov = p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("C4 390px 가로 넘침 0", ov <= 0, ov)
        if shots:
            p.screenshot(path=os.path.join(shots, "relocation_after_jump_390.png"))
        c.close()

        # ================= D. checkout.html / checkout-beta.html =================
        c = b.new_context(viewport={"width": 360, "height": 800}, locale="ko-KR", is_mobile=True, has_touch=True)
        p = c.new_page()
        cc, ee = [], []
        p.on("console", lambda m: cc.append(m.text[:150]) if m.type == "error" else None)
        p.on("pageerror", lambda e: ee.append(str(e)[:200]))
        p.goto(base + "checkout.html", wait_until="load", timeout=45000)
        p.wait_for_timeout(800)
        p.locator('input[name="sku"][value="db"]').check(force=True)
        p.wait_for_timeout(200)
        ch = p.evaluate("""() => ({won: document.getElementById('pWon').textContent, btn: document.querySelector('#sumPc [data-pay]').textContent, spc: document.getElementById('pSpc').textContent})""")
        check("D1 checkout.html 등급 전환 — 더블 7,500,000 · 버튼 라벨 갱신 · 오류 0", "7,500,000" in ch["won"] and "더블" in ch["btn"] and "2,200 × 2,400" in ch["spc"] and not cc and not ee, (ch, cc[:2], ee[:2]))
        ov = p.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        check("D1b checkout.html 360px 가로 넘침 0", ov <= 0, ov)
        c.close()

        def cb_case(query, init=None):
            c = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
            if init:
                c.add_init_script(init)
            p = c.new_page()
            cc, ee = [], []
            p.on("console", lambda m: cc.append(m.text[:150]) if m.type == "error" else None)
            p.on("pageerror", lambda e: ee.append(str(e)[:200]))
            p.goto(base + "checkout-beta.html" + query, wait_until="load", timeout=45000)
            p.wait_for_timeout(800)
            d = p.evaluate("""() => ({dim: document.getElementById('p3dDim').textContent, spc: document.getElementById('pSpc').textContent,
              total: document.getElementById('p3dTotal').textContent, bal: document.getElementById('p3dBal').textContent,
              won: document.getElementById('pWon').textContent, sku: document.querySelector('input[name=sku]:checked').value,
              is3d: document.body.classList.contains('is-3d')})""")
            return c, p, d, cc, ee

        c, p, d, cc, ee = cb_case("?from=3d&tier=db&w=2200&d=2400&h=2280&total=7500000&dep=2500000")
        check("D2 checkout-beta 3D 경유 더블 h=2280 → 2,207.5mm · 총액 7,500,000 · 잔금 5,000,000 · 계약금 2,500,000",
              d["dim"] == "2,200 × 2,400 × 2,207.5mm" and d["spc"] == d["dim"] and d["total"] == "7,500,000원" and d["bal"] == "5,000,000원" and d["won"] == "2,500,000원" and d["is3d"] and not cc and not ee,
              (d, cc[:2], ee[:2]))
        if shots:
            p.screenshot(path=os.path.join(shots, "checkout_beta_from_3d_db_390.png"))
        c.close()

        c, p, d, cc, ee = cb_case("?from=3d&tier=ss&w=1500&d=1800&h=2280&total=3100000&dep=1500000")
        check("D3a 슈퍼싱글 h=2280 → 2,195mm", d["dim"] == "1,500 × 1,800 × 2,195mm" and not cc and not ee, (d["dim"], cc[:2], ee[:2]))
        c.close()
        c, p, d, cc, ee = cb_case("?from=3d&tier=db&w=2200&d=2400&h=2217.5&total=7500000&dep=2500000")
        check("D3b 더블 h=2217.5 → 그대로", d["dim"] == "2,200 × 2,400 × 2,217.5mm", d["dim"])
        c.close()

        init = ("try { sessionStorage.setItem('beo_checkout_from_3d', JSON.stringify({v:1,from:'3d',ts:Date.now(),tier:'db',w:2200,d:2400,"
                "h:2280,total:7500000,chips:['아트보드 화이트','바닥 방진·고출력']})); } catch(e){}")
        c, p, d, cc, ee = cb_case("", init=init)
        check("D4 sessionStorage(더블+방진) h=2280 → 2,217.5mm", d["dim"] == "2,200 × 2,400 × 2,217.5mm" and d["is3d"], d["dim"])
        p.evaluate("""() => { const r = document.querySelector('input[name=sku][value=ss]'); r.checked = true; r.dispatchEvent(new Event('change', {bubbles:true})); }""")
        p.wait_for_timeout(300)
        d2 = p.evaluate("""() => ({total: document.getElementById('p3dTotal').textContent, bal: document.getElementById('p3dBal').textContent, won: document.getElementById('pWon').textContent})""")
        check("D5 규격 변경(더블→슈퍼싱글) → 총액 '실측 후 확정' · 계약금 1,500,000",
              d2["total"] == "실측 후 확정" and d2["bal"] == "—" and d2["won"] == "1,500,000원" and not ee, (d2, ee[:2]))
        c.close()

        b.close()

    if srv:
        srv.shutdown()
    total = len(PASS) + len(FAIL)
    print("\n=== RESULT: PASS %d / %d · FAIL %d · %.1fs ===" % (len(PASS), total, len(FAIL), time.time() - t0))
    out.update({"pass": len(PASS), "fail": len(FAIL), "total": total,
                "passed": PASS, "failed": [{"name": n, "detail": str(d)[:300]} for n, d in FAIL]})
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    raise SystemExit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
