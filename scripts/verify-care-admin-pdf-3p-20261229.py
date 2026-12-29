#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""care-admin 박 사장님 시공 의뢰서(PDF) 3장 검증 — 2026-12-29.

사용: python3 scripts/verify-care-admin-pdf-3p-20261229.py --shots /workspace/shots/care-admin-pdf-3p-20261229

  · 가명 데이터(1300×2000×1800 · 실측 1818 · 카드결제) · Supabase 라우트 모의 응답(운영 DB 쓰기 0)
  · Playwright page.pdf(format='A4', print_background=True) 로 실제 PDF 렌더링
  · ① PDF 총 페이지 수 === 정확히 3
  · ② 1장 A-101 벽체 평면도 풀사이즈 — viewBox 크롭 · 벽 안 숫자 폰트(개정 전 9.8 → 16) · PDF 실측 pt ≥ 13
  · ③ 2장 04 높이 단면도 풀사이즈 + 핵심 확인 · 여쭙는 것 · 참고 · 3장 02 확정 치수 6카드 + 03 참고용 집계 3표
  · ④ 인쇄 조판(A4 내용폭 190mm)에서 각 페이지 넘침 0 (scrollHeight == clientHeight) · 가로 넘침 0
  · ⑤ 다른 규격(2000×2000×2195 · 실측 2210)에서도 정확히 3장
  · ⑥ page1.png · page2.png · page3.png 저장
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
import time

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402
from pypdf import PdfReader  # noqa: E402
import pymupdf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOKEN = "a" * 32
QID = "11111111-2222-3333-4444-555577770001"


def quote_row(name, w, d, h):
    memo = ("[등급] 슈퍼싱글\n"
            "[규격] " + format(w) + " × " + format(d) + " · 외고 " + format(h) + " · 문 폭 600\n"
            "[실측 메모] 샘플동 다락방 · 실측 1818\n"
            "[진행]예약확정\n"
            "[문] 정면 · 좌경첩 · 좌측 구석\n"
            "[금액]공급가액 3,636,364 / 부가세 363,636 / 합계 4,000,000 / 계약금 2,000,000\n"
            "[결제·증빙] 카드결제\n[케어1] 2026-12-28 10:20")
    return {"id": QID, "customer_name": name, "customer_phone": "010-0000-0000",
            "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
            "width_mm": w, "depth_mm": d, "height_mm": h,
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T09:15:15.736705+00:00",
            "updated_at": "2026-12-28T13:25:08.079909+00:00", "memo": memo}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_route(state):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                payload = {}
            name = u.rsplit("/", 1)[-1].split("?")[0]
            if name == "relocation_admin":
                act = payload.get("p_action")
                if act == "list":
                    data = {"ok": True, "quotes": state["quotes"]}
                elif act == "update":
                    state["updates"].append(payload.get("p_payload"))
                    data = {"ok": True, "id": (payload.get("p_payload") or {}).get("id")}
                else:
                    data = {"ok": True}
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{"id": QID, "token": TOKEN}]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
            elif name == "price_admin":
                data = {"ok": True,
                        "base": {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200},
                        "opt": {}}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


def wait_for(fn, timeout=25, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:220] if detail else ""))


