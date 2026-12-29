#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""care-admin 박 사장님 시공 의뢰서 — iOS Safari 인쇄 6장 찢어짐 핫픽스 검증 (2026-12-29).

사용: python3 scripts/verify-care-admin-pdf-ios-20261229.py --shots /workspace/shots/care-admin-pdf-ios-fix-20261229

  · 가명 데이터(1300×2000×1800 · 실측 1818 · 카드결제) · Supabase 라우트 모의 응답(운영 DB 쓰기 0)
  · (A) 일반 A4 margin 10mm — Playwright page.pdf ⇒ 정확히 3페이지 · 넘침 0 · 잘림 0
  · (B) 최악의 iOS Safari 시뮬레이션 — margin top 22mm / bottom 24mm / left·right 16mm + displayHeaderFooter(바닥글 URL·페이지번호)
        ⇒ 정확히 3페이지 · 오른쪽 잘림 0 · 하단 찢어짐 0 (1장 문 열림선·2장 참고·3장 외부 알판 9T+푸터가 각 장에!)
  · (C) 2000×2000×2195 (실측 2210) 규격도 (B) 조건에서 정확히 3페이지
  · 인쇄 안전 박스: 각 .pk-page.pk-park 높이 ≤ 228mm · 폭 100% · 좌우/세로 넘침 0 (폭 172mm/650px 포함)
  · 도면 가독성: 평면도 SVG viewBox 크롭(pk=1) · 벽 안 숫자 확대 유지 · 문 열림선(바깥 열림·좌경첩·1300) 1장 안에
  · 3장 PNG 저장 — ios-page1.png · ios-page2.png · ios-page3.png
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

MM = 72.0 / 25.4  # 1mm in pt


def quote_row(name, w, d, h, ceil=1818):
    memo = ("[등급] 슈퍼싱글\n"
            "[규격] %s × %s · 외고 %s · 문 폭 600\n" % (format(w), format(d), format(h)) +
            "[실측 메모] 샘플동 다락방 · 실측 %s\n" % format(ceil) +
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
                data = {"ok": True, "quotes": state["quotes"]} if payload.get("p_action") == "list" else {"ok": True}
            elif name == "care_admin":
                data = {"ok": True, "orders": [{"id": QID, "token": TOKEN}]} if payload.get("p_action") == "state" else {"ok": True, "inquiries": []}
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
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:260] if detail else ""))


# iOS Safari 바닥글 시뮬 — URL(왼쪽) · 날짜(오른쪽) · 페이지 x / y (iOS 인쇄 대화상자 기본)
IOS_HEADER = '<div style="font-size:1px;color:#fff;width:100%;"></div>'
IOS_FOOTER = ('<div style="width:100%;padding:0 4mm;font-size:7px;line-height:1.3;color:#333;'
              '-webkit-print-color-adjust:exact;display:flex;justify-content:space-between;align-items:flex-end;">'
              '<span>https://beosoundproof.com/care-admin.html</span>'
              '<span style="text-align:right;">2026. 12. 29. 오전 9:15<br>'
              '<span class="pageNumber"></span> 페이지 (총 <span class="totalPages"></span> 페이지)</span></div>')

IOS_MARGIN = {"top": "22mm", "bottom": "24mm", "left": "16mm", "right": "16mm"}
A4_MARGIN = {"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"}


