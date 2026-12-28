#!/usr/bin/env python3
"""📱 care-beta — 확정 사양 단계별 분리 (2026-12-28 대표님 지시) 검증.

올인원(?c= · ?r=) 고객이 옵션을 아직 고르기 전에는 첫 화면에 「확정 사양」·「CONFIRMED SPECIFICATION」·
「확정 사양 보기」가 뜨지 않고 「계약 기본 사양」으로 보이며, 옵션 선택·제작 요청을 마친 뒤(또는 시공 완료·구형 링크)에만
「확정 사양」 + 「확정 사양 보기」가 노출되는지 확인한다.

로컬 저장소를 http 로 띄우고 Supabase RPC(get_customer_care)는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처·계약번호는 가명(고객A · 010-0000-0000 · 20261227-90001A).

  A) 정적 — 수정 파일 = care-beta.html + 이 검증 스크립트 · care-allin.js 무접촉 · SPEC_STAGE 상수 ·
     copy-guard --group all --strict 0건 · check-assets-integrity PASS
  B) BEFORE(origin/main 원본 대조) — 옵션 선택 전 올인원 첫 화면에 「CONFIRMED SPECIFICATION」 + 「확정 사양 보기」 노출 재현
  C) 상태 1 — 올인원 입금 전 · 옵션 선택 전(dep:0 · 문 미정) : eyebrow 「CONTRACT SUMMARY · 계약 기본 사양」 ·
     aria-label 「계약 기본 사양과 금액」 · heroSub 「계약 기본 사양…」 · #btnSpec/#specSheet 숨김 · #link3d 숨김 ·
     첫 화면에 「확정 사양」·「CONFIRMED SPECIFICATION」·「확정 사양 보기」 0건
  D) 상태 1b — 올인원 입금 확인 완료 · 옵션 선택 대기(dep:1) : 같은 「계약 기본 사양」 단계 유지 + 옵션 편집은 가능
  E) 상태 1c — 문 위치 계약 잠금(df:1) + 옵션 선택 전 : 문 잠금 배지 「계약 사양」 (「확정 사양」 0건)
  F) 상태 2 — 제작 요청 완료(?r= 결과 링크) : 「CONFIRMED SPECIFICATION · 확정 사양」 · heroSub 「확정 사양…」 ·
     「확정 사양 보기」 표시 · 접힘 목록 열림 · 문 잠금 배지 「확정 사양」
  G) 상태 2b — 「이대로 제작 요청!」 → 최종 확인 → 결과 링크 복사(요청 완료) 직후 새로고침 없이 「확정 사양」으로 전환 ·
     옵션을 다시 바꾸면 「계약 기본 사양」으로 복귀 · 재요청 후 새로고침 → 결과 모드 · 「확정 사양」 유지
  H) 시공 완료(done) 올인원 링크 : 옵션 미선택이어도 「확정 사양」 + 「확정 사양 보기」 유지
  I) 상태 3 — 구형(레거시 ?token=, ?c= 없음) 링크 : 지금처럼 「CONFIRMED SPECIFICATION」 · 「확정 사양 보기」 · 「확정 사양 3D로 보기」 유지
  J) 미리보기(?c= · 토큰 없음) : 「계약 기본 사양」 단계
  N) 계약 포함 옵션(i)이 있어 옵션이 이미 확정된 고객(ALLIN.chosen)은 「확정 사양」 단계
  K) 390×844 · 360×800 · 1280×800 — eyebrow 한 줄·넘침 0 · heroSub 줄바꿈 정상 · 가로 넘침 0 · 콘솔/페이지 오류 0 · 스크린샷 3상태

사용:
    python3 scripts/verify-care-spec-stage-label-20261228.py --shots /workspace/shots/care-spec-stage-label-20261228 --out verify.json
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

PORT = int(os.environ.get("BEO_CARE_STAGE_PORT", "8981"))
CASE = "고객A"
TOKEN = "s" * 32
P4 = "0000"

EYE_BASE = "CONTRACT SUMMARY · 계약 기본 사양"
EYE_CONF = "CONFIRMED SPECIFICATION · 확정 사양"
ARIA_BASE = "계약 기본 사양과 금액"
ARIA_CONF = "확정 사양과 금액"
SUB_BASE = "계약 기본 사양과 제작 옵션, 진행 상황을 한 페이지에서 확인하실 수 있습니다."
SUB_CONF = "확정 사양과 제작 옵션, 진행 상황을 한 페이지에서 확인하실 수 있습니다."
SUB_LEGACY = "확정 사양과 설치 일정입니다."

# 가명 계약 — 슈퍼싱글 1,300×2,000×외고 1,750 · 문 600
CONTRACT_LOCKED = {
    "id": "20261227-90001A", "n": CASE, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": 3227000, "dp": 1600000, "bl": 1627000, "dep": 1, "dd": "2026-12-27",
    "nt": "현장: 서울 ○○구 다락 · 저층(외고 1,750mm)",
    "ds": "front", "da": "left", "hg": "left", "df": 1,
}
CONTRACT_UNLOCKED = dict(CONTRACT_LOCKED, ds="", da="", hg="", df=0)
CONTRACT_UNPAID = dict(CONTRACT_UNLOCKED, dep=0, dd="", dp=0, bl=0)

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
ORDER_LEGACY = dict(ORDER_BASE, sim=SIM_SPEC,
                    status="reserved",
                    memo=("[진행] 예약확정\n[설치일] 2027-01-08 오전\n"
                          "[금액] 공급가액 2,933,636 · 합계 3,227,000 · 계약금 1,600,000\n"
                          "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False)))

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
    return { w: Math.round(r.width), h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right),
             lines: lines(el), ws: cs.whiteSpace, fs: cs.fontSize, fw: cs.fontWeight,
             clip: el.scrollWidth - el.clientWidth };
  };
  const eye = q('aiSpecEye') || document.querySelector('#aiSpec .spec-eyebrow'), hero = q('heroSub'), spec = q('aiSpec'), top = document.querySelector('.ai-spec-top');
  const topR = top ? top.getBoundingClientRect() : null;
  const rows = Array.from(document.querySelectorAll('#specRows .row')).map((r) => ({
    dt: (r.querySelector('dt') || {}).textContent || '',
    dd: (r.querySelector('dd') || {}).textContent || '',
    tbd: !!r.querySelector('.ai-tbd')
  }));
  const tlOpt = document.querySelector('.ai-tl-list li[data-tl="opt"] span');
  return {
    loaded: de.getAttribute('data-care-loaded'),
    stage: de.getAttribute('data-spec-stage'),
    eyebrow: eye ? eye.textContent : null,
    eyebrowBox: box(eye),
    eyebrowInTop: !!(eye && topR && eye.getBoundingClientRect().right <= topR.right + 1),
    aria: spec ? spec.getAttribute('aria-label') : null,
    heroSub: q('heroSub') ? q('heroSub').textContent : null,
    heroSubBox: box(hero),
    heroName: q('heroName') ? q('heroName').textContent : null,
    btnSpecExists: !!q('btnSpec'),
    btnSpecHidden: q('btnSpec') ? q('btnSpec').hidden : null,
    btnSpecVis: vis(q('btnSpec')),
    btnSpecTx: q('btnSpecTx') ? q('btnSpecTx').textContent : null,
    btnSpecExpanded: q('btnSpec') ? q('btnSpec').getAttribute('aria-expanded') : null,
    specSheetHidden: q('specSheet') ? q('specSheet').hidden : null,
    specSheetVis: vis(q('specSheet')),
    link3dHidden: q('link3d') ? q('link3d').hidden : null,
    link3dVis: vis(q('link3d')),
    link3dTx: q('link3d') ? q('link3d').innerText.replace(/\s+/g, ' ').trim() : null,
    cta3dNoteHidden: q('cta3dNote') ? q('cta3dNote').hidden : null,
    lockBadge: q('aiDoorLock') ? q('aiDoorLock').textContent.replace(/\s+/g, ' ').trim() : null,
    doorOpen: q('aiDoorOpen') ? q('aiDoorOpen').textContent.trim() : null,
    doorPos: q('aiDoorPos') ? q('aiDoorPos').innerText.replace(/\s+/g, ' ').trim() : null,
    tlOpt: tlOpt ? tlOpt.textContent : null,
    optTitle: q('aiOptTitle') ? q('aiOptTitle').textContent : null,
    optSecHidden: q('aiOptSec') ? q('aiOptSec').hidden : null,
    optLockHidden: q('aiOptLock') ? q('aiOptLock').hidden : null,
    optMountHidden: q('aiOptMount') ? q('aiOptMount').hidden : null,
    specRows: rows,
    specText: q('specSheet') ? q('specSheet').innerText : '',
    aiSpecText: spec ? spec.innerText.replace(/\n+/g, ' ') : '',
    heroText: q('heroSub') ? q('heroSub').innerText.replace(/\n+/g, ' ') : '',
    payBadge: q('aiPayBadge') ? q('aiPayBadge').textContent : null,
    stateLine: q('stateLine') ? q('stateLine').textContent : null,
    heroPill: q('heroStatePill') ? q('heroStatePill').textContent : null,
    bodyText: document.body.innerText,
    ov: de.scrollWidth - de.clientWidth,
    pvHidden: q('pvBadge') ? q('pvBadge').hidden : null,
  };
}
"""

