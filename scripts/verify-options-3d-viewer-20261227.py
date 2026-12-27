#!/usr/bin/env python3
"""고객 전용 3D 옵션 선택 모드 검수 — options.html · configurator-beta.html (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다. 운영 DB·외부 요청 없음.

  A) options.html 390×844 — 은평 다락방 샘플(1,300×2,000×1,750 · 가명 고객A · `?c=` 코드)
     · 기본은 2D SVG · `2D | 3D로 돌려 보기` 세그먼트 토글(터치 44px)
     · `3D로 돌려 보기` 원탭 → 같은 영역 안 configurator-beta.html?embed=1&exact=1&view=cut iframe
       로딩 중 '전용 3D 설계도를 불러오는 중…' 스켈레톤/스피너 → `beo:3d-ready` 받으면 페이드 인
     · iframe 안 ?embed=1 UI 숨김(헤더·패널·가격바·도구) · 캔버스가 영역을 꽉 채움
     · 1,300×2,000×1,750 실제 비율(최소 가로 1,500mm 보정을 건너뜀) · 높이 1,750 비율(×1750/2280)
     · 좌상단 '고객A 님 전용 3D' + '1,300 × 2,000 × 1,750 mm' 미니 뱃지 — 라벨 겹침 0
     · 세로결 프리미엄 → 투톤 모던 → 하단 아트보드 색 → 시창·위치·프로젝트창·조명·색온도·마루·
       아트보드 색·라인타공 추가 1면 까지 postMessage 로 iframe 이 새로고침 없이(마커 유지) 즉시 반영
     · 2D ↔ 3D 왕복에도 iframe 1개 그대로 · 3D 아래 1줄 안내 · 가로 넘침 0 · 터치 44px · 콘솔 오류 0
  B) 360×800 — 2D/3D 모두 넘침 0 · 뱃지가 스테이지 밖으로 넘치지 않음 · 터치 44px
  C) 1440×900 — 2단 레이아웃 유지 · 3D 로드·실제 비율 · 넘침 0
  D) 결과 화면 `?r=` 390 — 미리보기 카드 유지 · 3D 동작 · '선택 다시 수정하기' 뒤에도 iframe 유지
  E) configurator-beta.html 일반 접속 보존 — ?embed·?exact 없이 열면 기존 동작 그대로
     (헤더·패널 노출 · 최소 규격 보정 1,500 유지 · 뱃지 숨김) · 360px 높이 미리보기 칩 겹침 해소
     · `?embed=1&exact=1` 단독 진입도 1,300mm 실제 비율 · view=cut · 뱃지

고객명은 환경변수 BEO_CASE_NAME 으로만 넘깁니다(저장소·기본값에 실명을 남기지 않기 위함 · 기본 '고객A').
검수용 계약 금액은 실제 계약 금액이 아닌 예시값(BEO_SAMPLE_AMT, 기본 3,600,000원)입니다.

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
      python3 scripts/verify-options-3d-viewer-20261227.py --shots /workspace/shots/options-3d-viewer-20261227
"""
import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_OPT_3D_TEST_PORT", "8898"))
CASE_NAME = os.environ.get("BEO_CASE_NAME", "고객A")
SAMPLE_AMT = int(os.environ.get("BEO_SAMPLE_AMT", "3600000"))
SHOTS_DEFAULT = os.path.join("/workspace/shots", "options-3d-viewer-20261227")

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
    """assets/option-select.js encodeContract 와 같은 JSON 규격(v=1, t='c') — 은평 다락방 프리셋."""
    c = {
        "v": 1, "t": "c", "id": "20261227-01", "n": CASE_NAME, "g": "single",
        "w": 1300, "d": 2000, "h": 1750, "dw": 600, "amt": SAMPLE_AMT, "dep": 1,
        "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    c.update(kw)
    return b64u(c)


def make_result(contract_obj, sel, at="2026-12-27"):
    """encodeResult 와 같은 JSON 규격(v=1, t='r', s=선택, at=날짜)."""
    o = dict(contract_obj)
    o.pop("t", None)
    o["v"] = 1
    o["t"] = "r"
    o["s"] = sel
    o["at"] = at
    return b64u(o)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


SMALL_TARGETS_JS = """() => {
  const sel = 'button, a[href], summary, select, textarea, input:not([type=hidden]):not([type=checkbox]):not([type=radio])';
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    if (el.closest('[hidden]')) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return;
    if (r.height < 44 || r.width < 44) out.push({tag: el.tagName, id: el.id, cls: String(el.className || '').slice(0, 36), w: Math.round(r.width), h: Math.round(r.height), tx: (el.innerText || el.value || '').trim().slice(0, 18)});
  });
  return out;
}"""

# iframe 안(?embed=1)에서 숨겨져야 할 UI 와 캔버스 크기
EMBED_UI_JS = """() => {
  const disp = s => { const el = document.querySelector(s); if (!el) return 'missing'; return getComputedStyle(el).display; };
  const rect = s => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); return {l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height)}; };
  const st = window.__beo && window.__beo.state;
  return {
    topbar: disp('.topbar'), panel: disp('.panel'), dock: disp('.stage-dock'), fs: disp('#fsToggle'),
    hchip: disp('#hPreviewChip'), tools: disp('.stage-tools'), hint: disp('#touchHint'),
    vw: window.innerWidth, vh: window.innerHeight,
    stage: rect('#stage'), canvas: rect('#scene'),
    state: st ? { w: st.w, d: st.d, model: st.model, view: st.view, tone: st.tone, artboard: st.artboard,
      toneLow: st.toneLow, slat: st.slat, slatPos: st.slatPos, slat2: st.slat2, molding: st.molding,
      window: st.window, winPos: st.winPos, project: st.project, light: st.light, ledTemp: st.ledTemp,
      floor: st.floor, flame: !!st.flame, floorvib: !!st.floorvib, open: !!st.open } : null,
    hp: window.__beoHeightPreview || null,
    badgeTitle: (document.getElementById('beoEmbedTitle') || {}).textContent || '',
    badgeSpec: (document.getElementById('beoEmbedSpec') || {}).textContent || '',
    badge: rect('#beoEmbedBadge'),
    badgeDisp: disp('#beoEmbedBadge'),
    cls: document.documentElement.className,
    readyClass: document.documentElement.classList.contains('beo-3d-ready'),
    calls: window.__beo && window.__beo.renderer ? window.__beo.renderer.info.render.calls : -1,
  };
}"""

# iframe 안 뱃지와 다른 라벨(뷰 전환·치수 칩·도구 등)의 겹침 — ?embed=1 에서는 모두 숨김이라 0이어야 함
BADGE_OVERLAP_JS = """() => {
  const b = document.getElementById('beoEmbedBadge');
  if (!b) return { ok: false, why: 'no badge' };
  const br = b.getBoundingClientRect();
  const hits = [];
  const sels = ['#fsToggle', '#hPreviewChip', '#touchHint', '.stage-dock', '.stage-tools', '.lab-hud', '.lab-place', '#stageMini'];
  sels.forEach(s => {
    const el = document.querySelector(s);
    if (!el) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const x = Math.max(0, Math.min(br.right, r.right) - Math.max(br.left, r.left));
    const y = Math.max(0, Math.min(br.bottom, r.bottom) - Math.max(br.top, r.top));
    if (x > 0 && y > 0) hits.push({ s, x: Math.round(x), y: Math.round(y) });
  });
  const sx = window.innerWidth, sy = window.innerHeight;
  const inside = br.left >= 0 && br.top >= 0 && br.right <= sx + 0.5 && br.bottom <= sy + 0.5;
  return { ok: inside && hits.length === 0, hits, inside, br: {l: Math.round(br.left), t: Math.round(br.top), r: Math.round(br.right), b: Math.round(br.bottom)}, vw: sx, vh: sy };
}"""


def wait_3d_ready(pg, timeout=40):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if pg.evaluate("(() => { const b = document.querySelector('#pv3d'); return !!(b && b.classList.contains('is-ready')); })()"):
                return True, time.time() - t0
        except Exception:
            pass
        time.sleep(0.2)
    return False, time.time() - t0


def get_frame(pg):
    for f in pg.frames:
        if "configurator-beta.html" in (f.url or ""):
            return f
    return None


def screenshot_iframe(pg, path):
    el = pg.query_selector("#pv3d")
    if el:
        el.screenshot(path=path)
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    shot = lambda n: os.path.join(args.shots, n)

    ep_obj = {
        "v": 1, "t": "c", "id": "20261227-01", "n": CASE_NAME, "g": "single",
        "w": 1300, "d": 2000, "h": 1750, "dw": 600, "amt": SAMPLE_AMT, "dep": 1,
        "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    ep_code = b64u(ep_obj)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])

        # =====================================================================
        # A) options.html 390×844 — 2D → 3D로 돌려 보기 → 실시간 옵션 반영
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
        pg.goto(base + "options.html?c=" + ep_code, wait_until="load")
        time.sleep(0.5)

        check("A1 390 options 오류 0", not errs, str(errs[:2]))
        check("A2 390 options 가로 넘침 0", overflow(pg) == 0, str(overflow(pg)))
        check("A3 기본 진입 = 2D SVG 미리보기 (3D iframe 없음)",
              pg.is_visible("#previewSvg") and pg.evaluate("!!document.querySelector('#pv2d .pv-wrap svg')")
              and not pg.is_visible("#pv3d") and pg.evaluate("!document.querySelector('#pv3d iframe')"),
              "2D=" + str(pg.is_visible("#previewSvg")))
        check("A4 전용 설계 카피 — '고객A 님만을 위한 전용 설계' · 분위기 '기본 1단'",
              pg.inner_text("#pvFor") == CASE_NAME + " 님만을 위한 전용 설계" and pg.inner_text("#pvMood") == "기본 1단",
              pg.inner_text("#pvFor") + " / " + pg.inner_text("#pvMood"))
        segs = pg.evaluate("""() => Array.from(document.querySelectorAll('#pvSeg .pv-segb')).map(b => {
          const r = b.getBoundingClientRect(); return { t: b.innerText.trim(), p: b.getAttribute('aria-pressed'), h: Math.round(r.height), w: Math.round(r.width) };
        })""")
        check("A5 세그먼트 토글 '2D' | '3D로 돌려 보기' · 44px 이상 · 2D 선택",
              len(segs) == 2 and segs[0]["t"] == "2D" and segs[1]["t"].replace("\n", "") == "3D로 돌려 보기"
              and segs[0]["h"] >= 44 and segs[1]["h"] >= 44 and segs[0]["p"] == "true" and segs[1]["p"] == "false",
              json.dumps(segs, ensure_ascii=False))
        sm0 = pg.evaluate(SMALL_TARGETS_JS)
        check("A6 390 2D 상태 터치 영역 44px 미만 0개", len(sm0) == 0, json.dumps(sm0[:4], ensure_ascii=False))
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.25)
        pg.screenshot(path=shot("01_options_390_2d.png"))

        # --- 3D로 돌려 보기 원탭 ---
        # 로딩 스켈레톤/스피너를 화면에 담기 위해 3D 스크립트 응답만 잠깐(0.9s) 늦춥니다 — 검수 전용.
        def _slow_3d(route):
            time.sleep(0.9)
            route.continue_()
        pg.route("**/assets/configurator-beta.js*", _slow_3d)
        t_click = time.time()
        pg.click('[data-pv="3d"]')
        pg.wait_for_selector("#pv3d iframe", timeout=5000)
        loading = pg.evaluate("""() => {
          const ld = document.querySelector('#pv3dLoad'), box = document.querySelector('#pv3d'), f = document.querySelector('#pv3d iframe');
          const cs = ld ? getComputedStyle(ld) : null;
          return { hidden: box.hidden, loadVisible: !!(ld && cs.display !== 'none' && !ld.classList.contains('off')),
                   loadText: ld ? ld.innerText.replace(/\\s+/g, ' ').trim() : '', src: f ? f.getAttribute('src') : '',
                   ready: box.classList.contains('is-ready'), segMode: document.querySelector('#pvSeg').getAttribute('data-mode') };
        }""")
        time.sleep(0.05)
        pg.screenshot(path=shot("02_options_390_loading.png"))
        check("A7 3D 원탭 → 같은 영역에 configurator-beta.html?embed=1&exact=1&view=cut iframe",
              (not loading["hidden"]) and "configurator-beta.html?" in loading["src"] and "embed=1" in loading["src"]
              and "exact=1" in loading["src"] and "view=cut" in loading["src"] and "h=1750" in loading["src"],
              loading["src"][:150])
        check("A8 로딩 중 스켈레톤/스피너 · '전용 3D 설계도를 불러오는 중…' (준비 전)",
              (not loading["ready"]) and loading["loadVisible"] and "전용 3D 설계도를 불러오는 중…" in loading["loadText"],
              json.dumps({k: loading[k] for k in ("ready", "loadVisible", "loadText")}, ensure_ascii=False))
        check("A9 토글 표시 3D 로 전환", loading["segMode"] == "3d", str(loading["segMode"]))

        ok, wt = wait_3d_ready(pg)
        try:
            pg.unroute("**/assets/configurator-beta.js*")
        except Exception:
            pass
        check("A10 beo:3d-ready 수신 → iframe 페이드 인 (is-ready)", ok, f"{wt:.1f}s")
        time.sleep(0.7)
        frame = get_frame(pg)
        check("A11 iframe(전용 3D) 접근", frame is not None, frame.url[:140] if frame else "none")
        ui = frame.evaluate(EMBED_UI_JS)

        check("A12 ?embed=1 — 상단 헤더·옵션 패널·도구·전체화면·높이칩 모두 숨김",
              all(ui[k] == "none" for k in ("topbar", "panel", "dock", "fs", "hchip", "tools")),
              json.dumps({k: ui[k] for k in ("topbar", "panel", "dock", "fs", "hchip", "tools")}, ensure_ascii=False))
        cv, stg = ui["canvas"], ui["stage"]
        check("A13 3D 캔버스가 iframe 영역을 꽉 채움",
              cv and stg and abs(cv["w"] - ui["vw"]) <= 2 and abs(cv["h"] - ui["vh"]) <= 2 and abs(stg["w"] - ui["vw"]) <= 2,
              f'canvas {cv["w"]}×{cv["h"]} / stage {stg["w"]}×{stg["h"]} / iframe {ui["vw"]}×{ui["vh"]}')
        st = ui["state"] or {}
        check("A14 작은 규격 1,300×2,000 실제 비율 — 최소 가로 1,500mm 보정 건너뜀",
              st.get("w") == 1300 and st.get("d") == 2000 and st.get("model") == "ss",
              f'w={st.get("w")} d={st.get("d")} model={st.get("model")}')
        hp = ui["hp"] or {}
        check("A15 높이 1,750 비율 — 높이 미리보기 켜짐(×1750/2280≈0.7675)",
              hp.get("on") is True and hp.get("mm") == 1750 and abs((hp.get("scale") or 0) - 1750 / 2280) < 0.002,
              json.dumps(hp))
        check("A16 첫 시점 = cut(컷어웨이) · 3D 렌더 draw>0",
              st.get("view") == "cut" and ui["calls"] > 0, f'view={st.get("view")} calls={ui["calls"]}')
        check("A17 좌상단 전용 뱃지 — '고객A 님 전용 3D' · '1,300 × 2,000 × 1,750 mm'",
              ui["badgeTitle"] == CASE_NAME + " 님 전용 3D" and ui["badgeSpec"] == "1,300 × 2,000 × 1,750 mm"
              and ui["badgeDisp"] == "flex",
              ui["badgeTitle"] + " / " + ui["badgeSpec"])
        ov = frame.evaluate(BADGE_OVERLAP_JS)
        check("A18 좌상단 뱃지 겹침 0 · 스테이지 안쪽 (390)", ov["ok"], json.dumps(ov, ensure_ascii=False))
        hint = pg.evaluate("(() => { const h = document.querySelector('#pvHint3d'); const cs = h ? getComputedStyle(h) : null; return {hidden: h ? h.hidden : true, text: h ? h.innerText.replace(/\\s+/g,' ').trim() : '', disp: cs ? cs.display : ''}; })()")
        check("A19 3D 아래 1줄 안내 — '손가락으로 돌려 보고, 아래 스와치로 분위기를 바꿔 보세요.'",
              (not hint["hidden"]) and hint["text"] == "손가락으로 돌려 보고, 아래 스와치로 분위기를 바꿔 보세요.",
              hint["text"])
        check("A20 390 3D 상태 가로 넘침 0 · 오류 0", overflow(pg) == 0 and not errs, f'overflow={overflow(pg)} errs={errs[:2]}')
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.25)
        pg.screenshot(path=shot("03_options_390_3d.png"))
        h0 = screenshot_iframe(pg, shot("03b_iframe_390_default.png"))

        # --- 3D 안에서 돌려 보기(드래그 회전 · 휠 확대) — 터치 회전/줌과 같은 포인터 경로 ---
        before = frame.evaluate("({theta:__beo.cam.theta, phi:__beo.cam.phi, r:__beo.cam.r})")
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.25)
        box3d = pg.evaluate("(() => { const r = document.querySelector('#pv3d').getBoundingClientRect(); return {x:r.left, y:r.top, w:r.width, h:r.height}; })()")
        cx3, cy3 = box3d["x"] + box3d["w"] * 0.5, box3d["y"] + box3d["h"] * 0.55
        pg.mouse.move(cx3, cy3)
        pg.mouse.down()
        for i in range(1, 13):
            pg.mouse.move(cx3 + i * 10, cy3 + i * 1.5)
            time.sleep(0.02)
        pg.mouse.up()
        time.sleep(0.7)
        after = frame.evaluate("({theta:__beo.cam.theta, phi:__beo.cam.phi, r:__beo.cam.r, view:__beo.state.view})")
        check("A20b 3D 안에서 드래그 회전 동작 (터치 회전과 같은 포인터 핸들러)",
              abs(after["theta"] - before["theta"]) > 0.2 and after["view"] == "cut",
              json.dumps({"before": before, "after": after}))
        pg.mouse.move(cx3, cy3)
        pg.mouse.wheel(0, -300)
        time.sleep(0.7)
        z3 = frame.evaluate("({r:__beo.cam.r})")
        check("A20c 3D 안에서 확대(줌) 동작", z3["r"] < after["r"] - 0.05, f'{after["r"]:.2f} → {z3["r"]:.2f}')
        pg.screenshot(path=shot("03c_options_390_3d_rotated.png"))
        frame.evaluate("__beo.setView('cut', true); __beo.invalidate(3)")
        time.sleep(0.4)

        # 새로고침 없음 증명용 마커
        frame.evaluate("window.__pv3dKeep = 'same-document'")

        # --- 세로결 프리미엄 프리셋 ---
        pg.click('[data-act="preset"][data-v="slat"]')
        time.sleep(0.9)
        s1 = frame.evaluate("({ tone:__beo.state.tone, ab:__beo.state.artboard, sl:__beo.state.slat, sp:__beo.state.slatPos, mo:__beo.state.molding, keep: window.__pv3dKeep })")
        h1 = screenshot_iframe(pg, shot("04_iframe_390_slat.png"))
        check("A21 세로결 프리미엄 → 3D 즉시 tone=slat · slat=oak(001) · 몰딩=maple · 새로고침 0",
              s1["tone"] == "slat" and s1["ab"] == "beige" and s1["sl"] == "oak" and s1["mo"] == "maple" and s1["keep"] == "same-document",
              json.dumps(s1, ensure_ascii=False))
        check("A22 3D 화면 픽셀 실제로 바뀜(세로결 패턴)", bool(h0) and bool(h1) and h0 != h1, f"{h0[:10]} → {h1[:10]}")
        check("A23 아래 옵션 카드도 세로결 반영", pg.inner_text("#pvMood") == "세로결 라인타공" and pg.get_attribute("#previewSvg", "data-fin") == "slat")
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pg.screenshot(path=shot("04_options_390_slat.png"))

        # --- 투톤 모던 + 하단 스와치 ---
        pg.click('[data-act="preset"][data-v="twotone"]')
        time.sleep(0.9)
        s2 = frame.evaluate("({ tone:__beo.state.tone, ab:__beo.state.artboard, low:__beo.state.toneLow, mo:__beo.state.molding, keep: window.__pv3dKeep })")
        check("A24 투톤 모던 → 3D tone=art · 상단 beige · 하단 charcoal · 새로고침 0",
              s2["tone"] == "art" and s2["ab"] == "beige" and s2["low"] == "charcoal" and s2["keep"] == "same-document",
              json.dumps(s2, ensure_ascii=False))
        h2 = screenshot_iframe(pg, shot("05a_iframe_390_twotone.png"))
        pg.click('[data-act="low"][data-v="black"]')
        time.sleep(0.8)
        s3 = frame.evaluate("({ tone:__beo.state.tone, low:__beo.state.toneLow })")
        h3 = screenshot_iframe(pg, shot("05b_iframe_390_twotone_black.png"))
        check("A25 하단 아트보드 색 스와치(블랙) → 3D 하단 즉시 black", s3["tone"] == "art" and s3["low"] == "black", json.dumps(s3))
        check("A26 하단 색 변경 픽셀 반영", h2 != h3, f"{h2[:10]} → {h3[:10]}")
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pg.screenshot(path=shot("05_options_390_twotone_black.png"))

        # --- 세부 옵션: 시창·시창 위치·프로젝트창·조명·색온도·마루 ---
        pg.click('[data-act="win"][data-v="600x800"]')
        time.sleep(0.6)
        s4 = frame.evaluate("({ win:__beo.state.window, wp:__beo.state.winPos, sp:__beo.state.slatPos })")
        check("A27 시창 600×800 → 3D window 반영 · 라인타공 면과 겹치지 않음",
              s4["win"] == "600x800" and s4["wp"] != s4["sp"], json.dumps(s4))
        pg.click('[data-act="wp"][data-v="right"]')
        time.sleep(0.6)
        s4b = frame.evaluate("({ wp:__beo.state.winPos })")
        check("A28 시창 위치(우측) → 3D winPos=right", s4b["wp"] == "right", json.dumps(s4b))

        pg.click('[data-act="pr"][data-v="in600"]')
        time.sleep(0.6)
        pg.click('[data-act="li"][data-v="rail"]')
        time.sleep(0.6)
        pg.click('[data-act="lt"][data-v="6500"]')
        time.sleep(0.6)
        pg.click('[data-act="fl"][data-v="pine"]')
        time.sleep(0.6)
        s5 = frame.evaluate("({ pr:__beo.state.project, li:__beo.state.light, lt:__beo.state.ledTemp, fl:__beo.state.floor, keep: window.__pv3dKeep })")
        check("A29 프로젝트창 600×600 · 레일등 · 6500K · 화이트 파인 마루 → 3D 즉시 반영",
              s5["pr"] == "in600" and s5["li"] == "rail" and s5["lt"] == "6500" and s5["fl"] == "pine" and s5["keep"] == "same-document",
              json.dumps(s5, ensure_ascii=False))
        pg.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pg.screenshot(path=shot("06_options_390_details_3d.png"))

        # --- 기본 1단 + 아트보드 색 + 라인타공 추가 1면 (몰딩 자동 연동 확인) ---
        pg.click('[data-act="preset"][data-v="basic"]')
        time.sleep(0.6)
        pg.click('[data-act="ab"][data-v="charcoal"]')
        time.sleep(0.6)
        s6 = frame.evaluate("({ tone:__beo.state.tone, ab:__beo.state.artboard, sl:__beo.state.slat, mo:__beo.state.molding })")
        check("A30 아트보드 색 차콜 → 3D artboard=charcoal · 몰딩 black 자동",
              s6["tone"] == "off" and s6["ab"] == "charcoal" and s6["mo"] == "black", json.dumps(s6))
        pg.click('[data-act="s2"]')
        time.sleep(0.6)
        s7 = frame.evaluate("({ sl2:__beo.state.slat2, sp:__beo.state.slatPos, tone:__beo.state.tone })")
        check("A31 라인타공 추가 1면 → 3D slat2 반영(기본 면과 다른 벽)",
              s7["sl2"] in ("left", "right") and s7["sl2"] != s7["sp"] and s7["tone"] == "off", json.dumps(s7))
        pg.click('[data-act="s2"]')
        time.sleep(0.5)
        s7b = frame.evaluate("({ sl2:__beo.state.slat2 })")
        check("A32 라인타공 추가 1면 해제 → 3D slat2=''", s7b["sl2"] == "", json.dumps(s7b))

        # --- 2D ↔ 3D 왕복: iframe 1개 그대로, 새로고침 없음 ---
        pg.click('[data-pv="2d"]')
        time.sleep(0.3)
        back2d = pg.evaluate("(() => ({ v2: !document.querySelector('#pv2d').hidden, v3: document.querySelector('#pv3d').hidden, svg: !!document.querySelector('#previewSvg'), frames: document.querySelectorAll('#pv3d iframe').length, seg: document.querySelector('#pvSeg').getAttribute('data-mode') }))()")
        check("A33 2D로 돌아가면 2D SVG 표시 · iframe 은 숨김 유지(1개)",
              back2d["v2"] and back2d["v3"] and back2d["svg"] and back2d["frames"] == 1 and back2d["seg"] == "2d", json.dumps(back2d))
        pg.click('[data-pv="3d"]')
        time.sleep(0.5)
        keep2 = frame.evaluate("window.__pv3dKeep")
        again = pg.evaluate("(() => ({ ready: document.querySelector('#pv3d').classList.contains('is-ready'), frames: document.querySelectorAll('#pv3d iframe').length, v3: !document.querySelector('#pv3d').hidden }))()")
        check("A34 다시 3D → 재로딩 없이 즉시 표시(마커 유지 · iframe 1개)",
              again["ready"] and again["v3"] and again["frames"] == 1 and keep2 == "same-document", json.dumps(again))
        sm1 = pg.evaluate(SMALL_TARGETS_JS)
        check("A35 390 3D 상태 터치 영역 44px 미만 0개", len(sm1) == 0, json.dumps(sm1[:4], ensure_ascii=False))
        check("A36 390 마지막까지 가로 넘침 0 · 콘솔 오류 0", overflow(pg) == 0 and not errs, f'overflow={overflow(pg)} errs={errs[:3]}')
        ctx.close()

        # =====================================================================
        # B) 360×800
        # =====================================================================
        ctxb = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2)
        pgb = ctxb.new_page()
        errsb = []
        pgb.on("console", lambda m: errsb.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pgb.on("pageerror", lambda e: errsb.append("PAGEERR: " + str(e)))
        pgb.goto(base + "options.html?c=" + ep_code, wait_until="load")
        time.sleep(0.5)
        check("B1 360 2D 가로 넘침 0 · 터치 44px 미만 0개",
              overflow(pgb) == 0 and len(pgb.evaluate(SMALL_TARGETS_JS)) == 0,
              f'overflow={overflow(pgb)} small={json.dumps(pgb.evaluate(SMALL_TARGETS_JS)[:3], ensure_ascii=False)}')
        pgb.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pgb.screenshot(path=shot("07_options_360_2d.png"))
        pgb.click('[data-pv="3d"]')
        okb, wtb = wait_3d_ready(pgb)
        time.sleep(0.6)
        frmb = get_frame(pgb)
        ok_frame = frmb is not None
        ub = frmb.evaluate(EMBED_UI_JS) if ok_frame else {}
        ovb = frmb.evaluate(BADGE_OVERLAP_JS) if ok_frame else {}
        check("B2 360 3D 로드 · 1,300×2,000 실제 비율 유지", okb and ok_frame and ub.get("state", {}).get("w") == 1300 and ub.get("state", {}).get("d") == 2000,
              f"{wtb:.1f}s w={ub.get('state', {}).get('w')} d={ub.get('state', {}).get('d')}")
        iframe_w = pgb.evaluate("document.querySelector('#pv3d iframe').getBoundingClientRect().width")
        check("B3 360 iframe 폭 = 카드 안쪽 폭 · 뱃지 겹침/넘침 0", iframe_w <= 360 and ovb.get("ok") is True,
              f"iframe_w={iframe_w:.0f} overlap={json.dumps(ovb, ensure_ascii=False)}")
        check("B4 360 3D 상태 가로 넘침 0 · 오류 0", overflow(pgb) == 0 and not errsb, f'overflow={overflow(pgb)} errs={errsb[:2]}')
        pgb.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pgb.screenshot(path=shot("08_options_360_3d.png"))
        ctxb.close()

        # =====================================================================
        # C) 1440×900
        # =====================================================================
        ctxc = browser.new_context(viewport={"width": 1440, "height": 900})
        pgc = ctxc.new_page()
        errsc = []
        pgc.on("console", lambda m: errsc.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pgc.on("pageerror", lambda e: errsc.append("PAGEERR: " + str(e)))
        pgc.goto(base + "options.html?c=" + ep_code, wait_until="load")
        time.sleep(0.5)
        cols = pgc.evaluate("getComputedStyle(document.querySelector('.layout')).gridTemplateColumns.split(' ').length")
        check("C1 1440 2단 레이아웃 유지 · 넘침 0", cols == 2 and overflow(pgc) == 0, f"cols={cols} overflow={overflow(pgc)}")
        pgc.screenshot(path=shot("09_options_1440_2d.png"))
        pgc.click('[data-pv="3d"]')
        okc, wtc = wait_3d_ready(pgc)
        time.sleep(0.6)
        frmc = get_frame(pgc)
        uc = frmc.evaluate(EMBED_UI_JS) if frmc else {}
        check("C2 1440 3D 로드 · 실제 비율 1,300×2,000 · cut", okc and uc.get("state", {}).get("w") == 1300 and uc.get("state", {}).get("view") == "cut",
              f"{wtc:.1f}s state={json.dumps(uc.get('state', {}), ensure_ascii=False)[:120]}")
        pgc.click('[data-act="preset"][data-v="slat"]')
        time.sleep(0.8)
        uc2 = frmc.evaluate("({tone:__beo.state.tone, sl:__beo.state.slat})") if frmc else {}
        check("C3 1440 세로결 프리셋 → 3D 반영 · 넘침 0 · 오류 0",
              uc2.get("tone") == "slat" and uc2.get("sl") == "oak" and overflow(pgc) == 0 and not errsc,
              json.dumps(uc2, ensure_ascii=False) + f" overflow={overflow(pgc)} errs={errsc[:2]}")
        pgc.screenshot(path=shot("10_options_1440_3d.png"))
        ctxc.close()

        # =====================================================================
        # D) 결과 화면 ?r= 390 — 3D 동작 · 선택 다시 수정하기 뒤에도 iframe 유지
        # =====================================================================
        sel = {"fin": "art", "ab": "beige", "low": "black", "sl": "oak", "sf": "back", "s2": 0, "sf2": "",
               "win": "600x800", "wp": "right", "pr": "in600", "fl": "pine", "li": "rail", "lt": "6500",
               "fm": 0, "fv": 0, "cq": ["door"], "rq": ""}
        r_code = make_result(ep_obj, sel)
        ctxd = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pgd = ctxd.new_page()
        errsd = []
        pgd.on("console", lambda m: errsd.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pgd.on("pageerror", lambda e: errsd.append("PAGEERR: " + str(e)))
        pgd.goto(base + "options.html?r=" + r_code, wait_until="load")
        time.sleep(0.5)
        check("D1 결과 화면 — 미리보기 카드 · 토글 존재 · 2D 기본 · 넘침 0",
              pgd.is_visible("#pvCard") and pgd.is_visible("#previewSvg") and pgd.get_attribute("#previewSvg", "data-fin") == "art" and overflow(pgd) == 0,
              f"overflow={overflow(pgd)}")
        pgd.click('[data-pv="3d"]')
        okd, wtd = wait_3d_ready(pgd)
        time.sleep(0.6)
        frmd = get_frame(pgd)
        sd = frmd.evaluate(EMBED_UI_JS) if frmd else {}
        std = sd.get("state", {})
        check("D2 결과 3D — 고른 조합 그대로(tone=art · low=black · win 600x800 · in600 · rail · 6500 · pine) · 1,300mm",
              okd and std.get("tone") == "art" and std.get("toneLow") == "black" and std.get("window") == "600x800"
              and std.get("project") == "in600" and std.get("light") == "rail" and std.get("ledTemp") == "6500"
              and std.get("floor") == "pine" and std.get("w") == 1300,
              json.dumps(std, ensure_ascii=False)[:220])
        frmd.evaluate("window.__pv3dKeep = 'same-document'")
        pgd.evaluate("document.querySelector('#pvCard').scrollIntoView({block:'start'}); window.scrollBy(0,-54)")
        time.sleep(0.2)
        pgd.screenshot(path=shot("11_result_390_3d.png"))
        pgd.click('[data-act="editAgain"]')
        time.sleep(0.6)
        ed = pgd.evaluate("(() => ({ mood: !!document.querySelector('#moodSection'), v3: !document.querySelector('#pv3d').hidden, ready: document.querySelector('#pv3d').classList.contains('is-ready'), frames: document.querySelectorAll('#pv3d iframe').length }))()")
        keepd = frmd.evaluate("window.__pv3dKeep") if frmd else ""
        check("D3 '선택 다시 수정하기' → 편집 화면 전환에도 3D iframe 그대로(재로딩 0)",
              ed["mood"] and ed["v3"] and ed["ready"] and ed["frames"] == 1 and keepd == "same-document", json.dumps(ed))
        check("D4 결과→편집 뒤 오류 0 · 넘침 0", not errsd and overflow(pgd) == 0, f"errs={errsd[:2]} overflow={overflow(pgd)}")
        ctxd.close()

        # =====================================================================
        # E) configurator-beta.html 일반 접속 보존 + embed 단독 진입
        # =====================================================================
        code_share = "WzMsMTMwMCwyMDAwLDAsMCw0LDEsMCwxLDAsMCwwLDIsMCwwLDIsMCwwLDAsMCwwLDAsMCwwLDAsMiwwLDAsMCwxNzUsMCwwLDAsMCwwLDAsIiIsMCwwLDMwMDAsMzQwMCwwLDMsMF0"
        ctxe = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        pge = ctxe.new_page()
        errse = []
        pge.on("console", lambda m: errse.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pge.on("pageerror", lambda e: errse.append("PAGEERR: " + str(e)))
        pge.goto(base + "configurator-beta.html?s=" + code_share + "&h=1750&view=cut", wait_until="load")
        time.sleep(5.5)
        normale = pge.evaluate("""() => {
          const disp = s => { const el = document.querySelector(s); return el ? getComputedStyle(el).display : 'missing'; };
          const st = window.__beo && window.__beo.state;
          return { embed: !!window.__BEO_EMBED, exact: !!window.__BEO_EXACT, cls: document.documentElement.className,
                   topbar: disp('.topbar'), panel: disp('.panel'), badge: disp('#beoEmbedBadge'),
                   w: st ? st.w : 0, d: st ? st.d : 0, view: st ? st.view : '' };
        }""")
        check("E1 일반 접속(?embed·?exact 없음) 보존 — 헤더·패널 표시 · embed 플래그 없음 · 뱃지 숨김",
              normale["embed"] is False and normale["exact"] is False and "beo-embed" not in normale["cls"]
              and normale["topbar"] != "none" and normale["panel"] != "none" and normale["badge"] == "none",
              json.dumps(normale, ensure_ascii=False))
        check("E2 일반 접속은 기존 최소 규격 보정 그대로 — 공유 코드 1,300 → 1,500",
              normale["w"] == 1500 and normale["d"] == 2000, f'w={normale["w"]} d={normale["d"]}')
        check("E3 일반 접속 콘솔 오류 0", not errse, str(errse[:2]))
        ctxe.close()

        # 360 — 낮은 층고 칩과 전체화면 버튼 겹침 해소
        ctxe2 = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=1)
        pge2 = ctxe2.new_page()
        pge2.goto(base + "configurator-beta.html?s=" + code_share + "&h=1750&view=cut", wait_until="load")
        time.sleep(5.0)
        chip = pge2.evaluate("""() => { const g = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom)}; }; return { chip: g('#hPreviewChip'), fs: g('#fsToggle') }; }""")
        okchip = bool(chip["chip"] and chip["fs"]) and chip["chip"]["r"] <= chip["fs"]["l"] and chip["chip"]["b"] <= chip["fs"]["t"] or (chip["chip"]["r"] <= chip["fs"]["l"])
        check("E4 360 낮은 층고 칩 ↔ 전체화면 버튼 겹침 0", okchip, json.dumps(chip))
        ctxe2.close()

        # embed=1&exact=1 단독(부모 메시지 없이) 진입
        ctxf = browser.new_context(viewport={"width": 390, "height": 360}, device_scale_factor=1)
        pgf = ctxf.new_page()
        errsf = []
        pgf.on("console", lambda m: errsf.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pgf.on("pageerror", lambda e: errsf.append("PAGEERR: " + str(e)))
        pgf.goto(base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + code_share + "&h=1750&nm=" + CASE_NAME, wait_until="load")
        time.sleep(6.0)
        uf = pgf.evaluate(EMBED_UI_JS)
        stf = uf.get("state") or {}
        check("E5 ?embed=1&exact=1 단독 — 1,300×2,000 · cut · 뱃지 · UI 숨김 · 오류 0",
              stf.get("w") == 1300 and stf.get("d") == 2000 and stf.get("view") == "cut"
              and uf.get("badgeTitle") == CASE_NAME + " 님 전용 3D" and uf.get("badgeSpec") == "1,300 × 2,000 × 1,750 mm"
              and uf.get("topbar") == "none" and uf.get("panel") == "none" and not errsf,
              json.dumps({k: uf.get(k) for k in ("badgeTitle", "badgeSpec", "topbar", "panel")}, ensure_ascii=False) + f" w={stf.get('w')} view={stf.get('view')}")
        pgf.screenshot(path=shot("12_configurator_embed_standalone_390.png"))
        ctxf.close()

        # =====================================================================
        # F) 표준 규격(2,000×2,000 · 슈퍼싱글 플러스 · 외고 2,280) — h 파라미터 없이도 동작
        # =====================================================================
        std_obj = {
            "v": 1, "t": "c", "id": "20261227-02", "n": CASE_NAME, "g": "plus",
            "w": 2000, "d": 2000, "h": 2280, "dw": 702, "amt": 4800000, "dep": 1,
            "dd": "2026-12-27", "m": "",
            "i": {"win": "800x800", "pr": "in", "fm": 0, "s2": 0, "fv": 0, "li": ""},
        }
        ctxg = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pgg = ctxg.new_page()
        errsg = []
        pgg.on("console", lambda m: errsg.append(m.text) if (m.type == "error" and "GL Driver" not in m.text) else None)
        pgg.on("pageerror", lambda e: errsg.append("PAGEERR: " + str(e)))
        pgg.goto(base + "options.html?c=" + b64u(std_obj), wait_until="load")
        time.sleep(0.5)
        pgg.click('[data-pv="3d"]')
        okg, wtg = wait_3d_ready(pgg)
        time.sleep(0.6)
        frmg = get_frame(pgg)
        urlsrc = pgg.evaluate("document.querySelector('#pv3d iframe').getAttribute('src')")
        ug = frmg.evaluate(EMBED_UI_JS) if frmg else {}
        stg2 = ug.get("state", {})
        check("F1 표준 2,000×2,000(플러스·외고 2,280) — h 없이 로드 · 뱃지 규격 · 포함 옵션 그대로",
              okg and stg2.get("w") == 2000 and stg2.get("d") == 2000 and stg2.get("model") == "ssp"
              and ug.get("badgeSpec") == "2,000 × 2,000 × 2,280 mm" and "&h=" not in urlsrc
              and stg2.get("window") == "800x800" and stg2.get("project") == "in" and not errsg,
              json.dumps({k: stg2.get(k) for k in ("w", "d", "model", "window", "project")}, ensure_ascii=False)
              + " | " + str(ug.get("badgeSpec")) + " | hparam=" + str("&h=" in urlsrc) + f" errs={errsg[:2]}")
        ctxg.close()

        browser.close()
    srv.shutdown()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록:")
        for f in FAIL:
            print(" -", f)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
