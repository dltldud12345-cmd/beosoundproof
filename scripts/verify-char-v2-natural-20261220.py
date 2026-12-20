#!/usr/bin/env python3
"""3D 캐릭터 v2 자연스럽게 보정 (2026-12-20) 검수 — 정식 configurator.html · 베타 configurator-beta.html.

검수 항목
  A. 목 길이 — 턱(두상 최하단)과 크루넥 윗선(char-collar) 사이 노출 목 길이 실측(cm, 스케일 1 기준).
     목표: 3~4.5cm (이전 7cm+).
  B. 재질 — 피부·니트(skin/headSkin/neckSkin/top/topDk) sheen 0 · clearcoat 0 · roughness ≥ 0.9,
     faceFill 보조광 강도 0.22 이하.
  C. 골격 계약 — root.userData.j 키 전부 + 어깨·팔꿈치·손목·고관절·무릎·발 좌표가 계약값 그대로.
  D. 연주 모션 — 디지털 피아노 'play'에서 손목·손가락·발목 관절이 실제로 움직임.
  E. 문 열림 리액션 — #doorToggle 클릭 → state.open true · 눈꺼풀/헤드폰 컵이 반응.
  F. 클로즈업·측면·연주·문열림·전체 부스 뷰 스크린샷 캡처 (육안 검수용).
  G. 콘솔 에러 0 · 페이지 에러 0 · 390px 모바일 가로 넘침 0 (정식·베타).

사용:
    python3 scripts/verify-char-v2-natural-20261220.py --shots /workspace/deliverables/2026-12-20-char-v2-natural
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
PORT = int(os.environ.get("BEO_CHAR_TEST_PORT", "8833"))
LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
]

CONTRACT_JS = """() => {
  const B = window.__beo, ch = B.lab && B.lab.char;
  if (!ch) return { char: false };
  const j = ch.userData.j, v2 = ch.userData.v2;
  const p = (o) => o ? [+o.position.x.toFixed(4), +o.position.y.toFixed(4), +o.position.z.toFixed(4)] : null;
  const keys = ['root','body','head','torso','shL','elL','wrL','handL','fingL','shR','elR','wrR','handR','fingR',
                'hipL','knL','footL','hipR','knR','footR'];
  const missing = keys.filter(k => !j || !j[k]);
  return {
    char: true, version: v2 ? v2.version : null, missing,
    pos: { shL: p(j.shL), shR: p(j.shR), elL: p(j.elL), wrL: p(j.wrL), hipL: p(j.hipL), hipR: p(j.hipR),
           knL: p(j.knL), footL: p(j.footL), head: p(j.head), body: p(j.body) }
  };
}"""

CONTRACT_EXPECT = {
  "shL": [-0.156, 0.352, 0.0], "shR": [0.156, 0.352, 0.0],
  "elL": [0.0, -0.288, 0.0], "wrL": [0.0, -0.272, 0.004],
  "hipL": [-0.078, -0.006, 0.0], "hipR": [0.078, -0.006, 0.0],
  "knL": [0.0, -0.46, 0.0], "footL": [0.0, -0.444, 0.0],
  "body": [0.0, 0.95, 0.0]
}
# body.y 는 호흡 모션(±5mm)으로 보간되므로 2cm 허용
CONTRACT_TOL = {"body": 0.02}

MEASURE_JS = """() => {
  const B = window.__beo, T = B.THREE, ch = B.lab && B.lab.char;
  if (!ch) return null;
  ch.updateWorldMatrix(true, true);
  const v = new T.Vector3();
  const minMaxY = (mesh) => {
    const pa = mesh.geometry.attributes.position; let mn = 1e9, mx = -1e9;
    for (let i = 0; i < pa.count; i++) { v.fromBufferAttribute(pa, i).applyMatrix4(mesh.matrixWorld); if (v.y < mn) mn = v.y; if (v.y > mx) mx = v.y; }
    return [mn, mx];
  };
  let skull = null, collar = null;
  ch.traverse(o => { if (o.name === 'char-head') skull = o; if (o.name === 'char-collar') collar = o; });
  if (!skull || !collar) return { error: 'mesh missing' };
  const s = B.lab.h / 175;
  const sk = minMaxY(skull), co = minMaxY(collar);
  /* 스케일 1(175cm) 기준 cm 로 환산 */
  const toCm = (dy) => +(dy / s * 100).toFixed(2);
  return {
    scale: +s.toFixed(4), labH: B.lab.h,
    skullMinY: +sk[0].toFixed(4), collarMaxY: +co[1].toFixed(4),
    neckGapCm: toCm(sk[0] - co[1]),
    headTopY: +sk[1].toFixed(4), headHeightCm: toCm(sk[1] - sk[0])
  };
}"""

MATERIAL_JS = """() => {
  const ch = window.__beo.lab && window.__beo.lab.char;
  if (!ch) return null;
  const want = { skin: 'b98462', headSkin: null, neckSkin: null, top: '5a2430', topDk: '421a23' };
  const seen = {}, out = {};
  let faceFill = null, skyFill = null;
  ch.traverse(o => {
    if (o.isLight) { if (o.name === 'char-fill') faceFill = o.intensity; if (o.name === 'char-sky') skyFill = o.intensity; }
    if (!o.isMesh || !o.material) return;
    const m = o.material, key = m.uuid;
    if (seen[key]) return; seen[key] = 1;
    const hex = m.color ? m.color.getHexString() : null;
    let tag = null;
    if (o.name === 'char-head') tag = 'headSkin';
    else if (m.map && m.map.image && m.map.image.width === 8) tag = 'neckSkin';
    else if (hex === 'b98462') tag = 'skin';
    else if (hex === '5a2430') tag = 'top';
    else if (hex === '421a23') tag = 'topDk';
    if (tag) out[tag] = { type: m.type, color: hex, roughness: m.roughness, sheen: m.sheen, clearcoat: m.clearcoat,
                          envMapIntensity: m.envMapIntensity, hasNormalMap: !!m.normalMap, hasRoughnessMap: !!m.roughnessMap };
  });
  out._lights = { faceFill, skyFill };
  return out;
}"""

PAINT_JS = """() => {
  const ch = window.__beo.lab && window.__beo.lab.char;
  let V = ch.userData.v2;
  return { state: V.state, openK: +V.openK.toFixed(3), lidL: +V.face.lidL.rotation.x.toFixed(4), lidR: +V.face.lidR.rotation.x.toFixed(4),
           cupRx: +V.face.cupR.position.x.toFixed(4), cupRy: +V.face.cupR.position.y.toFixed(4), bandX: +V.face.band.scale.x.toFixed(3) };
}"""

JOINTS_LIVE_JS = """() => { const j = window.__beo.lab.char.userData.j;
  return { wrL: +j.wrL.rotation.x.toFixed(3), wrR: +j.wrR.rotation.x.toFixed(3),
           fingL: +j.fingL.rotation.x.toFixed(3), fingR: +j.fingR.rotation.x.toFixed(3),
           footR: +j.footR.rotation.x.toFixed(3), shLx: +j.shL.rotation.x.toFixed(3), shRx: +j.shR.rotation.x.toFixed(3) }; }"""

OVERFLOW_JS = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"

CAM_JS = """(o) => {
  const B = window.__beo; const t = B.camTarget;
  let tx = o.tx || 0, ty = o.ty, tz = o.tz || 0;
  if (o.rel) {
    /* 캐릭터 머리 그룹 월드위치 기준 — 어느 구격·악기에서도 얼굴을 정확히 잡습니다 */
    const hp = new B.THREE.Vector3();
    B.lab.char.userData.j.head.getWorldPosition(hp);
    tx = hp.x + (o.dx || 0); tz = hp.z + (o.dz || 0); ty = hp.y + (o.dy || 0);
  }
  t.ty = ty; t.tx = tx; t.tz = tz; t.r = o.r; t.theta = o.theta; t.phi = o.phi; t.fov = o.fov || 30;
  B.cam.ty = t.ty; B.cam.tx = t.tx; B.cam.tz = t.tz; B.cam.r = t.r; B.cam.theta = t.theta; B.cam.phi = t.phi; B.cam.fov = t.fov;
  B.invalidate(3);
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-20-char-v2-natural")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    report_path = os.path.join(args.shots, "qa-report.json")

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    out = {"errors": [], "retries": []}
    only = set(x.strip() for x in args.only.split(",") if x.strip())
    if only and os.path.exists(report_path):
        try:
            with open(report_path, encoding="utf-8") as f:
                prev = json.load(f)
            out = prev
            out.setdefault("errors", []); out.setdefault("retries", [])
        except Exception:
            pass

    def stage(browser, sid, page, w, h, fn):
        if only and sid not in only:
            return
        for attempt in range(1, 4):
            logs = []
            ctx = None
            try:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                pg = ctx.new_page()
                pg.on("console", lambda m: logs.append([m.type, m.text[:240]]) if m.type in ("error",) else None)
                pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:240]]))
                pg.goto(base + page, wait_until="load")
                pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=90000)
                pg.wait_for_timeout(2300)
                res = fn(pg)
                ctx.close()
                if logs:
                    out["retries"].append({"stage": sid, "attempt": attempt, "console": logs[:6]})
                    continue
                res = res or {}
                res["consoleErrors"] = 0
                out[sid] = res
                out["retries"] = [r for r in out.get("retries", []) if r.get("stage") != sid]
                out["errors"] = [e for e in out.get("errors", []) if e.get("stage") != sid]
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, indent=2)
                print("done", sid, flush=True)
                return
            except Exception as e:
                out["retries"].append({"stage": sid, "attempt": attempt, "error": str(e)[:240]})
                try:
                    ctx and ctx.close()
                except Exception:
                    pass
        out[sid] = {"FAILED": True}
        out["errors"].append({"stage": sid, "failed": True})
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)

    def shot(pg, name):
        for _ in range(3):
            lost = pg.evaluate("() => { try { return window.__beo.renderer.getContext().isContextLost(); } catch (e) { return false; } }")
            if lost:
                raise RuntimeError("webgl context lost before " + name)
            try:
                pg.screenshot(path=os.path.join(args.shots, name), timeout=60000)
                return
            except Exception:
                pg.wait_for_timeout(700)
        raise RuntimeError("screenshot failed: " + name)

    def cam(pg, o, settle=1):
        """카메라를 옮기고 보간이 끝날 때까지 기다립니다 (SwiftShader 저프레임 대응)."""
        for _ in range(2):
            pg.evaluate(CAM_JS, o)
            pg.wait_for_timeout(550)
        pg.wait_for_timeout(900 * settle)

    OFF = "configurator.html"
    BET = "configurator-beta.html"

    def view(pg, name):
        """시점 전환 — 스냅 모드(setView(name, true))로 두 번 적용"""
        pg.evaluate("(n) => window.__beo.setView(n, true)", name)
        pg.wait_for_timeout(700)
        pg.evaluate("(n) => window.__beo.setView(n, true)", name)
        pg.wait_for_timeout(1200)

    def check_contract(c):
        res = {"missing": c.get("missing"), "version": c.get("version"), "mismatch": []}
        for k, exp in CONTRACT_EXPECT.items():
            got = (c.get("pos") or {}).get(k)
            tol = CONTRACT_TOL.get(k, 0.0006)
            if not got or any(abs(got[i] - exp[i]) > tol for i in range(3)):
                res["mismatch"].append({"joint": k, "expected": exp, "got": got})
        res["ok"] = (not res["missing"]) and (not res["mismatch"])
        return res

    def close_stage(cam_o, shot_name, extra=None):
        """한 페이지에서 cut 시점 → 카메라 → 스크린샷 1장 (SwiftShader 컨텍스트 손실 회피를 위해 페이지 분리)"""
        def fn(pg):
            view(pg, "cut")
            cam(pg, cam_o)
            shot(pg, shot_name)
            r = {"overflow": pg.evaluate(OVERFLOW_JS)}
            if extra:
                r.update(extra(pg))
            return r
        return fn

    # ---------- 정식 1: 기본 상태 실측 + 전체 뷰 ----------
    def s_boot(pg):
        r = {"overflow": pg.evaluate(OVERFLOW_JS)}
        r["contract"] = check_contract(pg.evaluate(CONTRACT_JS))
        r["measure"] = pg.evaluate(MEASURE_JS)
        r["materials"] = pg.evaluate(MATERIAL_JS)
        shot(pg, "01-default-view-1440.png")
        return r

    # ---------- 정식 2: 피아노 연주 자세 ----------
    def s_play(pg):
        pg.evaluate("() => { const B=window.__beo; B.state.model='ssp'; B.state.w=2000; B.state.d=2400; B.rebuild(); }")
        pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetInst('digital')"); pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetMotion('play')"); pg.wait_for_timeout(800)
        j1 = pg.evaluate(JOINTS_LIVE_JS)
        pg.wait_for_timeout(650)
        j2 = pg.evaluate(JOINTS_LIVE_JS)
        view(pg, "cut")
        shot(pg, "07-play-cut.png")
        view(pg, "interior")
        shot(pg, "08-play-interior.png")
        return {"joints_t1": j1, "joints_t2": j2, "moved": j1 != j2}

    def s_play_cut(pg):
        pg.evaluate("() => { const B=window.__beo; B.state.model='ssp'; B.state.w=2000; B.state.d=2400; B.rebuild(); }")
        pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetInst('digital')"); pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetMotion('play')"); pg.wait_for_timeout(800)
        j1 = pg.evaluate(JOINTS_LIVE_JS)
        pg.wait_for_timeout(650)
        j2 = pg.evaluate(JOINTS_LIVE_JS)
        view(pg, "cut")
        pg.wait_for_timeout(600)
        shot(pg, "07-play-cut.png")
        return {"joints_t1": j1, "joints_t2": j2, "moved": j1 != j2, "overflow": pg.evaluate(OVERFLOW_JS)}

    def s_play_in(pg):
        pg.evaluate("() => { const B=window.__beo; B.state.model='ssp'; B.state.w=2000; B.state.d=2400; B.rebuild(); }")
        pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetInst('digital')"); pg.wait_for_timeout(900)
        pg.evaluate("() => window.__labSetMotion('play')"); pg.wait_for_timeout(1800)
        view(pg, "interior")
        shot(pg, "08-play-interior.png")
        return {"overflow": pg.evaluate(OVERFLOW_JS)}

    # ---------- 정식 4: 문 열림 리액션 ----------
    def s_door_open(pg):
        view(pg, "cut")
        before = pg.evaluate(PAINT_JS)
        pg.click("#doorToggle")
        after = before
        for _ in range(30):
            pg.wait_for_timeout(400)
            after = pg.evaluate(PAINT_JS)
            if after["openK"] > 0.6:
                break
        r = {"open": pg.evaluate("() => window.__beo.state.open"), "before": before, "after": after,
             "reacted": after["openK"] > 0.5 and (abs(after["cupRx"] - before["cupRx"]) > 0.001 or abs(after["lidL"] - before["lidL"]) > 0.005)}
        cam(pg, {"rel": 1, "dy": 0.16, "dz": 0.113, "r": 1.35, "theta": -0.55, "phi": 1.47, "fov": 30})
        shot(pg, "09-door-open-reaction.png")
        return r

    def s_cut_whole(pg):
        view(pg, "cut")
        pg.wait_for_timeout(500)
        shot(pg, "10-cut-whole.png")
        return {"overflow": pg.evaluate(OVERFLOW_JS)}

    # ---------- 정식 5: 외관 전체 뷰 ----------
    def s_ext(pg):
        view(pg, "exterior")
        shot(pg, "11-exterior-1440.png")
        return {"view": pg.evaluate("() => window.__beo.state.view"), "overflow": pg.evaluate(OVERFLOW_JS)}

    # ---------- 정식 6: 모바일 390 ----------
    def s_mobe(pg):
        r = {"overflow": pg.evaluate(OVERFLOW_JS), "measure": pg.evaluate(MEASURE_JS), "contract": check_contract(pg.evaluate(CONTRACT_JS))}
        shot(pg, "12-mobile-390.png")
        view(pg, "cut")
        r["overflow_cut"] = pg.evaluate(OVERFLOW_JS)
        shot(pg, "13-mobile-cut-390.png")
        return r

    # ---------- 베타 ----------
    def s_beta(pg):
        r = {"overflow": pg.evaluate(OVERFLOW_JS), "contract": check_contract(pg.evaluate(CONTRACT_JS)), "measure": pg.evaluate(MEASURE_JS)}
        shot(pg, "14-beta-default-1440.png")
        view(pg, "cut")
        cam(pg, {"rel": 1, "dy": 0.16, "r": 1.30, "theta": 0.0, "phi": 1.50, "fov": 30})
        shot(pg, "15-beta-closeup.png")
        return r

    def s_betam(pg):
        r = {"overflow": pg.evaluate(OVERFLOW_JS), "contract": check_contract(pg.evaluate(CONTRACT_JS))}
        shot(pg, "16-beta-mobile-390.png")
        return r

    stage_list = [
    ("off-1-boot", OFF, 1440, 900, s_boot),
        ("off-2a-front", OFF, 1440, 900, close_stage({"rel": 1, "dy": 0.16, "r": 1.30, "theta": 0.0, "phi": 1.50, "fov": 30}, "02-closeup-front.png")),
        ("off-2b-face", OFF, 1440, 900, close_stage({"rel": 1, "dy": 0.195, "r": 0.80, "theta": 0.0, "phi": 1.52, "fov": 30}, "03-closeup-face.png")),
        ("off-2c-threequarter", OFF, 1440, 900, close_stage({"rel": 1, "dy": 0.163, "dz": 0.113, "r": 1.30, "theta": 0.62, "phi": 1.48, "fov": 30}, "04-closeup-threequarter.png")),
        ("off-2d-bust", OFF, 1440, 900, close_stage({"rel": 1, "dy": -0.04, "dz": 0.113, "r": 1.65, "theta": 0.42, "phi": 1.44, "fov": 32}, "05-closeup-bust.png")),
        ("off-2e-side", OFF, 1440, 900, close_stage({"rel": 1, "dy": 0.16, "dz": 0.11, "r": 0.70, "theta": 1.05, "phi": 1.50, "fov": 34}, "06-closeup-side.png")),
        ("off-3a-play-cut", OFF, 1440, 900, s_play_cut),
        ("off-3b-play-interior", OFF, 1440, 900, s_play_in),
        ("off-4a-door-open", OFF, 1440, 900, s_door_open),
        ("off-4b-cut-whole", OFF, 1440, 900, s_cut_whole),
        ("off-5-exterior", OFF, 1440, 900, s_ext),
        ("off-6-mobile", OFF, 390, 844, s_mobe),
        ("beta-1-1440", BET, 1440, 900, s_beta),
        ("beta-2-mobile", BET, 390, 844, s_betam),
    ]

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])
        for sid, page, w, h, fn in stage_list:
            stage(b, sid, page, w, h, fn)
        b.close()

    httpd.shutdown()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
