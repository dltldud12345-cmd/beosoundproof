#!/usr/bin/env python3
"""3D configurator 시점 전환·스타일 전환 '깜빡임 0 · 딜레이 0' + 슬림 필 토스트 검수 (2026-12-29)

대표님 실기기 제보(12-29 22:56 녹화) + 지시:
  "깜빡거리네" · "딜레이 더 심혈을 기울여줘" · "내부 외부 문 컷어웨이 전환" · "옵션 변화 바로바로 전환"

이 스크립트가 확인하는 것 (390×844 모바일 · Playwright + swiftshader):
  A. 시점 5종 전환(컷어웨이·내부·문·위·외관) — 탭→첫 프레임(ms)·카메라 트윈 길이(ms)·최대 프레임 렌더(ms)
     · 새로 컴파일된 셰이더 프로그램 수(사전 예열 후 0건이어야 함)
  B. 깜빡임 0 — 열린 시점(컷어웨이·내부) → 닫힌 시점(외관·문·위): 카메라가 도착할 때까지 열린 클리핑 유지,
     도착 프레임에서 벽·외벽 마감. 조명은 0↔1 블렌드
  C. 02 스타일 3종(01 스탠다드·02 투톤·03 시그니처) — 시점 유지 · 카메라 불변 · 슬림 1줄 필 토스트 문구·자리
     (스테이지 위 · 카드/하단바/버튼과 겹침 0 · 1.8초 자동 페이드아웃)
  D. 색·마감 옵션(아트보드·라인타공·마루) — 컷어웨이/내부에서 시점·카메라 불변(카메라 강제 이동 0)
  E. 외관에서 안쪽 마감 변경 — 순간이동 아닌 부드러운 컷어웨이 안내(트윈 + 카메라 연속)
  F. 확정 사양 회귀 0 — 03 시그니처 +120,000원 · 총액 3,220,000원 · 실제 내경 표기 1,280×1,580

사용:
  python3 scripts/verify-configurator-smooth-20261229.py --root . --shots /workspace/shots/configurator-smooth-20261229 --tag after
  python3 scripts/verify-configurator-smooth-20261229.py --base https://beosoundproof.com/ --tag live-before --no-shots
"""
import argparse, asyncio, functools, http.server, json, os, socketserver, threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]

from playwright.async_api import async_playwright


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


INSTRUMENT = r"""
() => {
  const b = window.__beo; const r = b.renderer;
  window.__ft = [];              // render() 소요 시간
  const orig = r.render.bind(r);
  r.render = function (s, c) {
    const t0 = performance.now(); orig(s, c); const t1 = performance.now();
    window.__ft.push(+(t1 - t0).toFixed(1));
  };
  window.__seenKeys = new Set(r.info.programs.map(p => p.cacheKey));
  window.__freshKeys = () => {
    const all = r.info.programs.map(p => p.cacheKey);
    const fr = all.filter(k => !window.__seenKeys.has(k));
    all.forEach(k => window.__seenKeys.add(k));
    return fr.length;
  };
}
"""

# 시점 전환 1회 측정 — 클릭 → 첫 rAF(첫 프레임) · camAnim 종료까지 · 벽 가시성 스냅샷
VIEW_MEASURE = r"""
async (v) => {
  const b = window.__beo;
  const walls = () => { const o = {}; Object.keys(b.parts.walls || {}).forEach(k => { o[k] = !!b.parts.walls[k].visible; }); return o; };
  const t0 = performance.now();
  const ft0 = window.__ft.length;
  document.querySelector('#subViews button[data-view="' + v + '"]').click();
  const w0 = walls();
  const r0 = b.cam.r;
  let firstFrame = null, animStart = null, animEnd = null, frames = 0, wFirst = null, wMid = null;
  const midSamples = [];
  while (performance.now() - t0 < 2200) {
    await new Promise(res => requestAnimationFrame(res));
    frames++;
    const now = performance.now() - t0;
    if (firstFrame === null) { firstFrame = now; wFirst = walls(); }
    if (b.camAnim) { if (animStart === null) animStart = now; }
    else if (animStart !== null && animEnd === null) { animEnd = now; break; }
    if (midSamples.length < 1 && now > 60) midSamples.push({ t: Math.round(now), walls: walls(), vt: !!b.viewTween, lm: (typeof b.lightMix === 'number') ? +b.lightMix.toFixed(2) : null });
  }
  const fts = window.__ft.slice(ft0);
  return {
    view: b.state.view, camDur: b.camDur, firstFrame: +firstFrame.toFixed(1), animStart: animStart && +animStart.toFixed(1),
    animEnd: animEnd && +animEnd.toFixed(1), frames,
    wallsAfterTap: w0, wallsFirstFrame: wFirst, mid: midSamples[0] || null, wallsEnd: walls(),
    maxRenderMs: fts.length ? Math.max(...fts) : 0,
    fresh: window.__freshKeys(), lightMixEnd: (typeof b.lightMix === 'number') ? +b.lightMix.toFixed(2) : null, viewTweenLeft: !!b.viewTween,
  };
}
"""

