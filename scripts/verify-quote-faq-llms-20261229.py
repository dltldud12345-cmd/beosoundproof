#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Slot 2 검증 — quote.html FAQ '돈' 질문 3문 + FAQPage JSON-LD 1:1 · 계약금 50% 통일 · llms 2026-12-29 동기화 (2026-12-29).

검사 항목
---------
A) 정적 — 수정 4파일(`quote.html` · `quote-beta.html` · `llms.txt` · `llms-full.txt`)
   A1  quote.html FAQPage JSON-LD 파싱 · 7문항
   A2  quote.html 화면 details.qa 7문항 ↔ JSON-LD 질문·답변 1:1(순서·문구)
   A3  '돈' 질문 3문 존재 — 결제는 어떻게 하나요? / 주문 후 취소·환불은 어떻게 되나요? / 납품 후 하자보수는 어떻게 되나요?
   A4  결제 답변 — 계약금 = 옵션 추가금 더하기 전 부스 기본 정가 50% · 옵션 추가금은 총액·잔금 합산 · '정액' 없음
   A5  JSON-LD 금액(원)·금지어 0 (#4641 #5 / check-seo-jsonld 와 같은 기준)
   A6  수정 4파일 '정액' · '150만' · '200만' · '250만' 잔존 0건 (12-28 확정: 기본 트림 50% · 정액 폐지)
   A7  quote.html · quote-beta.html 결제 안내문(sec-pay) — 50% · 부스 기본 정가 · 옵션 추가금 포함
   A8  quote-beta.html FAQPage JSON-LD = quote.html FAQPage 와 동일 7문 (같은 @id quote.html#faq)
   A9  llms.txt · llms-full.txt — 최종 갱신 2026-12-29 · 2,195 · RG-LT3203 · 01/02/03 트림 · 문 폭 600/700/800 ·
       1,850 저층 · 계약금 50% 기본 정가 · '금액은 공개 페이지에 숫자로 표기하지 않으며' 0
B) beo-pay-math 정본 (브라우저 BEO_PAY)
   B1  depositOf — 3,100,000→1,550,000 / 3,600,000→1,800,000 / 4,800,000→2,400,000 / 7,500,000→3,750,000
   B2  calc(3,200,000, 옵션 240,000, 0) → 계약금 1,600,000 고정 · 잔금 1,840,000 (옵션 추가금은 잔금에만)
C) Playwright quote.html — 390×844 · 820×1180 · 1440×900
   C1  콘솔 에러 0 · 페이지 에러 0 · 가로 넘침 0
   C2  화면 FAQ 7문 · FAQPage JSON-LD 7문 · 질문·답변 1:1
   C3  새 '돈' FAQ 3문 펼침(open) 시 답변 표시 height > 0
   C4  견적 URL 파라미터 스모크 — ?grade=ss&w=1500&d=1800 → 3,100,000원 (bp · bp2 · qbar · xsum 동일)
   C5  sim=1 3D 인수 스모크 — ssp 2000×2000 + 시창 800×800 → 5,080,000원 /
       03 시그니처(ss 1500×1800) → 3,220,000원 / 저층 h=1750 → 원형 직부등 1구 · 3,100,000원
D) --live: https://beosoundproof.com 라이브에서 C 검증 동일 수행

사용
----
    python3 scripts/verify-quote-faq-llms-20261229.py --shots /workspace/deliverables/2026-12-29-night-slot2-quote-llms/local
    python3 scripts/verify-quote-faq-llms-20261229.py --live --shots /workspace/deliverables/2026-12-29-night-slot2-quote-llms/live
