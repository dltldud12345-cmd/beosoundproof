#!/usr/bin/env python3
"""고객케어 견적서 · 고객용 클린 도면(A-101) · 확정 PDF 통합 검수 (2026-12-27).

대표 지시 #52569 · #52582 · #52601 · #52615.
로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인한다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · care_admin · get_customer_care)는 전부 route 에서 가로채 모의 응답한다.
저장소·캡처에 실명을 남기지 않도록 고객명은 전부 가명 `고객A`(금액도 예시값 3,200,000원)다.

  A) blueprint.html 고객용 클린 모드 ?client=1(?embed=1) — 관리자 키 없이 A-101 벽체 평면도만
     · 외경/실사용 내경/벽체 두께/문 위치·문 폭 600·열림·경첩/시창/라인타공/조명/표제란(고객A·날짜·축척)
     · 제작용 재단·부재·프레임·발주 정보 비노출(재단·부재·피스·발주·자투리·DXF·산출표 0)
     · 기본 관리자/제작 도면 모드(client=1 없음) 100% 그대로 — 게이트·A-101~A-104B·panel·dw=600
     · 고객 모드는 관리자 저장값(localStorage)을 읽지도 쓰지도 않는다
  B) care-beta.html 390 (계약 링크 ?c=)
     · 상단 문서 바 「견적서 보기 · PDF 저장」 → BEO ATELIER 공식 견적서 모달
       (공급가액 2,909,091 · 부가세 290,909 · 총액 3,200,000 · 계약금 640,000 · 잔금 2,560,000 ·
        문 폭 600 ㎜ · 기업은행 301-115608-04-019 · 유의사항 · 인쇄/PDF)
     · 「도면 · 배치」 단순 SVG → 고객용 클린 A-101 미리보기(iframe) + 「정식 고객용 도면 크게 보기 ↗」
       링크에 blueprint.html?client=1&dw=600&cu=고객A 포함
     · 인쇄 미디어: 견적서만 A4 210mm 로 출력(페이지 본문 숨김)
  C) care-beta.html 결과 링크 ?r= — 결제·증빙 「계좌입금 · 세금계산서 (베오상사)」 견적서 반영
  D) 구형 ?token= 링크 — 예전 화면 그대로(문서 바·클린 도면·견적서 없음)
  E) care-admin.html 390 「확정 PDF 바로 만들기」
     · 최신 BEO ATELIER 견적서 양식 · 문 폭 600 · 올인원 정본 값 일치 · 고객용 클린 도면 링크 dw=600
     · 구형 「확정 사양 확인서」 0 · 고객 선택 결과(?r=) · 결제·증빙 · 추가 옵션 금액 반영
  F) 360×800 가로 넘침 0 · 콘솔/JS 오류 0 · 견적서 바 터치 44px+

스크린샷(/workspace/shots/care-docs-20261227): beta_quote_pdf_390.png · beta_blueprint_btn_390.png ·
  admin_pdf_390.png · beta_client_blueprint_390.png

사용:
    python3 scripts/verify-care-docs-20261227.py --shots /workspace/shots/care-docs-20261227
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from urllib.parse import unquote, urlparse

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
PORT = int(os.environ.get("BEO_CARE_DOCS_PORT", "8899"))
SHOTS_DEFAULT = "/workspace/shots/care-docs-20261227"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"
CASE_P4 = "0000"
TOKEN_PAID = "b" * 32
ACCOUNT_NO = "기업은행 301-115608-04-019"
CONTRACT_ID = "20261225-BBBB22"

Q_PAID = "bbbb2222-3333-4444-5555-666677778888"

SIM_SPEC = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "maple", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "center", "hg": "right", "fl": "oak",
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

# ?c= 계약 코드 — 슈퍼싱글 플러스 · 1,300 × 2,000 × 외고 1,750 · 문 폭 600 · 총액 3,200,000(부가세 포함)
CONTRACT = {
    "v": 1, "t": "c", "id": CONTRACT_ID, "n": CASE_NAME, "g": "plus",
    "w": 1300, "d": 2000, "h": 1750, "amt": 3200000, "dw": 600,
    "dep": 1, "dd": "2026-12-25", "dp": 640000, "bl": 2560000,
    "nt": "현장 실측 기준 외고 1,750 · 문 폭 600", "m": "",
    "i": {"win": "600x800", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
}
# ?r= 결과 코드 — 시창 600×800(계약 포함) · 계좌입금 · 세금계산서(베오상사)
SEL_RESULT = {
    "fin": "off", "ab": "beige", "low": "charcoal", "sl": "maple", "sf": "back", "s2": 0, "sf2": "",
    "win": "600x800", "wp": "right", "pr": "none", "fl": "oak", "li": "cob4000", "lt": "4000",
    "fm": 0, "fv": 0, "cq": [], "rq": "", "pay": "bank", "rcpt": "tax", "rcptNote": "베오상사",
}
RESULT = dict(CONTRACT, t="r", s=SEL_RESULT, at="2026-12-27")


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


CODE_CONTRACT = b64u(CONTRACT)
CODE_RESULT = b64u(RESULT)

# care-admin 모의 카드 — 문 폭 600(고객 메모 줄) · 입금 확인 완료(예약확정)
MOCK_QUOTES = [
    {
        "id": Q_PAID,
        "customer_name": CASE_NAME,
        "customer_phone": CASE_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
        "from_region": "신규설치", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted",
        "created_at": "2026-12-25T05:10:00+00:00",
        "updated_at": "2026-12-27T09:15:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                 "[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 640,000\n"
                 "[결제·증빙] 계좌입금\n[제작]출고\n[문] 정면 · 우경첩 · 우측 구석\n"
                 "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False) + "\n"
                 "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600"),
        "photos": [],
    },
]

FORBIDDEN_CLIENT = ["재단", "부재", "피스", "발주", "자투리", "DXF", "산출표", "알판", "A-102", "A-103", "A-104"]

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
            payload = {}
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                pass
            last = urlparse(u).path.rsplit("/", 1)[-1]
            act = payload.get("p_action")
            if last == "relocation_admin":
                data = {"ok": True, "quotes": MOCK_QUOTES} if act == "list" else {"ok": True, "id": (payload.get("p_payload") or {}).get("id", "")}
                rec["supabase"].append("relocation_admin:" + str(act))
            elif last == "market_admin":
                data = {"ok": True, "listings": [], "inquiries": []}
            elif last == "care_admin":
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": Q_PAID, "token": TOKEN_PAID, "token_at": "2026-12-25T06:00:00+00:00",
                        "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0, "last_inquiry_at": None,
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                rec["supabase"].append("care_admin:" + str(act))
            elif last == "get_customer_care":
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
                rec["supabase"].append("get_customer_care")
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); localStorage.setItem('beo_market_admin_key', 'test-admin-key'); } catch (e) {}
"""


