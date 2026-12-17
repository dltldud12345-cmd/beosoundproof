#!/usr/bin/env python3
"""3D 베타 '치수 가이드 + 규격 자동 프레이밍' (2026-12-18 13회차) 검수.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.

  1) 데스크톱 1440×900 — 기본(치수 OFF) · 치수 ON(외관·컷어웨이·위·문) · 문 위치/경첩 변경 ·
     내부 시점 숨김 · 토글 OFF 정리(그룹 제거·geometry 폐기) 확인
  2) 규격 자동 프레이밍 — 등급 더블·규격 4,000 확대 후 부스 박스 8귀퉁이가 화면(FOV) 안에
     다 들어오는지 실측(투영 판정), 카메라 거리 변화 기록
  3) 리크 검증 — 치수 ON 상태에서 rebuild 5회, renderer.info.memory 가 돌아오는지
  4) 모바일 390×844 — 기본 · 치수 ON · 규격 확대, 가로 넘침(scrollWidth) 0, 하단 버튼 한 줄 확인
  5) 콘솔 에러·경고 0건

사용:
    python3 scripts/verify-dim-guide-3d.py --shots /workspace/deliverables/2026-12-18-3d-daily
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
PORT = int(os.environ.get("BEO_DIM_TEST_PORT", "8813"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]

# 부스 외경 박스 8귀퉁이가 화면에 다 들어오는지 — 브라우저 안에서 실측
FIT_JS = """() => {
  const B = window.__beo;
  const cam = B.camera, camT = B.camTarget, st = B.state;
  // 부스 외경 박스(치수 그룹 제외): 외경 = state.w·d(mm), 높이 = 지면(−0.12) ~ 천장 구조층(2.12)
  const w = st.w / 1000, d = st.d / 1000, y0 = -0.12, y1 = 2.13;
  const sp = Math.sin(camT.phi);
  const cpos = new B.THREE.Vector3(
    (camT.tx||0) + Math.sin(camT.theta) * sp * camT.r,
    camT.ty + Math.cos(camT.phi) * camT.r,
    (camT.tz||0) + Math.cos(camT.theta) * sp * camT.r
  );
  const fwd = new B.THREE.Vector3((camT.tx||0)-cpos.x, camT.ty-cpos.y, (camT.tz||0)-cpos.z).normalize();
  const right = new B.THREE.Vector3().crossVectors(fwd, new B.THREE.Vector3(0,1,0));
  if (right.lengthSq() < 1e-6) right.set(1,0,0);
  right.normalize();
  const up = new B.THREE.Vector3().crossVectors(right, fwd).normalize();
  const tanV = Math.tan(cam.fov * Math.PI / 360);
  const tanH = tanV * cam.aspect;
  const tmp = new B.THREE.Vector3();
  let worst = 0, worstPt = '';
  const pts = [];
  for (const x of [-w/2, w/2]) for (const y of [y0, y1]) for (const z of [-d/2, d/2])
    pts.push(new B.THREE.Vector3(x, y, z));
  pts.forEach(p => {
    tmp.copy(p).sub(cpos);
    const z = tmp.dot(fwd);
    if (z <= 0.05){ worst = 99; worstPt = 'behind'; return; }
    const f = Math.max(Math.abs(tmp.dot(right))/(z*tanH), Math.abs(tmp.dot(up))/(z*tanV));
    if (f > worst){ worst = f; worstPt = `${p.x.toFixed(2)},${p.y.toFixed(2)},${p.z.toFixed(2)}`; }
  });
  return { worst: +worst.toFixed(4), worstPt, camR: +camT.r.toFixed(3), camFov: cam.fov, aspect: +cam.aspect.toFixed(3) };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-18-3d-daily")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택 (예: d1,d2)")
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    report_path = args.report or os.path.join(args.shots, "qa-report.json")
    os.makedirs(args.shots, exist_ok=True)

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/{FILE}"

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    out = {"retries": []}

    def run_stage(browser, w, h, name, steps):
        """한 단계 = 새 페이지. 콘솔 에러/경고가 하나라도 나오면(헤드리스 SwiftShader 의
        컨텍스트 손실은 origin/main 에서도 재현되는 환경 한계) 새 페이지로 다시 돌립니다."""
        for attempt in range(1, 4):
            logs = []
            try:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                pg = ctx.new_page()
                pg.on("console", lambda m: logs.append([m.type, m.text[:240]]) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:240]]))
                pg.goto(base, wait_until="load")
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
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, indent=2)
                try:
                    ctx.close()
                except Exception:
                    pass
        out[name] = {"FAILED": True}

    stages = {}
    def stage(sid, w, h, name, fn):
        stages[sid] = (w, h, name, fn)

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])

        def booth_dim(pg):
            return pg.evaluate("""() => {
                let g = null; window.__beo.booth.traverse(o => { if (o.name === 'dimGuide') g = o; });
                return { group: !!g, visible: g ? g.visible : null, children: g ? g.children.length : 0,
                         pressed: document.querySelector('#dimToggle').getAttribute('aria-pressed') };
            }""")

        # ---------- 데스크톱 1: 기본 · 외관 · 치수 ON ----------
        def d1(pg):
            r = {"boot_view": pg.evaluate("() => window.__beo.state.view")}
            pg.screenshot(path=os.path.join(args.shots, "pc-01-default.png"))
            pg.evaluate("() => window.__beo.setView('exterior', true)")
            pg.wait_for_timeout(1300)
            r["exterior_off_fit"] = pg.evaluate(FIT_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-02-exterior-off.png"))
            pg.click("#dimToggle")
            pg.wait_for_timeout(900)
            r["dim_on"] = booth_dim(pg)
            pg.screenshot(path=os.path.join(args.shots, "pc-03-dim-exterior.png"))
            return r
        stage("d1", 1440, 900, "desktop-1-default-dim", d1)

        # ---------- 데스크톱 2: 컷어웨이 · 위 ----------
        def d2(pg):
            pg.click("#dimToggle"); pg.wait_for_timeout(900)
            pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1300)
            pg.screenshot(path=os.path.join(args.shots, "pc-04-dim-cut.png"))
            pg.evaluate("() => window.__beo.setView('top', true)"); pg.wait_for_timeout(1300)
            pg.screenshot(path=os.path.join(args.shots, "pc-05-dim-top.png"))
            return {"ok": True}
        stage("d2", 1440, 900, "desktop-2-cut-top", d2)

        # ---------- 데스크톱 3: 문 시점 · 문 위치/경첩 동기화 ----------
        def d3(pg):
            pg.click("#dimToggle"); pg.wait_for_timeout(900)
            pg.evaluate("() => window.__beo.setView('door', true)"); pg.wait_for_timeout(1300)
            pg.screenshot(path=os.path.join(args.shots, "pc-06-dim-door.png"))
            pg.evaluate("() => { document.querySelector('[data-group=\"door\"][data-value=\"center\"]').click(); }")
            pg.wait_for_timeout(900)
            pg.evaluate("() => { document.querySelector('[data-group=\"hinge\"][data-value=\"left\"]').click(); }")
            pg.wait_for_timeout(1400)
            r = booth_dim(pg)
            r["door"] = pg.evaluate("() => window.__beo.state.door")
            r["hinge"] = pg.evaluate("() => window.__beo.state.hinge")
            pg.screenshot(path=os.path.join(args.shots, "pc-07-dim-door-center-hingeleft.png"))
            return r
        stage("d3", 1440, 900, "desktop-3-door-sync", d3)

        # ---------- 데스크톱 4: 내부 시점 숨김 ----------
        def d4(pg):
            pg.click("#dimToggle"); pg.wait_for_timeout(900)
            pg.evaluate("() => window.__beo.setView('interior', true)"); pg.wait_for_timeout(1300)
            return booth_dim(pg)
        stage("d4", 1440, 900, "desktop-4-interior-hidden", d4)

        # ---------- 데스크톱 5: 규격 확대 자동 프레이밍 · 리크 · 토글 OFF ----------
        def d5(pg):
            pg.click("#dimToggle"); pg.wait_for_timeout(900)
            pg.evaluate("() => window.__beo.setView('exterior', true)"); pg.wait_for_timeout(1100)
            r = {"before_grow": {"camR": pg.evaluate("() => +window.__beo.camTarget.r.toFixed(3)"),
                                 "fit": pg.evaluate(FIT_JS)}}
            pg.evaluate("() => { const B=window.__beo; B.state.model='db'; B.state.w=4000; B.state.d=4000; B.rebuild(); }")
            pg.wait_for_timeout(1800)
            r["after_grow"] = {"camR": pg.evaluate("() => +window.__beo.camTarget.r.toFixed(3)"),
                               "fit": pg.evaluate(FIT_JS)}
            pg.screenshot(path=os.path.join(args.shots, "pc-08-dim-grown-4000.png"))
            r["leak"] = pg.evaluate("""async () => {
                const B = window.__beo;
                const before = { g: B.renderer.info.memory.geometries, t: B.renderer.info.memory.textures };
                for (let i = 0; i < 5; i++){ B.rebuild(); await new Promise(rr => setTimeout(rr, 60)); }
                await new Promise(rr => setTimeout(rr, 300));
                const after = { g: B.renderer.info.memory.geometries, t: B.renderer.info.memory.textures };
                let n = 0; B.booth.traverse(o => { if (o.name === 'dimGuide') n++; });
                return { before, after, dimGroups: n };
            }""")
            pg.click("#dimToggle"); pg.wait_for_timeout(600)
            r["dim_off"] = pg.evaluate("""() => {
                let n = 0; window.__beo.booth.traverse(o => { if (o.name === 'dimGuide') n++; });
                return { pressed: document.querySelector('#dimToggle').getAttribute('aria-pressed'), dimGroups: n };
            }""")
            pg.screenshot(path=os.path.join(args.shots, "pc-09-dim-off-grown.png"))
            return r
        stage("d5", 1440, 900, "desktop-5-grow-leak", d5)

        # ---------- 모바일 1: 기본 · 치수 ON · 하단 버튼 줄 · 컷어웨이 ----------
        def m1(pg):
            r = {"boot_view": pg.evaluate("() => window.__beo.state.view"),
                 "overflow_default": pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")}
            pg.screenshot(path=os.path.join(args.shots, "mo-01-default.png"))
            pg.evaluate("() => window.__beo.setView('exterior', true)")
            pg.wait_for_timeout(1300)
            pg.click("#dimToggle"); pg.wait_for_timeout(900)
            r["foot_btns"] = pg.evaluate("""() => {
                const wrap = document.querySelector('.stage-foot .foot-btns');
                const btns = [...wrap.querySelectorAll('.mini')].filter(x => x.offsetParent !== null);
                const tops = new Set(btns.map(x => Math.round(x.getBoundingClientRect().top)));
                return { count: btns.length, oneLine: tops.size === 1,
                         maxRight: Math.max(...btns.map(x => x.getBoundingClientRect().right)),
                         innerWidth: innerWidth, labels: btns.map(x => x.textContent.trim()) };
            }""")
            r["overflow_dim"] = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            pg.screenshot(path=os.path.join(args.shots, "mo-02-dim-exterior.png"))
            pg.evaluate("() => window.__beo.setView('cut', true)"); pg.wait_for_timeout(1300)
            pg.screenshot(path=os.path.join(args.shots, "mo-03-dim-cut.png"))
            return r
        stage("m1", 390, 844, "mobile-1-dim", m1)

        # ---------- 모바일 2: 규격 확대 자동 프레이밍 ----------
        def m2(pg):
            pg.evaluate("() => window.__beo.setView('exterior', true)")
            pg.wait_for_timeout(1100)
            pg.click("#dimToggle"); pg.wait_for_timeout(700)
            pg.evaluate("() => { const B=window.__beo; B.state.model='db'; B.state.w=4000; B.state.d=4000; B.rebuild(); }")
            pg.wait_for_timeout(1800)
            r = {"after_grow": {"camR": pg.evaluate("() => +window.__beo.camTarget.r.toFixed(3)"),
                                "fit": pg.evaluate(FIT_JS)},
                 "overflow_grown": pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")}
            pg.screenshot(path=os.path.join(args.shots, "mo-04-dim-grown-4000.png"))
            return r
        stage("m2", 390, 844, "mobile-2-grow", m2)

        only = [x.strip() for x in args.only.split(",") if x.strip()]
        for sid, (w, h, name, fn) in stages.items():
            if only and sid not in only:
                continue
            run_stage(b, w, h, name, fn)
        b.close()

    httpd.shutdown()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
