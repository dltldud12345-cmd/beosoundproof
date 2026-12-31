#!/usr/bin/env python3
"""# -*- coding: utf-8 -*- Track 8 검증 — option-select 높이 정본 2,195 · index FAQ '돈' 질문 3문 + FAQPage JSON-LD 1:1 (2026-12-29).

검사 항목
---------
A) option-select.js 높이 정본
   · h 없는 계약 코드의 기본 외고 = 2,195 (구 2,280 정정)
   · simUrl(): h=2,195(정본) → `&h=` 생략 · h=2,280(구 코드) · h=1,750(특주) → `&h=` 명시
   · blueprintUrl(): h=2,195 명시 전달 (도면 기본 H 2,195 와 일치)
B) options.html 높이 표시·3D 링크
   · h 없는 계약 → 상단 규격 2,195 mm · 3D 링크에 `&h=` 없음
   · h=2,195 → `&h=` 없음(3D 높이 미리보기 특주 아님) · h=2,280 · h=1,750 → `&h=` 명시
   · pv3dUrl()(2D|3D 토글 iframe)도 같은 규칙
C) index.html FAQ · FAQPage JSON-LD
   · JSON-LD 파싱 · FAQPage 9문항 · 화면 `.faq-item` 9문항과 질문·답변 텍스트 1:1 순서 일치
   · 결제 · 취소·환불 · 하자보수 3문 존재 · 계약금 50%/정액 단정 없음 · 금액/금지어 0
D) 로컬 & 라이브 · 1280/390/360px
   · 콘솔 error/journal pageerror 0 (GL Driver 경고 제외) · 가로 넘침 0
   · 새 FAQ 항목 펼침(open) 시 답변 표시 height > 0

사용
----
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-track8-faq-height-20261229.py --shots /workspace/deliverables/2026-12-29-night-track8-faq-height/local
    ... --live --shots /workspace/deliverables/2026-12-29-night-track8-faq-height/live
"""
import argparse
import base64
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = "https://beosoundproof.com/"
PORT = int(os.environ.get("BEO_TRACK8_PORT", "8941"))
WIDTHS = [(1280, 900), (390, 844), (360, 800)]
PASS, FAIL = [], []
CASE_NAME = "고객A"          # 가명 — 실고객 정보 없음
SAMPLE_AMT = 3600000         # 검수용 예시 금액(실계약 아님)
WON_RE = re.compile(r"\d[\d,]{2,}\s*원")
BANNED = ["A/S", "환기", "무상", "120mm", "110mm", "9T", "45T", "스펀지", "보강", "11년", "-".join(("010", "5706", "5906"))]


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_code(**kw):
    """option-select.js encodeContract 와 같은 규격(v=1, t='c') — 가명 고객A · 예시 금액."""
    c = {
        "v": 1, "t": "c", "id": "20261229-01", "n": CASE_NAME, "g": "single",
        "w": 2000, "d": 2000, "dw": 702, "amt": SAMPLE_AMT, "dep": 1,
        "dd": "2026-12-29", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    c.update(kw)
    return b64u(c)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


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


# ── A) option-select.js 단위 ────────────────────────────────────────────
UNIT_JS = r"""() => {
  const O = window.BEOOption;
  if (!O) return {err: 'BEOOption 없음'};
  const base = {id:'QA-01', n:'고객A', g:'single', w:2000, d:2000, dw:702, amt:3600000, dep:1, dd:'2026-12-29', m:'', i:{}};
  const noH = O.normalizeContract(Object.assign({}, base));
  const c2195 = O.normalizeContract(Object.assign({}, base, {h:2195}));
  const c2280 = O.normalizeContract(Object.assign({}, base, {h:2280}));
  const c1750 = O.normalizeContract(Object.assign({}, base, {h:1750}));
  return {
    defH: noH.h,
    h2195: c2195.h, h2280: c2280.h, h1750: c1750.h,
    simDef: O.simUrl(noH, null),
    sim2195: O.simUrl(c2195, null),
    sim2280: O.simUrl(c2280, null),
    sim1750: O.simUrl(c1750, null),
    bpDef: O.blueprintUrl(noH, null, false)
  };
}"""


def check_unit(pg, base, tag):
    pg.goto(base + "options.html", wait_until="load")
    pg.wait_for_timeout(300)
    u = pg.evaluate(UNIT_JS)
    if u.get("err"):
        check(f"A1[{tag}] option-select 단위 — BEOOption 로드", False, str(u))
        return
    check(f"A1[{tag}] h 없는 계약 기본 외고 = 2,195 (구 2,280 제거)", u["defH"] == 2195, f"defH={u['defH']}")
    check(f"A2[{tag}] simUrl — h=2,195 는 &h= 생략", "&h=" not in u["sim2195"], u["sim2195"][-60:])
    check(f"A3[{tag}] simUrl — 구 코드 h=2,280 은 &h=2280 명시", "&h=2280" in u["sim2280"], u["sim2280"][-60:])
    check(f"A4[{tag}] simUrl — 특주 h=1,750 은 &h=1750 명시", "&h=1750" in u["sim1750"], u["sim1750"][-60:])
    check(f"A5[{tag}] simUrl — h 없는 계약(2,195)은 &h= 없음", "&h=" not in u["simDef"], u["simDef"][-60:])
    check(f"A6[{tag}] blueprintUrl — h=2195 명시(도면 기본 H 와 일치)", "h=2195" in u["bpDef"], u["bpDef"][:120])
    check(f"A7[{tag}] 옛 2,280 은 기본값에서 사라짐 — simUrl 에 2280 없음", "2280" not in u["simDef"], u["simDef"][-60:])


# ── B) options.html 높이 표시 · 3D 링크 ─────────────────────────────────
def options_probe(browser, base, shots_dir, tag):
    cases = [
        ("noh", contract_code(), "2,195", False, "h 없는 계약(기본 2,195)"),
        ("2195", contract_code(h=2195), "2,195", False, "h=2,195 정본"),
        ("2280", contract_code(h=2280), "2,280", True, "구 코드 h=2,280"),
        ("1750", contract_code(h=1750), "1,750", True, "특주 h=1,750"),
    ]
    for key, code, want_h, want_param, label in cases:
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        errs = attach_errors(pg)
        pg.goto(base + "options.html?c=" + code, wait_until="load")
        wait_idle(pg, 600)
        info = pg.evaluate("""() => {
          const top = document.querySelector('#topSpec');
          const a = document.querySelector('#hero3dLink');
          return { top: top ? top.textContent : '', href: a ? a.getAttribute('href') : '', ov: document.documentElement.scrollWidth - document.documentElement.clientWidth };
        }""")
        spec_ok = wants_in(info["top"], want_h)
        href = info["href"] or ""
        param_ok = (("&h=" in href) == want_param) and ((not want_param) or f"&h={want_h.replace(',', '')}" in href)
        check(f"B1[{tag}] options {label} — 상단 규격 {want_h} mm", spec_ok, info["top"][:90])
        check(f"B2[{tag}] options {label} — 3D 링크 &h= {'명시' if want_param else '생략'} · 넘침 0",
              param_ok and info["ov"] == 0 and not errs, f"param={'&h=' in href} ov={info['ov']} errs={errs[:2]}")
        if shots_dir and key in ("noh", "2195"):
            pg.screenshot(path=os.path.join(shots_dir, f"options_{key}_{tag}_1280.png"))
        # 390 모바일에서도 넘침 0
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(250)
        ov390 = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check(f"B3[{tag}] options {label} — 390 가로 넘침 0", ov390 == 0, f"ov={ov390}")
        # 2D|3D 토글 → pv3dUrl() 도 같은 규칙인지 (iframe src)
        pg.set_viewport_size({"width": 1280, "height": 900})
        pg.wait_for_timeout(200)
        pg.click('[data-pv="3d"]')
        pg.wait_for_timeout(700)
        src = pg.evaluate("(() => { const f = document.querySelector('#pv3d iframe'); return f ? f.getAttribute('src') : ''; })()") or ""
        pv_ok = (("&h=" in src) == want_param)
        if want_param:
            pv_ok = pv_ok and f"&h={want_h.replace(',', '')}" in src
        check(f"B4[{tag}] options {label} — 3D 미리보기 iframe(pv3dUrl) &h= {'명시' if want_param else '생략'}", pv_ok, src[:180])
        ctx.close()


def wants_in(text, want):
    return want in (text or "")


# ── C) index.html FAQ · JSON-LD ─────────────────────────────────────────
FAQ_JS = r"""() => {
  const out = {ld: [], vis: [], jsonErr: '', ldText: ''};
  const blocks = [...document.querySelectorAll('script[type="application/ld+json"]')];
  for (const b of blocks) {
    try {
      const j = JSON.parse(b.textContent);
      const nodes = j['@graph'] || [j];
      for (const n of nodes) {
        if (n['@type'] === 'FAQPage') {
          out.ldText = JSON.stringify(n);
          for (const q of (n.mainEntity || [])) {
            out.ld.push({q: q.name || '', a: (q.acceptedAnswer && q.acceptedAnswer.text) || ''});
          }
        }
      }
    } catch (e) { out.jsonErr = String(e); }
  }
  out.vis = [...document.querySelectorAll('#faq .faq-item')].map(d => ({
    q: (d.querySelector('summary') || {}).textContent || '',
    a: (d.querySelector('.a') || {}).textContent || ''
  }));
  out.lead = (document.querySelector('#faq .sec-lead') || {}).textContent || '';
  out.ov = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  return out;
}"""

MONEY_QS = ["결제는 어떻게 하나요?", "주문 후 취소·환불은 어떻게 되나요?", "납품 후 하자보수는 어떻게 되나요?"]


def check_index(browser, base, shots_dir, tag):
    for (w, h) in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1 if w >= 1280 else 2)
        pg = ctx.new_page()
        errs = attach_errors(pg)
        pg.goto(base + "index.html", wait_until="load")
        wait_idle(pg, 1200)
        d = pg.evaluate(FAQ_JS)
        if w == 1280:
            check(f"C1[{tag}] index.html JSON-LD 파싱", not d["jsonErr"] and len(d["ld"]) > 0, d["jsonErr"] or f"{len(d['ld'])}문항")
            check(f"C2[{tag}] FAQPage 9문항", len(d["ld"]) == 9, f"ld={len(d['ld'])}")
            check(f"C3[{tag}] 화면 .faq-item 9문항", len(d["vis"]) == 9, f"vis={len(d['vis'])}")
            same_q = [norm(x["q"]) for x in d["ld"]] == [norm(x["q"]) for x in d["vis"]]
            same_a = [norm(x["a"]) for x in d["ld"]] == [norm(x["a"]) for x in d["vis"]]
            check(f"C4[{tag}] JSON-LD ↔ 화면 질문 1:1 순서 일치", same_q, json.dumps([x["q"] for x in d["ld"]], ensure_ascii=False))
            check(f"C5[{tag}] JSON-LD ↔ 화면 답변 1:1 순서 일치", same_a, "" if same_a else "답변 텍스트 불일치")
            ld_qs = [x["q"] for x in d["ld"]]
            check(f"C6[{tag}] 결제·취소·환불·하자보수 3문 존재", all(q in ld_qs for q in MONEY_QS), json.dumps(ld_qs[-3:], ensure_ascii=False))
            new_txt = " ".join(x["a"] for x in d["ld"] if x["q"] in MONEY_QS)
            new_qs = " ".join(x["q"] for x in d["ld"] if x["q"] in MONEY_QS)
            blob = new_qs + " " + new_txt + " " + d["ldText"]
            check(f"C7[{tag}] 계약금 50%·정액 단정 없음(대표님 결정 대기 보호)", ("50%" not in blob) and ("정액" not in new_txt), "50%/정액 0건")
            check(f"C8[{tag}] JSON-LD 금액·금지어 0", not WON_RE.search(d["ldText"]) and not any(b in d["ldText"] for b in BANNED),
                  f"won={bool(WON_RE.search(d['ldText']))}")
            check(f"C9[{tag}] sec-lead 문항 수 9 일치", "아홉 가지" in d["lead"], d["lead"][:60])
        check(f"C10[{tag}] index {w}px 가로 넘침 0 · 콘솔 오류 0", d["ov"] == 0 and not errs, f"ov={d['ov']} errs={errs[:2]}")
        # 새 FAQ 펼침 확인
        pg.evaluate("""() => { const d = document.querySelectorAll('#faq .faq-item')[6]; if (d) d.open = true; }""")
        pg.wait_for_timeout(150)
        h9 = pg.evaluate("""() => { const a = document.querySelectorAll('#faq .faq-item')[8]; if (!a) return -1; const r = a.querySelector('.a').getBoundingClientRect(); return Math.round(r.height); }""")
        check(f"C11[{tag}] index {w}px 새 하자보수 FAQ 펼침 답변 표시", h9 > 0, f"h={h9}")
        if shots_dir:
            pg.evaluate("""() => { const sec = document.querySelector('#faq'); if (sec) sec.scrollIntoView(); }""")
            pg.wait_for_timeout(500)
            pg.screenshot(path=os.path.join(shots_dir, f"index_faq_{tag}_{w}.png"))
        ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="https://beosoundproof.com 라이브 검증")
    ap.add_argument("--shots", default="", help="스크린샷 저장 디렉터리")
    ap.add_argument("--skip-3d", action="store_true", help="pv3d iframe 토글 검사 생략")
    args = ap.parse_args()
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
    print(f"=== Track 8 검증 [{tag}] base={base} ===")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx0 = browser.new_context(viewport={"width": 1280, "height": 900})
        check_unit(ctx0.new_page(), base, tag)
        ctx0.close()
        options_probe(browser, base, args.shots or "", tag)
        check_index(browser, base, args.shots or "", tag)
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
