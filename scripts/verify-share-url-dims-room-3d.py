#!/usr/bin/env python3
"""3D 베타 공유 링크(?s=) — 치수 가이드 · 내 방 크기 포함 검수 (2026-12-23 15회차).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트 손실이 가끔 나는데(origin/main 에서도 재현되는
러너 한계 — 13회차 메모), 단계마다 새 페이지로 다시 돌리는 자동 재시도로 피합니다.

  1) 1440px 기본(OFF) → pc-01-before-restore.png
  2) 치수 가이드 ON + 내 방 3,000×3,400 ON → 주소창 ?s= 즉시 갱신 → pc-02-set-and-url.png
  3) 생성된 ?s= URL 로 새 페이지 진입 → 치수선·문 열림 스윙·방 경계선·판정 배지·innerFitBar·UI 복원
     → pc-03-restored-from-url.png
  4) 390×844 모바일에서 같은 URL 복원 → mo-01-restored-from-url.png
  5) 구버전 v1 ?s= 링크(치수·내 방 항목 없음) → 기본값(OFF) 로 오류 없이 열림
  6) 범위 밖/비정상 숫자(99999 · -5 · "abc" · null) → 1,500~8,000 클램프/기본값
  7) 가로 넘침 0 · 콘솔 에러/경고 0

사용:
    python3 scripts/verify-share-url-dims-room-3d.py --shots /workspace/deliverables/2026-12-23-3d-daily
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_SHARE_TEST_PORT", "8803"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
OLD_FIELDS = ["w", "d", "model", "ab", "sl", "sp", "sl2", "mo", "light", "lt", "fl", "door", "hg",
              "win", "wp", "pr", "fm", "fv", "sh", "acu", "acp", "acb", "acd", "acc", "view", "open",
              "labOn", "inst", "h", "motion", "charOn", "bg", "px", "pz", "rot", "dims"]
NEW_FIELDS = ["dim", "ron", "rw", "rd"]
FIELDS = OLD_FIELDS + NEW_FIELDS


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def b64u_enc(txt):
    return base64.urlsafe_b64encode(txt.encode("utf-8")).decode("ascii").rstrip("=")


def b64u_dec(code):
    pad = "=" * (-len(code) % 4)
    return base64.urlsafe_b64decode(code + pad).decode("utf-8")


def diff(a, b):
    return {k: [a.get(k), b.get(k)] for k in FIELDS if a.get(k) != b.get(k)}


STATE_JS = """() => {
  const b = window.__beo, s = window.__share.snapshot();
  const g = nm => { const o = b.scene.getObjectByName(nm); return o ? { found: true, visible: !!o.visible } : { found: false }; };
  const dg = g('dimGuide'), rb = g('roomBoundary');
  const bar = document.querySelector('#innerFitBar');
  const dmg = document.querySelector('#dimToggle');
  const rsw = document.querySelector('#roomToggle');
  const rw = document.querySelector('#roomW'), rd = document.querySelector('#roomD');
  const mid = document.querySelector('[data-room-preset="medium"]');
  const sec = document.querySelector('[data-xsec="space"]');
  const q = new URLSearchParams(location.search);
  const code = q.get('s');
  return {
    snap: s,
    dimGuideOn: b.dimGuide.on,
    room: { on: b.room.on, w: b.room.w, d: b.room.d },
    dimGroup: dg, roomGroup: rb,
    dimBtn: dmg ? dmg.getAttribute('aria-pressed') : null,
    roomBtn: rsw ? rsw.getAttribute('aria-checked') : null,
    roomW: rw ? rw.value : null, roomD: rd ? rd.value : null,
    mediumPressed: mid ? mid.getAttribute('aria-pressed') : null,
    spaceOpen: sec ? sec.classList.contains('open') : null,
    fitBar: bar ? { hidden: bar.hidden, text: (bar.innerText || '').replace(/\\s+/g, ' ').trim() } : null,
    url: location.href,
    code: code,
    decoded: code ? window.__share.decode(code) : null,
    scrollx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    canvasOk: (() => { const c = document.querySelector('#scene'); return !!(c && c.width > 100); })()
  };
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/browser", help="캡처 저장 폴더")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택 (예: edge) — 기존 qa-report.json 을 이어 씁니다")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    report_path = os.path.join(args.shots, "qa-report.json")
    only = [x.strip() for x in args.only.split(",") if x.strip()]

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/{FILE}"

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    out = {"retries": []}
    if only and os.path.exists(report_path):
        try:
            out = json.load(open(report_path, encoding="utf-8"))
        except Exception:
            pass
    shared = {"url": (out.get("pc_set") or {}).get("url", ""),
              "arr": (out.get("edge_meta") or {}).get("encode_default_arr")}

    def run_stage(browser, name, w, h, fn, mobile=False):
        """한 단계 = 새 컨텍스트·새 페이지. 콘솔 에러/경고가 나오면(헤드리스 SwiftShader 컨텍스트 손실)
        새 페이지로 다시 돌립니다."""
        if only and name not in only:
            return out.get(name, {})
        last_logs = []
        for attempt in range(1, 4):
            logs = []
            ctx = None
            try:
                kw = {"viewport": {"width": w, "height": h}}
                if mobile:
                    kw.update({"device_scale_factor": 2, "is_mobile": True, "has_touch": True})
                ctx = browser.new_context(**kw)
                pg = ctx.new_page()
                pg.on("console", lambda m: logs.append([m.type, m.text[:240]]) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:240]]))
                res = fn(pg)
                res["console"] = logs
                ctx.close()
                last_logs = logs
                if logs:
                    out["retries"].append({"stage": name, "attempt": attempt, "console": logs[:4]})
                    continue
                out[name] = res
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, indent=2)
                return res
            except Exception as e:
                out["retries"].append({"stage": name, "attempt": attempt, "error": str(e)[:240]})
                try:
                    ctx.close()
                except Exception:
                    pass
        out[name] = {"FAILED": True, "console": last_logs}
        return out[name]

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])

        def open_pg(pg, url, settle=2200):
            pg.goto(url, wait_until="load")
            pg.wait_for_function("() => !!(window.__share && window.__beo)", timeout=90000)
            pg.wait_for_timeout(settle)

        # ---------- 1) 데스크톱 기본(OFF) ----------
        def st_default(pg):
            open_pg(pg, base)
            r = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-01-before-restore.png"))
            return r

        run_stage(b, "pc_default", 1440, 900, st_default)

        # ---------- 2) 치수 ON + 내 방 ON 설정 → 주소창 즉시 갱신 ----------
        def st_set(pg):
            import time
            open_pg(pg, base)
            # 치수 토글을 페이지 안에서 누르고, 주소창 ?s= 에 dim=1 이 실제로 실릴 때까지 잽니다
            t0 = time.monotonic()
            pg.evaluate("() => document.querySelector('#dimToggle').click()")
            try:
                pg.wait_for_function("""() => { const c = new URLSearchParams(location.search).get('s');
                    const d = c && window.__share.decode(c); return !!(d && d.dim === true); }""", timeout=25000)
                t_dim = round((time.monotonic() - t0) * 1000)
            except Exception:
                t_dim = -1
            pg.wait_for_timeout(250)
            pg.evaluate("""() => { const sec = document.querySelector('[data-xsec="space"]');
                if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click(); }""")
            pg.wait_for_timeout(500)
            pg.evaluate("() => document.querySelector('#roomToggle').click()")
            pg.wait_for_timeout(200)
            pg.evaluate("() => document.querySelector('[data-room-preset=\"medium\"]').click()")
            # 주소창 ?s= 가 치수 ON + 내 방 3000×3400 으로 바뀔 때까지 (SwiftShader 프레임 지연 감안)
            pg.wait_for_function("""() => { const c = new URLSearchParams(location.search).get('s');
                const d = c && window.__share.decode(c);
                return !!(d && d.dim === true && d.ron === true && d.rw === 3000 && d.rd === 3400); }""", timeout=30000)
            pg.wait_for_timeout(300)
            r = pg.evaluate(STATE_JS)
            r["url_change_ms_dim"] = t_dim
            pg.screenshot(path=os.path.join(args.shots, "pc-02-set-and-url.png"))
            shared["url"] = r["url"]
            return r

        run_stage(b, "pc_set", 1440, 900, st_set)

        # ---------- 3) 생성 URL 로 새 페이지 진입(데스크톱) ----------
        def st_restore(pg):
            open_pg(pg, shared["url"], settle=2600)
            r = pg.evaluate(STATE_JS)
            r["diff"] = diff(out.get("pc_set", {}).get("snap", {}), r["snap"])
            pg.screenshot(path=os.path.join(args.shots, "pc-03-restored-from-url.png"))
            return r

        run_stage(b, "pc_restore", 1440, 900, st_restore)

        # ---------- 4) 같은 URL 모바일 390×844 ----------
        def st_mobile(pg):
            open_pg(pg, shared["url"], settle=3000)
            r = pg.evaluate(STATE_JS)
            r["diff_from_desktop"] = diff(out.get("pc_restore", {}).get("snap", {}), r["snap"])
            pg.screenshot(path=os.path.join(args.shots, "mo-01-restored-from-url.png"))
            # 스크롤을 내려 03 내 공간 체험 — 내 방 크기 카드(토글·입력·판정 배지)도 한 컷
            pg.evaluate("() => { const el = document.querySelector('#labRoom'); if (el) el.scrollIntoView({ block: 'center' }); }")
            pg.wait_for_timeout(700)
            pg.screenshot(path=os.path.join(args.shots, "mo-02-restored-room-card.png"))
            return r

        run_stage(b, "mo_restore", 390, 844, st_mobile, mobile=True)

        # ---------- 5~6) 구버전 v1 링크 · 범위 밖/비정상 숫자 ----------
        def arr_default_of(pg):
            if shared.get("arr"):
                return shared["arr"]
            open_pg(pg, base, settle=1200)
            a = json.loads(b64u_dec(pg.evaluate("() => window.__share.encode()")))
            shared["arr"] = a
            return a

        def st_edge_meta(pg):
            open_pg(pg, base, settle=1400)
            code_new = pg.evaluate("() => window.__share.encode()")
            arr = json.loads(b64u_dec(code_new))
            shared["arr"] = arr
            return {"encode_default_len": len(arr), "encode_default_arr": arr, "code_default": code_new}

        run_stage(b, "edge_meta", 1440, 900, st_edge_meta)

        def st_edge_v1(pg):
            arr = arr_default_of(pg)
            # v1 링크: 버전 1 · 꼬리 4항목 없음 (PR #199 시절 형식)
            code_v1 = b64u_enc(json.dumps([1] + arr[1:], separators=(",", ":")))
            open_pg(pg, base + "?s=" + code_v1, settle=1500)
            ev1 = pg.evaluate(STATE_JS)
            r = {"v1_default": {
                "dimGuideOn": ev1["dimGuideOn"], "room": ev1["room"], "dimBtn": ev1["dimBtn"],
                "roomBtn": ev1["roomBtn"], "fitBarHidden": ev1["fitBar"]["hidden"] if ev1["fitBar"] else None,
                "dimGroup": ev1["dimGroup"], "roomGroup": ev1["roomGroup"],
                "w": ev1["snap"]["w"], "d": ev1["snap"]["d"], "model": ev1["snap"]["model"],
                "view": ev1["snap"]["view"],
            }}
            # v1 링크에 사양 변경 하나 실어 보기 (w 1800 · d 1900)
            arr_v1b = list(arr)
            arr_v1b[1] = 1800
            arr_v1b[2] = 1900
            code_v1b = b64u_enc(json.dumps([1] + arr_v1b[1:], separators=(",", ":")))
            open_pg(pg, base + "?s=" + code_v1b, settle=1500)
            ev1b = pg.evaluate(STATE_JS)
            r["v1_spec"] = {"w": ev1b["snap"]["w"], "d": ev1b["snap"]["d"], "dimGuideOn": ev1b["dimGuideOn"],
                            "room": ev1b["room"]}
            return r

        run_stage(b, "edge_v1", 1440, 900, st_edge_v1)

        def st_edge_bad(pg):
            arr = arr_default_of(pg)
            res = {}
            for name, tail, exp in (
                ("huge_neg", [1, 1, 99999, -5], {"rw": 8000, "rd": 1500}),
                ("nan_null", [1, 1, "abc", None], {"rw": 3000, "rd": 3400}),
                ("room_off_huge", [0, 0, 99999, -5], {"rw": 8000, "rd": 1500}),
            ):
                arr_t = list(arr) + tail
                link = base + "?s=" + b64u_enc(json.dumps(arr_t, separators=(",", ":"), ensure_ascii=False))
                open_pg(pg, link, settle=1400)
                ev = pg.evaluate(STATE_JS)
                res[name] = {
                    "dimGuideOn": ev["dimGuideOn"], "room": ev["room"], "expect": exp,
                    "ok": ev["room"]["w"] == exp["rw"] and ev["room"]["d"] == exp["rd"],
                    "dimBtn": ev["dimBtn"], "roomBtn": ev["roomBtn"],
                }
            return res

        run_stage(b, "edge_bad", 1440, 900, st_edge_bad)

        def st_edge_ui(pg):
            open_pg(pg, shared["url"], settle=1800)
            ui = pg.evaluate("""() => {
                const w = document.querySelector('#roomW');
                w.value = '99999';
                w.dispatchEvent(new Event('change', { bubbles: true }));
                return window.__beo.room.w;
            }""")
            return {"ui_clamp_99999": {"room_w": ui, "ok": ui == 8000}}

        run_stage(b, "edge_ui", 1440, 900, st_edge_ui)

        b.close()

    httpd.shutdown()
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    pc0, pc1, pc2, mo = (out.get(k, {}) for k in ("pc_default", "pc_set", "pc_restore", "mo_restore"))
    em, ev1, ebad, eui = (out.get(k, {}) for k in ("edge_meta", "edge_v1", "edge_bad", "edge_ui"))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    def fbk(x):
        return (x.get("fitBar") or {}).get("hidden")
    main_logs = []
    for k in ("pc_default", "pc_set", "pc_restore", "mo_restore", "edge_meta", "edge_v1", "edge_bad", "edge_ui"):
        main_logs += out.get(k, {}).get("console", [])
    err_only = [x for x in main_logs if x[0] in ("error", "pageerror")]
    checks = [
        ("PC 기본: 치수 OFF · 내 방 OFF", pc0.get("dimGuideOn") is False and pc0.get("room", {}).get("on") is False),
        ("PC 기본: URL 꼬리 생략(배열 길이 37)", em.get("encode_default_len") == 37),
        ("치수 ON: 주소창 ?s= 즉시 갱신(ms)", pc1.get("url_change_ms_dim", -1) > 0),
        ("치수 ON: URL ?s= 에 dim=1", (pc1.get("decoded") or {}).get("dim") is True),
        ("내 방 ON: URL ?s= 에 ron=1 · 3000×3400",
         (pc1.get("decoded") or {}).get("ron") is True and (pc1.get("decoded") or {}).get("rw") == 3000
         and (pc1.get("decoded") or {}).get("rd") == 3400),
        ("URL 변경됨(기본 → 설정)", bool(pc1.get("url")) and pc1.get("url") != pc0.get("url")),
        ("복원: 40항목 스냅샷 일치", pc2.get("diff") == {}),
        ("복원: dimGuide ON · room ON 3000×3400",
         pc2.get("dimGuideOn") is True and pc2.get("room") == {"on": True, "w": 3000, "d": 3400}),
        ("복원: 3D dimGuide 그룹 존재·표시", bool(pc2.get("dimGroup", {}).get("found")) and bool(pc2.get("dimGroup", {}).get("visible"))),
        ("복원: 3D roomBoundary 그룹 존재", bool(pc2.get("roomGroup", {}).get("found"))),
        ("복원: 치수 버튼 aria-pressed=true", pc2.get("dimBtn") == "true"),
        ("복원: 내 방 토글 aria-checked=true", pc2.get("roomBtn") == "true"),
        ("복원: 입력 3000/3400 · 보통방 선택 · 섹션 열림",
         pc2.get("roomW") == "3000" and pc2.get("roomD") == "3400"
         and pc2.get("mediumPressed") == "true" and pc2.get("spaceOpen") is True),
        ("복원: #innerFitBar 배지 표시", fbk(pc2) is False and "내 방" in (pc2.get("fitBar") or {}).get("text", "")),
        ("모바일 복원: dimGuide ON · room 3000×3400 · 그룹",
         mo.get("dimGuideOn") is True and mo.get("room") == {"on": True, "w": 3000, "d": 3400}
         and bool(mo.get("dimGroup", {}).get("found")) and bool(mo.get("roomGroup", {}).get("found"))),
        ("모바일: #innerFitBar 표시 · 가로 넘침 0", fbk(mo) is False and mo.get("scrollx") == 0),
        ("PC: 가로 넘침 0 (기본·설정·복원)",
         pc0.get("scrollx") == 0 and pc1.get("scrollx") == 0 and pc2.get("scrollx") == 0),
        ("v1 링크: 기본값(OFF) 로 열림",
         ev1.get("v1_default", {}).get("dimGuideOn") is False and ev1.get("v1_default", {}).get("room", {}).get("on") is False),
        ("v1 링크: 사양(1800×1900) 복원 · 치수/내 방 OFF",
         ev1.get("v1_spec", {}).get("w") == 1800 and ev1.get("v1_spec", {}).get("d") == 1900
         and ev1.get("v1_spec", {}).get("dimGuideOn") is False and ev1.get("v1_spec", {}).get("room", {}).get("on") is False),
        ("비정상 99999/-5 → 8000/1500", bool(ebad.get("huge_neg", {}).get("ok"))),
        ("비정상 \"abc\"/null → 3000/3400", bool(ebad.get("nan_null", {}).get("ok"))),
        ("범위 밖(내 방 OFF) → 8000/1500", bool(ebad.get("room_off_huge", {}).get("ok"))),
        ("UI 입력 99999 → 8000 클램프", bool(eui.get("ui_clamp_99999", {}).get("ok"))),
        ("콘솔 에러 0", not err_only),
        ("콘솔 경고 0", not main_logs),
    ]
    print("\n=== 검수 결과 ===")
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
    print("RETRIES:", json.dumps(out["retries"], ensure_ascii=False))
    raise SystemExit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main()
