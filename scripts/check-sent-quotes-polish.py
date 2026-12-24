#!/usr/bin/env python3
"""📨 견적서 보낸 명단 사용성 고도화 검증 — 상태 필터 칩 · 검색 · 더 보기 · 팔로업 복사 · 상담 메모

목데이터 15건([외부계약] docOnly 행)을 RPC 모의 응답으로 주입해 실제로 조작하며 확인한다.
실제 Supabase·실 DB에는 아무것도 쓰지 않는다 — 브라우저 안 모의 응답만 오간다.

    python3 scripts/check-sent-quotes-polish.py [스크린샷 폴더]
"""
import copy
import datetime
import functools
import json
import os
import pathlib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

# 이 작업 환경의 Chromium 이 필요로 하는 공유 라이브러리 경로
_SYS = "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/tmp/beo_sent_shots")

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}
BASE = {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200}
BANNED = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
PROMISE = ["까지", "보증", "약속", "할인", "무료", "사전 실측", "보양", "번호 태깅", "전용 차량"]

NOW = datetime.datetime.now(datetime.timezone.utc)


def ago(days):
    return (NOW - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def make_doc(i, name, phone, grade, wmm, dmm, place, days, status, kind="견적서"):
    amt = 3200000 + i * 100000
    return {
        "kind": kind, "pay": "카드결제", "qtype": "신규설치", "isNew": True,
        "name": name, "phone": phone, "date": ago(days)[:10], "workDate": "", "workTime": "09:00", "workDays": 1,
        "place": place, "fromPlace": "", "headline": "",
        "spec": grade + " · " + format(wmm, ",") + " × " + format(dmm, ",") + " mm",
        "fromSpec": "", "toSpec": "", "maker": "베오방음", "grade": grade, "wmm": wmm, "dmm": dmm, "hmm": 2280,
        "items": [{"name": "방음부스 제작·설치", "spec": grade, "qty": 1, "amt": amt}],
        "vatIncluded": True, "deposit": "", "options": {},
        "notes": "", "ladderFrom": False, "ladderTo": False, "carryFrom": False, "carryTo": False,
        "carryFromAmt": "", "carryToAmt": "", "quoteId": "", "docNo": "BEO-Q-2026122%d" % (i % 10),
        "docKey": "d:srv%02d" % i, "serverDocId": "", "disc": 0, "discLabel": "대표 특별 할인", "simUrl": "",
        "status": status, "sentAt": ago(days), "statusAt": "", "careId": "", "sentMemo": "",
    }


SPECS = [
    # name, phone, grade, wmm, dmm, place, days_ago, status, kind
    ("김민준", "010-1111-2222", "슈퍼싱글", 2000, 2000, "경기 고양시 덕양구 화정동", 0.2, "sent", "견적서"),
    ("이서연", "010-2222-3333", "더블", 2000, 2500, "서울 강남구 역삼동", 1.0, "sent", "계약서"),
    ("박지훈", "010-3333-4444", "슈퍼싱글 플러스", 2000, 2000, "경기 성남시 분당구 판교동", 2.0, "sent", "견적서"),
    ("최수아", "010-4444-5555", "슈퍼싱글", 1800, 1800, "인천 부평구 부평동", 0.5, "sent", "견적서"),
    ("정하윤", "010-5555-6666", "더블", 2000, 2500, "서울 송파구 잠실동", 1.5, "sent", "견적서"),
    ("강도윤", "010-6666-7777", "슈퍼싱글", 2000, 2000, "경기 수원시 영통구", 3.2, "sent", "견적서"),
    ("조은우", "010-7777-8888", "슈퍼싱글", 2000, 2000, "경기 김포시 구래동", 4.1, "sent", "견적서"),
    ("윤서준", "010-8888-9999", "슈퍼싱글 플러스", 2000, 2500, "서울 마포구 공덕동", 5.5, "sent", "견적서"),
    ("장예린", "010-9999-0000", "더블", 2000, 2500, "경기 용인시 수지구", 6.2, "sent", "견적서"),
    ("임시우", "010-1010-2020", "슈퍼싱글", 1800, 1800, "부산 해운대구 우동", 7.4, "sent", "견적서"),
    ("한지민", "010-2020-3030", "슈퍼싱글 플러스", 2000, 2000, "대구 수성구 범어동", 9.2, "sent", "견적서"),
    ("오유나", "010-1234-5678", "슈퍼싱글", 2000, 2000, "경기 고양시 일산동구", 1.0, "reserved", "견적서"),
    ("서지호", "010-2345-6789", "더블", 2000, 2500, "서울 강서구 마곡동", 2.0, "reserved", "계약서"),
    ("신채원", "010-3456-7890", "슈퍼싱글", 1800, 1800, "인천 연수구 송도동", 4.0, "done", "견적서"),
    ("권민서", "010-4567-8901", "슈퍼싱글 플러스", 2000, 2000, "경기 부천시 중동", 8.0, "done", "견적서"),
]


def make_state():
    rows = []
    for i, (name, phone, grade, wmm, dmm, place, days, status, kind) in enumerate(SPECS, 1):
        doc = make_doc(i, name, phone, grade, wmm, dmm, place, days, status, kind)
        m = {"kind": "신규", "docOnly": True, "doc": doc, "at": doc["sentAt"]}
        rows.append({
            "id": "srv-%02d" % i, "customer_name": name, "customer_phone": phone,
            "memo": "[외부계약] " + json.dumps(m, ensure_ascii=False),
            "created_at": doc["sentAt"], "status": "new", "desired_date": "",
        })
    return {"rows": rows, "updates": [], "submits": 0}


def rpc_handler(state):
    def handler(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers=CORS, body="")
        try:
            body = json.loads(request.post_data or "{}")
        except Exception:
            body = {}
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        if name == "price_admin":
            res = {"ok": True, "base": BASE, "opt": {}}
        elif name == "market_admin":
            res = {"ok": True, "listings": [], "inquiries": []}
        elif name == "relocation_submit":
            state["submits"] += 1
            res = {"ok": True, "id": "srv-new-%02d" % state["submits"]}
        elif name == "relocation_admin":
            action = body.get("p_action")
            payload = body.get("p_payload") or {}
            if action == "list":
                res = {"ok": True, "quotes": copy.deepcopy(state["rows"])}
            elif action == "update":
                rid = str(payload.get("id") or "")
                memo = str(payload.get("memo") or "")
                doc = None
                for line in memo.splitlines():
                    t = line.strip()
                    if t.startswith("[외부계약]"):
                        try:
                            doc = (json.loads(t[len("[외부계약]"):].strip()) or {}).get("doc")
                        except Exception:
                            doc = None
                for row in state["rows"]:
                    if row["id"] == rid:
                        row["memo"] = memo
                        if doc:
                            row["doc"] = doc
                        break
                else:
                    if doc:
                        state["rows"].append({
                            "id": rid, "customer_name": doc.get("name", ""), "customer_phone": doc.get("phone", ""),
                            "memo": memo, "created_at": doc.get("sentAt", ""), "status": "new", "desired_date": "",
                        })
                state["updates"].append({
                    "id": rid, "memo": (doc or {}).get("sentMemo"), "status": (doc or {}).get("status"),
                    "name": (doc or {}).get("name"),
                })
                res = {"ok": True}
            else:
                res = {"ok": True}
        else:
            res = {"ok": True}
        return route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                             body=json.dumps(res, ensure_ascii=False))
    return handler


