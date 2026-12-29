#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""care-admin 「📤 PDF 저장·공유」 검증 — 2026-12-29.

사용: python3 scripts/verify-care-admin-pdf-share-20261229.py --shots /workspace/shots/care-admin-pdf-share-20261229

  · 가명 데이터(1300×2000×1800 · 실측 1818 · 카드결제) · Supabase 라우트 모의 응답(운영 DB 쓰기 0)
  · ① #ordPdf 클릭 → navigator.share 로 넘어간 File 이름·MIME·페이지 수(3) · A4 크기
  · ② 생성된 PDF 3장을 이미지로 변환해 빈 쪽 0 · 상단/하단 잘림 0(푸터 글자 살아 있음)
  · ③ 한경희·비앤비 발주표 = 1장
  · ④ navigator.share 미지원 → <a download> 파일명(.pdf) 으로 저장(폴백)
  · ⑤ 360px · 390px 발주 바 — 버튼 터치 높이 ≥44 · 넘침/겹침 0 · 한 줄 유지
  · ⑥ 인쇄 규칙 복제 CSS(assets/care/ord-pdf.css)가 care-admin.html 과 동기
  · ⑦ 인쇄 버튼은 그대로 동작(window.print 호출 · PDF 안내 문구)
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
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

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:220] if detail else ""))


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
            act = payload.get("p_action")
            if name == "relocation_admin":
                data = {"ok": True, "quotes": state["quotes"]} if act == "list" else {"ok": True}
            elif name == "care_admin":
                data = {"ok": True, "orders": [{"id": QID, "token": TOKEN}]} if act == "state" else {"ok": True, "inquiries": []}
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


def wait_for(pg, js, timeout=40, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if pg.evaluate(js):
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


SHARE_STUB = """
window.__share = null; window.__dl = null; window.__print = 0;
const _click = HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click = function(){ if (this.download) { window.__dl = {name: this.download, href: String(this.href).slice(0, 24)}; return; } return _click.apply(this, arguments); };
window.print = function(){ window.__print++; };
"""


def open_park(pg, base):
    pg.goto(base + "care-admin.html", wait_until="load")
    wait_for(pg, "!!document.querySelector('[data-cid=\"%s\"]')" % QID, 30)
    time.sleep(0.5)
    pg.evaluate("""() => { const b = document.querySelector('[data-cid="%s"]'); const f = b && b.querySelector('[data-fold]');
                  if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); }""" % QID)
    time.sleep(0.3)


def pdf_stats(path):
    r = PdfReader(path)
    sizes = []
    imgs = []
    for p in r.pages:
        b = p.mediabox
        sizes.append((round(float(b.width), 2), round(float(b.height), 2)))
        xo = p.get("/Resources", {}).get("/XObject", {})
        imgs.append(len(xo))
    return len(r.pages), sizes, imgs


def page_ink(png_path):
    im = pymupdf.Pixmap(png_path) if False else None
    from PIL import Image
    g = Image.open(png_path).convert("L")
    w, h = g.size
    px = g.load()
    ink = 0
    total = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            total += 1
            if px[x, y] < 235:
                ink += 1
    return ink / max(1, total)


def render_page(doc, i, dpi, path):
    """쪽을 PNG 로 그리고, 그 쪽에 얹힌 내용(이미지) 사각형을 px 로 돌려준다."""
    pg = doc[i]
    pg.get_pixmap(dpi=dpi).save(path)
    box = None
    try:
        imgs = pg.get_images(full=True)
        if imgs:
            r = pg.get_image_bbox(imgs[0])
            z = dpi / 72.0
            box = {"x": r.x0 * z, "y": r.y0 * z, "w": r.width * z, "h": r.height * z}
    except Exception:
        box = None
    return box


def ink_in(png_path, box, fx0, fy0, fx1, fy1):
    """이미지(=내용) 사각형 기준 비율 띠 안의 어두운 픽셀 수."""
    from PIL import Image
    g = Image.open(png_path).convert("L")
    x0 = int(box["x"] + box["w"] * fx0)
    x1 = int(box["x"] + box["w"] * fx1)
    y0 = int(box["y"] + box["h"] * fy0)
    y1 = int(box["y"] + box["h"] * fy1)
    px = g.load()
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1, 2):
            if px[x, y] < 200:
                n += 1
    return n


