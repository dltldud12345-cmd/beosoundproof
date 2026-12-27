#!/usr/bin/env python3
"""고객케어 올인원 통합 (2026-12-27) — care-admin 원스톱 세팅 → care-beta.html 한 링크.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인한다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · care_admin · get_customer_care)는 전부 route 에서 가로채 모의 응답한다.
고객명은 저장소·캡처에 실명을 남기지 않도록 전부 가명 `고객A`(계약 금액도 예시값 3,200,000원)다.

  A) care-admin 390 — 입금 완료 카드의 「고객케어 올인원」 폼 자동 채움
     (고객명 고객A · 등급 슈퍼싱글 · 1,300×2,000×1,750 · 문 폭 600 · 총액 3,200,000 · 계약금 640,000 · 잔금 2,560,000)
  B) 올인원 링크 복사 → care-beta.html?token=…&c=… 1개 · ?c= 디코드(계약금·잔금·특이사항 포함) · 연락처·주소 0건
  C) 안내 문자 초안 복사 — 링크 · 금액 없이 확정 사양·3D·옵션 안내 · 금지어·개인번호 0건
  D) 폼 수정(특이사항 메모) → 저장 → 링크에 반영
  E) 고객 화면 390 — 전화번호 뒤 4자리 게이트 → 상단 확정 사양 카드(배지·등급·규격·문 폭·총액·계약금·잔금·계좌)
  F) 2D 미리보기 → 「3D로 돌려 보기」 → configurator-beta.html?embed=1&exact=1&view=cut&s=…&h=1750&nm=고객A
     → beo:3d-ready · iframe 상태 w=1300 d=2000 model=ss (1,300mm 실제 비율)
  G) 스와치·시창·조명·마루 변경 → 새로고침 없이 3D 상태·하단 금액 즉시 반영
  H) 「이대로 제작 요청!」 → 확인 시트 → 결과 링크(?token=…&r=…) · 결과 링크 복사 · 로컬 저장
  I) 결과 링크 열기 → 「제작 요청 완료」 상태(선택 요약·금액·선택 반영 3D·선택 수정하기)
  J) 「선택 수정하기」 → 편집 모드 복귀(URL ?c= · 선택 유지 · 하단 바 복귀)
  K) care-admin 결과 붙여넣기 → 선택 내역 표시 · 이후 링크에 &r= 포함
  L) 입금 확인 전 링크 — 배지 입금 확인 전 · 계약금 계좌 안내 · 옵션 잠금(모듈 미탑재)
  M) 구형 care-beta.html?token= 만(예전 케어 링크) → 하위 호환 100% (요약 카드·기존 3D CTA·올인원 영역 없음)
  N) 360×800 · 1440×900 가로 넘침 0 · 콘솔 오류 0 · 터치 44px 이상

사용:
    python3 scripts/verify-care-allinone-20261227.py --shots /workspace/shots/care-allinone-20261227
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from urllib.parse import unquote

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_CARE_ALLIN_PORT", "8897"))
SHOTS_DEFAULT = "/workspace/shots/care-allinone-20261227"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"
CASE_P4 = "0000"
SAMPLE_AMT = 3200000
SAMPLE_DP = 640000
SAMPLE_BL = 2560000
TOKEN_PAID = "b" * 32

Q_PAID = "bbbb2222-3333-4444-5555-666677778888"
Q_DONE = "dddd4444-5555-6666-7777-888899990000"

SIM_SPEC = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "right", "hg": "right", "fl": "oak",
}

ORDER_PAID = {
    "order_no": "BEO 2026.12.25",
    "name": CASE_NAME,
    "phone_masked": "010-****-0000",
    "created_at": "2026-12-25T05:10:00+00:00",
    "status": "reserved",
    "booth_type": "슈퍼싱글",
    "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "테스트시 테스트구", "floor": "5층", "elevator": "없음",
    "desired_date": "",
    "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
             "[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 640,000\n"
             "[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
             "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False)),
    "sim": SIM_SPEC,
    "link_3d": "configurator.html?sim=1&w=1300&d=2000&gr=single&from=care",
    "phone_checked": True,
}

MOCK_QUOTES = [
    {
        "id": Q_PAID,
        "customer_name": CASE_NAME,
        "customer_phone": CASE_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted",
        "created_at": "2026-12-25T05:10:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                 "[금액] 공급가액 2,909,091 합계 3,200,000 계약금 640,000\n"
                 "[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
                 "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False) + "\n"
                 "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600"),
    },
    {
        "id": Q_DONE,
        "customer_name": CASE_NAME,
        "customer_phone": CASE_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "2", "to_elevator": "",
        "status": "done",
        "created_at": "2026-12-20T03:00:00+00:00",
        "memo": "[진행] 설치완료\n[금액] 공급가액 2,909,091 합계 3,200,000",
    },
]

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_route(rec):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            body = None
            try:
                body = request.post_data
            except Exception:
                pass
            payload = {}
            try:
                payload = json.loads(body or "{}")
            except Exception:
                pass
            if "/rest/v1/rpc/relocation_admin" in u:
                if payload.get("p_action") == "list":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "quotes": MOCK_QUOTES}, ensure_ascii=False))
                else:
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "id": payload.get("p_payload", {}).get("id", "")}))
                rec["supabase"].append("relocation_admin:" + str(payload.get("p_action", "")))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": Q_PAID, "token": TOKEN_PAID, "token_at": "2026-12-25T06:00:00+00:00",
                        "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0, "last_inquiry_at": None,
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data))
                rec["supabase"].append("care_admin:" + str(act))
                return
            if "/rest/v1/rpc/get_customer_care" in u:
                p4 = str(payload.get("p_phone4") or "")
                tok = str(payload.get("p_token") or "")
                if tok != TOKEN_PAID:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != CASE_P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDER_PAID, "inquiries": []}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                rec["supabase"].append("get_customer_care")
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); } catch (e) {}
try {
  var c = navigator.clipboard;
  if (c && c.writeText) {
    var orig = c.writeText.bind(c);
    Object.defineProperty(c, 'writeText', {
      configurable: true,
      value: function (t) { window.__lastCopy = String(t); try { return orig(t).catch(function(){}); } catch (e) { return Promise.resolve(); } }
    });
  }
} catch (e) {}
"""