def new_page(browser, vw=390, vh=844, init_js=None):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    if init_js:
        ctx.add_init_script(init_js)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_route(rec))
    return ctx, page, rec


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def bp_client_url(base, query):
    return base + "blueprint.html?" + query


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

        # ================= A) blueprint.html 고객용 클린 모드 =================
        client_q = ("w=1300&d=2000&h=1750&gr=plus&dw=600&ds=front&da=center&hg=right"
                    "&bb=%EC%97%B0%EB%B2%A0%EC%9D%B4%EC%A7%80&sl=%EB%A9%94%EC%9D%B4%ED%94%8C"
                    "&fl=%EB%A9%9C%EB%A1%9C%EC%9A%B0%20%EC%98%A4%ED%81%AC&lf=back&lm=cob&ws=600x800&wc=1&wn=right"
                    "&client=1&cu=%EA%B3%A0%EA%B0%9DA&dt=2026-12-27&from=care")
        # 키 없는 컨텍스트(실제 고객과 같은 상태)
        ctxA, pgA, recA = new_page(browser, 390, 844)
        pgA.goto(bp_client_url(base, client_q), wait_until="load")
        pgA.wait_for_function("() => document.querySelector('svg[data-bp-client-sheet]')", timeout=12000)
        time.sleep(0.4)
        infoA = pgA.evaluate("""() => {
          const svg = document.querySelector('svg[data-bp-client-sheet]');
          const cs = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e).display : 'missing'; };
          return {
            gate: cs('#gate'), panel: cs('#panel'), topbar: cs('.topbar'), head: cs('#clientHead'),
            sheets: document.querySelectorAll('.sheet-wrap').length,
            clientFlag: document.documentElement.getAttribute('data-bp-client'),
            txt: svg ? svg.textContent.replace(/\\s+/g, ' ') : '',
            doc: document.body.innerText.replace(/\\s+/g, ' '),
            html: document.documentElement.outerHTML,
            dw: window.__bp ? window.__bp.dw : null,
            W: window.__bp ? window.__bp.W : null,
            vw: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          };
        }""")
        check("A1 고객 모드(client=1) — 관리자 키 없이 게이트 해제 · A-101 한 장만 · 설정 패널/상단바 숨김",
              infoA["gate"] == "none" and infoA["panel"] == "none" and infoA["topbar"] == "none"
              and infoA["sheets"] == 1 and infoA["clientFlag"] == "1",
              f"gate={infoA['gate']} panel={infoA['panel']} topbar={infoA['topbar']} sheets={infoA['sheets']}")
        need = ["A-101", "벽체 평면도", "1,300 × 2,000 × 외고 1,750 ㎜", "문 폭 600 ㎜", "실사용 내경",
                "1,080 × 1,670 ㎜", "벽체 110", "220 · 2중", "문 600", "우경첩", "시창", "600 × 800",
                "라인타공", "메이플 · 뒷면", "COB 매립등 2구", "중앙등", "고객A", "A-101 벽체 평면도", "1 : "]
        miss = [x for x in need if x not in infoA["txt"]]
        check("A2 고객용 A-101 정보 — 외경·내경·벽체 두께·문 600·경첩·시창·라인타공·조명·표제란(고객A·축척)",
              len(miss) == 0, f"missing={miss}" if miss else "")
        bad = [x for x in FORBIDDEN_CLIENT if x in infoA["txt"] or x in infoA["doc"]]
        check("A3 제작·공장 정보 비노출 — 재단·부재·피스·발주·자투리·DXF·산출표·A-102~104 0건",
              len(bad) == 0, f"found={bad}")
        check("A4 고객 모드 390 — 가로 넘침 0 · JS 오류 0",
              infoA["vw"] == 0 and not recA["pageerror"] and not recA["console"],
              f"vw={infoA['vw']} err={recA['pageerror'][:2]} {recA['console'][:2]}")
        check("A5 고객 모드 단독 열기 — 고객용 머리말 + 「인쇄 · PDF 저장」 버튼 표시",
              infoA["head"] == "block" and pgA.locator("#clientPrint").count() == 1)
        pgA.screenshot(path=shot("blueprint_client_390_full.png"), full_page=True)
        pgA.close(); ctxA.close()

        # A6 embed=1 — 머리말까지 숨김(미리보기 iframe 전용)
        ctxA2, pgA2, recA2 = new_page(browser, 390, 844)
        pgA2.goto(bp_client_url(base, client_q + "&embed=1"), wait_until="load")
        pgA2.wait_for_function("() => document.querySelector('svg[data-bp-client-sheet]')", timeout=12000)
        time.sleep(0.3)
        head_disp = pgA2.evaluate("getComputedStyle(document.getElementById('clientHead')).display")
        check("A6 embed=1 — 머리말 숨김(문서만) · 가로 넘침 0", head_disp == "none" and overflow(pgA2) == 0, head_disp)
        pgA2.close(); ctxA2.close()

        # A7 저장값 무시 — 관리자 저장값(W=2400 double)이 있어도 고객 모드는 링크 값만 쓴다
        seed = "try{ localStorage.setItem('beo-blueprint', JSON.stringify({W:2400,D:2400,H:2280,grade:'double',doorW:800})); }catch(e){}"
        ctxA3, pgA3, recA3 = new_page(browser, 390, 844, init_js=seed)
        pgA3.goto(bp_client_url(base, client_q), wait_until="load")
        pgA3.wait_for_function("() => document.querySelector('svg[data-bp-client-sheet]')", timeout=12000)
        time.sleep(0.3)
        d3 = pgA3.evaluate("""() => ({ W: window.__bp.W, g: window.__bp.grade,
            stored: JSON.parse(localStorage.getItem('beo-blueprint') || 'null') })""")
        check("A7 고객 모드 — 관리자 저장값(2400·double)을 읽지도 쓰지도 않음 (링크 값 1,300·plus 유지)",
              d3["W"] == 1300 and d3["g"] == "plus" and d3["stored"] and d3["stored"]["W"] == 2400 and d3["stored"]["grade"] == "double",
              json.dumps(d3, ensure_ascii=False))
        pgA3.close(); ctxA3.close()

        # A8 기본 관리자/제작 도면 모드 회귀 0 — client=1 없음
        ctxA4, pgA4, recA4 = new_page(browser, 390, 844)
        pgA4.goto(base + "blueprint.html?w=1300&d=2000&h=1750&gr=plus&dw=600&from=admin", wait_until="load")
        time.sleep(0.6)
        g_nokey = pgA4.evaluate("getComputedStyle(document.getElementById('gate')).display")
        check("A8 기본 도면(키 없음) — 관리자 키 게이트 그대로 표시 (고객 모드 아님)",
              g_nokey != "none" and pgA4.locator("svg[data-bp-client-sheet]").count() == 0, g_nokey)
        pgA4.close(); ctxA4.close()

        ctxA5, pgA5, recA5 = new_page(browser, 390, 844, init_js=INIT_JS)
        pgA5.goto(base + "blueprint.html?w=1300&d=2000&h=1750&gr=plus&dw=600&from=admin", wait_until="load")
        pgA5.wait_for_function("() => window.__bp && document.querySelector('#sheets .sheet-wrap')", timeout=15000)
        time.sleep(0.4)
        info5 = pgA5.evaluate("""() => {
          const t = document.querySelector('#sheets').textContent;
          return { sheetCount: document.querySelectorAll('#sheets .sheet-wrap').length,
            hasPlan: t.indexOf('A-101') >= 0, hasEle: t.indexOf('A-103') >= 0, hasFlr: t.indexOf('A-102') >= 0,
            hasTbl: t.indexOf('A-104') >= 0 && t.indexOf('재단 치수표') >= 0, hasBom: t.indexOf('A-104B') >= 0 || t.indexOf('자재 산출표') >= 0,
            client: document.querySelectorAll('svg[data-bp-client-sheet]').length,
            panel: getComputedStyle(document.getElementById('panel')).display,
            topbar: getComputedStyle(document.querySelector('.topbar')).display,
            dw: window.__bp.dw, gate: getComputedStyle(document.getElementById('gate')).display, en: !!window.__bp };
        }""")
        check("A9 기본 관리자 도면 — 게이트 해제 후 A-101~A-104B 발주·재단표 포함 전체 도면 + panel·상단바 (회귀 0)",
              info5["en"] and info5["gate"] == "none" and info5["panel"] != "none" and info5["topbar"] != "none"
              and info5["hasPlan"] and info5["hasEle"] and info5["hasFlr"] and info5["hasTbl"] and info5["hasBom"]
              and info5["client"] == 0 and info5["sheetCount"] >= 4 and info5["dw"] == 600,
              json.dumps(info5, ensure_ascii=False)[:260])
        pgA5.close(); ctxA5.close()

        # ================= B) care-beta 390 (?c= 계약 링크) =================
        ctxB, pgB, recB = new_page(browser, 390, 844)
        pgB.goto(base + f"care-beta.html?token={TOKEN_PAID}&c={CODE_CONTRACT}&p4={CASE_P4}", wait_until="load")
        pgB.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
        time.sleep(1.0)
        check("B1 올인원 페이지 열림 — 오류 0 · 390 넘침 0",
              overflow(pgB) == 0 and not recB["console"] and not recB["pageerror"],
              f"overflow={overflow(pgB)} err={recB['console'][:2]} {recB['pageerror'][:2]}")
        check("B2 상단 문서 바 — 「견적서 보기 · PDF 저장」 버튼 표시",
              pgB.locator("#aiDocBar").is_visible() and "견적서 보기 · PDF 저장" in pgB.inner_text("#btnQuote"))
        b3 = pgB.evaluate("""() => {
          const fr = document.getElementById('planFrame');
          return { hasFrame: !!fr, src: fr ? (fr.getAttribute('src') || fr.getAttribute('data-src') || '') : '', cls: document.getElementById('planBox').className,
                   linkHref: document.getElementById('linkBlueprint').getAttribute('href') || '',
                   linkHidden: document.getElementById('linkBlueprint').hidden,
                   linkTxt: document.getElementById('linkBlueprint').textContent.replace(/\\s+/g, ' ').trim(),
                   sr: document.getElementById('planSr') ? document.getElementById('planSr').textContent : '',
                   planTxt: document.getElementById('planBox').innerText.replace(/\\s+/g, ' ') };
        }""")
        check("B3 도면·배치 — 단순 SVG 대신 고객용 클린 A-101 iframe (client=1 · embed=1 · dw=600)",
              b3["hasFrame"] and "blueprint.html" in b3["src"] and "client=1" in b3["src"] and "embed=1" in b3["src"]
              and "dw=600" in b3["src"] and "client-bp" in b3["cls"], b3["src"][:130])
        check("B4 「정식 고객용 도면 크게 보기 ↗」 링크 — blueprint.html?client=1 · dw=600 · cu=고객A (embed 없음)",
              (not b3["linkHidden"]) and "정식 고객용 도면 크게 보기" in b3["linkTxt"]
              and "blueprint.html?" in b3["linkHref"] and "client=1" in b3["linkHref"] and "dw=600" in b3["linkHref"]
              and "cu=%EA%B3%A0%EA%B0%9DA" in b3["linkHref"] and "embed=1" not in b3["linkHref"],
              b3["linkHref"][:150])
        # 2026-12-30 — 도면 iframe 지연 로드: 3D 준비(beo:3d-ready)·도면 영역 진입·15초 안전망 중 먼저 오는 때에 받습니다.
        # 도면 영역을 화면 안으로 스크롤해 로드를 깨운 뒤 iframe 이 붙기를 기다립니다.
        pgB.locator(".plan").scroll_into_view_if_needed(); time.sleep(0.2)
        fr = None
        for _ in range(60):
            fr = pgB.frame(url=lambda u: "blueprint.html" in u)
            if fr: break
            time.sleep(0.25)
        fr_ok = False
        fr_txt = ""
        if fr:
            try:
                fr.wait_for_selector("svg[data-bp-client-sheet]", timeout=8000)
                fr_txt = fr.evaluate("() => document.querySelector('svg[data-bp-client-sheet]').textContent.replace(/\\s+/g,' ')")
                fr_gate = fr.evaluate("() => getComputedStyle(document.getElementById('gate')).display")
                fr_ok = (fr_gate == "none") and ("A-101" in fr_txt) and ("문 600" in fr_txt) and ("1,300" in fr_txt) and ("고객A" in fr_txt)
                fr_bad = [x for x in FORBIDDEN_CLIENT if x in fr_txt]
            except Exception as e:
                fr_ok = False
                fr_bad = [str(e)]
        else:
            fr_bad = ["no frame"]
        check("B5 미리보기 iframe — 고객용 클린 A-101(문 600 · 고객A) 실제 렌더 · 제작 정보 0건 · 게이트 없음",
              fr_ok and not fr_bad, f"bad={fr_bad} txt={fr_txt[:80]}")
        check("B6 접근성 캡션 — 외경 1,300 · 도어 600 (구형 텍스트 검사 호환)", "1,300" in b3["planTxt"] and "도어 600" in b3["planTxt"],
              b3["planTxt"][:90])
        pgB.locator(".plan").scroll_into_view_if_needed(); time.sleep(0.4)
        pgB.screenshot(path=shot("beta_blueprint_btn_390.png"))
        try:
            pgB.locator("#planFrame").screenshot(path=shot("beta_client_blueprint_390.png"))
        except Exception:
            pgB.screenshot(path=shot("beta_client_blueprint_390.png"))

        # --- 견적서 모달 ---
        pgB.locator("#btnQuote").scroll_into_view_if_needed(); time.sleep(0.2)
        touch_btn = pgB.evaluate("() => document.getElementById('btnQuote').getBoundingClientRect().height")
        pgB.click("#btnQuote"); time.sleep(0.5)
        qtxt = pgB.inner_text("#quoteSheet").replace("\n", " ").replace("\t", " ")
        check("B7 견적서 모달 열기 — BEO ATELIER 공식 견적서 양식 · 계약번호·고객A",
              pgB.locator("#quoteModal").is_visible() and "BEO ATELIER" in qtxt and "QUOTATION" in qtxt
              and "견 적 서" in qtxt and CONTRACT_ID in qtxt and CASE_NAME in qtxt, qtxt[:100])
        need_q = ["방음부스 제작", "슈퍼싱글 플러스", "1,300 × 2,000 × 1,750 ㎜", "문 폭 600 ㎜", "실사용 내경 1,080 × 1,670 ㎜",
                  "공급가액", "2,909,091 원", "부가세 (10%)", "290,909 원", "총 견적 금액", "3,200,000 원",
                  "계약금", "640,000 원", "잔금", "2,560,000 원", ACCOUNT_NO, "예금주 이시영 (베오방음)",
                  "유의사항", "유효기간은 작성일로부터 7일", "2027. 1. 5. (화) 오전", "현장 실측 기준 외고 1,750 · 문 폭 600"]
        miss_q = [x for x in need_q if x not in qtxt]
        check("B8 견적서 내용 — 공급가/부가세/총액/계약금/잔금 · 문 폭 600 · 계좌 · 유의사항 · 설치일 · 특이사항",
              len(miss_q) == 0, f"missing={miss_q}" if miss_q else "")
        qlinks = pgB.eval_on_selector_all("#quoteSheet a", "els => els.map(e => e.getAttribute('href'))")
        bp_q = [u for u in qlinks if u and "blueprint.html" in u]
        check("B9 견적서 안 도면 링크 — blueprint.html?client=1&dw=600",
              bool(bp_q) and "client=1" in bp_q[0] and "dw=600" in bp_q[0], (bp_q[0][:120] if bp_q else "none"))
        qov = pgB.evaluate("""() => { const sc = document.getElementById('qmScroll'); const sh = document.querySelector('#quoteSheet .atq-sheet');
            return { sc: sc.scrollWidth - sc.clientWidth, shW: Math.round(sh.getBoundingClientRect().width),
                     doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                     barH: [document.getElementById('qmClose').getBoundingClientRect().height, document.getElementById('qmPrint').getBoundingClientRect().height] }; }""")
        check("B10 견적서 모달 390 — 가로 넘침 0 · 닫기/인쇄 버튼 44px 이상",
              qov["sc"] <= 0 and qov["shW"] <= 390 and qov["doc"] == 0 and min(qov["barH"]) >= 43.5
              and touch_btn >= 43.5, json.dumps(qov, ensure_ascii=False))
        pgB.screenshot(path=shot("beta_quote_pdf_390.png"))
        # 인쇄 미디어 — 본문 숨기고 견적서만 A4 210mm
        pgB.emulate_media(media="print"); time.sleep(0.25)
        pr = pgB.evaluate("""() => { const main = document.querySelector('main.wrap'); const sheet = document.querySelector('#quoteSheet .atq-sheet');
            const bar = document.querySelector('#quoteModal .qm-bar');
            return { main: getComputedStyle(main).display, bar: getComputedStyle(bar).display,
                     sheetDisp: getComputedStyle(sheet).display, sheetW: Math.round(sheet.getBoundingClientRect().width) }; }""")
        check("B11 인쇄(print) — 페이지 본문·바 숨김 · 견적서만 A4 폭(~794px) 출력",
              pr["main"] == "none" and pr["bar"] == "none" and pr["sheetDisp"] != "none" and 740 <= pr["sheetW"] <= 800,
              json.dumps(pr, ensure_ascii=False))
        pgB.emulate_media(media="screen"); time.sleep(0.2)
        pgB.click("#qmClose"); time.sleep(0.3)
        check("B12 견적서 닫기 — 모달 숨김 · 본문 복귀", pgB.evaluate("document.getElementById('quoteModal').hidden") and pgB.locator("#aiSpec").is_visible())
        check("B13 390 페이지 오류 0 · 콘솔 오류 0", not recB["pageerror"] and not recB["console"],
              f"{recB['pageerror'][:2]} {recB['console'][:2]}")
        pgB.close(); ctxB.close()

        # ================= C) care-beta ?r= 결과 링크 (결제·증빙) =================
        ctxC, pgC, recC = new_page(browser, 390, 844)
        pgC.goto(base + f"care-beta.html?token={TOKEN_PAID}&r={CODE_RESULT}&p4={CASE_P4}", wait_until="load")
        pgC.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
        time.sleep(0.8)
        pgC.click("#btnQuote"); time.sleep(0.5)
        ctxt = pgC.inner_text("#quoteSheet").replace("\n", " ").replace("\t", " ")
        check("C1 결과 링크(?r=) 견적서 — 결제 방법·증빙 「계좌입금 · 세금계산서 (베오상사)」 반영",
              "계좌입금 · 세금계산서 (베오상사)" in ctxt and "결제 방법 · 증빙" in ctxt, ctxt[ctxt.find("결제 방법") if "결제 방법" in ctxt else 0:][:80])
        check("C2 결과 링크 견적서 — 선택 옵션(시창 600×800 · 우측 벽 계약 포함) · 총액 3,200,000원 유지",
              "시창" in ctxt and "600×800 · 우측 벽 (계약 포함)" in ctxt and "3,200,000 원" in ctxt and "2,909,091 원" in ctxt,
              ctxt[:90])
        pgC.screenshot(path=shot("beta_quote_result_390.png"))
        pgC.close(); ctxC.close()

        # ================= D) 구형 ?token= 링크 — 예전 화면 그대로 =================
        ctxD, pgD, recD = new_page(browser, 390, 844)
        pgD.goto(base + f"care-beta.html?token={TOKEN_PAID}&p4={CASE_P4}", wait_until="load")
        pgD.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
        time.sleep(0.5)
        d_info = pgD.evaluate("""() => ({ doc: document.getElementById('aiDocBar').hidden, bp: document.getElementById('linkBlueprint').hidden,
            frame: !!document.getElementById('planFrame'), svg: !!document.querySelector('#planBox svg'),
            allin: !document.getElementById('aiSpec').hidden, title: document.getElementById('heroName').textContent })""")
        check("D1 구형 토큰 링크 — 문서 바·클린 도면 링크 숨김 · 예전 단순 SVG 유지(하위 호환 100%)",
              d_info["doc"] and d_info["bp"] and (not d_info["frame"]) and d_info["svg"] and (not d_info["allin"]),
              json.dumps(d_info, ensure_ascii=False))
        check("D2 구형 링크 오류 0 · 390 넘침 0", overflow(pgD) == 0 and not recD["console"] and not recD["pageerror"])
        pgD.close(); ctxD.close()

        # ================= E) care-admin 390 확정 PDF =================
        ctxE, pgE, recE = new_page(browser, 390, 844, init_js=INIT_JS)
        pgE.goto(base + "care-admin.html?id=" + Q_PAID, wait_until="load")
        pgE.wait_for_selector("article.cust", timeout=9000); time.sleep(0.4)
        pgE.click(f'[data-pdf="{Q_PAID}"]'); time.sleep(0.7)
        ptxt = pgE.inner_text("#pdfSheet").replace("\n", " ").replace("\t", " ")
        check("E1 확정 PDF 열림 — 최신 BEO ATELIER 견적서 양식(구형 「확정 사양 확인서」 0)",
              pgE.locator("#pdfveil").is_visible() and "BEO ATELIER" in ptxt and "QUOTATION" in ptxt and "견 적 서" in ptxt
              and "확정 사양 확인서" not in ptxt and "FINAL SPECIFICATION" not in ptxt, ptxt[:100])
        need_e = [CASE_NAME, "방음부스 제작", "1,300 × 2,000 × 1,750 ㎜", "문 폭 600 ㎜", "3,200,000 원",
                  "공급가액", "2,909,091 원", "부가세 (10%)", "290,909 원", "계약금", "640,000 원", "잔금", "2,560,000 원",
                  ACCOUNT_NO, "입금 확인 완료", "유의사항", "2027. 1. 5 (화) 오전"]
        miss_e = [x for x in need_e if x not in ptxt]
        check("E2 확정 PDF 값 — 올인원 정본과 일치 (문 폭 600 · 총액/공급가/부가세/계약금/잔금 · 계좌 · 입금 상태)",
              len(miss_e) == 0, f"missing={miss_e}" if miss_e else "")
        elinks = pgE.eval_on_selector_all("#pdfSheet a", "els => els.map(e => e.getAttribute('href'))")
        ebp = [u for u in elinks if u and "blueprint.html" in u]
        check("E3 확정 PDF 도면 링크 — 고객용 클린 도면(blueprint.html?client=1&dw=600)",
              bool(ebp) and "client=1" in ebp[0] and "dw=600" in ebp[0], (ebp[0][:130] if ebp else "none"))
        eov = pgE.evaluate("""() => ({ doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            stage: document.getElementById('pdfStage').scrollWidth - document.getElementById('pdfStage').clientWidth,
            sheetW: Math.round(document.getElementById('pdfSheet').getBoundingClientRect().width) })""")
        check("E4 확정 PDF 390 — 가로 넘침 0 · 화면 폭에 맞춰 축소", eov["doc"] == 0 and eov["stage"] <= 0 and eov["sheetW"] <= 390,
              json.dumps(eov, ensure_ascii=False))
        check("E5 확정 PDF 오류 0 · 콘솔 오류 0", not recE["pageerror"] and not recE["console"],
              f"{recE['pageerror'][:2]} {recE['console'][:2]}")
        pgE.screenshot(path=shot("admin_pdf_390.png"))
        pgE.close(); ctxE.close()

        # E6 고객 선택 결과(?r=)가 있으면 확정 PDF에 결제·증빙·추가 옵션 금액까지 반영
        seed_res = ("try{ localStorage.setItem('beo-care-option-result-v1', JSON.stringify({%s:{code:'%s',at:'2026-12-27'}})); }catch(e){}"
                    % (json.dumps(Q_PAID), CODE_RESULT))
        ctxE2, pgE2, recE2 = new_page(browser, 390, 844, init_js=INIT_JS + seed_res)
        pgE2.goto(base + "care-admin.html?id=" + Q_PAID, wait_until="load")
        pgE2.wait_for_selector("article.cust", timeout=9000); time.sleep(0.4)
        pgE2.click(f'[data-pdf="{Q_PAID}"]'); time.sleep(0.7)
        p2 = pgE2.inner_text("#pdfSheet").replace("\n", " ").replace("\t", " ")
        # 시창 600×800 은 카드 계약에 없음 → 선택 옵션 +240,000 · 최종 3,440,000원 · 공급가 3,127,273 · 부가세 312,727
        need_e6 = ["계좌입금 · 세금계산서 (베오상사)", "결제 방법 · 증빙", "시창 600×800 · 우측 벽", "240,000 원", "3,440,000 원", "3,127,273 원", "312,727 원"]
        miss_e6 = [x for x in need_e6 if x not in p2]
        check("E6 확정 PDF — 고객 선택 결과의 결제·증빙(계좌입금 · 세금계산서 (베오상사)) · 선택 옵션 +240,000 → 3,440,000원 반영",
              len(miss_e6) == 0, f"missing={miss_e6} | {p2[:80]}")
        pgE2.close(); ctxE2.close()

        # ================= F) 360×800 =================
        ctxF, pgF, recF = new_page(browser, 360, 800)
        pgF.goto(base + f"care-beta.html?token={TOKEN_PAID}&c={CODE_CONTRACT}&p4={CASE_P4}", wait_until="load")
        pgF.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
        time.sleep(0.9)
        fr2 = pgF.frame(url=lambda u: "blueprint.html" in u)
        fr2_ok = False
        if fr2:
            try:
                fr2.wait_for_selector("svg[data-bp-client-sheet]", timeout=8000)
                fr2_ok = True
            except Exception:
                pass
        pgF.click("#btnQuote"); time.sleep(0.5)
        f_ov = pgF.evaluate("""() => ({ doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            sc: document.getElementById('qmScroll').scrollWidth - document.getElementById('qmScroll').clientWidth })""")
        pgF.screenshot(path=shot("beta_quote_pdf_360.png"))
        check("F1 360×800 care-beta — 클린 도면 렌더 · 견적서 모달 넘침 0 · 오류 0",
              fr2_ok and f_ov["doc"] == 0 and f_ov["sc"] <= 0 and not recF["console"] and not recF["pageerror"],
              f"fr={fr2_ok} ov={f_ov} err={recF['console'][:2]} {recF['pageerror'][:2]}")
        pgF.close(); ctxF.close()

        ctxG, pgG, recG = new_page(browser, 360, 800, init_js=INIT_JS)
        pgG.goto(base + "care-admin.html?id=" + Q_PAID, wait_until="load")
        pgG.wait_for_selector("article.cust", timeout=9000); time.sleep(0.4)
        pgG.click(f'[data-pdf="{Q_PAID}"]'); time.sleep(0.6)
        g_ov = pgG.evaluate("""() => ({ doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            sheetW: Math.round(document.getElementById('pdfSheet').getBoundingClientRect().width) })""")
        check("F2 360×800 care-admin 확정 PDF — 가로 넘침 0 · 축소 맞춤 · 오류 0",
              g_ov["doc"] == 0 and g_ov["sheetW"] <= 360 and not recG["console"] and not recG["pageerror"],
              json.dumps(g_ov, ensure_ascii=False))
        pgG.close(); ctxG.close()

        # G) 미리보기(?c= 만, 토큰 없음) — 견적서·클린 도면 그대로 동작 · 오류 0
        ctxH, pgH, recH = new_page(browser, 390, 844)
        pgH.goto(base + f"care-beta.html?c={CODE_CONTRACT}", wait_until="load")
        time.sleep(1.2)
        pgH.click("#btnQuote"); time.sleep(0.4)
        ht = pgH.inner_text("#quoteSheet").replace("\n", " ")
        check("G1 미리보기(?c= 만) — 문서 바·클린 도면·견적서 모달 동작 · 390 넘침 0 · 오류 0",
              pgH.locator("#planFrame").count() == 1 and "견 적 서" in ht and "3,200,000 원" in ht
              and "일정 조율 중" in ht and overflow(pgH) == 0 and not recH["console"] and not recH["pageerror"],
              f"err={recH['console'][:2]} {recH['pageerror'][:2]}")
        pgH.close(); ctxH.close()

        browser.close()

    print("\n============================================================")
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAILS:", FAIL)
    raise SystemExit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
