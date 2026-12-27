#!/usr/bin/env python3
"""options.html 제작 옵션 선택 · 10점 고도화 검증 (2026-12-27)

실전 계약(`전용우 님` 데이터 시뮬레이션: 1,300×2,000×1,750 · 슈퍼싱글 · 문 폭 600 · 계약금 입금 확인)으로
고객 옵션 선택 페이지(options.html · assets/option-select.js · configurator-beta 임베드)을
390×844 / 820×1180 / 1440×900 / 360×800 에서 실제로 열고 전 옵션을 눌러 확인합니다.

  A) 390×844 — 전용우 데이터
     · 상단 고정 요약(딥 네이비) · 1,300×2,000 그대로(1,500 튕김 0) · 문 폭 600 mm(602 누출 0)
     · BEO ATELIER 토큰(네이비 커버 · 골드 eyebrow · 세리프 제목) · 잔글씨(<11px) 0 · 잘림/넘침 0 · 터치 44px
     · 섹션 첫 등장 reveal 후 opacity 1 · 선택 시 바뀐 섹션만 다시 그림(노드 유지 · 동기 반영 <50ms · 스크롤 점프 0)
     · 프리셋·마감·모든 스와치·면·시창·프로젝트창·조명·색온도·마루·추가 옵션·상담 요청·메모 전 항목 클릭
     · 3D로 돌려 보기 → configurator-beta?embed=1&exact=1 (w=1300 · d=2000 · 높이 1750) · 옵션 즉시 반영 · iframe 1개 유지
     · 최종 확인 시트(명품 명세서) — 문 위치 · 경첩 · 라인타공 · 아트보드 · 마루 · 조명 · 추가금 총액 · 맨 아래 CTA 도달
     · 결과 화면(?r=) 완료 표시 · 다시 수정하기 복귀 동선
  B) 820×1180 — 태블릿: 레이아웃 · 넘침 0 · 잘림 0 · 3D 1,300 실제 비율
  C) 1440×900 — 2단 레이아웃 · 미리보기 sticky · 섹션 정착 · 3D
  D) 360×800 — 최소 폭: 규격 잘림 0 · 넘침 0 · 시트 CTA 도달
  E) 문 폭 하위 호환 — 예전 시공 개구부 값(602·702)은 600·700 으로 표시
  F) 입금 전 · 잘못된 링크 안내

고객명은 환경변수 BEO_CASE_NAME 으로만 넘깁니다(저장소에 실명을 남기지 않기 위함 · 기본 '고객A').
계약 금액은 예시값(3,200,000원)입니다.

사용:
  LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \\
    BEO_CASE_NAME=전용우 python3 scripts/verify-options-10pt-20261227.py \\
      --shots /workspace/deliverables/2026-12-27-options-10pt/after --json /workspace/tmp/options10/after.json
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)
PORT = int(os.environ.get("BEO_OPT10_PORT", "8899"))
CASE_NAME = os.environ.get("BEO_CASE_NAME", "고객A")
SAMPLE_AMT = 3200000
SHOTS_DEFAULT = os.path.join(os.path.dirname(DEFAULT_ROOT), "shots", "options-10pt-20261227")

PASS, FAIL = [], []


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


def make_contract(**kw):
    """assets/option-select.js encodeContract 와 같은 JSON 규격(v=1, t='c')."""
    c = {
        "v": 1, "t": "c", "id": "20261227-16969B", "n": CASE_NAME, "g": "single",
        "w": 1300, "d": 2000, "h": 1750, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": SAMPLE_AMT, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27",
        "m": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    c.update(kw)
    return b64u(c)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def norm(t):
    """no-break space(\u00A0)는 일반 공백처럼 보이도록 정규화해서 문구를 대조한다."""
    return str(t).replace("\u00a0", " ")


AUDIT_JS = r"""() => {
  const vis = el => {
    if (!el) return false;
    if (el.closest('[hidden]')) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const tiny = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const t = (n.nodeValue || '').trim(); if (!t) continue;
    const el = n.parentElement; if (!el) continue;
    if (el.closest('script,style,noscript')) continue;
    if (!vis(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 11) tiny.push({ cls: String(el.className || el.tagName).slice(0, 24), fs: +fs.toFixed(1), t: t.slice(0, 16) });
  }
  const clip = [];
  const sels = ['.spec b', '.spec.amt b', '.sw-lb', '.fin b', '.fin small', '.fin-pr', '.preset b', '.preset small',
    '.opt-tx b', '.opt-tx small', '.segbtn', '.pv-segb', '.linkbtn', '.pv-chip', '.subhead h3', '.subhead .hint',
    '.hero-contract', '.hero-kicker', '.hero-cover h1', '.top-name', '.top-amt', '.top-spec', '.eyebrow', '.grand b'];
  sels.forEach(s => {
    document.querySelectorAll(s).forEach(el => {
      if (!vis(el)) return;
      const r = el.getBoundingClientRect();
      const pr = el.parentElement ? el.parentElement.getBoundingClientRect() : null;
      const cs = getComputedStyle(el);
      const over = (el.scrollWidth > el.clientWidth + 1) && cs.overflow !== 'visible' && el.clientWidth > 0;
      const spill = !!(pr && (r.right > pr.right + 1.5 || r.left < pr.left - 1.5));
      if (over || spill) clip.push({ s, txt: (el.innerText || '').trim().slice(0, 24), sw: el.scrollWidth, cw: el.clientWidth,
        right: Math.round(r.right), pright: pr ? Math.round(pr.right) : null, over, spill });
    });
  });
  return { tiny, clip };
}"""

TAP_JS = """() => {
  const sel = 'button, a[href], summary, select, textarea, input:not([type=hidden]):not([type=checkbox]):not([type=radio])';
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    if (el.closest('[hidden]')) return;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return;
    if (r.height < 44 || r.width < 44) out.push({ tag: el.tagName, id: el.id, cls: String(el.className || '').slice(0, 32),
      w: Math.round(r.width), h: Math.round(r.height), tx: (el.innerText || el.value || '').trim().slice(0, 16) });
  });
  return out;
}"""

CONTRAST_JS = r"""(picks) => {
  function parse(c){ const m = String(c).match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)/); return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null; }
  function lum(rgb){ const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]); }
  function bgOf(el){
    let n = el;
    while (n && n !== document.documentElement) {
      const cs = getComputedStyle(n);
      const p = parse(cs.backgroundColor);
      if (p && p[3] >= 0.85) return p;
      n = n.parentElement;
    }
    return [255, 255, 255, 1];
  }
  const res = [];
  picks.forEach(sel => {
    const el = document.querySelector(sel);
    if (!el) return;
    const cs = getComputedStyle(el);
    const fg = parse(cs.color);
    if (!fg) return;
    const b = bgOf(el);
    const L1 = lum(fg), L2 = lum(b);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    res.push({ sel, ratio: Math.round(ratio * 100) / 100 });
  });
  return res;
}"""

CONTRAST_OPTS = ["#topName", "#topSpec", "#topAmt", "#sealBadge", ".hero-kicker", ".hero-sub", ".hero-contract",
                 ".hero-cover .seal", ".spec span", ".spec b", ".spec b small", ".incl-lb", ".donechip", ".linkbtn",
                 ".atelier-mood", ".pv-for", ".pv-chip", ".pv-hint3d", ".eyebrow", ".sec-sub", ".subhead h3",
                 ".subhead .hint", ".preset b", ".preset small", ".pr-badge", ".fin b", ".fin small", ".fin-pr",
                 ".sw-lb", ".sw-lb small", ".segbtn", ".segbtn[aria-pressed='true']", ".opt-tx b", ".opt-tx small",
                 ".opt-pr", ".opt-pr.free", ".opt-pr.wait", ".memo-toggle b", ".memo-toggle small", ".sec-note",
                 ".inline-note", "#barCombo", "#barL1", ".bar-l2 b", ".foot"]
CONTRAST_SHEET = [".sheet-h .eyebrow", ".sheet-h h2", ".x", ".desc-k", ".desc-row b", ".line span", ".line b",
                  ".line.pending b", ".grand span", ".grand b", ".btn.primary", ".btn.ghost"]
CONTRAST_RESULT = [".desc-k", ".desc-row b", ".line span", ".line b", ".grand span", ".grand b", ".btn.primary", ".btn.gold", ".btn.ghost"]


def contrast_bad(pg, picks, min_ratio=4.5):
    rows = pg.evaluate(CONTRAST_JS, picks)
    return [r for r in rows if r["ratio"] < min_ratio], rows


def reveal_state(pg):
    return pg.evaluate("""() => Array.from(document.querySelectorAll('.reveal')).map(e => ({
        cls: String(e.className), in: e.classList.contains('in'), op: +getComputedStyle(e).opacity }))""")


def frame_beo(pg):
    for f in pg.frames:
        if "configurator-beta.html" in (f.url or ""):
            return f
    return None


def state_of(frame):
    return frame.evaluate("""() => { const s = window.__beo && window.__beo.state; if (!s) return null;
        return { w: s.w, d: s.d, model: s.model, view: s.view, tone: s.tone, artboard: s.artboard, toneLow: s.toneLow,
                 slat: s.slat, slatPos: s.slatPos, slat2: s.slat2, molding: s.molding, window: s.window, winPos: s.winPos,
                 project: s.project, light: s.light, ledTemp: s.ledTemp, floor: s.floor, flame: !!s.flame,
                 lamp: s.lampMode || null, hp: window.__beoHeightPreview || null, keep: window.__pv3dKeep || null }; }""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(args.root)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=args.root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    shot = lambda n: os.path.join(args.shots, n)

    code = make_contract()
    result_url_holder = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])

        # =====================================================================
        # A) 390×844 — 실전 데이터(전용우 님 규격)
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
        pg.goto(base + "options.html?c=" + code, wait_until="load")
        time.sleep(1.8)

        check("A1 390 콘솔 오류 0", not errs, str(errs[:2]))
        check("A2 390 가로 넘침 0", overflow(pg) == 0, str(overflow(pg)))

        top_txt = pg.inner_text("#top")
        top_bg = pg.evaluate("getComputedStyle(document.querySelector('#top')).backgroundColor")
        check("A3 상단 고정 요약 — 딥 네이비 · 계약금 확인 · 고객명 · 규격 · 문 폭 600 mm · 금액",
              all(x in top_txt for x in ["계약금 확인 완료", CASE_NAME + " 님", "1,300 × 2,000 × 1,750", "문 폭 600 mm", f"{SAMPLE_AMT:,}원"])
              and "602" not in top_txt and top_bg.startswith("rgba(13, 26, 43"),
              top_txt.replace("\n", " / ") + " | " + top_bg)
        pg.evaluate("window.scrollTo(0, 700)")
        time.sleep(0.2)
        top_y = pg.evaluate("document.querySelector('#top').getBoundingClientRect().top")
        pg.evaluate("window.scrollTo(0, 0)")
        check("A4 상단 요약 sticky 고정", abs(top_y) <= 1, f"top={top_y}")

        hero_txt = pg.inner_text(".hero")
        h1_font = pg.evaluate("getComputedStyle(document.querySelector('.hero-cover h1')).fontFamily")
        cover_bg = pg.evaluate("getComputedStyle(document.querySelector('.hero-cover')).backgroundColor")
        eyebrow_col = pg.evaluate("getComputedStyle(document.querySelector('.eyebrow')).color")
        check("A5 확정 사양 hero — 네이비 커버 · 세리프 제목 · 골드 eyebrow · 포함 사양 칩",
              all(x in hero_txt for x in ["BEO ATELIER", "계약금 입금 확인 완료", "슈퍼싱글", "1,300 × 2,000", "1,750", "문 폭", "600", f"{SAMPLE_AMT:,}원", "계약에 포함된 사양"])
              and ("Serif" in h1_font or "Myungjo" in h1_font or "serif" in h1_font)
              and cover_bg == "rgb(16, 31, 51)" and eyebrow_col == "rgb(138, 107, 60)",
              f"{h1_font[:40]} | {cover_bg} | {eyebrow_col} | {hero_txt.replace(chr(10), ' / ')[:120]}")
        check("A6 1,300×2,000 특주 치수 그대로 — 1,500 튕김 0 · 문 폭 602 누출 0",
              "1,300 × 2,000" in hero_txt and "1,500 × 2,000" not in hero_txt and "602" not in pg.inner_text("body"),
              "602 count=" + str(pg.inner_text("body").count("602")))
        spec_fit = pg.evaluate("""() => Array.from(document.querySelectorAll('.spec b')).map(el => ({ t: el.innerText.trim(),
              over: el.scrollWidth > el.clientWidth + 1 || el.getBoundingClientRect().right > el.parentElement.getBoundingClientRect().right - 1 }))""")
        check("A7 규격 셀 잘림 0 (1,300 × 2,000 mm · 1,750 mm · 600 mm 온전히)",
              all(not s["over"] for s in spec_fit) and any("1,300 × 2,000" in s["t"] and "mm" in s["t"] for s in spec_fit),
              json.dumps(spec_fit, ensure_ascii=False)[:200])
        pg.screenshot(path=shot("01_390_top.png"))
        pg.screenshot(path=shot("01_390_full_before.png"), full_page=True)

        aud = pg.evaluate(AUDIT_JS)
        check("A8 390 잔글씨(<11px) 0개", len(aud["tiny"]) == 0, json.dumps(aud["tiny"][:5], ensure_ascii=False))
        check("A9 390 텍스트 잘림·셀 밖 넘침 0개", len(aud["clip"]) == 0, json.dumps(aud["clip"][:5], ensure_ascii=False))
        sm = pg.evaluate(TAP_JS)
        check("A10 390 터치 영역 44px 미만 0개", len(sm) == 0, json.dumps(sm[:5], ensure_ascii=False))

        # 섹션 reveal — 스크롤하며 모두 정착(opacity 1)
        pg.evaluate("""async () => {
          const step = 420;
          for (let y = 0; y <= document.documentElement.scrollHeight; y += step) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); }
          window.scrollTo(0, 0);
        }""")
        time.sleep(0.7)
        rv = reveal_state(pg)
        check("A11 섹션 스크롤 정착 reveal — 전부 opacity 1", len(rv) >= 4 and all(x["op"] >= 0.99 for x in rv),
              json.dumps(rv[:6]))
        check("A12 성능 — transform/opacity 전환만(prefers-reduced-motion 존중 규칙 존재)",
              pg.evaluate("""() => { const ss = Array.from(document.styleSheets[0].cssRules).map(r => r.cssText).join('\\n');
                  return ss.indexOf('prefers-reduced-motion') >= 0 && ss.indexOf('.js-rev .reveal.in') >= 0; }"""))

        hdr = pg.evaluate("""() => { const m = document.querySelector('#moodSection h2'); const cs = getComputedStyle(m);
            return { ff: cs.fontFamily, fs: cs.fontSize, fw: cs.fontWeight }; }""")
        check("A13 섹션 제목 세리프 · BEO ATELIER 타이포", "Serif" in hdr["ff"] or "Myungjo" in hdr["ff"], json.dumps(hdr, ensure_ascii=False))

        # 프리셋 4종
        presets = pg.eval_on_selector_all(".preset", "els => els.map(e => e.innerText.replace(/\\n/g,' '))")
        check("A14 원탭 프리셋 4종(스탠다드 베이직 · 투톤 모던 · 시그니처 세로결[추천] · 모노 다크)",
              len(presets) == 4 and all(k in " ".join(presets) for k in ["스탠다드 베이직", "투톤 모던", "시그니처 세로결", "모노 다크"]) and "추천" in " ".join(presets),
              " | ".join(x[:20] for x in presets))
        # 마감 구조 트림 정본 (2026-12-28) — 카드 문구·가격
        fins_txt = pg.eval_on_selector_all(".fin", "els => els.map(e => e.innerText.replace(/\\n/g,' '))")
        tier_txt = pg.inner_text(".fin-tier")
        check("A14b 마감 트림 3종 정본 — 01 스탠다드 · 02 투톤(기본 포함 +0원) · 03 시그니처(+120,000원 · 내경 둘레 5,720mm)",
              all(x in " | ".join(fins_txt) for x in ["01 스탠다드", "통 아트보드", "02 투톤", "상·하 아트보드", "03 시그니처", "하단 세로결 800", "상단 아트보드 1,200"])
              and fins_txt[0].count("기본 포함 (+0원)") == 1 and fins_txt[1].count("기본 포함 (+0원)") == 1 and "+120,000원" in fins_txt[2]
              and "내경 둘레 5,720mm → +120,000원" in tier_txt and "원원" not in " ".join(fins_txt) and "원원" not in tier_txt,
              " | ".join(fins_txt)[:220] + " || " + tier_txt[-60:])

        # 선택 시: 바뀐 섹션만 다시 그림 · 동기 반영 · 노드 유지
        pg.evaluate("document.querySelector('#moodSection').scrollIntoView(); window.scrollBy(0, -70)")
        time.sleep(0.25)
        pg.screenshot(path=shot("02_390_mood_presets.png"))
        perf = pg.evaluate("""() => {
          window.__d = document.querySelector('#detailSection');
          window.__p = document.querySelector('#pvCard');
          window.__m = document.querySelector('#moodSection');
          const y0 = window.scrollY;
          const btn = document.querySelector('[data-act="preset"][data-v="slat"]');
          const t0 = performance.now();
          btn.click();
          const t1 = performance.now();
          const svg = document.querySelector('#previewSvg');
          return { ms: +(t1 - t0).toFixed(1), detailSame: document.querySelector('#detailSection') === window.__d,
            pvSame: document.querySelector('#pvCard') === window.__p, moodReplaced: document.querySelector('#moodSection') !== window.__m,
            y: window.scrollY - y0, fin: svg.dataset.fin, sl: svg.dataset.sl,
            bar1: document.querySelector('#barL1').innerText, bar2: document.querySelector('#barL2').innerText };
        }""")
        check("A15 시그니처 세로결 원탭 — 미리보기·금액(+120,000원) 동기 반영(<50ms) · 다른 섹션·3D 카드 노드 유지 · 스크롤 점프 0",
              perf["fin"] == "slat" and perf["sl"] == "oak" and perf["ms"] < 50 and perf["detailSame"] and perf["pvSame"]
              and perf["moodReplaced"] and abs(perf["y"]) <= 1 and "+120,000원" in perf["bar1"].replace(" ", "")
              and f"{SAMPLE_AMT + 120000:,}원" in perf["bar2"],
              json.dumps(perf, ensure_ascii=False))
        pg.screenshot(path=shot("03_390_preview_slat.png"))

        # 아트보드 스와치 5종
        pg.click('[data-act="ab"][data-v="charcoal"]')
        time.sleep(0.15)
        check("A16 아트보드 5색 스와치 · 차콜 선택 반영",
              pg.locator('.swgrid.ab .swbtn').count() == 5 and pg.get_attribute("#previewSvg", "data-ab") == "charcoal")
        # 기본 1단 → 라인타공 8색
        pg.click('[data-act="fin"][data-v="off"]')
        time.sleep(0.15)
        check("A17 기본 1단 — 라인타공 8색 스와치", pg.locator('.swgrid.sl .swbtn').count() == 8)
        # 모든 라인타공 색 클릭
        sl_vals = pg.eval_on_selector_all('.swgrid.sl .swbtn', 'els => els.map(e => e.getAttribute("data-v"))')
        for v in sl_vals:
            pg.click(f'[data-act="sl"][data-v="{v}"]')
        check("A18 라인타공 8색 전부 클릭 → 반영", pg.get_attribute("#previewSvg", "data-sl") == sl_vals[-1] and len(errs) == 0, sl_vals[-1])
        # 라인타공 1면 위치 3종
        for v in ["left", "right", "back"]:
            pg.click(f'[data-act="sf"][data-v="{v}"]'); time.sleep(0.08)
        check("A19 라인타공 1면 위치 3면 클릭 → 후면 선택 · 스와치 유지",
              pg.get_attribute("#previewSvg", "data-sl") == "dark" and pg.get_attribute('[data-act="sf"][data-v="back"]', "aria-pressed") == "true")
        # 추가 1면
        s2_txt = pg.inner_text('[data-act="s2"]')
        check("A20 라인타공 추가 1면 — 장수 비례(3장 × 40,000원 · 면 폭 1,780mm)", "3장 × 40,000원" in s2_txt and "1,780mm" in s2_txt, s2_txt.replace("\n", " "))
        pg.click('[data-act="s2"]'); time.sleep(0.15)
        check("A21 추가 1면 선택 → +120,000원", "+120,000원" in pg.inner_text("#barL1").replace(" ", "") and f"{SAMPLE_AMT + 120000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))
        check("A22 추가 면 선택 3칸 · 기본 면 비활성", pg.locator('[data-act="sf2"]').count() == 3 and pg.locator('[data-act="sf2"][data-v="back"]').is_disabled())
        pg.click('[data-act="sf2"][data-v="left"]'); time.sleep(0.1)
        pg.click('[data-act="s2"]'); time.sleep(0.15)
        check("A23 추가 1면 해제 → +0원", "+0원" in pg.inner_text("#barL1").replace(" ", ""), pg.inner_text("#barL1"))

        # 마감 스타일 3종 (전부 클릭)
        check("A24 마감 카드 3종 · 아이콘 SVG · 라벨·값 정렬", pg.locator(".fin").count() == 3 and pg.locator(".fin .fin-ic svg").count() == 3)
        pg.click('[data-act="fin"][data-v="art"]'); time.sleep(0.15)
        check("A25 2단 투톤 — 하단 색 스와치 5종 · 추가 1면 숨김", pg.locator('.swgrid.ab .swbtn').count() == 10 and pg.locator('[data-act="s2"]').count() == 0)
        for v in ["beige", "white", "gray_l", "charcoal", "black"]:
            pg.click(f'[data-act="low"][data-v="{v}"]')
        pg.click('[data-act="low"][data-v="black"]'); time.sleep(0.15)
        check("A26 하단 아트보드 5색 클릭 → 블랙 반영", pg.get_attribute("#previewSvg", "data-low") == "black")
        pg.click('[data-act="fin"][data-v="slat"]'); time.sleep(0.15)
        check("A27 세로결 — 하단 시공 4색(001·002·004·007) · 03 시그니처 +120,000원(둘레 5,720mm ≤ 7,500mm)",
              pg.locator('.swgrid.sl .swbtn').count() == 4 and pg.locator('.swgrid.sl .swbtn[data-v="oak"]').count() == 1
              and "+120,000원" in pg.inner_text("#barL1").replace(" ", "") and f"{SAMPLE_AMT + 120000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))

        # 세부 선택 — 시창 6종 전부 클릭
        win_vals = pg.eval_on_selector_all('#detailSection [data-act="win"]', 'els => els.map(e => e.getAttribute("data-v"))')
        for v in win_vals:
            pg.click(f'[data-act="win"][data-v="{v}"]'); time.sleep(0.06)
        pg.click('[data-act="win"][data-v="800x800"]'); time.sleep(0.1)
        for v in ["left", "back", "right"]:
            pg.click(f'[data-act="wp"][data-v="{v}"]'); time.sleep(0.06)
        pg.click('[data-act="wp"][data-v="left"]'); time.sleep(0.1)
        check("A28 시창 6종 · 위치 3면 전부 클릭 → 800×800 · 좌측 벽",
              len(win_vals) == 6 and pg.get_attribute("#previewSvg", "data-win") == "800x800"
              and pg.get_attribute('[data-act="wp"][data-v="left"]', "aria-pressed") == "true", str(win_vals))
        pr_vals = pg.eval_on_selector_all('#detailSection [data-act="pr"]', 'els => els.map(e => e.getAttribute("data-v"))')
        for v in pr_vals:
            pg.click(f'[data-act="pr"][data-v="{v}"]'); time.sleep(0.06)
        pg.click('[data-act="pr"][data-v="in600"]'); time.sleep(0.1)
        check("A29 천장 프로젝트창 3종 클릭 → 600×600", len(pr_vals) == 3 and pg.get_attribute("#previewSvg", "data-pr") == "in600", str(pr_vals))
        # 조명 — 저층 공간(외고 1,750mm)은 상부 매립(COB·레일등) 선택 불가 · 원형 직부등 1구 자동 고정
        li_acts = pg.eval_on_selector_all('#detailSection [data-act="li"]', 'els => els.map(e => e.getAttribute("data-v"))')
        low_state = pg.evaluate("""() => {
          const sec = document.querySelector('#detailSection');
          const cards = Array.from(sec.querySelectorAll('.opt')).filter(o => /매립등|레일등|원형 직부등/.test(o.innerText));
          return cards.map(c => ({ t: c.innerText.replace(/\\n/g, ' ').slice(0, 60), locked: c.classList.contains('locked'),
            dis: c.getAttribute('aria-disabled'), pressed: c.getAttribute('aria-pressed'), act: c.getAttribute('data-act'), v: c.getAttribute('data-v') }));
        }""")
        slim = [c for c in low_state if "원형 직부등 1구" in c["t"] and c["pressed"] == "true" and c["dis"] == "true"]
        cobs = [c for c in low_state if ("COB" in c["t"] or "레일등" in c["t"]) and c["dis"] == "true" and c["pressed"] == "false"]
        note_txt = pg.inner_text("#lowLightNote") if pg.locator("#lowLightNote").count() else ""
        check("A30 조명 — 저층 공간(외고 1,750mm): COB·레일등 전부 선택 불가 잠금 · 원형 직부등 1구 자동 선택 고정",
              len(li_acts) == 0 and len(slim) == 1 and len(cobs) == 3 and all(c["act"] is None for c in low_state)
              and any("COB 매립등 2구" in c["t"] and "선택 불가" in c["t"] for c in low_state)
              and any("레일등" in c["t"] and "선택 불가" in c["t"] for c in cobs),
              json.dumps(low_state, ensure_ascii=False)[:260])
        check("A30b 저층 안내 1줄 — '저층 공간(외고 1,850㎜ 이하)은 눈부심·머리 위 열감 방지를 위해 원형 직부등 1구로 쾌적하게 시공됩니다.'",
              "저층 공간(외고 1,850㎜ 이하)" in note_txt and "눈부심·머리 위 열감 방지" in note_txt and "원형 직부등 1구로 쾌적하게 시공" in note_txt,
              note_txt)
        check("A30c 2D 미리보기 조명 = 원형 직부등 1구(상부 매립등 없음)", pg.get_attribute("#previewSvg", "data-li") == "slim1",
              str(pg.get_attribute("#previewSvg", "data-li")))
        # 잠긴 COB 카드를 강제로 눌러도 선택이 바뀌지 않음
        pg.evaluate("""() => { const c = Array.from(document.querySelectorAll('#detailSection .opt')).find(o => /COB/.test(o.innerText)); if (c) c.click(); }""")
        time.sleep(0.15)
        check("A30d 잠긴 COB 카드 클릭해도 조명이 바뀌지 않음(COB 진입 0)", pg.get_attribute("#previewSvg", "data-li") == "slim1"
              and pg.evaluate("BEOOption.normalizeSel(JSON.parse(localStorage.getItem('beo-opt-sel-v1:20261227-16969B')).sel, BEOOption.decode(new URLSearchParams(location.search).get('c')).contract).li") == "slim1")
        for v in ["4000", "6500"]:
            pg.click(f'[data-act="lt"][data-v="{v}"]'); time.sleep(0.08)
        for v in ["oak", "pine"]:
            pg.click(f'[data-act="fl"][data-v="{v}"]'); time.sleep(0.08)
        check("A31 색온도 2종 · 마루 2종 클릭 → 주광색 6500K · 화이트 파인",
              pg.get_attribute("#previewSvg", "data-lt") == "6500" and pg.get_attribute("#previewSvg", "data-fl") == "pine")
        pg.click('[data-act="fm"]'); time.sleep(0.15)
        check("A32 방염 아트보드(협의 중) → 협의 중 건수 반영", "협의 중" in pg.inner_text("#barL1"), pg.inner_text("#barL1"))

        # 메모 · 상담 요청
        check("A33 메모 칸 기본 닫힘", pg.locator("#memoWrap").is_hidden() and pg.get_attribute('[data-act="memoToggle"]', "aria-expanded") == "false")
        pg.click('[data-act="memoToggle"]'); time.sleep(0.2)
        pg.fill("#rq", "선반 하나 요청"); time.sleep(0.15)
        for k in ["door", "aircon"]:
            pg.click(f'[data-act="cq"][data-v="{k}"]'); time.sleep(0.12)
        pg.click('[data-act="cq"][data-v="aircon"]'); time.sleep(0.12)
        check("A34 상담 요청 토글 + 메모 유지", pg.input_value("#rq") == "선반 하나 요청" and pg.get_attribute('[data-act="cq"][data-v="door"]', "aria-pressed") == "true")

        # 최종 상태: 2단 투톤 · 하단 블랙
        pg.click('[data-act="fin"][data-v="art"]'); time.sleep(0.15)
        pg.click('[data-act="low"][data-v="black"]'); time.sleep(0.15)
        check("A35 최종: 02 투톤 기본 포함(+0원) · 추가금 +510,000원 · 협의 중 1건(방염) · 최종 3,710,000원",
              "+510,000원" in pg.inner_text("#barL1").replace(" ", "") and "협의 중 1건" in pg.inner_text("#barL1")
              and "시그니처" not in pg.inner_text("#barL1")
              and f"{SAMPLE_AMT + 510000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))
        bar_bg = pg.evaluate("getComputedStyle(document.querySelector('#bar')).backgroundColor")
        check("A36 하단 바 — 딥 네이비 · fixed · 조합 요약 · '이대로 제작 요청!'",
              bar_bg.startswith("rgba(13, 26, 43") and pg.evaluate("getComputedStyle(document.querySelector('#bar')).position") == "fixed"
              and "02 투톤" in pg.inner_text("#barCombo") and pg.inner_text("#btnDone").strip() == "이대로 제작 요청!", bar_bg)

        aud2 = pg.evaluate(AUDIT_JS)
        check("A37 선택 후에도 잔글씨 0 · 잘림 0 · 넘침 0 · 금액 표기 '원원' 0",
              len(aud2["tiny"]) == 0 and len(aud2["clip"]) == 0 and overflow(pg) == 0 and "원원" not in pg.inner_text("body"),
              json.dumps({"tiny": aud2["tiny"][:3], "clip": aud2["clip"][:3]}, ensure_ascii=False))
        sm2 = pg.evaluate(TAP_JS)
        check("A38 선택 후 터치 44px 미만 0개", len(sm2) == 0, json.dumps(sm2[:4], ensure_ascii=False))
        pg.evaluate("document.querySelector('#requestSection').scrollIntoView(); window.scrollBy(0, -70)")
        time.sleep(0.3)
        pg.screenshot(path=shot("04_390_request.png"))
        pg.evaluate("document.querySelector('#detailSection').scrollIntoView(); window.scrollBy(0, -70)")
        time.sleep(0.3)
        pg.screenshot(path=shot("05_390_detail.png"))

        # 하단 바가 마지막 안내를 가리지 않는지
        pg.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        time.sleep(0.3)
        cov = pg.evaluate("""() => { const b = document.querySelector('#bar').getBoundingClientRect();
            const n = document.querySelector('.inline-note').getBoundingClientRect();
            return { barTop: Math.round(b.top), noteBottom: Math.round(n.bottom) }; }""")
        check("A39 하단 바가 본문 마지막 안내를 가리지 않음", cov["noteBottom"] <= cov["barTop"] + 1, json.dumps(cov))

        # ---- 3D 임베드 ----
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView(); window.scrollBy(0, -70)")
        time.sleep(0.25)
        pg.click('[data-pv="3d"]')
        try:
            pg.wait_for_selector(".pv-3d.is-ready", timeout=45000)
            ready = True
        except Exception:
            ready = False
        time.sleep(0.8)
        fr = frame_beo(pg)
        st = state_of(fr) if fr else None
        check("A40 3D로 돌려 보기 → configurator-beta?embed=1&exact=1&view=cut 로드", ready and st is not None and "embed=1" in fr.url and "exact=1" in fr.url,
              (fr.url[:110] if fr else "no frame"))
        check("A41 3D — 1,300×2,000 실제 비율(1,500 보정 0) · 높이 1,750 미리보기 · cut 뷰",
              bool(st) and st["w"] == 1300 and st["d"] == 2000 and st["view"] == "cut" and st["hp"] is not None,
              json.dumps(st, ensure_ascii=False)[:180] if st else "")
        lmode = fr.evaluate("({lamp: __beo.state.lampMode, st: (window.__cfgLampState ? window.__cfgLampState().mode : null)})") if fr else {}
        check("A41b 3D 저층 공간 — 조명 스위치 '중앙등만'(원형 직부등 1구) 고정 · 상부 매립등 꺼짐",
              bool(lmode) and lmode.get("lamp") == "center" and lmode.get("st") in ("center", None), json.dumps(lmode))
        badge = pg.evaluate("""() => { const f = document.querySelector('.pv3d-frame'); const d = f.contentDocument;
            const t = d.getElementById('beoEmbedTitle'), s = d.getElementById('beoEmbedSpec');
            return { t: t ? t.textContent : '', s: s ? s.textContent : '' }; }""")
        check("A42 임베드 뱃지 — 고객명 전용 3D · 1,300 × 2,000 × 1,750 mm",
              CASE_NAME in badge["t"] and "1,300 × 2,000 × 1,750 mm" in badge["s"], json.dumps(badge, ensure_ascii=False))
        # 3D 안에서 옵션 즉시 반영 (새로고침 0)
        pg.evaluate("window.__pvFrameRef = document.querySelector('.pv3d-frame')")
        fr.evaluate("window.__keepMark = (window.__keepMark || 0) + 1")
        pg.click('[data-act="fin"][data-v="off"]'); time.sleep(0.45)
        pg.click('[data-act="ab"][data-v="beige"]'); time.sleep(0.45)
        st2 = state_of(fr)
        same_doc = pg.evaluate("document.querySelector('.pv3d-frame') === window.__pvFrameRef") and fr.evaluate("window.__keepMark") == 1
        check("A43 3D 안에서 아트보드 색 즉시 반영 · iframe 새로고침 0",
              st2["artboard"] == "beige" and st2["tone"] == "off" and same_doc,
              json.dumps({k: st2[k] for k in ("tone", "artboard")}, ensure_ascii=False) + f" sameDoc={same_doc}")
        # 3D 뷰 드래그 회전 (미리보기 카드를 화면 가운데로 다시 올린 뒤)
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'center'})")
        time.sleep(0.8)
        box = pg.evaluate("""() => { const f = document.querySelector('.pv3d-frame'); const r = f.getBoundingClientRect();
            return { x: r.left, y: r.top, w: r.width, h: r.height }; }""")
        c0 = fr.evaluate("({theta:__beo.cam.theta, phi:__beo.cam.phi, r:__beo.cam.r})")
        cx, cy = box["x"] + box["w"] / 2, box["y"] + box["h"] / 2
        pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 60, cy + 12, steps=6); pg.mouse.up()
        time.sleep(0.35)
        c1 = fr.evaluate("({theta:__beo.cam.theta, phi:__beo.cam.phi, r:__beo.cam.r})")
        check("A44 3D 뷰 드래그 회전 동작", abs(c1["theta"] - c0["theta"]) > 0.05 or abs(c1["phi"] - c0["phi"]) > 0.02,
              f'{c0} -> {c1}')
        pg.screenshot(path=shot("06_390_3d.png"))
        check("A45 3D 상태 콘솔 오류 0 · 넘침 0 · iframe 1개", not errs and overflow(pg) == 0 and pg.locator("iframe").count() == 1, str(errs[:2]))
        # 2D 왕복 — iframe 유지
        pg.click('[data-pv="2d"]'); time.sleep(0.25)
        pg.click('[data-pv="3d"]'); time.sleep(0.35)
        check("A46 2D ↔ 3D 왕복 — 재로딩 없이 1개 유지", pg.locator(".pv3d-frame").count() == 1 and pg.evaluate("document.querySelectorAll('.pv3d-frame').length") == 1)
        pg.click('[data-pv="2d"]'); time.sleep(0.2)

        # 최종 상태 복원(2단 투톤 · 상단 연베이지 · 하단 블랙 · 방염 유지 · 시창 800×800 좌측 · 프로젝트 600 · 레일등 · 6500 · 화이트 파인)
        pg.click('[data-act="fin"][data-v="art"]')
        pg.click('[data-act="low"][data-v="black"]')
        time.sleep(0.2)
        check("A47 3D 이후에도 상태 유지(최종 3,710,000원)",
              f"{SAMPLE_AMT + 510000:,}원" in pg.inner_text("#barL2") and pg.get_attribute("#previewSvg", "data-fin") == "art",
              pg.inner_text("#barL2"))

        # ---- 최종 확인 시트(명품 명세서) ----
        pg.click("#btnDone")
        time.sleep(0.6)
        sheet_txt_raw = pg.inner_text("#sheetIn")
        sheet_txt = norm(sheet_txt_raw)
        check("A48 '이대로 제작 요청!' → 최종 확인 시트(네이비 헤더 · 명세서)",
              pg.is_visible("#sheet") and "이대로 제작 요청할까요?" in sheet_txt and pg.locator(".sheet-top").count() == 1
              and pg.evaluate("getComputedStyle(document.querySelector('.sheet-top')).backgroundColor") == "rgb(16, 31, 51)",
              sheet_txt[:80].replace("\n", " / "))
        need = ["02 투톤 · 상·하 아트보드 (상단 연베이지 · 하단 블랙)", "정면 · 좌측 구석 · 우경첩 · 문 폭 600 ㎜", "시창 800×800 · 좌측 벽",
                "천장 프로젝트창 600×600", "화이트 파인", "원형 직부등 1구 · 주광색 6500K", "방염 아트보드", "방음도어 추가 1짝", "선반 하나 요청"]
        miss = [x for x in need if x not in sheet_txt]
        check("A49 시트 — 문 위치·경첩·아트보드·마루·원형 직부등·추가 항목 전부",
              not miss, "missing: " + str(miss))
        check("A49b 시트에 COB·레일등 없음 — 저층 공간은 원형 직부등 1구로만 적힌다",
              "COB" not in sheet_txt and "레일등" not in sheet_txt and "저층 공간(외고 1,850㎜ 이하)" in sheet_txt,
              sheet_txt[:0] + str([x for x in ("COB", "레일등") if x in sheet_txt]))
        check("A50 시트 — 금액 명세(계약 3,200,000 · +280,000 · +230,000 · 협의 중 · 최종 3,710,000원) · 602 없음",
              all(x in sheet_txt for x in [f"{SAMPLE_AMT:,}원", "+280,000원", "+230,000원", "금액 협의 중", f"{SAMPLE_AMT + 510000:,}원"]) and "602" not in sheet_txt)
        result_url = pg.input_value("#sheetUrl")
        result_url_holder["url"] = result_url
        check("A51 결과 링크 ?r= 생성 · 길이 합리적", "options.html?r=" in result_url and len(result_url) < 1000, f"길이 {len(result_url)}")
        dec = pg.evaluate("""(url) => { const c = BEOOption.decode(new URLSearchParams(new URL(url).search).get('r'));
            return { kind: c.kind, c: c.contract, sel: c.sel, cal: BEOOption.compute(c.contract, c.sel) }; }""", result_url)
        check("A52 ?r= 코드 — 규격·문 폭 600·선택·합계 일치 · 조명은 원형 직부등(slim1)으로만(COB 0)",
              dec["kind"] == "result" and dec["c"]["w"] == 1300 and dec["c"]["d"] == 2000 and dec["c"]["h"] == 1750 and dec["c"]["dw"] == 600
              and dec["sel"]["fin"] == "art" and dec["sel"]["low"] == "black" and dec["sel"]["win"] == "800x800"
              and dec["sel"]["li"] == "slim1" and dec["cal"]["total"] == SAMPLE_AMT + 510000 and dec["cal"]["add"] == 510000
              and any(i["k"] == "li" and "원형 직부등 1구" in i["label"] for i in dec["cal"]["included"]),
              json.dumps({"total": dec["cal"]["total"], "li": dec["sel"]["li"], "inc": dec["cal"]["included"]}, ensure_ascii=False))
        pg.screenshot(path=shot("07_390_sheet_top.png"))
        sb = pg.evaluate("""() => { const s = document.querySelector('#sheetIn'); return { sh: s.scrollHeight, ch: s.clientHeight, top: s.scrollTop }; }""")
        pg.evaluate("document.querySelector('#sheetIn').scrollTo(0, document.querySelector('#sheetIn').scrollHeight / 2)")
        time.sleep(0.25)
        pg.screenshot(path=shot("08_390_sheet_mid.png"))
        pg.evaluate("document.querySelector('#sheetIn').scrollTo(0, document.querySelector('#sheetIn').scrollHeight)")
        time.sleep(0.35)
        reach = pg.evaluate("""() => { const s = document.querySelector('#sheetIn').getBoundingClientRect();
            const a = document.querySelector('#sheetSend').getBoundingClientRect();
            const u = document.querySelector('#sheetUrl').getBoundingClientRect();
            const d = document.querySelector('[data-sheet="close"].btn').getBoundingClientRect();
            return { aTop: Math.round(a.top), aBot: Math.round(a.bottom), dBot: Math.round(d.bottom), sBot: Math.round(s.bottom), vh: window.innerHeight }; }""")
        check("A53 시트 스크롤 가능 · 맨 아래 '문자로 베오방음에 보내기'·'더 고르기' 도달",
              sb["sh"] > sb["ch"] and reach["aTop"] >= 0 and reach["dBot"] <= reach["vh"], json.dumps({**sb, **reach}))
        cbad, crows = contrast_bad(pg, CONTRAST_SHEET)
        check("A54 시트 명도 대비 4.5:1 이상", len(cbad) == 0, json.dumps(cbad[:4], ensure_ascii=False))
        pg.evaluate("document.querySelector('#sheetIn').scrollTo(0, document.querySelector('#sheetIn').scrollHeight)")
        time.sleep(0.2)
        pg.screenshot(path=shot("09_390_sheet_bottom.png"))
        aud_s = pg.evaluate(AUDIT_JS)
        check("A55 시트 잔글씨 0 · 시트 내 가로 넘침 0",
              len(aud_s["tiny"]) == 0 and pg.evaluate("document.querySelector('#sheetIn').scrollWidth - document.querySelector('#sheetIn').clientWidth") == 0,
              json.dumps(aud_s["tiny"][:3], ensure_ascii=False))

        # 시트 닫기 → 포커스 복귀
        pg.click('[data-sheet="close"].btn')
        time.sleep(0.25)
        focus_back = pg.evaluate("document.activeElement && document.activeElement.id")
        check("A56 '더 고르기' → 시트 닫힘 · body 스크롤 복원 · 포커스 #btnDone 복귀",
              pg.locator("#sheet").is_hidden() and pg.evaluate("document.body.style.overflow") == "" and focus_back == "btnDone",
              f"focus={focus_back}")
        pg.click("#btnDone"); time.sleep(0.35)
        f_in = pg.evaluate("document.activeElement && String(document.activeElement.className)")
        pg.keyboard.press("Escape"); time.sleep(0.25)
        check("A57 시트 열림 시 포커스 이동(닫기) · Esc 로 닫힘", "x" in f_in and pg.locator("#sheet").is_hidden(), str(f_in))

        cbad, crows = contrast_bad(pg, CONTRAST_OPTS)
        check("A58 고객 화면 명도 대비 4.5:1 이상", len(cbad) == 0, json.dumps(cbad[:6], ensure_ascii=False))

        # ---- 결과 화면 (?r=) 390 ----
        errs.clear()
        pg.goto(result_url, wait_until="load")
        time.sleep(1.5)
        rtxt = pg.inner_text("main")
        check("A59 결과 화면(?r=) — '제작 요청 완료' · '고르신 옵션표' · 선택·금액 요약",
              all(x in rtxt for x in [CASE_NAME, "고르신 옵션표", "02 투톤 · 상·하 아트보드 (상단 연베이지 · 하단 블랙)", "시창 800×800 · 좌측 벽",
                                      "천장 프로젝트창 600×600", "화이트 파인", "원형 직부등 1구 · 주광색 6500K", "방염 아트보드", "방음도어 추가 1짝", "선반 하나 요청", f"{SAMPLE_AMT + 510000:,}원"])
              and "제작 요청 완료" in pg.inner_text("#sealBadge") and "COB" not in rtxt and "레일등" not in rtxt, rtxt[:100].replace("\n", " / "))
        check("A60 결과 화면 — 버튼 4종(3D · 문자 · 링크 복사 · 다시 수정) · 오류 0 · 넘침 0",
              pg.locator('[data-act="copyResult"]').count() == 1 and pg.locator('[data-act="editAgain"]').count() == 1
              and "3D로 내 부스 보기" in rtxt and "문자로 베오방음에 보내기" in rtxt and not errs and overflow(pg) == 0, str(errs[:2]))
        aud_r = pg.evaluate(AUDIT_JS)
        check("A61 결과 화면 잔글씨 0 · 잘림 0", len(aud_r["tiny"]) == 0 and len(aud_r["clip"]) == 0, json.dumps(aud_r["tiny"][:3] + aud_r["clip"][:3], ensure_ascii=False))
        cbad_r, _ = contrast_bad(pg, CONTRAST_RESULT)
        check("A62 결과 화면 명도 대비 4.5:1 이상", len(cbad_r) == 0, json.dumps(cbad_r[:4], ensure_ascii=False))
        pg.screenshot(path=shot("10_390_result.png"))
        pg.screenshot(path=shot("10_390_result_full.png"), full_page=True)

        # 다시 수정하기 → 편집 복귀
        pg.click('[data-act="editAgain"]')
        time.sleep(0.6)
        check("A63 '선택 다시 수정하기' → ?c= 편집 복귀 · 선택 유지(투톤·+510,000원)",
              "options.html?c=" in pg.url and pg.get_attribute("#previewSvg", "data-fin") == "art"
              and "+510,000원" in pg.inner_text("#barL1").replace(" ", ""), pg.url[:70] + " | " + pg.inner_text("#barL1"))
        ctx.close()

        # =====================================================================
        # B) 820×1180 — 태블릿
        # =====================================================================
        ctx_b = browser.new_context(viewport={"width": 820, "height": 1180}, device_scale_factor=1)
        pb = ctx_b.new_page()
        eb = []
        pb.on("console", lambda m: eb.append(m.text) if m.type == "error" else None)
        pb.on("pageerror", lambda e: eb.append("PAGEERR: " + str(e)))
        pb.goto(base + "options.html?c=" + code, wait_until="load")
        time.sleep(1.6)
        aud_b = pb.evaluate(AUDIT_JS)
        check("B1 820 오류 0 · 넘침 0 · 잔글씨 0 · 잘림 0",
              not eb and overflow(pb) == 0 and len(aud_b["tiny"]) == 0 and len(aud_b["clip"]) == 0,
              json.dumps({"e": eb[:2], "tiny": aud_b["tiny"][:2], "clip": aud_b["clip"][:2]}, ensure_ascii=False))
        check("B2 820 규격 4칸 배치 · 1,300 × 2,000 온전히",
              pb.evaluate("""() => { const cells = Array.from(document.querySelectorAll('.specgrid .spec')); if (cells.length < 4) return false;
                  const ys = new Set(cells.slice(0,4).map(c => Math.round(c.getBoundingClientRect().top))); return ys.size === 1; }""")
              and "1,300 × 2,000" in pb.inner_text(".hero"), "")
        pb.evaluate("window.scrollTo(0, 0)")
        pb.screenshot(path=shot("11_820_top.png"))
        pb.click('[data-pv="3d"]')
        try:
            pb.wait_for_selector(".pv-3d.is-ready", timeout=45000)
            ok_b = True
        except Exception:
            ok_b = False
        frb = frame_beo(pb)
        stb = state_of(frb) if frb else None
        check("B3 820 3D 로드 · 1,300×2,000 실제 비율 · 1,750",
              ok_b and bool(stb) and stb["w"] == 1300 and stb["d"] == 2000 and stb["hp"] is not None, json.dumps(stb, ensure_ascii=False)[:120] if stb else "")
        pb.evaluate("document.querySelector('#pvCard').scrollIntoView()")
        time.sleep(0.5)
        pb.screenshot(path=shot("12_820_3d.png"))
        # 시트 820
        pb.click("#btnDone"); time.sleep(0.6)
        pb.screenshot(path=shot("13_820_sheet.png"))
        check("B4 820 시트 — 중앙 정렬 모달 · 넘침 0 · 오류 0",
              pb.evaluate("getComputedStyle(document.querySelector('#sheet')).alignItems") == "center" and overflow(pb) == 0 and not eb,
              pb.evaluate("getComputedStyle(document.querySelector('#sheet')).alignItems"))
        ctx_b.close()

        # =====================================================================
        # C) 1440×900 — 데스크톱 2단 · sticky 미리보기
        # =====================================================================
        ctx_c = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pc = ctx_c.new_page()
        ec = []
        pc.on("console", lambda m: ec.append(m.text) if m.type == "error" else None)
        pc.on("pageerror", lambda e: ec.append("PAGEERR: " + str(e)))
        pc.goto(base + "options.html?c=" + code, wait_until="load")
        time.sleep(1.6)
        cols = pc.evaluate("""() => { const a = document.querySelector('.aside').getBoundingClientRect();
            const m = document.querySelector('#mainCol').getBoundingClientRect();
            return { two: m.left > a.right - 1, aw: Math.round(a.width), mw: Math.round(m.width) }; }""")
        aud_c = pc.evaluate(AUDIT_JS)
        check("C1 1440 2단 레이아웃 · 오류 0 · 넘침 0 · 잔글씨 0 · 잘림 0",
              cols["two"] and not ec and overflow(pc) == 0 and len(aud_c["tiny"]) == 0 and len(aud_c["clip"]) == 0,
              json.dumps({"cols": cols, "e": ec[:1], "tiny": aud_c["tiny"][:2], "clip": aud_c["clip"][:2]}, ensure_ascii=False))
        pc.screenshot(path=shot("14_1440_top.png"))
        pc.evaluate("window.scrollTo(0, 1000)")
        time.sleep(0.5)
        sticky = pc.evaluate("""() => { const r = document.querySelector('#pvCard').getBoundingClientRect();
            return { top: Math.round(r.top), bottom: Math.round(r.bottom), vh: window.innerHeight }; }""")
        check("C2 1440 미리보기 카드 sticky — 스크롤해도 상단 고정 · 화면 안에 다 보임",
              abs(sticky["top"] - 70) <= 3 and sticky["bottom"] <= sticky["vh"], json.dumps(sticky))
        rv_c = reveal_state(pc)
        pc.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)
        pc.click('[data-pv="3d"]')
        try:
            pc.wait_for_selector(".pv-3d.is-ready", timeout=45000)
            ok_c = True
        except Exception:
            ok_c = False
        frc = frame_beo(pc)
        stc = state_of(frc) if frc else None
        check("C3 1440 3D — 1,300×2,000 실제 비율 · cut · 오류 0",
              ok_c and bool(stc) and stc["w"] == 1300 and stc["d"] == 2000 and stc["view"] == "cut" and not ec,
              json.dumps({k: (stc or {}).get(k) for k in ("w", "d", "view", "hp")}) if stc else str(ec[:2]))
        time.sleep(0.5)
        pc.screenshot(path=shot("15_1440_3d.png"))
        pc.click("#btnDone"); time.sleep(0.6)
        pc.screenshot(path=shot("16_1440_sheet.png"))
        check("C4 1440 시트 — 중앙 모달 · 넘침 0", pc.evaluate("getComputedStyle(document.querySelector('#sheet')).alignItems") == "center" and overflow(pc) == 0)
        ctx_c.close()

        # =====================================================================
        # D) 360×800 — 최소 폭
        # =====================================================================
        ctx_d = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2)
        pd = ctx_d.new_page()
        ed = []
        pd.on("console", lambda m: ed.append(m.text) if m.type == "error" else None)
        pd.on("pageerror", lambda e: ed.append("PAGEERR: " + str(e)))
        pd.goto(base + "options.html?c=" + code, wait_until="load")
        time.sleep(1.6)
        aud_d = pd.evaluate(AUDIT_JS)
        smd = pd.evaluate(TAP_JS)
        check("D1 360 오류 0 · 넘침 0 · 잔글씨 0 · 잘림 0 · 터치 44px 미만 0",
              not ed and overflow(pd) == 0 and len(aud_d["tiny"]) == 0 and len(aud_d["clip"]) == 0 and len(smd) == 0,
              json.dumps({"e": ed[:1], "tiny": aud_d["tiny"][:2], "clip": aud_d["clip"][:2], "tap": smd[:2]}, ensure_ascii=False))
        pd.screenshot(path=shot("17_360_top.png"))
        pd.click("#btnDone"); time.sleep(0.5)
        pd.evaluate("document.querySelector('#sheetIn').scrollTo(0, document.querySelector('#sheetIn').scrollHeight)")
        time.sleep(0.3)
        rb = pd.evaluate("""() => { const a = document.querySelector('#sheetSend').getBoundingClientRect(); return { top: Math.round(a.top), bot: Math.round(a.bottom), vh: window.innerHeight }; }""")
        check("D2 360 시트 — 맨 아래 전송 버튼 도달", rb["top"] >= 0 and rb["bot"] <= rb["vh"], json.dumps(rb))
        pd.screenshot(path=shot("18_360_sheet.png"))
        ctx_d.close()

        # =====================================================================
        # E) 문 폭 하위 호환 — 시공 개구부 값 602·702 → 600·700
        # =====================================================================
        ctx_e = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pe = ctx_e.new_page()
        ee = []
        pe.on("pageerror", lambda e: ee.append("PAGEERR: " + str(e)))
        for i, (raw, want) in enumerate([(602, "600"), (702, "700"), (802, "800")]):
            pe.goto(base + "options.html?c=" + make_contract(id=f"20261227-DW{raw}", dw=raw), wait_until="load")
            time.sleep(1.1)
            htxt = norm(pe.inner_text(".hero") + "\n" + pe.inner_text("#top"))
            pe.click("#btnDone"); time.sleep(0.4)
            stxt = norm(pe.inner_text("#sheetIn"))
            pe.keyboard.press("Escape"); time.sleep(0.15)
            check(f"E{i+1} 문 폭 dw={raw} → {want} mm 로 표시(시공 개구부 값 누출 0)",
                  f"문 폭 {want} mm" in htxt and f"문 폭 {want} ㎜" in stxt and f"문 폭 {raw}" not in htxt and f"문 폭 {raw}" not in stxt,
                  f"hero/top={'ok' if f'문 폭 {want} mm' in htxt else 'no'} sheet={'ok' if f'문 폭 {want} ㎜' in stxt else 'no'}")
        check("E4 문 폭 하위 호환 중 오류 0", not ee, str(ee[:2]))
        ctx_e.close()

        # =====================================================================
        # F) 입금 전 · 잘못된 링크
        # =====================================================================
        ctx_f = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pf = ctx_f.new_page()
        ef = []
        pf.on("pageerror", lambda e: ef.append("PAGEERR: " + str(e)))
        pf.goto(base + "options.html?c=" + make_contract(id="20261227-UNPAID", dep=0, dd=""), wait_until="load")
        time.sleep(0.5)
        check("F1 입금 전 — 안내 화면 · 하단 바 숨김 · 상단 '입금 확인 전'",
              "아직 입금 확인 전입니다" in pf.inner_text("main") and pf.locator("#bar").is_hidden() and "입금 확인 전" in pf.inner_text("#sealBadge"))
        pf.goto(base + "options.html", wait_until="load"); time.sleep(0.4)
        check("F2 잘못된 링크 — 안내 화면 · 오류 0", "링크를 확인해 주세요" in pf.inner_text("main") and not ef, str(ef[:2]))
        ctx_f.close()

        # =====================================================================
        # G) 저층 공간 조명 규칙 — 경계값 · 계약 포함 레일등 · 일반 높이 무회귀
        # =====================================================================
        ctx_g = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg_g = ctx_g.new_page()
        eg = []
        pg_g.on("console", lambda m: eg.append(m.text) if m.type == "error" else None)
        pg_g.on("pageerror", lambda e: eg.append("PAGEERR: " + str(e)))
        for i, (hh, want_slim) in enumerate([(1840, True), (1850, True), (1860, False), (2280, False)]):
            pg_g.goto(base + "options.html?c=" + make_contract(id=f"20261227-H{hh}", h=hh, w=2000, d=2000), wait_until="load")
            time.sleep(0.9)
            r = pg_g.evaluate("""() => ({ acts: document.querySelectorAll('#detailSection [data-act=\"li\"]').length,
                li: document.querySelector('#previewSvg').getAttribute('data-li'),
                note: !!document.querySelector('#lowLightNote'),
                slimCard: Array.from(document.querySelectorAll('#detailSection .opt')).some(o => /원형 직부등 1구/.test(o.innerText) && o.getAttribute('aria-pressed') === 'true') })""")
            if want_slim:
                ok = r["acts"] == 0 and r["li"] == "slim1" and r["note"] and r["slimCard"]
            else:
                ok = r["acts"] == 3 and r["li"] != "slim1" and not r["note"] and not r["slimCard"]
            check(f"G{i+1} 외고 {hh:,}㎜ → " + ("원형 직부등 1구 고정(COB·레일 잠금)" if want_slim else "일반 조명 3종 선택 가능(무회귀)"), ok, json.dumps(r, ensure_ascii=False))
        # 일반 높이 — 레일등 선택 가능 · 시트에 레일등
        pg_g.goto(base + "options.html?c=" + make_contract(id="20261227-STD", g="single", w=2000, d=2000, h=2280, dw=700), wait_until="load")
        time.sleep(0.9)
        pg_g.click('[data-act="li"][data-v="rail"]'); time.sleep(0.2)
        lbl0 = pg_g.inner_text('#detailSection')
        pg_g.click("#btnDone"); time.sleep(0.4)
        st_g = pg_g.inner_text("#sheetIn")
        pg_g.keyboard.press("Escape"); time.sleep(0.15)
        check("G5 일반 높이(2,280) — 레일등 선택 동작 · 시트에 '레일등 · 중앙등 주백색 4000K' · 원형 직부등 없음",
              pg_g.get_attribute("#previewSvg", "data-li") == "rail" and "레일등 · 중앙등 주백색 4000K" in st_g and "원형 직부등" not in st_g
              and "선택 불가" not in lbl0, st_g[:0] + "ok" if "레일등 · 중앙등" in st_g else st_g[:120].replace("\n", " "))
        # 저층 공간 계약에 레일등이 '계약 포함'으로 들어 있어도 원형 직부등으로 고정 · COB 미노출
        inc_rail = make_contract(id="20261227-LOWINC", i={"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": "rail"})
        pg_g.goto(base + "options.html?c=" + inc_rail, wait_until="load")
        time.sleep(0.9)
        hero_g = pg_g.inner_text(".hero")
        pg_g.click("#btnDone"); time.sleep(0.4)
        st_g2 = pg_g.inner_text("#sheetIn")
        url_g = pg_g.input_value("#sheetUrl")
        pg_g.keyboard.press("Escape"); time.sleep(0.15)
        res_g = pg_g.evaluate("""(url) => { const d = BEOOption.decode(new URLSearchParams(new URL(url).search).get('r'));
            const cal = BEOOption.compute(d.contract, d.sel);
            return { li: d.sel.li, inc: cal.included, desc: BEOOption.describe(d.contract, d.sel),
                     sim: BEOOption.simShareCode(d.contract, d.sel), memo: BEOOption.finalMemoText(d.contract, d.sel, 'https://beosoundproof.com/') }; }""", url_g)
        sim_dec = pg_g.evaluate("""(code) => { try { const t = String(code).replace(/-/g,'+').replace(/_/g,'/'); const bin = atob(t + '='.repeat((4 - t.length % 4) % 4)); const arr = JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, c => c.charCodeAt(0)))); return { len: arr.length, light: arr[8], lamp: arr[arr.length - 1] }; } catch(e) { return { err: String(e) }; } }""", res_g["sim"])
        memo_li = [x for x in res_g["desc"] if x["k"] == "li"]
        check("G6 저층 + 계약 포함 레일등 → 원형 직부등 1구 고정 · COB/레일등이 명세서·페이로드·요약에 0",
              res_g["li"] == "slim1" and "원형 직부등 1구" in memo_li[0]["value"] and "COB" not in st_g2 and "레일등" not in st_g2
              and "레일등" not in hero_g and "COB" not in hero_g and "원형 직부등 1구" in st_g2
              and all("원형 직부등" in i["label"] for i in res_g["inc"] if i["k"] == "li")
              and "COB" not in res_g["memo"].split("[도면]")[0],
              json.dumps({"li": res_g["li"], "desc": memo_li, "inc": res_g["inc"], "sim": sim_dec}, ensure_ascii=False)[:300])
        check("G7 3D 공유 코드 — 조명 스위치 '중앙등만'(lamp=1) · 상부 매립등 꺼짐", sim_dec.get("lamp") == 1, json.dumps(sim_dec))
        check("G8 저층 규칙 중 콘솔 오류 0 · 390 넘침 0", not eg and overflow(pg_g) == 0, str(eg[:2]))
        ctx_g.close()

        # =====================================================================
        # H) 03 시그니처 가격 정본 — 내경 둘레 2×(inW+inD) · 7,500mm 이하 +120,000원 · 초과분 2m 마다 +30,000원
        # =====================================================================
        ctx_h = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg_h = ctx_h.new_page()
        eh = []
        pg_h.on("console", lambda m: eh.append(m.text) if m.type == "error" else None)
        pg_h.on("pageerror", lambda e: eh.append("PAGEERR: " + str(e)))
        pg_h.goto(base + "options.html?c=" + code, wait_until="load")
        time.sleep(1.0)
        cases = [
            # g, w, d, want_perim, want_amt
            ("single", 1300, 2000, 5720, 120000),
            ("single", 2000, 2000, 7120, 120000),
            ("single", 2100, 2100, 7520, 150000),
            ("single", 2400, 2400, 8720, 150000),
            ("single", 2600, 2600, 9520, 180000),
            ("single", 3000, 3000, 11120, 180000),
            ("single", 3200, 3200, 11920, 210000),
            ("single", 3400, 3400, 12720, 210000),
            ("single", 3600, 3600, 13520, 240000),
            ("single", 4000, 4000, 15120, 240000),
            ("double", 2200, 2400, 7440, 120000),
            ("double", 2600, 2600, 8640, 150000),
            ("plus",   2000, 2000, 6900, 120000),
        ]
        bad_h = []
        for i, (g, w, d, wp, wa) in enumerate(cases):
            r = pg_h.evaluate("""([g,w,d]) => { const c = BEOOption.normalizeContract({ id:'T', n:'t', g, w, d, h:2280, dw:700, amt:3000000, dep:1, dd:'2026-12-28', m:'', i:{} });
                return { p: BEOOption.signaturePerimeter(c), s: BEOOption.signaturePrice(c) }; }""", [g, w, d])
            if r["p"] != wp or r["s"]["amount"] != wa:
                bad_h.append((g, w, d, r))
        check("H1 시그니처 구간 공식 — 내경 둘레 2×(inW+inD) · ≤7,500 +12만 / 초과분 2m마다 +3만 (4,000×4,000 = 15,120mm +240,000원까지 · 전 등급 통일)",
              not bad_h, json.dumps(bad_h[:3], ensure_ascii=False))
        # 2,200×2,400 더블(둘레 7,440mm → +120,000원) UI 확인 — 하단 800 / 상단 1,200 · 03 시그니처 라인
        pg_h.goto(base + "options.html?c=" + make_contract(id="20261228-DB", g="double", w=2200, d=2400, h=2195, dw=700, amt=7500000, dp=3750000, bl=3750000), wait_until="load")
        time.sleep(0.9)
        f_dbl = pg_h.eval_on_selector_all(".fin", "els => els.map(e => e.innerText.replace(/\\n/g,' '))")
        t_dbl = pg_h.inner_text(".fin-tier")
        check("H2 2,200×2,400 더블 — 03 시그니처 +120,000원 · 내경 둘레 7,440mm 표시",
              "+120,000원" in f_dbl[2] and "내경 둘레 7,440mm → +120,000원" in t_dbl, f_dbl[2][:60] + " | " + t_dbl[-50:])
        pg_h.click('[data-act="fin"][data-v="slat"]'); time.sleep(0.25)
        pg_h.click("#btnDone"); time.sleep(0.5)
        sh = norm(pg_h.inner_text("#sheetIn"))
        check("H3 시트 — 03 시그니처 라인(+120,000원 · 내경 둘레 7,440mm · 7,500mm 이하) · 최종 금액 7,620,000원",
              "03 시그니처 · 하단 세로결 800 + 상단 아트보드 1,200" in sh and "+120,000원" in sh
              and "7,620,000원" in sh and "내경 둘레 7,440mm" in sh and "7,500mm 이하" in sh and "원원" not in sh,
              " | ".join(x for x in sh.split("\n") if "시그니처" in x or "7,6" in x)[:200])
        pg_h.keyboard.press("Escape"); time.sleep(0.15)
        # 2,600×2,600 싱글(둘레 9,520mm → +180,000원)
        pg_h.goto(base + "options.html?c=" + make_contract(id="20261228-BIG", g="single", w=2600, d=2600, h=2280, dw=700, amt=5000000, dp=2500000, bl=2500000), wait_until="load")
        time.sleep(0.9)
        t_big = pg_h.inner_text(".fin-tier")
        pg_h.click('[data-act="fin"][data-v="slat"]'); time.sleep(0.25)
        pg_h.click("#btnDone"); time.sleep(0.5)
        sh_big = norm(pg_h.inner_text("#sheetIn"))
        check("H4 2,600×2,600 — 내경 둘레 9,520mm → +180,000원 (9,501~11,500mm 구간) · 최종 5,180,000원",
              "내경 둘레 9,520mm → +180,000원" in t_big and "+180,000원" in sh_big and "9,501~11,500mm" in sh_big and "5,180,000원" in sh_big
              and "원원" not in t_big and "원원" not in sh_big,
              t_big[-60:])
        pg_h.keyboard.press("Escape"); time.sleep(0.15)
        # 01·02는 추가금 0 — 시그니처 라인 없음
        pg_h.click('[data-act="fin"][data-v="art"]'); time.sleep(0.2)
        pg_h.click("#btnDone"); time.sleep(0.45)
        sh_art = norm(pg_h.inner_text("#sheetIn"))
        check("H5 02 투톤 — 기본 포함(+0원) · 시트에 시그니처 추가금 라인 0 · 최종 5,000,000원",
              "시그니처" not in sh_art.split("마감")[1].split("금액 명세")[0] and "+180,000원" not in sh_art and "5,000,000원" in sh_art,
              "ok" if "+180,000원" not in sh_art else sh_art[:120])
        pg_h.keyboard.press("Escape"); time.sleep(0.15)
        check("H6 시그니처 계산 중 콘솔 오류 0", not eh, str(eh[:2]))
        ctx_h.close()

        browser.close()

    srv.shutdown()
    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록:", ", ".join(FAIL))
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"pass": PASS, "fail": FAIL, "shots": args.shots, "root": args.root, "name": CASE_NAME}, f, ensure_ascii=False, indent=1)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