"""
import argparse
import functools
import html
import http.server
import json
import os
import re
import socketserver
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = "https://beosoundproof.com/"
PORT = int(os.environ.get("BEO_SLOT2_PORT", "8963"))
WIDTHS = [(390, 844), (820, 1180), (1440, 900)]
FILES = ["quote.html", "quote-beta.html", "llms.txt", "llms-full.txt"]
PASS, FAIL = [], []
WON_RE = re.compile(r"\d[\d,]{2,}\s*원")
BANNED = ["A/S", "환기", "무상", "120mm", "110mm", "9T", "45T", "스펀지", "보강", "11년", "-".join(("010", "5706", "5906"))]
MONEY_QS = ["결제는 어떻게 하나요?", "주문 후 취소·환불은 어떻게 되나요?", "납품 후 하자보수는 어떻게 되나요?"]
OLD_PHRASES = ["정액", "150만", "200만", "250만"]


def _setup_libs():
    for _lib in ("/workspace/tmp/lib/usr/lib/x86_64-linux-gnu",
                 "/workspace/sysroot/usr/lib/x86_64-linux-gnu",
                 "/workspace/.libs/usr/lib/x86_64-linux-gnu"):
        if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
            os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


# ── A) 정적 검사 ────────────────────────────────────────────────────────
def faq_from_html(src):
    blocks = re.findall(r'<script\b[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', src, re.S | re.I)
    ld = None
    for b in blocks:
        j = json.loads(b)
        for n in j.get("@graph", [j]):
            if n.get("@type") == "FAQPage":
                ld = n
    m = re.search(r'<section class="qfaq" id="faq".*?</section>', src, re.S)
    vis = []
    if m:
        for q, a in re.findall(r'<details class="qa">\s*<summary>(.*?)</summary>\s*<div class="qa-a"><p>(.*?)</p></div>',
                               m.group(0), re.S):
            vis.append((norm(strip_tags(q)), norm(strip_tags(a))))
    return ld, vis


def static_checks():
    print("=== A) 정적 검사 ===")
    src_q = read("quote.html")
    src_b = read("quote-beta.html")
    ld, vis = faq_from_html(src_q)
    check("A1 quote.html FAQPage JSON-LD 파싱 · 7문항", ld is not None and len(ld.get("mainEntity", [])) == 7,
          f"n={len(ld.get('mainEntity', [])) if ld else 'none'}")
    ldq = [(norm(x["name"]), norm(x["acceptedAnswer"]["text"])) for x in (ld or {}).get("mainEntity", [])]
    check("A2 quote.html 화면 FAQ 7문항", len(vis) == 7, f"vis={len(vis)}")
    check("A2-1 질문 1:1 순서 일치", [x[0] for x in ldq] == [x[0] for x in vis],
          json.dumps([x[0] for x in vis][-3:], ensure_ascii=False))
    check("A2-2 답변 1:1 문구 일치", [x[1] for x in ldq] == [x[1] for x in vis],
          "" if [x[1] for x in ldq] == [x[1] for x in vis] else "답변 텍스트 불일치")
    qs = [x[0] for x in ldq]
    check("A3 '돈' 질문 3문 존재", all(q in qs for q in MONEY_QS), json.dumps(qs[-3:], ensure_ascii=False))
    pay = ldq[4][1] if len(ldq) > 4 else ""
    pay_ok = all(k in pay for k in ["계약금", "50%", "기본 정가", "옵션 추가금", "총액", "잔금", "납품"])
    check("A4 결제 답변 — 기본 정가 50% · 옵션 추가금 총액·잔금 합산", pay_ok and "정액" not in pay,
          f"len={len(pay)}")
    ld_text = json.dumps(ld, ensure_ascii=False) if ld else ""
    check("A5 JSON-LD 금액(원)·금지어 0", not WON_RE.search(ld_text) and not any(b in ld_text for b in BANNED),
          f"won={bool(WON_RE.search(ld_text))}")
    for fn in FILES:
        s = read(fn)
        found = {p: s.count(p) for p in OLD_PHRASES if p in s}
        check(f"A6 {fn} 정액·정액금액 잔존 0건", not found, json.dumps(found, ensure_ascii=False) if found else "0건")
    for fn, s in (("quote.html", src_q), ("quote-beta.html", src_b)):
        m = re.search(r'<section class="card" id="sec-pay".*?</section>', s, re.S)
        pay_sec = strip_tags(m.group(0)) if m else ""
        ok = ("50%" in pay_sec) and ("부스 기본 정가" in pay_sec) and ("옵션 추가금" in pay_sec) and ("계약금" in pay_sec)
        check(f"A7 {fn} 결제 안내문 50% · 부스 기본 정가 · 옵션 추가금", ok, pay_sec[-120:])
    ldb, _ = faq_from_html(src_b)
    ldqb = [(norm(x["name"]), norm(x["acceptedAnswer"]["text"])) for x in (ldb or {}).get("mainEntity", [])]
    check("A8 quote-beta FAQPage JSON-LD = quote.html 7문 동일", ldqb == ldq and len(ldqb) == 7,
          f"beta={len(ldqb)}")
    for fn in ("llms.txt", "llms-full.txt"):
        s = read(fn)
        check(f"A9 {fn} 최종 갱신 2026-12-29", "최종 갱신: 2026-12-29" in s, "")
        must = ["2,195", "RG-LT3203", "01 스탠다드", "02 투톤", "03 시그니처", "600 / 700 / 800", "1,850",
                "50%", "기본 정가", "옵션 추가금"]
        missing = [k for k in must if k not in s]
        check(f"A9-1 {fn} 12-29 핵심 사실 반영", not missing, ("누락: " + ", ".join(missing)) if missing else "all")
        check(f"A9-2 {fn} '금액은 공개 페이지에 숫자로 표기하지 않으며' 0건",
              "금액은 공개 페이지에 숫자로 표기하지 않으며" not in s, "")


# ── B) beo-pay-math 정본 ────────────────────────────────────────────────
PAY_JS = r"""() => {
  const P = window.BEO_PAY;
  if (!P) return {err: 'BEO_PAY 없음'};
  return {
    v: P.VERSION,
    d1: P.depositOf(3100000), d2: P.depositOf(3600000), d3: P.depositOf(4800000), d4: P.depositOf(7500000),
    c: P.calc(3200000, 240000, 0)
  };
}"""


def beo_pay_checks(browser, base):
    print("=== B) beo-pay-math 정본 ===")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.goto(base + "options.html", wait_until="load")
    pg.wait_for_timeout(500)
    r = pg.evaluate(PAY_JS)
    ctx.close()
    if r.get("err"):
        check("B0 BEO_PAY 로드", False, r["err"])
        return
    want = {"d1": 1550000, "d2": 1800000, "d3": 2400000, "d4": 3750000}
    got = {k: r[k] for k in want}
    check("B1 depositOf = floor(base/2) — 310만/360만/480만/750만 → 155만/180만/240만/375만", got == want,
          json.dumps(got, ensure_ascii=False))
    c = r["c"]
    check("B2 calc(3,200,000 + 옵션 240,000) → 계약금 1,600,000 고정 · 잔금 1,840,000",
          c.get("deposit") == 1600000 and c.get("balance") == 1840000 and c.get("total") == 3440000,
          json.dumps(c, ensure_ascii=False))


# ── C) Playwright — quote.html ──────────────────────────────────────────
DOM_JS = r"""() => {
  const out = {ld: [], vis: [], jsonErr: ''};
  for (const b of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      const j = JSON.parse(b.textContent);
      for (const n of (j['@graph'] || [j])) {
        if (n['@type'] === 'FAQPage') {
          for (const q of (n.mainEntity || [])) out.ld.push({q: q.name || '', a: (q.acceptedAnswer && q.acceptedAnswer.text) || ''});
        }
      }
    } catch (e) { out.jsonErr = String(e); }
  }
  out.vis = [...document.querySelectorAll('#faq details.qa')].map(d => ({
    q: (d.querySelector('summary') || {}).textContent || '',
    a: (d.querySelector('.qa-a') || {}).textContent || ''
  }));
  out.ov = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  out.faqTitle = ((document.querySelector('#qfaq-title') || {}).textContent || '').trim();
  return out;
}"""


def attach_errors(pg):
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
    return errs


def wait_idle(pg, ms=1200):
    try:
        pg.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    pg.wait_for_timeout(ms)


def check_quote(browser, base, shots_dir, tag):
    print(f"=== C) Playwright quote.html [{tag}] ===")
    for (w, h) in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1 if w >= 1440 else 2)
        pg = ctx.new_page()
        errs = attach_errors(pg)
        pg.goto(base + "quote.html", wait_until="load")
        wait_idle(pg, 1200)
        d = pg.evaluate(DOM_JS)
        ldq = [(norm(x["q"]), norm(x["a"])) for x in d["ld"]]
        vis = [(norm(x["q"]), norm(x["a"])) for x in d["vis"]]
        check(f"C1 quote {w}px JSON-LD 파싱 · FAQPage 7문", not d["jsonErr"] and len(ldq) == 7,
              d["jsonErr"] or f"ld={len(ldq)}")
        check(f"C2 quote {w}px 화면 FAQ 7문 · 1:1 일치", len(vis) == 7 and vis == ldq,
              f"vis={len(vis)} q={[x[0] for x in ldq] == [x[0] for x in vis]} a={[x[1] for x in ldq] == [x[1] for x in vis]}")
        check(f"C3 quote {w}px 콘솔·페이지 에러 0 · 가로 넘침 0", not errs and d["ov"] == 0,
              f"ov={d['ov']} errs={errs[:2]}")
        # 새 3문 펼침 답변 height > 0
        hs = pg.evaluate("""() => {
          const list = [...document.querySelectorAll('#faq details.qa')];
          const out = [];
          for (let i = 4; i < 7; i++) { if (list[i]) list[i].open = true; }
          return out;
        }""")
        pg.wait_for_timeout(200)
        hh = pg.evaluate("""() => [...document.querySelectorAll('#faq details.qa')].slice(4, 7)
          .map(d => { const a = d.querySelector('.qa-a'); const r = a ? a.getBoundingClientRect() : {height: 0}; return Math.round(r.height); })""")
        check(f"C4 quote {w}px 새 '돈' FAQ 3문 펼침 답변 표시 height>0", len(hh) == 3 and all(x > 0 for x in hh), f"h={hh}")
        if shots_dir:
            pg.evaluate("""() => { const s = document.querySelector('#faq'); if (s) window.scrollTo({top: s.getBoundingClientRect().top + window.scrollY - 70, behavior: 'instant'}); }""")
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(shots_dir, f"quote_faq_open_{tag}_{w}.png"))
            pg.evaluate("""() => { const more = document.getElementById('q-more'); if (more) more.open = true; const s = document.querySelector('#sec-pay'); if (s) window.scrollTo({top: s.getBoundingClientRect().top + window.scrollY - 90, behavior: 'instant'}); }""")
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(shots_dir, f"quote_secpay_{tag}_{w}.png"))
        ctx.close()

    # C5 URL 파라미터 스모크 (390×844)
    cases = [
        ("legacy", "quote.html?grade=ss&w=1500&d=1800", "3,100,000원", None),
        ("sim-ssp-win", "quote.html?sim=1&gr=ssp&w=2000&d=2000&bb=beige&sl=maple&ws=800x800", "5,080,000원", None),
        ("sim-signature", "quote.html?sim=1&gr=ss&w=1500&d=1800&tone=slat&fl=pine", "3,220,000원", None),
        ("sim-low-h1750", "quote.html?sim=1&gr=ss&w=1500&d=1800&h=1750", "3,100,000원", "원형 직부등 1구"),
    ]
    for key, path, want_total, want_light in cases:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = ctx.new_page()
        errs = attach_errors(pg)
        pg.goto(base + path, wait_until="load")
        wait_idle(pg, 1000)
        info = pg.evaluate("""() => {
          const t = s => { const e = document.querySelector(s); return e ? (e.textContent || '').trim() : ''; };
          const l = document.querySelector('#q-form input[name="light"]:checked');
          return { bp: t('#bp-total'), bp2: t('#bp2-total'), qb: t('#qb-total'), xs: t('#xsum-total'),
                   light: l ? l.value : '', exp: document.documentElement.classList.contains('is-express'),
                   ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                   faq: document.querySelectorAll('#faq details.qa').length };
        }""")
        totals = {info["bp"], info["bp2"], info["qb"], info["xs"]}
        light_ok = (want_light is None) or (want_light in info["light"])
        ok = (totals == {want_total}) and light_ok and info["exp"] and info["ov"] == 0 and not errs
        check(f"C5 URL 스모크 [{key}] → {want_total}" + (f" · {want_light}" if want_light else ""),
              ok, f"totals={sorted(totals)} light={info['light']} exp={info['exp']} ov={info['ov']} errs={errs[:1]}")
        if shots_dir and key in ("legacy", "sim-ssp-win"):
            pg.screenshot(path=os.path.join(shots_dir, f"quote_url_{key}_{tag}_390.png"))
        ctx.close()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    _setup_libs()
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="https://beosoundproof.com 라이브 검증")
    ap.add_argument("--shots", default="", help="스크린샷 저장 디렉터리")
    args = ap.parse_args()
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)

    static_checks()

    from playwright.sync_api import sync_playwright
    tag = "live" if args.live else "local"
    srv = None
    if args.live:
        base = LIVE
    else:
        srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{PORT}/"
    print(f"--- Playwright [{tag}] base={base} ---")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        beo_pay_checks(browser, base)
        check_quote(browser, base, args.shots or "", tag)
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
            json.dump({"tag": tag, "pass": len(PASS), "fail": len(FAIL), "failed": FAIL, "passed": PASS}, fp,
                      ensure_ascii=False, indent=2)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
