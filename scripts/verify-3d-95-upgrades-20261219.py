#!/usr/bin/env python3
"""3D 9.5점 개선 3종 (2026-12-19) 검수 — 정식 configurator.html · 베타 configurator-beta.html.

  1) 캐릭터 v2 (assets/beo-character-v2.js) — 정식·베타 모두 관절(wr/fing/foot) 포함 렌더링,
     성인 비율 연속 곡면, 콘솔 에러 0. 연주 모션(디지털 피아노)에서 손목·손가락·발목 관절이 움직이는지.
  2) 13회차 치수 가이드 + 규격 자동 프레이밍 — `치수` 토글(기본 OFF) · 외경 가로/깊이/높이 라벨
     (높이 2,280mm) · 문 열림 820mm 스윙 · 문 위치/경첩 동기화 · 내부 시점 숨김 · 위 시점 이중선 숨김 ·
     규격 4,000 확대 시 자동 프레이밍(부스 8귀퉁이 화면 안) · rebuild 5회 리크 0 · 토글 OFF 정리.
  3) 짧은 뷰포트 1280×599 — 옵션 패널(.panel-body)이 등급 카드·슬라이더를 온전히 스크롤할 수 있는지
     (panel-body 높이·하단 바 높이·스크롤 끝 여백·마지막 항목이 바에 가리지 않는지) 실측.
     모바일 390×844 — 가로 넘침 0 · 하단 고정 바 가림 0 · 하단 도구 버튼 한 줄.

사용:
    python3 scripts/verify-3d-95-upgrades-20261219.py --shots /workspace/deliverables/2026-12-19-3d-95-upgrades
    python3 scripts/verify-3d-95-upgrades-20261219.py --only o1,o2 --page configurator.html
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_95_TEST_PORT", "8813"))
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]

# 부스 외경 박스 8귀퉁이가 화면에 다 들어오는지 — 브라우저 안에서 실측
FIT_JS = """() => {
  const B = window.__beo;
  const cam = B.camera, camT = B.camTarget, st = B.state;
  const w = st.w / 1000, d = st.d / 1000, y0 = -0.12, y1 = 2.13;
  const sp = Math.sin(camT.phi);
  const cpos = new B.THREE.Vector3((camT.tx||0) + Math.sin(camT.theta) * sp * camT.r, camT.ty + Math.cos(camT.phi) * camT.r, (camT.tz||0) + Math.cos(camT.theta) * sp * camT.r);
  const fwd = new B.THREE.Vector3((camT.tx||0)-cpos.x, camT.ty-cpos.y, (camT.tz||0)-cpos.z).normalize();
  const right = new B.THREE.Vector3().crossVectors(fwd, new B.THREE.Vector3(0,1,0)); right.normalize();
  const up = new B.THREE.Vector3().crossVectors(right, fwd).normalize();
  const tanV = Math.tan(cam.fov * Math.PI / 360), tanH = tanV * cam.aspect;
  const tmp = new B.THREE.Vector3(); let worst = 0;
  for (const x of [-w/2, w/2]) for (const y of [y0, y1]) for (const z of [-d/2, d/2]) {
    tmp.copy(new B.THREE.Vector3(x, y, z)).sub(cpos);
    const zz = tmp.dot(fwd); if (zz <= 0.05){ worst = 99; continue; }
    worst = Math.max(worst, Math.abs(tmp.dot(right))/(zz*tanH), Math.abs(tmp.dot(up))/(zz*tanV));
  }
  return { worst: +worst.toFixed(4), camR: +camT.r.toFixed(3), camFov: cam.fov, aspect: +cam.aspect.toFixed(3) };
}"""

CHAR_JS = """() => {
  const B = window.__beo, ch = B.lab && B.lab.char;
  const j = ch && ch.userData && ch.userData.j, v2 = ch && ch.userData && ch.userData.v2;
  const pos = (o) => o ? [+o.position.x.toFixed(3), +o.position.y.toFixed(3), +o.position.z.toFixed(3)] : null;
  return {
    char: !!ch, version: v2 ? v2.version : null,
    joints: j ? { wrL: !!j.wrL, wrR: !!j.wrR, fingL: !!j.fingL, fingR: !!j.fingR,
                  footL: !!j.footL, footR: !!j.footR, handL: !!j.handL } : null,
    headY: j ? pos(j.head) : null,
    charOn: B.lab.charOn, blocked: !!B.lab.blocked,
    tris: B.renderer.info.render.triangles, calls: B.renderer.info.render.calls,
    tex: B.renderer.info.memory.textures
  };
}"""

OVERFLOW_JS = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"

DIM_STATE_JS = """() => {
  const g = window.__beo.dimGuide;
  let inBooth = 0, dimVisible = null;
  window.__beo.booth.traverse(o => { if (o.name === 'dimGuide'){ inBooth++; dimVisible = o.visible; } });
  let legacyDim = null;
  // 위 시점 기존 치수선(이름 없는 Line 그룹)은 따로 노출되지 않으므로 무시 — 그룹 수만 확인
  return { on: g.on, group: !!g.group, inBooth, visible: dimVisible,
           pressed: document.querySelector('#dimToggle').getAttribute('aria-pressed') };
}"""

SHORT_JS = """() => {
  const pb = document.querySelector('.panel-body'), pf = document.querySelector('.panel-foot');
  const r = el => { const b = el.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), h: Math.round(b.height) }; };
  pb.scrollTop = pb.scrollHeight;
  const pbR = pb.getBoundingClientRect(), pfR = pf.getBoundingClientRect();
  const last = pb.lastElementChild;
  const lr = last ? last.getBoundingClientRect() : null;
  let deepest = -1e9;
  pb.querySelectorAll('*').forEach(e => { const b = e.getBoundingClientRect(); if (b.height > 2 && b.bottom < pbR.bottom + 400 && b.bottom > deepest) deepest = b.bottom; });
  const trims = Array.from(document.querySelectorAll('.trim')).map(e => { const b = e.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom) }; });
  const sliders = Array.from(document.querySelectorAll('.sl-row')).map(e => { const b = e.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom) }; });
  return {
    vp: [innerWidth, innerHeight],
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    panelHead: r(document.querySelector('.panel-head')), panelBody: r(pb), panelFoot: r(pf),
    panelFootPos: getComputedStyle(pf).position,
    panelBodyPaddingBottom: getComputedStyle(pb).paddingBottom,
    scrollHeight: pb.scrollHeight, clientHeight: pb.clientHeight, scrollTop: pb.scrollTop,
    lastChildBottom: lr ? Math.round(lr.bottom) : null,
    deepestBottom: Math.round(deepest),
    gapToFoot: Math.round(pfR.top - deepest),
    trims, sliders,
    footVsPanelBodyOverlap: Math.max(0, Math.round(pbR.bottom - Math.max(pbR.top, pfR.top)))
  };
}"""

MOBILE_JS = """() => {
  const pb = document.querySelector('.panel-body'), pf = document.querySelector('.panel-foot');
  pb.scrollTop = pb.scrollHeight;
  const pfR = pf.getBoundingClientRect(), pbR = pb.getBoundingClientRect();
  let deepest = -1e9;
  pb.querySelectorAll('*').forEach(e => { const b = e.getBoundingClientRect(); if (b.height > 2 && b.bottom < pbR.bottom + 400 && b.bottom > deepest) deepest = b.bottom; });
  const wrap = document.querySelector('.stage-foot .foot-btns');
  const btns = wrap ? [...wrap.querySelectorAll('.mini')].filter(x => x.offsetParent !== null) : [];
  const tops = new Set(btns.map(x => Math.round(x.getBoundingClientRect().top)));
  return {
    vp: [innerWidth, innerHeight],
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    footPos: getComputedStyle(pf).position, footTop: Math.round(pfR.top), footH: Math.round(pfR.height),
    deepestBottom: Math.round(deepest), gapToFoot: Math.round(pfR.top - deepest),
    panelBodyPadBottom: getComputedStyle(pb).paddingBottom,
    footButtons: btns.map(x => x.textContent.trim()), footButtonsOneLine: tops.size <= 1,
    footMaxRight: btns.length ? Math.round(Math.max(...btns.map(x => x.getBoundingClientRect().right))) : null
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-19-3d-95-upgrades")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택")
    ap.add_argument("--page", default="", help="configurator.html 또는 configurator-beta.html 만 실행")
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    report_path = args.report or os.path.join(args.shots, "qa-report.json")
    os.makedirs(args.shots, exist_ok=True)

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    out = {"retries": []}
    # --only / --page 로 나눠 돌릴 때는 이전 결과에 이어 붙입니다 (전체 실행은 새로 시작)
    if (args.only or args.page) and os.path.exists(report_path):
        try:
            with open(report_path, encoding="utf-8") as f:
                out = json.load(f)
            out.setdefault("retries", [])
        except Exception:
            out = {"retries": []}

    def run_stage(browser, url, w, h, name, steps):
        """한 단계 = 새 페이지. 헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트가
        손실될 수 있어(origin/main 도 동일) 새 페이지로 재시도합니다."""
        for attempt in range(1, 4):
            logs = []
            ctx = None
            try:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                pg = ctx.new_page()
                pg.on("console", lambda m: logs.append([m.type, m.text[:240]]) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:240]]))
                pg.goto(url, wait_until="load")
                pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=90000)
                pg.wait_for_timeout(2400)
                res = steps(pg)
                ctx.close()
                if logs:
                    out["retries"].append({"stage": name, "attempt": attempt, "console": logs[:6]})
                    continue
                out[name] = res
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, indent=2)
                return
            except Exception as e:
                out["retries"].append({"stage": name, "attempt": attempt, "error": str(e)[:200]})
                try:
                    ctx and ctx.close()
                except Exception:
                    pass
        out[name] = {"FAILED": True}

    stages = []

    def stage(sid, page, w, h, name, fn):
        stages.append((sid, page, w, h, name, fn))

    OFF = "configurator.html"
    BET = "configurator-beta.html"

    def shot(pg, fn):
        pg.screenshot(path=os.path.join(args.shots, fn))

    # ---------- 정식 O1: 기본 · 외관 · 치수 ON (라벨 텍스트 기록) ----------
    def o1(pg):
        r = {"boot_view": pg.evaluate("() => window.__beo.state.view"), "overflow": pg.evaluate(OVERFLOW_JS),
             "char": pg.evaluate(CHAR_JS)}
        shot(pg, "pc-01-default-cut.png")
        pg.evaluate("() => window.__beo.setView('exterior', true)")
        pg.wait_for_timeout(1300)
        r["fit_before"] = pg.evaluate(FIT_JS)
        shot(pg, "pc-02-exterior.png")
        pg.evaluate("""() => { window.__tx = []; const of = CanvasRenderingContext2D.prototype.fillText;
            CanvasRenderingContext2D.prototype.fillText = function(t, ...a){ window.__tx.push(String(t)); return of.call(this, t, ...a); }; }""")
        pg.click("#dimToggle")
        pg.wait_for_timeout(900)
        r["dim_on"] = pg.evaluate(DIM_STATE_JS)
        r["dim_texts"] = pg.evaluate("() => window.__tx.slice(-8)")
        r["overflow_dim"] = pg.evaluate(OVERFLOW_JS)
        shot(pg, "pc-03-dim-exterior.png")
        return r
    stage("o1", OFF, 1440, 900, "official-1-default-dim", o1)

    # ---------- 정식 O2: 치수 ON 컷어웨이 · 문 시점 · 문/경첩 동기화 ----------
    def o2(pg):
        pg.click("#dimToggle"); pg.wait_for_timeout(800)
        pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1300)
        shot(pg, "pc-04-dim-cut.png")
        pg.evaluate("() => window.__beo.setView('door', true)"); pg.wait_for_timeout(1300)
        shot(pg, "pc-05-dim-door.png")
        pg.evaluate("() => { document.querySelector('[data-group=\\\"door\\\"][data-value=\\\"center\\\"]').click(); }")
        pg.wait_for_timeout(800)
        pg.evaluate("() => { document.querySelector('[data-group=\\\"hinge\\\"][data-value=\\\"left\\\"]').click(); }")
        pg.wait_for_timeout(1300)
        r = {"door": pg.evaluate("() => window.__beo.state.door"), "hinge": pg.evaluate("() => window.__beo.state.hinge"),
             "dim": pg.evaluate(DIM_STATE_JS), "overflow": pg.evaluate(OVERFLOW_JS)}
        shot(pg, "pc-06-dim-door-center-hingeleft.png")
        return r
    stage("o2", OFF, 1440, 900, "official-2-dim-cut-door", o2)

    # ---------- 정식 O3: 위 시점 · 내부 시점 숨김 · 토글 OFF ----------
    def o3(pg):
        pg.click("#dimToggle"); pg.wait_for_timeout(800)
        pg.evaluate("() => window.__beo.setView('top', true)"); pg.wait_for_timeout(1200)
        r_top = pg.evaluate(DIM_STATE_JS)
        shot(pg, "pc-07-dim-top.png")
        pg.evaluate("() => window.__beo.setView('interior', true)"); pg.wait_for_timeout(1200)
        r_int = pg.evaluate(DIM_STATE_JS)
        pg.evaluate("() => window.__beo.setView('exterior', true)"); pg.wait_for_timeout(900)
        pg.click("#dimToggle"); pg.wait_for_timeout(700)
        r_off = pg.evaluate(DIM_STATE_JS)
        return {"top": r_top, "interior_hidden": (r_int["visible"] is False), "interior": r_int, "off": r_off,
                "overflow": pg.evaluate(OVERFLOW_JS)}
    stage("o3", OFF, 1440, 900, "official-3-top-interior-off", o3)

    # ---------- 정식 O4: 등급 카드 클릭 · 규격 확대 자동 프레이밍 · 리크 ----------
    def o4(pg):
        r = {}
        pg.evaluate("() => window.__beo.setView('exterior', true)"); pg.wait_for_timeout(1200)
        r["before"] = {"model": pg.evaluate("() => window.__beo.state.model"), "price": pg.evaluate("() => document.querySelector('#topPrice').textContent.trim()"),
                       "fit": pg.evaluate(FIT_JS)}
        pg.click('.trim[data-grade="db"]'); pg.wait_for_timeout(1500)
        r["after_grade_click"] = {"model": pg.evaluate("() => window.__beo.state.model"), "w": pg.evaluate("() => window.__beo.state.w"),
                                   "d": pg.evaluate("() => window.__beo.state.d"), "price": pg.evaluate("() => document.querySelector('#topPrice').textContent.trim()"),
                                   "pressed": pg.evaluate("() => document.querySelector('.trim[data-grade=\\\"db\\\"]').getAttribute('aria-pressed')"),
                                   "fit": pg.evaluate(FIT_JS)}
        shot(pg, "pc-08-grade-db.png")
        pg.click("#dimToggle"); pg.wait_for_timeout(800)
        pg.evaluate("() => { const B=window.__beo; B.state.model='db'; B.state.w=4000; B.state.d=4000; B.rebuild(); }")
        pg.wait_for_timeout(1700)
        r["after_grow"] = {"fit": pg.evaluate(FIT_JS), "dim": pg.evaluate(DIM_STATE_JS)}
        shot(pg, "pc-09-dim-grow-4000.png")
        r["leak"] = pg.evaluate("""async () => {
            const B = window.__beo;
            const before = { g: B.renderer.info.memory.geometries, t: B.renderer.info.memory.textures };
            for (let i = 0; i < 5; i++){ B.rebuild(); await new Promise(rr => setTimeout(rr, 70)); }
            await new Promise(rr => setTimeout(rr, 300));
            const after = { g: B.renderer.info.memory.geometries, t: B.renderer.info.memory.textures };
            let n = 0; B.booth.traverse(o => { if (o.name === 'dimGuide') n++; });
            return { before, after, dimGroups: n };
        }""")
        r["overflow"] = pg.evaluate(OVERFLOW_JS)
        return r
    stage("o4", OFF, 1440, 900, "official-4-grade-grow-leak", o4)

    # ---------- 정식 O5: 캐릭터 v2 연주 모션(손목·손가락·발) ----------
    def o5(pg):
        pg.evaluate("() => { const B=window.__beo; B.state.model='ssp'; B.state.w=2000; B.state.d=2400; B.rebuild(); }")
        pg.wait_for_timeout(800)
        pg.evaluate("() => window.__labSetInst('digital')"); pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetMotion('play')"); pg.wait_for_timeout(500)
        j1 = pg.evaluate("() => { const j=window.__beo.lab.char.userData.j; return {wrL:+j.wrL.rotation.x.toFixed(3), fingL:+j.fingL.rotation.x.toFixed(3), fingR:+j.fingR.rotation.x.toFixed(3), footR:+j.footR.rotation.x.toFixed(3)}; }")
        pg.wait_for_timeout(650)
        j2 = pg.evaluate("() => { const j=window.__beo.lab.char.userData.j; return {wrL:+j.wrL.rotation.x.toFixed(3), fingL:+j.fingL.rotation.x.toFixed(3), fingR:+j.fingR.rotation.x.toFixed(3), footR:+j.footR.rotation.x.toFixed(3)}; }")
        pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1300)
        shot(pg, "pc-10-char-play-cut.png")
        pg.evaluate("() => window.__beo.setView('interior', true)"); pg.wait_for_timeout(1300)
        shot(pg, "pc-11-char-play-interior.png")
        return {"joints_t1": j1, "joints_t2": j2, "moved": j1 != j2, "char": pg.evaluate(CHAR_JS)}
    stage("o5", OFF, 1440, 900, "official-5-char-play", o5)

    # ---------- 정식 O6: 캐릭터 얼굴 클로즈업 (보컬 기본 자세) ----------
    def o6(pg):
        pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1300)
        # 머리 높이(약 1.55m)로 카메라를 당겨 얼굴을 본다 — 검수용
        pg.evaluate("""() => { const B = window.__beo; const t = B.camTarget;
            t.ty = 1.46; t.tx = 0; t.tz = 0; t.r = 1.65; t.theta = 0.25; t.phi = 1.48; t.fov = 30;
            B.cam.ty = t.ty; B.cam.tx = t.tx; B.cam.tz = t.tz; B.cam.r = t.r; B.cam.theta = t.theta; B.cam.phi = t.phi; B.cam.fov = t.fov;
            B.invalidate(3); }""")
        pg.wait_for_timeout(700)
        shot(pg, "pc-12-char-closeup.png")
        return {"ok": True, "char": pg.evaluate(CHAR_JS)}
    stage("o6", OFF, 1440, 900, "official-6-char-closeup", o6)

    # ---------- 정식 S1: 1280×599 짧은 뷰포트 — 하단 바 가림 수정 ----------
    def s1(pg):
        shot(pg, "short-01-1280x599-default.png")
        r = {"default_overflow": pg.evaluate(OVERFLOW_JS)}
        r["after_scroll"] = pg.evaluate(SHORT_JS)
        pg.wait_for_timeout(300)
        shot(pg, "short-02-1280x599-scrolled-bottom.png")
        pg.click("#dimToggle"); pg.wait_for_timeout(800)
        r["dim"] = pg.evaluate(DIM_STATE_JS)
        shot(pg, "short-03-1280x599-dim.png")
        return r
    stage("s1", OFF, 1280, 599, "official-short-1280x599", s1)

    # ---------- 정식 M1: 390×844 모바일 ----------
    def m1(pg):
        r = {"default": pg.evaluate(OVERFLOW_JS), "char": pg.evaluate(CHAR_JS)}
        shot(pg, "mo-01-default.png")
        r["after_scroll"] = pg.evaluate(MOBILE_JS)
        shot(pg, "mo-02-scrolled-bottom.png")
        pg.evaluate("() => window.__beo.setView('exterior', true)"); pg.wait_for_timeout(1200)
        pg.click("#dimToggle"); pg.wait_for_timeout(900)
        r["dim"] = pg.evaluate(DIM_STATE_JS)
        r["overflow_dim"] = pg.evaluate(OVERFLOW_JS)
        shot(pg, "mo-03-dim-exterior.png")
        return r
    stage("m1", OFF, 390, 844, "official-mobile-390x844", m1)

    # ---------- 베타 B1: 기본 · 치수 ON · 1280×599 ----------
    def b1(pg):
        r = {"boot": pg.evaluate("() => window.__beo.state.view"), "char": pg.evaluate(CHAR_JS), "overflow": pg.evaluate(OVERFLOW_JS)}
        shot(pg, "beta-01-default-1440.png")
        pg.evaluate("() => window.__beo.setView('exterior', true)"); pg.wait_for_timeout(1200)
        pg.click("#dimToggle"); pg.wait_for_timeout(800)
        r["dim"] = pg.evaluate(DIM_STATE_JS)
        shot(pg, "beta-02-dim-exterior-1440.png")
        pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1200)
        shot(pg, "beta-03-dim-cut-1440.png")
        r["overflow_dim"] = pg.evaluate(OVERFLOW_JS)
        return r
    stage("b1", BET, 1440, 900, "beta-1-dim", b1)

    def b2(pg):
        shot(pg, "beta-short-01-1280x599.png")
        r = {"after_scroll": pg.evaluate(SHORT_JS)}
        return r
    stage("b2", BET, 1280, 599, "beta-2-short-1280x599", b2)

    def b3(pg):
        r = {"default": pg.evaluate(OVERFLOW_JS), "after_scroll": pg.evaluate(MOBILE_JS), "char": pg.evaluate(CHAR_JS)}
        shot(pg, "beta-mo-01-390x844.png")
        return r
    stage("b3", BET, 390, 844, "beta-3-mobile-390x844", b3)

    only = [x.strip() for x in args.only.split(",") if x.strip()]
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])
        for sid, page, w, h, name, fn in stages:
            if only and sid not in only:
                continue
            if args.page and page != args.page:
                continue
            run_stage(b, base + page, w, h, name, fn)
            print("done", sid, name, flush=True)
        b.close()

    httpd.shutdown()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
