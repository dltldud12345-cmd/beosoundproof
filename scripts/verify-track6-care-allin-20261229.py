#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Track6 — care-admin memoWithInstall 2,000자 절단 방어 + care-allin 제작 요청 원탭 접수(sms: 폴백) 검증 — 2026-12-29.

로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(실제 DB 쓰기 0 · 가명 고객A · 010-0000-0000).
  A) 정적 검사 — care-admin.html · assets/care-allin.js (+ copy-guard --strict 0건)
  B) care-admin — 꽉 찬 2,000자 메모에서 [설치일] 승인:
     · [문] 있음(2,000자) → [동의] JSON 꼬리 보존 · [설치일] [문] 다음 줄 · 초과분은 [실측 메모] 본문에서만 자름 · ≤ 2,000자
     · [문] 없음(2,000자) → [설치일] 통째로 잘리던 엣지 수정([동의] 앞 삽입 · [동의] JSON 보존)
     · 기존 [설치일] 교체 + [BP:{…}] 메타 줄 보존 · 중복 [설치일] 0 · ≤ 2,000자
     · 짧은 메모(회귀) → 기존과 동일([문] 다음 줄 · 원문 줄 그대로)
  C) care-beta(입금 완료 · 토큰) — 제작 요청 원탭 접수(care_inquiry_submit 재사용):
     · 확인 시트에 「제작 요청 접수하기」 버튼(44px+) + sms: 문자 링크는 대체 경로로 유지
     · 최종 확인 4줄 미체크 → 차단(RPC 0 · 결과 저장 0)
     · 체크 후 1탭 → care_inquiry_submit 1회(p_token · p_phone4 · [제작 요청] 구조화 본문 ≤ 2,000자 · 선택 링크)
     · 성공 뒤에만 markRequested(): 완료 안내 · 시트 제목 · 「제작 요청 접수 완료」 버튼 · 결과 화면 전환 · 로컬 저장
     · 같은 선택 재탭 → 중복 RPC 0 · 새로고침 뒤에도 접수 완료 유지
     · 선택 수정으로 달라지면 다시 「제작 요청 접수하기」
     · 오류(too_many) → 안내 + 재시도 성공 · 미리보기(?c= · 토큰 없음) → RPC 없이 같은 완료 안내
     · 요청 메모 300자(한글) → 메시지 ≤ 2,000자 유지(링크는 요청 메모를 뺀 짧은 링크)
  D) sms: 대체 경로 — 문자 앵커 클릭만으로 「제작 요청 완료」로 기록하지 않음 · 「문자를 보냈어요」로 완료 표시
  E) care-admin — [제작 요청] 문의 표시(🛠 제작 요청 태그 · 카운트 · 자동 펼침 · 고객 카드 pill)
  F) 1280 · 390 · 360 가로 넘침 0 · 콘솔/페이지 오류 0 · copy-guard --strict 0건

사용:
    python3 scripts/verify-track6-care-allin-20261229.py --out /workspace/deliverables/2026-12-29-night-track6-care-allin/after
    python3 scripts/verify-track6-care-allin-20261229.py --root /workspace/work/track6-care-allin/before --out .../before
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
from urllib.parse import unquote

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402
import pymupdf  # noqa: E402
from pypdf import PdfReader  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)
PORT = int(os.environ.get("BEO_TRACK6_PORT", "8981"))

TOKEN = "c" * 32
P4 = "0000"
CASE_NAME = "고객A"
CID = "20261227-DEC0DE"
AGREE_OBJ = {"agree_at": "2026-12-20T10:00:00.000Z", "terms_version": "2026-12-01"}
AGREE_LINE = '[동의] {"agree_at":"2026-12-20T10:00:00.000Z","terms_version":"2026-12-01"}'

CONTRACT_PAID = {
    "id": CID, "n": CASE_NAME, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
    "ds": "front", "da": "left", "hg": "right", "df": 1,
}
CONTRACT_PAID_RQ = dict(CONTRACT_PAID, id="20261227-RQ0001")

ORDER_PAID = {
    "order_no": "BEO 2026.12.27", "name": CASE_NAME, "phone_masked": "010-****-0000",
    "created_at": "2026-12-27T09:15:15+00:00", "status": "contacted",
    "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "서울시 예시구 예시동", "floor": "", "elevator": "", "desired_date": None,
    "memo": ("[진행] 예약확정\n[문] 정면 · 우경첩 · 좌측 구석\n"
             "[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 1,600,000\n[결제·증빙] 계좌입금"),
    "sim": {}, "link_3d": "", "phone_checked": True,
}

MAKE_REQ_MSG = "\n".join([
    "[제작 요청]",
    "계약번호: " + CID,
    "고객명: " + CASE_NAME,
    "최종 금액: 3,440,000원 (부가세 포함)",
    "계약금: 1,600,000원 (기본 트림 50% 고정) · 잔금: 1,840,000원 (옵션 추가금 반영)",
    "결제·증빙: 계좌입금 · 세금계산서 (○○상사 · bill@example.com)",
    "선택 링크: https://beosoundproof.com/care-beta.html?token=" + TOKEN + "&r=AAAA",
])

PASS, FAIL, RESULTS = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:260] if detail != "" else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


STATE = {
    "quotes": [], "updates": [],
    "inquiries": [], "submit_calls": [], "submit_mode": "ok",
    "next_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "submit_at": "2026-12-29T14:40:00+00:00",
    "other_rpc": [], "reply_calls": [],
}


def reset_state():
    STATE.update({"quotes": [], "updates": [], "inquiries": [], "submit_calls": [], "submit_mode": "ok",
                  "other_rpc": [], "reply_calls": []})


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
                payload = {}
            name = u.split("/rest/v1/rpc/")[-1].split("?")[0] if "/rest/v1/rpc/" in u else ""
            if name == "get_customer_care":
                tok = str(payload.get("p_token") or "")
                p4 = str(payload.get("p_phone4") or "")
                if tok != TOKEN:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDER_PAID, "inquiries": STATE["inquiries"]}
            elif name == "care_inquiry_submit":
                STATE["submit_calls"].append(payload)
                if STATE["submit_mode"] == "too_many":
                    data = {"ok": False, "error": "too_many"}
                elif STATE["submit_mode"] == "http500":
                    route.fulfill(status=500, content_type="application/json",
                                  body=json.dumps({"message": "boom"}))
                    return
                else:
                    data = {"ok": True, "id": STATE["next_id"], "at": STATE["submit_at"]}
            elif name == "relocation_admin":
                act = payload.get("p_action")
                if act == "list":
                    data = {"ok": True, "quotes": STATE["quotes"]}
                elif act == "update":
                    STATE["updates"].append(payload.get("p_payload") or {})
                    data = {"ok": True}
                else:
                    data = {"ok": True}
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": q["id"], "token": "d" * 32, "token_at": "2026-12-28T11:05:08+00:00",
                        "phone4": True, "has_3d": False,
                        "inquiries_new": len([x for x in STATE["inquiries"] if x.get("status") == "new"]),
                        "inquiries_all": len(STATE["inquiries"]), "last_inquiry_at": "",
                    } for q in STATE["quotes"]]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": STATE["inquiries"]}
                elif act == "reply":
                    p = payload.get("p_payload") or {}
                    STATE["reply_calls"].append(p)
                    for x in STATE["inquiries"]:
                        if x.get("id") == p.get("id"):
                            x["reply"] = p.get("reply")
                            x["replied_at"] = "2026-12-29T15:00:00+00:00"
                            x["status"] = "replied"
                    data = {"ok": True}
                else:
                    data = {"ok": True}
            elif name == "price_admin":
                data = {"ok": True,
                        "base": {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200},
                        "opt": {}}
            else:
                STATE["other_rpc"].append(name)
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); } catch (e) {}
try {
  var c = navigator.clipboard;
  if (c && c.writeText) Object.defineProperty(c, 'writeText', { configurable: true, value: function (t) { window.__lastCopy = String(t); return Promise.resolve(); } });
} catch (e) {}
"""


def new_page(browser, vw=390, vh=844, ua=None):
    rec = {"console": [], "pageerror": [], "blocked": []}
    kw = {}
    if ua:
        kw["user_agent"] = ua
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR", **kw)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS)
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.route("**/*", make_route(rec))
    return ctx, pg, rec


def wait_for(fn, timeout=8.0, step=0.12):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def encode_code(browser, base, kind, cdict, pd=None):
    ctx, pg, rec = new_page(browser, 390, 844)
    pg.goto(base + "care-beta.html", wait_until="load")
    wait_for(lambda: pg.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"), 15)
    if kind == "contract":
        code = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", cdict)
    else:
        code = pg.evaluate("""([c, pd]) => {
            const cc = window.BEOOption.normalizeContract(c);
            const s = window.BEOOption.defaultSel(cc);
            if (pd) s.pd = pd;
            return window.BEOOption.encodeResult(cc, s);
        }""", [cdict, pd])
    ctx.close()
    return code


def care_load(pg, timeout=25.0):
    """care-beta 로드 — 세션에 전화 뒤 4자리가 있으면 자동 로드, 없으면 #p4 게이트를 채운다."""
    if wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 2.0):
        return True
    try:
        if pg.locator("#p4").is_visible():
            pg.fill("#p4", P4)
            pg.click("#p4go")
    except Exception:
        pass
    return wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), timeout)


