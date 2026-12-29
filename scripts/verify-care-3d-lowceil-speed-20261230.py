#!/usr/bin/env python3
"""케어센터 3D — 저층(외고 ≤ 1,850mm) 매립등(COB) 구멍 제거 + 로딩 가속 (2026-12-30)

대표님 실기기 제보(2026-12-30 00:06 KST):
  ① 저층(외고 1,800mm)인데 천장에 COB 매립등 구멍이 뚫려 보임
  ② 케어센터 3D 화면 보기 로딩이 여전히 느림

검증(실제 Playwright Chromium · WebGL(swiftshader) · 모의 Supabase — DB 쓰기 0 · 가명 고객A · 1300×2000×1800):
  S) 정적 — lightLayout/buildLights slim 분기 · lightModeKey slim1 · 워밍 디퍼 · embed 중복 재빌드 가드 · 프리로드 · 버전 bump · copy-guard strict · assets integrity
  L) 저층 1,800mm (care-beta → iframe): iframe URL 에 h=1800 · state.light=slim1 · 천장 레이캐스트 구멍 0개(ceilFace 정점 4) ·
     COB 기구 0개 · 중앙 원형 직부등 1구 · 콘솔 에러 0 · 가로 넘침 0
  L2) 저층 천장 클로즈업 스크린샷 + 내부 뷰 스크린샷 (단독 embed URL · 같은 iframe src)
  N) 일반 2,195mm 회귀 — 천장 구멍 2개(COB 2구 자리) · COB 기구 유지 · 클로즈업 스크린샷
  P) 케어 2D SVG 포스터 — 저층은 COB 램프 원(r=4.2) 0개 · 일반은 2개
  T) 로딩 실측(수정 전/후 동일 스크립트) — nav→iframe→DCL→beo:3d-ready→is-ready→opacity 1 (ms) · JSON 저장

사용:
    python3 scripts/verify-care-3d-lowceil-speed-20261230.py --out /workspace/deliverables/2026-12-30-care-3d-lowceil-speed --tag after --runs 3
    (수정 전 트리에서 같은 명령 --tag before 로 돌리면 before-* 산출물이 나옵니다)
"""
import argparse
import base64
import functools
import importlib.util
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _lib in ("/workspace/sysroot/usr/lib/x86_64-linux-gnu", "/workspace/sysroot/lib/x86_64-linux-gnu"):
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")