def login_and_open(pg, base):
    pg.goto(base + "/admin.html")
    pg.wait_for_timeout(600)
    pg.fill("#key-in", "TESTKEY-LOCAL-ONLY")
    pg.click('#login-form button[type="submit"]')
    pg.wait_for_timeout(1400)
    pg.click('button[data-nav="price"]')
    pg.wait_for_selector("#ps-sent", timeout=8000)
    pg.wait_for_timeout(400)


def chip_map(pg):
    items = pg.eval_on_selector_all(
        "#ps-sent-chips .ps-sent-chip",
        "els => els.map(e => [e.getAttribute('data-ps-sent-f'), e.textContent.replace(/\\s+/g, ' ').trim(), e.getAttribute('aria-pressed')])",
    )
    return {k: [t, p] for k, t, p in items}


def count_rows(pg):
    return pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length")


def text_of(pg, sel):
    el = pg.query_selector(sel)
    return (el.text_content() or "").strip() if el else ""


def overflow_info(pg):
    return pg.evaluate("""() => {
      const d = document.documentElement;
      const card = document.getElementById('ps-sent');
      let maxRight = 0;
      document.querySelectorAll('#ps-sent *').forEach(e => {
        const r = e.getBoundingClientRect();
        if (r.width > 0 && r.right > maxRight) maxRight = r.right;
      });
      return {
        docScroll: d.scrollWidth, inner: window.innerWidth,
        cardScroll: card ? card.scrollWidth : 0, cardClient: card ? card.clientWidth : 0,
        maxRight: Math.round(maxRight)
      };
    }""")