FIRST_SCREEN_JS = r"""
() => {
  /* 첫 화면 = 표지(hero-cover) + 스펙 시트(#aiSpec) — 화면에 실제로 보이는 텍스트만 */
  const parts = [];
  const cover = document.querySelector('.hero-cover');
  const spec = document.getElementById('aiSpec');
  const st = document.getElementById('stateBox');
  [cover, spec, st].forEach((el) => { if (el && el.offsetParent !== null) parts.push(el.innerText); });
  return parts.join('\n').replace(/\n+/g, ' ');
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
    time.sleep(1.4)   # 모션·카운트업(550ms) 완료 대기
    return ok[0]


def shot_page(pg, path):
    pg.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.1)
    pg.screenshot(path=path)


def shot_el(pg, sel, path):
    pg.evaluate("() => { const b = document.getElementById('aiBar'); if (b) b.style.visibility = 'hidden'; }")
    time.sleep(0.05)
    pg.locator(sel).screenshot(path=path)
    pg.evaluate("() => { const b = document.getElementById('aiBar'); if (b) b.style.visibility = ''; }")
    time.sleep(0.05)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/shots/care-spec-stage-label-20261228")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    shots = args.shots
    os.makedirs(shots, exist_ok=True)

    # ---------- A) 정적 ----------
    html = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    changed = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"],
                             capture_output=True, text=True).stdout.split()
    untracked_new = "scripts/verify-care-spec-stage-label-20261228.py"
    check("A1 수정 파일 = care-beta.html + 이 검증 스크립트만 — 다른 제품 파일 무접촉",
          "care-beta.html" in changed and set(changed) <= {"care-beta.html", untracked_new}, changed)
    check("A2 SPEC_STAGE 상수 — 「CONTRACT SUMMARY · 계약 기본 사양」 · 「CONFIRMED SPECIFICATION · 확정 사양」",
          'var SPEC_STAGE = {' in html
          and 'eyebrow: "CONTRACT SUMMARY · 계약 기본 사양"' in html
          and 'eyebrow: "CONFIRMED SPECIFICATION · 확정 사양"' in html
          and 'aria: "계약 기본 사양과 금액"' in html and 'aria: "확정 사양과 금액"' in html)
    check("A3 #aiSpec eyebrow id=aiSpecEye · applySpecStage 가 eyebrow·aria-label·heroSub·#btnSpec·#specSheet 전환",
          '<span class="spec-eyebrow" id="aiSpecEye">CONFIRMED SPECIFICATION</span>' in html
          and 'function applySpecStage(confirmed){' in html
          and 'btn.hidden = !confirmed;' in html
          and 'if (!confirmed && sheet) sheet.hidden = true;' in html
          and 'setAttribute("aria-label", st.aria)' in html)
    check("A4 단계 판정 — ALLIN.chosen(옵션 확정·?r=·done 저장) 또는 시공 완료(done) → paintStage",
          'function paintStage(){ applySpecStage(!!ALLIN.chosen || stKey === "done"); }' in html
          and 'paintStage();\n              allInHead(mode);' in html
          and 'onRequested: function(){\n              ALLIN.chosen = true;\n              paintStage();' in html)
    check("A5 구형(레거시) bindOrder 는 무변경 — 「확정 사양과 설치 일정입니다.」 그대로",
          '$("heroSub").textContent = "확정 사양과 설치 일정입니다.";' in html)

    def blob(rev_path):
        return subprocess.run(["git", "-C", ROOT, "show", rev_path], capture_output=True, text=True).stdout

    for f in ["assets/care-allin.js", "assets/care-allin.css", "assets/option-select.js", "configurator-beta.html"]:
        cur = open(os.path.join(ROOT, f), encoding="utf-8").read() if os.path.exists(os.path.join(ROOT, f)) else ""
        check(f"A6 무접촉 {f} — origin/main 과 100% 동일", cur == blob("origin/main:" + f))
    cg = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--group", "all", "--strict"],
                        capture_output=True, text=True, cwd=ROOT)
    check("A7 check-copy-guard.py --group all --strict — 검출 0건 (exit 0)", cg.returncode == 0,
          (cg.stdout or "").strip()[-200:])
    ag = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-assets-integrity.py")],
                        capture_output=True, text=True, cwd=ROOT)
    check("A8 check-assets-integrity.py — PASS (exit 0)", ag.returncode == 0 and "RESULT: PASS" in (ag.stdout or ""),
          (ag.stdout or "").strip()[-160:])

    ORIG_HTML = blob("origin/main:care-beta.html")

    handler = functools.partial(Quiet, directory=ROOT)
    httpd = Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader",
                                           "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])

        # ---- 계약 코드(?c= · ?r=) 준비 ----
        ctx0, pg0, rec0 = new_page(browser, 390, 844, ORDER_BASE)
        pg0.goto(base + "care-beta.html", wait_until="load")
        ALLIN.wait_until(lambda: pg0.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
        code_unpaid = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_UNPAID)
        code_paid_unlocked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_UNLOCKED)
        code_paid_locked = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_LOCKED)
        code_result_locked = pg0.evaluate(
            "(c) => { const s = window.BEOOption.defaultSel(c); return window.BEOOption.encodeResult(c, s); }", CONTRACT_LOCKED)
        code_included = pg0.evaluate(
            "(c) => window.BEOOption.encodeContract(c)",
            dict(CONTRACT_UNLOCKED, i={"win": "800x800", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}))
        ctx0.close()

        def link_c(code):
            return base + "care-beta.html?token=" + TOKEN + "&p4=" + P4 + "&c=" + code

        def link_r(code):
            return base + "care-beta.html?token=" + TOKEN + "&p4=" + P4 + "&r=" + code

        # ---------- B) BEFORE — origin/main 재현 ----------
        ctxB, pgB, recB = new_page(browser, 390, 844, ORDER_BASE)
        pgB.route("**/care-beta.html*", lambda route, req: route.fulfill(
            status=200, content_type="text/html; charset=utf-8", body=ORIG_HTML))
        okB = goto_care(pgB, link_c(code_unpaid))
        sB = pgB.evaluate(SNAP_JS)
        fsB = pgB.evaluate(FIRST_SCREEN_JS)
        shot_page(pgB, os.path.join(shots, "before-390-unpaid.png"))
        shot_el(pgB, "#aiSpec", os.path.join(shots, "before-390-unpaid-spec.png"))
        check("B1 BEFORE(origin/main) 옵션 선택 전 — 첫 화면에 「CONFIRMED SPECIFICATION」 + 「확정 사양 보기」 버튼 노출(문제 재현)",
              okB and sB["eyebrow"] == "CONFIRMED SPECIFICATION" and sB["btnSpecVis"]
              and "확정 사양 보기" in sB["bodyText"] and "확정 사양" in fsB
              and sB["heroSub"] == SUB_CONF,
              {"eyebrow": sB["eyebrow"], "btnSpecVis": sB["btnSpecVis"], "sub": sB["heroSub"]})
        ctxB.close()

        # ---------- 상태 1 · 2 · 3을 3 뷰포트에서 캡처·검증 ----------
        VPS = [(390, 844), (360, 800), (1280, 800)]
        for vw, vh in VPS:
            # ===== 상태 1) 올인원 입금 전 · 옵션 선택 전 =====
            ctx1, pg1, rec1 = new_page(browser, vw, vh, ORDER_BASE)
            ok1 = goto_care(pg1, link_c(code_unpaid))
            s1 = pg1.evaluate(SNAP_JS)
            fs1 = pg1.evaluate(FIRST_SCREEN_JS)
            if vw == 390:
                shot_page(pg1, os.path.join(shots, "state1-contract-base-390.png"))
                shot_el(pg1, "#aiSpec", os.path.join(shots, "state1-contract-base-390-spec.png"))
            elif vw == 360:
                shot_page(pg1, os.path.join(shots, "state1-contract-base-360.png"))
                shot_el(pg1, "#aiSpec", os.path.join(shots, "state1-contract-base-360-spec.png"))
            else:
                shot_page(pg1, os.path.join(shots, "state1-contract-base-1280.png"))
                shot_el(pg1, "#aiSpec", os.path.join(shots, "state1-contract-base-1280-spec.png"))
            check(f"C1[{vw}] 상태1 입금 전 — eyebrow 「{EYE_BASE}」 · aria-label 「{ARIA_BASE}」 · stage=base",
                  ok1 and s1["eyebrow"] == EYE_BASE and s1["aria"] == ARIA_BASE and s1["stage"] == "base",
                  {"eyebrow": s1["eyebrow"], "aria": s1["aria"], "stage": s1["stage"]})
            check(f"C2[{vw}] 상태1 — heroSub 「계약 기본 사양…」 · 첫 화면에 「확정 사양」·「CONFIRMED SPECIFICATION」·「확정 사양 보기」 0건",
                  s1["heroSub"] == SUB_BASE and "확정 사양" not in fs1 and "CONFIRMED SPECIFICATION" not in fs1
                  and "확정 사양 보기" not in s1["bodyText"] and "계약 기본 사양" in fs1,
                  {"heroSub": s1["heroSub"], "hits": fs1.count("확정 사양")})
            check(f"C3[{vw}] 상태1 — #btnSpec 숨김 · #specSheet 숨김 · #link3d 숨김 · 요약 카드 숨김",
                  s1["btnSpecExists"] and s1["btnSpecHidden"] is True and not s1["btnSpecVis"]
                  and s1["specSheetHidden"] is True and s1["link3dHidden"] is True, 
                  {"btnHidden": s1["btnSpecHidden"], "sheetHidden": s1["specSheetHidden"], "l3d": s1["link3dHidden"]})
            check(f"C4[{vw}] 상태1 — 레이아웃: eyebrow 한 줄·카드 안 · heroSub 줄바꿈 정상 · 가로 넘침 0 · 오류 0",
                  s1["eyebrowBox"]["clip"] <= 1 and s1["eyebrowInTop"] and s1["heroSubBox"]["lines"] <= 3
                  and s1["ov"] == 0 and not rec1["console"] and not rec1["pageerror"],
                  {"eyeClip": s1["eyebrowBox"]["clip"], "eyeW": s1["eyebrowBox"]["w"],
                   "subLines": s1["heroSubBox"]["lines"], "ov": s1["ov"], "err": rec1["console"][:2] + rec1["pageerror"][:2]})
            ctx1.close()

            # ===== 상태 2) 올인원 옵션 선택/제작 요청 완료(?r=) =====
            ctx2, pg2, rec2 = new_page(browser, vw, vh, ORDER_BASE)
            ok2 = goto_care(pg2, link_r(code_result_locked))
            s2 = pg2.evaluate(SNAP_JS)
            if vw == 390:
                shot_page(pg2, os.path.join(shots, "state2-confirmed-390.png"))
                shot_el(pg2, "#aiSpec", os.path.join(shots, "state2-confirmed-390-spec.png"))
            elif vw == 360:
                shot_page(pg2, os.path.join(shots, "state2-confirmed-360.png"))
                shot_el(pg2, "#aiSpec", os.path.join(shots, "state2-confirmed-360-spec.png"))
            else:
                shot_page(pg2, os.path.join(shots, "state2-confirmed-1280.png"))
                shot_el(pg2, "#aiSpec", os.path.join(shots, "state2-confirmed-1280-spec.png"))
            check(f"F1[{vw}] 상태2 요청 완료(?r=) — eyebrow 「{EYE_CONF}」 · aria-label 「{ARIA_CONF}」 · stage=confirmed",
                  ok2 and s2["eyebrow"] == EYE_CONF and s2["aria"] == ARIA_CONF and s2["stage"] == "confirmed",
                  {"eyebrow": s2["eyebrow"], "aria": s2["aria"], "stage": s2["stage"]})
            check(f"F2[{vw}] 상태2 — heroSub 「확정 사양…」 · #btnSpec 「확정 사양 보기」 표시 · 문 잠금 배지 「확정 사양」 · 결과 화면이면 옵션 제목 「제작 요청 완료」",
                  s2["heroSub"] == SUB_CONF and s2["btnSpecVis"] and s2["btnSpecTx"] == "확정 사양 보기"
                  and s2["btnSpecHidden"] is False and s2["lockBadge"] and "확정 사양" in s2["lockBadge"]
                  and s2["optTitle"] == "제작 요청 완료" and s2["specSheetHidden"] is True,
                  {"sub": s2["heroSub"], "btn": s2["btnSpecTx"], "lock": s2["lockBadge"], "optTitle": s2["optTitle"]})
            check(f"F3[{vw}] 상태2 — 레이아웃 eyebrow 한 줄·가로 넘침 0 · 오류 0",
                  s2["eyebrowBox"]["clip"] <= 1 and s2["eyebrowInTop"] and s2["ov"] == 0
                  and not rec2["console"] and not rec2["pageerror"],
                  {"eyeClip": s2["eyebrowBox"]["clip"], "eyeW": s2["eyebrowBox"]["w"], "ov": s2["ov"],
                   "err": rec2["console"][:2] + rec2["pageerror"][:2]})
            # 확정 사양 보기 열림 동작
            pg2.click("#btnSpec")
            time.sleep(0.35)
            s2o = pg2.evaluate(SNAP_JS)
            check(f"F4[{vw}] 상태2 — 「확정 사양 보기」 탭 → 접힘 목록 열림 · 「접기」 · 옵션 선택 행(고른 마감·조명 등) 표시",
                  s2o["specSheetVis"] and s2o["btnSpecExpanded"] == "true"
                  and any(r["dt"] == "문 위치" for r in s2o["specRows"])
                  and not any(r["tbd"] for r in s2o["specRows"]),
                  [r["dt"] + ":" + r["dd"][:24] for r in s2o["specRows"]][:8])
            if vw == 390:
                shot_el(pg2, "#specSheet", os.path.join(shots, "state2-confirmed-390-specsheet.png"))
            ctx2.close()

            # ===== 상태 3) 구형(레거시 ?token=, ?c= 없음) 링크 =====
            ctx3, pg3, rec3 = new_page(browser, vw, vh, ORDER_LEGACY)
            ok3 = goto_care(pg3, base + "care-beta.html?token=" + TOKEN + "&p4=" + P4)
            s3 = pg3.evaluate(SNAP_JS)
            if vw == 390:
                shot_page(pg3, os.path.join(shots, "state3-legacy-390.png"))
                shot_el(pg3, "#summaryBox", os.path.join(shots, "state3-legacy-390-summary.png"))
            elif vw == 360:
                shot_page(pg3, os.path.join(shots, "state3-legacy-360.png"))
                shot_el(pg3, "#summaryBox", os.path.join(shots, "state3-legacy-360-summary.png"))
            else:
                shot_page(pg3, os.path.join(shots, "state3-legacy-1280.png"))
                shot_el(pg3, "#summaryBox", os.path.join(shots, "state3-legacy-1280-summary.png"))
            check(f"I1[{vw}] 상태3 구형 링크 — heroSub 「확정 사양과 설치 일정입니다.」 · 「확정 사양」 문구 유지 · 단계 속성 미설정(올인원 전용)",
                  ok3 and s3["heroSub"] == SUB_LEGACY and s3["stage"] is None
                  and s3["specSheetHidden"] is True and "확정 사양과 설치 일정입니다." in s3["bodyText"],
                  {"sub": s3["heroSub"], "stage": s3["stage"]})
            check(f"I2[{vw}] 상태3 구형 링크 — 「확정 사양 보기」 버튼 표시 · 「확정 사양 3D로 보기」 표시(기존 그대로)",
                  s3["btnSpecVis"] and s3["btnSpecTx"] == "확정 사양 보기" and s3["specSheetHidden"] is True
                  and s3["link3dVis"] and "확정 사양 3D로 보기" in (s3["link3dTx"] or ""),
                  {"btn": s3["btnSpecTx"], "l3d": s3["link3dTx"]})
            pg3.click("#btnSpec")
            time.sleep(0.35)
            s3o = pg3.evaluate(SNAP_JS)
            check(f"I3[{vw}] 상태3 구형 링크 — 「확정 사양 보기」 탭 → 접힘 목록 열림(기존 동작 유지)",
                  s3o["specSheetVis"] and s3o["btnSpecExpanded"] == "true"
                  and any(r["dt"] in ("문 위치", "문") for r in s3o["specRows"])
                  and any(r["dt"] == "조명" for r in s3o["specRows"]),
                  [r["dt"] for r in s3o["specRows"]])
            check(f"I4[{vw}] 상태3 — 레이아웃 가로 넘침 0 · 오류 0",
                  s3["ov"] == 0 and not rec3["console"] and not rec3["pageerror"],
                  {"ov": s3["ov"], "err": rec3["console"][:2] + rec3["pageerror"][:2]})
            ctx3.close()

        # ---------- D) 입금 확인 완료 · 옵션 선택 대기(dep:1, 문 미정) ----------
        ctxD, pgD, recD = new_page(browser, 390, 844, ORDER_BASE)
        okD = goto_care(pgD, link_c(code_paid_unlocked))
        sD = pgD.evaluate(SNAP_JS)
        fsD = pgD.evaluate(FIRST_SCREEN_JS)
        shot_page(pgD, os.path.join(shots, "state1b-paid-awaiting-390.png"))
        check("D1 dep:1 · 옵션 선택 대기 — 「계약 기본 사양」 단계 유지(eyebrow·aria·heroSub·btnSpec 숨김)",
              okD and sD["eyebrow"] == EYE_BASE and sD["aria"] == ARIA_BASE and sD["heroSub"] == SUB_BASE
              and sD["btnSpecHidden"] is True and sD["stage"] == "base" and "확정 사양" not in fsD and "확정 사양 보기" not in sD["bodyText"],
              {"eyebrow": sD["eyebrow"], "btn": sD["btnSpecHidden"]})
        check("D2 dep:1 — 계약금 확인 완료 배지 · 제작 옵션 편집 가능(잠금 해제) · 문 위치 행 「직접 선택 가능」",
              sD["payBadge"] == "계약금 확인 완료" and sD["optMountHidden"] is False and sD["optLockHidden"] is True
              and "직접 선택 가능" in (sD["doorPos"] or ""),
              {"badge": sD["payBadge"], "mount": sD["optMountHidden"], "lock": sD["optLockHidden"], "door": sD["doorPos"]})
        ctxD.close()

        # ---------- E) 문 잠금(df:1) + 옵션 선택 전 ── 잠금 배지 「계약 사양」 ----------
        ctxE, pgE, recE = new_page(browser, 390, 844, ORDER_BASE)
        okE = goto_care(pgE, link_c(code_paid_locked))
        sE = pgE.evaluate(SNAP_JS)
        fsE = pgE.evaluate(FIRST_SCREEN_JS)
        shot_el(pgE, "#aiSpec", os.path.join(shots, "state1c-locked-door-390-spec.png"))
        check("E1 문 위치 계약 잠금 + 옵션 선택 전 — 잠금 배지 「계약 사양」 · 첫 화면에 「확정 사양」 0건 · eyebrow 는 「계약 기본 사양」",
              okE and sE["eyebrow"] == EYE_BASE and sE["lockBadge"] == "계약 사양" and "확정 사양" not in fsE
              and sE["btnSpecHidden"] is True and "정면" in (sE["doorPos"] or ""),
              {"lock": sE["lockBadge"], "door": sE["doorPos"], "eye": sE["eyebrow"]})
        ctxE.close()

        # ---------- G) 요청 완료 직후 새로고침 없이 전환 + 옵션 변경 시 복귀 + 새로고침 후 유지 ----------
        ctxG, pgG, recG = new_page(browser, 390, 844, ORDER_BASE)
        okG = goto_care(pgG, link_c(code_paid_unlocked))
        g0 = pgG.evaluate(SNAP_JS)
        pgG.click("#aiBtnDone")
        time.sleep(0.5)
        n_conf = pgG.locator("#aiFinalCheck input[data-conf]").count()
        pgG.evaluate("""() => {
          document.querySelectorAll('#aiFinalCheck input[data-conf]').forEach((c) => {
            c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }));
          });
        }""")
        pgG.click("#aiSheetCopy")
        time.sleep(0.5)
        g1 = pgG.evaluate(SNAP_JS)
        g1_first = pgG.evaluate(FIRST_SCREEN_JS)
        pgG.locator('#aiSheetIn [data-aisheet="close"]').first.click()
        time.sleep(0.35)
        shot_page(pgG, os.path.join(shots, "state2b-request-done-noreload-390.png"))
        shot_el(pgG, "#aiSpec", os.path.join(shots, "state2b-request-done-noreload-390-spec.png"))
        check("G1 「이대로 제작 요청!」 시트(최종 확인 4줄) → 결과 링크 복사 직후 새로고침 없이 「확정 사양」 전환",
              okG and g0["stage"] == "base" and n_conf == 4
              and g1["stage"] == "confirmed" and g1["eyebrow"] == EYE_CONF and g1["heroSub"] == SUB_CONF
              and g1["btnSpecVis"] and g1["aria"] == ARIA_CONF and "계약 기본 사양" not in g1_first,
              {"before": g0["eyebrow"], "after": g1["eyebrow"], "btn": g1["btnSpecVis"]})
        check("G2 요청 완료 직후 — 타임라인 「선택 완료」 · 접힘 목록도 고른 옵션 기준으로 갱신(미선택 배지 0)",
              g1["tlOpt"] == "선택 완료" and not any(r["tbd"] for r in g1["specRows"])
              and any(r["dt"] == "문 위치" for r in g1["specRows"]),
              {"tlOpt": g1["tlOpt"], "rows": [r["dt"] + ":" + r["dd"][:20] for r in g1["specRows"]][:6]})
        check("G3 요청 완료 직후 — 콘솔 오류 0 · 가로 넘침 0", not recG["console"] and not recG["pageerror"] and g1["ov"] == 0,
              recG["console"][:2] + recG["pageerror"][:2])

        # 시트 닫고 옵션 변경 → 요청 완료 표시가 풀리므로 「계약 기본 사양」으로 복귀
        pgG.locator('.apreset').nth(1).click()
        time.sleep(0.6)
        g2 = pgG.evaluate(SNAP_JS)
        check("G4 요청 뒤 옵션을 다시 바꾸면 「계약 기본 사양」으로 복귀(요청 완료 해제) · 「확정 사양 보기」 숨김",
              g2["stage"] == "base" and g2["eyebrow"] == EYE_BASE and g2["btnSpecHidden"] is True
              and g2["specSheetHidden"] is True,
              {"stage": g2["stage"], "eyebrow": g2["eyebrow"], "btn": g2["btnSpecHidden"]})

        # 다시 요청 → 새로고침 → 결과 모드 · 「확정 사양」 유지
        pgG.click("#aiBtnDone")
        time.sleep(0.5)
        pgG.evaluate("""() => {
          document.querySelectorAll('#aiFinalCheck input[data-conf]').forEach((c) => {
            c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }));
          });
        }""")
        pgG.click("#aiSheetCopy")
        time.sleep(0.5)
        g3 = pgG.evaluate(SNAP_JS)
        pgG.reload(wait_until="load")
        okG4 = ALLIN.wait_until(lambda: pgG.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 12)[0]
        time.sleep(1.2)
        g4 = pgG.evaluate(SNAP_JS)
        shot_page(pgG, os.path.join(shots, "state2c-result-after-reload-390.png"))
        check("G5 재요청 → 새로고침 없이 confirmed · 새로고침(beo-care-allin-done-v1 저장) → 결과 모드 「제작 요청 완료」 · 「확정 사양」 유지",
              g3["stage"] == "confirmed" and okG4 and g4["stage"] == "confirmed" and g4["eyebrow"] == EYE_CONF
              and g4["btnSpecVis"] and g4["optTitle"] == "제작 요청 완료" and g4["heroSub"] == SUB_CONF,
              {"g3": g3["stage"], "g4": g4["stage"], "optTitle": g4["optTitle"], "btn": g4["btnSpecVis"]})
        ctxG.close()

        # ---------- H) 시공 완료(done) 올인원 링크 ----------
        ctxH, pgH, recH = new_page(browser, 390, 844, dict(ORDER_BASE, status="done"))
        okH = goto_care(pgH, link_c(code_paid_unlocked))
        sH = pgH.evaluate(SNAP_JS)
        shot_page(pgH, os.path.join(shots, "state2d-installed-done-390.png"))
        check("H1 시공 완료(done) 올인원 — 옵션 미선택이어도 「CONFIRMED SPECIFICATION · 확정 사양」 + 「확정 사양 보기」 유지",
              okH and sH["stage"] == "confirmed" and sH["eyebrow"] == EYE_CONF and sH["btnSpecVis"]
              and sH["heroSub"] == SUB_CONF and sH["heroPill"] == "시공 완료",
              {"stage": sH["stage"], "eyebrow": sH["eyebrow"], "pill": sH["heroPill"], "btn": sH["btnSpecVis"]})
        ctxH.close()

        # ---------- J) 미리보기(?c= · 토큰 없음) ----------
        ctxJ, pgJ, recJ = new_page(browser, 390, 844, ORDER_BASE)
        pgJ.goto(base + "care-beta.html?c=" + code_unpaid, wait_until="load")
        ALLIN.wait_until(lambda: pgJ.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 10)
        time.sleep(1.0)
        sJ = pgJ.evaluate(SNAP_JS)
        check("J1 미리보기(?c= · 토큰 없음) — 「계약 기본 사양」 단계 · 예시 배지 표시 · 오류 0",
              sJ["stage"] == "base" and sJ["eyebrow"] == EYE_BASE and sJ["btnSpecHidden"] is True
              and sJ["pvHidden"] is False and not recJ["console"] and not recJ["pageerror"],
              {"stage": sJ["stage"], "pvHidden": sJ["pvHidden"], "err": recJ["console"][:2] + recJ["pageerror"][:2]})
        ctxJ.close()

        # ---------- N) 계약 포함 옵션(i) — 옵션이 이미 확정(ALLIN.chosen)된 고객 ----------
        ctxN, pgN, recN = new_page(browser, 390, 844, ORDER_BASE)
        okN = goto_care(pgN, link_c(code_included))
        sN = pgN.evaluate(SNAP_JS)
        check("N1 계약 포함 옵션(i)으로 옵션이 채워진 고객(확정 선택) — 「CONFIRMED SPECIFICATION · 확정 사양」 · 「확정 사양 보기」 표시",
              okN and sN["stage"] == "confirmed" and sN["eyebrow"] == EYE_CONF and sN["btnSpecVis"]
              and sN["heroSub"] == SUB_CONF,
              {"stage": sN["stage"], "eyebrow": sN["eyebrow"], "btn": sN["btnSpecVis"]})
        ctxN.close()

        browser.close()

    print("\n===== 요약 =====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print("  FAIL:", f)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fp:
            json.dump({"pass": len(PASS), "fail": len(FAIL), "failures": FAIL, "results": RESULTS}, fp, ensure_ascii=False, indent=1)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