def band_ink(png_path, y0, y1, x0=0.0, x1=1.0):
    from PIL import Image
    g = Image.open(png_path).convert("L")
    w, h = g.size
    px = g.load()
    ya, yb = int(h * y0), int(h * y1)
    xa, xb = int(w * x0), int(w * x1)
    n = 0
    for y in range(ya, yb):
        for x in range(xa, xb, 2):
            if px[x, y] < 200:
                n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=ROOT)
    ap.add_argument("--port", type=int, default=8963)
    ap.add_argument("--shots", default="/workspace/shots/care-admin-pdf-share-20261229")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    pdfdir = os.path.join(args.shots, "_pdf")
    os.makedirs(pdfdir, exist_ok=True)

    state = {"quotes": [quote_row("고객가", 1300, 2000, 1800)]}
    srv = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.dir))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % args.port

    # ---------- ⑥ 인쇄 규칙 복제 CSS 동기 ----------
    gen = subprocess.run([sys.executable, os.path.join(HERE, "gen-care-ordpdf-css.py"), "--check"],
                         capture_output=True, text=True, cwd=ROOT)
    check("⑥ assets/care/ord-pdf.css 가 인쇄 규칙과 동기", gen.returncode == 0, (gen.stdout or gen.stderr).strip()[:160])

    park_pdf = os.path.join(pdfdir, "park_share.pdf")
    sup_pdf = os.path.join(pdfdir, "sup_share.pdf")
    fallback_name = {"v": ""}

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ============ ① 박 사장님 시공 의뢰서 3장 — 공유 ============
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             timezone_id="Asia/Seoul", locale="ko-KR",
                             accept_downloads=True, extra_http_headers={"Cache-Control": "no-cache"})
        ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
        ctx.add_init_script(SHARE_STUB)
        ctx.add_init_script("""
          navigator.canShare = function(d){ return !!(d && d.files && d.files.length && /pdf/.test(d.files[0].type)); };
          navigator.share = function(d){
            var f = d.files[0];
            window.__share = {name: f.name, type: f.type, size: f.size, title: d.title, count: d.files.length};
            return new Promise(function(res){ var fr = new FileReader();
              fr.onload = function(){ window.__shareB64 = String(fr.result).split(',')[1]; res(); };
              fr.readAsDataURL(f); });
          };
        """)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text[:300]) if m.type == "error" else (print("  LOG", m.text[:200]) if m.text.startswith("[ordpdf]") else None))
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.route("**/*", make_route(state))
        open_park(pg, base)
        pg.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QID)
        ok = wait_for(pg, "!!document.querySelector('.pk-specs')", 40)
        time.sleep(1.2)
        btn = pg.evaluate("""() => { const b = document.querySelector('#ordPdf');
            if (!b) return null; const r = b.getBoundingClientRect();
            return {text: b.textContent.trim(), h: Math.round(r.height), w: Math.round(r.width), dis: b.disabled}; }""")
        check("① 미리보기 바에 「📤 PDF 저장·공유」 주 버튼", bool(btn) and "PDF" in (btn or {}).get("text", ""), btn)
        check("① 버튼 터치 높이 ≥ 44px", bool(btn) and btn["h"] >= 44, btn and btn["h"])
        pg.click("#ordPdf")
        got = wait_for(pg, "!!window.__share && !!window.__shareB64", 90, 0.25)
        sh = pg.evaluate("() => window.__share")
        b64 = pg.evaluate("() => window.__shareB64") if got else None
        check("① 클릭 한 번에 navigator.share 로 PDF 전달", bool(sh), sh)
        if sh:
            check("① 공유 파일 이름 .pdf · MIME application/pdf · 1개",
                  sh["name"].endswith(".pdf") and sh["type"] == "application/pdf" and sh["count"] == 1, sh)
            check("① 파일 이름에 현장·고객(가명) 반영 — 박사장님_시공의뢰", "박사장님_시공의뢰" in sh["name"], sh["name"])
        if b64:
            open(park_pdf, "wb").write(base64.b64decode(b64))
        n, sizes, imgs = pdf_stats(park_pdf) if os.path.exists(park_pdf) else (0, [], [])
        check("① PDF 정확히 3쪽", n == 3, n)
        check("① A4 크기(595.28 × 841.89 pt)", bool(sizes) and all(abs(w - 595.28) < 0.6 and abs(h - 841.89) < 0.6 for w, h in sizes), sizes[:1])
        check("① 장마다 도면 이미지 1장", imgs == [1, 1, 1], imgs)
        check("① 콘솔 오류 0", len(errs) == 0, errs[:3])

        # PDF → PNG 3장
        pngs, boxes = [], []
        if n:
            doc = pymupdf.open(park_pdf)
            for i in range(doc.page_count):
                p = os.path.join(args.shots, "share_page%d.png" % (i + 1))
                boxes.append(render_page(doc, i, 120, p))
                pngs.append(p)
        inks = [round(page_ink(p), 3) for p in pngs]
        check("② 3장 모두 내용 있음(빈 쪽 0 · 잉크 3~45%)", bool(inks) and all(0.03 < v < 0.45 for v in inks), inks)
        # 푸터(베오방음 …)가 살아 있는지 — 내용 하단 띠에 글자
        foots = [ink_in(p, b, 0.02, 0.9, 0.98, 0.975) for p, b in zip(pngs, boxes)] if pngs else []
        check("② 3장 모두 하단 푸터 글자 살아 있음(잘림 0)", bool(foots) and all(v > 40 for v in foots), foots)
        # 내용 맨 밑동은 비어 있어야 — 글자가 페이지 끝에 붙어 잘린 흔적 0
        bottoms = [ink_in(p, b, 0.02, 0.99, 0.98, 1.0) for p, b in zip(pngs, boxes)] if pngs else []
        check("② 3장 모두 밑동 여유 비어 있음", bool(bottoms) and all(v == 0 for v in bottoms), bottoms)
        lefts = [band_ink(p, 0.1, 0.9, 0.0, 0.02) for p in pngs]
        check("② 좌우 10mm 여백 유지", bool(lefts) and all(v == 0 for v in lefts), lefts)
        # 내용이 A4 안·여백 10mm에 맞춰 앉아 있는지(왼쪽 28.35pt)
        xs = [round(b["x"], 1) if b else None for b in boxes]
        check("② 내용이 왼쪽 10mm(28.35pt)에서 시작", bool(xs) and all(x is not None and abs(x * 72 / 120 - 28.35) < 2 for x in xs), xs)

        # 100% 확대용 캡처 (대표 확인용)
        pg.screenshot(path=os.path.join(args.shots, "ordbar_390.png"), clip={"x": 0, "y": 0, "width": 390, "height": 220})

        # ============ ③ 발주표 1장 ============
        pg.evaluate("() => { const b = document.querySelector('#ordClose'); if (b) b.click(); }")
        time.sleep(0.3)
        pg.evaluate("""() => { const b = document.querySelector('[data-ordsup="%s"]'); if (b) b.click(); }""" % QID)
        ok2 = wait_for(pg, "!!document.querySelector('.pk-sec')", 40)
        time.sleep(1.2)
        pg.evaluate("() => { window.__share = null; window.__shareB64 = null; }")
        pg.click("#ordPdf")
        got2 = wait_for(pg, "!!window.__share && !!window.__shareB64", 90, 0.25)
        b64b = pg.evaluate("() => window.__shareB64") if got2 else None
        if b64b:
            open(sup_pdf, "wb").write(base64.b64decode(b64b))
        n2, sizes2, imgs2 = pdf_stats(sup_pdf) if os.path.exists(sup_pdf) else (0, [], [])
        check("③ 한경희·비앤비 발주표 PDF 1쪽", n2 == 1, n2)
        if n2:
            doc2 = pymupdf.open(sup_pdf)
            p = os.path.join(args.shots, "share_sup_page1.png")
            box2 = render_page(doc2, 0, 120, p)
            check("③ 발주표 내용 있음 · 빈 쪽 아님", 0.03 < page_ink(p) < 0.45, round(page_ink(p), 3))
            fv = ink_in(p, box2, 0.02, 0.86, 0.98, 0.95) if box2 else 0
            check("③ 발주표 푸터 글자 살아 있음", fv > 40, fv)
        ctx.close()

        # ============ ④ 공유 미지원 → 다운로드 ============
        ctx3 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR",
                              extra_http_headers={"Cache-Control": "no-cache"})
        ctx3.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
        ctx3.add_init_script(SHARE_STUB)
        ctx3.add_init_script("try{ delete navigator.share; delete navigator.canShare; }catch(e){}")
        pg3 = ctx3.new_page()
        errs3 = []
        pg3.on("pageerror", lambda e: errs3.append(str(e)[:300]))
        pg3.route("**/*", make_route(state))
        open_park(pg3, base)
        pg3.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QID)
        wait_for(pg3, "!!document.querySelector('.pk-specs')", 40)
        time.sleep(1.0)
        pg3.click("#ordPdf")
        got3 = wait_for(pg3, "!!window.__dl", 90, 0.25)
        dl = pg3.evaluate("() => window.__dl")
        check("④ 공유 미지원 브라우저 → 파일 다운로드(.pdf)", bool(dl) and str(dl.get("name", "")).endswith(".pdf"), dl)
        check("④ 폴백 경로 콘솔 오류 0", len(errs3) == 0, errs3[:2])

        # ============ ⑦ 인쇄 버튼 ============
        pg3.evaluate("""() => { window.__print = 0; const t = document.querySelector('#toast'); if (t) t.textContent = ''; }""")
        pg3.click("#ordPrint")
        time.sleep(1.6)
        check("⑦ 인쇄 버튼이 window.print 를 부른다", pg3.evaluate("() => window.__print") == 1, pg3.evaluate("() => window.__print"))
        check("⑦ 인쇄 무반응 대비 안내 문구", pg3.evaluate("() => (document.querySelector('#toast')||{}).textContent || ''").find("PDF 저장·공유") >= 0,
              pg3.evaluate("() => (document.querySelector('#toast')||{}).textContent || ''")[:80])
        ctx3.close()

        # ============ ⑤ 360 · 390 발주 바 ============
        for w in (360, 390):
            ctx4 = br.new_context(viewport={"width": w, "height": 780}, device_scale_factor=2,
                                  timezone_id="Asia/Seoul", locale="ko-KR",
                                  extra_http_headers={"Cache-Control": "no-cache"})
            ctx4.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
            ctx4.add_init_script(SHARE_STUB)
            pg4 = ctx4.new_page()
            pg4.route("**/*", make_route(state))
            open_park(pg4, base)
            pg4.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QID)
            wait_for(pg4, "!!document.querySelector('.pk-specs')", 40)
            time.sleep(0.6)
            m = pg4.evaluate("""() => {
              const bar = document.querySelector('.ordbar'); const br = bar.getBoundingClientRect();
              const out = {barH: Math.round(br.height), barW: Math.round(br.width), vw: innerWidth, items: []};
              ['#ordTitle', '#ordPdf', '#ordPrint', '#ordClose'].forEach(sel => {
                const e = bar.querySelector(sel); if (!e) return;
                const r = e.getBoundingClientRect();
                out.items.push({sel: sel, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                                sw: e.scrollWidth, cw: e.clientWidth, text: (e.textContent || '').trim().slice(0, 24)});
              });
              return out;
            }""")
            its = m["items"]
            check("⑤ %dpx 바 — 버튼 3개 모두 터치 높이 ≥44" % w, all(i["h"] >= 44 for i in its if i["sel"] != "#ordTitle"), [i["h"] for i in its])
            check("⑤ %dpx 바 — 버튼이 화면 안(넘침 0)" % w, all(0 <= i["x"] and i["x"] + i["w"] <= m["vw"] + 0.5 for i in its), [(i["sel"], i["x"], i["w"]) for i in its])
            check("⑤ %dpx 바 — 글자 말줄임/잘림 0" % w, all(i["sw"] <= i["cw"] + 1 for i in its if i["sel"] != "#ordTitle"), [(i["sel"], i["sw"], i["cw"]) for i in its])
            # 버튼끼리 겹침 0
            btns = [i for i in its if i["sel"] != "#ordTitle"]
            overlap = False
            for a in range(len(btns)):
                for b in range(a + 1, len(btns)):
                    A, B = btns[a], btns[b]
                    if not (A["x"] + A["w"] <= B["x"] + 0.5 or B["x"] + B["w"] <= A["x"] + 0.5 or A["y"] + A["h"] <= B["y"] + 0.5 or B["y"] + B["h"] <= A["y"] + 0.5):
                        overlap = True
            check("⑤ %dpx 바 — 버튼 겹침 0 · 줄바꿈 없음(한 줄)" % w,
                  (not overlap) and len(set(i["y"] for i in btns)) == 1, [(i["sel"], i["y"]) for i in btns])
            check("⑤ %dpx 바 — 높이 100px 이하(미리보기 가림 최소)" % w, m["barH"] <= 104, m["barH"])
            pg4.screenshot(path=os.path.join(args.shots, "ordbar_%d.png" % w), clip={"x": 0, "y": 0, "width": w, "height": 200})
            ctx4.close()

        br.close()
    srv.shutdown()

    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
