#!/usr/bin/env python3
"""✨ care-beta — 입금 확인 완료(dep:1) + 옵션 미선택일 때 「마감 · 옵션」 배지 문구 정리 (2026-12-28) 검증.

로컬 저장소를 http 로 띄우고 Supabase RPC(get_customer_care)는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처·계약번호는 가명(고객A · 010-0000-0000 · 20261227-90001A).

  A) 정적 — 수정 파일 = care-beta.html 단독(+ 이 검증 스크립트) · care-allin.js(sms: 2건)·configurator-beta.*·terms.html 무접촉 ·
     copy-guard --strict 0건
  B) BEFORE(origin/main 원본 대조) — dep:1 + 옵션 미선택에서 상단 「계약금 확인 완료」 vs 「마감 · 옵션」 행
     「계약금 입금 후 직접 선택」 불일치 재현
  C) AFTER — dep:1 + 옵션 미선택(문 잠김) : 마감 · 옵션 행 배지 = 「직접 선택 가능」, 화면 어디에도 「계약금 입금 후 직접 선택」 없음
  D) AFTER — dep:0 + 옵션 미선택(문 잠김) : 기존 「계약금 입금 후 직접 선택」 그대로 유지(불변)
  E) AFTER — dep:1 + 옵션 미선택(문 미정) : 문 위치 행 · 접힘 목록 · 도면 안내 모두 「입금 후」 표현 없이 정리
  F) AFTER — dep:0 + 옵션 미선택(문 미정) : 기존 문구 그대로 유지(불변)
  G) AFTER — dep:1 + 옵션 선택 완료(r 결과 링크) : 미선택 배지 0 · 확정 사양 표시 · 「선택 수정하기」로 되돌리면 「직접 선택 가능」
  H) AFTER — dep:1 + SIM_SPEC 메모 주문(옵션 선택 이력 있음) : 미선택 배지 0
  I) 390×844 · 360×800 · 1280×599 레이아웃 — 배지 줄바꿈/넘침 0 · 콘솔 오류 0 · 가로 넘침 0
  J) 스크린샷(#aiSpec · 접힘 목록 전후) + compare 2×2 이미지

사용:
    python3 scripts/verify-care-dep-badge-20261228.py --shots /workspace/shots/care-dep-badge-20261228 --out verify.json
"""
import argparse
import functools
import http.server
import importlib.util
import json
import os
import socketserver
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_DEPBADGE_PORT", "8979"))
CASE = "고객A"
TOKEN = "b" * 32
P4 = "0000"

DEP_PHRASE = "계약금 입금 후 직접 선택"
OPEN_PHRASE = "직접 선택 가능"

# 2026-12-28 고객A 님 예시와 같은 상태(가명·가상 번호) — 슈퍼싱글 1,300×2,000×외고 1,750 · 문 600 · 잠긴 문 위치
CONTRACT_LOCKED = {
    "id": "20261227-90001A", "n": CASE, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": 3227000, "dp": 1600000, "bl": 1627000, "dep": 1, "dd": "2026-12-27",
    "nt": "현장: 서울 ○○구 다락 · 저층(외고 1,750mm)",
    "ds": "front", "da": "left", "hg": "left", "df": 1,
}
CONTRACT_UNLOCKED = dict(CONTRACT_LOCKED, ds="", da="", hg="", df=0)