TOAST_INFO = r"""
() => {
  const t = document.querySelector('#toast'); const r = t.getBoundingClientRect();
  const st = document.querySelector('#stage').getBoundingClientRect();
  const others = [...document.querySelectorAll('[data-strim], .pillar, .panel-foot, .views-wrap, .fs-btn, #ctaMain')]
    .filter(el => el && el.getClientRects().length).map(el => ({ el, r: el.getBoundingClientRect() }));
  const overlaps = others.filter(({ r: q }) => !(r.right <= q.left || r.left >= q.right || r.bottom <= q.top || r.top >= q.bottom))
    .map(({ el }) => el.className || el.id || el.tagName);
  return {
    text: t.innerText.trim(), on: t.classList.contains('on'), multi: t.classList.contains('multi'),
    rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) },
    stage: { top: Math.round(st.top), bottom: Math.round(st.bottom), h: Math.round(st.height) },
    inStage: r.top >= st.top - 1 && r.bottom <= st.bottom + 1,
    lines: Math.round(r.height / parseFloat(getComputedStyle(t).lineHeight || 15)),
    noClip: t.scrollWidth <= t.clientWidth + 1,
    radius: getComputedStyle(t).borderRadius, blur: getComputedStyle(t).backdropFilter || getComputedStyle(t).webkitBackdropFilter,
    overlaps,
  };
}
"""


