#!/usr/bin/env python3
"""3D 천장 분할 가드(#splitAlert) 악기·장비 판정 배지 검수 (2026-12-28 17회차 · 2026-12-29 P1~P3 수정 반영).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트 손실·지연이 커서(13·15회차 러너 한계)
단계마다 새 컨텍스트·새 페이지 + 자동 재시도로 돌립니다.

  1) pc_split   1440×900 · 2,500×2,600 + 업라이트 피아노
                 → 분할 경고(is-split) + `2,400mm 맞춤 시 업라이트 피아노 · 여유` 배지
                 → `2,400mm로 맞추기 · −XX만 원` 클릭 후 규격 2,400×2,600 · 분할 경고·배지 숨김(≤2,400) ·
                   labFit·innerFitBar `여유` == 클릭 전 예측 `여유` · 금액 차액 = 버튼 표시 절약액 일치
                 → 2,400×2,400 힌트 상태: 경고·배지 숨김 · 악기 OFF 시 배지 숨김 · 다시 ON 시 복귀
  2) pc_status  1440×900 · 분할 경고 상태에서 상태별 배지 — 전자피아노 최대 규격(2,200×900 → 설치 불가,
                 0° 배치 기준 — P1) · 전자피아노 2,100×900(딱 맞음, P2) · 전자드럼 최대 규격(설치 불가)
                 · 각 경우 버튼 클릭 후 labFit·innerFitBar 판정 == 클릭 전 예측(일치 검증)
  3) regress    1440×900 · 악기 ON 기본 규격(≤2,400) — #splitAlert 숨김(배지 0) · innerFitBar · labFit · 공유 요약 회귀 없음
  4) mo390      390×844  · 분할 경고 + 배지 · 가로 넘침 0 · 겹침/잘림 0 · 버튼 44px · 클릭 후 경고·배지 숨김
  5) mo360      360×800  · 분할 경고 + 배지 · 가로 넘침 0 · 겹침/잘림 0 · 버튼 44px
  · 전 단계: 콘솔 에러/경고 0 · 금지어 10종 0

사용:
    python3 scripts/verify-split-guard-fit-3d.py --shots /workspace/deliverables/2026-12-28-3d-daily
    python3 scripts/verify-split-guard-fit-3d.py --only pc_split --shots ...
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_SPLIT_GUARD_PORT", "8826"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
STAGES = ["pc_split", "pc_status", "regress", "mo390", "mo360"]
SPLIT_TX = "짧은 변 2,400mm 이하는 표준 판재 규격이라 가장 합리적입니다"
STATUS_LABEL = {"roomy": "여유", "ok": "적정", "caution": "주의", "narrow": "딱 맞음",
                "tight": "좁음", "blocked": "설치 불가"}

STATE_JS = """() => {
  const sa = window.__beo.splitAlert();
  const q = s => document.querySelector(s);
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) }; };
  const el = q('#splitAlert');
  const cs = el ? getComputedStyle(el) : null;
  const saB = box(el);
  const priceNum = s => { const t = (s || '').replace(/[^0-9]/g, ''); return t ? +t : null; };
  const inter = (a, b) => !!(a && b && a.w > 0 && b.w > 0 && a.x < b.right && a.right > b.x && a.y < b.bottom && b.y < a.bottom);
  const kids = el ? Array.from(el.querySelectorAll('*')).map(k => ({ cls: k.className && String(k.className),
    sw: k.scrollWidth, cw: k.clientWidth, box: box(k) })) : [];
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    scrollx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    state: { model: window.__beo.state.model, w: window.__beo.state.w, d: window.__beo.state.d, view: window.__beo.state.view },
    labOn: !!window.__beo.lab.on, inst: window.__beo.lab.inst,
    sa,
    saBox: saB, saHidden: el ? el.hidden : null,
    saDisplay: cs ? cs.display : null,
    saClip: el ? { sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight } : null,
    saKids: kids,
    overlap: sa ? inter(sa.badge && sa.badge.box, sa.btn && sa.btn.box) : false,
    badgeInside: sa && sa.badge ? (() => { const b = saB; const r = sa.badge.box; return !!b && r.x >= b.x - 1 && r.right <= b.right + 1; })() : null,
    btnInside: sa && sa.btn ? (() => { const b = saB; const r = sa.btn.box; return !!b && r.x >= b.x - 1 && r.right <= b.right + 1; })() : null,
    topPrice: q('#topPrice') ? q('#topPrice').textContent.trim() : null,
    topNum: priceNum(q('#topPrice') && q('#topPrice').textContent),
    footPrice: q('#footPrice') ? q('#footPrice').textContent.trim() : null,
    footNum: priceNum(q('#footPrice') && q('#footPrice').textContent),
    innerFitBar: q('#innerFitBar') ? { hidden: q('#innerFitBar').hidden, text: (q('#innerFitBar').textContent || '').replace(/\\s+/g, ' ').trim() } : null,
    innerNote: q('#innerNote') ? (q('#innerNote').textContent || '').replace(/\\s+/g, ' ').trim() : null,
    splitNote: q('#splitNote') ? (q('#splitNote').textContent || '').replace(/\\s+/g, ' ').trim() : null,
    shareSummary: q('#shareSummary') ? (q('#shareSummary').textContent || '').replace(/\\s+/g, ' ').trim() : null,
    labFit: q('#labFit') ? { hidden: q('#labFit').hidden, text: (q('#labFit').textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 400),
      hasBadge: !!q('#labFit .lab-badge'), badgeCls: q('#labFit .lab-badge') ? q('#labFit .lab-badge').className : null } : null,
    sizeW: q('#labSizeW') ? q('#labSizeW').value : null,
    sizeD: q('#labSizeD') ? q('#labSizeD').value : null,
    pillar: [1, 2, 3, 4].filter(n => q('#pillar' + n) && !q('#pillar' + n).hidden)[0] || null,
    alertCls: el ? el.className : null
  };
}
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-28-3d-daily")
    ap.add_argument("--only", default="", help="콤마로 실행 단계만 선택 (예: pc_split,pc_status)")
    ap.add_argument("--evaluate-only", action="store_true", help="저장된 qa-report.json 으로 판정만 다시 실행")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    report_path = os.path.join(args.shots, "qa-report.json")
    only = [x.strip() for x in args.only.split(",") if x.strip()]

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/{FILE}"

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p) and os.listdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    out = {}
    if (only or args.evaluate_only) and os.path.exists(report_path):
        try:
            out = json.load(open(report_path, encoding="utf-8"))
        except Exception:
            out = {}
    out.setdefault("retries", [])
    out.setdefault("meta", {})

    def save():
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)

    def run_stage(browser, name, w, h, fn, mobile=False):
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
                save()
                return res
            except Exception as e:
                out["retries"].append({"stage": name, "attempt": attempt, "error": str(e)[:300]})
                try:
                    ctx.close()
                except Exception:
                    pass
        out[name] = {"FAILED": True, "console": last_logs}
        save()
        return out[name]

    if not args.evaluate_only:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                        "--use-gl=angle", "--use-angle=swiftshader"])

            def open_pg(pg, url=base, settle=1400):
                pg.goto(url, wait_until="load")
                pg.wait_for_function("() => !!(window.__beo && window.__beo.splitAlert && window.__share)", timeout=90000)
                pg.wait_for_timeout(settle)

            def set_dims(pg, w, d):
                pg.evaluate("""([w, d]) => {
                    const setV = (id, v) => { const el = document.querySelector(id); el.value = v;
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true })); };
                    setV('#inW', String(w)); setV('#inD', String(d));
                }""", [w, d])
                pg.wait_for_function("([w, d]) => window.__beo.state.w === w && window.__beo.state.d === d", arg=[w, d], timeout=30000)
                pg.wait_for_timeout(500)

            def open_space_section(pg):
                pg.evaluate("""() => { const sec = document.querySelector('[data-xsec="space"]');
                    if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click(); }""")
                pg.wait_for_timeout(450)

            def pick_inst(pg, inst):
                pg.evaluate("(id) => document.querySelector('[data-lab-inst=\"' + id + '\"]').click()", inst)
                pg.wait_for_function("(id) => window.__beo.lab.on && window.__beo.lab.inst === id", arg=inst, timeout=60000)
                pg.wait_for_timeout(650)

            def show_pillar1(pg, sel="#splitAlert"):
                pg.evaluate("() => { const t = document.querySelector('#pillarTab1'); if (t) t.click(); }")
                pg.wait_for_timeout(250)
                pg.evaluate("(s) => { const el = document.querySelector(s); if (el) el.scrollIntoView({ block: 'center' }); }", sel)
                pg.wait_for_timeout(450)

            def set_lab_size(pg, w, d):
                pg.evaluate("""([w, d]) => {
                    const setV = (id, v) => { const el = document.querySelector(id); el.value = v;
                        el.dispatchEvent(new Event('input', { bubbles: true })); };
                    setV('#labSizeW', String(w)); setV('#labSizeD', String(d));
                }""", [w, d])
                pg.wait_for_timeout(900)
                pg.wait_for_function("() => window.__beo.lab.on", timeout=15000)

            def st(pg):
                return pg.evaluate(STATE_JS)

            # ---------- 1) PC 분할 경고 → 클릭 → 힌트 → OFF → ON ----------
            def st_pc_split(pg):
                open_pg(pg)
                set_dims(pg, 2500, 2600)
                open_space_section(pg)
                pick_inst(pg, "upright")
                pg.wait_for_function("""() => { const s = window.__beo.splitAlert();
                    return s && s.isSplit && s.badge && s.badge.kind === 'cut' && !!s.btn; }""", timeout=20000)
                show_pillar1(pg)
                a = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-01-split-upright-badge.png"))
                # 2,400mm로 맞추기 클릭 — 실제 규격·배지·금액 차액 확인
                pg.evaluate("() => document.querySelector('#splitAlert .sa-fit').click()")
                pg.wait_for_function("() => window.__beo.state.w === 2400 && window.__beo.state.d === 2600", timeout=30000)
                pg.wait_for_function("""() => { const s = window.__beo.splitAlert();
                    return s && s.hidden && !s.isSplit && !s.hasFit && !s.badge; }""", timeout=30000)
                pg.wait_for_function("() => window.__beo.lab.space && window.__beo.lab.space.status === 'roomy'", timeout=30000)
                pg.wait_for_timeout(900)
                show_pillar1(pg)
                b1 = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-02-after-fit-2400.png"))
                # 2,400×2,400 힌트 상태 배지
                set_dims(pg, 2400, 2400)
                pg.wait_for_timeout(600)
                show_pillar1(pg)
                c1 = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-03-2400-hint.png"))
                # 악기 OFF — 배지 숨김(기존 화면)
                pg.evaluate("() => document.querySelector('[data-lab-inst=\"upright\"]').click()")
                pg.wait_for_function("() => !window.__beo.lab.on", timeout=30000)
                pg.wait_for_timeout(500)
                show_pillar1(pg)
                off = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-04-instrument-off.png"))
                # 다시 ON — 배지 복귀
                pg.evaluate("() => document.querySelector('[data-lab-inst=\"upright\"]').click()")
                pg.wait_for_function("() => window.__beo.lab.on && window.__beo.lab.inst === 'upright'", timeout=60000)
                pg.wait_for_timeout(700)
                on2 = st(pg)
                # lab off 상태에서 분할 경고는 기존 문구만 (360·390 아님, PC)
                pg.evaluate("() => document.querySelector('[data-lab-inst=\"upright\"]').click()")
                pg.wait_for_function("() => !window.__beo.lab.on", timeout=30000)
                pg.wait_for_timeout(300)
                set_dims(pg, 2500, 2600)
                pg.wait_for_timeout(600)
                off_bad = st(pg)
                return {"split": a, "after_click": b1, "hint2400": c1, "off": off, "on_again": on2, "off_bad": off_bad}

            run_stage(b, "pc_split", 1440, 900, st_pc_split)

            # ---------- 2) PC 상태별 배지 — 예측 == 클릭 후 실제 ----------
            def cut_badge_wait(pg, status):
                pg.wait_for_function("""(st) => { const s = window.__beo.splitAlert();
                    return s && s.isSplit && s.badge && s.badge.kind === 'cut' && s.badge.status === st; }""", arg=status, timeout=30000)

            def st_pc_status(pg):
                open_pg(pg)
                set_dims(pg, 2500, 2600)
                open_space_section(pg)
                # (a) 전자피아노 최대 규격 2,200×900 — 0° 배치 기준 설치 불가 (P1: 예전 '좁음' 역전)
                pick_inst(pg, "digital")
                set_lab_size(pg, 2200, 900)
                cut_badge_wait(pg, "blocked")
                pg.wait_for_timeout(400)
                show_pillar1(pg)
                d2200 = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-05-cut-d2200-blocked.png"))
                pg.evaluate("() => document.querySelector('#splitAlert .sa-fit').click()")
                pg.wait_for_function("() => window.__beo.state.w === 2400 && window.__beo.state.d === 2600", timeout=30000)
                pg.wait_for_function("() => window.__beo.lab.space && window.__beo.lab.space.status === 'blocked'", timeout=30000)
                pg.wait_for_timeout(900)
                show_pillar1(pg)
                d2200_after = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-06-after-d2200.png"))
                # (b) 전자피아노 2,100×900 — 벽 여유 40mm → '딱 맞음'(narrow) (P2: 예전 '좁음' 불일치)
                set_dims(pg, 2500, 2600)
                set_lab_size(pg, 2100, 900)
                cut_badge_wait(pg, "narrow")
                pg.wait_for_timeout(400)
                show_pillar1(pg)
                d2100 = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-07-cut-d2100-narrow.png"))
                pg.evaluate("() => document.querySelector('#splitAlert .sa-fit').click()")
                pg.wait_for_function("() => window.__beo.state.w === 2400 && window.__beo.state.d === 2600", timeout=30000)
                pg.wait_for_function("() => window.__beo.lab.space && window.__beo.lab.space.status === 'narrow'", timeout=30000)
                pg.wait_for_timeout(900)
                show_pillar1(pg)
                d2100_after = st(pg)
                # (c) 전자드럼 최대 규격 2,400×1,800 → 설치 불가
                set_dims(pg, 2500, 2600)
                pick_inst(pg, "drum")
                set_lab_size(pg, 2400, 1800)
                cut_badge_wait(pg, "blocked")
                pg.wait_for_timeout(400)
                show_pillar1(pg)
                drum = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-08-cut-drum-blocked.png"))
                pg.evaluate("() => document.querySelector('#splitAlert .sa-fit').click()")
                pg.wait_for_function("() => window.__beo.state.w === 2400 && window.__beo.state.d === 2600", timeout=30000)
                pg.wait_for_function("() => window.__beo.lab.space && window.__beo.lab.space.status === 'blocked'", timeout=30000)
                pg.wait_for_timeout(900)
                show_pillar1(pg)
                drum_after = st(pg)
                return {"d2200": d2200, "d2200_after": d2200_after, "d2100": d2100, "d2100_after": d2100_after,
                        "drum": drum, "drum_after": drum_after}

            run_stage(b, "pc_status", 1440, 900, st_pc_status)

            # ---------- 3) 회귀 — 기본 규격 악기 ON · innerFitBar · labFit · 공유 요약 ----------
            def st_regress(pg):
                open_pg(pg)
                set_dims(pg, 2100, 2100)
                open_space_section(pg)
                pick_inst(pg, "upright")
                show_pillar1(pg, "#innerFitBar")
                a = st(pg)
                pg.screenshot(path=os.path.join(args.shots, "pc-07-regress-2100.png"))
                # 분할 구간으로 올리면 같은 문구로 경고 복귀
                set_dims(pg, 2500, 2600)
                pg.wait_for_function("() => { const s = window.__beo.splitAlert(); return s && s.isSplit && !!s.btn; }", timeout=20000)
                pg.wait_for_timeout(400)
                bad = st(pg)
                return {"base2100": a, "bad2500": bad}

            run_stage(b, "regress", 1440, 900, st_regress)

            # ---------- 4) 모바일 390 ----------
            def st_mo(pg, name_prefix, do_click=False):
                open_pg(pg)
                set_dims(pg, 2500, 2600)
                open_space_section(pg)
                pick_inst(pg, "upright")
                pg.wait_for_function("""() => { const s = window.__beo.splitAlert();
                    return s && s.isSplit && s.badge && s.badge.kind === 'cut' && !!s.btn; }""", timeout=20000)
                show_pillar1(pg)
                a = st(pg)
                pg.screenshot(path=os.path.join(args.shots, name_prefix + "-split-badge.png"))
                res = {"split": a}
                if do_click:
                    pg.evaluate("() => document.querySelector('#splitAlert .sa-fit').click()")
                    pg.wait_for_function("() => window.__beo.state.w === 2400 && window.__beo.state.d === 2600", timeout=30000)
                    pg.wait_for_function("() => { const s = window.__beo.splitAlert(); return s && s.hidden && !s.isSplit && !s.hasFit && !s.badge; }", timeout=30000)
                    pg.wait_for_timeout(900)
                    show_pillar1(pg)
                    res["after_click"] = st(pg)
                    pg.screenshot(path=os.path.join(args.shots, name_prefix + "-after-fit-2400.png"))
                return res

            def st_mo390(pg):
                return st_mo(pg, "mo-01-390", do_click=True)

            run_stage(b, "mo390", 390, 844, st_mo390, mobile=True)

            # ---------- 5) 모바일 360 ----------
            def st_mo360(pg):
                return st_mo(pg, "mo-02-360", do_click=False)

            run_stage(b, "mo360", 360, 800, st_mo360, mobile=True)

            b.close()

        httpd.shutdown()
        save()

    missing = [k for k in STAGES if k not in out or out[k].get("FAILED")]
    if missing and not only:
        print("아직 안 돈 단계:", missing)
        raise SystemExit(2)
    if only:
        print("부분 실행 완료:", [k for k in only if k in out and not out[k].get("FAILED")], "· retries", len(out["retries"]))
        if any(out.get(k, {}).get("FAILED") for k in only):
            raise SystemExit(2)
        return

    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "ok": bool(cond), "detail": str(detail)[:220]})

    def badge_txt(sa):
        return (sa or {}).get("badge", {}).get("text") if sa and sa.get("badge") else None

    def norm(s):
        return re.sub(r"\s+", "", s or "")

    # ---- 1) pc_split ----
    a = out["pc_split"]["split"]
    sa = a["sa"]
    ck("pc_split.alert_visible", sa and not sa["hidden"] and sa["isSplit"] and sa["hasFit"], sa and sa["hidden"])
    ck("pc_split.alert_text", norm(sa["text"]).startswith(norm(SPLIT_TX)), sa["text"])
    ck("pc_split.btn_exists", bool(sa.get("btn")), sa.get("btn"))
    ck("pc_split.btn_text", sa.get("btn") and "2,400mm로 맞추기 · −" in sa["btn"]["text"] and sa["btn"]["text"].endswith("원"), sa.get("btn"))
    ck("pc_split.badge_kind_cut", sa.get("badge") and sa["badge"]["kind"] == "cut", sa.get("badge"))
    ck("pc_split.badge_status_roomy", sa.get("badge") and sa["badge"]["status"] == "roomy", sa.get("badge"))
    ck("pc_split.badge_text", norm(badge_txt(sa)) == norm("2,400mm 맞춤 시업라이트 피아노여유"), badge_txt(sa))
    ck("pc_split.badge_cls", sa.get("badge") and "lab-badge roomy" in sa["badge"]["cls"], sa.get("badge") and sa["badge"]["cls"])
    ck("pc_split.info_cut_2400x2600", sa["info"]["cut"] == {"w": 2400, "d": 2600}, sa["info"])
    ck("pc_split.save_matches_btn", sa["info"]["save"] > 0 and ("−" + ("%g" % (sa["info"]["save"] / 10000)) + "만") in sa["btn"]["text"], (sa["info"]["save"], sa["btn"]["text"]))

    b1 = out["pc_split"]["after_click"]
    sb = b1["sa"]
    ck("after.wd_2400x2600", b1["state"]["w"] == 2400 and b1["state"]["d"] == 2600, b1["state"])
    ck("after.alert_hidden", sb["hidden"] is True and sb["isSplit"] is False and sb.get("badge") is None, sb)
    ck("after.btn_gone", sb.get("btn") is None, sb.get("btn"))
    ck("after.no_fitbag_cls", b1["alertCls"] is None or "has-fit" not in (b1["alertCls"] or ""), b1["alertCls"])
    ck("after.matches_prediction", sa.get("badge") and b1["labFit"] and b1["labFit"]["badgeCls"] == "lab-badge " + sa["badge"]["status"]
       and b1["innerFitBar"] and b1["innerFitBar"]["text"].endswith(STATUS_LABEL.get(sa["badge"]["status"], "?")),
       (sa.get("badge") and sa["badge"]["status"], b1["labFit"] and b1["labFit"]["badgeCls"], b1["innerFitBar"] and b1["innerFitBar"]["text"]))
    ck("after.price_diff_equals_save", a["topNum"] - b1["topNum"] == sa["info"]["save"] and a["footNum"] - b1["footNum"] == sa["info"]["save"],
       f"{a['topNum']} → {b1['topNum']} (save {sa['info']['save']})")
    ck("after.top_eq_foot", b1["topNum"] == b1["footNum"], (b1["topNum"], b1["footNum"]))
    ck("after.inner_fit_text", b1["innerNote"] and "2,180 × 2,380" in b1["innerNote"], b1["innerNote"])

    c1 = out["pc_split"]["hint2400"]
    sc = c1["sa"]
    ck("hint2400.state", c1["state"]["w"] == 2400 and c1["state"]["d"] == 2400, c1["state"])
    ck("hint2400.alert_hidden_nobadge", sc["hidden"] is True and sc.get("badge") is None and sc["isSplit"] is False, sc)
    st_h = ((c1["labFit"] or {}).get("badgeCls") or "").replace("lab-badge ", "")
    ck("hint2400.labfit_matches_innerfit", st_h in STATUS_LABEL and c1["innerFitBar"] and c1["innerFitBar"]["text"].endswith(STATUS_LABEL[st_h]),
       (st_h, c1["innerFitBar"] and c1["innerFitBar"]["text"]))

    off = out["pc_split"]["off"]
    ck("off.lab_off", off["labOn"] is False, off["labOn"])
    ck("off.alert_hidden", off["sa"]["hidden"] is True and off["sa"].get("badge") is None, off["sa"])
    ck("off.no_fitbag", off["alertCls"] is None or "has-fit" not in (off["alertCls"] or ""), off["alertCls"])

    on2 = out["pc_split"]["on_again"]
    ck("on_again.alert_hidden_nobadge", on2["sa"]["hidden"] is True and on2["sa"].get("badge") is None, on2["sa"])

    ob = out["pc_split"]["off_bad"]
    sob = ob["sa"]
    ck("off_bad.is_split_no_badge", sob["isSplit"] and not sob["hidden"] and sob.get("badge") is None and bool(sob.get("btn")) and norm(sob["text"]).startswith(norm(SPLIT_TX)), sob["text"])
    ck("off_bad.text_unchanged", norm(sob["text"]).replace(norm(sob["btn"]["text"]) if sob.get("btn") else "", "") == norm(SPLIT_TX), sob["text"])

    # ---- 2) pc_status — 예측 == 클릭 후 실제 (P1·P2) ----
    ps = out["pc_status"]
    for key, status, label, txt in (
        ("d2200", "blocked", "설치 불가", "2,400mm 맞춤 시전자피아노설치 불가"),
        ("d2100", "narrow", "딱 맞음", "2,400mm 맞춤 시전자피아노딱 맞음"),
        ("drum", "blocked", "설치 불가", "2,400mm 맞춤 시전자드럼설치 불가"),
    ):
        bf = ps[key]; bsa = bf["sa"]
        ck(f"{key}.badge_status", bsa.get("badge") and bsa["badge"]["kind"] == "cut" and bsa["badge"]["status"] == status, bsa.get("badge"))
        ck(f"{key}.badge_text", norm(badge_txt(bsa)) == norm(txt), badge_txt(bsa))
        ck(f"{key}.badge_cls", bsa.get("badge") and ("lab-badge " + status) in bsa["badge"]["cls"], bsa.get("badge") and bsa["badge"]["cls"])
        ck(f"{key}.btn_exists", bool(bsa.get("btn")), bsa.get("btn"))
        af = ps[key + "_after"]; afa = af["sa"]
        ck(f"{key}.after_2400_hidden", af["state"]["w"] == 2400 and af["state"]["d"] == 2600 and afa["hidden"] is True and afa.get("badge") is None,
           (af["state"], afa.get("badge")))
        ck(f"{key}.after_matches_prediction", af["labFit"] and af["labFit"]["badgeCls"] == "lab-badge " + status
           and af["innerFitBar"] and af["innerFitBar"]["text"].endswith(label),
           (af["labFit"] and af["labFit"]["badgeCls"], af["innerFitBar"] and af["innerFitBar"]["text"]))
    ck("d2200.size_2200x900", ps["d2200"]["sizeW"] == "2200" and ps["d2200"]["sizeD"] == "900", (ps["d2200"]["sizeW"], ps["d2200"]["sizeD"]))
    ck("d2100.size_2100x900", ps["d2100"]["sizeW"] == "2100" and ps["d2100"]["sizeD"] == "900", (ps["d2100"]["sizeW"], ps["d2100"]["sizeD"]))
    ck("drum.size_2400x1800", ps["drum"]["sizeW"] == "2400" and ps["drum"]["sizeD"] == "1800", (ps["drum"]["sizeW"], ps["drum"]["sizeD"]))

    # ---- 3) regress ----
    rb = out["regress"]["base2100"]
    ck("regress.innerfitbar", rb["innerFitBar"] and not rb["innerFitBar"]["hidden"] and "업라이트 피아노" in rb["innerFitBar"]["text"], rb["innerFitBar"])
    ck("regress.labfit_badge", rb["labFit"] and not rb["labFit"]["hidden"] and rb["labFit"]["hasBadge"] and "외경 2,100 × 2,100" in rb["labFit"]["text"], rb["labFit"] and rb["labFit"]["badgeCls"])
    ck("regress.alert_hidden_nobadge", rb["sa"]["hidden"] is True and rb["sa"].get("badge") is None, rb["sa"])
    ck("regress.share_summary", rb["shareSummary"] and "업라이트 피아노" in rb["shareSummary"] and "2,100×2,100" in rb["shareSummary"], rb["shareSummary"])
    ck("regress.split_note", rb["splitNote"] and "지금 규격에서 10cm 키울 때" in rb["splitNote"], rb["splitNote"])
    rbad = out["regress"]["bad2500"]
    ck("regress.bad2500_split", rbad["sa"]["isSplit"] and rbad["sa"].get("badge") and rbad["sa"]["badge"]["kind"] == "cut" and bool(rbad["sa"].get("btn")), rbad["sa"]["text"])

    # ---- 4·5) 모바일 ----
    for stage, key, vw in (("mo390", "split", 390), ("mo360", "split", 360)):
        s = out[stage][key]
        ssa = s["sa"]
        tag = f"{stage}.{key}"
        ck(f"{tag}.scrollx_0", s["scrollx"] == 0, s["scrollx"])
        ck(f"{tag}.alert_visible", ssa["hidden"] is False and ssa["hasFit"] and ssa["isSplit"], ssa)
        ck(f"{tag}.badge_kind_cut", ssa.get("badge") and ssa["badge"]["kind"] == "cut", ssa.get("badge"))
        ck(f"{tag}.badge_inside_alert", s["badgeInside"] is True, (s["saBox"], ssa.get("badge") and ssa["badge"]["box"]))
        ck(f"{tag}.badge_right_in_viewport", ssa.get("badge") and ssa["badge"]["box"]["right"] <= vw, ssa.get("badge") and ssa["badge"]["box"])
        ck(f"{tag}.no_overlap", s["overlap"] is False, (ssa.get("badge") and ssa["badge"]["box"], ssa.get("btn") and ssa["btn"]["box"]))
        ck(f"{tag}.alert_no_clip", s["saClip"]["sw"] <= s["saClip"]["cw"] + 1, s["saClip"])
        ck(f"{tag}.kids_no_clip", all(k["sw"] <= k["cw"] + 1 for k in s["saKids"]), [k for k in s["saKids"] if k["sw"] > k["cw"] + 1][:2])
        ck(f"{tag}.alert_box_in_viewport", s["saBox"] and s["saBox"]["right"] <= vw and s["saBox"]["x"] >= 0, s["saBox"])
        if ssa.get("btn"):
            ck(f"{tag}.btn_inside_alert", s["btnInside"] is True, ssa["btn"]["box"])
            ck(f"{tag}.btn_touch_44", ssa["btn"]["box"]["h"] >= 44, ssa["btn"]["box"])
        bdg = ssa.get("badge") or {}
        exp = "2,400mm 맞춤 시" + "업라이트 피아노" + STATUS_LABEL.get(bdg.get("status"), "?")
        ck(f"{tag}.badge_text", norm(badge_txt(ssa)) == norm(exp), badge_txt(ssa))
        if key == "split":
            ck(f"{tag}.badge_roomy", bdg.get("status") == "roomy", bdg.get("status"))
    s = out["mo390"]["after_click"]
    ssa = s["sa"]
    tag = "mo390.after_click"
    ck(f"{tag}.state_2400x2600", s["state"]["w"] == 2400 and s["state"]["d"] == 2600, s["state"])
    ck(f"{tag}.scrollx_0", s["scrollx"] == 0, s["scrollx"])
    ck(f"{tag}.alert_hidden_nobadge", ssa["hidden"] is True and ssa.get("badge") is None and ssa["isSplit"] is False, ssa)
    ck(f"{tag}.labfit_roomy", s["labFit"] and s["labFit"]["badgeCls"] == "lab-badge roomy", s["labFit"] and s["labFit"]["badgeCls"])
    ck(f"{tag}.innerfit_roomy", s["innerFitBar"] and s["innerFitBar"]["text"].endswith("여유"), s["innerFitBar"] and s["innerFitBar"]["text"])

    # ---- 콘솔·금지어 ----
    logs = []
    for k in STAGES:
        logs += out.get(k, {}).get("console", [])
    ck("console.clean", len(logs) == 0, logs[:3])
    texts = []
    for k in STAGES:
        texts.append(json.dumps(out.get(k, {}), ensure_ascii=False))
    hits = [w for w in FORBIDDEN if any(w in t for t in texts)]
    ck("copy.forbidden_0", len(hits) == 0, hits)

    fails = [c for c in checks if not c["ok"]]
    out["checks"] = checks
    out["summary"] = {"total": len(checks), "passed": len(checks) - len(fails), "failed": len(fails)}
    save()

    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ("" if c["ok"] else " :: " + c["detail"]))
    print(f"\n{len(checks) - len(fails)}/{len(checks)} PASS · retries {len(out['retries'])}")
    if fails:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