SIM_SPEC = {
    "model": "ss", "w": 1300, "d": 2000, "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000", "win": "none", "wp": "right", "pr": "none",
    "door": "left", "hg": "left", "fl": "oak",
}
ORDER_BASE = {
    "order_no": "BEO 2026.12.27",
    "name": CASE,
    "phone_masked": "010-****-0000",
    "created_at": "2026-12-27T05:00:00+00:00",
    "status": "reserved",
    "booth_type": "슈퍼싱글",
    "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "테스트시 테스트구", "floor": "3층", "elevator": "없음",
    "desired_date": "",
    "memo": ("[진행] 예약확정\n[설치일] 2027-01-08 오전\n"
             "[금액] 공급가액 2,933,636 · 합계 3,227,000 · 계약금 1,600,000\n"),
    "sim": None,
    "link_3d": "",
    "phone_checked": True,
}
ORDER_SIM = dict(ORDER_BASE, sim=SIM_SPEC,
                 memo=ORDER_BASE["memo"] + "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False))

PASS, FAIL, RESULTS = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:600]})
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:400] if detail != "" else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_route(rec, order):
    """127.0.0.1 만 실제 서빙. Supabase 는 get_customer_care 읽기 1종만 모의 응답(쓰기 0)."""
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            payload = {}
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                pass
            if "/rest/v1/rpc/get_customer_care" in u:
                tok = str(payload.get("p_token") or "")
                p4 = str(payload.get("p_phone4") or "")
                if tok != TOKEN:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": order, "inquiries": []}
                rec["supabase"].append("get_customer_care")
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps(data, ensure_ascii=False))
                return
            rec["supabase"].append("OTHER:" + u.split("/rest/v1/")[-1][:80])
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


SNAP_JS = r"""
() => {
  const q = (id) => document.getElementById(id);
  const de = document.documentElement;
  const vis = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
  };
  const lines = (el) => {
    if (!el) return -1;
    const r = document.createRange(); r.selectNodeContents(el);
    return Array.from(r.getClientRects()).filter(x => x.width > 0 && x.height > 0).length;
  };
  const box = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return { w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right),
             lines: lines(el), ws: cs.whiteSpace, fs: cs.fontSize, fw: cs.fontWeight };
  };
  const rows = Array.from(document.querySelectorAll('#specRows .row')).map((r) => ({
    dt: (r.querySelector('dt') || {}).textContent || '',
    dd: (r.querySelector('dd') || {}).textContent || '',
    tbd: !!r.querySelector('.ai-tbd')
  }));
  const optTbd = q('aiOptTbd'), doorEl = q('aiDoorPos'), doorTbd = q('aiDoorTbd');
  return {
    loaded: de.getAttribute('data-care-loaded'),
    payBadge: q('aiPayBadge') ? q('aiPayBadge').textContent : null,
    payBadgeCls: q('aiPayBadge') ? q('aiPayBadge').className : null,
    optRowHidden: q('aiOptRow') ? q('aiOptRow').hidden : null,
    optRowVis: vis(q('aiOptRow')),
    optTbd: optTbd ? optTbd.textContent : null,
    optTbdBox: box(optTbd),
    optSub: q('aiOptSubTbd') ? q('aiOptSubTbd').textContent : null,
    doorPosText: doorEl ? doorEl.textContent : null,
    doorTbd: doorTbd ? doorTbd.textContent : null,
    doorTbdBox: box(doorTbd),
    doorHint: doorEl && doorEl.querySelector('.ai-doorhint') ? doorEl.querySelector('.ai-doorhint').textContent : null,
    specSheetHidden: q('specSheet') ? q('specSheet').hidden : null,
    specRows: rows,
    planNote: q('planNote') ? q('planNote').textContent : null,
    optLockHidden: q('aiOptLock') ? q('aiOptLock').hidden : null,
    optMountHidden: q('aiOptMount') ? q('aiOptMount').hidden : null,
    optTitle: q('aiOptTitle') ? q('aiOptTitle').textContent : null,
    specText: q('aiSpec') ? q('aiSpec').innerText : '',
    sheetText: q('specSheet') ? q('specSheet').innerText : '',
    bodyText: document.body.innerText,
    ov: de.scrollWidth - de.clientWidth,
    pvHidden: q('pvBadge') ? q('pvBadge').hidden : null,
  };
}
"""


def new_page(browser, vw, vh, order):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(ALLIN.INIT_JS)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_route(rec, order))
    return ctx, page, rec


