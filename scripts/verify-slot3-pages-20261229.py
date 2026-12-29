#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Slot 3 검증 — care-doc · offer-beta · index-beta · index(계약금 50%) · checkout-beta (2026-12-29).

검사 항목
---------
A) 정액 계약금 → 기본 트림 50% 문구 통일 (대표 승인 #4641 #1 · 2026-12-28 확정)
   · index.html · index-beta.html: '정액'·150만/200만/250만 0건 · 새 문구 1:1 동일
   · index.html FAQ(JSON-LD ↔ 화면 9문항 1:1 유지 · FAQ 에는 50%/정액 단정 없음)
B) checkout-beta.html — 계약금 = floor(기본 트림 / 2) (assets/beo-pay-math.js 정본)
   · 고정 금액 1,500,000/2,000,000/2,500,000 · '정액' 0건 · beo-pay-math.js · ps-pricing.js 로드
   · 슈퍼싱글 1,550,000 · 플러스 2,400,000 · 더블 3,750,000 (최소 규격)
   · 3D 연동(?from=3d): 선택 기본 트림의 50% — 2,000×2,000 슈퍼싱글 총액 3,600,000 → 계약금 1,800,000 · 잔금 1,800,000
     옵션 추가금 200,000 → 계약금 1,800,000 고정 · 잔금 2,000,000 (3D 가 넘긴 옛 고정 dep 는 무시)
C) offer-beta.html — 높이 정본 2,195
   · 기본(또는 h=2280 구 코드): 칩 '높이 2,195 mm' · 도면 링크 h=2195 · 3D 링크 h 생략
   · 특주 h=2,600: 칩 2,600 · 도면 h=2600 · 3D 링크 &h=2600
   · 월 라벨(mLabel)이 현재 월과 일치 · 가격 정본 그대로(2,000×2,000 슈퍼싱글 정가 3,600,000)
D) care-doc.html — 3D 링크가 표준 외고(2,195)에 &h= 를 붙이지 않음(특주 높이만 전달)
   · 모의 DB(고객A): h=2195 → simUrl &h= 없음 · bpUrl h=2195 · 화면 2,195 · '2,280' 0건
   · h=1750 → simUrl &h=1750 · 저층 조명 '원형 직부등 1구' · h=2280 → simUrl &h= 없음
   · 01·02·03 단계 각 2페이지 · 콘솔 오류 0 · 가로 넘침 0
   · 인쇄 미디어에서 A4 페이지 내용 넘침 0 · 이미지 저장(390) 2장 PNG · 4,000,000px/4,096px 상한 준수
   · html2canvas 없음 → PDF 안내 토스트
E) index-beta.html — 외부 CSS(스와이퍼·포토스와이퍼) 렌더 블로킹 해제 · 깨진 내부 링크/앵커 0
F) 5개 페이지 × 360×800 · 390×844 · 820×1180 · 1440×900 — 가로 넘침 0 · 콘솔/페이지 오류 0 · 터치 44px

사용:
    LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-slot3-pages-20261229.py --shots /workspace/deliverables/2026-12-29-night-slot3-pages/after
    ... --live --shots .../live