_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ALLIN)
from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_LOWCEIL_PORT", "8971"))
CASE = {"id": "20261230-LC01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1800, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_code(h):
    c = {"v": 1, "t": "c"}
    c.update(CASE)
    c["h"] = h
    return b64u(c)


# 천장 판 레이캐스트로 '뚫린 구멍'을 기능적으로 셉니다 (2cm 격자 · 위 방향 광선이 천장 판에 안 맞으면 구멍).
CEIL_JS = r"""() => {
  const b = window.__beo, T = b.THREE;
  const face = b.parts.ceilFace;
  if (!face) return { err: 'no ceilFace' };
  const booth = b.booth;
  const scale = booth.scale.y || 1;
  const H = face.position.y;
  const inner = window.__labInner();
  const W = inner.w / 1000, D = inner.d / 1000;
  const rc = new T.Raycaster();
  const o = new T.Vector3(), dir = new T.Vector3(0, 1, 0);
  const step = 0.02;
  let total = 0, miss = 0; const misses = [];
  const y0 = H * scale - 0.05;
  for (let x = -W/2 + 0.03; x <= W/2 - 0.03; x += step){
    for (let z = -D/2 + 0.03; z <= D/2 - 0.03; z += step){
      o.set(x, y0, z); rc.set(o, dir);
      const hit = rc.intersectObject(face, false);
      total++;
      if (!hit.length){ miss++; if (misses.length < 600) misses.push([+x.toFixed(3), +z.toFixed(3)]); }
    }
  }
  let cl = [];
  misses.forEach(p => {
    let c = cl.find(c => Math.hypot(c.x - p[0], c.z - p[1]) < 0.12);
    if (!c){ c = { x: p[0], z: p[1], n: 0, sx: 0, sz: 0 }; cl.push(c); }
    c.sx += p[0]; c.sz += p[1]; c.n++;
  });
  cl.forEach(c => { c.cx = +(c.sx / c.n).toFixed(3); c.cz = +(c.sz / c.n).toFixed(3); c.r = +(Math.sqrt(c.n * step * step / Math.PI)).toFixed(3); delete c.sx; delete c.sz; });
  const lg = b.parts.lightGroup;
  const led = b.parts.led;
  let ledMeshes = 0;
  if (led) led.traverse(o => { if (o.isMesh) ledMeshes++; });
  return {
    state: { light: b.state.light, lamp: b.state.lampMode, view: b.state.view },
    hp: window.__beoHeightPreview || null,
    H, scale, W, D,
    ceilVerts: face.geometry.attributes.position.count,
    rayMiss: miss, rayTotal: total, clusters: cl,
    lightGroup: lg ? { visible: lg.visible, children: lg.children.length } : null,
    led: led ? { visible: led.visible, meshes: ledMeshes } : null,
    spots: (typeof window.__cfgSpots === 'number') ? window.__cfgSpots : null
  };
}"""

CEIL_CAM_JS = r"""() => {
  const b = window.__beo;
  b.setView('interior', true);
  const hs = document.getElementById('hsLayer'); if (hs) hs.style.display = 'none';
  const face = b.parts.ceilFace; const H = face.position.y; const scale = b.booth.scale.y || 1;
  const ceilY = H * scale;
  Object.assign(b.camTarget, { theta: 0, phi: 1.78, r: 1.55, tx: 0, ty: ceilY - 0.10, tz: -0.35, fov: 70 });
  Object.assign(b.cam, b.camTarget);
  b.invalidate(3);
}"""

TIMELINE_INIT_PARENT = r"""
(() => {
  window.__pf = { t0: performance.now(), careLoadedAt: null, iframeAt: null, readyMsgAt: null, isReadyAt: null, opacityDoneAt: null };
  addEventListener('message', e => { try { if (e.data && e.data.type === 'beo:3d-ready' && window.__pf.readyMsgAt == null) window.__pf.readyMsgAt = performance.now(); } catch(_){} });
  const iv = setInterval(() => {
    try {
      const pf = window.__pf;
      if (pf.careLoadedAt == null && document.documentElement.getAttribute('data-care-loaded') === '1') pf.careLoadedAt = performance.now();
      if (pf.iframeAt == null && document.querySelector('#aiPv3d iframe')) pf.iframeAt = performance.now();
      const b = document.getElementById('aiPv3d');
      if (b && pf.isReadyAt == null && b.classList.contains('is-ready')) pf.isReadyAt = performance.now();
      if (pf.isReadyAt != null && pf.opacityDoneAt == null) {
        const f = document.querySelector('#aiPv3d iframe');
        if (f && getComputedStyle(f).opacity === '1') pf.opacityDoneAt = performance.now();
      }
    } catch(_){}
  }, 8);
})();
"""

TIMELINE_INIT_FRAME = r"""
(() => {
  window.__frT = { dcl: null, load: null, beoAt: null, clsAt: null, ldOffAt: null };
  document.addEventListener('DOMContentLoaded', () => { window.__frT.dcl = Math.round(performance.now()); });
  addEventListener('load', () => { window.__frT.load = Math.round(performance.now()); });
  (function tick(){
    const t = window.__frT, now = Math.round(performance.now());
    const de = document.documentElement;
    if (t.beoAt == null && window.__beo) t.beoAt = now;
    if (t.clsAt == null && de && de.classList && de.classList.contains('beo-3d-ready')) t.clsAt = now;
    const ld = document.getElementById('stageLoad');
    if (t.ldOffAt == null && ld && ld.classList && ld.classList.contains('off')) t.ldOffAt = now;
    requestAnimationFrame(tick);
  })();
})();
"""


def static_checks():
    cfg = open(os.path.join(ROOT, "assets/configurator-beta.js"), encoding="utf-8").read()
    cbeta = open(os.path.join(ROOT, "configurator-beta.html"), encoding="utf-8").read()
    cmain = open(os.path.join(ROOT, "configurator.html"), encoding="utf-8").read()
    care = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    css = open(os.path.join(ROOT, "assets/care-allin.css"), encoding="utf-8").read()

    m = re.search(r"function lightLayout\(slatName\)\{(.*?)\n  if \(state\.light === 'rail_u'\)", cfg, re.S)
    body = m.group(1) if m else ""
    check("S1 lightLayout — 저층/슬림 분기가 COB 경로보다 먼저: mode 'slim' · cobHoles: [] · cobs: [] (천장 매립 홀 0)",
          bool(m) and "lowCeilOn() || state.light === 'slim1'" in body and "mode:'slim'" in body
          and "cobHoles: []" in body and "cobs: []" in body, body.strip().replace("\n", " ")[:130])
    m2 = re.search(r"function buildLights\(plan\)\{(.*?)const warm = lightColor\(\);", cfg, re.S)
    b2 = m2.group(1) if m2 else ""
    check("S2 buildLights — plan.mode 'slim' 분기: COB 기구 없이 중앙등(attachCentralLed)만 · lightAnchor 중앙",
          "plan.mode === 'slim'" in b2 and "attachCentralLed()" in b2 and "centralLedOffset()" in b2,
          b2.strip().replace("\n", " ")[-110:])
    check("S3 lightModeKey — slim1 은 'slim1' 변형 키(COB 변형으로 묶지 않음)",
          "state.light === 'slim1' ? 'slim1' : 'cob4000'" in cfg)
    m3 = re.search(r"function warmLightModes\(\)\{(.*?)\n  const cur = lightModeKey", cfg, re.S)
    b3 = m3.group(1) if m3 else ""
    check("S4 warmLightModes — 저층(lowCeilOn)은 예열할 다른 조명 모드가 없어 즉시 반환 · scheduleLightWarmup 도 저층 skip",
          "if (lowCeilOn()) return;" in b3 and "if (lowCeilOn()) return;\n  const delay = isEmbedView() ? 6000 : 1500;" in cfg)
    check("S5 embed 워밍 디퍼 — scheduleLightWarmup 6000ms · warmOptionTextures 4200ms + 320ms 간격 · bgPrewarm 4500ms (isEmbedView)",
          "isEmbedView() ? 6000 : 1500" in cfg and "embed ? 4200 : 1200" in cfg
          and "setTimeout(next, 320); return;" in cfg and "if (isEmbedView()) setTimeout(warmStart, 4500); else warmStart();" in cfg)
    check("S6 embed applyPayload — renderSig 비교로 값이 그대로면 rebuild/invalidate 생략(중복 재빌드 0) · onBeoReady exactDims 도 치수가 같으면 재빌드 생략",
          "function renderSig()" in cbeta and "if (renderSig() !== sigBefore){" in cbeta
          and "exactDims && (v.state.w !== exactDims.w || v.state.d !== exactDims.d)" in cbeta)
    check("S7 configurator-beta.html — 머리 modulepreload(configurator-beta.js) 추가 · ?v=20261230a",
          '<link rel="modulepreload" href="assets/configurator-beta.js?v=20261230a">' in cbeta
          and cbeta.count('assets/configurator-beta.js?v=20261230a') >= 2 and "v=20261228n" not in cbeta)
    check("S8 configurator.html — 같은 모듈 버전 bump (v=20261230a)",
          'assets/configurator-beta.js?v=20261230a' in cmain and "v=20261228n" not in cmain)
    check("S9 care-beta.html — 도면 iframe 지연 로드(blueprint.html 768KB 가 3D 로딩 대역폭을 뺏지 않게): data-src + __beoPlanStart + beo:3d-ready/IntersectionObserver/15초 트리거 · care-allin.css v=20261230a",
          'id="planFrame"' in care and 'data-src="' in care and "window.__beoPlanStart = startLoad;" in care
          and 'e.data.type === "beo:3d-ready"' in care and "IntersectionObserver" in care and "setTimeout(planStart, 15000);" in care
          and "care-allin.css?v=20261230a" in care
          and 'box.className = "plan-body client-bp is-loading";' in care)
    check("S10 care-allin.css — .aipv-3d 배경색 크로스페이드(transition background-color .32s) — 포스터→3D 자연 전환",
          "transition:background-color .32s ease" in css)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "check-copy-guard.py"), "--group", "strict", "--strict"],
                           cwd=ROOT, capture_output=True, text=True, timeout=120)
        check("S11 copy-guard --group strict --strict — 검출 0건 · exit 0", r.returncode == 0,
              (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or [""])[-1][:140])
    except Exception as e:
        check("S11 copy-guard --group strict --strict — 검출 0건 · exit 0", False, str(e)[:120])
    try:
        r2 = subprocess.run([sys.executable, os.path.join(HERE, "check-assets-integrity.py")],
                            cwd=ROOT, capture_output=True, text=True, timeout=120)
        check("S12 check-assets-integrity.py — PASS", r2.returncode == 0,
              (r2.stdout.strip().splitlines() or r2.stderr.strip().splitlines() or [""])[-1][:140])
    except Exception as e:
        check("S12 check-assets-integrity.py — PASS", False, str(e)[:120])