def render(br, base, state, name, w, d, h, ceil, pdf_path, margin, ios_footer):
    state["quotes"] = [quote_row(name, w, d, h, ceil)]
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
    out = {"ok": ok, "errs": errs, "dom": {}}
    if not ok:
        ctx.close()
        return out

    # ---------- DOM 실측: 인쇄 미디어 · 여러 폭(172mm=650px → 190mm=718px) ----------
    pg.emulate_media(media="print")
    for wpx, label in ((650, "172mm"), (673, "178mm"), (687, "181.8mm"), (718, "190mm")):
        pg.set_viewport_size({"width": wpx, "height": 1047})
        time.sleep(0.25)
        out["dom"][label] = pg.evaluate("""() => {
          const PX2MM = 25.4 / 96;
          const pgs = [...document.querySelectorAll('.pk-page.pk-park')];
          return {
            overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            pages: pgs.map((p, i) => {
              const r = p.getBoundingClientRect();
              const cs = getComputedStyle(p);
              const over = [];
              p.querySelectorAll('*').forEach(e => {
                const er = e.getBoundingClientRect();
                if (er.width > 0 && (er.right > r.right + 0.6 || er.left < r.left - 0.6)) over.push(e.tagName + '.' + String(e.className.baseVal || e.className || '').slice(0, 30));
              });
              const kids = [...p.children].map(c => { const cr = c.getBoundingClientRect();
                return {cls: String(c.className).slice(0, 28), top: +(cr.top - r.top).toFixed(1), h: +cr.height.toFixed(1), bottom: +(cr.bottom - r.top).toFixed(1)}; });
              const svg = p.querySelector('.pk-plan svg, .pk-sec-svg svg');
              const sr = svg ? svg.getBoundingClientRect() : null;
              return {
                i: i + 1, h_mm: +(r.height * PX2MM).toFixed(1), w_mm: +(r.width * PX2MM).toFixed(1),
                sh: p.scrollHeight, ch: p.clientHeight, sw: p.scrollWidth, cw: p.clientWidth,
                overflow: cs.overflow, over: over.slice(0, 6), nOver: over.length, kids,
                svg: sr ? {w_mm: +(sr.width * PX2MM).toFixed(1), h_mm: +(sr.height * PX2MM).toFixed(1)} : null,
                maxKidBottom: Math.max(...kids.map(k => k.bottom)),
                footBottom: kids.length ? kids[kids.length - 1].bottom : 0
              };
            })
          };
        }""")

    # ---------- PDF ----------
    pg.set_viewport_size({"width": 718, "height": 1047})
    time.sleep(0.2)
    if ios_footer:
        # Chromium 은 CSS @page margin 을 page.pdf() margin 옵션보다 우선한다 — iOS Safari 가 자체 인쇄 가능 영역을
        # 강제하는 상황(좌우 16mm · 상 22mm · 하 24mm + 바닥글)을 그대로 재현하도록 @page 를 덮어쓴다.
        pg.add_style_tag(content="@page{size:A4 portrait;margin:22mm 16mm 24mm 16mm}")
        time.sleep(0.1)
    kw = dict(path=pdf_path, format="A4", print_background=True, margin=margin,
              prefer_css_page_size=False)
    if ios_footer:
        kw.update(display_header_footer=True, header_template=IOS_HEADER, footer_template=IOS_FOOTER)
    pg.pdf(**kw)
    ctx.close()
    return out


def page_text_bounds(page):
    """본문(푸터 템플릿 제외) 텍스트·그리기·이미지의 경계 (pt)."""
    W, H = page.rect.width, page.rect.height
    xs0, xs1, ys0, ys1 = [], [], [], []
    footer_txt = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        txt = "".join(s["text"] for l in b["lines"] for s in l["spans"])
        y0, y1 = b["bbox"][1], b["bbox"][3]
        # 헤더/푸터 템플릿(페이지번호·URL·날짜)은 페이지 하단 여백 안에 있다
        if y0 > H - 24 * MM + 2 and ("페이지" in txt or "beosoundproof.com" in txt or "오전" in txt or "오후" in txt):
            footer_txt.append(txt.strip())
            continue
        xs0.append(b["bbox"][0]); xs1.append(b["bbox"][2]); ys0.append(y0); ys1.append(y1)
    for d in page.get_drawings():
        r = d["rect"]
        if r.width <= 0 and r.height <= 0:
            continue
        xs0.append(r.x0); xs1.append(r.x1); ys0.append(r.y0); ys1.append(r.y1)
    return {"minx": min(xs0), "maxx": max(xs1), "miny": min(ys0), "maxy": max(ys1),
            "footer": footer_txt}