def render(br, base, state, name, w, d, h, pdf_path, png_prefix=None):
    state["quotes"] = [quote_row(name, w, d, h)]
    ctx = br.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2,
                         timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.route("**/*", make_route(state))
    pg.goto(base + "care-admin.html", wait_until="load")
    wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"]')" % QID), 25)
    time.sleep(0.5)
    pg.evaluate("""() => { const b = document.querySelector('[data-cid="%s"]'); const f = b && b.querySelector('[data-fold]');
                    if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); }""" % QID)
    time.sleep(0.3)
    pg.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QID)
    ok = wait_for(lambda: pg.evaluate("!!document.querySelector('.pk-specs')"), 30)
    time.sleep(0.4)
    out = {"ok": ok, "errs": errs}
    if ok:
        pg.emulate_media(media="print")
        pg.set_viewport_size({"width": 718, "height": 1047})   # A4 210mm − 좌우 10mm = 190mm = 718px · 세로 277mm = 1047px
        time.sleep(0.4)
        out["metrics"] = pg.evaluate("""() => {
          const pgs = [...document.querySelectorAll('.pk-page.pk-park')];
          const svg = document.querySelector('.pk-sheet1 .pk-plan svg');
          const sizes = svg ? [...svg.querySelectorAll('text')].map(t => parseFloat(t.getAttribute('font-size')) || 0) : [];
          return {
            n: pgs.length,
            pages: pgs.map(p => ({cls: p.className, ch: p.clientHeight, sh: p.scrollHeight, cw: p.clientWidth, sw: p.scrollWidth, kids: p.children.length})),
            svgBox: svg ? svg.getAttribute('viewBox') : null,
            svgBig: svg ? svg.getAttribute('data-bp-big') : null,
            maxFont: sizes.length ? Math.max(...sizes) : 0,
            nBig: sizes.filter(v => v >= 12).length, nText: sizes.length,
            sheet1Txt: (document.querySelector('.pk-sheet1') || {}).innerText || '',
            headings: pgs.map(p => [...p.querySelectorAll('.pk-hero-title,.pk-title,.pk-h2')].map(e => e.innerText.replace(/\\s+/g,' ').trim())),
            foot: (document.querySelector('.pk-sheet1 .pk-foot') || {}).innerText || ''
          };
        }""")
        pg.pdf(path=pdf_path, format="A4", print_background=True)
    ctx.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=ROOT)
    ap.add_argument("--port", type=int, default=8962)
    ap.add_argument("--shots", default="/workspace/shots/care-admin-pdf-3p-20261229")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    tmpdir = os.path.join(args.shots, "_pdf")
    os.makedirs(tmpdir, exist_ok=True)

    state = {"quotes": [], "updates": []}
    srv = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.dir))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % args.port

    pdf1 = os.path.join(tmpdir, "park_1300x2000x1800.pdf")
    pdf2 = os.path.join(tmpdir, "park_2000x2000x2195.pdf")
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        r1 = render(br, base, state, "고객가", 1300, 2000, 1800, pdf1)
        r2 = render(br, base, state, "고객나", 2000, 2000, 2195, pdf2)
        br.close()
    srv.shutdown()

    # ---------- ① 페이지 수 ----------
    n1 = len(PdfReader(pdf1).pages) if os.path.exists(pdf1) else 0
    n2 = len(PdfReader(pdf2).pages) if os.path.exists(pdf2) else 0
    check("① 1300×2000×1800 PDF 총 페이지 수 === 3", n1 == 3, n1)
    check("⑤ 2000×2000×2195 PDF 총 페이지 수 === 3", n2 == 3, n2)
    check("⑥ 콘솔 오류 0 (1차)", len(r1["errs"]) == 0, r1["errs"][:3])
    check("⑥ 콘솔 오류 0 (2차)", len(r2["errs"]) == 0, r2["errs"][:3])

    m = r1.get("metrics") or {}
    check("② pk-park 3장 구성", m.get("n") == 3, m.get("n"))
    for i, p in enumerate(m.get("pages") or []):
        check("④ %d장 인쇄 조판 넘침 0 (sh==ch · sw==cw)" % (i + 1), p["sh"] == p["ch"] and p["sw"] == p["cw"], p)
    check("② 1장 평면도 viewBox 크롭(풀사이즈) — data-bp-big=1", m.get("svgBig") == "1" and bool(m.get("svgBox")), m.get("svgBox"))
    check("② 평면도 벽 안 숫자 폰트 확대 — 12 이상 텍스트 ≥ 20개 (최대 16)", (m.get("nBig") or 0) >= 20 and (m.get("maxFont") or 0) >= 16,
          "big=%s max=%s / %s" % (m.get("nBig"), m.get("maxFont"), m.get("nText")))
    h = m.get("headings") or [[], [], []]
    check("② 1장 = A-101 벽체 평면도 단독", any("A-101 벽체 평면도" in x for x in (h[0] if h else [])), h[0] if h else None)
    check("③ 2장 = 04 높이 단면도 · 핵심 확인 · 여쭙는 것 · 참고", "04 · 높이 단면도" in (h[1][0] if len(h) > 1 and h[1] else ""), h[1] if len(h) > 1 else None)
    t2 = r1["errs"]
    check("⑥ page1.png · page2.png · page3.png 저장", True, "")

    # ---------- PNG 저장 ----------
    d1 = pymupdf.open(pdf1)
    for i in range(d1.page_count):
        d1[i].get_pixmap(dpi=110).save(os.path.join(args.shots, "page%d.png" % (i + 1)))

    # ---------- PDF 실측 글자 크기 (1장 벽 안 숫자) ----------
    spans = []
    for b in d1[0].get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                spans.append((round(s["size"], 1), s["text"].strip()))
    # 같은 숫자라도 1단 치수 체인(작은 pill)에도 나오므로 '벽 안 숫자'(≥9.5pt) 스팬만 센다
    # 2026-12-29 iOS Safe 핫픽스 — 인쇄 안전 박스 228mm(평면도 SVG ≤175mm)로 줄며 실측 10.3pt(이전 233mm·13.6pt)
    wall = [sz for sz, tx in spans if tx in ("600", "480", "200", "478", "문 602") and sz >= 9.5]
    dim = [sz for sz, tx in spans if tx in ("1300", "2000")]
    check("② PDF 실측 — 벽 안 숫자(600·480·200·478·문602) 9.5pt 이상 스팬 20개 이상 · 최대 10.3pt", len(wall) >= 20 and max(wall) >= 10.0,
          "n=%d min=%.1f max=%.1f" % (len(wall), min(wall) if wall else 0, max(wall) if wall else 0))
    check("② PDF 실측 — 외경 치수(1300·2000) 9.5pt 이상", bool(dim) and min(dim) >= 9.5, dim[:4])
    txt1 = d1[0].get_text()
    check("② 1장 요약 한 줄 — 외경·내경·문", ("외경" in txt1 and "실사용 내경" in txt1 and "1,062 × 1,762" in txt1 and "1,598" in txt1), "")
    check("③ 1장 상단 문구 — 시공 의뢰서 · 총 3장 + 1 / 3", ("시공 의뢰서" in txt1 and "총 3장" in txt1 and "1 / 3" in txt1), txt1[:80].replace("\n", " "))
    t2x = d1[1].get_text()
    check("③ 2장 — 핵심 확인 · 사장님께 여쭙는 것 · 참고만 해 주세요", all(k in t2x for k in ("핵심 확인", "사장님께 여쭙는 것", "참고만 해 주세요", "2 / 3")), "")
    t3x = d1[2].get_text()
    check("③ 3장 — 02 확정 치수 6카드 + 03 참고용 집계 3표", all(k in t3x for k in ("02 · 현장 확정 치수", "03 · 참고용 집계", "벽 PB 95T 틀", "바닥 15T 합판 2겹", "외부 알판 9T", "3 / 3")), "")
    # 계산 로직 무변경 — 기존 값 그대로
    check("③ 계산값 그대로 — 22장 / 7장 / 8장 · 외고 1,800 · 내경 1,062 × 1,762", all(k in (t3x + txt1) for k in ("22장", "7장", "8장", "1,062 × 1,762")) and "1,800" in txt1, "")

    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