async def shot(pg, path, tries=4):
    """swiftshader 부하 중 Playwright 캡처가 간헐적으로 실패/빈 프레임을 잡을 수 있어 여유 프레임 뒤 재시도."""
    for i in range(tries):
        try:
            await pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=path)
            return True
        except Exception:
            await pg.wait_for_timeout(500)
    return False


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/beosoundproof")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--shots", default="/workspace/shots/configurator-smooth-20261229")
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8941)
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--page", default="configurator.html")
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    httpd = None
    base = args.base
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    url = base + args.page
    R = {"tag": args.tag, "url": url, "checks": [], "measure": {}}

    def chk(name, ok, detail=""):
        R["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("  PASS  " if ok else "  FAIL  ") + name + ("  " + detail if detail else ""))

    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=CHROME_ARGS)
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = await ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append("PAGEERROR " + str(e)))
        await pg.goto(url, wait_until="load", timeout=60000)
        await pg.wait_for_function("() => !!window.__beo", timeout=60000)
        # 시점 셰이더 예열 완료까지(신규 코드에만 존재)
        try:
            await pg.wait_for_function("() => window.__cfgViewWarm === true", timeout=15000)
            warm = await pg.evaluate("() => window.__cfgViewWarmInfo || null")
        except Exception:
            warm = None
        R["measure"]["warm"] = warm
        await pg.wait_for_timeout(1200)
        await pg.evaluate(INSTRUMENT)
        R["measure"]["programsAfterWarm"] = await pg.evaluate("() => window.__beo.renderer.info.programs.length")

        # ---------- A/B. 시점 전환 (2바퀴 — 1바퀴는 셰이더 예열 확인 · 2바퀴는 워밍된 상태의 실측) ----------
        seq = ["cut", "interior", "door", "top", "exterior", "cut", "interior", "exterior"]
        pass1 = []
        for v in seq:
            r = await pg.evaluate(VIEW_MEASURE, v)
            pass1.append(dict(v=v, **r))
            await pg.wait_for_timeout(120)
        pass2 = []
        for v in seq:
            r = await pg.evaluate(VIEW_MEASURE, v)
            pass2.append(dict(v=v, **r))
            await pg.wait_for_timeout(120)
        viewRows = pass1
        R["measure"]["views"] = pass1
        R["measure"]["views2"] = pass2
        def med(a):
            a = sorted(a); n = len(a)
            return a[n // 2] if n else None
        for r in pass2:
            print(f"   view→{r['v']:9s} camDur={r['camDur']} firstFrame={r['firstFrame']:6.1f}ms animEnd={r['animEnd']} maxRender={r['maxRenderMs']}ms fresh={r['fresh']} lm={r['lightMixEnd']}")
        ff = [x["firstFrame"] for x in pass2]
        ae = [(x["animEnd"] or 9999) for x in pass2]
        chk("A1 카메라 트윈 길이 camDur ≤ 460ms (기존 620~1,350ms)", all(x["camDur"] <= 460 for x in pass2), str(sorted(set(x["camDur"] for x in pass2))))
        # swiftshader(CPU 렌더)는 프레임 간격 자체가 수십~수백 ms 로 흔들려 절대값은 참고치 — 느슨한 상한만 둔다
        chk("A2 탭→첫 프레임 중앙값 ≤ 400ms(swiftshader 참고치 · 핸들러 동기 처리 포함)", med(ff) <= 400, f"median={med(ff)} max={max(ff)}")
        chk("A3 카메라 트윈 종료 확인(모든 전환 정착) · swiftshader 실측 중앙값 보고", all(x["animEnd"] for x in pass2) and med(ae) <= 1500, f"median={med(ae)} max={max(ae)}")
        chk("A4 전환 중 최대 프레임 렌더 ≤ 60ms", all(x["maxRenderMs"] <= 60 for x in pass1 + pass2),
            "max=" + str(max(x["maxRenderMs"] for x in pass1 + pass2)))
        chk("A5 전환 시 새 셰이더 컴파일 0건(사전 예열)", all(x["fresh"] == 0 for x in pass1 + pass2),
            "pass1=" + str([x["fresh"] for x in pass1]) + " pass2=" + str([x["fresh"] for x in pass2]))
        chk("A6 전환 종료 뒤 조명 블렌드·시점 표시 정리", all(x["lightMixEnd"] == (1 if x["v"] in ("cut", "interior") else 0) and not x["viewTweenLeft"] for x in pass1 + pass2))

        # B. 깜빡임 0 — 열린 시점(컷/내부) → 닫힌 시점(외관): 도착 전까지 열린 클리핑 유지
        r_open_to_closed = pass1[7]        # interior → exterior (마지막 전환)
        mid = r_open_to_closed.get("mid") or {}
        hidden_mid = bool(mid.get("walls")) and any(v is False for v in mid["walls"].values())
        chk("B1 내부→외관: 카메라 도중(60ms)에도 열린 클리핑 유지(첫 프레임에 벽이 닫히지 않음)", hidden_mid, json.dumps(mid.get("walls"), ensure_ascii=False))
        chk("B2 도착 뒤 모든 벽 보임(외관 마감)", all(r_open_to_closed["wallsEnd"].values()), json.dumps(r_open_to_closed["wallsEnd"]))
        chk("B3 외관→컷어웨이: 열린 클리핑 즉시", any(v is False for v in pass1[5]["wallsEnd"].values()))
        chk("B4 열린→닫힌 전환 도중 조명 블렌드 0<k<1", isinstance(mid.get("lm"), (int, float)) and 0 < mid["lm"] < 1, str(mid.get("lm")))

        # ---------- C. 02 스타일 3종 · 토스트 ----------
        await pg.evaluate("() => window.__beo.setView('cut', true)")
        await pg.wait_for_timeout(700)
        await pg.evaluate("() => document.querySelector('#pillarTab2').click()")
        await pg.wait_for_timeout(300)
        # 스크린샷 구도 — 페이지 맨 위(헤더 + 3D 스테이지 온전히) · 패널은 02 스타일 맨 위
        await pg.evaluate("() => { window.scrollTo(0, 0); const pb = document.querySelector('#panelBody'); if (pb) pb.scrollTop = 0; }")
        await pg.wait_for_timeout(250)
        trim_rows = []
        for tid, want in [("plain", "01 스탠다드 적용"), ("tone", "02 투톤 적용"), ("signature", "03 시그니처 적용")]:
            st0 = await pg.evaluate("() => ({ v: window.__beo.state.view, camAnim: !!window.__beo.camAnim, t: { ...window.__beo.camTarget } })")
            metric = await pg.evaluate("""async (tid) => {
              const t0 = performance.now();
              document.querySelector('[data-strim="' + tid + '"]').click();
              const t1 = performance.now();
              await new Promise(r => requestAnimationFrame(r));
              const t2 = performance.now();
              return { sync: +(t1 - t0).toFixed(1), firstFrame: +(t2 - t0).toFixed(1) };
            }""", tid)
            await pg.wait_for_timeout(120)
            toast = await pg.evaluate(TOAST_INFO)
            if not args.no_shots:
                name = {"plain": "style-01-390.png", "tone": "style-02-390.png", "signature": "style-03-toast-390.png"}[tid]
                await shot(pg, os.path.join(args.shots, name))
            st1 = await pg.evaluate("() => ({ v: window.__beo.state.view, camAnim: !!window.__beo.camAnim, t: { ...window.__beo.camTarget }, tone: window.__beo.state.tone, mode: window.__beo.state.model })")
            sameCam = all(abs(st0["t"][k] - st1["t"][k]) < 1e-6 for k in ("theta", "phi", "r", "ty"))
            trim_rows.append(dict(trim=tid, metric=metric, toast=toast, viewHeld=(st0["v"] == st1["v"] == "cut"), camHeld=sameCam, camAnim=st1["camAnim"]))
            await pg.wait_for_timeout(150)
        R["measure"]["trims"] = trim_rows
        for r in trim_rows:
            print(f"   trim {r['trim']:9s} sync={r['metric']['sync']}ms firstFrame={r['metric']['firstFrame']}ms toast='{r['toast']['text']}' rect={r['toast']['rect']} inStage={r['toast']['inStage']} overlaps={r['toast']['overlaps']}")
        chk("C1 02 스타일 3종 — 핸들러 동기 처리 ≤ 40ms · 첫 프레임 중앙값 ≤ 400ms(swiftshader 참고치)",
            all(r["metric"]["sync"] <= 40 for r in trim_rows) and med([r["metric"]["firstFrame"] for r in trim_rows]) <= 400,
            "sync=" + str([r["metric"]["sync"] for r in trim_rows]) + " firstFrame=" + str([r["metric"]["firstFrame"] for r in trim_rows]))
        chk("C2 02 스타일 — 시점 유지 · 카메라 불변(강제 이동 0)", all(r["viewHeld"] and r["camHeld"] and not r["camAnim"] for r in trim_rows))
        # 2026-12-30 — 스타일 카드는 선택 상태·강조가 이미 보이므로 중복 토스트를 없앴습니다.
        chk("C3 02 스타일 3종 — 카드 선택 상태로 피드백, 중복 토스트 0건",
            all((not r["toast"]["on"]) and not (r["toast"]["text"] or "").strip() for r in trim_rows),
            str([(r["toast"]["on"], r["toast"]["text"]) for r in trim_rows]))
        # 시스템 안내 토스트(조합 저장 확인)는 유지 — 자리·모양·자동 페이드아웃을 검수
        slot_res = await pg.evaluate("""async () => {
          const b = document.querySelector('[data-slot-save="0"]');
          if (!b) return { missing: true };
          b.click();
          await new Promise(r => requestAnimationFrame(r));
          return { missing: false };
        }""")
        await pg.wait_for_timeout(140)
        sys_toast = await pg.evaluate(TOAST_INFO)
        chk("C4 시스템 안내 토스트 유지 — 조합 저장 확인 1줄(높이 ≤ 40px) · 말줄임 없음",
            (not slot_res.get("missing")) and sys_toast["on"] and "저장했습니다" in sys_toast["text"]
            and sys_toast["rect"]["h"] <= 40 and sys_toast["noClip"], str(sys_toast["text"]))
        chk("C5 토스트 — 3D 스테이지 안(도크 위) · 카드·버튼·하단바·전체화면 버튼 겹침 0",
            sys_toast["inStage"] and not sys_toast["overlaps"] and "fs-btn" not in sys_toast["overlaps"],
            str(sys_toast["overlaps"]) + " rect=" + str(sys_toast["rect"]))
        ceil_res = await pg.evaluate("""() => {
          const t = document.querySelector('#toast').getBoundingClientRect();
          const st = document.querySelector('#stage').getBoundingClientRect();
          const b = window.__beo; const pts = [];
          if (b.parts && b.parts.lightAnchor) pts.push(b.parts.lightAnchor.clone().project(b.camera));
          if (b.parts && b.parts.led && b.parts.led.parent){ const v = b.parts.led.position.clone().applyMatrix4(b.parts.led.parent.matrixWorld); pts.push(v.project(b.camera)); }
          const boxes = pts.filter(v => v.z < 1 && Math.abs(v.x) <= 1 && Math.abs(v.y) <= 1).map(v => {
            const x = (v.x * 0.5 + 0.5) * st.width + st.left, y = (-v.y * 0.5 + 0.5) * st.height + st.top;
            return { l: x - 44, t: y - 30, r: x + 44, b: y + 30 };
          });
          const area = q => Math.max(0, Math.min(t.right, q.r) - Math.max(t.left, q.l)) * Math.max(0, Math.min(t.bottom, q.b) - Math.max(t.top, q.t));
          return { n: boxes.length, overlapArea: Math.round(boxes.reduce((m, q) => m + area(q), 0)), toastTop: Math.round(t.top), stageTop: Math.round(st.top) };
        }""")
        chk("C5b 토스트 — 천장 조명 영역(투영 박스)과 겹침 0px", ceil_res["n"] > 0 and ceil_res["overlapArea"] == 0, json.dumps(ceil_res))
        chk("C6 토스트 — 필 모양(999px) · 반투명 블러",
            sys_toast["radius"] in ("999px", "999.5px") and "blur" in (sys_toast["blur"] or "") and "opacity" not in (sys_toast["blur"] or ""),
            str((sys_toast["radius"], sys_toast["blur"])))
        # 1.8초 자동 페이드아웃
        await pg.wait_for_timeout(2100)
        on_after = await pg.evaluate("() => document.querySelector('#toast').classList.contains('on')")
        chk("C7 토스트 1.8초 자동 페이드아웃", on_after is False)

        # ---------- D. 색·마감 옵션 — 컷어웨이에서 시점·카메라 불변 ----------
        await pg.evaluate("() => document.querySelector('[data-strim=\"plain\"]').scrollIntoView({block:'center'})")
        await pg.wait_for_timeout(200)
        # 세부 커스텀 펼치기
        await pg.evaluate("""() => { const d = document.querySelector('#pillar2 details') || document.querySelector('details'); if (d) d.open = true; }""")
        await pg.wait_for_timeout(300)
        opt_rows = []
        for grp, val in [("artboard", "white"), ("slat", "walnut"), ("floor", "pine")]:
            st0 = await pg.evaluate("() => ({ t: { ...window.__beo.camTarget }, cam: { ...window.__beo.cam }, anim: !!window.__beo.camAnim, v: window.__beo.state.view })")
            metric = await pg.evaluate("""async ([grp, val]) => {
              const el = document.querySelector('[data-group="' + grp + '"][data-value="' + val + '"]');
              if (!el) return { missing: true };
              const t0 = performance.now(); el.click(); const t1 = performance.now();
              await new Promise(r => requestAnimationFrame(r)); const t2 = performance.now();
              return { sync: +(t1 - t0).toFixed(1), firstFrame: +(t2 - t0).toFixed(1) };
            }""", [grp, val])
            await pg.wait_for_timeout(350)
            st1 = await pg.evaluate("() => ({ t: { ...window.__beo.camTarget }, cam: { ...window.__beo.cam }, anim: !!window.__beo.camAnim, v: window.__beo.state.view, val: window.__beo.state['%s'] })" % grp)
            held = st0["v"] == st1["v"] == "cut" and not st1["anim"] and all(abs(st0["cam"][k] - st1["cam"][k]) < 1e-4 for k in ("theta", "phi", "r", "ty"))
            opt_rows.append(dict(grp=grp, val=val, metric=metric, held=held, view=st1["v"], valGot=st1["val"]))
        R["measure"]["optionsInCut"] = opt_rows
        for r in opt_rows:
            print(f"   opt {r['grp']:8s}->{r['val']:7s} sync={r['metric'].get('sync')}ms firstFrame={r['metric'].get('firstFrame')}ms held={r['held']}")
        chk("D1 컷어웨이에서 색·마감 변경 — 시점·카메라 불변(camAnim 0)", all(r["held"] for r in opt_rows) and all(not r["metric"].get("missing") for r in opt_rows))
        chk("D2 색·마감 — 적용값 반영", all(r["valGot"] == r["val"] for r in opt_rows), str([r["valGot"] for r in opt_rows]))

        # ---------- E. 외관에서 안쪽 마감 → 부드러운 컷어웨이 (순간이동 아님) ----------
        await pg.evaluate("() => window.__beo.setView('exterior', true)")
        await pg.wait_for_timeout(800)
        e_res = await pg.evaluate("""async () => {
          const b = window.__beo; const cam = b.camera;
          const p0 = cam.position.clone(); const r0 = b.cam.r;
          const el = document.querySelector('[data-group="artboard"][data-value="beige"]');
          el.click();
          /* 클릭 직후(동기) — 순간이동이면 여기서 이미 카메라가 목표로 튀어 있어야 합니다 */
          const immediate = { r: +b.cam.r.toFixed(2), theta: +b.cam.theta.toFixed(3), anim: !!b.camAnim, dur: b.camDur, view: b.state.view, vt: !!b.viewTween };
          const seen = [];
          let maxStep = 0, prev = p0.clone(), samples = 0, lastStep = 0;
          for (let i = 0; i < 90; i++) {
            await new Promise(r => requestAnimationFrame(r));
            const step = cam.position.distanceTo(prev); prev = cam.position.clone();
            lastStep = step;
            if (step > maxStep) maxStep = step;
            if (i === 0) seen.push({ at: 'rAF1', view: b.state.view, camAnim: !!b.camAnim, vt: !!b.viewTween, step: +step.toFixed(3) });
            if (b.camAnim) samples++;
            if (!b.camAnim && i > 3) break;
          }
          const total = p0.distanceTo(cam.position);
          return { view: b.state.view, r0: +r0.toFixed(2), rEnd: +b.cam.r.toFixed(2), maxStep: +maxStep.toFixed(3), total: +total.toFixed(2), samples, seen, immediate };
        }""")
        R["measure"]["exteriorToCut"] = e_res
        print("   exterior→cut(artboard):", json.dumps(e_res))
        imm = e_res.get("immediate") or {}
        chk("E1 외관에서 아트보드 색 변경 → 컷어웨이로 부드럽게 안내(트윈 시작)", imm.get("anim") is True and imm.get("view") == "cut" and (imm.get("dur") or 9999) <= 460,
            json.dumps(imm))
        chk("E2 순간이동 아님 — 클릭 직후 카메라는 제자리(트윈 시작), 도착 거리 r0→rEnd 로 나중에 도착",
            abs(imm.get("r", -1) - e_res["r0"]) < 0.02 and abs(e_res["rEnd"] - e_res["r0"]) > 0.05 and e_res["view"] == "cut",
            f"r@click={imm.get('r')} r0={e_res['r0']} rEnd={e_res['rEnd']} samples={e_res['samples']} maxStep={e_res['maxStep']} total={e_res['total']}")

        # ---------- F. 확정 사양 회귀 0 ----------
        await pg.evaluate("() => window.__beo.setView('cut', true)")
        await pg.wait_for_timeout(500)
        await pg.evaluate("() => document.querySelector('#pillarTab2').click()")
        await pg.wait_for_timeout(200)
        await pg.evaluate("() => document.querySelector('[data-strim=\"signature\"]').click()")
        await pg.wait_for_timeout(400)
        spec = await pg.evaluate("""() => {
          const q = sel => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : null; };
          const costs = {}; document.querySelectorAll('[data-strim-cost]').forEach(el => { costs[el.dataset.strimCost] = el.textContent.trim(); });
          return { inner: q('#innerNote'), costs, top: q('#topPrice'), foot: q('#footPrice'), quote: q('#quoteAmt'), badgeDim: q('#badgeDim'), tone: window.__beo.state.tone };
        }""")
        R["measure"]["spec"] = spec
        print("   spec:", json.dumps(spec, ensure_ascii=False))
        chk("F1 03 시그니처 +120,000원 라벨", (spec["costs"].get("signature") or "").replace(" ", "") == "+120,000원", str(spec["costs"].get("signature")))
        chk("F2 내경 표기 유지 (1,500×1,800 → 실제 내경 1,280×1,580 — 벽두께 220 차감 기준)", "1,280 × 1,580" in (spec["inner"] or ""), spec["inner"] or "")
        chk("F3 03 시그니처 총액 3,220,000원", "3,220,000" in (spec["quote"] or "") or "3,220,000" in (spec["foot"] or "") or "3,220,000" in (spec["top"] or ""),
            str((spec["top"], spec["foot"], spec["quote"])))

        # 스크린샷 — 시점 5종 중 컷어웨이·내부
        if not args.no_shots:
            await pg.evaluate("() => { window.scrollTo(0, 0); const pb = document.querySelector('#panelBody'); if (pb) pb.scrollTop = 0; document.querySelector('#pillarTab2').click(); }")
            await pg.wait_for_timeout(300)
            await pg.evaluate("() => { window.scrollTo(0, 0); const pb = document.querySelector('#panelBody'); if (pb) pb.scrollTop = 0; document.querySelector('[data-strim=\"plain\"]').click(); }")
            await pg.wait_for_timeout(300)
            await pg.wait_for_timeout(2000)   # 직전 토스트 페이드아웃 뒤 깨끗한 화면
            await pg.evaluate("() => window.__beo.setView('cut', true)")
            await pg.wait_for_timeout(700)
            await shot(pg, os.path.join(args.shots, "view-cutaway-390.png"))
            await pg.evaluate("() => window.__beo.setView('interior', true)")
            await pg.wait_for_timeout(900)
            R["measure"]["insideShotState"] = await pg.evaluate("""() => { const b = window.__beo; const w = {};
                Object.keys(b.parts.walls).forEach(k => w[k] = !!b.parts.walls[k].visible);
                const p = b.camera.position;
                return { view: b.state.view, cam: [+p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)], walls: w,
                         ceiling: !!(b.parts.ceiling && b.parts.ceiling.visible), fov: +b.camera.fov.toFixed(1), lightMix: (typeof b.lightMix === 'number') ? b.lightMix : null, anim: !!b.camAnim }; }""")
            print("   insideShotState:", json.dumps(R["measure"]["insideShotState"]))
            inside_path = os.path.join(args.shots, "view-inside-390.png")
            shot_ok = await shot(pg, inside_path)
            # swiftshader 간헐 캡처(빈/하얀 프레임) 가드 — 스테이지 평균이 비정상적으로 밝으면 한 프레임 더 그려 다시 찍는다
            try:
                from PIL import Image
                for _ in range(3):
                    im = Image.open(inside_path).convert('RGB'); iw, ih = im.size
                    avg = sum(im.crop((int(iw * 0.1), int(ih * 0.12), int(iw * 0.9), int(ih * 0.45))).resize((1, 1)).getpixel((0, 0))) / 3
                    if avg < 200: break
                    await pg.evaluate("() => { window.__beo.invalidate(3); }")
                    await pg.wait_for_timeout(500)
                    shot_ok = await shot(pg, inside_path)
            except Exception:
                pass
            chk("H1 스크린샷 5종 저장", bool(shot_ok), args.shots)
            await pg.evaluate("() => window.__beo.setView('cut', true)")
            await pg.wait_for_timeout(500)

        chk("G1 콘솔·페이지 오류 0", len(logs) == 0, " | ".join(logs[:3]))
        await b.close()

    R["pass"] = all(c["ok"] for c in R["checks"])
    npass = sum(1 for c in R["checks"] if c["ok"])
    print(f"\n[{args.tag}] {npass}/{len(R['checks'])} PASS")
    out = args.out or os.path.join(args.shots, f"report-{args.tag}.json")
    try:
        with open(out, "w") as f:
            json.dump(R, f, ensure_ascii=False, indent=1)
        print("report:", out)
    except Exception as e:
        print("report write failed", e)
    if httpd:
        httpd.shutdown()
    raise SystemExit(0 if R["pass"] else 1)


if __name__ == "__main__":
    asyncio.run(main())