def goto_care(pg, url, timeout=12):
    pg.goto(url, wait_until="load")
    ok = ALLIN.wait_until(
        lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), timeout)
    time.sleep(1.6)   # data-rv 리빌(최대 360ms) + 카운트업(550ms) 완료 대기
    return ok[0]


def open_spec_sheet(pg):
    st = pg.evaluate("document.getElementById('specSheet') ? document.getElementById('specSheet').hidden : null")
    if st is True:
        pg.click("#btnSpec")
        time.sleep(0.35)


def shot_element(pg, sel, path):
    """요소 단독 캡처 — 하단 고정 액션 바(aibar)는 캡처 동안만 가려 가림 없이 보여 준다."""
    pg.evaluate("() => { const b = document.getElementById('aiBar'); if (b) b.style.visibility = 'hidden'; }")
    time.sleep(0.05)
    pg.locator(sel).screenshot(path=path)
    pg.evaluate("() => { const b = document.getElementById('aiBar'); if (b) b.style.visibility = ''; }")
    time.sleep(0.05)


def count_visible_phrase(snap, phrase):
    return (snap["bodyText"] or "").count(phrase)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/shots/care-dep-badge-20261228")
    ap.add_argument("--out", default="")
    ap.add_argument("--pr", default="PR")
    args = ap.parse_args()
    shots = args.shots
    os.makedirs(shots, exist_ok=True)

    # ---------- A) 정적 ----------
    html = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    changed = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True).stdout.split()
    check("A1 수정 파일 = care-beta.html 단독(+ 검증 스크립트) — 다른 제품 파일 무접촉",
          set(changed) <= {"care-beta.html", "scripts/verify-care-dep-badge-20261228.py"} and "care-beta.html" in changed, changed)
    check("A2 상수 — OPT_TBD_DEP=「계약금 입금 후 직접 선택」 · OPT_TBD_OPEN=「직접 선택 가능」",
          'var OPT_TBD_DEP = "계약금 입금 후 직접 선택";' in html and 'var OPT_TBD_OPEN = "직접 선택 가능";' in html)
    check("A3 dep:1 전용 분기 — specTbd(…, paid) · #aiOptTbd paid 분기 · 도면 안내(planNote) paid 분기",
          'function specTbd(dt, sub, paid)' in html
          and '$("aiOptTbd").textContent = paid ? OPT_TBD_OPEN : OPT_TBD_DEP;' in html
          and '(paid ? "마감·옵션은 아래 제작 옵션에서 고르시면 도면·견적서에 반영됩니다."' in html)
    check("A4 문 위치 히어로 행 — dep:1 이면 「직접 선택 가능」 + 「계약금 입금 확인 후」 없는 안내",
          '(paid ? OPT_TBD_OPEN : OPT_TBD_DEP)' in html
          and "'아래 3D 스튜디오에서 문 위치와 열림 방향을 고르실 수 있습니다. 고르신 내용은 도면·견적서·3D에 바로 반영됩니다.'" in html)
    # 무접촉 파일 해시 비교
    def blob(rev_path):
        return subprocess.run(["git", "-C", ROOT, "show", rev_path], capture_output=True, text=True).stdout
    for f in ["assets/care-allin.js", "configurator-beta.html", "configurator-beta.js", "terms.html", "assets/care-allin.css", "assets/option-select.js"]:
        cur = open(os.path.join(ROOT, f), encoding="utf-8").read() if os.path.exists(os.path.join(ROOT, f)) else ""
        check(f"A5 무접촉 {f} — origin/main 과 100% 동일", cur == blob("origin/main:" + f))
    cg = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--strict"],
                        capture_output=True, text=True, cwd=ROOT)
    check("A6 copy-guard --strict — 검출 0건 (exit 0)", cg.returncode == 0, (cg.stdout or "").strip()[-200:])

    ORIG_HTML = blob("origin/main:care-beta.html")

    handler = functools.partial(Quiet, directory=ROOT)
    httpd = Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader",
                                           "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])

        # ---- 계약 코드 준비 (?c= · ?r=) ----
        ctx0, pg0, rec0 = new_page(browser, 390, 844, ORDER_BASE)
        pg0.goto(base + "care-beta.html", wait_until="load")
        ALLIN.wait_until(lambda: pg0.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
        code_paid_locked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_LOCKED)
        code_unpaid_locked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", dict(CONTRACT_LOCKED, dep=0, dd="", dp=0, bl=0))
        code_paid_unlocked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_UNLOCKED)
        code_unpaid_unlocked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", dict(CONTRACT_UNLOCKED, dep=0, dd="", dp=0, bl=0))
        code_result_paid = pg0.evaluate("(c) => { const s = window.BEOOption.defaultSel(c); return window.BEOOption.encodeResult(c, s); }", CONTRACT_LOCKED)
        ctx0.close()

        def link(code):
            return base + "care-beta.html?token=" + TOKEN + "&p4=" + P4 + "&c=" + code

        def run_scenario(browser, url, order, viewport=(390, 844), html_override=None, shot_prefix=None, open_sheet=False):
            ctx, pg, rec = new_page(browser, *viewport, order)
            if html_override is not None:
                pg.route("**/care-beta.html*", lambda route, req: route.fulfill(
                    status=200, content_type="text/html; charset=utf-8", body=html_override))
            ok = goto_care(pg, url)
            snap_closed = pg.evaluate(SNAP_JS)
            if shot_prefix:
                shot_element(pg, "#aiSpec", os.path.join(shots, shot_prefix + "-spec.png"))
                pg.screenshot(path=os.path.join(shots, shot_prefix + "-viewport.png"))
            if open_sheet:
                open_spec_sheet(pg)
                if shot_prefix:
                    shot_element(pg, "#specSheet", os.path.join(shots, shot_prefix + "-specsheet.png"))
            snap_open = pg.evaluate(SNAP_JS)
            return ctx, pg, rec, ok, snap_closed, snap_open

        # ---------- B) BEFORE — 불일치 재현 ----------
        ctxB, pgB, recB, okB, clB, opB = run_scenario(
            browser, link(code_paid_locked), ORDER_BASE, html_override=ORIG_HTML,
            shot_prefix="before-390-paid-locked", open_sheet=True)
        check("B1 BEFORE(origin/main) dep:1 + 옵션 미선택 — 상단 「계약금 확인 완료」 인데 마감 · 옵션 배지는 「계약금 입금 후 직접 선택」(불일치 재현)",
              okB and clB["payBadge"] == "계약금 확인 완료" and clB["optRowVis"] and clB["optTbd"] == DEP_PHRASE
              and count_visible_phrase(clB, DEP_PHRASE) >= 1,
              {"badge": clB["payBadge"], "optTbd": clB["optTbd"], "hits": count_visible_phrase(clB, DEP_PHRASE)})
        check("B2 BEFORE — 접힘 목록(마감 · 옵션 · 문 위치)도 같은 옛 문구",
              any(r["tbd"] and DEP_PHRASE in r["dd"] for r in opB["specRows"]),
              [r["dt"] + ": " + r["dd"] for r in opB["specRows"] if r["tbd"]])
        ctxB.close()

        # ---------- C) AFTER — dep:1 + 옵션 미선택(문 잠김) ----------
        ctxC, pgC, recC, okC, clC, opC = run_scenario(
            browser, link(code_paid_locked), ORDER_BASE, shot_prefix="after-390-paid-locked", open_sheet=True)
        check("C1 dep:1 + 옵션 미선택 — 상단 「계약금 확인 완료」 · 마감 · 옵션 행 visible · 배지 「직접 선택 가능」",
              okC and clC["payBadge"] == "계약금 확인 완료" and clC["optRowVis"] and not clC["optRowHidden"]
              and clC["optTbd"] == OPEN_PHRASE,
              {"badge": clC["payBadge"], "optTbd": clC["optTbd"], "hidden": clC["optRowHidden"]})
        check("C2 dep:1 + 옵션 미선택 — 화면(본문·접힘 목록) 어디에도 「계약금 입금 후 직접 선택」 0건",
              count_visible_phrase(clC, DEP_PHRASE) == 0 and count_visible_phrase(opC, DEP_PHRASE) == 0,
              {"body": count_visible_phrase(clC, DEP_PHRASE), "sheetOpen": count_visible_phrase(opC, DEP_PHRASE)})
        check("C3 dep:1 — 접힘 목록(확정 사양 보기)도 「직접 선택 가능」 · 문 위치는 잠긴 확정 사양 · 「계약금 입금 후」 표현 0건",
              any(r["tbd"] and r["dt"] == "마감 · 옵션" and OPEN_PHRASE in r["dd"] for r in opC["specRows"])
              and any(r["dt"] == "문 위치" and "확정" not in r["dd"] and "정면" in r["dd"] for r in opC["specRows"])
              and "계약금 입금 후" not in (opC["sheetText"] or ""),
              [r["dt"] + ": " + r["dd"][:60] for r in opC["specRows"]])
        check("C4 dep:1 — 도면 안내도 「아래 제작 옵션에서 고르시면」 · 「계약금 입금 후」 0건",
              "아래 제작 옵션에서 고르시면" in (clC["planNote"] or "") and "계약금 입금 후" not in (clC["planNote"] or ""),
              clC["planNote"])
        check("C5 dep:1 — 옵션 고르기 섹션 열림(aiOptMount 표시 · aiOptLock 숨김) · 제목 「제작 옵션 고르기」",
              clC["optMountHidden"] is False and clC["optLockHidden"] is True and clC["optTitle"] == "제작 옵션 고르기",
              {"mount": clC["optMountHidden"], "lock": clC["optLockHidden"], "title": clC["optTitle"]})
        check("C6 배지 레이아웃 — 1줄(nowrap) · 카드 오른쪽 경계 안 · 가로 넘침 0 · 콘솔/페이지 오류 0",
              clC["optTbdBox"] and clC["optTbdBox"]["lines"] == 1 and clC["optTbdBox"]["ws"] == "nowrap"
              and clC["optTbdBox"]["right"] <= 390 and clC["ov"] == 0
              and not recC["console"] and not recC["pageerror"],
              {"box": clC["optTbdBox"], "ov": clC["ov"], "con": recC["console"][:2], "err": recC["pageerror"][:2]})
        check("C7 DB 쓰기 0 — Supabase 호출은 get_customer_care 읽기뿐",
              all(x == "get_customer_care" for x in recC["supabase"]) and len(recC["supabase"]) >= 1, recC["supabase"])
        check("C8 미리보기 배지 없음 · 예시 화면 아님(실제 토큰 경로) · 사설 링크 아님",
              clC["pvHidden"] is True and "예시 화면" not in (clC["bodyText"] or ""), {"pvHidden": clC["pvHidden"]})
        ctxC.close()

        # ---------- D) AFTER — dep:0 + 옵션 미선택(문 잠김) : 불변 ----------
        ctxD, pgD, recD, okD, clD, opD = run_scenario(
            browser, link(code_unpaid_locked), ORDER_BASE, shot_prefix="after-390-unpaid-locked", open_sheet=True)
        ctxDb, pgDb, recDb, okDb, clDb, opDb = run_scenario(
            browser, link(code_unpaid_locked), ORDER_BASE, html_override=ORIG_HTML, open_sheet=True)
        check("D1 dep:0 + 옵션 미선택 — 상단 「입금 확인 전」 · 배지 「계약금 입금 후 직접 선택」 유지",
              okD and clD["payBadge"] == "입금 확인 전" and clD["optRowVis"] and clD["optTbd"] == DEP_PHRASE
              and any(r["tbd"] and DEP_PHRASE in r["dd"] for r in opD["specRows"]),
              {"badge": clD["payBadge"], "optTbd": clD["optTbd"]})
        check("D2 dep:0 — BEFORE(origin/main)와 문구 100% 동일(회귀 0) · 옵션 잠금 안내 표시",
              clD["optTbd"] == clDb["optTbd"] and opD["specRows"] == opDb["specRows"]
              and clD["planNote"] == clDb["planNote"] and clD["doorPosText"] == clDb["doorPosText"]
              and clD["optLockHidden"] is False and clD["optMountHidden"] is True,
              {"optTbd": [clDb["optTbd"], clD["optTbd"]], "planSame": clD["planNote"] == clDb["planNote"]})
        check("D3 dep:0 — 「직접 선택 가능」 0건 · 「계약금 입금 후」 안내 유지",
              count_visible_phrase(clD, OPEN_PHRASE) == 0 and OPEN_PHRASE not in (opD["sheetText"] or "")
              and "계약금 입금 후 선택하시면" in (clD["planNote"] or ""),
              clD["planNote"])
        ctxD.close(); ctxDb.close()

        # ---------- E) AFTER — dep:1 + 옵션 미선택(문 미정) ----------
        ctxE, pgE, recE, okE, clE, opE = run_scenario(
            browser, link(code_paid_unlocked), ORDER_BASE, shot_prefix="after-390-paid-unlocked", open_sheet=True)
        check("E1 dep:1 + 문 미정 + 옵션 미선택 — 히어로 문 위치 행 배지 「직접 선택 가능」 · 안내 「아래 3D 스튜디오에서 …」",
              okE and clE["doorTbd"] == OPEN_PHRASE and "계약금 입금 확인 후" not in (clE["doorHint"] or "")
              and "아래 3D 스튜디오에서 문 위치와 열림 방향을 고르실 수 있습니다" in (clE["doorHint"] or ""),
              {"doorTbd": clE["doorTbd"], "hint": clE["doorHint"]})
        check("E2 dep:1 + 문 미정 — 접힘 목록 문 위치 · 마감 · 옵션 모두 「직접 선택 가능」 · 「계약금 입금 후」 0건",
              sum(1 for r in opE["specRows"] if r["tbd"] and OPEN_PHRASE in r["dd"]) == 2
              and count_visible_phrase(opE, DEP_PHRASE) == 0 and count_visible_phrase(opE, "계약금 입금 후") == 0,
              [r["dt"] + ": " + r["dd"][:50] for r in opE["specRows"] if r["tbd"]])
        check("E3 dep:1 + 문 미정 — 도면 안내 「아래 제작 옵션에서 고르시면」 · 가로 넘침 0 · 오류 0",
              "아래 제작 옵션에서 고르시면" in (clE["planNote"] or "") and clE["ov"] == 0
              and not recE["console"] and not recE["pageerror"],
              {"planNote": clE["planNote"], "ov": clE["ov"], "err": recE["pageerror"][:2]})
        ctxE.close()

        # ---------- F) AFTER — dep:0 + 옵션 미선택(문 미정) : 불변 ----------
        ctxF, pgF, recF, okF, clF, opF = run_scenario(
            browser, link(code_unpaid_unlocked), ORDER_BASE, open_sheet=True)
        ctxFb, pgFb, recFb, okFb, clFb, opFb = run_scenario(
            browser, link(code_unpaid_unlocked), ORDER_BASE, html_override=ORIG_HTML, open_sheet=True)
        check("F1 dep:0 + 문 미정 — 히어로 문 위치 행 · 접힘 목록 · 도면 안내 모두 BEFORE(origin/main)와 100% 동일",
              clF["doorTbd"] == DEP_PHRASE == clFb["doorTbd"] and clF["doorHint"] == clFb["doorHint"]
              and opF["specRows"] == opFb["specRows"] and clF["planNote"] == clFb["planNote"]
              and clF["planNote"].find("계약금 입금 후 선택하시면") >= 0,
              {"doorTbd": clF["doorTbd"], "hint": clF["doorHint"]})
        check("F2 dep:0 + 문 미정 — 「직접 선택 가능」 0건 · 접힘 목록 2행 「계약금 입금 후 직접 선택」 유지",
              count_visible_phrase(clF, OPEN_PHRASE) == 0 and sum(1 for r in opF["specRows"] if r["tbd"] and DEP_PHRASE in r["dd"]) == 2,
              [r["dt"] + ": " + r["dd"][:40] for r in opF["specRows"] if r["tbd"]])
        ctxF.close(); ctxFb.close()

        # ---------- G) AFTER — dep:1 + 옵션 선택 완료(r 결과 링크) ----------
        ctxG, pgG, recG, okG, clG, opG = run_scenario(
            browser, base + "care-beta.html?token=" + TOKEN + "&p4=" + P4 + "&r=" + code_result_paid, ORDER_BASE,
            shot_prefix="after-390-paid-result", open_sheet=True)
        check("G1 dep:1 + 선택 완료(r) — 미선택 배지 0(aiOptRow 숨김) · 확정 사양 행 표시",
              okG and clG["optRowHidden"] is True and count_visible_phrase(clG, DEP_PHRASE) == 0
              and OPEN_PHRASE not in (opG["sheetText"] or "")
              and any(r["dt"] == "마감" for r in opG["specRows"]) and clG["optTitle"] == "제작 요청 완료",
              {"optRowHidden": clG["optRowHidden"], "title": clG["optTitle"], "rows": [r["dt"] for r in opG["specRows"]]})
        # 「선택 수정하기」로 되돌리기 → paid + 미선택 상태가 되어 「직접 선택 가능」으로 바뀐다
        btn = pgG.query_selector('[data-act="editAgain"]')
        clicked = False
        if btn:
            btn.click()
            time.sleep(0.8)
            clicked = True
        sG2 = pgG.evaluate(SNAP_JS)
        open_spec_sheet(pgG)
        sG3 = pgG.evaluate(SNAP_JS)
        check("G2 선택 수정하기 → 옵션 미선택 상태 전환 시 배지가 「직접 선택 가능」으로 즉시 갱신(동적 경로)",
              clicked and sG2["optRowVis"] is True and sG2["optTbd"] == OPEN_PHRASE,
              {"clicked": clicked, "optRowVis": sG2["optRowVis"], "optTbd": sG2["optTbd"]})
        check("G3 선택 수정하기 후 접힘 목록 — 「직접 선택 가능」 · 「계약금 입금 후 직접 선택」 0건 · 도면 안내 갱신",
              clicked and sG2["optTbd"] == OPEN_PHRASE and OPEN_PHRASE in (sG3["sheetText"] or "")
              and DEP_PHRASE not in (sG3["sheetText"] or "") and "아래 제작 옵션에서 고르시면" in (sG2["planNote"] or ""),
              {"optTbd": sG2["optTbd"], "planNote": sG2["planNote"]})
        if clicked:
            pgG.evaluate("window.scrollTo(0,0)")
            time.sleep(0.3)
            shot_element(pgG, "#aiSpec", os.path.join(shots, "after-390-paid-editagain-spec.png"))
        ctxG.close()

        # ---------- H) AFTER — dep:1 + SIM_SPEC 메모 주문(옵션 선택 이력) ----------
        ctxH, pgH, recH, okH, clH, opH = run_scenario(
            browser, link(code_paid_locked), ORDER_SIM, open_sheet=True)
        check("H1 dep:1 + SIM_SPEC 메모(선택 이력) — 미선택 배지 0 · aiOptRow 숨김 · 마감 행 확정 표시",
              okH and clH["optRowHidden"] is True and count_visible_phrase(clH, DEP_PHRASE) == 0
              and OPEN_PHRASE not in (opH["sheetText"] or "")
              and any(r["dt"] == "마감" for r in opH["specRows"]),
              {"optRowHidden": clH["optRowHidden"], "rows": [r["dt"] for r in opH["specRows"]]})
        ctxH.close()

        # ---------- I) 뷰포트별 레이아웃 ----------
        for vw, vh in [(360, 800), (1280, 599)]:
            ctxI, pgI, recI, okI, clI, opI = run_scenario(
                browser, link(code_paid_locked), ORDER_BASE, viewport=(vw, vh),
                shot_prefix=f"after-{vw}-paid-locked", open_sheet=True)
            check(f"I1[{vw}x{vh}] dep:1 배지 「직접 선택 가능」 · 1줄 유지 · 가로 넘침 0 · 오류 0",
                  okI and clI["optTbd"] == OPEN_PHRASE and clI["optTbdBox"]["lines"] == 1
                  and clI["optTbdBox"]["right"] <= vw and clI["ov"] == 0
                  and not recI["console"] and not recI["pageerror"],
                  {"box": clI["optTbdBox"], "ov": clI["ov"], "err": recI["pageerror"][:2]})
            ctxI.close()

        # ---------- J) compare 2×2 이미지 (BEFORE|AFTER × dep:1 / dep:0) ----------
        ctxJ1, pgJ1, recJ1, okJ1, clJ1, opJ1 = run_scenario(
            browser, link(code_unpaid_locked), ORDER_BASE, html_override=ORIG_HTML, shot_prefix="before-390-unpaid-locked")
        ctxJ1.close()
        try:
            from PIL import Image, ImageDraw, ImageFont
            font_path = "/workspace/.fonts/NotoSansKR-var.ttf"
            if not os.path.exists(font_path):
                font_path = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
            f_big = ImageFont.truetype(font_path, 21)
            f_sm = ImageFont.truetype(font_path, 16)
            panels = [
                ("before-390-paid-locked", "BEFORE · origin/main 00e28c7 — dep:1 (계약금 확인 완료) · 옵션 미선택"),
                ("after-390-paid-locked", f"AFTER · {args.pr} — dep:1 · 옵션 미선택 → 「{OPEN_PHRASE}」"),
                ("before-390-unpaid-locked", "BEFORE · origin/main 00e28c7 — dep:0 (입금 확인 전) · 옵션 미선택"),
                ("after-390-unpaid-locked", f"AFTER · {args.pr} — dep:0 · 기존 「{DEP_PHRASE}」 유지(불변)"),
            ]
            imgs = []
            for pref, label in panels:
                pth = os.path.join(shots, pref + "-spec.png")
                im = Image.open(pth).convert("RGB")
                imgs.append((im, label))
            # 왼쪽 열 BEFORE, 오른쪽 열 AFTER — 각 패널 위에 라벨
            cell_w = max(im.width for im, _ in imgs) + 24
            pad = 16
            labels_h = 34
            col_h = [max(imgs[0][0].height, imgs[1][0].height) + labels_h + pad,
                     max(imgs[2][0].height, imgs[3][0].height) + labels_h + pad]
            W = cell_w * 2 + pad * 3 + 24
            H = sum(col_h) + pad * 3 + 8
            canvas = Image.new("RGB", (W, H), (244, 241, 234))
            dr = ImageDraw.Draw(canvas)
            y = pad
            for r in range(2):
                for c in range(2):
                    im, label = imgs[r * 2 + c]
                    x = pad * 2 + c * (cell_w + pad)
                    dr.text((x + 4, y + 4), label, fill=(30, 30, 30), font=f_sm)
                    canvas.paste(im, (x, y + labels_h))
                y += col_h[r] + pad
            outp = os.path.join(shots, "compare-care-dep-badge-390.png")
            canvas.save(outp)
            check("J1 compare 2×2 이미지 생성", os.path.exists(outp) and os.path.getsize(outp) > 20000,
                  {"path": outp, "size": [W, H]})
        except Exception as e:  # noqa: BLE001
            check("J1 compare 2×2 이미지 생성", False, repr(e))

        browser.close()
    httpd.shutdown()

    print("\n=== %d PASS / %d FAIL ===" % (len(PASS), len(FAIL)))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"pass": len(PASS), "fail": len(FAIL), "results": RESULTS}, fh, ensure_ascii=False, indent=1)
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