"""
import argparse, functools, http.server, json, os, re, socketserver, sys, threading
from urllib.parse import urlparse

LIB_CANDIDATES = ["/workspace/sysroot/usr/lib/x86_64-linux-gnu", "/workspace/.libs/usr/lib/x86_64-linux-gnu",
                  "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.pw-browsers") and not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = "/workspace/.pw-browsers"

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = "https://beosoundproof.com/"
PORT = int(os.environ.get("BEO_SLOT3_PORT", "8946"))
WIDTHS = [(360, 800), (390, 844), (820, 1180), (1440, 900)]
PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


# ── 모의 DB — 고객A(가명) · 예시 금액 ──────────────────────────────────────
SIM_SPEC = {"model": "ss", "w": 1500, "d": 1800, "ab": "beige", "sl": "maple", "sp": "back", "light": "cob", "lt": "4000",
            "win": "800x800", "wp": "right", "pr": "none", "door": "right", "hg": "right", "fl": "oak", "dw": 600}


def mock_quote(height_mm):
    memo = ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
            "[금액] 공급가액 2,818,182 / 부가세 281,818 / 합계 3,100,000 / 계약금 1,550,000\n"
            "[결제·증빙] 계좌입금\n[문] 정면 · 우경첩 · 우측 구석\n[문 폭 600]\n"
            "[창문] 벽면 시창 (800×800)\n[아트보드 3면] 연베이지\n[라인타공 1면] 005 메이플\n"
            "[바닥마감재] 멜로우 오크\n[조명] COB 매립등 2구\n[중앙등] 주백색 4000K\n"
            "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False))
    return {
        "id": "QA-01", "customer_name": "고객A", "customer_phone": "010-0000-0000",
        "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1500, "depth_mm": 1800, "height_mm": height_mm,
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted", "created_at": "2026-12-29T05:10:00+00:00",
        "updated_at": "2026-12-29T09:15:00+00:00", "memo": memo, "photos": [],
    }


def attach_errors(pg):
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:200]) if (m.type == "error" and "GL Driver" not in m.text) else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)[:200]))
    return errs


def make_route(quote_holder, rec):
    def handler(route, request):
        u = request.url
        if u.startswith("http://127.0.0.1") or u.startswith("https://beosoundproof.com"):
            route.continue_()
            return
        if "supabase.co" in u:
            rec["supabase"].append(urlparse(u).path.rsplit("/", 1)[-1])
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"ok": True, "quotes": [mock_quote(quote_holder["h"])]}, ensure_ascii=False))
            return
        rec["blocked"].append(u[:100])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


TOUCH_JS = r"""() => {
  const out = [];
  const sel = 'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=tab],[onclick]';
  for (const el of document.querySelectorAll(sel)) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) continue;
    if (el.closest('[hidden]')) continue;
    if (el.classList.contains('skip')) continue;
    if (el.matches('input[type=checkbox],input[type=radio]') && el.closest('label')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    let pseudo44 = false;
    for (const pe of ['::before', '::after']) {
      const ps = getComputedStyle(el, pe);
      if (ps.content && ps.content !== 'none' && ps.position === 'absolute') {
        const ph = parseFloat(ps.height), pw = parseFloat(ps.width);
        if ((isFinite(ph) && ph >= 43.5) || (isFinite(pw) && pw >= 43.5)) pseudo44 = true;
      }
    }
    if (pseudo44) continue;
    if (r.height < 43.5 || r.width < 43.5) {
      out.push({tag: el.tagName, id: el.id || '', cls: String(el.className || '').slice(0, 40),
                txt: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 28),
                w: Math.round(r.width), h: Math.round(r.height)});
    }
  }
  const seen = new Set(); const res = [];
  for (const o of out) { const k = o.tag + '|' + o.txt + '|' + o.w + 'x' + o.h; if (!seen.has(k)) { seen.add(k); res.push(o); } }
  return res;
}"""

OV_JS = r"""() => ({ ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })"""


def new_ctx(browser, w, h, dsf=1, init_js=None, route_handler=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dsf,
                              timezone_id="Asia/Seoul", locale="ko-KR", accept_downloads=True)
    if init_js:
        ctx.add_init_script(init_js)
    pg = ctx.new_page()
    if route_handler:
        pg.route("**/*", route_handler)
    return ctx, pg


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return (0, 0)
    w = int.from_bytes(head[16:20], "big"); h = int.from_bytes(head[20:24], "big")
    return (w, h)


# ── A) 정적 문구 검사 ─────────────────────────────────────────────────────
def static_checks():
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    ib = open(os.path.join(ROOT, "index-beta.html"), encoding="utf-8").read()
    co = open(os.path.join(ROOT, "checkout-beta.html"), encoding="utf-8").read()
    new_phrase = "기본 트림 가격의 50%를 계약금으로 하고, 옵션 추가금은 총액과 잔금에 합산해 납품 후 정산합니다."
    for name, s in (("index.html", idx), ("index-beta.html", ib)):
        check(f"A1 {name} — '정액' 0건", "정액" not in s, f"{s.count('정액')}건")
        check(f"A2 {name} — 150만/200만/250만 0건", not any(x in s for x in ("150만", "200만", "250만")), "")
        m = re.search(r'<div class="lineup-pay[^"]*">\s*<b>결제 안내</b>\s*<p>(.*?)</p>', s, re.S)
        txt = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        check(f"A3 {name} — 계약금 50% 안내 문구", new_phrase in txt and "부가세 포함" in txt, txt[:80])
        if name == "index.html":
            check("A4 index.html FAQ — 50%/정액 단정 없음(대표 결정 대기 보호)", ("50%" not in s[s.find('"@type": "FAQPage"'):s.find('"@type": "FAQPage"') + 9000]) and "정액" not in s, "")
    m1 = re.search(r'<div class="lineup-pay[^"]*">(.*?)</div>', idx, re.S)
    m2 = re.search(r'<div class="lineup-pay[^"]*">(.*?)</div>', ib, re.S)
    check("A5 index.html ↔ index-beta.html 결제 안내 문구 1:1", bool(m1 and m2) and re.sub(r"\s+", " ", m1.group(1)).strip() == re.sub(r"\s+", " ", m2.group(1)).strip(), "")
    # checkout-beta
    check("B1 checkout-beta — 고정 금액 1.5/2.0/2.5백만 0건",
          not any(x in co for x in ("1500000", "2000000", "2500000", "1,500,000", "2,000,000", "2,500,000", "150만", "200만", "250만", "정액")),
          "")
    check("B2 checkout-beta — 50% 정본 금액 표기", all(x in co for x in ("1,550,000", "2,400,000", "3,750,000")), "")
    check("B3 checkout-beta — beo-pay-math.js · ps-pricing.js 로드", 'assets/beo-pay-math.js' in co and 'assets/ps-pricing.js' in co, "")
    check("B4 checkout-beta — BEO_PAY.depositOf(base) 정본 사용", "BEO_PAY.depositOf" in co and "depositFrom3d" in co, "")
    # index-beta 비차단 CSS
    check("E1 index-beta — 외부 CSS 렌더 블로킹 제거(preload as=style 2 + noscript)",
          'rel="preload" as="style" href="https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.css"' in ib
          and 'rel="preload" as="style" href="https://cdn.jsdelivr.net/npm/photoswipe@5.4.4/dist/photoswipe.css"' in ib
          and "<noscript><link rel=\"stylesheet\" href=\"https://cdn.jsdelivr.net/npm/swiper@11/" in ib, "")
    head = re.sub(r"<noscript>.*?</noscript>", "", ib[:ib.find("</head>")], flags=re.S)
    check("E2 index-beta — head 에 렌더 블로킹 외부 <link rel=stylesheet> 0건",
          not re.search(r'<link[^>]+rel="stylesheet"[^>]+href="https://', head), "")
    # 깨진 내부 앵커·로컬 링크 0건
    for name in ("care-doc.html", "offer-beta.html", "index-beta.html", "index.html", "checkout-beta.html"):
        s = open(os.path.join(ROOT, name), encoding="utf-8").read()
        ids = set(re.findall(r'\bid="([^"]+)"', s)) | set(re.findall(r'\bname="([^"]+)"', s))
        anchors = [a for a in re.findall(r'href="(#[^"]*)"', s) if a != "#"]
        miss_a = sorted(set(a for a in anchors if a[1:] not in ids))
        links = re.findall(r'(?:href|src)="([^"#][^"]*)"', s)
        bad = []
        for l in links:
            if l.startswith(("http:", "https:", "tel:", "mailto:", "data:", "javascript:", "//")) or "'" in l or "+" in l:
                continue
            p = l.split("?")[0].split("#")[0].lstrip("/")
            if p and not os.path.exists(os.path.join(ROOT, p)):
                bad.append(l)
        check(f"E3 {name} — 깨진 내부 앵커 0 · 누락 로컬 링크 0", not miss_a and not bad, f"anchors={miss_a[:3]} links={sorted(set(bad))[:3]}")


# ── B) offer-beta ─────────────────────────────────────────────────────────
def offer_probe(browser, base, shots, tag):
    month = "12월"  # 2026-12 Asia/Seoul
    cases = [("default", "?w=2000&d=2000&grade=value", "2,195", "h=2195", False, "3,500,000원"),
             ("h2280", "?w=2000&d=2000&grade=value&h=2280", "2,195", "h=2195", False, "3,500,000원"),
             ("h2600", "?w=2000&d=2000&grade=value&h=2600", "2,600", "h=2600", True, None)]
    for key, qs, want_h, bp_h, c3d_h, want_final in cases:
        ctx, pg = new_ctx(browser, 1440, 900, 1, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
        errs = attach_errors(pg)
        pg.goto(base + "offer-beta.html" + qs, wait_until="load"); pg.wait_for_timeout(700)
        d = pg.evaluate("""() => ({
            chips: document.getElementById('chips').innerText.replace(/\\s+/g,' '),
            bp: document.getElementById('planBp').getAttribute('href'),
            c3d: document.getElementById('v3dOpen').getAttribute('href'),
            mLabel: document.getElementById('mLabel').textContent,
            final: document.getElementById('pFinal').textContent,
            ov: document.documentElement.scrollWidth - document.documentElement.clientWidth
        })""")
        check(f"C1 offer {key} — 칩 높이 {want_h} mm", want_h + " mm" in d["chips"], d["chips"][:90])
        check(f"C2 offer {key} — 도면 링크 {bp_h}", bp_h in (d["bp"] or "") and "h=2280" not in (d["bp"] or ""), d["bp"])
        check(f"C3 offer {key} — 3D 링크 h {'특주 전달' if c3d_h else '생략'}", (("&h=" in d["c3d"]) == c3d_h) and (not c3d_h or "&h=2600" in d["c3d"]), d["c3d"])
        check(f"C4 offer {key} — 월 라벨 현재 월 일치 · 넘침 0 · 오류 0", d["mLabel"] == month and d["ov"] == 0 and not errs, f"{d['mLabel']} ov={d['ov']} errs={errs[:1]}")
        if want_final:
            check(f"C5 offer {key} — 정가 정본 유지(2,000×2,000 슈퍼싱글 → 최종 {want_final})", d["final"] == want_final, d["final"])
        if shots and key == "default":
            pg.screenshot(path=os.path.join(shots, f"offer-beta_{tag}_1440.png"))
        ctx.close()
    # 4 뷰포트
    for (w, h) in WIDTHS:
        ctx, pg = new_ctx(browser, w, h, 1, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
        errs = attach_errors(pg)
        pg.goto(base + "offer-beta.html?w=2000&d=2000&grade=value", wait_until="load"); pg.wait_for_timeout(700)
        ov = pg.evaluate(OV_JS)["ov"]
        touch = pg.evaluate(TOUCH_JS)
        check(f"C6 offer {w}px — 가로 넘침 0 · 오류 0 · 터치 44px", ov == 0 and not errs and not touch, f"ov={ov} touch={touch[:2]} errs={errs[:1]}")
        if shots:
            pg.screenshot(path=os.path.join(shots, f"offer-beta_{tag}_{w}.png"), full_page=(w < 500))
        ctx.close()


# ── C) checkout-beta ──────────────────────────────────────────────────────
def checkout_probe(browser, base, shots, tag):
    rh = make_route({"h": 2195}, {"supabase": [], "blocked": []})
    ctx, pg = new_ctx(browser, 1280, 900, 1, route_handler=rh)
    errs = attach_errors(pg)
    pg.goto(base + "checkout-beta.html", wait_until="load"); pg.wait_for_timeout(600)
    u = pg.evaluate("""() => ({ dep: window.BEO_PAY && window.BEO_PAY.depositOf ? [BEO_PAY.depositOf(3100000), BEO_PAY.depositOf(4800000), BEO_PAY.depositOf(7500000)] : null,
                              mWon: document.getElementById('mWon').innerText, pPay: document.getElementById('pPay').innerText })""")
    check("B5 checkout-beta — BEO_PAY.depositOf(310/480/750만) = 155/240/375만", u["dep"] == [1550000, 2400000, 3750000], str(u["dep"]))
    check("B6 checkout-beta 기본 — 계약금 1,550,000원 표시", u["mWon"] == "1,550,000원" and "1,550,000원" in u["pPay"], u["mWon"] + " / " + u["pPay"])
    for v, want in (("ssp", "2,400,000원"), ("db", "3,750,000원")):
        pg.evaluate("(v) => { const r = document.querySelector('input[name=sku][value='+v+']'); r.checked = true; r.dispatchEvent(new Event('change', {bubbles:true})); }", v)
        pg.wait_for_timeout(200)
        got = pg.evaluate("() => ({ m: document.getElementById('mWon').innerText, pay: document.getElementById('pPay').innerText })")
        check(f"B7 checkout-beta {v} 선택 — 계약금 {want}", got["m"] == want and want in got["pay"], got["m"])
    check("B8 checkout-beta 기본 — 콘솔/JS 오류 0", not errs, str(errs[:2]))
    if shots:
        pg.evaluate("() => { const r = document.querySelector('input[name=sku][value=ss]'); r.checked = true; r.dispatchEvent(new Event('change', {bubbles:true})); }")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(shots, f"checkout-beta_{tag}_1280.png"), full_page=True)
    ctx.close()

    flows = [("3d_ss_2000", "?from=3d&tier=ss&w=2000&d=2000&h=2280&total=3600000&dep=1500000", "1,800,000원", "1,800,000원"),
             ("3d_ss_option", "?from=3d&tier=ss&w=2000&d=2000&h=2280&total=3800000&dep=1500000", "1,800,000원", "2,000,000원"),
             ("3d_ssp_3000", "?from=3d&tier=ssp&w=3000&d=3000&h=2280&total=7541000&dep=2000000", "3,770,500원", "3,770,500원")]
    for key, qs, want_dep, want_bal in flows:
        ctx, pg = new_ctx(browser, 1280, 900, 1, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
        errs = attach_errors(pg)
        pg.goto(base + "checkout-beta.html" + qs, wait_until="load"); pg.wait_for_timeout(600)
        d = pg.evaluate("""() => ({ dep: document.getElementById('p3dDep').textContent, bal: document.getElementById('p3dBal').textContent,
                                     total: document.getElementById('p3dTotal').textContent, m: document.getElementById('mWon').innerText, spc: document.getElementById('p3dSpc') ? '' : '' })""")
        check(f"B9 checkout-beta {key} — 3D 계약금 = 기본 트림 50% ({want_dep}) · 잔금 {want_bal}",
              d["dep"] == want_dep and d["bal"] == want_bal and d["m"] == want_dep and not errs, f"{d}")
        ctx.close()

    for (w, h) in WIDTHS:
        ctx, pg = new_ctx(browser, w, h, 1, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
        errs = attach_errors(pg)
        pg.goto(base + "checkout-beta.html", wait_until="load"); pg.wait_for_timeout(600)
        ov = pg.evaluate(OV_JS)["ov"]
        touch = pg.evaluate(TOUCH_JS)
        check(f"B10 checkout-beta {w}px — 넘침 0 · 오류 0 · 터치 44px", ov == 0 and not errs and not touch, f"ov={ov} touch={touch[:2]} errs={errs[:1]}")
        ctx.close()


# ── D) care-doc (모의 DB) ─────────────────────────────────────────────────
def caredoc_probe(browser, base, shots, tag):
    init = "try{localStorage.setItem('beo_relocation_admin_key','k');}catch(e){}"
    for hval, want_param, want_txt in ((2195, "", "2,195"), (2280, "", None), (1750, "&h=1750", "1,750")):
        holder = {"h": hval}
        ctx, pg = new_ctx(browser, 1440, 900, 1, init_js=init, route_handler=make_route(holder, {"supabase": [], "blocked": []}))
        errs = attach_errors(pg)
        pg.goto(base + "care-doc.html?id=QA-01&stage=2", wait_until="load"); pg.wait_for_timeout(1100)
        d = pg.evaluate("""() => ({
            links: [...document.querySelectorAll('.linkbox a.u')].map(a => a.getAttribute('href')),
            txt: document.body.innerText,
            ov: document.documentElement.scrollWidth - document.documentElement.clientWidth
        })""")
        sim = next((l for l in d["links"] if "configurator.html" in l), "")
        bp = next((l for l in d["links"] if "blueprint.html" in l), "")
        p_ok = (("&h=" in sim) == bool(want_param)) and (not want_param or want_param in sim)
        check(f"D1 care-doc h={hval} — 3D 링크 &h= {'특주 ' + want_param if want_param else '생략'}", p_ok, sim[-120:])
        check(f"D2 care-doc h={hval} — 도면 링크 h={'2195' if hval == 2280 else hval} · 넘침 0 · 오류 0",
              f"h={'2195' if hval == 2280 else hval}" in bp and d["ov"] == 0 and not errs, bp[:120])
        if want_txt or hval == 2280:
            pg.goto(base + "care-doc.html?id=QA-01&stage=1", wait_until="load"); pg.wait_for_timeout(900)
            t1 = pg.evaluate("() => document.body.innerText")
            if want_txt:
                check(f"D3 care-doc h={hval} — 01 문서 화면 {want_txt} ㎜ · '2,280' 0건", want_txt in t1 and "2,280" not in t1, "")
            else:
                check("D3 care-doc h=2280(구 코드) — 01 문서 화면 2,195 ㎜ 로 정규화", "2,195" in t1 and "2,280" not in t1, "")
            if hval == 1750:
                check("D4 care-doc 저층 h=1750 — 조명 원형 직부등 1구", "원형 직부등 1구" in t1, "")
        if hval == 2195 and shots:
            pg.screenshot(path=os.path.join(shots, f"care-doc_stage2_{tag}_1440.png"), full_page=True)
        ctx.close()

    # 단계 1·2·3 × 4 뷰포트 + 인쇄
    for stage in (1, 2, 3):
        for (w, h) in WIDTHS:
            ctx, pg = new_ctx(browser, w, h, 1, init_js=init, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
            errs = attach_errors(pg)
            pg.goto(base + f"care-doc.html?id=QA-01&stage={stage}", wait_until="load"); pg.wait_for_timeout(1000)
            d = pg.evaluate("""() => ({ n: document.querySelectorAll('.page').length,
                                         ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
            touch = pg.evaluate(TOUCH_JS)
            check(f"D5 care-doc stage{stage} {w}px — 2페이지 · 넘침 0 · 오류 0 · 터치 44px",
                  d["n"] == 2 and d["ov"] == 0 and not errs and not touch, f"pages={d['n']} ov={d['ov']} touch={touch[:2]} errs={errs[:1]}")
            if shots and stage == 2 and w == 390:
                pg.screenshot(path=os.path.join(shots, f"care-doc_stage2_{tag}_390.png"), full_page=True)
            ctx.close()

    # 인쇄(A4) 내용 넘침 0
    for stage in (1, 2, 3):
        ctx, pg = new_ctx(browser, 1440, 900, 1, init_js=init, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
        pg.goto(base + f"care-doc.html?id=QA-01&stage={stage}", wait_until="load"); pg.wait_for_timeout(900)
        pg.emulate_media(media="print")
        pg.wait_for_timeout(250)
        over = pg.evaluate("""() => [...document.querySelectorAll('.page')].map(p => ({sh: p.scrollHeight, ch: p.clientHeight, w: Math.round(p.getBoundingClientRect().width)}))""")
        check(f"D6 care-doc stage{stage} 인쇄(A4) 페이지 내용 넘침 0", all(x["sh"] <= x["ch"] + 1 and x["w"] <= 795 for x in over), str(over))
        ctx.close()

    # 이미지 저장 — 390 에서 2장 PNG · 픽셀 상한
    ctx, pg = new_ctx(browser, 390, 844, 2, init_js=init, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
    errs = attach_errors(pg)
    pg.goto(base + "care-doc.html?id=QA-01&stage=2", wait_until="load"); pg.wait_for_timeout(1200)
    got = []
    pg.on("download", lambda dl: got.append(dl.path()))
    pg.click("#btn-png")
    for _ in range(60):
        pg.wait_for_timeout(500)
        if len(got) >= 2:
            break
    pg.wait_for_timeout(800)
    sizes = [png_size(p) for p in got]
    ok = len(got) == 2 and all(w > 0 and h > 0 and w <= 4096 and h <= 4096 and w * h <= 4000000 for (w, h) in sizes)
    check("D7 care-doc 이미지 저장(390) — 2장 PNG · 400만px/4,096px 상한", ok and not errs, f"files={len(got)} sizes={sizes} errs={errs[:1]}")
    # html2canvas 없음 → PDF 안내
    pg.evaluate("() => { try { window.html2canvas = undefined; } catch(e){} }")
    pg.click("#btn-png"); pg.wait_for_timeout(400)
    toast = pg.evaluate("() => document.getElementById('toast').textContent")
    check("D8 care-doc html2canvas 없음 — PDF 저장 안내 토스트", "PDF" in toast, toast)
    ctx.close()


# ── E) index-beta / index.html ────────────────────────────────────────────
def index_probe(browser, base, shots, tag):
    for page_name, prefix in (("index-beta.html", "E4"), ("index.html", "A6")):
        for (w, h) in WIDTHS:
            rec = {"supabase": [], "blocked": []}
            ctx, pg = new_ctx(browser, w, h, 1, route_handler=make_route({"h": 2195}, rec))
            errs = attach_errors(pg)
            pg.goto(base + page_name, wait_until="load"); pg.wait_for_timeout(1600)
            ov = pg.evaluate(OV_JS)["ov"]
            touch = pg.evaluate(TOUCH_JS)
            check(f"{prefix} {page_name} {w}px — 넘침 0 · 콘솔/JS 오류 0 · 터치 44px", ov == 0 and not errs and not touch,
                  f"ov={ov} touch={touch[:2]} errs={errs[:2]}")
            if shots and w in (390, 1440):
                pg.evaluate("() => { const el = document.querySelector('#lineup'); if (el) el.scrollIntoView(); }")
                pg.wait_for_timeout(500)
                pg.screenshot(path=os.path.join(shots, f"{page_name.replace('.html','')}_{tag}_{w}.png"))
            ctx.close()

    # index.html FAQ JSON-LD ↔ 화면 1:1 (Track 8 회귀 방지)
    ctx, pg = new_ctx(browser, 1280, 900, 1, route_handler=make_route({"h": 2195}, {"supabase": [], "blocked": []}))
    pg.goto(base + "index.html", wait_until="load"); pg.wait_for_timeout(1300)
    d = pg.evaluate("""() => {
      const out = {ld: [], vis: [], err: ''};
      for (const b of document.querySelectorAll('script[type="application/ld+json"]')) {
        try { const j = JSON.parse(b.textContent); for (const n of (j['@graph'] || [j])) if (n['@type'] === 'FAQPage') for (const q of (n.mainEntity || [])) out.ld.push({q: q.name || '', a: (q.acceptedAnswer && q.acceptedAnswer.text) || ''}); } catch (e) { out.err = String(e); }
      }
      out.vis = [...document.querySelectorAll('#faq .faq-item')].map(x => ({q: (x.querySelector('summary') || {}).textContent || '', a: (x.querySelector('.a') || {}).textContent || ''}));
      return out;
    }""")
    norm = lambda s: re.sub(r"\s+", " ", s or "").strip()
    same = [norm(x["q"]) for x in d["ld"]] == [norm(x["q"]) for x in d["vis"]] and [norm(x["a"]) for x in d["ld"]] == [norm(x["a"]) for x in d["vis"]]
    check("A7 index.html FAQ JSON-LD ↔ 화면 9문항 1:1 유지", len(d["ld"]) == 9 and same and not d["err"], f"ld={len(d['ld'])} vis={len(d['vis'])}")
    blob = " ".join(x["a"] for x in d["ld"])
    check("A8 index.html FAQ 답변에 50%/정액 단정 없음", "정액" not in blob and "50%" not in blob, "")
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--shots", default="")
    ap.add_argument("--root", default="", help="비교용 다른 작업 트리 경로(예: origin/main 워크트리)")
    args = ap.parse_args()
    global ROOT
    if args.root:
        ROOT = os.path.abspath(args.root)
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
    tag = "live" if args.live else "local"
    srv = None
    if args.live:
        base = LIVE
    else:
        srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{PORT}/"
    print(f"=== Slot3 검증 [{tag}] base={base} ===")
    if not args.live:
        static_checks()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        offer_probe(browser, base, args.shots, tag)
        checkout_probe(browser, base, args.shots, tag)
        caredoc_probe(browser, base, args.shots, tag)
        index_probe(browser, base, args.shots, tag)
        browser.close()
    if srv:
        srv.shutdown()
    print("\n" + "=" * 60)
    print(f"[{tag}] PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록:")
        for f in FAIL:
            print(" -", f)
    if args.shots:
        with open(os.path.join(args.shots, f"verify-summary-{tag}.json"), "w", encoding="utf-8") as fp:
            json.dump({"tag": tag, "pass": len(PASS), "fail": len(FAIL), "failed": FAIL, "passed": PASS}, fp, ensure_ascii=False, indent=2)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