def new_mock_ctx(browser, vw, vh, extra_init=None):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2, has_touch=True, is_mobile=True,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    if extra_init:
        ctx.add_init_script(extra_init)
    ctx.add_init_script(ALLIN.INIT_JS)
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.route("**/*", ALLIN.make_route(rec))
    return ctx, pg, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None, help="검증 대상 저장소 루트(기본: 이 스크립트의 부모)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", default="after")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--skip-static", action="store_true")
    args = ap.parse_args()
    global ROOT
    if args.root:
        ROOT = os.path.abspath(args.root)
    os.makedirs(args.out, exist_ok=True)
    os.chdir(ROOT)
    tag = args.tag
    shot = lambda n: os.path.join(args.out, f"{tag}-{n}")

    if not args.skip_static:
        static_checks()

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = ALLIN.Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    url_low = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + contract_code(1800) + "&p4=" + ALLIN.CASE_P4
    url_norm = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + contract_code(2195) + "&p4=" + ALLIN.CASE_P4
    results = {"tag": tag, "root": ROOT, "low": {}, "normal": {}, "careShots": {}, "profile": []}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ---------- L) 저층 1,800 care-beta 경로 ----------
            ctx, pg, rec = new_mock_ctx(browser, 390, 844)
            pg.goto(url_low, wait_until="load")
            pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pg.wait_for_selector("#aiPv3d iframe", timeout=6000)
            src_low = pg.get_attribute("#aiPv3d iframe", "src")
            ok, _ = ALLIN.wait_until(lambda: pg.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 60, step=0.05)
            time.sleep(0.7)
            fr = pg.frame(url=lambda u: "configurator-beta.html" in u)
            low = fr.evaluate(CEIL_JS) if fr else {"err": "no frame"}
            low["h_param_in_src"] = ("&h=1800" in src_low) or ("?h=1800" in src_low)
            low["ok_ready"] = ok
            low["care_errors"] = rec["console"][:3] + rec["pageerror"][:3]
            low["plan"] = pg.evaluate("""() => { const f = document.getElementById('planFrame');
                const d = f ? (f.contentDocument || (f.contentWindow && f.contentWindow.document)) : null;
                return { has: !!f, src: f ? (f.getAttribute('src') || '') : '', dataSrc: f ? (f.getAttribute('data-src') || '') : '',
                         svg: !!(d && d.querySelector('svg[data-bp-client-sheet]')), boxCls: (document.getElementById('planBox') || {}).className || '' }; }""")
            low["poster"] = pg.evaluate("""() => { const w = document.getElementById('aiPvWrap'); const h = w ? w.innerHTML : '';
                return { hasSvg: !!document.querySelector('#aiPvWrap svg'), cobLamps: (h.match(/r="4\\.2"/g) || []).length, len: h.length }; }""")
            # L8 측정: 옵션 변경(아트보드 블랙)을 postMessage 로 보내 재빌드 경로에서도 저층 구멍 0 유지 확인
            try:
                fr.evaluate("""() => { window.postMessage({ type: 'beo:apply-option', payload: { mainColor: 'black' } }, location.origin); }""")
                ok_ch, _ = ALLIN.wait_until(lambda: fr.evaluate("() => window.__beo && window.__beo.state.artboard === 'black'"), 20, step=0.2)
                time.sleep(0.5)
                low["afterChange"] = fr.evaluate(CEIL_JS)
                low["afterChange"]["ok_changed"] = ok_ch
            except Exception as e:
                low["afterChange"] = {"err": str(e)[:120]}
            results["low"] = low
            pg.screenshot(path=shot("care-390-ready.png"))
            # 게이트 탭 → 3D 조작 상태 화면
            try:
                pg.locator("#aiPvGate").click(timeout=2000)
                time.sleep(0.8)
                pg.screenshot(path=shot("care-390-live.png"))
                el = pg.query_selector("#aiPvStage")
                if el:
                    el.screenshot(path=shot("care-390-stage-live.png"))
            except Exception as e:
                low["gate_click_err"] = str(e)[:120]
            ctx.close()

            # ---------- L2/N) 단독 embed URL — 천장 클로즈업 ----------
            if fr is None or not src_low:
                print("no iframe src")
            else:
                s_part = src_low.split("s=")[1].split("&")[0] if "s=" in src_low else ""
                embed_low = base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + s_part + "&dw=600&h=1800&nm=" + "%EA%B3%A0%EA%B0%9D" + "A"
                embed_norm = embed_low.replace("&h=1800", "&h=2195")

                def standalone(u, vw=900, vh=1000):
                    recS = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
                    ctxS = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1, timezone_id="Asia/Seoul", locale="ko-KR")
                    pgS = ctxS.new_page()
                    pgS.on("console", lambda m: recS["console"].append(m.text[:300]) if m.type == "error" else None)
                    pgS.on("pageerror", lambda e: recS["pageerror"].append(str(e)[:300]))
                    pgS.route("**/*", ALLIN.make_route(recS))
                    pgS.goto(u, wait_until="load")
                    okS, dtS = ALLIN.wait_until(lambda: pgS.evaluate("() => document.documentElement.classList.contains('beo-3d-ready')"), 60, step=0.05)
                    time.sleep(0.5)
                    return ctxS, pgS, recS, okS, dtS

                ctxS, pgS, recS, okS, _ = standalone(embed_low)
                low2 = pgS.evaluate(CEIL_JS)
                low2["ok_ready"] = okS
                low2["console"] = recS["console"][:3]
                low2["pageerror"] = recS["pageerror"][:3]
                results["low"]["standalone"] = low2
                pgS.evaluate(CEIL_CAM_JS); time.sleep(0.9)
                pgS.screenshot(path=shot("ceiling-lowceil-1800.png"))
                pgS.evaluate("""() => { const b = window.__beo; b.setView('interior', true);
                    const hs = document.getElementById('hsLayer'); if (hs) hs.style.display = 'none'; b.invalidate(3); }""")
                time.sleep(0.8)
                pgS.screenshot(path=shot("interior-lowceil-1800.png"))
                ctxS.close()

                ctxN, pgN, recN, okN, _ = standalone(embed_norm)
                norm = pgN.evaluate(CEIL_JS)
                norm["ok_ready"] = okN
                norm["console"] = recN["console"][:3]
                norm["pageerror"] = recN["pageerror"][:3]
                results["normal"] = norm
                pgN.evaluate(CEIL_CAM_JS); time.sleep(0.9)
                pgN.screenshot(path=shot("ceiling-normal-2195.png"))
                ctxN.close()

                # ---------- P) 케어 2D SVG 포스터 (일반 2,195 계약) ----------
                ctx2, pg2, rec2 = new_mock_ctx(browser, 390, 844)
                pg2.goto(url_norm, wait_until="load")
                pg2.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
                pg2.wait_for_selector("#aiPv3d iframe", timeout=6000)
                time.sleep(0.4)
                results["normal"]["poster"] = pg2.evaluate("""() => { const w = document.getElementById('aiPvWrap'); const h = w ? w.innerHTML : '';
                    return { hasSvg: !!document.querySelector('#aiPvWrap svg'), cobLamps: (h.match(/r="4\\.2"/g) || []).length, len: h.length }; }""")
                ctx2.close()

            # ---------- T) 로딩 실측 (동일 스크립트 · 여러 회) ----------
            for i in range(args.runs):
                recP = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
                ctxP = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True,
                                           timezone_id="Asia/Seoul", locale="ko-KR")
                ctxP.add_init_script(TIMELINE_INIT_PARENT)
                ctxP.add_init_script(TIMELINE_INIT_FRAME)
                ctxP.add_init_script(ALLIN.INIT_JS)
                pgP = ctxP.new_page()
                pgP.on("console", lambda m: recP["console"].append(m.text[:300]) if m.type == "error" else None)
                pgP.on("pageerror", lambda e: recP["pageerror"].append(str(e)[:300]))
                pgP.route("**/*", ALLIN.make_route(recP))
                pgP.goto(url_low, wait_until="commit")
                ALLIN.wait_until(lambda: pgP.evaluate("() => !!(window.__pf && window.__pf.opacityDoneAt != null)"), 90, step=0.03)
                time.sleep(0.2)
                pf = pgP.evaluate("() => window.__pf")
                frP = pgP.frame(url=lambda u: "configurator-beta.html" in u)
                fT = frP.evaluate("() => window.__frT") if frP else {}
                fO = frP.evaluate("() => performance.timeOrigin") if frP else 0
                pO = pgP.evaluate("() => performance.timeOrigin")
                iface_off = round(fO - pO)
                row = {
                    "run": i + 1,
                    "careLoaded_ms": round(pf["careLoadedAt"]),
                    "iframeAt_ms": round(pf["iframeAt"]),
                    "frame_dcl_ms": fT.get("dcl"),
                    "frame_beoAt_ms": fT.get("beoAt"),
                    "frame_readyClass_ms": fT.get("clsAt"),
                    "frame_ldOff_ms": fT.get("ldOffAt"),
                    "readyMsg_ms": round(pf["readyMsgAt"]) if pf["readyMsgAt"] is not None else None,
                    "isReady_ms": round(pf["isReadyAt"]) if pf["isReadyAt"] is not None else None,
                    "opacityDone_ms": round(pf["opacityDoneAt"]) if pf["opacityDoneAt"] is not None else None,
                    "iframeOffset_ms": iface_off,
                    "frame_from_dcl_to_readyClass_ms": (fT.get("clsAt") - fT.get("dcl")) if (fT.get("clsAt") and fT.get("dcl")) else None,
                    "console": recP["console"][:2], "pageerror": recP["pageerror"][:2]
                }
                results["profile"].append(row)
                print("PROFILE", json.dumps(row, ensure_ascii=False))
                ctxP.close()

            # ---------- 판정 ----------
            if not args.skip_static:
                check("L1 저층 1,800 care-beta — iframe src 에 h=1800 · is-ready", low.get("h_param_in_src") and low.get("ok_ready"),
                      f"h_param={low.get('h_param_in_src')} ready={low.get('ok_ready')}")
                check("L2 저층 — state.light='slim1' · __beoHeightPreview.lowCeil=true",
                      low.get("state", {}).get("light") == "slim1" and low.get("hp", {}).get("lowCeil") is True and low.get("hp", {}).get("mm") == 1800,
                      json.dumps(low.get("state", {}), ensure_ascii=False))
                check("L3 저층 천장 — 레이캐스트 구멍 0개(구멍 덩어리 0) · ceilFace 정점 4(구멍 없는 판)",
                      low.get("rayMiss") == 0 and len(low.get("clusters", [])) == 0 and low.get("ceilVerts") == 4,
                      f"miss={low.get('rayMiss')}/{low.get('rayTotal')} clusters={low.get('clusters')} verts={low.get('ceilVerts')}")
                check("L4 저층 조명 — COB 기구 0개(lightGroup children 0) · 중앙 원형 직부등 1구 존재·표시",
                      low.get("lightGroup", {}).get("children") == 0 and low.get("led") and low["led"]["meshes"] >= 1,
                      json.dumps({"lg": low.get("lightGroup"), "led": low.get("led")}, ensure_ascii=False))
                check("L5 저층 콘솔/페이지 오류 0", not low.get("care_errors"), str(low.get("care_errors"))[:160])
                pl = low.get("plan") or {}
                check("L7 도면 iframe 지연 로드 — 3D 준비(beo:3d-ready) 후에야 blueprint.html src 로드 · data-src 유지 · A-101 svg 정상",
                      pl.get("has") and "blueprint.html" in (pl.get("dataSrc") or "") and "blueprint.html" in (pl.get("src") or "")
                      and pl.get("svg"), json.dumps({k: (pl.get(k) or "")[:70] for k in ("src", "dataSrc", "boxCls")} | {"svg": pl.get("svg")}, ensure_ascii=False))
                # L8: 옵션 변경(아트보드 블랙) → 재빌드 경로에서도 저층 구멍 0 유지 (applyPayload no-op 가드가 실제 변경을 막지 않는지)
                low3 = low.get("afterChange") or {}
                check("L8 저층 옵션 변경(아트보드 블랙) — 재빌드 반영됨 · 구멍 0 유지 · COB 0 · 중앙등 유지",
                      bool(low3.get("ok_changed")) and low3.get("rayMiss") == 0 and low3.get("ceilVerts") == 4
                      and (low3.get("lightGroup") or {}).get("children") == 0 and (low3.get("led") or {}).get("meshes", 0) >= 1
                      and low3.get("state", {}).get("light") == "slim1",
                      json.dumps({"artboard_changed": low3.get("ok_changed"), "miss": low3.get("rayMiss"), "verts": low3.get("ceilVerts"), "lg": low3.get("lightGroup")}, ensure_ascii=False))

            # 단독 저층 검증(프레임 안 마지막 상태)
            sl = results["low"].get("standalone") or {}
            if not args.skip_static:
                check("L6 저층 단독 embed — 구멍 0 · COB 0 · 중앙등 1 · 오류 0 · ready",
                      sl.get("ok_ready") and sl.get("rayMiss") == 0 and (sl.get("lightGroup") or {}).get("children") == 0
                      and (sl.get("led") or {}).get("meshes", 0) >= 1 and not sl.get("console") and not sl.get("pageerror"),
                      f"miss={sl.get('rayMiss')} clusters={sl.get('clusters')} lg={sl.get('lightGroup')} err={sl.get('console')} {sl.get('pageerror')}")
                nc = results["normal"]
                cl = nc.get("clusters", [])
                check("N1 일반 2,195 회귀 — 천장 구멍 2개(COB 2구 자리 ±0.18 부근) · COB 기구 유지(lightGroup children >= 2)",
                      nc.get("ok_ready") and nc.get("rayMiss", 0) > 0 and len(cl) == 2 and (nc.get("lightGroup") or {}).get("children", 0) >= 2
                      and nc.get("ceilVerts", 0) > 4 and not nc.get("console") and not nc.get("pageerror"),
                      f"miss={nc.get('rayMiss')} clusters={json.dumps(cl)} verts={nc.get('ceilVerts')} lg={nc.get('lightGroup')} err={nc.get('console')}{nc.get('pageerror')}")
                check("N2 일반 2,195 — light state=cob4000 · lowCeil=false (저층 규칙이 일반에 새지 않음)",
                      nc.get("state", {}).get("light") == "cob4000" and (nc.get("hp") or {}).get("lowCeil") is False,
                      json.dumps({"state": nc.get("state"), "hp": nc.get("hp")}, ensure_ascii=False))
            lp = results["low"].get("poster") or {}
            np_ = results["normal"].get("poster") or {}
            if not args.skip_static:
                check("P1 2D SVG 포스터 — 저층은 COB 램프 원(r=4.2) 0개 · 일반은 2개",
                      lp.get("hasSvg") and lp.get("cobLamps") == 0 and np_.get("hasSvg") and np_.get("cobLamps") == 2,
                      f"low={lp.get('cobLamps')} normal={np_.get('cobLamps')}")
                med = {}
                pf = results["profile"]
                if pf:
                    for k in ("careLoaded_ms", "frame_dcl_ms", "frame_readyClass_ms", "readyMsg_ms", "isReady_ms", "opacityDone_ms", "frame_from_dcl_to_readyClass_ms"):
                        vals = [r[k] for r in pf if r.get(k) is not None]
                        if vals:
                            med[k] = round(statistics.median(vals))
                    results["median"] = med
                    check("T1 로딩 실측 완료 — 콘솔/페이지 오류 0 · 마지막 실행 is-ready",
                          all(not r.get("console") and not r.get("pageerror") for r in pf)
                          and pf[-1].get("isReady_ms") is not None,
                          json.dumps(med, ensure_ascii=False))

        finally:
            browser.close()

    json.dump(results, open(os.path.join(args.out, f"{tag}-results.json"), "w"), ensure_ascii=False, indent=1)
    print("\n" + "=" * 60)
    print(f"[{tag}] PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