# ---------------------------------------------------------------- B) 메모 절단 방어
PAD_UNIT = "현장 실측 메모 및 상담 내용 "


def full_memo(head, tail=AGREE_LINE, limit=2000):
    body = head.rstrip("\n") + " " + PAD_UNIT * 240
    room = limit - len("\n" + tail)
    return body[:room] + "\n" + tail


Q1, Q2, Q3, Q4 = ("11111111-0000-4000-8000-0000000000b1", "11111111-0000-4000-8000-0000000000b2",
                  "11111111-0000-4000-8000-0000000000b3", "11111111-0000-4000-8000-0000000000b4")
D1, D2, D3 = "2027-01-15", "2027-01-17", "2027-01-19"

HEAD_M1 = ("[구분] 신규\n[등급] 슈퍼싱글\n[규격] 1,300 × 2,000 · 외고 1,750 · 문 폭 600\n"
           "[문] 정면 · 우경첩 · 우측 구석\n[진행] 예약확정\n"
           "[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000\n"
           "[결제·증빙] 계좌입금\n[케어1] 2026-12-28 10:20\n[실측 메모]")
HEAD_M2 = HEAD_M1.replace("[문] 정면 · 우경첩 · 우측 구석\n", "")
HEAD_M4 = ("[구분] 신규\n[등급] 슈퍼싱글\n[규격] 1,300 × 2,000 · 외고 1,750 · 문 폭 600\n"
           "[문] 정면 · 우경첩 · 우측 구석\n[설치일]2027-01-01\n[진행] 예약확정\n"
           "[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000\n"
           "[결제·증빙] 계좌입금\n[케어1] 2026-12-28 10:20\n"
           '[BP:{"w":1300,"d":2000,"h":1750}]\n[실측 메모]')
MEMO_M1 = full_memo(HEAD_M1)
MEMO_M2 = full_memo(HEAD_M2)
MEMO_M3 = ("[등급] 슈퍼싱글\n[규격] 1,300 × 2,000 · 외고 1,800 · 문 폭 600\n[진행]예약확정\n"
           "[문] 정면 · 좌경첩 · 좌측 구석\n[금액]공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000\n"
           "[결제·증빙] 카드결제\n[케어1] 2026-12-28 10:20")
MEMO_M4 = full_memo(HEAD_M4)
ORIG_SMEM1 = next(x for x in MEMO_M1.split("\n") if x.startswith("[실측 메모]"))


def admin_quote(qid, memo):
    return {"id": qid, "customer_name": CASE_NAME, "customer_phone": "010-0000-0000",
            "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
            "width_mm": 1300, "depth_mm": 2000, "height_mm": 1800,
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T09:15:15.736705+00:00",
            "updated_at": "2026-12-28T13:25:08.079909+00:00", "memo": memo}


def admin_ensure_pd_box(pg, qid, rcode):
    if pg.locator('[data-optpd="%s"]' % qid).count():
        return True
    if pg.locator('[data-optres="%s"]' % qid).count() == 0:
        if pg.locator('[data-fold="%s"]' % qid).count():
            pg.click('[data-fold="%s"]' % qid)
            time.sleep(0.35)
    if pg.locator('[data-optres="%s"] summary' % qid).count():
        pg.click('[data-optres="%s"] summary' % qid)
        time.sleep(0.3)
    try:
        pg.wait_for_selector('[data-optimport="%s"]' % qid, timeout=6000)
    except Exception:
        return False
    pg.fill('[data-optimport="%s"]' % qid,
            "https://beosoundproof.com/care-beta.html?token=" + "a" * 32 + "&r=" + rcode)
    ok = wait_for(lambda: pg.locator('[data-optpd="%s"]' % qid).count() > 0, 6)
    time.sleep(0.4)
    return ok


def find_update(qid):
    for u in STATE["updates"]:
        if str(u.get("id")) == str(qid):
            return u
    return None


def agree_ok(lines):
    al = [l for l in lines if l.startswith("[동의]")]
    if len(al) != 1:
        return False, None
    try:
        return True, json.loads(al[0].replace("[동의]", "").strip())
    except Exception:
        return False, None


QP = "11111111-0000-4000-8000-0000000000p1"


def park_quote():
    memo = ("[등급] 슈퍼싱글\n[규격] 1,300 × 2,000 · 외고 1,800 · 문 폭 600\n"
            "[실측 메모] 샘플동 다락방 · 실측 1818\n[진행]예약확정\n[문] 정면 · 좌경첩 · 좌측 구석\n"
            "[금액]공급가액 3,636,364 / 부가세 363,636 / 합계 4,000,000 / 계약금 2,000,000\n"
            "[결제·증빙] 카드결제\n[케어1] 2026-12-28 10:20")
    q = admin_quote(QP, memo)
    q.update({"width_mm": 1300, "depth_mm": 2000, "height_mm": 1800,
              "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글"})
    return q


def pdf_lines(path):
    d = pymupdf.open(path)
    return [[l for l in d[i].get_text().split("\n") if l.strip()] for i in range(d.page_count)]