def pdf_report(pdf_path, margin, label):
    doc = pymupdf.open(pdf_path)
    n = doc.page_count
    rep = {"n": n, "pages": []}
    mm = lambda v: round(v / MM, 1)
    for i, page in enumerate(doc):
        W, H = page.rect.width, page.rect.height
        b = page_text_bounds(page)
        left = margin["left"] * MM if isinstance(margin["left"], (int, float)) else float(str(margin["left"]).replace("mm", "")) * MM
        right = float(str(margin["right"]).replace("mm", "")) * MM
        top = float(str(margin["top"]).replace("mm", "")) * MM
        bot = float(str(margin["bottom"]).replace("mm", "")) * MM
        rep["pages"].append({
            "i": i + 1,
            "maxx_mm": mm(b["maxx"]), "limitx_mm": mm(W - right), "minx_mm": mm(b["minx"]), "left_mm": mm(left),
            "maxy_mm": mm(b["maxy"]), "limity_mm": mm(H - bot), "miny_mm": mm(b["miny"]), "top_mm": mm(top),
            "footer": b["footer"],
            "txt": page.get_text(),
            "right_ok": b["maxx"] <= (W - right) + 1.0,
            "left_ok": b["minx"] >= left - 1.0,
            "bottom_ok": b["maxy"] <= (H - bot) + 1.0,
            "top_ok": b["miny"] >= top - 1.0,
        })
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=ROOT)
    ap.add_argument("--port", type=int, default=8966)
    ap.add_argument("--shots", default="/workspace/shots/care-admin-pdf-ios-fix-20261229")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    tmp = os.path.join(args.shots, "_pdf")
    os.makedirs(tmp, exist_ok=True)

    state = {"quotes": [], "updates": []}
    srv = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.dir))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % args.port

    pdfA = os.path.join(tmp, "A_1300x2000x1800_10mm.pdf")
    pdfB = os.path.join(tmp, "B_1300x2000x1800_ios.pdf")
    pdfC = os.path.join(tmp, "C_2000x2000x2195_ios.pdf")
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        rA = render(br, base, state, "고객가", 1300, 2000, 1800, 1818, pdfA, A4_MARGIN, False)
        rB = render(br, base, state, "고객가", 1300, 2000, 1800, 1818, pdfB, IOS_MARGIN, True)
        rC = render(br, base, state, "고객나", 2000, 2000, 2195, 2210, pdfC, IOS_MARGIN, True)
        br.close()
    srv.shutdown()

    for tag, r in (("A", rA), ("B", rB), ("C", rC)):
        check("%s 콘솔 오류 0 · 도면 계산 성공" % tag, r["ok"] and len(r["errs"]) == 0, r["errs"][:2])

    repA = pdf_report(pdfA, A4_MARGIN, "A")
    repB = pdf_report(pdfB, IOS_MARGIN, "B")
    repC = pdf_report(pdfC, IOS_MARGIN, "C")

    # ---------- (A)(B)(C) 페이지 수 ----------
    check("(A) 일반 A4 10mm — PDF 정확히 3페이지", repA["n"] == 3, repA["n"])
    check("(B) iOS Safari 시뮬 — PDF 정확히 3페이지", repB["n"] == 3, repB["n"])
    check("(C) 2000×2000×2195 iOS 시뮬 — PDF 정확히 3페이지", repC["n"] == 3, repC["n"])

    # ---------- 경계(잘림·찢어짐) 0 ----------
    for tag, rep in (("A", repA), ("B", repB), ("C", repC)):
        for p in rep["pages"]:
            check("(%s) %d장 오른쪽 잘림 0 (maxx %.1f ≤ %.1f mm)" % (tag, p["i"], p["maxx_mm"], p["limitx_mm"]), p["right_ok"])
            check("(%s) %d장 왼쪽 넘침 0 (minx %.1f ≥ %.1f mm)" % (tag, p["i"], p["minx_mm"], p["left_mm"]), p["left_ok"])
            check("(%s) %d장 하단 잘림 0 (maxy %.1f ≤ %.1f mm)" % (tag, p["i"], p["maxy_mm"], p["limity_mm"]), p["bottom_ok"])

    # ---------- (B) 각 장의 내용이 제 장에 온전히 ----------
    bpages = repB["pages"]
    if len(bpages) == 3:
        t1, t2, t3 = bpages[0]["txt"], bpages[1]["txt"], bpages[2]["txt"]
        check("(B) 1장 — 평면도 문 열림선까지 1장 안에 (바깥 열림·좌경첩·602·478·1300·110)",
              all(k in t1 for k in ("바깥 열림", "좌경첩", "602", "478", "1300", "110")), t1[-160:].replace("\n", " "))
        check("(B) 1장 — 2페이지로 찢어진 문 열림선 조각 없음", "바깥 열림" not in t2 and "좌경첩" not in t2)
        check("(B) 1장 — 상단 요약 줄 오른쪽 잘림 없이 (개구부·문위틀)", "개구부" in t1 and "문위틀" in t1)
        check("(B) 1장 — 푸터가 1장에 (다르게 잡으실 부분은 말씀해 주세요)", "다르게 잡으실 부분은 말씀해 주세요" in t1)
        check("(B) 1장 — 벽 안 숫자 확대 유지 (600·480·200·478·문 602)",
              all(k in t1 for k in ("600", "480", "200", "478", "문 602")))
        check("(B) 1장 — 실사용 내경 1,062 × 1,762 · 외경 1,300 × 2,000", "1,062" in t1 and "1,762" in t1 and "1,300" in t1 and "2,000" in t1)
        check("(B) 2장 — 핵심 확인 · 여쭙는 것 · 참고만 해 주세요 + 푸터가 2장에",
              all(k in t2 for k in ("핵심 확인", "사장님께 여쭙는 것", "참고만 해 주세요", "다르게 잡으실 부분은 말씀해 주세요")))
        check("(B) 2장 — 4페이지로 찢어진 참고 문단 없음", "참고만 해 주세요" not in t3 and "위 수량은" not in t3)
        check("(B) 3장 — 02 확정 치수 6카드 + 03 집계 3표 + 외부 알판 9T · 8장 + 푸터",
              all(k in t3 for k in ("02", "현장 확정 치수", "03", "참고용 집계", "벽 PB 95T 틀", "바닥 15T 합판 2겹", "외부 알판 9T", "8장",
                                    "다르게 잡으실 부분은 말씀해 주세요")))
        check("(B) 계산값 그대로 — 22장 / 7장 / 8장 · 외고 1,800", all(k in (t3 + t1) for k in ("22장", "7장", "8장")) and "1,800" in t1)
        check("(B) 각 장 머리말 1 / 3 · 2 / 3 · 3 / 3", "1 / 3" in t1 and "2 / 3" in t2 and "3 / 3" in t3)
        # 푸터 템플릿(페이지번호)이 각 장에 있음 = 페이지 분할 정상
        check("(B) iOS 바닥글 페이지번호 1·2·3 페이지", all(p["footer"] for p in bpages), [p["footer"][:1] for p in bpages])
    # (B) PDF 실측 — 평면도 벽 안 숫자 폰트(PT) 가독성 하한
    d = pymupdf.open(pdfB)
    spans = []
    for b in d[0].get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                spans.append((round(s["size"], 1), s["text"].strip()))
    wall = [sz for sz, tx in spans if tx in ("600", "480", "200", "478", "문 602") and sz >= 9.5]
    check("(B) PDF 실측 — 벽 안 숫자(600·480·200·478·문602) 10pt 내외 확대 유지 (≥20개)", len(wall) >= 20 and max(wall) >= 10.0,
          "n=%d max=%.1f" % (len(wall), max(wall) if wall else 0))

    # ---------- DOM: 인쇄 안전 박스 ----------
    for tag, r in (("B", rB), ("A", rA), ("C", rC)):
        for label, dom in r["dom"].items():
            check("(%s) [%s] 가로 넘침 0 (documentElement)" % (tag, label), dom["overflowX"] <= 1, dom["overflowX"])
            for p in dom["pages"]:
                ok = (p["sh"] <= p["ch"] + 1 and p["sw"] <= p["cw"] + 1 and p["h_mm"] <= 228.5 and p["nOver"] == 0)
                check("(%s) [%s] %d장 안전 박스 ≤228mm · 넘침 0 (h=%.1fmm · sh/ch=%d/%d · sw/cw=%d/%d · over=%d)" % (
                    tag, label, p["i"], p["h_mm"], p["sh"], p["ch"], p["sw"], p["cw"], p["nOver"]), ok,
                    p["kids"][-1] if p["kids"] else "")
                if tag == "B":
                    lim_px = p["h_mm"] * 96.0 / 25.4
                    check("(B) [%s] %d장 내용·푸터가 박스 안 (내용 끝 %.1fpx ≤ %.1fpx · 푸터 %.1fpx)" % (label, p["i"], p["maxKidBottom"], lim_px, p["footBottom"]),
                          p["maxKidBottom"] <= lim_px + 1 and p["footBottom"] <= lim_px + 1)
                    if p["i"] == 1:
                        check("(B) [%s] 1장 평면도 SVG 박스 ≤175mm (높이 %.1fmm)" % (label, p["svg"]["h_mm"]),
                              p["svg"]["h_mm"] <= 175.5, p["svg"])

    # ---------- PNG 3장 저장 ----------
    d = pymupdf.open(pdfB)
    for i in range(d.page_count):
        d[i].get_pixmap(dpi=110).save(os.path.join(args.shots, "ios-page%d.png" % (i + 1)))
    for i in range(d.page_count):
        t = d[i].get_text()
        check("(B) ios-page%d.png 저장" % (i + 1), os.path.exists(os.path.join(args.shots, "ios-page%d.png" % (i + 1))), len(t))
    dA = pymupdf.open(pdfA)
    for i in range(dA.page_count):
        dA[i].get_pixmap(dpi=110).save(os.path.join(args.shots, "a4-page%d.png" % (i + 1)))

    # 증빙 JSON
    ev = {"A": dict(repA), "B": dict(repB), "C": dict(repC),
          "domB": rB["dom"], "pass": len(PASS), "fail": len(FAIL)}
    try:
        for tag in ("A", "B", "C"):
            for p in ev[tag]["pages"]:
                p.pop("txt", None)
        with open(os.path.join(args.shots, "evidence-ios-fix.json"), "w", encoding="utf-8") as f:
            json.dump(ev, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("증빙 저장 실패:", e)

    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAIL 목록:")
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