def chip_max_h(pg):
    return pg.evaluate("Math.max(...[...document.querySelectorAll('#ps-sent-chips .ps-sent-chip')].map(e => e.getBoundingClientRect().height))")


def shot_sent(pg, name, pad=80):
    pg.evaluate("(p) => { const el = document.getElementById('ps-sent'); const y = el.getBoundingClientRect().top + window.scrollY - p; window.scrollTo(0, Math.max(0, y)); }", pad)
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOTS / name))


class Runner:
    def __init__(self):
        self.ok = 0
        self.fails = []

    def check(self, cond, label, extra=""):
        if cond:
            self.ok += 1
            print("  PASS  " + label)
        else:
            self.fails.append(label + ((" — " + str(extra)) if extra else ""))
            print("  FAIL  " + label + ((" — " + str(extra)) if extra else ""))


def run_pc(r, br, base, state):
    print("\n== PC 1280 ==")
    ctx = br.new_context(viewport={"width": 1280, "height": 1000}, device_scale_factor=1)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/rest/v1/rpc/**", rpc_handler(state))
    login_and_open(pg, base)

    # 1) 칩 건수
    cm = chip_map(pg)
    expect = {
        "all": "전체 15", "sent": "발송·답장 대기 11", "stale": "3일+ 무응답 6",
        "reserved": "입금 완료·예약중 2", "done": "진행·완료 2",
    }
    for k, v in expect.items():
        r.check(k in cm and cm[k][0] == v, "칩 건수 %s = %s" % (k, v), cm.get(k))
    r.check(cm.get("all", [None, None])[1] == "true", "기본 선택 칩 = 전체")

    # 2) 12건 + 더 보기
    r.check(count_rows(pg) == 12, "처음 12건만 표시", count_rows(pg))
    more = pg.query_selector("#ps-sent-list .ps-sent-more")
    r.check(more is not None and "남은 3건" in (more.text_content() or ""), "더 보기 버튼 남은 3건", more.text_content() if more else None)
    r.check("15건 중 12건 표시" in text_of(pg, "#ps-sent-list"), "15건 중 12건 표시 안내")
    SHOTS.mkdir(parents=True, exist_ok=True)
    shot_sent(pg, "pc_01_initial.png", 84)
    r.check(chip_max_h(pg) <= 40, "칩 높이 정상(초기)", chip_max_h(pg))

    # 3) 더 보기 → 15건
    more.click()
    pg.wait_for_timeout(250)
    r.check(count_rows(pg) == 15, "더 보기 후 15건", count_rows(pg))
    r.check(pg.query_selector("#ps-sent-list .ps-sent-more") is None, "더 보기 버튼 사라짐")
    r.check("15건 모두 표시했습니다" in text_of(pg, "#ps-sent-list"), "15건 모두 표시 안내")
    shot_sent(pg, "pc_02_more.png", 84)

    # 4) 필터 칩
    pg.click('#ps-sent-chips [data-ps-sent-f="stale"]')
    pg.wait_for_timeout(250)
    r.check(count_rows(pg) == 6, "3일+ 무응답 칩 → 6건", count_rows(pg))
    r.check(chip_map(pg)["stale"][1] == "true", "무응답 칩 선택 표시")
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-wait", "e => e.length") == 6, "무응답 배지 6개")
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-wait.hot", "e => e.length") == 2, "7일+ 🔴 배지 2개")
    r.check(pg.eval_on_selector_all("#ps-sent-list [data-ps-follow]", "e => e.length") == 6, "무응답 카드 팔로업 버튼 6개")
    r.check(chip_max_h(pg) <= 40, "칩 높이 정상(무응답 필터)", chip_max_h(pg))
    shot_sent(pg, "pc_03_filter_stale.png", 84)

    pg.click('#ps-sent-chips [data-ps-sent-f="reserved"]')
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 2, "입금 완료·예약중 칩 → 2건", count_rows(pg))
    r.check(pg.eval_on_selector_all("#ps-sent-list [data-ps-follow]", "e => e.length") == 0, "예약중 카드엔 팔로업 버튼 없음")

    pg.click('#ps-sent-chips [data-ps-sent-f="done"]')
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 2, "진행·완료 칩 → 2건", count_rows(pg))
    pg.click('#ps-sent-chips [data-ps-sent-f="sent"]')
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 11, "발송·답장 대기 칩 → 11건(무응답 포함)", count_rows(pg))
    r.check(pg.eval_on_selector_all("#ps-sent-list [data-ps-follow]", "e => e.length") == 11, "발송·답장 대기 카드 전부 팔로업 버튼")
    pg.click('#ps-sent-chips [data-ps-sent-f="all"]')
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 12 and pg.query_selector("#ps-sent-list .ps-sent-more") is not None, "전체 칩 → 다시 12건+더 보기")

    # 5) 검색
    q = pg.locator("#ps-sent-q")
    q.fill("판교")
    pg.wait_for_timeout(250)
    r.check(count_rows(pg) == 1, "지역 검색 '판교' → 1건", count_rows(pg))
    r.check("박지훈" in text_of(pg, "#ps-sent-list"), "지역 검색 결과 박지훈")
    r.check(chip_map(pg)["all"][0] == "전체 1", "검색 시 칩 건수 실시간 반영", chip_map(pg)["all"])
    r.check(chip_max_h(pg) <= 40, "검색 후 칩 높이 정상(건수 0 칩 포함)", chip_max_h(pg))
    r.check(pg.eval_on_selector_all("#ps-sent-chips .ps-sent-chip.zero", "e => e.length") == 3, "건수 0 칩 3개 흐림 표시")
    shot_sent(pg, "pc_04_search.png", 84)

    q.fill("45678901")
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 1 and "권민서" in text_of(pg, "#ps-sent-list"), "연락처 숫자 검색 '45678901' → 권민서", count_rows(pg))
    q.fill("2,500")
    pg.wait_for_timeout(200)
    r.check(chip_map(pg)["all"][0] == "전체 5", "규격 검색 '2,500' → 5건", chip_map(pg)["all"])
    q.fill("고양")
    pg.wait_for_timeout(200)
    r.check(chip_map(pg)["all"][0] == "전체 2", "지역 검색 '고양' → 2건", chip_map(pg)["all"])
    q.fill("김민준")
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 1, "고객명 검색 '김민준' → 1건")
    q.fill("없는고객XYZ")
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 0 and "검색어에 맞는 견적서가 없습니다" in text_of(pg, "#ps-sent-list"), "검색 결과 없음 안내")
    pg.click("#ps-sent-qclear")
    pg.wait_for_timeout(200)
    r.check(count_rows(pg) == 12 and chip_map(pg)["all"][0] == "전체 15", "검색어 지우기 → 전체 15건 복귀")

    # 6) 팔로업 복사
    first_follow = pg.query_selector("#ps-sent-list [data-ps-follow]")
    first_follow.click()
    pg.wait_for_timeout(400)
    try:
        copied = pg.evaluate("navigator.clipboard.readText()")
    except Exception as e:
        copied = ""
        print("clipboard read error:", e)
    r.check("김민준 고객님, 안녕하세요." in copied, "팔로업 첫 줄 고객명 인사", copied[:60])
    r.check("베오방음입니다." in copied and "견적서 관련해" in copied, "팔로업 본문(베오방음·견적서)")
    low = copied.lower()
    r.check(not any(w.lower() in low for w in BANNED), "팔로업 금지어 10종 없음", [w for w in BANNED if w.lower() in low])
    r.check(not any(w in copied for w in PROMISE), "팔로업 약속성 문구 없음", [w for w in PROMISE if w in copied])
    r.check("팔로업 문구를 복사했습니다" in text_of(pg, "#toast"), "복사 토스트 표시", text_of(pg, "#toast"))
    print("  copied follow-up text:\n    " + copied.replace("\n", "\n    "))
    # 7일+ 무응답 카드에서도 같은 문구가 정상 복사되는지
    pg.click('#ps-sent-chips [data-ps-sent-f="stale"]')
    pg.wait_for_timeout(200)
    pg.query_selector("#ps-sent-list [data-ps-follow]").click()
    pg.wait_for_timeout(300)
    copied2 = pg.evaluate("navigator.clipboard.readText()")
    r.check("고객님, 안녕하세요." in copied2 and "베오방음입니다." in copied2, "무응답 카드 팔로업 복사", copied2[:40])
    pg.click('#ps-sent-chips [data-ps-sent-f="all"]')
    pg.wait_for_timeout(200)

    # 7) 상담 메모 — 입력 후 디바운스 저장 → 새로고침 유지
    first_row = pg.locator("#ps-sent-list .ps-sent-row").first
    memo_txt = "2월 초 희망 · 예산 조율"
    first_row.locator("[data-ps-memo]").fill(memo_txt)
    pg.wait_for_timeout(1200)
    r.check(any(u.get("name") == "김민준" and u.get("memo") == memo_txt for u in state["updates"]),
            "메모 디바운스 서버 문서 저장", state["updates"][-1] if state["updates"] else None)
    # 두 번째 줄 메모는 포커스 아웃(change)에서 바로 저장
    second = pg.locator("#ps-sent-list .ps-sent-row").nth(1)
    second.locator("[data-ps-memo]").fill("통화 메모 — 계약금 조율")
    second.locator("[data-ps-memo]").press("Tab")
    pg.wait_for_timeout(500)
    r.check(any(u.get("name") == "최수아" and u.get("memo") == "통화 메모 — 계약금 조율" for u in state["updates"]),
            "메모 블러 시 즉시 저장", state["updates"][-1] if state["updates"] else None)
    shot_sent(pg, "pc_05_memo.png", 84)

    # 새로고침(같은 컨텍스트 = localStorage 유지 + 서버 목 응답 유지)
    pg.reload()
    pg.wait_for_selector('button[data-nav="price"]', state="visible", timeout=15000)
    if not pg.query_selector("#ps-sent"):
        pg.click('button[data-nav="price"]')
        pg.wait_for_selector("#ps-sent", timeout=8000)
    pg.wait_for_timeout(500)
    v1 = pg.locator("#ps-sent-list .ps-sent-row").first.locator("[data-ps-memo]").input_value()
    v2 = pg.locator("#ps-sent-list .ps-sent-row").nth(1).locator("[data-ps-memo]").input_value()
    r.check(v1 == memo_txt, "새로고침 뒤 첫 줄 메모 유지", v1)
    r.check(v2 == "통화 메모 — 계약금 조율", "새로고침 뒤 둘째 줄 메모 유지", v2)

    # 8) PC 가로 넘침 0
    ov = overflow_info(pg)
    r.check(ov["docScroll"] <= ov["inner"] + 1, "PC 가로 넘침 0", ov)
    r.check(ov["cardScroll"] <= ov["cardClient"] + 1, "PC 카드 내부 넘침 0", ov)

    r.check(len(errs) == 0, "PC JS 오류 0", errs[:3])
    if errs:
        print("  JSERR:", errs[:5])
    ctx.close()


def run_mobile(r, br, base, state):
    print("\n== Mobile 390 ==")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/rest/v1/rpc/**", rpc_handler(state))
    login_and_open(pg, base)

    cm = chip_map(pg)
    r.check(cm.get("all", [None])[0] == "전체 15" and cm.get("sent", [None])[0] == "발송·답장 대기 11", "모바일 칩 건수 동일", cm)
    r.check(count_rows(pg) == 12, "모바일 처음 12건")
    ov = overflow_info(pg)
    r.check(ov["docScroll"] <= 391 and ov["maxRight"] <= 391, "모바일 390 가로 넘침 0 (초기)", ov)

    pg.query_selector("#ps-sent").scroll_into_view_if_needed()
    pg.wait_for_timeout(300)
    shot_sent(pg, "m_01_viewport_initial.png", 150)
    r.check(chip_max_h(pg) <= 44, "모바일 칩 높이 정상(초기 · 44px 터치 기준)", chip_max_h(pg))

    # 더 보기
    pg.query_selector("#ps-sent-list .ps-sent-more").scroll_into_view_if_needed()
    pg.query_selector("#ps-sent-list .ps-sent-more").click()
    pg.wait_for_timeout(300)
    r.check(count_rows(pg) == 15, "모바일 더 보기 → 15건", count_rows(pg))
    ov = overflow_info(pg)
    r.check(ov["docScroll"] <= 391 and ov["maxRight"] <= 391, "모바일 390 가로 넘침 0 (15건)", ov)
    pg.screenshot(path=str(SHOTS / "m_02_viewport_more.png"))

    # 필터
    pg.click('#ps-sent-chips [data-ps-sent-f="stale"]')
    pg.wait_for_timeout(250)
    r.check(count_rows(pg) == 6, "모바일 무응답 칩 → 6건")
    shot_sent(pg, "m_03_viewport_stale.png", 150)
    ov = overflow_info(pg)
    r.check(ov["docScroll"] <= 391 and ov["maxRight"] <= 391, "모바일 390 가로 넘침 0 (무응답 필터)", ov)

    pg.click('#ps-sent-chips [data-ps-sent-f="all"]')
    pg.wait_for_timeout(200)

    # 검색
    pg.fill("#ps-sent-q", "판교")
    pg.wait_for_timeout(250)
    r.check(count_rows(pg) == 1, "모바일 검색 '판교' → 1건")
    r.check(chip_max_h(pg) <= 44, "모바일 검색 후 칩 높이 정상(44px 터치 기준)", chip_max_h(pg))
    shot_sent(pg, "m_04_viewport_search.png", 150)
    pg.click("#ps-sent-qclear")
    pg.wait_for_timeout(200)

    # 팔로업 복사
    pg.query_selector("#ps-sent-list [data-ps-follow]").click()
    pg.wait_for_timeout(400)
    copied = pg.evaluate("navigator.clipboard.readText()")
    r.check("고객님, 안녕하세요." in copied and "베오방음입니다." in copied, "모바일 팔로업 복사", copied[:40])

    # 메모 + 새로고침 유지
    memo_txt = "모바일에서 적은 상담 메모"
    pg.locator("#ps-sent-list .ps-sent-row").first.locator("[data-ps-memo]").fill(memo_txt)
    pg.wait_for_timeout(1200)
    pg.reload()
    pg.wait_for_selector('button[data-nav="price"]', state="visible", timeout=15000)
    if not pg.query_selector("#ps-sent"):
        pg.click('button[data-nav="price"]')
        pg.wait_for_selector("#ps-sent", timeout=8000)
    pg.wait_for_timeout(500)
    v = pg.locator("#ps-sent-list .ps-sent-row").first.locator("[data-ps-memo]").input_value()
    r.check(v == memo_txt, "모바일 새로고침 뒤 메모 유지", v)
    shot_sent(pg, "m_05_viewport_memo.png", 150)

    ov = overflow_info(pg)
    r.check(ov["docScroll"] <= 391 and ov["maxRight"] <= 391, "모바일 390 최종 가로 넘침 0", ov)
    r.check(len(errs) == 0, "모바일 JS 오류 0", errs[:3])
    ctx.close()


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port
    r = Runner()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            run_pc(r, br, base, make_state())
            run_mobile(r, br, base, make_state())
            br.close()
    finally:
        httpd.shutdown()
    print("\nRESULT: %d passed, %d failed" % (r.ok, len(r.fails)))
    for f in r.fails:
        print("  FAILED:", f)
    sys.exit(1 if r.fails else 0)


if __name__ == "__main__":
    main()
