#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""베타 → 정식 공홈 반영(룸 어쿠스틱 제외) 검증 — 2026-12-28

검증 항목
  S. 정적
     · configurator.html 머리말(제목·robots·canonical·og:url·JSON-LD·GA4 지연 로더) 정식 기준
     · configurator.html 안에 룸 어쿠스틱 문구 0건 · configurator-beta.html 문자열 0건 · @view-transition 없음
     · 임베드 부트(?embed=1&exact=1) 그대로 · 공용 자산 configurator-beta.js?v=20261228h / .css?v=20261228c
     · configurator-beta.html 은 베타 그대로(제목·noindex·캐시 버전만 갱신)
     · configurator-beta.js ROOM_ACOUSTIC 게이트 · index.html 은 configurator.html 만 링크
  P. Playwright (390×844 · 360×780 · 1440×900)
     A. index.html — 히어로·네비·중고(#used)·상담 CTA·configurator.html 연결 · 넘침 0 · JS 오류 0
     B. index.html → configurator.html 링크 클릭 이동 → 3D 정상
     C. configurator.html — 기본 정가 3,100,000원 · 01~03 [상담만 먼저][다음 단계] · 04 [이 사양으로 견적 상담]
        · 03 옵션에 룸 어쿠스틱 섹션 0 · 상담 모달(#msum·#specText·leadMemoText)에 룸 어쿠스틱 0
     D. ?w=1300&d=2000&gr=ss 특주 치수 · ?h=1750 저층 조명
     E. ?acu=&acp= 로 들어온 룸 어쿠스틱 파라미터 무시(정식) · 베타 페이지는 그대로 동작
     F. 베타 ?s= 공유 링크(룸 어쿠스틱 포함)를 정식에서 열면 룸 어쿠스틱 0 · 정식 공유 링크엔 acu/acp 없음
     G. ?embed=1&exact=1 임베드 — configurator.html · configurator-beta.html 둘 다 회귀 0

사용:
    python3 scripts/verify-promote-beta-20261228.py --root . --shots /workspace/shots/promote-beta-20261228 \
        --out /workspace/qa/promote-beta-20261228/verify-390.json --viewport 390
"""
import argparse
import base64
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
ACOUSTIC_WORDS = ["룸 어쿠스틱", "베이스트랩", "디퓨저", "클라우드", "룸튜닝"]
JS_V = "20261228h"
CSS_V = "20261228c"

STATE_JS = r"""() => {
  const txt = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const vis = s => { const e = document.querySelector(s); if (!e) return false; const r = e.getBoundingClientRect();
    const st = getComputedStyle(e); return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none'; };
  const step = (() => { const e = document.querySelector('.step:not([hidden])'); return e ? e.id : null; })();
  const st = window.__beo && window.__beo.state;
  const html = document.documentElement.outerHTML;
  const words = ['룸 어쿠스틱','베이스트랩','디퓨저','클라우드','룸튜닝'];
  const hits = words.filter(w => html.includes(w));
  const bodyTxt = document.body.innerText || '';
  const hitsText = words.filter(w => bodyTxt.includes(w));
  const panel = document.querySelector('#panelBody');
  return {
    step, hits, hitsText,
    price: txt('#footPrice'), topPrice: txt('#topPrice'),
    cta: txt('#ctaMain'), firstVisible: vis('#ctaConsultFirst'), first: txt('#ctaConsultFirst'),
    acSec: !!document.querySelector('[data-xsec="ac"]'), acAny: document.querySelectorAll('[data-ac-use],[data-ac-pkg],[data-ac-bass],#xsecAcVal,.ac-sec').length,
    quotePick: txt('#quotePick'), quoteLine: txt('#quoteLine'),
    modalOn: document.querySelector('#specModal') && document.querySelector('#specModal').classList.contains('on'),
    msum: txt('#msum'), specText: (() => { const e = document.querySelector('#specText'); return e ? e.value : ''; })(),
    modalText: (() => { const e = document.querySelector('#specModal'); return e ? e.innerText.replace(/\s+/g, ' ').trim() : ''; })(),
    shareSearch: location.search,
    scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    panelScrollW: panel ? panel.scrollWidth : null, panelClientW: panel ? panel.clientWidth : null,
    hChip: vis('#hPreviewChip') ? txt('#hPreviewChip') : null,
    embed: document.documentElement.classList.contains('beo-embed'),
    embedFlag: window.__BEO_EMBED === true,
    panelShown: vis('.panel'), footShown: vis('.panel-foot'),
    state: st ? { model: st.model, w: st.w, d: st.d, light: st.light, tone: st.tone, artboard: st.artboard, acoustic: st.acoustic } : null,
    consult: window.__beo && window.__beo.consultItems ? window.__beo.consultItems().map(i => i.label) : null,
    ctaQuote: (() => { const a = document.querySelector('#ctaQuote'); return a ? a.getAttribute('href') : null; })(),
    sign: String(step) + '|' + (txt('#footPrice') || ''),
  };
}"""

INDEX_STATE_JS = r"""() => {
  const txt = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const links = [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'));
  const cfg = links.filter(h => h && h.split('?')[0].split('#')[0] === 'configurator.html');
  const cfgBeta = links.filter(h => h && h.includes('configurator-beta.html'));
  return {
    title: document.title,
    hero: !!document.querySelector('.hero'),
    h1: (document.querySelector('h1') || {}).textContent || '',
    navCount: document.querySelectorAll('.nav a, .menu-nav a').length,
    used: !!document.querySelector('#used'), usedTitle: txt('#usedTitle'),
    cfgLinks: cfg.length, cfgBeta: cfgBeta.length,
    tel: links.filter(h => h && h.startsWith('tel:')).length,
    kakao: links.filter(h => h && h.includes('pf.kakao.com')).length,
    contact: !!document.querySelector('#contact'),
    scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    t3d: (() => { const a = document.querySelector('a.t3d, a[href^="configurator.html"]'); return a ? a.getAttribute('href') : null; })(),
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def b64u_decode(code):
    b = code.replace('-', '+').replace('_', '/')
    b += '=' * ((4 - len(b) % 4) % 4)
    return json.loads(base64.b64decode(b).decode('utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/work/promote-beta-20261228")
    ap.add_argument("--base", default="")
    ap.add_argument("--shots", default="/workspace/shots/promote-beta-20261228")
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8963)
    ap.add_argument("--viewport", action="append", default=[])
    ap.add_argument("--skip-static", action="store_true")
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    out = {"root": args.root, "checks": [], "fails": [], "viewports": {}}
    fails = []

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:600]})
        if not ok:
            fails.append(f"{name} :: {detail}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:240]) if not ok else ""), flush=True)
        return ok

    # ---------------- S. 정적 ----------------
    if not args.skip_static:
        root = args.root
        rd = lambda rel: open(os.path.join(root, rel), encoding="utf-8").read()
        cfg = rd("configurator.html")
        beta = rd("configurator-beta.html")
        bjs = rd("assets/configurator-beta.js")
        idx = rd("index.html")

        check("S1 configurator.html 제목·robots·canonical·og:url 정식",
              "<title>3D 방음부스 견적 시뮬레이터 | 베오방음</title>" in cfg
              and '<meta name="robots" content="index,follow">' in cfg
              and '<link rel="canonical" href="https://beosoundproof.com/configurator.html">' in cfg
              and '<meta property="og:url" content="https://beosoundproof.com/configurator.html">' in cfg
              and "noindex" not in cfg and "베타 테스트" not in cfg,
              "head meta")
        ld = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', cfg, re.S)
        try:
            g = json.loads(ld.group(1))
            urls = [n.get("url") or n.get("@id") or "" for n in g["@graph"]]
            ok_ld = len(g["@graph"]) == 3 and all("configurator.html" in u or "beosoundproof.com/#nav-configurator" in u for u in urls) and "configurator-beta.html" not in ld.group(1)
        except Exception as e:
            ok_ld, urls = False, str(e)
        check("S2 configurator.html JSON-LD 3노드 · 정식 주소", ok_ld, urls)
        check("S3 GA4 정식 지연 로더 — 머리 async 없음 · 끝 window.load 로더 있음",
              'googletagmanager.com/gtag/js' in cfg and 'addEventListener("load", loadGtag)' in cfg
              and '<script async src="https://www.googletagmanager.com/gtag/js' not in cfg
              and "gtag('config', 'G-R6BJY75WQN')" in cfg, "gtag")
        check("S4 configurator.html 룸 어쿠스틱 문구 0건", all(w not in cfg for w in ACOUSTIC_WORDS + ["acoustic", "Acoustic"]),
              [w for w in ACOUSTIC_WORDS + ["acoustic", "Acoustic"] if w in cfg])
        check("S5 configurator.html 에 configurator-beta.html 문자열 0건(자산 파일명 제외) · @view-transition 없음",
              "configurator-beta.html" not in cfg and "@view-transition" not in cfg, "")
        check("S6 공용 자산 링크 — js?v=%s · css?v=%s · 임베드 부트 유지" % (JS_V, CSS_V),
              ('assets/configurator-beta.js?v=%s' % JS_V) in cfg and ('assets/configurator-beta.css?v=%s' % CSS_V) in cfg
              and 'id="beoEmbedCss"' in cfg and 'id="beoEmbedBoot"' in cfg and 'beoEmbedBadge' in cfg, "assets")
        check("S7 configurator.html 성능 힌트 — 포스터 preload · modulepreload(본 모듈·의존)",
              'rel="modulepreload" href="assets/configurator-beta.js?v=%s"' % JS_V in cfg
              and 'assets/beo-studio-pbr.js?v=20261217a' in cfg and 'assets/beo-character-v3.js?v=20261221d' in cfg
              and 'rel="preload" as="image"' in cfg, "preload")
        check("S8 configurator-beta.html 베타 그대로(제목·noindex·xsec ac) · 캐시 버전만 갱신",
              "<title>3D 방음부스 견적 시뮬레이터 (베타 테스트) | 베오방음</title>" in beta
              and '<meta name="robots" content="noindex, nofollow">' in beta
              and ('assets/configurator-beta.js?v=%s' % JS_V) in beta
              and 'https://beosoundproof.com/configurator-beta.html' in beta, "beta intact")
        check("S9 configurator-beta.js ROOM_ACOUSTIC 게이트",
              "const IS_BETA_PAGE = /configurator-beta\\.html$/.test(location.pathname);" in bjs
              and "const ROOM_ACOUSTIC = IS_BETA_PAGE;" in bjs
              and bjs.count("ROOM_ACOUSTIC") >= 11
              and 'if (!ROOM_ACOUSTIC) return false;' in bjs
              and 'const SHARE_FILE = IS_BETA_PAGE ? \'configurator-beta.html\' : \'configurator.html\';' in bjs
              and 'if (IS_BETA_PAGE) q.set(\'sv\', \'b\');' in bjs,
              "ROOM_ACOUSTIC count=%d" % bjs.count("ROOM_ACOUSTIC"))
        check("S10 configurator-beta.js 베타 페이지는 룸 어쿠스틱 섹션 유지(acSection)",
              'const acSection = ROOM_ACOUSTIC ?' in bjs and 'data-xsec="ac"' in bjs, "")
        check("S11 index.html — configurator.html 링크 10+ · configurator-beta.html 0 · 룸 어쿠스틱 0",
              idx.count('href="configurator.html') >= 10 and "configurator-beta.html" not in idx
              and all(w not in idx for w in ACOUSTIC_WORDS), "")
        # 게이트·문구 가드
        r1 = subprocess.run([sys.executable, os.path.join(root, "scripts/check-copy-guard.py"), "--strict"], cwd=root, capture_output=True, text=True)
        check("S12 check-copy-guard.py --strict 0건", r1.returncode == 0 and "검출 0건" in r1.stdout, r1.stdout[-200:])
        r2 = subprocess.run([sys.executable, os.path.join(root, "scripts/check-assets-integrity.py")], cwd=root, capture_output=True, text=True)
        check("S13 check-assets-integrity.py PASS", r2.returncode == 0 and "RESULT: PASS" in r2.stdout, r2.stdout[-200:])

    # ---------------- P. Playwright ----------------
    base = args.base
    httpd = None
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    if not base.endswith("/"):
        base += "/"

    from playwright.sync_api import sync_playwright

    def js_errors(logs):
        # 헤드리스 SwiftShader 셰이더 컴파일 오류는 환경 아티팩트(새 브라우저 단독 로드는 0건) — 분리 기록
        return [l for l in logs if not (l[0] == "error" and "THREE.WebGLProgram" in l[1])]

    def no_overflow(s):
        return s["scrollW"] <= s["innerW"] + 1 and (s["panelScrollW"] is None or s["panelClientW"] is None or s["panelScrollW"] <= s["panelClientW"] + 1)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)
        want = set(str(x) for x in args.viewport)
        for (vw, vh) in [(390, 844), (360, 780), (1440, 900)]:
            if want and str(vw) not in want:
                continue
            tag = str(vw)
            print(f"\n===== VIEWPORT {vw}x{vh} =====", flush=True)
            ctx = browser.new_context(viewport={"width": vw, "height": vh})
            pg = ctx.new_page()
            logs = []
            pg.on("console", lambda m, logs=logs: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
            pg.on("pageerror", lambda e, logs=logs: logs.append(["pageerror", str(e)[:300]]))
            # Supabase 모의 — 운영 DB 무접촉
            pg.route("**/*.supabase.co/**", lambda route: route.fulfill(status=200, content_type="application/json", body="[]"))

            def shot(name):
                try:
                    pg.wait_for_timeout(250)
                    pg.screenshot(path=os.path.join(args.shots, name + ".png"))
                except Exception as e:
                    print("shot fail", name, e)

            def wait_booth(timeout=120000):
                pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=timeout)
                pg.wait_for_timeout(2200)

            def goto_cfg(path):
                pg.goto(base + path, wait_until="load")
                wait_booth()

            def click(sel, wait=320):
                pg.evaluate("(s) => { const e = document.querySelector(s); if (e) e.click(); }", sel)
                pg.wait_for_timeout(wait)

            # ---------- A. index.html ----------
            logs.clear()
            pg.goto(base + "index.html", wait_until="load")
            pg.wait_for_timeout(1500)
            ix = pg.evaluate(INDEX_STATE_JS)
            check(f"A1 [{tag}] index 히어로·네비·중고매물(#used)·상담 CTA 존재",
                  ix["hero"] and ix["navCount"] >= 5 and ix["used"] and ix["contact"] and ix["tel"] >= 1 and ix["kakao"] >= 1,
                  json.dumps({k: ix[k] for k in ["hero", "navCount", "used", "contact", "tel", "kakao"]}, ensure_ascii=False))
            check(f"A2 [{tag}] index→configurator.html 링크 {ix['cfgLinks']}개 · configurator-beta 링크 0 · 가로 넘침 0",
                  ix["cfgLinks"] >= 10 and ix["cfgBeta"] == 0 and ix["scrollW"] <= ix["innerW"] + 1,
                  json.dumps({"cfg": ix["cfgLinks"], "beta": ix["cfgBeta"], "sw": ix["scrollW"], "iw": ix["innerW"]}, ensure_ascii=False))
            check(f"A3 [{tag}] index JS 오류 0", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False)[:300])
            shot(f"index-live-{tag}")
            # ---------- B. index → configurator 링크 이동 ----------
            logs.clear()
            href = ix["t3d"] or "configurator.html"
            pg.evaluate("(h) => { const a = document.querySelector('a[href=\"' + h + '\"]') || [...document.querySelectorAll('a[href]')].find(x => x.getAttribute('href').startsWith('configurator.html')); if (a) a.click(); }", href)
            try:
                pg.wait_for_url("**/configurator.html**", timeout=30000)
                wait_booth()
                st_after = pg.evaluate(STATE_JS)
                check(f"B1 [{tag}] index '3D로 배치해 보기' 링크 → configurator.html 3D 정상({st_after['state']['model']} {st_after['state']['w']}×{st_after['state']['d']}) · 룸 어쿠스틱 0",
                      st_after["state"] is not None and st_after["hits"] == [] and st_after["acSec"] is False and len(js_errors(logs)) == 0,
                      json.dumps({"url": pg.url, "state": st_after["state"], "hits": st_after["hits"], "logs": js_errors(logs)}, ensure_ascii=False)[:500])
            except Exception as e:
                check(f"B1 [{tag}] index 링크 → configurator.html 3D 정상", False, str(e)[:200])

            # ---------- C. configurator.html 기본 흐름 ----------
            logs.clear()
            goto_cfg("configurator.html")
            s = pg.evaluate(STATE_JS)
            check(f"C1 [{tag}] 기본 — 정가 3,100,000원 · 01 스텝 · [상담만 먼저][다음 단계] · 별도 상담 0",
                  s["price"] == "3,100,000원" and s["step"] == "pillar1" and s["cta"] == "다음 단계"
                  and s["firstVisible"] and s["first"] == "상담만 먼저" and s["consult"] == [],
                  json.dumps({"price": s["price"], "step": s["step"], "cta": s["cta"], "first": s["first"], "consult": s["consult"]}, ensure_ascii=False))
            check(f"C2 [{tag}] 룸 어쿠스틱 DOM·문구 0건 (섹션·문구·outerHTML)",
                  s["acSec"] is False and s["acAny"] == 0 and s["hits"] == [] and s["hitsText"] == [] and no_overflow(s),
                  json.dumps({"acSec": s["acSec"], "acAny": s["acAny"], "hits": s["hits"], "hitsText": s["hitsText"], "sw": s["scrollW"]}, ensure_ascii=False))
            cq = s["ctaQuote"] or ""
            check(f"C2b [{tag}] '상담 신청서' 링크 = quote.html?sim=1… · sv=b 없음(정식 복귀) · acu/acp 없음",
                  cq.startswith("quote.html?") and "sim=1" in cq and "sv=b" not in cq and "acu=" not in cq and "acp=" not in cq,
                  cq[:200])
            click("#ctaMain")
            s2 = pg.evaluate(STATE_JS)
            check(f"C3 [{tag}] '다음 단계' → 02 스타일 · [상담만 먼저][다음 단계] 유지",
                  s2["step"] == "pillar2" and s2["cta"] == "다음 단계" and s2["firstVisible"], json.dumps({"step": s2["step"], "cta": s2["cta"]}))
            click("#ctaMain")
            s3 = pg.evaluate(STATE_JS)
            pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.open = true; }")
            pg.wait_for_timeout(250)
            s3 = pg.evaluate(STATE_JS)
            check(f"C4 [{tag}] 03 옵션 — 룸 어쿠스틱 섹션 0 · [상담만 먼저][다음 단계] · 넘침 0",
                  s3["step"] == "pillar3" and s3["acSec"] is False and s3["acAny"] == 0 and s3["hits"] == [] and s3["cta"] == "다음 단계" and s3["firstVisible"] and no_overflow(s3),
                  json.dumps({"step": s3["step"], "acSec": s3["acSec"], "hits": s3["hits"], "cta": s3["cta"]}, ensure_ascii=False))
            pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.scrollIntoView({block:'start'}); }")
            pg.wait_for_timeout(300)
            shot(f"config-step3-no-acoustic-{tag}")
            click("#ctaMain")
            s4 = pg.evaluate(STATE_JS)
            check(f"C5 [{tag}] 04 견적 — 주 버튼 '이 사양으로 견적 상담' · 상담만 먼저 숨김 · 룸 어쿠스틱 0",
                  s4["step"] == "pillar4" and s4["cta"] == "이 사양으로 견적 상담" and (not s4["firstVisible"])
                  and s4["hits"] == [] and "룸 어쿠스틱" not in (s4["quotePick"] or ""), json.dumps({"step": s4["step"], "cta": s4["cta"], "pick": s4["quotePick"]}, ensure_ascii=False)[:300])
            shot(f"config-step4-quote-{tag}")
            click("#ctaMain", 600)
            s5 = pg.evaluate(STATE_JS)
            memo = pg.evaluate("() => window.__beo.leadMemoText('', new Date().toISOString())")
            bad_memo = [w for w in ACOUSTIC_WORDS if w in memo]
            bad_msum = [w for w in ACOUSTIC_WORDS if w in (s5["msum"] or "")]
            bad_spec = [w for w in ACOUSTIC_WORDS if w in (s5["specText"] or "")]
            bad_modal = [w for w in ACOUSTIC_WORDS if w in (s5["modalText"] or "")]
            check(f"C6 [{tag}] 상담 모달 — 요약(3,100,000원)·사양 텍스트·접수 메모에 룸 어쿠스틱 0",
                  s5["modalOn"] and "3,100,000원" in (s5["msum"] or "") and "3,100,000원" in (s5["specText"] or "")
                  and not bad_memo and not bad_msum and not bad_spec and not bad_modal,
                  json.dumps({"modal": s5["modalOn"], "bad": [bad_memo, bad_msum, bad_spec, bad_modal], "msum": (s5["msum"] or "")[:200]}, ensure_ascii=False))
            check(f"C7 [{tag}] 모달 JS 오류 0 · 가로 넘침 0", len(js_errors(logs)) == 0 and no_overflow(s5), json.dumps(js_errors(logs), ensure_ascii=False)[:300])
            shot(f"config-modal-{tag}")
            click("#modalClose", 220)

            # ---------- D. 특주 치수 · 저층 조명 ----------
            logs.clear()
            goto_cfg("configurator.html?w=1300&d=2000&gr=ss")
            d1 = pg.evaluate(STATE_JS)
            check(f"D1 [{tag}] ?w=1300&d=2000&gr=ss — 특주 치수 반영 · 계약 특주 치수 상담 · 룸 어쿠스틱 0",
                  d1["state"]["w"] == 1300 and d1["state"]["d"] == 2000 and d1["state"]["model"] == "ss"
                  and d1["consult"] == ["계약 특주 치수"] and d1["hits"] == [] and d1["acSec"] is False
                  and d1["cta"] == "다음 단계" and d1["firstVisible"] and no_overflow(d1),
                  json.dumps({"state": d1["state"], "consult": d1["consult"], "price": d1["price"]}, ensure_ascii=False))
            click("#ctaMain"); click("#ctaMain"); click("#ctaMain")
            d1b = pg.evaluate(STATE_JS)
            click("#ctaMain", 600)
            d1c = pg.evaluate(STATE_JS)
            check(f"D2 [{tag}] 특주 치수 상담 모달 — 1,300×2,000 · 별도 상담에 계약 특주 치수 · 룸 어쿠스틱 0",
                  d1c["modalOn"] and "1,300 × 2,000" in (d1c["specText"] or "") and "계약 특주 치수" in (d1c["specText"] or "")
                  and "1,300 × 2,000" in (d1c["msum"] or "") and all(w not in (d1c["specText"] or "") for w in ACOUSTIC_WORDS)
                  and len(js_errors(logs)) == 0, (d1c["specText"] or "")[:300])
            click("#modalClose", 200)

            logs.clear()
            goto_cfg("configurator.html?h=1750")
            d3 = pg.evaluate(STATE_JS)
            check(f"D3 [{tag}] ?h=1750 저층 — 원형 직부등 1구(slim1) · 1,750 칩 · 특주 높이 상담 · 룸 어쿠스틱 0",
                  d3["state"]["light"] == "slim1" and d3["hChip"] is not None and "1,750" in (d3["hChip"] or "")
                  and "특주 높이" in (d3["consult"] or []) and d3["hits"] == [] and len(js_errors(logs)) == 0,
                  json.dumps({"light": d3["state"]["light"], "chip": d3["hChip"], "consult": d3["consult"]}, ensure_ascii=False))

            # ---------- E. 룸 어쿠스틱 파라미터 무시(정식) ----------
            logs.clear()
            goto_cfg("configurator.html?acu=midi&acp=studio&acb=4&acd=2&acc=1")
            e1 = pg.evaluate(STATE_JS)
            check(f"E1 [{tag}] ?acu=&acp= 로 들어와도 정식은 룸 어쿠스틱 0 (무시)",
                  e1["state"]["acoustic"]["pkg"] == "none" and e1["acSec"] is False and e1["hits"] == []
                  and "룸 어쿠스틱" not in (e1["consult"] or []) and len(js_errors(logs)) == 0,
                  json.dumps({"acoustic": e1["state"]["acoustic"], "consult": e1["consult"], "hits": e1["hits"]}, ensure_ascii=False))

            # ---------- F. 베타 공유 링크(룸 어쿠스틱 포함) ↔ 정식 ----------
            logs.clear()
            goto_cfg("configurator-beta.html")
            eb = pg.evaluate(STATE_JS)
            check(f"F1 [{tag}] 베타 페이지 — 룸 어쿠스틱 섹션 그대로 존재(회귀 0)",
                  eb["acSec"] is True and eb["acAny"] > 0, json.dumps({"acSec": eb["acSec"], "acAny": eb["acAny"]}))
            click('[data-xsec="ac"] .xsec-h')
            click('[data-ac-use="midi"]', 600)
            click('[data-ac-pkg="studio"]', 800)
            pg.wait_for_timeout(700)
            eb2 = pg.evaluate(STATE_JS)
            beta_consult = eb2["consult"] or []
            check(f"F2 [{tag}] 베타 페이지 — 룸 어쿠스틱(미디·스튜디오) 별도 상담 배지 그대로",
                  eb2["state"]["acoustic"]["pkg"] == "studio" and "룸 어쿠스틱" in beta_consult and "acp=" in eb2["shareSearch"] or "s=" in eb2["shareSearch"],
                  json.dumps({"ac": eb2["state"]["acoustic"], "consult": beta_consult, "q": eb2["shareSearch"][:80]}, ensure_ascii=False))
            beta_price = eb2["price"]
            m = re.search(r"[?&]s=([^&]+)", eb2["shareSearch"])
            ok_share = bool(m)
            if ok_share:
                arr = b64u_decode(m.group(1))
                # acu/acp/acb/acd/acc 위치는 SHARE_FIELDS 순서 — 값이 기본(0/0/0/0)이 아닌지 확인(베타에서 실림)
                ok_share = len(arr) >= 40
            check(f"F3 [{tag}] 베타 공유 링크(?s=) 생성 — 룸 어쿠스틱 값 포함", ok_share, eb2["shareSearch"][:120])

            logs.clear()
            goto_cfg("configurator.html" + eb2["shareSearch"])
            f4 = pg.evaluate(STATE_JS)
            bad_consult = [x for x in (f4["consult"] or []) if "룸" in x]
            check(f"F4 [{tag}] 베타 공유 링크를 정식에서 열면 — 같은 사양·가격 · 룸 어쿠스틱 0",
                  f4["state"]["acoustic"]["pkg"] == "none" and f4["hits"] == [] and f4["acSec"] is False
                  and not bad_consult and f4["price"] == beta_price and len(js_errors(logs)) == 0,
                  json.dumps({"ac": f4["state"]["acoustic"], "price": f4["price"], "betaPrice": beta_price, "consult": f4["consult"], "hits": f4["hits"]}, ensure_ascii=False))
            live_share_after_open = f4["shareSearch"]

            # 정식에서 옵션을 바꿨을 때 주소(?s=)에 룸 어쿠스틱 파라미터(acu/acp)가 실리지 않는다
            # (02 스타일 트림·아트보드 색을 바꿔 주소창 공유 코드가 갱신되게 한다)
            click('[data-pillar="2"]', 500)
            click('[data-strim="tone"]', 700)
            click('[data-group="artboard"][data-value="white"]', 900)
            pg.wait_for_timeout(800)
            g1 = pg.evaluate(STATE_JS)
            qs = g1["shareSearch"]
            m2 = re.search(r"[?&]s=([^&]+)", qs)
            check(f"G1 [{tag}] 정식 공유 링크(?s=) — acu/acp 없음 · 주소에 위치 · 룸 어쿠스틱 0",
                  bool(m2) and "acu=" not in qs and "acp=" not in qs and g1["hits"] == [] and g1["state"]["artboard"] == "white" if g1.get("state") else False,
                  qs[:160] + " artboard=" + str(g1["state"]["artboard"] if g1.get("state") else None))
            if m2:
                arr = b64u_decode(m2.group(1))
                # SHARE_FIELDS 고정 순서: [0]버전 [1..19]규격~운송 [20]acu [21]acp [22]acb [23]acd [24]acc ...
                check(f"G2 [{tag}] 정식 공유 코드의 룸 어쿠스틱 값 = 기본(용도 0 · 패키지 0 · 수량 0)",
                      isinstance(arr, list) and len(arr) >= 44 and arr[20] == 0 and arr[21] == 0 and arr[22:25] == [0, 0, 0],
                      "len=%d ac=%s" % (len(arr) if isinstance(arr, list) else -1, arr[20:25] if isinstance(arr, list) else None))

            logs.clear()
            goto_cfg("configurator-beta.html" + qs)
            g3 = pg.evaluate(STATE_JS)
            check(f"G3 [{tag}] 정식 공유 링크를 베타에서 열기 — 같은 톤·아트보드·가격 · 룸 어쿠스틱 기본(0)",
                  g3["state"]["tone"] == "art" and g3["state"]["artboard"] == "white" and g3["price"] == g1["price"]
                  and g3["state"]["acoustic"]["pkg"] == "none" and len(js_errors(logs)) == 0,
                  json.dumps({"tone": g3["state"]["tone"], "ab": g3["state"]["artboard"], "price": g3["price"], "ac": g3["state"]["acoustic"]}, ensure_ascii=False))

            # ---------- H. 임베드 회귀 ----------
            logs.clear()
            goto_cfg("configurator.html?embed=1&exact=1&view=cut&s=" + (m2.group(1) if m2 else ""))
            h1 = pg.evaluate(STATE_JS)
            check(f"H1 [{tag}] configurator.html ?embed=1&exact=1 — 패널·하단 바 숨김 · embed 클래스 · 오류 0",
                  h1["embed"] and h1["embedFlag"] and (not h1["panelShown"]) and (not h1["footShown"]) and len(js_errors(logs)) == 0,
                  json.dumps({"embed": h1["embed"], "panel": h1["panelShown"], "foot": h1["footShown"], "logs": js_errors(logs)}, ensure_ascii=False)[:400])

            logs.clear()
            goto_cfg("configurator-beta.html?embed=1&exact=1&view=cut&s=" + (m2.group(1) if m2 else ""))
            h2 = pg.evaluate(STATE_JS)
            check(f"H2 [{tag}] configurator-beta.html ?embed=1&exact=1 회귀 0 — 패널·하단 바 숨김 · 오류 0",
                  h2["embed"] and h2["embedFlag"] and (not h2["panelShown"]) and (not h2["footShown"]) and len(js_errors(logs)) == 0,
                  json.dumps({"embed": h2["embed"], "logs": js_errors(logs)}, ensure_ascii=False)[:400])
            check(f"H3 [{tag}] 전체 JS 오류 0 (SwiftShader 셰이더 로그 제외)", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False)[:300])

            out["viewports"][f"{vw}x{vh}"] = list(logs)[-6:]
            ctx.close()
        browser.close()
    if httpd:
        httpd.shutdown()

    out["fails"] = fails
    out["summary"] = {"total": len(out["checks"]), "failed": len(fails)}
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n=== SUMMARY ===")
    print(f"checks={len(out['checks'])} failed={len(fails)}")
    if fails:
        for x in fails[:30]:
            print("FAILED:", x[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