def pdf_geom(path):
    """페이지별 글자 텍스트(공백 제거) + 내용 경계상자(pt). 줄바꿈 1단어 차이(서브픽셀 반올림)와 무관하게 조판 지문을 비교한다."""
    d = pymupdf.open(path)
    out = []
    for i in range(d.page_count):
        txt = "".join(d[i].get_text().split())
        bl = d[i].get_text("blocks")
        xs0 = min(b[0] for b in bl) if bl else 0
        ys0 = min(b[1] for b in bl) if bl else 0
        xs1 = max(b[2] for b in bl) if bl else 0
        ys1 = max(b[3] for b in bl) if bl else 0
        out.append({"txt": txt, "bbox": [round(xs0, 1), round(ys0, 1), round(xs1, 1), round(ys1, 1)]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-29-night-track6-care-allin/raw")
    ap.add_argument("--shot-prefix", default="after")
    args = ap.parse_args()
    ROOT = os.path.abspath(args.root)
    raw_dir = os.path.join(args.out, "raw")
    os.makedirs(raw_dir, exist_ok=True)

    def shot(pg, name):
        p = os.path.join(raw_dir, args.shot_prefix + "-" + name)
        pg.screenshot(path=p)
        return p

    # ============================================================
    # A) 정적 검사
    # ============================================================
    ca = open(os.path.join(ROOT, "care-admin.html"), encoding="utf-8").read()
    cj = open(os.path.join(ROOT, "assets", "care-allin.js"), encoding="utf-8").read()

    check("A1 care-admin memoWithInstall — slice(0,2000) 단독 절단 제거 · 메타 줄 보존 로직(isMeta/MEMO_HUMAN_TAGS) · [동의] 앞 삽입",
          "return lines.join(\"\\n\").slice(0, 2000);" not in ca
          and "MEMO_HUMAN_TAGS[m[1]]" in ca and "isKey" in ca
          and "indexOf(\"[동의]\") === 0" in ca,
          "old_slice=%s" % ("return lines.join(\"\\n\").slice(0, 2000);" in ca))
    check("A2 care-allin.js — 실제 존재하는 care_inquiry_submit RPC 재사용(공개 publishable 키 · 새 API 0 · telegram 0)",
          "care_inquiry_submit" in cj and "jbqilpvxdzizumjvzgvm.supabase.co" in cj
          and "api.telegram.org" not in cj,
          "rpc=%s" % ("care_inquiry_submit" in cj))
    check("A3 care-allin.js — sms: 링크 2건(결과 화면·확인 시트)은 대체 경로로 그대로 유지",
          cj.count("'sms:01030015906?&body='") == 2 and cj.count('data-allin-sms="1"') == 2,
          "sms=%d anchor=%d" % (cj.count("'sms:01030015906?&body='"), cj.count('data-allin-sms="1"')))
    check("A4 care-allin.js — 원탭 「제작 요청 접수하기」 · [제작 요청] 태그 · 전화 뒤 4자리 세션 재사용",
          "제작 요청 접수하기" in cj and '"[제작 요청]"' in cj and "beo-care-p4:" in cj,
          "cta=%s" % ("제작 요청 접수하기" in cj))
    check("A5 care-admin.html — [제작 요청] 문의 인식(isMakeReq · 🛠 제작 요청 태그 · 카운트)",
          "isMakeReq" in ca and "🛠 제작 요청" in ca and "makeReqPending" in ca,
          "isMakeReq=%s" % ("isMakeReq" in ca))
    r = subprocess.run([sys.executable, os.path.join(HERE, "check-copy-guard.py"), "--strict"],
                       cwd=ROOT, capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""
    check("A6 copy-guard --strict 0건", r.returncode == 0, tail[:160])

    # 서버 시작
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % PORT

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # 계약 코드·결과 코드
        code_paid = encode_code(browser, base, "contract", CONTRACT_PAID)
        code_rq = encode_code(browser, base, "contract", CONTRACT_PAID_RQ)
        rcode_pd = encode_code(browser, base, "result", CONTRACT_PAID,
                               [{"d": D1, "t": "am"}, {"d": D2, "t": "pm"}, {"d": D3, "t": "any"}])

        # ============================================================
        # B) care-admin — memoWithInstall 2,000자 절단 방어
        # ============================================================
        reset_state()
        STATE["quotes"] = [admin_quote(Q1, MEMO_M1), admin_quote(Q2, MEMO_M2),
                           admin_quote(Q3, MEMO_M3), admin_quote(Q4, MEMO_M4)]
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-admin.html", wait_until="load")
        pg.wait_for_selector('[data-cid="%s"]' % Q1, timeout=10000)
        time.sleep(0.5)

        # --- M1: [문] 있음 · 꽉 찬 2,000자 ---
        ok_box = admin_ensure_pd_box(pg, Q1, rcode_pd)
        if ok_box:
            pg.click('[data-optpdok="%s:1"]' % Q1)
            wait_for(lambda: find_update(Q1) is not None, 4)
            time.sleep(0.5)
        u1 = find_update(Q1) or {}
        m1 = str(u1.get("memo") or "")
        l1 = m1.split("\n")
        at_mun = next((i for i, x in enumerate(l1) if x.startswith("[문]")), -1)
        aok1, aobj1 = agree_ok(l1)
        smem1 = next((x for x in l1 if x.startswith("[실측 메모]")), "")
        check("B1 꽉 찬 2,000자 메모([문] 있음) + [설치일] 승인 → [동의] JSON 꼬리 보존(반토막 0) · [설치일] [문] 다음 줄 · ≤2,000자",
              ok_box and bool(u1) and len(m1) <= 2000 and aok1 and aobj1 == AGREE_OBJ
              and at_mun >= 0 and l1[at_mun + 1] == "[설치일]%s 09:00" % D1
              and m1.endswith(AGREE_LINE),
              "len=%d agree=%s at=%d" % (len(m1), aok1, at_mun))
        check("B1b 메타 줄 보존 — [등급]·[규격]·[진행]·[금액]·[결제·증빙]·[케어1] 그대로 · 초과분은 일반 본문([실측 메모])에서만 자름",
              all(any(x.startswith(p) for x in l1) for p in ("[등급]", "[규격]", "[진행]", "[금액]", "[결제·증빙]", "[케어1]"))
              and 0 < (len(ORIG_SMEM1) - len(smem1)) <= 40,
              "orig_smem=%d smem=%d" % (len(ORIG_SMEM1), len(smem1)))
        pg.screenshot(path=shot(pg, "admin-memo-m1-390.png"))

        # --- M2: [문] 없음 · 꽉 찬 2,000자 ---
        ok_box = admin_ensure_pd_box(pg, Q2, rcode_pd)
        if ok_box:
            pg.click('[data-optpdok="%s:1"]' % Q2)
            wait_for(lambda: find_update(Q2) is not None, 4)
            time.sleep(0.5)
        u2 = find_update(Q2) or {}
        m2 = str(u2.get("memo") or "")
        l2 = m2.split("\n")
        aok2, aobj2 = agree_ok(l2)
        at_agree2 = next((i for i, x in enumerate(l2) if x.startswith("[동의]")), -1)
        i_tag2 = next((i for i, x in enumerate(l2) if x.startswith("[설치일]")), -1)
        check("B2 꽉 찬 2,000자 메모([문] 없음) + [설치일] 승인 → 통째로 잘리던 [설치일] 저장 · [동의] 앞 삽입 · [동의] JSON 보존 · ≤2,000자",
              ok_box and bool(u2) and len(m2) <= 2000 and aok2 and aobj2 == AGREE_OBJ
              and i_tag2 >= 0 and at_agree2 >= 0 and i_tag2 < at_agree2
              and l2[i_tag2] == "[설치일]%s 09:00" % D1,
              "len=%d tag=%d agree=%d" % (len(m2), i_tag2, at_agree2))

        # --- M3: 짧은 메모(회귀) ---
        ok_box = admin_ensure_pd_box(pg, Q3, rcode_pd)
        if ok_box:
            pg.click('[data-optpdok="%s:1"]' % Q3)
            wait_for(lambda: find_update(Q3) is not None, 4)
            time.sleep(0.5)
        u3 = find_update(Q3) or {}
        m3 = str(u3.get("memo") or "")
        l3 = m3.split("\n")
        at3 = next((i for i, x in enumerate(l3) if x.startswith("[문]")), -1)
        check("B3 짧은 메모(회귀) → 「[설치일]%s 09:00」 [문] 다음 줄 · 기존 메모 줄 그대로 · 길이 = 원문+태그" % D1,
              ok_box and bool(u3) and at3 >= 0 and l3[at3 + 1] == "[설치일]%s 09:00" % D1
              and all(x in l3 for x in MEMO_M3.split("\n"))
              and len(m3) == len(MEMO_M3) + len("[설치일]%s 09:00" % D1) + 1,
              "len=%d at=%d" % (len(m3), at3))

        # --- M4: 기존 [설치일] 교체 + [BP:…] 메타 줄 보존 ---
        ok_box = admin_ensure_pd_box(pg, Q4, rcode_pd)
        conf4 = False
        if ok_box:
            pg.click('[data-optpdok="%s:2"]' % Q4)
            time.sleep(0.45)
            conf4 = pg.locator('[data-optpd="%s"] .opt-pd-conf' % Q4).count() > 0
            if conf4:
                pg.click('[data-optpd="%s"] .opt-pd-cbtn.ok' % Q4)
                wait_for(lambda: find_update(Q4) is not None, 4)
                time.sleep(0.5)
        u4 = find_update(Q4) or {}
        m4 = str(u4.get("memo") or "")
        l4 = m4.split("\n")
        aok4, aobj4 = agree_ok(l4)
        sel4 = [x for x in l4 if x.startswith("[설치일]")]
        bp_line = '[BP:{"w":1300,"d":2000,"h":1750}]'
        check("B4 기존 [설치일] 교체 + 꽉 찬 메모 → [설치일]%s 13:00 한 줄만(중복 0) · [BP:{…}] 메타 줄 보존 · [동의] JSON 보존 · ≤2,000자" % D2,
              ok_box and conf4 and bool(u4) and len(m4) <= 2000 and aok4 and aobj4 == AGREE_OBJ
              and sel4 == ["[설치일]%s 13:00" % D2] and bp_line in l4,
              "len=%d sel=%s bp=%s" % (len(m4), sel4, bp_line in l4))

        # ============================================================
        # C) care-beta — 제작 요청 원탭 접수
        # ============================================================
        reset_state()
        STATE["submit_mode"] = "ok"
        url_c = base + "care-beta.html?token=" + TOKEN + "&c=" + code_paid
        ctx2, pg2, rec2 = new_page(browser, 390, 844)
        pg2.goto(url_c, wait_until="load")
        time.sleep(0.5)
        gate = pg2.locator("#p4").count() > 0
        if gate:
            pg2.fill("#p4", P4)
            pg2.click("#p4go")
        loaded = wait_for(lambda: pg2.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        check("C1 care-beta(입금 완료 · 토큰) 로드 · 오류 0 · 편집 화면에 sms: 링크 0건(기존 유지)",
              loaded and gate and pg2.locator('a[href^="sms:"]').count() == 0
              and not rec2["pageerror"] and not rec2["console"],
              "loaded=%s gate=%s err=%s" % (loaded, gate, rec2["pageerror"][:1] + rec2["console"][:1]))

        # 확인 시트 열기
        opened = False
        if pg2.locator("#aiBtnDone").count():
            pg2.click("#aiBtnDone")
            opened = wait_for(lambda: pg2.evaluate("!document.getElementById('aiSheet').hidden"), 6)
            time.sleep(0.4)
        sh0 = pg2.evaluate("""() => {
          const s = document.getElementById('aiSheetIn');
          if (!s) return null;
          const b = s.querySelector('[data-act="reqSubmit"]');
          const a = s.querySelector('a[data-allin-sms="1"]');
          const r = b ? b.getBoundingClientRect() : null;
          return { title: (document.getElementById('aiSheetTitle') || {}).textContent || '',
                   btn: b ? { tag: b.tagName, text: b.textContent.trim(), h: Math.round(r.height), w: Math.round(r.width),
                              disabled: b.disabled, cls: b.className } : null,
                   sms: a ? (a.getAttribute('href') || '') : null,
                   note: (s.querySelector('.aisheet-note') || {}).textContent || '',
                   order: Array.from(s.querySelectorAll('.aisheet-actions > .aibtn')).map(x => x.textContent.trim()).slice(0, 4) };
        }""")
        sms_body = unquote(sh0["sms"].split("body=", 1)[1]) if (sh0 and sh0.get("sms") and "body=" in sh0["sms"]) else ""
        check("C2 확인 시트 — 「제작 요청 접수하기」 버튼(BUTTON · 44px+ · 1순위 CTA) · sms: 링크는 대체 경로로 유지 · 안내문 갱신",
              opened and sh0 and sh0["btn"] and sh0["btn"]["tag"] == "BUTTON"
              and sh0["btn"]["text"] == "제작 요청 접수하기" and sh0["btn"]["h"] >= 44
              and sh0["sms"] and sh0["sms"].startswith("sms:01030015906?&body=")
              and "선택 링크: " in sms_body
              and "제작 요청 접수하기" in sh0["note"],
              json.dumps({"title": sh0.get("title") if sh0 else None, "btn": sh0.get("btn") if sh0 else None,
                          "sms_body": sms_body[:50]}, ensure_ascii=False)[:300])
        if pg2.locator("#aiSheetIn").count():
            try:
                pg2.locator('#aiSheetIn .aisheet-actions').scroll_into_view_if_needed()
            except Exception:
                pass
            time.sleep(0.3)
            pg2.screenshot(path=shot(pg2, "beta-sheet-390.png"))

        # 4줄 미체크 → 차단
        if pg2.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg2.click('#aiSheetIn [data-act="reqSubmit"]')
            time.sleep(0.35)
        guard = pg2.evaluate("""() => ({
            warn: !document.getElementById('aiConfWarn').hidden,
            warnTxt: (document.getElementById('aiConfWarn') || {}).textContent || '',
            lb: document.querySelectorAll('.aick.is-warn').length,
            done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s),
            sheet: !document.getElementById('aiSheet').hidden })""" % json.dumps(CID))
        check("C3 최종 확인 4줄 미체크 → 원탭 접수 차단(care_inquiry_submit 0회 · 결과 저장 0 · 안내 · 4줄 강조)",
              guard["warn"] and "4가지를 모두 확인" in guard["warnTxt"] and guard["lb"] == 4
              and not guard["done"] and guard["sheet"] and len(STATE["submit_calls"]) == 0,
              json.dumps(guard, ensure_ascii=False)[:240])

        # 4줄 체크 → 원탭 접수
        if pg2.locator('#aiFinalCheck input[data-conf]').count():
            for k in ("1", "2", "3", "4"):
                pg2.check('#aiFinalCheck input[data-conf="%s"]' % k)
            time.sleep(0.25)
        if pg2.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg2.click('#aiSheetIn [data-act="reqSubmit"]')
            wait_for(lambda: len(STATE["submit_calls"]) >= 1, 6)
            time.sleep(0.6)
        sc = STATE["submit_calls"]
        msg0 = str((sc[0] or {}).get("p_message", "")) if sc else ""
        p4_ok = bool(sc) and sc[0].get("p_token") == TOKEN and sc[0].get("p_phone4") == P4
        check("C4 「제작 요청 접수하기」 1탭 → care_inquiry_submit 1회(p_token · p_phone4) · [제작 요청] 구조화 본문 ≤ 2,000자",
              len(sc) == 1 and p4_ok and msg0.startswith("[제작 요청]")
              and ("계약번호: " + CID) in msg0 and ("고객명: " + CASE_NAME) in msg0
              and "최종 금액: 3,200,000원" in msg0 and "계약금: 1,600,000원" in msg0 and "잔금: 1,600,000원" in msg0
              and ("결제·증빙: " in msg0 or "잔금 안내: " in msg0) and "선택 링크: " in msg0 and len(msg0) <= 2000,
              json.dumps({"n": len(sc), "len": len(msg0), "head": msg0[:120]}, ensure_ascii=False))
        res1 = pg2.evaluate("""() => {
          const s = document.getElementById('aiSheetIn');
          const b = s.querySelector('[data-act="reqSubmit"]');
          const box = document.querySelector('.sms-fb');
          const done = JSON.parse(localStorage.getItem('beo-care-allin-done-v1:' + %s) || 'null');
          const reqs = Object.keys(localStorage).filter(k => k.indexOf('beo-care-req-v1:') === 0);
          return { title: (document.getElementById('aiSheetTitle') || {}).textContent || '',
                   btn: b ? b.textContent.trim() : '', cls: b ? b.className : '',
                   box: box ? box.innerText.replace(/\\s+/g, ' ').trim() : '',
                   boxVis: !!(box && !box.hidden),
                   done: !!(done && done.code), reqKeys: reqs.length };
        }""" % json.dumps(CID))
        check("C5 성공 뒤에만 요청 완료 — 「제작 요청이 접수되었습니다」 안내 · 시트 제목 · 「제작 요청 접수 완료」 버튼 · 로컬 저장(done · req)",
              "제작 요청이 접수되었습니다" in res1["box"] and "문자를 보내지 않으셔도" in res1["box"] and res1["boxVis"]
              and res1["title"] == "제작 요청이 접수되었습니다"
              and "제작 요청 접수 완료" in res1["btn"] and "done" in res1["cls"]
              and res1["done"] and res1["reqKeys"] == 1,
              json.dumps(res1, ensure_ascii=False)[:300])
        pg2.screenshot(path=shot(pg2, "beta-submitted-sheet-390.png"))

        # 시트 닫기 → 결과 화면
        if pg2.locator('#aiSheetIn [data-aisheet="close"]').count():
            pg2.locator('#aiSheetIn [data-aisheet="close"]').first.click()
            time.sleep(0.5)
        rv = pg2.evaluate("""() => {
          const m = document.getElementById('aiOptMount');
          const b = m ? m.querySelector('[data-act="reqSubmit"]') : null;
          const a = m ? m.querySelector('a[data-allin-sms="1"]') : null;
          return { badge: m ? ((m.querySelector('.aires-badge') || {}).textContent || '') : '',
                   title: (document.getElementById('aiOptTitle') || {}).textContent || '',
                   btn: b ? b.textContent.trim() : '', btnTag: b ? b.tagName : '',
                   btnH: b ? Math.round(b.getBoundingClientRect().height) : 0,
                   sms: a ? (a.getAttribute('href') || '').slice(0, 24) : '',
                   hasOpt: m ? m.innerText.includes('고르신 옵션표') : false,
                   txt: m ? m.innerText.replace(/\\s+/g, ' ').slice(0, 120) : '' };
        }""")
        check("C6 시트 닫으면 「제작 요청 완료」 결과 화면 — 접수 완료 버튼 · 문자 링크 유지 · 결과 요약",
              "제작 요청 완료" in rv["badge"] and rv["title"] == "제작 요청 완료"
              and "제작 요청 접수 완료" in rv["btn"] and rv["btnTag"] == "BUTTON" and rv["btnH"] >= 44
              and rv["sms"].startswith("sms:01030015906")
              and rv["hasOpt"],
              json.dumps(rv, ensure_ascii=False)[:260])
        try:
            pg2.locator('#aiOptMount .aires-acts').scroll_into_view_if_needed()
        except Exception:
            pass
        time.sleep(0.3)
        pg2.screenshot(path=shot(pg2, "beta-result-390.png"))
        try:
            pg2.locator('#aiOptMount .aires-acts').screenshot(path=shot(pg2, "beta-result-actions-390.png"))
        except Exception:
            pass

        # 중복 탭 → RPC 0회
        if pg2.locator('#aiOptMount [data-act="reqSubmit"]').count():
            pg2.click('#aiOptMount [data-act="reqSubmit"]')
            time.sleep(0.5)
        dup = pg2.evaluate("""() => {
          const box = document.querySelector('#aiOptMount .sms-fb');
          return { box: box ? box.innerText.replace(/\\s+/g, ' ').trim() : '', calls: 0 };
        }""")
        check("C7 같은 선택으로 다시 탭 → 중복 접수 0회(이미 접수 안내) · care_inquiry_submit 1회 유지",
              len(STATE["submit_calls"]) == 1 and "이미 제작 요청이 접수되어 있습니다" in dup["box"],
              json.dumps({"calls": len(STATE["submit_calls"]), "box": dup["box"][:80]}, ensure_ascii=False))

        # 새로고침 → 결과 모드 · 접수 완료 유지
        pg2.reload(wait_until="load")
        time.sleep(0.5)
        loaded2 = care_load(pg2)
        time.sleep(0.6)
        rl = pg2.evaluate("""() => {
          const m = document.getElementById('aiOptMount');
          const b = m ? m.querySelector('[data-act="reqSubmit"]') : null;
          return { badge: m ? ((m.querySelector('.aires-badge') || {}).textContent || '') : '',
                   btn: b ? b.textContent.trim() : '',
                   title: (document.getElementById('aiOptTitle') || {}).textContent || '' };
        }""")
        if pg2.locator('#aiOptMount [data-act="reqSubmit"]').count():
            pg2.click('#aiOptMount [data-act="reqSubmit"]')
            time.sleep(0.4)
        check("C8 새로고침 뒤에도 「제작 요청 완료」 · 접수 완료 버튼 유지 · 재탭해도 RPC 0회(중복 0)",
              loaded2 and "제작 요청 완료" in rl["badge"] and rl["title"] == "제작 요청 완료"
              and "제작 요청 접수 완료" in rl["btn"] and len(STATE["submit_calls"]) == 1,
              json.dumps(rl, ensure_ascii=False)[:240])

        # 선택 수정 → 달라지면 다시 「제작 요청 접수하기」
        if pg2.locator('#aiOptMount [data-act="editAgain"]').count():
            pg2.click('#aiOptMount [data-act="editAgain"]')
            time.sleep(0.8)
        if pg2.locator('.apreset').count() > 1:
            pg2.locator('.apreset').nth(1).click()
            time.sleep(0.6)
        if pg2.locator("#aiBtnDone").count():
            pg2.click("#aiBtnDone")
            time.sleep(0.5)
        ch = pg2.evaluate("""() => {
          const s = document.getElementById('aiSheetIn');
          const b = s ? s.querySelector('[data-act="reqSubmit"]') : null;
          return { btn: b ? b.textContent.trim() : '', title: (document.getElementById('aiSheetTitle') || {}).textContent || '' };
        }""")
        check("C9 선택 수정으로 달라지면 다시 「제작 요청 접수하기」 (이전 접수는 같은 선택에만 유효)",
              ch["btn"] == "제작 요청 접수하기" and ch["title"] == "이대로 제작 요청할까요?",
              json.dumps(ch, ensure_ascii=False)[:200])
        if pg2.locator('#aiSheetIn [data-aisheet="close"]').count():
            pg2.locator('#aiSheetIn [data-aisheet="close"]').first.click()
            time.sleep(0.3)
        ctx2.close()

        # --- C10: 오류(too_many) → 안내 + 재시도 성공 ---
        reset_state()
        STATE["submit_mode"] = "too_many"
        ctx3, pg3, rec3 = new_page(browser, 390, 844)
        pg3.goto(url_c, wait_until="load")
        time.sleep(0.5)
        care_load(pg3)
        time.sleep(0.5)
        if pg3.locator("#aiBtnDone").count():
            pg3.click("#aiBtnDone")
            wait_for(lambda: pg3.evaluate("!document.getElementById('aiSheet').hidden"), 5)
            time.sleep(0.4)
        for k in ("1", "2", "3", "4"):
            if pg3.locator('#aiFinalCheck input[data-conf="%s"]' % k).count():
                pg3.check('#aiFinalCheck input[data-conf="%s"]' % k)
        time.sleep(0.25)
        if pg3.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg3.click('#aiSheetIn [data-act="reqSubmit"]')
            wait_for(lambda: len(STATE["submit_calls"]) >= 1, 5)
            time.sleep(0.5)
        er = pg3.evaluate("""() => {
          const box = document.querySelector('.sms-fb');
          const b = document.querySelector('#aiSheetIn [data-act="reqSubmit"]');
          return { box: box ? box.innerText.replace(/\\s+/g, ' ').trim() : '',
                   btn: b ? b.textContent.trim() : '', disabled: b ? b.disabled : null,
                   done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s),
                   title: (document.getElementById('aiSheetTitle') || {}).textContent || '' };
        }""" % json.dumps(CID))
        check("C10 오류(too_many) → 「잠시 뒤 다시 시도해 주세요」 안내 · 결과 저장 0 · 버튼 재활성(재시도 가능)",
              "잠시 뒤 다시 시도해 주세요" in er["box"] and "요청이 잠시 많아" in er["box"]
              and not er["done"] and er["btn"] == "제작 요청 접수하기" and er["disabled"] is False
              and er["title"] == "이대로 제작 요청할까요?",
              json.dumps(er, ensure_ascii=False)[:260])
        STATE["submit_mode"] = "ok"
        if pg3.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg3.click('#aiSheetIn [data-act="reqSubmit"]')
            wait_for(lambda: len(STATE["submit_calls"]) >= 2, 5)
            time.sleep(0.5)
        okr = pg3.evaluate("""() => ({ box: (document.querySelector('.sms-fb') || {}).innerText || '',
            done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s) })""" % json.dumps(CID))
        check("C10b 다시 시도 → 성공(접수 2회째) · 완료 안내 · 결과 저장",
              len(STATE["submit_calls"]) == 2 and "제작 요청이 접수되었습니다" in okr["box"] and okr["done"],
              json.dumps({"calls": len(STATE["submit_calls"]), "done": okr["done"]}, ensure_ascii=False))
        ctx3.close()

        # --- C11: 미리보기(?c= · 토큰 없음, dep=1) → RPC 없이 같은 완료 안내 ---
        reset_state()
        ctx4, pg4, rec4 = new_page(browser, 390, 844)
        pg4.goto(base + "care-beta.html?c=" + code_paid, wait_until="load")
        wait_for(lambda: pg4.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 15)
        time.sleep(0.6)
        if pg4.locator("#aiBtnDone").count():
            pg4.click("#aiBtnDone")
            wait_for(lambda: pg4.evaluate("!document.getElementById('aiSheet').hidden"), 5)
            time.sleep(0.4)
        for k in ("1", "2", "3", "4"):
            if pg4.locator('#aiFinalCheck input[data-conf="%s"]' % k).count():
                pg4.check('#aiFinalCheck input[data-conf="%s"]' % k)
        time.sleep(0.25)
        if pg4.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg4.click('#aiSheetIn [data-act="reqSubmit"]')
            time.sleep(0.9)
        pv = pg4.evaluate("""() => ({ box: (document.querySelector('.sms-fb') || {}).innerText || '',
            title: (document.getElementById('aiSheetTitle') || {}).textContent || '',
            done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s) })""" % json.dumps(CID))
        check("C11 미리보기(?c= · 토큰 없음) → 실제 DB 접수 없이 같은 완료 안내(접수 완료 · 시트 제목)",
              len(STATE["submit_calls"]) == 0 and "제작 요청이 접수되었습니다" in pv["box"]
              and pv["title"] == "제작 요청이 접수되었습니다" and pv["done"]
              and not rec4["pageerror"] and not rec4["console"],
              json.dumps({"calls": len(STATE["submit_calls"]), "title": pv["title"]}, ensure_ascii=False)[:200])
        ctx4.close()

        # --- C12: 요청 메모 300자(한글) → 메시지 ≤ 2,000자 ---
        reset_state()
        RQ_TEXT = "선반 위치와 콘센트 높이를 꼭 확인 부탁드려요 " * 14
        RQ_TEXT = RQ_TEXT[:300]
        url_rq = base + "care-beta.html?token=" + TOKEN + "&c=" + code_rq
        ctx5, pg5, rec5 = new_page(browser, 390, 844)
        pg5.goto(url_rq, wait_until="load")
        time.sleep(0.5)
        care_load(pg5)
        time.sleep(0.6)
        # 요청 메모 칸 열기 — 토글/텍스트에어리어가 열려 있지 않으면 「추가 요청」 버튼을 눌러 펼친다
        if pg5.locator("#aiRq").count() == 0 or not pg5.locator("#aiRq").is_visible():
            if pg5.locator('[data-act="memoToggle"]').count():
                pg5.click('[data-act="memoToggle"]')
                time.sleep(0.35)
        if pg5.locator("#aiRq").count():
            pg5.fill("#aiRq", RQ_TEXT)
            time.sleep(0.3)
        if pg5.locator("#aiBtnDone").count():
            pg5.click("#aiBtnDone")
            wait_for(lambda: pg5.evaluate("!document.getElementById('aiSheet').hidden"), 5)
            time.sleep(0.4)
        for k in ("1", "2", "3", "4"):
            if pg5.locator('#aiFinalCheck input[data-conf="%s"]' % k).count():
                pg5.check('#aiFinalCheck input[data-conf="%s"]' % k)
        time.sleep(0.25)
        if pg5.locator('#aiSheetIn [data-act="reqSubmit"]').count():
            pg5.click('#aiSheetIn [data-act="reqSubmit"]')
            wait_for(lambda: len(STATE["submit_calls"]) >= 1, 6)
            time.sleep(0.5)
        msg5 = str((STATE["submit_calls"][0] or {}).get("p_message", "")) if STATE["submit_calls"] else ""
        check("C12 요청 메모 300자(한글) + 원탭 접수 → 메시지 ≤ 2,000자 유지 · 요청 메모 본문 포함(링크는 짧은 링크로 대체)",
              len(STATE["submit_calls"]) == 1 and 0 < len(msg5) <= 2000
              and ("요청 메모: " + RQ_TEXT[:20]) in msg5 and "선택 링크: http" in msg5
              and "계약번호: 20261227-RQ0001" in msg5,
              "len=%d hasRq=%s" % (len(msg5), ("요청 메모: " in msg5)))
        ctx5.close()

        # ============================================================
        # D) sms: 대체 경로 — 클릭만으로 요청 완료로 기록하지 않음
        # ============================================================
        reset_state()
        ctx6, pg6, rec6 = new_page(browser, 390, 844)
        pg6.goto(url_c, wait_until="load")
        time.sleep(0.5)
        care_load(pg6)
        time.sleep(0.5)
        # sms: 앱 실행(외부 프로토콜)만 막는다 — 앱 클릭 핸들러는 그대로 실행
        pg6.evaluate("""() => { window.addEventListener('click', function(e){
            var a = e.target && e.target.closest ? e.target.closest('a[data-allin-sms]') : null;
            if (a) e.preventDefault(); }, true); }""")
        if pg6.locator("#aiBtnDone").count():
            pg6.click("#aiBtnDone")
            wait_for(lambda: pg6.evaluate("!document.getElementById('aiSheet').hidden"), 5)
            time.sleep(0.4)
        for k in ("1", "2", "3", "4"):
            if pg6.locator('#aiFinalCheck input[data-conf="%s"]' % k).count():
                pg6.check('#aiFinalCheck input[data-conf="%s"]' % k)
        time.sleep(0.25)
        sms_clicked = False
        if pg6.locator('#aiSheetIn a[data-allin-sms="1"]').count():
            pg6.click('#aiSheetIn a[data-allin-sms="1"]')
            sms_clicked = True
            time.sleep(0.5)
        d1 = pg6.evaluate("""() => {
          const box = document.querySelector('#aiSheetIn .sms-fb');
          const sent = document.querySelector('[data-act="smsSent"]');
          return { box: box ? box.innerText.replace(/\\s+/g, ' ').trim() : '',
                   sentBtn: sent ? sent.textContent.trim() : '',
                   done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s),
                   btn: (document.querySelector('#aiSheetIn a[data-allin-sms="1"]') || {}).textContent || '' };
        }""" % json.dumps(CID))
        check("D1 sms: 문자 앵커 클릭 → 복사·안내 배너 · 아직 「제작 요청 완료」로 기록하지 않음(문자 전송 전) · 「문자를 보냈어요」 버튼",
              sms_clicked and "아직 전송 전이에요" in d1["box"] and d1["sentBtn"] == "문자를 보냈어요"
              and not d1["done"],
              json.dumps({"box": d1["box"][:70], "done": d1["done"], "sent": d1["sentBtn"]}, ensure_ascii=False))
        if pg6.locator('[data-act="smsSent"]').count():
            pg6.click('[data-act="smsSent"]')
            time.sleep(0.4)
        d2 = pg6.evaluate("""() => ({
            done: !!localStorage.getItem('beo-care-allin-done-v1:' + %s),
            sentBtn: (document.querySelector('[data-act="smsSent"]') || {}).textContent || '' })""" % json.dumps(CID))
        check("D2 「문자를 보냈어요」 → 그때 요청 완료로 표시(로컬 저장 · 버튼 상태 갱신)",
              d2["done"] and "보냈어요" in d2["sentBtn"],
              json.dumps(d2, ensure_ascii=False)[:160])
        ctx6.close()

        # ============================================================
        # E) care-admin — [제작 요청] 문의 표시
        # ============================================================
        reset_state()
        QE = "22222222-0000-4000-8000-0000000000e1"
        INQ_ID = "33333333-4444-5555-6666-777788889999"
        STATE["quotes"] = [admin_quote(QE, MEMO_M3)]
        STATE["inquiries"] = [{
            "id": INQ_ID, "quote_id": QE, "customer_name": CASE_NAME, "customer_phone": "010-0000-0000",
            "message": MAKE_REQ_MSG, "status": "new", "reply": None, "replied_at": None,
            "created_at": "2026-12-29T14:40:00+00:00",
        }]
        ctx7, pg7, rec7 = new_page(browser, 390, 844)
        pg7.goto(base + "care-admin.html", wait_until="load")
        pg7.wait_for_selector('[data-cid="%s"]' % QE, timeout=10000)
        time.sleep(0.7)
        e0 = pg7.evaluate("""() => {
          const h = document.getElementById('inq-h');
          const body = document.getElementById('inq-body');
          const item = body ? body.querySelector('.inq-item') : null;
          const card = document.querySelector('[data-cid="' + %s + '"]');
          return { expanded: h ? h.getAttribute('aria-expanded') : null,
                   head: h ? h.innerText.replace(/\\s+/g, ' ').trim() : '',
                   bodyHidden: body ? body.hidden : null,
                   itemTxt: item ? item.innerText.replace(/\\s+/g, ' ').trim() : '',
                   itemTags: item ? Array.from(item.querySelectorAll('.tag')).map(t => t.textContent.trim()) : [],
                   msg: item ? ((item.querySelector('.inq-msg') || {}).textContent || '') : '',
                   pill: card ? Array.from(card.querySelectorAll('.pill')).map(x => x.textContent.trim()) : [] };
        }""" % json.dumps(QE))
        check("E1 care-admin 문의 — 자동 펼침 · 「🛠 제작 요청 1」 카운트 · 문의 카드 🛠 제작 요청 태그 · 고객 카드 pill",
              e0["expanded"] == "true" and not e0["bodyHidden"] and "🛠 제작 요청 1" in e0["head"]
              and "🛠 제작 요청" in e0["itemTags"] and "계약번호: " + CID in e0["msg"]
              and "🛠 제작 요청" in e0["pill"],
              json.dumps({k: e0[k] for k in ("expanded", "head", "itemTags", "pill")}, ensure_ascii=False)[:300])
        pg7.screenshot(path=shot(pg7, "admin-inquiry-390.png"))
        check("E2 care-admin — 제작 요청 문의 표시 중 콘솔·페이지 오류 0 · 가로 넘침 0",
              not rec7["pageerror"] and not rec7["console"] and overflow(pg7) == 0,
              "ov=%d err=%s" % (overflow(pg7), (rec7["pageerror"][:1] + rec7["console"][:1])))
        ctx7.close()

        # ============================================================
        # F) 뷰포트 1280 · 360 — 가로 넘침 0 · 오류 0
        # ============================================================
        reset_state()
        for vw, vh in ((360, 800), (1280, 720)):
            c2, p2, r2 = new_page(browser, vw, vh)
            p2.goto(url_c, wait_until="load")
            time.sleep(0.5)
            okL = care_load(p2)
            time.sleep(0.5)
            ov0 = overflow(p2)
            if p2.locator("#aiBtnDone").count():
                p2.click("#aiBtnDone")
                wait_for(lambda: p2.evaluate("!document.getElementById('aiSheet').hidden"), 6)
                time.sleep(0.45)
            ov1 = overflow(p2)
            bs = p2.evaluate("""() => {
              const b = document.querySelector('#aiSheetIn [data-act="reqSubmit"]');
              return b ? { h: Math.round(b.getBoundingClientRect().height), w: Math.round(b.getBoundingClientRect().width),
                           txt: b.textContent.trim() } : null;
            }""")
            try:
                p2.locator('#aiSheetIn .aisheet-actions').scroll_into_view_if_needed()
            except Exception:
                pass
            time.sleep(0.25)
            if vw == 1280:
                p2.screenshot(path=shot(p2, "beta-sheet-1280.png"))
            if vw == 360:
                p2.screenshot(path=shot(p2, "beta-sheet-360.png"))
            check("F1 care-beta %d×%d — 로드·시트 열림 · 가로 넘침 0 · 원탭 버튼 44px+ · 콘솔/페이지 오류 0" % (vw, vh),
                  okL and ov0 == 0 and ov1 == 0 and bs and bs["h"] >= 44 and bs["txt"] == "제작 요청 접수하기"
                  and not r2["pageerror"] and not r2["console"],
                  "ov0=%d ov1=%d btn=%s err=%s" % (ov0, ov1, bs, (r2["pageerror"][:1] + r2["console"][:1])))
            c2.close()

        # ============================================================
        # P) care-admin — Chrome 인쇄 머리글(제목·URL·페이지번호) 제거 · 조판 동일 (2026-12-29)
        # ============================================================
        check("P1 care-admin @page ordzero(margin:0) + .pk-page padding 10mm + pk-park 높이 248mm 보정 CSS 존재",
              "@page ordzero{size:A4 portrait;margin:0}" in ca
              and "html.ord-print.ord-print-zero .pk-page{page:ordzero;padding:10mm !important}" in ca
              and "html.ord-print.ord-print-zero .pk-page.pk-park{height:248mm;max-height:248mm}" in ca)
        reset_state()
        STATE["quotes"] = [park_quote()]
        pdir = os.path.join(raw_dir, args.shot_prefix + "-print")
        os.makedirs(pdir, exist_ok=True)
        c8, pg8, rec8 = new_page(browser, 1280, 900)
        pg8.goto(base + "care-admin.html", wait_until="load")
        pg8.wait_for_selector('[data-cid="%s"]' % QP, timeout=12000)
        time.sleep(0.5)
        pg8.evaluate("""() => { const b = document.querySelector('[data-cid="%s"]'); const f = b && b.querySelector('[data-fold]');
                        if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); }""" % QP)
        time.sleep(0.3)
        pg8.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QP)
        park_ok = wait_for(lambda: pg8.evaluate("!!document.querySelector('.pk-specs')"), 30)
        time.sleep(0.5)
        pg8.emulate_media(media="print")
        pg8.set_viewport_size({"width": 718, "height": 1047})
        try:
            pg8.evaluate("() => (document.fonts && document.fonts.ready) ? document.fonts.ready.then(() => true) : true")
        except Exception:
            pass
        time.sleep(0.7)
        met_js = """() => [...document.querySelectorAll('.pk-page.pk-park')].map(p => ({ch: p.clientHeight, sh: p.scrollHeight, cw: p.clientWidth, sw: p.scrollWidth}))"""
        m_base = pg8.evaluate(met_js)
        pdf_base = os.path.join(pdir, "park_base_nohf.pdf")
        pdf_base_hf = os.path.join(pdir, "park_base_hf.pdf")
        pdf_zero = os.path.join(pdir, "park_zero_nohf.pdf")
        pdf_zero_hf = os.path.join(pdir, "park_zero_hf.pdf")
        if park_ok:
            pg8.pdf(path=pdf_base, format="A4", print_background=True)
            pg8.pdf(path=pdf_base_hf, format="A4", print_background=True, display_header_footer=True)
        # 🖨 인쇄 버튼 — window.print 를 가로채 그 순간 html 클래스만 확인한다(실제 인쇄 창 없음)
        pg8.evaluate("""() => { window.__printZero = null;
            window.print = function(){ window.__printZero = document.documentElement.classList.contains('ord-print-zero'); }; }""")
        if park_ok:
            pg8.evaluate("document.getElementById('ordPrint').click()")
            time.sleep(1.5)   # window.print 를 가로챈 검증에선 beforeprint 가 안 떠 1.2s 뒤 fallback 이 class 를 정리한다 → 그 뒤에 다시 붙인다
        chromium_gate = pg8.evaluate("window.__printZero")
        pg8.evaluate("document.documentElement.classList.add('ord-print-zero')")
        time.sleep(0.2)
        m_zero = pg8.evaluate(met_js)
        if park_ok:
            pg8.pdf(path=pdf_zero, format="A4", print_background=True)
            pg8.pdf(path=pdf_zero_hf, format="A4", print_background=True, display_header_footer=True)
        check("P2 Chromium UA에서 「🖨 인쇄」 → window.print 직전 html.ord-print-zero 붙음(Chrome 자동 머리글 끔)",
              park_ok and chromium_gate is True, "ready=%s gate=%s" % (park_ok, chromium_gate))
        n_base = len(PdfReader(pdf_base).pages) if os.path.exists(pdf_base) else 0
        n_zero = len(PdfReader(pdf_zero).pages) if os.path.exists(pdf_zero) else 0
        bl = pdf_lines(pdf_base) if n_base else []
        zl = pdf_lines(pdf_zero) if n_zero else []
        bh = pdf_lines(pdf_base_hf) if os.path.exists(pdf_base_hf) else []
        zh = pdf_lines(pdf_zero_hf) if os.path.exists(pdf_zero_hf) else []
        gb = pdf_geom(pdf_base) if n_base else []
        gz = pdf_geom(pdf_zero) if n_zero else []
        same_txt = len(gb) == len(gz) and all(a["txt"] == b["txt"] for a, b in zip(gb, gz))
        near_box = len(gb) == len(gz) and all(
            max(abs(a["bbox"][k] - b["bbox"][k]) for k in range(4)) <= 1.5 for a, b in zip(gb, gz))
        check("P3 인쇄 조판 그대로 — 3장 고정 · zero 상태 넘침 0 · 세 페이지 텍스트 동일 · 내용 경계상자 차이 ≤1.5pt(레이아웃 훼손 0)",
              n_base == 3 and n_zero == 3 and len(bl) == 3 and same_txt and near_box
              and all(x["ch"] == x["sh"] and x["cw"] == x["sw"] for x in m_zero) and len(m_zero) == 3,
              "pages=%s/%s txt=%s box=%s bboxes=%s" % (n_base, n_zero, same_txt, near_box,
                                                       [(g["bbox"]) for g in gz][:1] + [(g["bbox"]) for g in gb][:1]))
        hdr_base = any(len(h) > len(b) for h, b in zip(bh, bl))
        hdr_zero = any(len(h) > len(z) for h, z in zip(zh, zl))
        check("P4 Chrome 자동 머리글(날짜·파일명·URL·페이지번호) — base 인쇄엔 보이고, zero 인쇄엔 0줄(제거)",
              hdr_base and not hdr_zero and len(zh) == 3,
              "base_hdr=%s zero_hdr=%s %s/%s" % (hdr_base, hdr_zero,
                                                 [len(x) for x in bh], [len(x) for x in zh]))
        # PDF 1장 PNG (비교용)
        if os.path.exists(pdf_zero_hf):
            dz = pymupdf.open(pdf_zero_hf)
            dz[0].get_pixmap(dpi=90).save(os.path.join(pdir, "park_zero_page1.png"))
        if os.path.exists(pdf_base_hf):
            db = pymupdf.open(pdf_base_hf)
            db[0].get_pixmap(dpi=90).save(os.path.join(pdir, "park_base_page1.png"))
        c8.close()

        # iPhone Safari UA — ord-print-zero 를 붙이지 않는다(Safari 는 @page 여백을 무시 → 기존 인쇄 유지)
        reset_state()
        STATE["quotes"] = [park_quote()]
        iphone_ua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                     "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        c9, pg9, rec9 = new_page(browser, 390, 844, ua=iphone_ua)
        pg9.goto(base + "care-admin.html", wait_until="load")
        pg9.wait_for_selector('[data-cid="%s"]' % QP, timeout=12000)
        time.sleep(0.5)
        pg9.evaluate("""() => { const b = document.querySelector('[data-cid="%s"]'); const f = b && b.querySelector('[data-fold]');
                        if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); }""" % QP)
        time.sleep(0.3)
        pg9.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % QP)
        park_ok9 = wait_for(lambda: pg9.evaluate("!!document.querySelector('.pk-specs')"), 30)
        time.sleep(0.4)
        pg9.emulate_media(media="print")
        pg9.evaluate("""() => { window.__printZero = null;
            window.print = function(){ window.__printZero = document.documentElement.classList.contains('ord-print-zero'); }; }""")
        if park_ok9:
            pg9.evaluate("document.getElementById('ordPrint').click()")
            time.sleep(0.3)
        safari_gate = pg9.evaluate("window.__printZero")
        check("P5 iPhone Safari UA 에서는 「🖨 인쇄」 → ord-print-zero 를 붙이지 않음(Safari 기존 @page 무시 동작 그대로)",
              park_ok9 and safari_gate is False, "ready=%s gate=%s" % (park_ok9, safari_gate))
        c9.close()

        browser.close()

    print("\n==== SUMMARY ====")
    print("PASS %d · FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        for f in FAIL:
            print("  FAIL:", f)
    out_json = os.path.join(args.out, "verify_%s.json" % args.shot_prefix)
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump({"root": ROOT, "pass": len(PASS), "fail": len(FAIL), "results": RESULTS},
                  fh, ensure_ascii=False, indent=2)
    print("saved:", out_json)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