def new_page(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_route(rec))
    return ctx, page, rec


def wait_until(fn, timeout=45, step=0.25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True, time.time() - t0
        except Exception:
            pass
        time.sleep(step)
    return False, time.time() - t0


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def small_targets(pg, selector):
    return pg.evaluate("""(sel) => {
      const out = [];
      document.querySelectorAll(sel).forEach(function (e) {
        if (e.closest('[hidden]') || e.hidden) return;
        const r = e.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        const cs = getComputedStyle(e);
        if (cs.visibility === 'hidden' || cs.display === 'none') return;
        if (r.height < 43.5) out.push({ t: (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 18), h: Math.round(r.height) });
      });
      return out;
    }""", selector)


def in_card(pg, qid, sel):
    return pg.locator(f'[data-cid="{qid}"] {sel}')


def frame_state(pg):
    fr = pg.frame(url=lambda u: "configurator-beta.html" in u)
    if not fr:
        return None
    try:
        return fr.evaluate("""() => {
          const s = window.__beo && window.__beo.state;
          if (!s) return null;
          return { w: s.w, d: s.d, model: s.model, tone: s.tone, artboard: s.artboard, toneLow: s.toneLow,
                   slat: s.slat, slatPos: s.slatPos, slat2: s.slat2, molding: s.molding, window: s.window,
                   winPos: s.winPos, project: s.project, light: s.light, ledTemp: s.ledTemp, floor: s.floor };
        }""")
    except Exception:
        return None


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

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ================= A) care-admin 390 — 올인원 박스 =================
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-admin.html", wait_until="load")
        pg.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.4)
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_PAID}"]'); time.sleep(0.4)
        box = in_card(pg, Q_PAID, ".optbox.allinbox")
        check("A1 입금 완료 카드에 「고객케어 올인원」 박스", box.count() == 1)
        box.scroll_into_view_if_needed(); time.sleep(0.3)
        pg.screenshot(path=shot("01_admin_allin_box_390.png"))
        btxt = box.inner_text().replace("\n", " ")
        check("A2 헤더 상태 배지 = 계약금 확인 완료 · 고객A 님 · 계약번호",
              "고객케어 올인원" in btxt and "계약금 확인 완료" in btxt and CASE_NAME + " 님" in btxt and "20261225-BBBB22" in btxt, btxt[:120])
        vals = pg.evaluate("""(qid) => {
          const b = document.querySelector('[data-cid="' + qid + '"] [data-allinbox]');
          const g = (k) => { const e = b.querySelector('[data-af="' + k + '"]'); return e ? e.value : null; };
          return { g: g('g'), dep: g('dep'), w: g('w'), d: g('d'), h: g('h'), dw: g('dw'), amt: g('amt'), dp: g('dp'), nt: g('nt'),
                   bl: (b.querySelector('[data-af-out="bl"]') || {}).textContent || '' };
        }""", Q_PAID)
        check("A3 자동 채움 — 등급·1,300×2,000×1,750·문 폭 600·총액 3,200,000·계약금 640,000·잔금 2,560,000원",
              vals["g"] == "single" and vals["dep"] == "1" and vals["w"] == "1300" and vals["d"] == "2000"
              and vals["h"] == "1750" and vals["dw"] == "600" and vals["amt"] == "3200000" and vals["dp"] == "640000"
              and "2,560,000원" in vals["bl"], json.dumps(vals, ensure_ascii=False))
        check("A4 390 가로 넘침 0 · 콘솔 오류 0", overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
              f"overflow={overflow(pg)} err={rec['console'][:2]}")

        # ================= B) 올인원 링크 복사 + 디코드 =================
        in_card(pg, Q_PAID, "[data-allincopy]").click(); time.sleep(0.4)
        link = pg.evaluate("() => window.__lastCopy || ''")
        open_href = in_card(pg, Q_PAID, "[data-allinopen]").get_attribute("href") or ""
        check("B1 올인원 링크 복사 = 고객 화면 열기 href · care-beta.html?token=…&c=… 1개",
              link == open_href and "care-beta.html?token=" + TOKEN_PAID in link and "&c=" in link, f"길이 {len(link)}")
        ccode = pg.evaluate("(l) => new URL(l).searchParams.get('c') || ''", link)
        dec = pg.evaluate("""(code) => {
          const d = BEOOption.decode(code); if (!d) return null;
          const raw = JSON.stringify(d);
          return { kind: d.kind, c: d.contract, rawHasPhone: raw.indexOf('010') >= 0 || raw.indexOf('0000-0000') >= 0,
                   rawHasAddr: raw.indexOf('테스트시') >= 0 || raw.indexOf('주소') >= 0,
                   rawHasKey: /"(phone|tel|addr|address|region|floor)"/i.test(raw) };
        }""", ccode)
        c0 = (dec or {}).get("c") or {}
        check("B2 ?c= 계약 코드 — 고객A·슈퍼싱글·1,300×2,000×1,750·문 폭 600·총액 3,200,000",
              dec and dec["kind"] == "contract" and c0.get("n") == CASE_NAME and c0.get("g") == "single"
              and c0.get("w") == 1300 and c0.get("d") == 2000 and c0.get("h") == 1750 and c0.get("dw") == 600
              and c0.get("amt") == SAMPLE_AMT and c0.get("dep") == 1 and c0.get("id") == "20261225-BBBB22",
              json.dumps({k: c0.get(k) for k in ("n", "g", "w", "d", "h", "dw", "amt", "dep", "id")}, ensure_ascii=False))
        check("B3 ?c= 확장 필드 — 계약금 640,000 · 잔금 2,560,000 · 입금 확인일",
              c0.get("dp") == SAMPLE_DP and c0.get("bl") == SAMPLE_BL and c0.get("dd") == "2026-12-27",
              json.dumps({k: c0.get(k) for k in ("dp", "bl", "dd")}, ensure_ascii=False))
        check("B4 ?c= 링크에 연락처·주소·전화 키 0건",
              dec and (not dec["rawHasPhone"]) and (not dec["rawHasAddr"]) and (not dec["rawHasKey"])
              and ("010" not in link) and ("0000-0000" not in link))

        # ================= C) 안내 문자 초안 =================
        in_card(pg, Q_PAID, "[data-allinsms]").click(); time.sleep(0.3)
        draft = pg.evaluate("() => window.__lastCopy || ''")
        check("C1 문자 초안 — 고객A · 링크 포함 · 3D·옵션 안내",
              "[베오방음] " + CASE_NAME + " 고객님" in draft and link in draft
              and "3D로 내 부스를 돌려 보고" in draft and "전용 페이지" in draft, draft.replace("\n", " | ")[:120])
        check("C2 문자 초안에 연락처·주소·개인번호·금지어 0건",
              ("0000-0000" not in draft) and ("테스트시" not in draft) and ("010-5706" not in draft)
              and not any(w in draft for w in ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "공기순환구", "무상", "A/S"]))

        # ================= D) 폼 수정 → 링크 반영 =================
        nt = "외고 1,750 · 문 위 여백 70 실측 기준으로 제작합니다."
        in_card(pg, Q_PAID, '[data-af="nt"]').fill(nt)
        in_card(pg, Q_PAID, '[data-af="w"]').click(); time.sleep(0.4)
        in_card(pg, Q_PAID, "[data-allincopy]").click(); time.sleep(0.3)
        link2 = pg.evaluate("() => window.__lastCopy || ''")
        dec2 = pg.evaluate("""(l) => { const c = new URL(l).searchParams.get('c'); const d = BEOOption.decode(c); return d ? d.contract : null; }""", link2)
        check("D1 특이사항 메모 저장 → 링크 ?c= 에 반영",
              dec2 and dec2.get("nt") == nt and json.loads(pg.evaluate("() => localStorage.getItem('beo-care-allin-set-v1')") or "{}").get(Q_PAID, {}).get("nt") == nt,
              (dec2 or {}).get("nt", ""))
        pg.reload(wait_until="load"); pg.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.4)
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_PAID}"]'); time.sleep(0.4)
        check("D2 새로고침 뒤에도 입력값 유지(localStorage)",
              in_card(pg, Q_PAID, '[data-af="nt"]').input_value() == nt)
        # 시공 완료 카드에는 올인원 박스 없음
        pg.click('[data-kpi="done"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_DONE}"]'); time.sleep(0.3)
        check("D3 시공 완료 카드에는 올인원 박스 없음", in_card(pg, Q_DONE, ".optbox.allinbox").count() == 0)

        # ================= E) 고객 화면 390 =================
        ctx2, pg2, rec2 = new_page(browser, 390, 844)
        pg2.goto(link2, wait_until="load"); time.sleep(0.5)
        check("E1 전화번호 뒤 4자리 게이트 표시", pg2.evaluate("() => !document.getElementById('gate').hidden"))
        pg2.fill("#p4", "9999"); pg2.click("#p4go"); time.sleep(0.5)
        gate_err = pg2.inner_text("#gateErr")
        check("E2 잘못된 뒤 4자리 → 안내 문구 · 게이트 유지",
              "전화번호 뒤 4자리가 맞지 않습니다" in gate_err and pg2.evaluate("() => !document.getElementById('gate').hidden"), gate_err)
        pg2.fill("#p4", CASE_P4); pg2.click("#p4go"); time.sleep(0.9)
        check("E3 올바른 뒤 4자리 → 올인원 페이지 열림 (오류 0 · 390 넘침 0)",
              pg2.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'") and overflow(pg2) == 0
              and not rec2["console"] and not rec2["pageerror"],
              f"overflow={overflow(pg2)} err={rec2['console'][:2]} {rec2['pageerror'][:2]}")
        h1 = pg2.evaluate("() => document.getElementById('heroName').textContent")
        check("E4 고객명 님 전용 페이지", h1.strip() == CASE_NAME + " 님 전용 페이지", h1)
        spec_txt = pg2.inner_text("#aiSpec").replace("\n", " ")
        check("E5 상단 확정 사양 카드 — 배지·계약번호·등급·규격·문 폭·설치일",
              all(x in spec_txt for x in ["계약금 확인 완료", "계약 20261225-BBBB22", "슈퍼싱글", "방음도어 1짝",
                                          "1,300 × 2,000 × 1,750 ㎜", "가로 × 세로 × 외고",
                                          "600 ㎜", "2027. 1. 5 (화)", "오전 설치"]), spec_txt[:220])
        check("E6 상단 금액 — 총액·계약금·잔금·입금 확인",
              all(x in spec_txt for x in ["3,200,000원", "계약금", "640,000원", "잔금", "2,560,000원", "계약금 입금 확인"]),
              spec_txt[-160:])
        check("E7 잔금 계좌 안내 표시",
              pg2.evaluate("() => !document.getElementById('aiAcct').hidden")
              and "기업은행 301-115608-04-019" in pg2.inner_text("#aiAcct")
              and "잔금 입금 계좌" in pg2.inner_text("#aiAcct"))
        pg2.click("#aiAcctCopy"); time.sleep(0.25)
        check("E7b 계좌 복사 → 기업은행 301-115608-04-019",
              pg2.evaluate("() => window.__lastCopy || ''") == "기업은행 301-115608-04-019", pg2.evaluate("() => window.__lastCopy || ''"))
        check("E8 특이사항 메모 안내 표시", nt in pg2.inner_text("#aiNote"))
        check("E9 기존 요약 카드·기존 3D CTA 숨김 (전용 3D 로 대체)",
              pg2.evaluate("() => document.getElementById('summaryBox').hidden") and pg2.evaluate("() => document.getElementById('link3d').hidden"))
        check("E10 상태 한 줄 = 제작 진행", "제작이 정상 진행 중입니다." in pg2.inner_text("#stateLine") and pg2.inner_text("#stateTag") == "진행 상태")
        tl = pg2.inner_text("#aiTimeline").replace("\n", " ")
        check("E11 진행 타임라인 — 계약금 확인 완료 · 옵션 고르는 중 · 제작 진행 중 · 설치일",
              all(x in tl for x in ["계약금 확인", "계약금 확인 완료", "옵션 확정", "고르는 중", "제작", "제작 진행 중", "2027. 1. 5 (화)"]), tl[:200])
        check("E12 도면·확정 사양 — 1,300 × 2,000 도면 · 문 폭 600 도어 표기",
              "1,300" in pg2.inner_text("#planBox") and "도어 600" in pg2.inner_text("#planBox"))
        check("E13 제작 옵션 섹션 — 2D 기본 · '고객A 님만을 위한 전용 설계' · 세그먼트 2D|3D로 돌려 보기",
              pg2.inner_text("#aiOptTitle") == "제작 옵션 고르기"
              and "고객A 님만을 위한 전용 설계" in pg2.inner_text("#aiPvFor")
              and pg2.locator("#aiPvSeg .aipv-segb").count() == 2
              and pg2.get_attribute("#aiPvSeg", "data-mode") == "2d"
              and pg2.locator("#aiPv3d iframe").count() == 0)
        check("E14 스와치·옵션 카드 렌더 (분위기 4 · 마감 3 · 아트보드 5색 · 라인타공 8색)",
              pg2.locator(".apreset").count() == 4 and pg2.locator(".afin").count() == 3
              and pg2.locator('.aswbtn[data-act="ab"]').count() == 5 and pg2.locator('.aswbtn[data-act="sl"]').count() == 8)
        check("E15 하단 고정 바 — 이대로 제작 요청! · 최종 금액 3,200,000원",
              pg2.locator("#aiBar").is_visible() and pg2.inner_text("#aiBtnDone").strip() == "이대로 제작 요청!"
              and "3,200,000원" in pg2.inner_text("#aiBarL2"))
        pg2.screenshot(path=shot("02_client_390_top.png"))
        pg2.locator("#aiPv").scroll_into_view_if_needed(); time.sleep(0.3)
        pg2.screenshot(path=shot("03_client_390_preview_2d.png"))

        # ================= F) 3D로 돌려 보기 =================
        pg2.click('#aiPvSeg [data-pv="3d"]')
        pg2.wait_for_selector("#aiPv3d iframe", timeout=6000)
        src = pg2.get_attribute("#aiPv3d iframe", "src") or ""
        check("F1 3D 클릭 → configurator-beta.html?embed=1&exact=1&view=cut&s=…&h=1750&nm=고객A",
              "configurator-beta.html?embed=1&exact=1&view=cut&s=" in src and "&h=1750" in src and "&nm=" in src, src[:120])
        ok, wt = wait_until(lambda: pg2.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 45)
        check("F2 beo:3d-ready 수신 → iframe 표시", ok, f"{wt:.1f}s")
        time.sleep(0.8)
        st = frame_state(pg2)
        check("F3 3D 실제 비율 — w=1300 d=2000 model=ss (1,500mm 보정 없음)",
              st and st["w"] == 1300 and st["d"] == 2000 and st["model"] == "ss", json.dumps(st, ensure_ascii=False))
        fr = pg2.frame(url=lambda u: "configurator-beta.html" in u)
        badge_txt = fr.inner_text("#beoEmbedBadge") if fr else ""
        check("F4 3D 좌상단 뱃지 — 고객A 님 전용 3D · 1,300 × 2,000 × 1,750 mm",
              "고객A 님 전용 3D" in badge_txt and "1,300 × 2,000 × 1,750 mm" in badge_txt, badge_txt.replace("\n", " "))
        pg2.screenshot(path=shot("04_client_390_preview_3d.png"))

        # ================= G) 스와치 → 3D 즉시 반영 =================
        frames0 = pg2.locator("#aiPv3d iframe").count()
        pg2.click('.apreset[data-v="slat"]'); time.sleep(1.0)
        st1 = frame_state(pg2)
        check("G1 세로결 프리미엄 → 3D tone=slat · slat=oak · 새로고침 없이 반영",
              st1 and st1["tone"] == "slat" and st1["slat"] == "oak", json.dumps({k: (st1 or {}).get(k) for k in ("tone", "slat", "slatPos")}))
        check("G2 2D 미리보기 카드·분위기 칩도 세로결 반영",
              pg2.inner_text("#aiPvMood") == "세로결 라인타공"
              and pg2.get_attribute("#aiPreviewSvg", "data-fin") == "slat")
        pg2.click('.aswbtn[data-act="sl"][data-v="walnut"]'); time.sleep(0.8)
        st2 = frame_state(pg2)
        check("G3 하단 세로결 색 변경(미디엄 월넛) → 3D slat=walnut 즉시 반영", st2 and st2["slat"] == "walnut", json.dumps((st2 or {}).get("slat")))
        pg2.click('.aopt[data-act="win"][data-v="600x800"]'); time.sleep(0.8)
        st3 = frame_state(pg2)
        check("G4 시창 600×800 → 3D window=600x800 즉시 반영", st3 and st3["window"] == "600x800", json.dumps((st3 or {}).get("window")))
        pg2.click('.aopt[data-act="li"][data-v="rail"]'); time.sleep(0.6)
        pg2.click('.aopt[data-act="fl"][data-v="pine"]'); time.sleep(0.6)
        pg2.click('.asegbtn[data-act="lt"][data-v="6500"]'); time.sleep(0.8)
        st4 = frame_state(pg2)
        check("G5 조명 레일등 · 주광색 6500K · 마루 화이트 파인 → 3D 즉시 반영",
              st4 and st4["light"] == "rail" and st4["ledTemp"] == "6500" and st4["floor"] == "pine",
              json.dumps({k: (st4 or {}).get(k) for k in ("light", "ledTemp", "floor")}))
        locked_txt = pg2.inner_text("#aiDetailSection")
        locked_el = pg2.locator("#aiDetailSection .aopt.locked")
        check("G6 레일등 ㄷ자 카드 — 짧은 변 2,000mm 미만이라 선택 불가(locked)",
              locked_el.count() == 1 and "레일등 ㄷ자" in locked_el.inner_text() and "선택 불가" in locked_el.inner_text()
              and locked_el.get_attribute("aria-disabled") == "true", locked_el.inner_text().replace("\n", " ") if locked_el.count() else "none")
        bar1 = pg2.inner_text("#aiBarL1"); bar2 = pg2.inner_text("#aiBarL2")
        check("G7 하단 바 금액 즉시 반영 — 시창 +240,000 · 최종 3,440,000원",
              "+240,000원" in bar1 and "3,440,000원" in bar2, bar1 + " / " + bar2)
        check("G8 3D iframe 은 새로 만들지 않고 1개 유지(새로고침 0)",
              pg2.locator("#aiPv3d iframe").count() == frames0 == 1)
        pg2.screenshot(path=shot("05_client_390_changed_3d.png"))

        # ================= H) 이대로 제작 요청! → 확인 시트 =================
        pg2.click("#aiBtnDone"); time.sleep(0.5)
        check("H1 확인 시트 — 이대로 제작 요청할까요?", pg2.evaluate("() => !document.getElementById('aiSheet').hidden")
              and "이대로 제작 요청할까요?" in pg2.inner_text("#aiSheetIn"))
        sheet_txt = pg2.inner_text("#aiSheetIn").replace("\n", " ")
        check("H2 시트 요약 — 세로결·시창 600×800·레일등·주광색 6500K·화이트 파인·최종 3,440,000원",
              all(x in sheet_txt for x in ["세로결 라인타공", "미디엄 월넛", "시창 600×800", "레일등", "주광색 6500K",
                                           "화이트 파인", "계약 금액", "3,200,000원", "+240,000원", "최종 금액", "3,440,000원"]),
              sheet_txt[:200])
        res_url = pg2.input_value("#aiSheetUrl")
        check("H3 결과 링크 = care-beta.html?token=…&r=… (연락처·주소 없음)",
              "care-beta.html?token=" + TOKEN_PAID + "&r=" in res_url and "010" not in res_url and "0000" not in res_url
              and "테스트시" not in res_url, f"길이 {len(res_url)}")
        pg2.screenshot(path=shot("06_client_390_sheet.png"))
        pg2.click("#aiSheetCopy"); time.sleep(0.3)
        check("H4 결과 링크 복사 = 시트의 결과 링크 · 로컬 저장",
              pg2.evaluate("() => window.__lastCopy || ''") == res_url
              and pg2.evaluate("""() => { const o = JSON.parse(localStorage.getItem('beo-care-allin-done-v1:' + '20261225-BBBB22') || 'null'); return !!(o && o.code); }"""))
        pg2.click('[data-aisheet="close"]'); time.sleep(0.3)
        check("H5 더 고르기 → 시트 닫힘 · 편집 유지", pg2.evaluate("() => document.getElementById('aiSheet').hidden")
              and pg2.locator("#aiBar").is_visible())

        # ================= I) 결과 링크 → 제작 요청 완료 =================
        ctx3, pg3, rec3 = new_page(browser, 390, 844)
        pg3.goto(res_url, wait_until="load"); time.sleep(0.4)
        pg3.fill("#p4", CASE_P4); pg3.click("#p4go"); time.sleep(1.0)
        check("I1 결과 링크 열림 — 오류 0 · 390 넘침 0",
              pg3.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'") and overflow(pg3) == 0
              and not rec3["console"] and not rec3["pageerror"], str(rec3["console"][:2] + rec3["pageerror"][:2]))
        res_txt = pg3.inner_text("#aiOptMount").replace("\n", " ")
        check("I2 「제작 요청 완료」 상태 — 배지·고르신 옵션표·선택 요약",
              "제작 요청 완료" in res_txt and "고르신 옵션표" in res_txt and "세로결 라인타공" in res_txt
              and "시창 600×800" in res_txt and "화이트 파인" in res_txt and pg3.inner_text("#aiOptTitle") == "제작 요청 완료",
              res_txt[-260:])
        check("I3 결과 금액 — 계약 금액 3,200,000 · +240,000 · 최종 3,440,000원",
              all(x in res_txt for x in ["3,200,000원", "+240,000원", "3,440,000원"]))
        check("I4 전용 3D 뷰어가 선택 반영 상태로 자동 표시",
              pg3.get_attribute("#aiPvSeg", "data-mode") == "3d")
        ok3, _ = wait_until(lambda: pg3.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 45)
        st5 = frame_state(pg3)
        check("I5 3D 가 고른 선택 그대로 — tone=slat · slat=walnut · window=600x800 · light=rail · floor=pine",
              ok3 and st5 and st5["tone"] == "slat" and st5["slat"] == "walnut" and st5["window"] == "600x800"
              and st5["light"] == "rail" and st5["floor"] == "pine",
              json.dumps({k: (st5 or {}).get(k) for k in ("tone", "slat", "window", "light", "floor")}))
        tl3 = pg3.inner_text("#aiTimeline").replace("\n", " ")
        check("I6 타임라인 — 옵션 확정 선택 완료", "선택 완료" in tl3, tl3[:160])
        pg3.locator("#aiPv").scroll_into_view_if_needed(); time.sleep(0.3)
        pg3.screenshot(path=shot("07b_client_390_result_viewer3d.png"))
        pg3.locator("#aiBody").scroll_into_view_if_needed(); time.sleep(0.3)
        pg3.screenshot(path=shot("07_client_390_result_3d.png"))

        # ================= J) 선택 수정하기 =================
        pg3.click('[data-act="editAgain"]'); time.sleep(0.8)
        check("J1 선택 수정하기 → 편집 모드 복귀 · URL ?c= (r 없음)",
              "&r=" not in pg3.url and "&c=" in pg3.url and pg3.inner_text("#aiOptTitle") == "제작 옵션 고르기"
              and pg3.locator("#aiBar").is_visible(),
              pg3.url[-60:])
        check("J2 선택 유지 — 세로결 라인타공 · 시창 600×800 체크 상태",
              pg3.inner_text("#aiPvMood") == "세로결 라인타공"
              and pg3.get_attribute('.aopt[data-act="win"][data-v="600x800"]', "aria-pressed") == "true")
        tl4 = pg3.inner_text("#aiTimeline").replace("\n", " ")
        check("J3 타임라인 옵션 확정 → 고르는 중으로 복귀", "고르는 중" in tl4 and "선택 완료" not in tl4)

        # ================= K) care-admin 결과 붙여넣기 =================
        pg.bring_to_front()
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        if in_card(pg, Q_PAID, ".optbox.allinbox").count() == 0:
            pg.click(f'[data-fold="{Q_PAID}"]'); time.sleep(0.3)
        det_p = in_card(pg, Q_PAID, "[data-optres]")
        if det_p.count() and not det_p.evaluate("e => e.open"):
            det_p.locator("summary").click(); time.sleep(0.2)
        in_card(pg, Q_PAID, "[data-optimport]").fill(res_url); time.sleep(0.6)
        res_box = in_card(pg, Q_PAID, "[data-optresult]")
        if res_box.count() == 0:
            in_card(pg, Q_PAID, "[data-optload]").click(); time.sleep(0.4)
            res_box = in_card(pg, Q_PAID, "[data-optresult]")
        ktxt = in_card(pg, Q_PAID, ".optbox").inner_text().replace("\n", " ") if res_box.count() else ""
        check("K1 결과 링크 붙여넣기 → 선택 내역·금액 반영",
              res_box.count() == 1 and "고객A 님 선택" in ktxt and "세로결 라인타공" in ktxt
              and "시창 600×800" in ktxt and "3,440,000원" in ktxt, ktxt[:160])
        in_card(pg, Q_PAID, "[data-allincopy]").click(); time.sleep(0.3)
        link3 = pg.evaluate("() => window.__lastCopy || ''")
        check("K2 제작 요청 결과가 있으면 올인원 링크에 &r= 자동 포함",
              "&r=" in link3 and "&c=" in link3, f"길이 {len(link3)}")

        # ================= L) 입금 확인 전 링크 =================
        pg.select_option(f'[data-cid="{Q_PAID}"] [data-af="dep"]', "0"); time.sleep(0.5)
        in_card(pg, Q_PAID, "[data-allincopy]").click(); time.sleep(0.3)
        link4 = pg.evaluate("() => window.__lastCopy || ''")
        dec4 = pg.evaluate("(l) => { const c = new URL(l).searchParams.get('c'); const d = BEOOption.decode(c); return d ? d.contract : null; }", link4)
        check("L1 입금 확인 전으로 바꾸면 ?c= dep=0 · dd 없음", dec4 and dec4.get("dep") == 0 and dec4.get("dd") == "", json.dumps({k: (dec4 or {}).get(k) for k in ("dep", "dd")}))
        ctx4, pg4, rec4 = new_page(browser, 390, 844)
        pg4.goto(link4, wait_until="load"); time.sleep(0.4)
        pg4.fill("#p4", CASE_P4); pg4.click("#p4go"); time.sleep(1.0)
        spec4 = pg4.inner_text("#aiSpec").replace("\n", " ")
        check("L2 상단 배지 = 입금 확인 전 · 계약금 입금 계좌 안내",
              "입금 확인 전" in spec4 and "계약금 입금 계좌" in pg4.inner_text("#aiAcct")
              and pg4.get_attribute("#aiPayBadge", "class").find("wait") >= 0, spec4[:120])
        check("L3 계약금 입금 확인 전 — 옵션 잠금(모듈 미탑재 · 안내 문구)",
              pg4.locator("#aiOptLock").is_visible() and "계약금 입금 확인 후 옵션을 고를 수 있습니다." in pg4.inner_text("#aiOptLock")
              and pg4.evaluate("() => document.getElementById('aiOptMount').hidden")
              and pg4.locator("#aiOptMount .ai").count() == 0)
        tl6 = pg4.inner_text("#aiTimeline").replace("\n", " ")
        check("L4 타임라인 — 입금 확인 전 · 입금 확인 후 · 입금 확인 후", tl6.count("입금 확인 후") == 2 and "입금 확인 전" in tl6, tl6[:160])
        check("L5 입금 확인 전 페이지 오류 0 · 넘침 0",
              overflow(pg4) == 0 and not rec4["console"] and not rec4["pageerror"], str(rec4["console"][:2]))
        pg4.locator("#aiOptLock").scroll_into_view_if_needed(); time.sleep(0.3)
        pg4.screenshot(path=shot("08_client_390_unpaid_locked.png"))

        # ================= M) 구형 케어 링크 하위 호환 =================
        ctx5, pg5, rec5 = new_page(browser, 390, 844)
        pg5.goto(base + "care-beta.html?token=" + TOKEN_PAID, wait_until="load"); time.sleep(0.4)
        pg5.fill("#p4", CASE_P4); pg5.click("#p4go"); time.sleep(1.0)
        check("M1 구형 care-beta.html?token= 만 → 예전 화면 그대로 (오류 0 · 넘침 0)",
              overflow(pg5) == 0 and not rec5["console"] and not rec5["pageerror"], str(rec5["console"][:2]))
        check("M2 구형 — 요약 카드 표시 · 올인원 영역(사양 카드·옵션·타임라인) 숨김",
              pg5.evaluate("() => !document.getElementById('summaryBox').hidden")
              and pg5.evaluate("() => document.getElementById('aiSpec').hidden")
              and pg5.evaluate("() => document.getElementById('aiOptSec').hidden")
              and pg5.evaluate("() => document.getElementById('aiTimeline').hidden"))
        h1_5 = pg5.evaluate("() => document.getElementById('heroName').textContent")
        check("M3 구형 제목 = '고객A 님의 방음부스' · 기존 3D CTA 유지",
              h1_5.strip() == CASE_NAME + " 님의 방음부스"
              and pg5.evaluate("() => !document.getElementById('link3d').hidden"), h1_5)
        pg5.screenshot(path=shot("09_client_390_legacy_token.png"))

        # ================= N) 360 · 1440 =================
        for (w, h, tag) in ((360, 800, "360"), (1440, 900, "1440")):
            cw, pw, rw = new_page(browser, w, h)
            pw.goto(link, wait_until="load"); time.sleep(0.4)
            pw.fill("#p4", CASE_P4); pw.click("#p4go"); time.sleep(1.0)
            okn = pw.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'")
            small = small_targets(pw, ".ai button, .aibar button, .ai a, .ai input, .ai textarea, #aiAcctCopy") if w == 360 else []
            check(f"N1 {tag} 올인원 열림 · 가로 넘침 0 · 오류 0" + (" · 터치 44px 미만 0개" if w == 360 else ""),
                  okn and overflow(pw) == 0 and not rw["console"] and not rw["pageerror"] and (w != 360 or len(small) == 0),
                  f"overflow={overflow(pw)} small={small[:4]} err={rw['console'][:2]}")
            pw.screenshot(path=shot(f"10_client_{tag}_top.png"))
            if w == 360:
                pw.locator("#aiPv").scroll_into_view_if_needed(); time.sleep(0.3)
                pw.screenshot(path=shot("10_client_360_preview.png"))
            cw.close()

        # 390 터치 영역
        pg2.bring_to_front()
        small390 = small_targets(pg2, ".ai button, .aibar button, .ai a, .ai input, .ai textarea, #aiAcctCopy")
        check("N2 390 열린 화면 터치 44px 미만 0개", len(small390) == 0, str(small390[:5]))

        browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
