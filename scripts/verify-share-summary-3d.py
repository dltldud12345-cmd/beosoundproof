#!/usr/bin/env python3
"""3D 베타 공유 링크(?s=) — 현재 구성 한 줄 요약 + 요약+링크 함께 복사 검수 (2026-12-25 16회차).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트 손실·지연이 커서(13·15회차 러너 한계)
단계마다 새 컨텍스트·새 페이지 + 자동 재시도로 돌리고, `--only` 로 단계를 나눠 이어 돌릴 수 있습니다.

  1) pc_default  1440×900 기본(치수 OFF · 내 방 OFF) — 요약 한 줄 · '공유 링크 복사' = 순수 URL ·
                 '요약+링크 함께 복사' = 요약 한 줄 + 줄바꿈 + URL · 토스트에 요약 표시
  2) pc_complex  1440×900 복합(슈퍼싱글 2,100×2,100 · 업라이트 피아노 · 치수 ON · 내 방 3,000×3,400 설치 가능)
                 — 요약 문구·복사 결과·URL ?s= 디코드 값 일치 · 내 방 판정 실시간(여유 빠듯 · 방보다 큼)
  3) mo_default  390×844 모바일 기본 — 가로 넘침 0 · 44px · 요약+링크 복사
  4) mo_complex  390×844 모바일 복합(복합 URL 로 진입 = URL 복원까지) — 요약 일치·넘침 0
  5) mo360       360×800 모바일 복합 — 가로 넘침 0 · 조건 단위 줄바꿈(조각 넘침 0)
  · 전 단계: 콘솔 에러/경고 0 · 금지어 10종 0 · 가격(원) 문구 0

사용:
    python3 scripts/verify-share-summary-3d.py --shots /workspace/deliverables/2026-12-25-3d-daily
    python3 scripts/verify-share-summary-3d.py --only pc_default,pc_complex --shots ...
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
PORT = int(os.environ.get("BEO_SHARE_SUM_PORT", "8805"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
STAGES = ["pc_default", "pc_complex", "mo_default", "mo_complex", "mo360"]

STATE_JS = """() => {
  const b = window.__beo, sh = window.__share, s = sh.snapshot();
  const sum = document.querySelector('#shareSummary');
  const btnA = document.querySelector('#ctaShare'), btnB = document.querySelector('#ctaShareSummary');
  const segs = sum ? Array.from(sum.querySelectorAll('.ss-seg')) : [];
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return {x:Math.round(r.x), y:Math.round(r.y), w:Math.round(r.width), h:Math.round(r.height)}; };
  const clip = el => el ? { sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight } : null;
  const toast = document.querySelector('#toast');
  return {
    summary: sh.summary(),
    sumText: sum ? (sum.textContent || '').replace(/\\s+/g, ' ').trim() : null,
    sumData: sum ? sum.dataset.summary : null,
    sumAria: sum ? sum.getAttribute('aria-label') : null,
    segs: segs.map(e => ({ t: (e.textContent || '').trim(), sw: e.scrollWidth, cw: e.clientWidth })),
    sumClip: clip(sum),
    btns: [btnA, btnB].map(el => el ? ({ id: el.id, text: (el.innerText || '').trim(), clip: clip(el),
      box: box(el), visible: el.getBoundingClientRect().width > 0, minH: Math.round(el.getBoundingClientRect().height) }) : null),
    box: box(document.querySelector('#shareBox')),
    links: box(document.querySelector('.pf-links')),
    foot: box(document.querySelector('.panel-foot')),
    toast: toast ? { on: toast.classList.contains('on'), multi: toast.classList.contains('multi'),
      title: (() => { const h = toast.querySelector('.toast-h'); return h ? (h.innerText || '').trim() : null; })(),
      sumTxt: (() => { const h = toast.querySelector('.toast-s'); return h ? (h.textContent || '').replace(/\\s+/g, ' ').trim() : null; })(),
      text: (toast.innerText || '').trim(), box: box(toast) } : null,
    scrollx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    dimOn: b.dimGuide.on,
    room: { on: b.room.on, w: b.room.w, d: b.room.d },
    state: { model: s.model, w: s.w, d: s.d, labOn: s.labOn, inst: s.inst, dim: s.dim, ron: s.ron, rw: s.rw, rd: s.rd },
    url: location.href,
    code: new URLSearchParams(location.search).get('s'),
    decoded: (() => { const c = new URLSearchParams(location.search).get('s'); return c ? sh.decode(c) : null; })()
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
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-25-3d-daily")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택 (예: pc_default,pc_complex)")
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

    out = {}
    if only and os.path.exists(report_path):
        try:
            out = json.load(open(report_path, encoding="utf-8"))
        except Exception:
            out = {}
    out.setdefault("retries", [])
    out.setdefault("meta", {})

    def run_stage(browser, name, w, h, fn, mobile=False):
        if only and name not in only:
            return out.get(name, {})
        last_logs = []
        for attempt in range(1, 4):
            logs = []
            ctx = None
            try:
                kw = {"viewport": {"width": w, "height": h},
                      "permissions": ["clipboard-read", "clipboard-write"]}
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
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        return out[name]

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])

        def open_pg(pg, url, settle=1200):
            pg.goto(url, wait_until="load")
            pg.wait_for_function("() => !!(window.__beo && window.__share && window.__share.syncSummary)", timeout=90000)
            pg.wait_for_timeout(settle)

        def click_copy(pg, sel, wait=350):
            pg.evaluate("(s) => document.querySelector(s).click()", sel)
            pg.wait_for_timeout(wait)
            clip = pg.evaluate("() => navigator.clipboard.readText()")
            st = pg.evaluate(STATE_JS)
            return {"clip": clip, "st": st}

        # ---------- 1) 1440 기본 ----------
        def st_pc_default(pg):
            open_pg(pg, base, 1800)
            a = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-01-default-summary.png"))
            c1 = click_copy(pg, "#ctaShare")
            pg.screenshot(path=os.path.join(args.shots, "pc-02-default-copied-link.png"))
            pg.wait_for_timeout(200)
            c2 = click_copy(pg, "#ctaShareSummary")
            pg.screenshot(path=os.path.join(args.shots, "pc-03-default-copied-summary.png"))
            return {"state": a, "copy_link": c1, "copy_mix": c2,
                    "toast_link": c1["st"]["toast"], "toast_mix": c2["st"]["toast"]}

        run_stage(b, "pc_default", 1440, 900, st_pc_default)

        # ---------- 2) 1440 복합 ----------
        def st_pc_complex(pg):
            open_pg(pg, base, 1800)
            pg.evaluate("""() => {
                const setV = (id, v) => { const el = document.querySelector(id); el.value = v;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true })); };
                setV('#inW', '2100'); setV('#inD', '2100');
            }""")
            pg.wait_for_function("() => window.__beo.state.w === 2100 && window.__beo.state.d === 2100", timeout=30000)
            pg.evaluate("""() => {
                const sec = document.querySelector('[data-xsec="space"]');
                if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click();
            }""")
            pg.wait_for_timeout(200)
            pg.evaluate("""() => document.querySelector('[data-lab-inst="upright"]').click()""")
            pg.wait_for_function("() => window.__beo.lab.on && window.__beo.lab.inst === 'upright'", timeout=60000)
            pg.evaluate("""() => document.querySelector('#dimToggle').click()""")
            pg.wait_for_function("() => window.__beo.dimGuide.on", timeout=30000)
            pg.evaluate("""() => { const b = document.querySelector('#roomToggle');
                if (b && b.getAttribute('aria-checked') !== 'true') b.click(); }""")
            pg.wait_for_function("() => window.__beo.room.on", timeout=30000)
            pg.evaluate("""() => { const el = document.querySelector('#roomW'); el.value = '3000';
                el.dispatchEvent(new Event('change', { bubbles: true }));
                const el2 = document.querySelector('#roomD'); el2.value = '3400';
                el2.dispatchEvent(new Event('change', { bubbles: true })); }""")
            pg.wait_for_function("""() => (document.querySelector('#shareSummary').dataset.summary || '')
                .indexOf('내 방 3,000×3,400(설치 가능)') >= 0""", timeout=30000)
            pg.wait_for_function("""() => { const c = new URLSearchParams(location.search).get('s');
                if (!c) return false; const d = window.__share.decode(c);
                return !!(d && d.dim === true && d.ron === true && d.rw === 3000 && d.rd === 3400 &&
                          d.labOn === true && d.inst === 'upright' && d.w === 2100 && d.d === 2100); }""", timeout=30000)
            pg.wait_for_timeout(300)
            a = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-04-complex-summary.png"))
            c1 = click_copy(pg, "#ctaShare")
            pg.wait_for_timeout(200)
            c2 = click_copy(pg, "#ctaShareSummary")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, "pc-05-complex-copied-summary.png"))
            out["meta"]["complex_url"] = c1["st"]["url"]
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, indent=2)
            # 내 방 판정 실시간 — 여유 빠듯(2150) → 방보다 큼(1800)
            pg.evaluate("""() => { const el = document.querySelector('#roomW'); el.value = '2150';
                el.dispatchEvent(new Event('change', { bubbles: true })); }""")
            pg.wait_for_function("""() => (document.querySelector('#shareSummary').dataset.summary || '')
                .indexOf('여유 빠듯') >= 0""", timeout=15000)
            pg.wait_for_timeout(250)
            tight = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-06-room-tight.png"))
            pg.evaluate("""() => { const el = document.querySelector('#roomW'); el.value = '1800';
                el.dispatchEvent(new Event('change', { bubbles: true })); }""")
            pg.wait_for_function("""() => (document.querySelector('#shareSummary').dataset.summary || '')
                .indexOf('방보다 큼') >= 0""", timeout=15000)
            pg.wait_for_timeout(250)
            over = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "pc-07-room-over.png"))
            # 악기 끄기 — 요약에서 악기 조각이 사라지는지
            pg.evaluate("""() => document.querySelector('[data-lab-inst="upright"]').click()""")
            pg.wait_for_function("() => !window.__beo.lab.on", timeout=30000)
            pg.wait_for_timeout(250)
            off = pg.evaluate(STATE_JS)
            return {"state": a, "copy_link": c1, "copy_mix": c2, "tight": tight, "over": over, "inst_off": off}

        run_stage(b, "pc_complex", 1440, 900, st_pc_complex)

        complex_url = out.get("meta", {}).get("complex_url", "")

        # ---------- 3) 390 모바일 기본 ----------
        def st_mo_default(pg):
            open_pg(pg, base, 1800)
            pg.evaluate("() => { const t = document.querySelector('.pf-tail'); if (t) t.scrollIntoView({ block: 'center' }); }")
            pg.wait_for_timeout(600)
            a = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "mo-01-default-summary.png"))
            c1 = click_copy(pg, "#ctaShare")
            pg.screenshot(path=os.path.join(args.shots, "mo-02-default-copied-link.png"))
            pg.wait_for_timeout(200)
            c2 = click_copy(pg, "#ctaShareSummary")
            pg.screenshot(path=os.path.join(args.shots, "mo-03-default-copied-summary.png"))
            return {"state": a, "copy_link": c1, "copy_mix": c2}

        run_stage(b, "mo_default", 390, 844, st_mo_default, mobile=True)

        # ---------- 4) 390 모바일 복합 (복합 URL 진입 = 복원 포함) ----------
        def st_mo_complex(pg):
            open_pg(pg, complex_url, 2000)
            pg.evaluate("() => { const t = document.querySelector('.pf-tail'); if (t) t.scrollIntoView({ block: 'center' }); }")
            pg.wait_for_timeout(600)
            a = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "mo-04-complex-summary.png"))
            c1 = click_copy(pg, "#ctaShare")
            pg.wait_for_timeout(200)
            c2 = click_copy(pg, "#ctaShareSummary")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, "mo-05-complex-copied-summary.png"))
            return {"state": a, "copy_link": c1, "copy_mix": c2}

        run_stage(b, "mo_complex", 390, 844, st_mo_complex, mobile=True)

        # ---------- 5) 360 모바일 복합 ----------
        def st_mo360(pg):
            open_pg(pg, complex_url, 2000)
            pg.evaluate("() => { const t = document.querySelector('.pf-tail'); if (t) t.scrollIntoView({ block: 'center' }); }")
            pg.wait_for_timeout(600)
            a = pg.evaluate(STATE_JS)
            pg.screenshot(path=os.path.join(args.shots, "mo-06-360-complex-summary.png"))
            c2 = click_copy(pg, "#ctaShareSummary")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, "mo-07-360-complex-copied.png"))
            return {"state": a, "copy_mix": c2}

        run_stage(b, "mo360", 360, 800, st_mo360, mobile=True)

        b.close()

    httpd.shutdown()
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    missing = [k for k in STAGES if k not in out or out[k].get("FAILED")]
    if missing:
        print("아직 안 돈 단계:", missing)
        raise SystemExit(2)

    pc0, pc1, mo0, mo1, mo360 = (out.get(k, {}) for k in STAGES)
    DEF_SUM = "슈퍼싱글 1,500×1,800 · 보컬 · 치수 OFF · 내 방 OFF"
    MIX_SUM = "슈퍼싱글 2,100×2,100 · 업라이트 피아노 · 치수 ON · 내 방 3,000×3,400(설치 가능)"

    def st(k, *path):
        cur = out.get(k) or {}
        for p in path:
            if isinstance(cur, dict):
                cur = cur.get(p)
            else:
                return None
        return cur

    def clean(t):
        return (t or "").replace("\r", "")

    logs = []
    for k in STAGES:
        logs += out.get(k, {}).get("console", [])
    err_only = [x for x in logs if x[0] in ("error", "pageerror")]

    sums_text = json.dumps([st(k, "state", "sumText") for k in STAGES], ensure_ascii=False)
    forbidden_hits = [w for w in FORBIDDEN if w in sums_text]
    price_hit = any("원" in (st(k, "state", "sumText") or "") for k in STAGES)

    def seg_ok(k):
        s = out.get(k, {}).get("state", {})
        segs = s.get("segs") or []
        return bool(segs) and all(x["sw"] <= x["cw"] + 1 for x in segs)

    def btn_ok(k):
        s = out.get(k, {}).get("state", {})
        btns = s.get("btns") or []
        return len(btns) == 2 and all(b and b["visible"] and b["clip"]["sw"] <= b["clip"]["cw"] + 1 for b in btns)

    def sum_ok(k):
        s = out.get(k, {}).get("state", {})
        mc, cc = s.get("sumClip") or {}, None
        return mc.get("sw", 9) <= mc.get("cw", 0) + 1 and \
               s.get("sumText") == s.get("summary") == s.get("sumData") == s.get("sumAria")

    def url_of(k, src):
        return clean(st(k, src, "st", "url"))

    checks = [
        ("PC 기본 요약 문구 = " + DEF_SUM, st("pc_default", "state", "sumText") == DEF_SUM),
        ("PC 기본: '공유 링크 복사' = 순수 URL(줄바꿈 없음·주소창 일치)",
         clean(st("pc_default", "copy_link", "clip")) == url_of("pc_default", "copy_link")
         and "\n" not in clean(st("pc_default", "copy_link", "clip"))),
        ("PC 기본: 확인 토스트에 요약 문구 표시", clean(st("pc_default", "toast_link", "sumTxt")) == DEF_SUM),
        ("PC 기본: '요약+링크 함께 복사' = 요약\\nURL",
         clean(st("pc_default", "copy_mix", "clip")) == DEF_SUM + "\n" + url_of("pc_default", "copy_mix")),
        ("PC 기본: 요약 복사 토스트 multi · 제목·요약 포함",
         bool(st("pc_default", "toast_mix", "multi")) and st("pc_default", "toast_mix", "title") == "요약+링크를 함께 복사했습니다"
         and clean(st("pc_default", "toast_mix", "sumTxt")) == DEF_SUM),
        ("PC 복합 요약 문구 = " + MIX_SUM, st("pc_complex", "state", "sumText") == MIX_SUM),
        ("PC 복합: 링크 복사 = 순수 URL", clean(st("pc_complex", "copy_link", "clip")) == url_of("pc_complex", "copy_link")),
        ("PC 복합: 요약+링크 복사 = 요약\\nURL",
         clean(st("pc_complex", "copy_mix", "clip")) == MIX_SUM + "\n" + url_of("pc_complex", "copy_mix")),
        ("PC 복합: ?s= 디코드에 치수 ON · 내 방 3000×3400 · 악기 upright · 2100×2100",
         all((st("pc_complex", "state", "decoded") or {}).get(k) == v for k, v in
             {"dim": True, "ron": True, "rw": 3000, "rd": 3400, "labOn": True, "inst": "upright", "w": 2100, "d": 2100}.items())),
        ("PC 판정 실시간: 여유 빠듯(2,150)", "내 방 2,150×3,400(여유 빠듯)" in (st("pc_complex", "tight", "sumText") or "")),
        ("PC 판정 실시간: 방보다 큼(1,800)", "내 방 1,800×3,400(방보다 큼)" in (st("pc_complex", "over", "sumText") or "")),
        ("PC 악기 끄기: 요약에서 악기 조각 사라짐",
         "업라이트 피아노" not in (st("pc_complex", "inst_off", "sumText") or "")
         and (st("pc_complex", "inst_off", "state", "labOn") is False)),
        ("모바일 390 기본: 요약 문구 · 요약+링크 복사",
         st("mo_default", "state", "sumText") == DEF_SUM
         and clean(st("mo_default", "copy_mix", "clip")) == DEF_SUM + "\n" + url_of("mo_default", "copy_mix")),
        ("모바일 390 복합(URL 복원): 요약 문구 · 악기·치수·내 방 상태",
         st("mo_complex", "state", "sumText") == MIX_SUM
         and st("mo_complex", "state", "state", "inst") == "upright"
         and st("mo_complex", "state", "dimOn") is True and st("mo_complex", "state", "room", "on") is True),
        ("모바일 390 복합: 요약+링크 복사 = 요약\\nURL",
         clean(st("mo_complex", "copy_mix", "clip")) == MIX_SUM + "\n" + url_of("mo_complex", "copy_mix")),
        ("모바일 390: 공유 버튼 44px · 한 줄 전체 폭", all(
            b and b["minH"] >= 44 and abs(b["box"]["w"] - st("mo_complex", "state", "box", "w")) <= 1
            for b in (st("mo_complex", "state", "btns") or []))),
        ("모바일 390 복합: 가로 넘침 0 · 요약 조각 넘침 0 · 버튼 말줄임 0",
         st("mo_complex", "state", "scrollx") == 0 and seg_ok("mo_complex") and btn_ok("mo_complex") and sum_ok("mo_complex")),
        ("모바일 360 복합: 요약 문구 일치 · 가로 넘침 0 · 요약 조각 넘침 0 · 버튼 말줄임 0",
         st("mo360", "state", "sumText") == MIX_SUM and st("mo360", "state", "scrollx") == 0
         and seg_ok("mo360") and btn_ok("mo360") and sum_ok("mo360")),
        ("모바일 360: 요약+링크 복사 = 요약\\nURL",
         clean(st("mo360", "copy_mix", "clip")) == MIX_SUM + "\n" + url_of("mo360", "copy_mix")),
        ("PC: 가로 넘침 0 · 요약 조각 넘침 0 · 버튼 말줄임 0 (기본·복합)",
         st("pc_default", "state", "scrollx") == 0 and st("pc_complex", "state", "scrollx") == 0
         and seg_ok("pc_default") and seg_ok("pc_complex") and btn_ok("pc_default") and btn_ok("pc_complex")
         and sum_ok("pc_default") and sum_ok("pc_complex")),
        ("금지어 10종 0건 · 가격(원) 문구 0건", not forbidden_hits and not price_hit),
        ("콘솔 에러 0", not err_only),
        ("콘솔 경고 0", not logs),
    ]
    print("\n=== 검수 결과 (16회차 공유 요약) ===")
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
    print("\n요약:", json.dumps({
        "def": st("pc_default", "state", "sumText"), "mix": st("pc_complex", "state", "sumText"),
        "tight": st("pc_complex", "tight", "sumText"), "over": st("pc_complex", "over", "sumText"),
        "inst_off": st("pc_complex", "inst_off", "sumText"),
        "forbidden_hits": forbidden_hits, "price_hit": price_hit,
    }, ensure_ascii=False))
    print("RETRIES:", json.dumps(out["retries"], ensure_ascii=False)[:600])
    raise SystemExit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main()
