#!/usr/bin/env python3
"""✨ admin 오늘 현장 3탭·자동갱신 + 상담 신청 불러오기·매물 링크 자동 채움 + 스마트 1순위 정렬 — 검증 (2027-01-01)

    python3 scripts/verify-admin-3tab-autofill-20270101.py --out /workspace/shots/admin-3tab-autofill-pr

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC·fetch-listing 은 route 에서 모의 응답(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명만 쓴다.
· 검증 항목
    V0  copy-guard --strict 0건 · pr-integrity(js/html) PASS
    V1  installOf()/stageOf() 서버 최신 우선 — 기기 옛 캐시(installDate·timeCleared·단계)를 무시하고
        서버 memo [설치일] 을 쓴다 (이석주 오늘 09:00 복구) · 이 기기가 더 최신이면 기기 값 유지 · stageOf 도 같은 규칙
    V2  오늘 날짜 · 시간 미정 안내 1줄 + 일정 탭 링크
    V3  결제·증빙 3탭 — 기본 탭 자동(rec.depType → tdTypeFromPay) · 카드별 저장 · 탭 전환 · 카드별 독립 · 상태 저장·복사 회귀 0
    V4  높이 — 정산 영역(③+④+⑤) 전/후 실측(모든 탭 50% 이하) · 문서 스크롤 높이 · 가로 넘침 0 · 콘솔/JS 에러 0
    V5  자동갱신 — 60초 미만 무동작 · 60초+ 데이터 변경 시 조용히 반영 · 입력 중이면 안전 배너만
    V6  #ext-modal 기존 견적·계약서 불러오기 — 스마트 1순위 정렬(1날짜+문서 / 2문서 / 3희망일+상담 / 4나머지) · 뱃지 · 검색 · 날짜 변경 재정렬
    V7  #ext-modal · #qi-modal 매물 링크 자동 채움(fetch-listing 모의) — 빈 칸만 채움 · 판매가 표시 · 실패 폴백
    V8  #qi-modal 상담 신청 불러오기 — 1탭 채움(성함·연락처·주소·층/엘베·제조사·등급·크기·매물 링크) · 금액은 비움 · 모든 칸 편집 가능 · 원본 무수정 · 쓰기 RPC 0
    V9  normalizeMapQuery 단위 테스트(부산시 → 부산광역시 …) · 네이버 지도 URL 전부 정규화
· 산출물: today-3tab-390.png · today-3tab-cash-390.png · today-3tab-tax-390.png · doc-autofill-390.png ·
          ext-pick-rank-390.png · today-3tab-1440.png · doc-autofill-1440.png · ext-pick-rank-1440.png · verify-result.json
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
_NOW = datetime.datetime.now(KST)
TODAY = _NOW.strftime("%Y-%m-%d")
REF = (_NOW.date() + datetime.timedelta(days=4)).strftime("%Y-%m-%d")     # 2027-01-05
REF2 = (_NOW.date() + datetime.timedelta(days=9)).strftime("%Y-%m-%d")    # 2027-01-10

MARK = "})();\n</script>"
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                      capture_output=True, text=True, check=True).stdout
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1

COMMON_HOOK = ("{state: state, qiOpen: qiOpen, extOpenAdd: extOpenAdd, extPickBuild: extPickBuild, render: render, "
               "installOf: installOf, stageOf: stageOf, tdRec: tdRec, schedItems: schedItems, tdTodayModels: tdTodayModels, "
               "getQI: function(){ return QI; }, extPickFill: extPickFill}")
NEW_HOOK = ("{state: state, qiOpen: qiOpen, extOpenAdd: extOpenAdd, extPickBuild: extPickBuild, render: render, "
            "installOf: installOf, stageOf: stageOf, tdRec: tdRec, schedItems: schedItems, tdTodayModels: tdTodayModels, "
            "getQI: function(){ return QI; }, extPickFill: extPickFill, normalizeMapQuery: normalizeMapQuery, "
            "naverMapUrl: naverMapUrl, alarmRouteUrls: alarmRouteUrls}")
P_NEW = ADMIN.replace(MARK, "\nwindow.__T = " + NEW_HOOK + ";\n" + MARK)
P_BASE = BASE.replace(MARK, "\nwindow.__T = " + COMMON_HOOK + ";\n" + MARK)

# ---------------- fixtures (가명만) ----------------
Q_ISEUK = "11111111-1111-1111-1111-111111111111"
Q_MISS = "22222222-2222-2222-2222-222222222222"
Q_LOCAL = "33333333-3333-3333-3333-333333333333"
Q_CASH = "44444444-4444-4444-4444-444444444444"
Q_TALK = "55555555-5555-5555-5555-555555555555"
Q_NEW1 = "66666666-6666-6666-6666-666666666666"
Q_SCHED = "77777777-7777-7777-7777-777777777777"
Q_LIST = "88888888-8888-8888-8888-888888888888"
Q_DOC1Q = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
Q_DOC2Q = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
X_DOC1 = "cccccccc-cccc-cccc-cccc-cccccccccccc"
X_DOC2 = "dddddddd-dddd-dddd-dddd-dddddddddddd"


def memo(*lines):
    return "\n".join(lines)


QUOTES = [
    # 이석주 — 서버가 최신(오늘 09:00 · 예약확정)인데 이 기기 캐시는 옛 값(timeCleared·상담중)
    {"id": Q_ISEUK, "customer_name": "이석주", "customer_phone": "010-1111-2222", "brand": "소리지오", "booth_type": "슈퍼싱글",
     "width_mm": 1938, "depth_mm": 1938, "height_mm": 2265, "from_region": "경기도 수원시 장안구 정자2동", "from_floor": "3층", "from_elevator": "있음",
     "to_region": "서울 강서구 567-8", "to_floor": "2층", "to_elevator": "없음",
     "memo": memo("[금액] 공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000 / 계약금 300,000", "[진행]예약확정", "[설치일]" + TODAY + " 09:00", "[결제·증빙] 카드결제"),
     "status": "contacted", "desired_date": None, "created_at": "2026-12-30T01:00:00Z", "updated_at": "2026-12-31T15:24:16Z"},
    # 박시간 — 오늘 날짜인데 시작 시각이 없어 오늘 현장에서 빠지는 건(안내 대상)
    {"id": Q_MISS, "customer_name": "박시간", "customer_phone": "010-7777-8888", "brand": "드림디자인", "booth_type": "더블",
     "width_mm": 2000, "depth_mm": 1800, "height_mm": 2200, "from_region": "서울 영등포구 ○○로 10", "from_floor": "2층", "from_elevator": "있음",
     "to_region": "경기 부천시 ○○로 20", "to_floor": "3층", "to_elevator": "없음",
     "memo": memo("[진행]예약확정", "[설치일]" + TODAY), "status": "contacted", "desired_date": None,
     "created_at": "2026-12-29T03:00:00Z", "updated_at": "2026-12-31T08:00:00Z"},
    # 김로컬 — 이 기기 캐시가 서버보다 최신(오늘 10:30) → 기기 값 유지
    {"id": Q_LOCAL, "customer_name": "김로컬", "customer_phone": "010-3333-4444", "brand": "드림디자인", "booth_type": "더블",
     "width_mm": 2300, "depth_mm": 1800, "height_mm": 2100, "from_region": "서울 마포구 ○○로 33", "from_floor": "3층", "from_elevator": "있음",
     "to_region": "경기 고양시 ○○로 44", "to_floor": "2층", "to_elevator": "없음",
     "memo": memo("[금액] 공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000 / 계약금 300,000", "[진행]예약확정", "[설치일]2026-12-28 09:00", "[결제·증빙] 세금계산서"),
     "status": "contacted", "desired_date": None, "created_at": "2026-12-29T01:00:00Z", "updated_at": "2026-12-31T10:00:00Z"},
    # 홍현금 — 결제수단 현금영수증 → 기본 탭 현금영수증
    {"id": Q_CASH, "customer_name": "홍현금", "customer_phone": "010-5555-6666", "brand": "조용한청년들", "booth_type": "슈퍼싱글 플러스",
     "width_mm": 2000, "depth_mm": 2000, "height_mm": 2200, "from_region": "경기도 부천시 ○○로 55", "from_floor": "1층", "from_elevator": "없음",
     "to_region": "인천시 연수구 ○○로 66", "to_floor": "4층", "to_elevator": "있음",
     "memo": memo("[진행]예약확정", "[설치일]" + TODAY + " 13:00", "[결제·증빙] 현금영수증"),
     "status": "contacted", "desired_date": None, "created_at": "2026-12-29T05:00:00Z", "updated_at": "2026-12-31T09:00:00Z"},
    # 강상담 — 희망일 REF + 상담중(talk) → 3순위
    {"id": Q_TALK, "customer_name": "강상담", "customer_phone": "010-2468-1357", "brand": "드림디자인", "booth_type": "더블",
     "width_mm": 2300, "depth_mm": 1800, "height_mm": 2100, "from_region": "서울 마포구 ○○로 33", "from_floor": "3층", "from_elevator": "있음",
     "to_region": "경기 고양시 ○○로 44", "to_floor": "2층", "to_elevator": "없음",
     "memo": memo("방음부스 이전 문의드립니다", "[진행]상담중"), "status": "contacted", "desired_date": REF,
     "created_at": "2026-12-30T10:00:00Z", "updated_at": "2026-12-31T14:00:00Z"},
    # 윤미정 — 신규 접수(일정 미등록 · 최신 업데이트)
    {"id": Q_NEW1, "customer_name": "윤미정", "customer_phone": "010-1357-2468", "brand": "", "booth_type": "",
     "width_mm": None, "depth_mm": None, "height_mm": None, "from_region": "서울 은평구 ○○로 70", "from_floor": "1층", "from_elevator": "있음",
     "to_region": "경기 파주시 ○○로 80", "to_floor": "2층", "to_elevator": "없음",
     "memo": memo("방음부스 문의"), "status": "new", "desired_date": None,
     "created_at": "2026-12-31T13:00:00Z", "updated_at": "2026-12-31T13:00:00Z"},
    # 이미등록 — REF 예약확정 (달력에 올라간 건 · 일정 등록됨)
    {"id": Q_SCHED, "customer_name": "이미등록", "customer_phone": "010-8642-9753", "brand": "베오방음", "booth_type": "슈퍼싱글",
     "width_mm": 1500, "depth_mm": 1800, "height_mm": 2200, "from_region": "서울 성동구 ○○로 90", "from_floor": "2층", "from_elevator": "있음",
     "to_region": "서울 광진구 ○○로 91", "to_floor": "5층", "to_elevator": "있음",
     "memo": memo("[진행]예약확정", "[설치일]" + REF + " 09:00"), "status": "contacted", "desired_date": None,
     "created_at": "2026-12-28T02:00:00Z", "updated_at": "2026-12-31T07:00:00Z"},
    # 박매물 — [매물 링크] 있음 · 규격 없음(매물 링크가 채워 줄 빈 칸)
    {"id": Q_LIST, "customer_name": "박매물", "customer_phone": "010-9999-0000", "brand": "", "booth_type": "",
     "width_mm": None, "depth_mm": None, "height_mm": None, "from_region": "", "from_floor": "", "from_elevator": None,
     "to_region": "서울 노원구 ○○로 1", "to_floor": "3층", "to_elevator": "있음",
     "memo": memo("방음부스 구매 후 이전 문의", "[매물 링크] https://www.daangn.com/articles/1313817750", "[결제·증빙] 카드결제"),
     "status": "contacted", "desired_date": None, "created_at": "2026-12-31T11:00:00Z", "updated_at": "2026-12-31T11:00:00Z"},
    # 보낸 견적서와 이어진 접수 (문서 항목이 대신 목록에 올라간다)
    {"id": Q_DOC1Q, "customer_name": "정문서", "customer_phone": "010-2222-3333", "brand": "드림디자인", "booth_type": "더블",
     "width_mm": 2300, "depth_mm": 1800, "height_mm": 2100, "from_region": "서울 마포구 ○○로 33", "from_floor": "3층", "from_elevator": "있음",
     "to_region": "경기 고양시 ○○로 44", "to_floor": "2층", "to_elevator": "없음",
     "memo": memo("[진행]신규"), "status": "new", "desired_date": REF,
     "created_at": "2026-12-30T06:00:00Z", "updated_at": "2026-12-31T06:00:00Z"},
    {"id": Q_DOC2Q, "customer_name": "한발송", "customer_phone": "010-3333-4444", "brand": "소리지오", "booth_type": "슈퍼싱글",
     "width_mm": 1938, "depth_mm": 1938, "height_mm": 2265, "from_region": "경기도 수원시 장안구 정자2동", "from_floor": "3층", "from_elevator": "있음",
     "to_region": "서울 서초구 ○○로 5", "to_floor": "4층", "to_elevator": "있음",
     "memo": memo("[진행]신규"), "status": "new", "desired_date": None,
     "created_at": "2026-12-29T06:00:00Z", "updated_at": "2026-12-31T05:30:00Z"},
]

DOC1 = {
    "kind": "견적서", "pay": "카드결제", "qtype": "이전설치", "isNew": False, "name": "정문서", "phone": "010-2222-3333",
    "date": "2026-12-31", "workDate": REF, "workTime": "09:00", "workDays": 1,
    "fromPlace": "서울 마포구 ○○로 33 · 3층 · 엘리베이터 있음", "place": "경기 고양시 ○○로 44 · 2층",
    "maker": "드림디자인", "grade": "더블", "wmm": "2300", "dmm": "1800", "hmm": "2100",
    "spec": "드림디자인 · 더블 · 2,300 × 1,800 × 2,100 mm",
    "headline": "방음부스 이전 설치 · 드림디자인 · 더블 · 2,300 × 1,800 × 2,100 mm",
    "items": [{"name": "방음부스 이전 설치", "spec": "드림디자인 · 더블 · 2,300 × 1,800 × 2,100 mm", "qty": 1, "amt": 1100000}],
    "vatIncluded": True, "deposit": "", "disc": 0, "discLabel": "대표 특별 할인",
    "options": [], "notes": "본 견적서의 유효기간은 작성일로부터 7일입니다.",
    "docNo": "BEO-Q-20261231-1010", "sentAt": "2026-12-31T05:00:00Z", "quoteId": Q_DOC1Q,
    "ladderFrom": False, "ladderTo": False, "carryFrom": False, "carryTo": False, "airconMode": "", "airconAmt": "",
}
DOC2 = {
    "kind": "견적서", "pay": "세금계산서", "qtype": "이전설치", "isNew": False, "name": "한발송", "phone": "010-3333-4444",
    "date": "2026-12-30", "workDate": REF2, "workTime": "09:00", "workDays": 1,
    "fromPlace": "경기도 수원시 장안구 정자2동 · 3층 · 엘리베이터 있음", "place": "서울 서초구 ○○로 5 · 4층",
    "maker": "소리지오", "grade": "슈퍼싱글", "wmm": "1938", "dmm": "1938", "hmm": "2265",
    "spec": "소리지오 · 슈퍼싱글 · 1,938 × 1,938 × 2,265 mm",
    "headline": "방음부스 이전 설치 · 소리지오 · 슈퍼싱글 · 1,938 × 1,938 × 2,265 mm",
    "items": [{"name": "방음부스 이전 설치", "spec": "소리지오 · 슈퍼싱글 · 1,938 × 1,938 × 2,265 mm", "qty": 1, "amt": 900000}],
    "vatIncluded": True, "deposit": "", "disc": 0, "discLabel": "대표 특별 할인",
    "options": [], "notes": "본 견적서의 유효기간은 작성일로부터 7일입니다.",
    "docNo": "BEO-Q-20261230-1009", "sentAt": "2026-12-31T04:00:00Z", "quoteId": Q_DOC2Q,
    "ladderFrom": False, "ladderTo": False, "carryFrom": False, "carryTo": False, "airconMode": "", "airconAmt": "",
}


def ext_doc_row(xid, doc, name, phone, updated):
    m = {"v": 4, "kind": "이전", "stage": "reserved", "date": doc["workDate"], "doc": doc, "docOnly": 1, "at": updated}
    return {"id": xid, "customer_name": name, "customer_phone": phone, "brand": doc["maker"], "booth_type": doc["grade"],
            "width_mm": int(doc["wmm"]), "depth_mm": int(doc["dmm"]), "height_mm": int(doc["hmm"]),
            "from_region": "", "from_floor": "", "from_elevator": None, "to_region": "", "to_floor": "", "to_elevator": None,
            "memo": "[외부계약] " + json.dumps(m, ensure_ascii=False), "status": "new", "desired_date": doc["workDate"],
            "created_at": updated, "updated_at": updated}


QUOTES += [ext_doc_row(X_DOC1, DOC1, "정문서", "010-2222-3333", "2026-12-31T05:00:00Z"),
           ext_doc_row(X_DOC2, DOC2, "한발송", "010-3333-4444", "2026-12-31T04:00:00Z")]

# 지도 안전장치 테스트용 — 설치지가 ‘부산시 해운대구’(도로명·번지 없음 · 축약형), 해체지는 상세주소 있음
Q_BUSAN = "12121212-1212-1212-1212-121212121212"
Q_BUSAN_ROW = {"id": Q_BUSAN, "customer_name": "부산시험", "customer_phone": "010-5151-6161", "brand": "베오방음", "booth_type": "슈퍼싱글",
               "width_mm": 1500, "depth_mm": 1800, "height_mm": 2200,
               "from_region": "부산시 해운대구 우동2로 32번길 43-9", "from_floor": "3층", "from_elevator": "있음",
               "to_region": "부산시 해운대구", "to_floor": "", "to_elevator": "있음",
               "memo": memo("[진행]예약확정", "[설치일]" + TODAY + " 11:00", "[결제·증빙] 카드결제"),
               "status": "contacted", "desired_date": None, "created_at": "2026-12-30T09:00:00Z", "updated_at": "2026-12-31T16:00:00Z"}

# 기기 캐시(beo-pipeline-v1) — 이석주는 옛 값(시각 없음·timeCleared·상담중), 김로컬은 서버보다 최신
PIPE_STALE = {
    Q_ISEUK: {"installDate": TODAY, "installTime": "", "timeCleared": True, "noDate": False, "stage": "talk",
              "at": "2026-12-30T02:00:00.000Z"},
    Q_LOCAL: {"installDate": TODAY, "installTime": "10:30", "stage": "reserved", "at": "2026-12-31T20:00:00.000Z"},
}

LISTING_MOCK = {
    "ok": True, "kind": "listing", "source": "daangn",
    "inputUrl": "https://www.daangn.com/articles/1313817750",
    "url": "https://www.daangn.com/kr/buy-sell/sorio-booth/",
    "title": "소리지오 방음부스", "price": 1000000, "region": "경기도 수원시 장안구 정자2동",
    "description": "외경 1938 x 1938 x 2265 / 싱글 / 소리지오", "status": "active", "statusLabel": "판매중",
    "images": [], "seller": "판매자",
    "parsed": {"brand": "소리지오", "width": 1938, "depth": 1938, "height": 2265, "grade": "슈퍼싱글", "options": [], "typeRaw": "싱글", "condition": "", "model": ""},
    "fetchedAt": "2027-01-01T00:00:00.000Z",
}

STATE = {"quotes": list(QUOTES), "calls": [], "fetches": [], "listing_status": 200, "mutated": 0}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _send(self, body):
        b = body.encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/admin.html":
            return self._send(P_NEW)
        if p == "/admin-base.html":
            return self._send(P_BASE)
        return super().do_GET()


def rpc(route):
    name = route.request.url.rstrip("/").split("/")[-1]
    try:
        body = json.loads(route.request.post_data or "{}")
    except Exception:
        body = {}
    STATE["calls"].append([name, body.get("p_action") or ""])
    if name == "relocation_admin":
        out = {"ok": True, "quotes": STATE["quotes"]}
    elif name == "market_admin":
        out = {"ok": True, "listings": [], "inquiries": []}
    elif name == "market_admin_v2":
        out = {"ok": True, "listings": []}
    elif name == "market_chat_admin_rooms":
        out = {"ok": True, "rooms": []}
    elif name == "care_admin":
        out = {"ok": True, "orders": [], "inquiries": []}
    else:
        out = {"ok": False}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def fetch_listing(route):
    try:
        body = json.loads(route.request.post_data or "{}")
    except Exception:
        body = {}
    STATE["fetches"].append(body.get("url"))
    if STATE["listing_status"] != 200:
        route.fulfill(status=STATE["listing_status"], content_type="application/json", body='{"ok":false}')
        return
    route.fulfill(status=200, content_type="application/json", body=json.dumps(LISTING_MOCK))


SEED_JS = r"""
localStorage.setItem('beo_relocation_admin_key', 'test-key');
localStorage.setItem('beo-pipeline-v1', JSON.stringify(__PIPE__));
if (__SETTLE__) localStorage.setItem('beo_today_settle_v1', JSON.stringify(__SETTLE__));
window.__shift = 0;
(function(){ var real = Date.now.bind(Date); Date.now = function(){ return real() + (window.__shift || 0); }; })();
"""

TABS_JS = r"""() => Array.from(document.querySelectorAll('.td-card')).map(c => {
  const sel = c.querySelector('[data-td-sttab][aria-selected="true"]');
  return { id: c.getAttribute('data-td-card'), name: (c.querySelector('.td-name')||{}).textContent,
    when: (c.querySelector('.td-when')||{}).textContent,
    tab: sel ? sel.getAttribute('data-td-sttab') : null,
    panels: Array.from(c.querySelectorAll('[data-td-stpanel]')).filter(p => !p.hidden).map(p => p.getAttribute('data-td-stpanel')), 
    tabBtns: Array.from(c.querySelectorAll('[data-td-sttab]')).map(b => ({v: b.getAttribute('data-td-sttab'), h: Math.round(b.getBoundingClientRect().height), t: b.innerText.trim(), sel: b.getAttribute('aria-selected'), role: b.getAttribute('role')})) };
})"""

HEIGHT_JS = r"""() => {
  const out = { docH: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth, iw: window.innerWidth, cards: [] };
  Array.from(document.querySelectorAll('.td-card')).forEach(c => {
    const r = c.getBoundingClientRect();
    let thirdTop = null, thirdEl = null;
    Array.from(c.querySelectorAll('.td-sec')).forEach(s => { const h = s.querySelector('.td-sec-h'); if (h && h.textContent.indexOf('잔금') >= 0) { thirdTop = s.getBoundingClientRect().top; thirdEl = s; } });
    out.cards.push({ name: (c.querySelector('.td-name')||{}).textContent, h: Math.round(r.height),
      settleH: thirdTop == null ? null : Math.round(r.bottom - thirdTop),
      sec3H: thirdEl ? Math.round(thirdEl.getBoundingClientRect().height) : null,
      tab: (c.querySelector('[data-td-sttab][aria-selected="true"]')||{}).getAttribute ? c.querySelector('[data-td-sttab][aria-selected="true"]').getAttribute('data-td-sttab') : null });
  });
  return out;
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/admin-3tab-autofill-pr")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    shot = lambda n: str(out / n)

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            fails.append(label + ((" — " + str(extra)[:400]) if extra else ""))
            print("  FAIL  " + label + ((" — " + str(extra)[:400]) if extra else ""))

    report = {"today": TODAY, "ref": REF, "ref2": REF2}

    # ---------- V0 정적 게이트 ----------
    print("\n== V0. copy-guard --strict · pr-integrity(js/html) ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"], capture_output=True, text=True, cwd=str(ROOT))
    check(cg.returncode == 0, "V0-1 copy-guard --strict 검출 0건 (exit 0)", (cg.stdout or "")[-300:])
    env = dict(os.environ)
    if pathlib.Path("/workspace/.tools/node/bin/node").is_file():
        env["NODE"] = "/workspace/.tools/node/bin/node"
    pi_js = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-pr-integrity.py"), "--only", "js"], capture_output=True, text=True, cwd=str(ROOT), env=env)
    check(pi_js.returncode == 0 and "PASS" in (pi_js.stdout or ""), "V0-2 pr-integrity --only js PASS", (pi_js.stdout or "")[-300:])
    pi_html = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-pr-integrity.py"), "--only", "html"], capture_output=True, text=True, cwd=str(ROOT))
    check(pi_html.returncode == 0 and "PASS" in (pi_html.stdout or ""), "V0-3 pr-integrity --only html PASS", (pi_html.stdout or "")[-300:])
    # 정적 — 새 버튼/속성 존재
    for needle, label in (
        ('id="admin-refresh-banner"', "V0-4 안전 배너 요소 존재"),
        ('data-td-sttab="', "V0-5 3탭 버튼 렌더 코드 존재"),
        ('id="ext-pick-box"', "V0-6 ext 불러오기 박스 유지"),
        ('id="ext-list-box"', "V0-7 ext 매물 링크 박스 존재"),
        ('id="qi-pick-box"', "V0-8 qi 상담 신청 불러오기 박스 존재"),
        ("beo_today_settle_v1", "V0-9 카드별 3탭 저장 키 beo_today_settle_v1 사용"),
        ("function normalizeMapQuery(", "V0-10 normalizeMapQuery 함수 존재"),
    ):
        check(needle in ADMIN, label, needle)
    check(ADMIN.count("state.tdTaxPart =") == 0 and ADMIN.count("state.tdTaxPart ===") == 0 and ADMIN.count("state.tdTaxPart ==") == 0,
          "V0-11 공용 state.tdTaxPart 코드 사용 0 (주석 언급만 남음)", ADMIN.count("state.tdTaxPart"))

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    page_errs = []

    def seed(page, pipe=None, settle=None):
        js = SEED_JS.replace("__PIPE__", json.dumps(pipe if pipe is not None else PIPE_STALE)).replace("__SETTLE__", json.dumps(settle) if settle else "null")
        page.add_init_script(js)

    def wire(ctx, pg):
        ctx.route("**/rest/v1/rpc/**", rpc)
        ctx.route("**/functions/v1/fetch-listing", fetch_listing)
        pg.on("pageerror", lambda e: page_errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: page_errs.append("console: " + m.text) if (m.type == "error" and "Failed to load resource" not in m.text) else None)

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # =====================================================================
        # PAGE A — 모바일 390×844 : V1 installOf/stageOf · V2 안내 · V3 3탭
        # =====================================================================
        print("\n== V1. installOf()/stageOf() — 서버가 최신이면 서버 memo 우선 ==")
        ctxA = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                              timezone_id="Asia/Seoul", locale="ko-KR")
        ctxA.grant_permissions(["clipboard-read", "clipboard-write"])
        pg = ctxA.new_page()
        wire(ctxA, pg)
        seed(pg)
        pg.goto(base + "/admin.html")
        pg.wait_for_timeout(1300)
        pg.evaluate("() => document.fonts.ready.then(() => true)")

        ins = pg.evaluate("() => { const q = window.__T.state.quotes; const by = n => q.find(x => x.customer_name === n); return {"
                          " iseuk: window.__T.installOf(by('이석주')), iseukStage: window.__T.stageOf(by('이석주')),"
                          " local: window.__T.installOf(by('김로컬')), localStage: window.__T.stageOf(by('김로컬')) }; }")
        check(ins["iseuk"] == {"date": TODAY, "time": "09:00"}, "V1-1 이석주 — 서버(updated_at 최신) [설치일] %s 09:00 이 이 기기 옛 캐시를 이김" % TODAY, ins["iseuk"])
        check(ins["iseukStage"] == "reserved", "V1-2 이석주 stageOf — 서버 [진행]예약확정 (기기 캐시 '상담중' 무시)", ins["iseukStage"])
        check(ins["local"] == {"date": TODAY, "time": "10:30"}, "V1-3 김로컬 — 이 기기 저장(at)이 서버보다 최신이면 기기 값 유지(10:30)", ins["local"])
        check(ins["localStage"] == "reserved", "V1-4 김로컬 stageOf 도 기기 값 유지", ins["localStage"])

        cards = pg.evaluate(TABS_JS)
        byname = {c["name"]: c for c in cards}
        check("이석주" in byname and "09:00" in (byname["이석주"]["when"] or ""), "V1-5 오늘 현장에 이석주 카드 · ‘오늘 09:00 시작’ 표시", cards)
        check("김로컬" in byname and "10:30" in (byname["김로컬"]["when"] or ""), "V1-6 김로컬 10:30 표시", byname.get("김로컬"))
        check("홍현금" in byname and "13:00" in (byname["홍현금"]["when"] or ""), "V1-7 홍현금 13:00 표시", byname.get("홍현금"))
        check("박시간" not in byname, "V1-8 시간 미정(오늘 날짜만 있는) 박시간은 오늘 현장 카드에서 빠짐(안내로 대체)", list(byname.keys()))
        report["v1"] = {"installOf": ins, "todayCards": [c["name"] for c in cards]}

        print("\n== V2. 오늘 날짜 · 시간 미정 안내 ==")
        nt = pg.evaluate("() => { const n = document.querySelector('.td-notice'); return n ? {txt: n.innerText.replace(/\\s+/g,' ').trim(), btn: !!n.querySelector('[data-td-goto=\"sched\"]')} : null; }")
        check(nt and "오늘 날짜 · 시간 미정 1건 — 일정 탭에서 시작 시각을 입력해 주세요" in nt["txt"], "V2-1 상단 안내 1줄 문구", nt)
        check(nt and nt["btn"], "V2-2 일정 탭 링크 버튼 표시", nt)
        pg.locator(".td-notice-go").click()
        pg.wait_for_timeout(500)
        check(pg.evaluate("() => window.__T.state.nav") == "sched", "V2-3 링크 누르면 일정 탭으로 이동", pg.evaluate("() => window.__T.state.nav"))
        pg.locator('[data-nav="today"]').click()
        pg.wait_for_timeout(500)

        print("\n== V3. 결제·증빙 3탭 ==")
        cards = pg.evaluate(TABS_JS)
        byname = {c["name"]: c for c in cards}
        check(byname["이석주"]["tab"] == "카드" and byname["이석주"]["panels"] == ["카드"], "V3-1a 이석주(결제수단 카드결제 → 기본 탭 카드결제 · 카드 패널만 보임)", byname["이석주"])
        check(byname["김로컬"]["tab"] == "세금계산서" and byname["김로컬"]["panels"] == ["세금계산서"], "V3-1b 김로컬(결제수단 세금계산서 → 기본 탭 세금계산서)", byname["김로컬"])
        check(byname["홍현금"]["tab"] == "현금영수증" and byname["홍현금"]["panels"] == ["현금영수증"], "V3-1c 홍현금(결제수단 현금영수증 → 기본 탭 현금영수증)", byname["홍현금"])
        tb = byname["이석주"]["tabBtns"]
        check([b["t"] for b in tb] == ["💳 카드결제", "🧾 현금영수증", "📄 세금계산서"] and all(b["h"] >= 44 for b in tb) and all(b["role"] == "tab" for b in tb),
              "V3-2 탭 3개 — 라벨 · role=tab · 터치 높이 ≥44px", tb)
        check(all(b["sel"] == ("true" if b["v"] == "카드" else "false") for b in tb), "V3-3 aria-selected 가 기본 탭과 일치", tb)

        # 탭 전환 — 한 카드만 바꾸고 다른 카드는 그대로
        pg.click('[data-td-card="%s"] [data-td-sttab="현금영수증"]' % Q_ISEUK)
        pg.wait_for_timeout(250)
        c2 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        check(c2[Q_ISEUK]["tab"] == "현금영수증" and c2[Q_ISEUK]["panels"] == ["현금영수증"], "V3-4a 이석주 현금영수증 탭 클릭 → 현금 패널만 보임", c2[Q_ISEUK])
        check(c2[Q_LOCAL]["tab"] == "세금계산서", "V3-4b 다른 카드(김로컬) 탭은 그대로 — 카드별 독립", c2[Q_LOCAL])
        pg.click('[data-td-card="%s"] [data-td-sttab="세금계산서"]' % Q_ISEUK)
        pg.wait_for_timeout(250)
        c2 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        check(c2[Q_ISEUK]["tab"] == "세금계산서" and c2[Q_ISEUK]["panels"] == ["세금계산서"], "V3-4c 세금계산서 탭 클릭 → 세금 패널만 보임", c2[Q_ISEUK])
        vis = pg.evaluate("""() => { const c = document.querySelector('[data-td-card="%s"]'); const p = c.querySelector('[data-td-stpanel="세금계산서"]');
            return {email: !!p.querySelector('[data-td-email]'), doc: !!p.querySelector('[data-td-doc-input]'), part: Array.from(p.querySelectorAll('[data-td-taxpart]')).map(b=>[b.getAttribute('data-td-taxpart'), b.getAttribute('aria-pressed')]), copy: !!p.querySelector('[data-td-copy="tax-request"]'), heading: (p.querySelector('.td-receipt-h')||{}).offsetParent === null }; }""" % Q_ISEUK)
        check(vis["email"] and vis["doc"] and vis["copy"] and vis["part"] == [["dep", "false"], ["bal", "true"]],
              "V3-5 세금 탭 안 — 이메일·사업자등록증 첨부·복사 CTA·금액 구분(잔금분 기본) 그대로", vis)
        pg.click('[data-td-card="%s"] [data-td-sttab="카드"]' % Q_ISEUK)
        pg.wait_for_timeout(250)
        cinfo = pg.evaluate("""() => { const c = document.querySelector('[data-td-card="%s"]'); const p = c.querySelector('[data-td-stpanel="카드"]');
            return {panels: Array.from(c.querySelectorAll('[data-td-stpanel]')).filter(x=>!x.hidden).map(x=>x.getAttribute('data-td-stpanel')),
              payhere: !!p.querySelector('[data-td-copy="payhere-request"]'), amt: (p.querySelector('[data-td-m="st-card-amt"]')||{}).textContent,
              done: (p.querySelector('[data-td-stdone="bal"]')||{}).textContent}; }""" % Q_ISEUK)
        check(cinfo["panels"] == ["카드"] and cinfo["payhere"] and cinfo["amt"] and "800,000" in cinfo["amt"] and cinfo["done"] == "발급 전",
              "V3-6 카드결제 탭 — 잔금 금액(800,000원) · 페이히어 CTA · 카드 증빙 완료 상태", cinfo)

        # 저장 — 카드별 localStorage
        st = pg.evaluate("() => JSON.parse(localStorage.getItem('beo_today_settle_v1')||'{}')")
        check(st.get(Q_ISEUK, {}).get("tab") == "카드" and st.get(Q_ISEUK, {}).get("balType") == "카드", "V3-7a 선택 탭이 카드별로 beo_today_settle_v1(rec.tab·balType)에 저장", st.get(Q_ISEUK))

        # 금액 구분 카드별 분리 — 예전 공용 state.tdTaxPart(1개) 버그 수정 확인
        pg.click('[data-td-card="%s"] [data-td-sttab="세금계산서"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        pg.click('[data-td-card="%s"] [data-td-taxpart="dep"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        st = pg.evaluate("() => JSON.parse(localStorage.getItem('beo_today_settle_v1')||'{}')")
        c2 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        tparts = pg.evaluate("""() => { const o = {}; document.querySelectorAll('.td-card').forEach(c => { const b = c.querySelector('[data-td-taxpart][aria-pressed="true"]'); o[c.getAttribute('data-td-card')] = b ? b.getAttribute('data-td-taxpart') : null; }); return o; }""")
        check(st.get(Q_ISEUK, {}).get("taxPart") == "dep" and tparts.get(Q_ISEUK) == "dep" and tparts.get(Q_LOCAL) == "bal",
              "V3-7b 세금계산서 금액 구분(계약금분) 이 카드에만 적용 — 다른 카드(김로컬)는 잔금분 유지", tparts)
        pg.click('[data-td-card="%s"] [data-td-sttab="현금영수증"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        pg.click('[data-td-card="%s"] [data-td-cashpart="dep"]' % Q_ISEUK)
        pg.wait_for_timeout(150)
        st = pg.evaluate("() => JSON.parse(localStorage.getItem('beo_today_settle_v1')||'{}')")
        check(st.get(Q_ISEUK, {}).get("cashPart") == "dep" and st.get(Q_CASH, {}).get("cashPart", "bal") == "bal",
              "V3-7c 현금영수증 금액 구분도 카드별 저장", {k: v.get("cashPart") for k, v in st.items()})

        # 발급 완료 상태 저장 + 요약 + 카드 증빙 미러
        pg.click('[data-td-card="%s"] [data-td-sttab="카드"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        pg.click('[data-td-card="%s"] [data-td-seg="done"][data-td-part="bal"][data-td-val="1"]' % Q_ISEUK)
        pg.wait_for_timeout(250)
        stt = pg.evaluate("""() => { const c = document.querySelector('[data-td-card="%s"]');
            return { rec: window.__T.tdRec('%s'), badge: (c.querySelector('[data-td-badge="bal"]')||{}).textContent,
              mirror: (c.querySelector('[data-td-stdone="bal"]')||{}).textContent, sum: (document.querySelector('[data-td-sumbar]')||{}).innerText.replace(/\\s+/g,' ') }; }""" % (Q_ISEUK, Q_ISEUK))
        check(stt["rec"]["balDone"] is True and "발급 완료" in (stt["badge"] or "") and "발급 완료" in (stt["mirror"] or "") and "발급 완료 1" in stt["sum"],
              "V3-8 발급 완료 상태 저장 · 배지/카드 미러/요약(발급 완료 1) 갱신", stt)

        # 복사 CTA — 페이히어 / 세금계산서 / 현금영수증
        pg.click('[data-td-card="%s"] [data-td-stpanel="카드"] [data-td-copy="payhere-request"]' % Q_ISEUK)
        pg.wait_for_timeout(350)
        t1 = pg.evaluate("() => document.getElementById('toast').textContent")
        check("페이히어 발송 요청 복사됨" in t1, "V3-9a 카드 탭 페이히어 CTA → 복사 토스트", t1)
        pg.click('[data-td-card="%s"] [data-td-sttab="세금계산서"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        pg.fill('[data-td-card="%s"] [data-td-email]' % Q_ISEUK, "customer@example.com")
        pg.click('[data-td-card="%s"] [data-td-stpanel="세금계산서"] [data-td-copy="tax-request"]' % Q_ISEUK)
        pg.wait_for_timeout(350)
        t2 = pg.evaluate("() => document.getElementById('toast').textContent")
        clip = ""
        try:
            clip = pg.evaluate("() => navigator.clipboard.readText()")
        except Exception:
            clip = ""
        check("발급 요청 문구 복사됨" in t2 and ("세금계산서 발급 요청" in clip) and ("계약금분" in clip), "V3-9b 세금 탭 CTA → 발급 요청 문구 복사(계약금분 기준 반영)", {"toast": t2, "clip": clip[:160]})
        pg.click('[data-td-card="%s"] [data-td-sttab="현금영수증"]' % Q_ISEUK)
        pg.wait_for_timeout(200)
        pg.click('[data-td-card="%s"] [data-td-stpanel="현금영수증"] [data-td-copy="cash-request"]' % Q_ISEUK)
        pg.wait_for_timeout(350)
        t3 = pg.evaluate("() => document.getElementById('toast').textContent")
        check("현금영수증 발급 요청" in t3, "V3-9c 현금 탭 CTA → 현금영수증 발급 요청 복사 토스트", t3)

        # 카드별 탭 기억 — 새로고침 후에도 이석주는 세금계산서 탭(마지막 선택)·김로컬은 기본 세금계산서
        pg.reload()
        pg.wait_for_timeout(1200)
        c3 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        check(c3[Q_ISEUK]["tab"] == "현금영수증", "V3-10 새로고침 후에도 카드별 마지막 탭 유지(이석주 = 현금영수증)", c3[Q_ISEUK]["tab"])
        check(c3[Q_CASH]["tab"] == "현금영수증" and c3[Q_LOCAL]["tab"] == "세금계산서", "V3-11 다른 카드 기본 탭 유지", [c3[Q_CASH]["tab"], c3[Q_LOCAL]["tab"]])

        # depType 우선 규칙 — 저장된 탭이 없는 카드(이석주)에 rec.depType='현금영수증' 심으면 기본 탭이 현금영수증
        pg.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('beo_today_settle_v1')||'{}'); s[id] = {depType:'현금영수증'}; localStorage.setItem('beo_today_settle_v1', JSON.stringify(s)); }""", Q_ISEUK)
        pg.reload()
        pg.wait_for_timeout(1200)
        c4 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        check(c4[Q_ISEUK]["tab"] == "현금영수증", "V3-12 저장 탭이 없으면 rec.depType(계약금 받은 방식) 이 기본 탭", c4[Q_ISEUK]["tab"])
        # rec.tab 이 depType 보다 우선
        pg.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('beo_today_settle_v1')||'{}'); s[id] = {depType:'현금영수증', tab:'세금계산서'}; localStorage.setItem('beo_today_settle_v1', JSON.stringify(s)); }""", Q_ISEUK)
        pg.reload()
        pg.wait_for_timeout(1200)
        c5 = {c["id"]: c for c in pg.evaluate(TABS_JS)}
        check(c5[Q_ISEUK]["tab"] == "세금계산서", "V3-13 저장된 탭(rec.tab)이 depType 보다 우선", c5[Q_ISEUK]["tab"])

        # V4 가로 넘침 · 콘솔 에러(모바일)
        ov = pg.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        check(ov["sw"] <= ov["iw"] + 1, "V4-1 390px 가로 넘침 0", ov)

        # ---------- 스크린샷: 오늘 현장 3탭 ----------
        # 깨끗한 기본 상태(카드 탭)로 다시 열어 캡처
        pg.evaluate("() => localStorage.removeItem('beo_today_settle_v1')")
        pg.evaluate("""() => { const s = {}; localStorage.setItem('beo_today_settle_v1', JSON.stringify(s)); }""")
        pg.reload()
        pg.wait_for_timeout(1200)
        pg.locator('[data-td-card="%s"] .td-settle' % Q_ISEUK).scroll_into_view_if_needed()
        pg.wait_for_timeout(300)
        pg.screenshot(path=shot("today-3tab-390.png"))
        pg.click('[data-td-card="%s"] [data-td-sttab="현금영수증"]' % Q_ISEUK)
        pg.wait_for_timeout(350)
        pg.locator('[data-td-card="%s"] .td-settle' % Q_ISEUK).scroll_into_view_if_needed()
        pg.wait_for_timeout(250)
        pg.screenshot(path=shot("today-3tab-cash-390.png"))
        pg.click('[data-td-card="%s"] [data-td-sttab="세금계산서"]' % Q_ISEUK)
        pg.wait_for_timeout(350)
        pg.locator('[data-td-card="%s"] .td-settle' % Q_ISEUK).scroll_into_view_if_needed()
        pg.wait_for_timeout(250)
        pg.screenshot(path=shot("today-3tab-tax-390.png"))
        pg.evaluate("() => localStorage.removeItem('beo_today_settle_v1')")
        pg.reload()
        pg.wait_for_timeout(1200)
        pg.screenshot(path=shot("today-390-full.png"), full_page=True)
        ctxA.close()

        # =====================================================================
        # V4 높이 — base(origin/main) vs new : 깨끗한 캐시로 같은 데이터
        # =====================================================================
        print("\n== V4. 높이 — 3탭 전/후 ==")
        H_DATA = {"doc": {}, "settle": {}}

        def measure_height(path, pipe, settle=None, clicks=None):
            ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, timezone_id="Asia/Seoul")
            ctx.route("**/rest/v1/rpc/**", rpc)
            pgx = ctx.new_page()
            seed(pgx, pipe=pipe, settle=settle)
            pgx.goto(base + path)
            pgx.wait_for_timeout(1200)
            m = pgx.evaluate(HEIGHT_JS)
            tabs = {}
            if clicks:
                for cid, tab in clicks:
                    pgx.click('[data-td-card="%s"] [data-td-sttab="%s"]' % (cid, tab))
                    pgx.wait_for_timeout(250)
                    mm = pgx.evaluate(HEIGHT_JS)
                    card = [c for c in mm["cards"] if c["name"] == ("이석주" if cid == Q_ISEUK else "홍현금")]
                    tabs[tab] = card[0] if card else None
            ctx.close()
            return m, tabs

        m_base, _ = measure_height("/admin-base.html", {})
        m_new, tabs_new = measure_height("/admin.html", {}, None, [(Q_ISEUK, "현금영수증"), (Q_ISEUK, "세금계산서"), (Q_ISEUK, "카드")])
        bc = {c["name"]: c for c in m_base["cards"]}
        nc = {c["name"]: c for c in m_new["cards"]}
        print("   BASE docH=%s cards=%s" % (m_base["docH"], [(c["name"], c["h"], c["settleH"]) for c in m_base["cards"]]))
        print("   NEW  docH=%s cards=%s" % (m_new["docH"], [(c["name"], c["h"], c["settleH"]) for c in m_new["cards"]]))
        print("   NEW  이석주 탭별 settleH =", tabs_new)
        report["v4"] = {"base": m_base, "new": m_new, "tabs": tabs_new}
        check(bc.get("이석주") and nc.get("이석주"), "V4-2 같은 데이터로 base/new 모두 이석주 카드 표시(비교 가능)", [list(bc), list(nc)])
        if bc.get("이석주") and nc.get("이석주"):
            b_ratio = nc["이석주"]["h"] / bc["이석주"]["h"]
            check(b_ratio <= 0.5, "V4-3 이석주 카드 전체 높이 %.0f%% (≤50%%) — %dpx → %dpx" % (b_ratio * 100, bc["이석주"]["h"], nc["이석주"]["h"]), round(b_ratio, 3))
            for tab, card in tabs_new.items():
                if not card:
                    continue
                base_settle = bc["이석주"]["settleH"]
                r = card["settleH"] / base_settle
                check(r <= 0.5, "V4-4 정산 영역(③+④+⑤) 높이 — [%s] 탭 %.1f%% (≤50%%) : %dpx → %dpx" % (tab, r * 100, base_settle, card["settleH"]), round(r, 3))
            doc_ratio = m_new["docH"] / m_base["docH"]
            print("   문서 스크롤 높이 %d → %d (%.1f%%, −%.1f%%)" % (m_base["docH"], m_new["docH"], doc_ratio * 100, (1 - doc_ratio) * 100))
            check(doc_ratio <= 0.62, "V4-5 문서 스크롤 높이 −%.1f%% (3탭으로 ④·⑤ 동시 표시 제거)" % ((1 - doc_ratio) * 100), round(doc_ratio, 3))

        # =====================================================================
        # PAGE B — 모바일 390 : V5 자동갱신 + V6/V7/V8
        # =====================================================================
        print("\n== V5. 탭 복귀 자동갱신 ==")
        STATE["quotes"] = list(QUOTES)
        STATE["calls"].clear()
        ctxB = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, timezone_id="Asia/Seoul", locale="ko-KR")
        pgB = ctxB.new_page()
        wire(ctxB, pgB)
        seed(pgB)
        pgB.goto(base + "/admin.html")
        pgB.wait_for_timeout(1300)

        def list_calls():
            return sum(1 for c in STATE["calls"] if c[0] == "relocation_admin" and c[1] == "list")

        n0 = list_calls()
        pgB.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
        pgB.wait_for_timeout(600)
        check(list_calls() == n0, "V5-1 마지막 로드 후 60초 미만 — visibilitychange 에 재조회 없음", (n0, list_calls()))

        # 60초 경과 + 다른 기기에서 새 현장 추가
        newq = {"id": "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee", "customer_name": "새현장", "customer_phone": "010-1010-2020",
                "brand": "베오방음", "booth_type": "슈퍼싱글", "width_mm": 1500, "depth_mm": 1800, "height_mm": 2200,
                "from_region": "서울 강동구 ○○로 100", "from_floor": "1층", "from_elevator": "있음",
                "to_region": "서울 송파구 ○○로 200", "to_floor": "3층", "to_elevator": "있음",
                "memo": memo("[진행]예약확정", "[설치일]" + TODAY + " 15:00", "[결제·증빙] 카드결제"),
                "status": "contacted", "desired_date": None, "created_at": "2027-01-01T00:05:00Z", "updated_at": "2027-01-01T00:05:00Z"}
        STATE["quotes"] = STATE["quotes"] + [newq]
        pgB.evaluate("() => { window.__shift += 65000; }")
        pgB.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
        pgB.wait_for_timeout(900)
        names_after = pgB.evaluate("() => Array.from(document.querySelectorAll('.td-card .td-name')).map(x => x.textContent)")
        toast_a = pgB.evaluate("() => document.getElementById('toast').textContent")
        check(list_calls() > n0 and "새현장" in names_after, "V5-2 60초+ 경과 & 다른 기기 변경 → 조용히 loadAll 후 화면에 새현장 반영", {"calls": list_calls(), "names": names_after})
        check("다른 기기에서 바뀐 내용을 반영했습니다" in toast_a, "V5-3 자동 반영 토스트 1줄", toast_a)
        pgB.wait_for_timeout(300)
        pgB.screenshot(path=shot("today-autorefresh-390.png"))

        # 입력 중(모달 열림) 이면 — 화면 유지 + 안전 배너
        newq2 = dict(newq, id="ffffffff-ffff-ffff-ffff-ffffffffffff", customer_name="새현장2",
                     to_region="서울 강동구 ○○로 300",
                     memo=memo("[진행]예약확정", "[설치일]" + TODAY + " 16:00", "[결제·증빙] 카드결제"),
                     updated_at="2027-01-01T00:20:00Z")
        STATE["quotes"] = STATE["quotes"] + [newq2]
        pgB.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgB.wait_for_timeout(700)
        pgB.evaluate("() => { window.__shift += 65000; }")
        n1 = list_calls()
        pgB.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
        pgB.wait_for_timeout(900)
        bn = pgB.evaluate("() => { const b = document.getElementById('admin-refresh-banner'); return {hidden: b.hidden, txt: b.innerText.trim(), rect: (() => { const r = b.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })()}; }")
        names_busy = pgB.evaluate("() => Array.from(document.querySelectorAll('.td-card .td-name')).map(x => x.textContent)")
        check(list_calls() > n1, "V5-4 입력 중에도 데이터는 조용히 다시 읽음", list_calls())
        check(bn["hidden"] is False and "다른 기기에서 변경됨" in bn["txt"] and bn["rect"][1] >= 44, "V5-5 입력 중(모달 열림) → 화면은 그대로, 안전 배너 ‘다른 기기에서 변경됨 — 새로고침’(≥44px) 표시", bn)
        check("새현장2" not in names_busy, "V5-6 입력 중에는 화면을 다시 그리지 않음(데이터 유실 방지)", names_busy)
        pgB.screenshot(path=shot("today-refresh-banner-390.png"))
        pgB.click("#admin-refresh-banner")
        pgB.wait_for_timeout(500)
        names_after2 = pgB.evaluate("() => Array.from(document.querySelectorAll('.td-card .td-name')).map(x => x.textContent)")
        bn2 = pgB.evaluate("() => document.getElementById('admin-refresh-banner').hidden")
        check(bn2 is True and "새현장2" in names_after2, "V5-7 배너 누르면 최신으로 새로고침 + 배너 숨김", {"hidden": bn2, "names": names_after2})
        pgB.click("#qi-close")
        pgB.wait_for_timeout(300)
        ctxB.close()

        # =====================================================================
        # PAGE C — 390 : V6 스마트 정렬 · V7 매물 링크(ext) · V8 qi 불러오기
        # =====================================================================
        STATE["quotes"] = list(QUOTES)
        STATE["calls"].clear()
        STATE["fetches"].clear()
        STATE["listing_status"] = 200
        ctxC = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, timezone_id="Asia/Seoul", locale="ko-KR")
        ctxC.grant_permissions(["clipboard-read", "clipboard-write"])
        pgC = ctxC.new_page()
        wire(ctxC, pgC)
        seed(pgC, pipe={})
        pgC.goto(base + "/admin.html")
        pgC.wait_for_timeout(1300)

        print("\n== V6. #ext-modal 불러오기 스마트 1순위 정렬 (기준일 %s) ==" % REF)
        pgC.evaluate("(d) => window.__T.extOpenAdd(d)", REF)
        pgC.wait_for_timeout(700)
        rows_js = """() => Array.from(document.querySelectorAll('#ext-pick-list .xpick-row')).map(r => ({
            key: r.getAttribute('data-xpick-key'), name: (r.querySelector('.xpick-name')||{}).textContent,
            badges: Array.from(r.querySelectorAll('.xpick-bds .xpick-bd')).map(b => b.textContent.trim()) }))"""
        rows = pgC.evaluate(rows_js)
        names = [r["name"] for r in rows]
        expected = ["정문서", "한발송", "강상담", "윤미정", "박매물", "이석주", "김로컬", "홍현금", "박시간", "이미등록"]
        check(names == expected, "V6-1 정렬 순서 — 1순위 정문서(날짜+문서) → 2순위 한발송(문서) → 3순위 강상담(희망일+상담) → 4순위 일정 미등록 최신순 → 등록건 최신순",
              {"got": names, "want": expected})
        check(rows and rows[0]["badges"] and "⭐ 1순위" in rows[0]["badges"][0] and any("희망일 일치" in b for b in rows[0]["badges"]) and any("문서 발송" in b for b in rows[0]["badges"]),
              "V6-2 1순위 카드 뱃지 1줄 — ⭐ 1순위 · 📅 희망일 일치 · 📄 문서 발송", rows[0] if rows else None)
        check(len(rows) > 1 and any("문서 발송" in b for b in rows[1]["badges"]) and not any("1순위" in b for b in rows[1]["badges"]), "V6-3 2순위(한발송) 뱃지 — 📄 문서 발송", rows[1] if len(rows) > 1 else None)
        check(len(rows) > 2 and any("상담 진행" in b for b in rows[2]["badges"]) and any("희망일 일치" in b for b in rows[2]["badges"]), "V6-4 3순위(강상담) 뱃지 — 📅 희망일 일치 · 💬 상담 진행", rows[2] if len(rows) > 2 else None)
        check(len(rows) > 3 and not rows[3]["badges"], "V6-5 4순위 일반 카드에는 뱃지 없음(상위 후보만)", rows[3] if len(rows) > 3 else None)
        cnt = pgC.evaluate("() => document.getElementById('ext-pick-count').textContent")
        check(("01.05 기준" in cnt) and ("1순위 추천순" in cnt) and ("전체 10건" in cnt), "V6-6 목록 위 안내 — 기준일·1순위 추천순·전체 10건", cnt)
        pgC.locator("#ext-pick-box").scroll_into_view_if_needed()
        pgC.wait_for_timeout(200)
        pgC.screenshot(path=shot("ext-pick-rank-390.png"))

        # 날짜를 바꾸면 그 날짜 기준으로 다시 줄 세운다
        pgC.evaluate("""(d) => { const el = document.getElementById('ext-date'); el.value = d; el.dispatchEvent(new Event('change', {bubbles: true})); }""", REF2)
        pgC.wait_for_timeout(500)
        names2 = [r["name"] for r in pgC.evaluate(rows_js)]
        check(names2[:2] == ["한발송", "정문서"], "V6-7 작업 날짜를 %s 로 바꾸면 그 날짜 일치 문서(한발송)가 1순위로" % REF2, names2[:4])
        check(names2[2] == "강상담", "V6-8 날짜가 바뀌면 희망일 일치가 아니게 된 강상담은 4순위로 내려감(일정 미등록 최신순 1번)", names2[:4])

        # 원래 날짜로 되돌리고 검색
        pgC.evaluate("""(d) => { const el = document.getElementById('ext-date'); el.value = d; el.dispatchEvent(new Event('change', {bubbles: true})); }""", REF)
        pgC.wait_for_timeout(400)
        pgC.fill("#ext-pick-q", "문서")
        pgC.wait_for_timeout(400)
        rows_s = pgC.evaluate(rows_js)
        cnt_s = pgC.evaluate("() => document.getElementById('ext-pick-count').textContent")
        check([r["name"] for r in rows_s] == ["정문서"] and "검색 1건" in cnt_s and "추천순" in cnt_s, "V6-9 검색어 ‘문서’ → 매칭 1건, 검색 안에서도 추천순", {"rows": [r["name"] for r in rows_s], "cnt": cnt_s})
        pgC.fill("#ext-pick-q", "정")
        pgC.wait_for_timeout(400)
        rows_s2 = pgC.evaluate(rows_js)
        names_s2 = [r["name"] for r in rows_s2]
        check(names_s2 and names_s2[0] == "정문서" and "윤미정" in names_s2 and "이석주" in names_s2 and names_s2.index("윤미정") < names_s2.index("이석주"),
              "V6-10 검색 ‘정’ — 매칭 안에서도 점수순(문서 정문서 먼저 · 일정 미등록 윤미정이 등록건 이석주보다 먼저)", names_s2)
        pgC.fill("#ext-pick-q", "")
        pgC.wait_for_timeout(300)

        print("\n== V7. #ext-modal 매물 링크 자동 채움 ==")
        # 새 모달 — 빈 칸만 채우는지(가로 미리 입력 → 유지)
        pgC.evaluate("(d) => window.__T.extOpenAdd(d)", REF)
        pgC.wait_for_timeout(500)
        pgC.fill("#ext-w", "2000")
        pgC.fill("#ext-listing-url", "https://www.daangn.com/articles/1313817750")
        pgC.click("#ext-listing-go")
        pgC.wait_for_timeout(900)
        ext_vals = pgC.evaluate("""() => ({brand: (document.getElementById('ext-brand')||{}).value, brandCustom: (document.getElementById('ext-brand-custom')||{}).value,
            type: document.getElementById('ext-type').value, w: document.getElementById('ext-w').value, d: document.getElementById('ext-d').value, h: document.getElementById('ext-h').value,
            to: document.getElementById('ext-to').value, from: document.getElementById('ext-from').value,
            st: document.getElementById('ext-listing-st').textContent })""")
        check(ext_vals["brand"] == "소리지오" and ext_vals["type"] == "슈퍼싱글", "V7-1 제조사·부스 유형 자동 채움(소리지오 · 슈퍼싱글)", ext_vals)
        check(ext_vals["w"] == "2000" and ext_vals["d"] == "1938" and ext_vals["h"] == "2265", "V7-2 빈 칸만 — 미리 넣은 가로 2000 은 유지, 세로·높이만 채움", ext_vals)
        check(ext_vals["to"] == "경기도 수원시 장안구 정자2동", "V7-3 지역 → 신규 구분의 설치지(도착지) 주소로 채움", ext_vals)
        check("1,000,000원" in ext_vals["st"] and "당근" in ext_vals["st"] and "✓" in ext_vals["st"], "V7-4 상태줄에 판매가·플랫폼 표시", ext_vals["st"])
        check(len(STATE["fetches"]) >= 1 and "daangn.com" in STATE["fetches"][0], "V7-5 라이브 fetch-listing 엔드포인트로 POST {url}", STATE["fetches"])
        pgC.locator("#ext-list-box").scroll_into_view_if_needed()
        pgC.wait_for_timeout(200)
        pgC.screenshot(path=shot("ext-listing-390.png"))

        # 불러오기(박매물) → 매물 링크가 함께 채워지고 부족한 스펙 보충
        pgC.evaluate("(d) => window.__T.extOpenAdd(d)", REF)
        pgC.wait_for_timeout(500)
        fc0 = len(STATE["fetches"])
        pgC.locator('#ext-pick-list [data-xpick-key]', has_text="박매물").click()
        pgC.wait_for_timeout(1200)
        pick_vals = pgC.evaluate("""() => ({name: document.getElementById('ext-name').value, listing: document.getElementById('ext-listing-url').value,
            brand: (document.getElementById('ext-brand')||{}).value, type: document.getElementById('ext-type').value,
            w: document.getElementById('ext-w').value, d: document.getElementById('ext-d').value, h: document.getElementById('ext-h').value,
            from: document.getElementById('ext-from').value, to: document.getElementById('ext-to').value,
            st: document.getElementById('ext-listing-st').textContent})""")
        check(pick_vals["name"] == "박매물" and "daangn.com/articles/1313817750" in pick_vals["listing"], "V7-6 불러오기(박매물) — 접수 메모의 [매물 링크]가 링크 칸에 채워짐", pick_vals)
        check(len(STATE["fetches"]) == fc0 + 1, "V7-7 불러오자마자 매물 링크 자동 조회 1회", STATE["fetches"][-2:])
        check(pick_vals["brand"] == "소리지오" and pick_vals["type"] == "슈퍼싱글" and pick_vals["w"] == "1938" and pick_vals["d"] == "1938" and pick_vals["h"] == "2265"
              and pick_vals["from"] == "경기도 수원시 장안구 정자2동", "V7-8 접수에 없던 스펙(제조사·유형·규격·해체지)을 매물 링크로 1초 만에 보충", pick_vals)
        # 실패 폴백 — 링크를 저장은 하되 화면을 막지 않는다
        STATE["listing_status"] = 502
        pgC.evaluate("(d) => window.__T.extOpenAdd(d)", REF)
        pgC.wait_for_timeout(500)
        pgC.fill("#ext-listing-url", "https://www.daangn.com/articles/999")
        pgC.click("#ext-listing-go")
        pgC.wait_for_timeout(900)
        st_fail = pgC.evaluate("() => document.getElementById('ext-listing-st').textContent")
        check("읽지 못했" in st_fail and pgC.input_value("#ext-listing-url").endswith("/articles/999"), "V7-9 실패(502)해도 링크는 남고 부드러운 안내만", st_fail)
        STATE["listing_status"] = 200
        pgC.keyboard.press("Escape")
        pgC.evaluate("() => { document.getElementById('ext-modal').hidden = true; }")
        pgC.wait_for_timeout(200)

        print("\n== V8. #qi-modal 상담 신청 불러오기 + 매물 링크 자동 채움 ==")
        STATE["calls"].clear()
        STATE["fetches"].clear()
        q_before = pgC.evaluate("() => JSON.stringify(window.__T.state.quotes) + JSON.stringify(window.__T.state.allQuotes)")
        pgC.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgC.wait_for_timeout(700)
        qi1 = pgC.evaluate("""() => { const b = document.getElementById('qi-body'); const first = b.firstElementChild;
            return { firstId: first ? first.id : null, rows: Array.from(document.querySelectorAll('#qi-pick-list .xpick-row')).map(r => (r.querySelector('.xpick-name')||{}).textContent),
              cnt: (document.getElementById('qi-pick-count')||{}).textContent, hasListing: !!document.getElementById('qi-listing-url'), hasGo: !!document.getElementById('qi-listing-go') }; }""")
        check(qi1["firstId"] == "qi-pick-box", "V8-1 작성 화면 맨 위(첫 블록)에 상담 신청 불러오기 박스", qi1["firstId"])
        check(qi1["rows"][0] == "정문서" and qi1["rows"][1] == "한발송" and "이석주" in qi1["rows"] and len(qi1["rows"]) == 10, "V8-2 불러오기 목록 — 같은 스마트 정렬(문서 먼저) · 10건", qi1["rows"])
        check(qi1["hasListing"] and qi1["hasGo"], "V8-3 같은 박스에 매물 링크 자동 채움 입력·버튼", qi1)

        # 강상담 선택 → 채움 확인
        pgC.locator('#qi-pick-list [data-qipick-key]', has_text="강상담").click()
        pgC.wait_for_timeout(700)
        fill = pgC.evaluate("""() => { const g = k => { const el = document.querySelector('#qi-body [data-qi="' + k + '"]'); return el ? el.value : null; };
            const amt = document.querySelector('#qi-body [data-qi-item="0"][data-k="amt"]');
            const Q = window.__T.getQI();
            return { name: g('name'), phone: g('phone'), fromPlace: g('fromPlace'), place: g('place'), workDate: g('workDate'),
              grade: Q.grade, maker: Q.maker, wmm: Q.wmm, dmm: Q.dmm, hmm: Q.hmm, qtype: Q.qtype, quoteId: Q.quoteId,
              amtVal: amt ? amt.value : null, dep: Q.deposit, items: Q.items,
              sub: document.getElementById('qi-sub').textContent,
              specLine: (document.getElementById('qi-spec-line')||{}).textContent,
              editable: ['name','phone','fromPlace','place'].map(k => { const el = document.querySelector('#qi-body [data-qi="' + k + '"]'); return el && !el.readOnly && !el.disabled; }),
              amtEditable: amt ? (!amt.readOnly && !amt.disabled) : null,
              dimEditable: ['wmm','dmm','hmm'].map(k => { const el = document.querySelector('#qi-body [data-qi="' + k + '"]'); return el && !el.readOnly && !el.disabled; }),
              badge: (document.querySelector('#qi-pick-badge')||{}).innerText ? document.querySelector('#qi-pick-badge').innerText.replace(/\\s+/g,' ').trim().slice(0,160) : '' }; }""")
        check(fill["name"] == "강상담" and fill["phone"] == "010-2468-1357", "V8-4 1탭으로 성함·연락처 채움", [fill["name"], fill["phone"]])
        check("서울 마포구" in (fill["fromPlace"] or "") and "경기 고양시" in (fill["place"] or ""), "V8-5 해체지·설치지 주소(층수·엘베 포함) 채움", [fill["fromPlace"], fill["place"]])
        check(fill["maker"] == "드림디자인" and fill["grade"] == "더블" and [fill["wmm"], fill["dmm"], fill["hmm"]] == ["2300", "1800", "2100"], "V8-6 제조사·등급·가로/세로/높이 채움", [fill["maker"], fill["grade"], fill["wmm"], fill["dmm"], fill["hmm"]])
        check(fill["qtype"] == "이전설치" and fill["quoteId"] == Q_TALK, "V8-7 접수 구분(이전설치)·연결(quoteId) 반영", [fill["qtype"], fill["quoteId"]])
        check((fill["amtVal"] in ("", None)) and all(not (it.get("amt") or "") for it in fill["items"]) and not (fill["dep"] or ""), "V8-8 상담 신청에서 불러온 금액은 비워 둠(대표님이 금액만 입력)", fill["amtVal"])
        check(all(fill["editable"]) and fill["amtEditable"] and all(fill["dimEditable"]), "V8-9 채운 칸 모두 편집 가능(readonly·disabled 없음)", fill["editable"])
        check("드림디자인" in (fill["specLine"] or "") and "2,300" in (fill["specLine"] or ""), "V8-10 규격·제목 자동 조립", fill["specLine"])
        pgC.wait_for_timeout(2600)   # 토스트가 사라진 뒤 캡처
        pgC.evaluate("() => { const b = document.getElementById('qi-pick-badge'); if (b) b.scrollIntoView({block:'center'}); }")
        pgC.wait_for_timeout(300)
        pgC.screenshot(path=shot("doc-autofill-390.png"))
        pgC.evaluate("() => { const b = document.getElementById('qi-body'); b.scrollTop = 0; const el = document.querySelector('#qi-body [data-qi=\"name\"]'); if (el) el.scrollIntoView({block:'start'}); }")
        pgC.wait_for_timeout(300)
        pgC.screenshot(path=shot("doc-autofill-filled-390.png"))

        # 원본 무수정 · 쓰기 RPC 0
        q_after = pgC.evaluate("() => JSON.stringify(window.__T.state.quotes) + JSON.stringify(window.__T.state.allQuotes)")
        writes = [c for c in STATE["calls"] if c[1] in ("update", "status", "delete") or c[0] == "relocation_submit"]
        check(q_before == q_after, "V8-11 원본 접수·문서 데이터 무수정(읽기만)", "changed" if q_before != q_after else "same")
        check(len(writes) == 0, "V8-12 쓰기 RPC 0 (DB·외부 발송 없음)", writes)
        # 저장 전 원본 접수 state.quotes 객체 자체가 바뀌지 않았는지(참조 비교)
        mut = pgC.evaluate("""() => { const qs = window.__T.state.quotes; const t = qs.find(x => x.customer_name === '강상담'); return {memo: t.memo}; }""")
        check("[진행]상담중" in mut["memo"] and "금액" not in mut["memo"], "V8-13 원본 접수 메모 그대로", mut)

        # ── 검색 필터
        pgC.fill("#qi-pick-q", "로컬")
        pgC.wait_for_timeout(400)
        names_q = pgC.evaluate("() => Array.from(document.querySelectorAll('#qi-pick-list .xpick-row')).map(r => (r.querySelector('.xpick-name')||{}).textContent)")
        check(names_q == ["김로컬"], "V8-14 검색 필터(‘로컬’ → 김로컬 1건)", names_q)
        pgC.fill("#qi-pick-q", "")
        pgC.wait_for_timeout(300)

        # ── 빈 새 문서에서 매물 링크 자동 채움
        pgC.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgC.wait_for_timeout(600)
        pgC.fill("#qi-listing-url", "https://www.daangn.com/articles/1313817750")
        pgC.click("#qi-listing-go")
        pgC.wait_for_timeout(900)
        lf = pgC.evaluate("""() => { const Q = window.__T.getQI(); return {maker: Q.maker, grade: Q.grade, wmm: Q.wmm, dmm: Q.dmm, hmm: Q.hmm,
            fromPlace: Q.fromPlace, st: document.getElementById('qi-listing-st').textContent,
            makerInput: (document.querySelector('#qi-body [data-qi="maker"]')||{}).value, dimIn: (document.querySelector('#qi-body [data-qi="wmm"]')||{}).value }; }""")
        check(lf["maker"] == "소리지오" and lf["grade"] == "슈퍼싱글" and [lf["wmm"], lf["dmm"], lf["hmm"]] == ["1938", "1938", "2265"],
              "V8-15 (새 문서) 매물 링크 → 제조사·등급·가로/세로/높이 자동 채움", lf)
        check("경기도 수원시 장안구 정자2동" in (lf["fromPlace"] or ""), "V8-16 매물 지역 → 이전설치 해체지 채움", lf["fromPlace"])
        check("1,000,000원" in lf["st"] and "당근" in lf["st"], "V8-17 상태줄에 판매가·플랫폼 표시", lf["st"])
        pgC.screenshot(path=shot("doc-listing-390.png"))

        # ── 박매물 선택 → 매물 링크가 함께 채워지고 빈 스펙 보충
        pgC.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgC.wait_for_timeout(600)
        fc1 = len(STATE["fetches"])
        pgC.locator('#qi-pick-list [data-qipick-key]', has_text="박매물").click()
        pgC.wait_for_timeout(1200)
        pb = pgC.evaluate("""() => { const Q = window.__T.getQI(); return {name: Q.name, listingUrl: Q.listingUrl, maker: Q.maker, grade: Q.grade,
            wmm: Q.wmm, dmm: Q.dmm, hmm: Q.hmm, fromPlace: Q.fromPlace, amt: (Q.items[0]||{}).amt,
            liVal: (document.getElementById('qi-listing-url')||{}).value, st: document.getElementById('qi-listing-st').textContent }; }""")
        check(pb["name"] == "박매물" and "daangn.com/articles/1313817750" in (pb["listingUrl"] or ""), "V8-18 박매물 선택 — 매물 링크가 함께 채워짐", pb)
        check(len(STATE["fetches"]) == fc1 + 1 and pb["maker"] == "소리지오" and pb["wmm"] == "1938" and "경기도 수원시 장안구 정자2동" in (pb["fromPlace"] or ""),
              "V8-19 선택 직후 매물 링크 자동 조회 → 없던 제조사·규격·해체지 보충", pb)
        check(pb["amt"] in ("", None), "V8-20 접수에서 온 금액은 여전히 비움", pb["amt"])

        # ── 문서(정문서) 선택 → 문서 값 그대로(금액 포함)
        pgC.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgC.wait_for_timeout(600)
        pgC.locator('#qi-pick-list [data-qipick-key]', has_text="정문서").click()
        pgC.wait_for_timeout(900)
        dd = pgC.evaluate("""() => { const Q = window.__T.getQI(); return {name: Q.name, maker: Q.maker, grade: Q.grade, workDate: Q.workDate,
            amt: (Q.items[0]||{}).amt, docNo: Q.docNo, kind: Q.kind, quoteId: Q.quoteId, serverDocId: Q.serverDocId || '', place: Q.place}; }""")
        check(dd["name"] == "정문서" and dd["workDate"] == REF and dd["maker"] == "드림디자인" and dd["grade"] == "더블" and str(dd["amt"]) == "1100000",
              "V8-21 보낸 견적서(정문서) 선택 — 문서 값 그대로(작업일·금액 1,100,000 포함)", dd)
        check(dd["serverDocId"] == "", "V8-22 문서에서 불러와도 기존 서버 문서를 덮어쓰지 않음(serverDocId 비움)", dd["serverDocId"])
        pgC.click("#qi-close")
        pgC.wait_for_timeout(300)

        # 가로 넘침
        ov2 = pgC.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        check(ov2["sw"] <= ov2["iw"] + 1, "V4-6 390px(불러오기·매물 링크 포함) 가로 넘침 0", ov2)

        print("\n== V9. normalizeMapQuery — 광역시·특별시 정식 명칭 + 괄호 메모 제거 ==")
        mv = pgC.evaluate("""() => ({
          busan: window.__T.normalizeMapQuery('부산시 해운대구 우동2로 32번길 43-9'),
          busanMemo: window.__T.normalizeMapQuery('부산시 해운대구 우동2로 32번길 43-9 (정문 계단 옆) · 3층 · 엘리베이터 있음'),
          seoul: window.__T.normalizeMapQuery('서울시 강남구 테헤란로 123'),
          daegu: window.__T.normalizeMapQuery('대구시 중구 공평로 88'),
          incheon: window.__T.normalizeMapQuery('인천시 연수구 컨벤시아대로 160'),
          gwangju: window.__T.normalizeMapQuery('광주시 남구 봉선로 1'),
          daejeon: window.__T.normalizeMapQuery('대전시 유성구 대학로 99'),
          ulsan: window.__T.normalizeMapQuery('울산시 남구 삼산로 1'),
          sejong: window.__T.normalizeMapQuery('세종시 한누리대로 2130'),
          gyeonggiGwangju: window.__T.normalizeMapQuery('경기도 광주시 경충대로 1'),
          already: window.__T.normalizeMapQuery('부산광역시 해운대구 우동2로 32번길 43-9'),
          url: window.__T.naverMapUrl('부산시 해운대구 우동2로 32번길 43-9'),
          route: window.__T.alarmRouteUrls('부산시 해운대구 우동2로 32번길 43-9').naver
        })""")
        check(mv["busan"] == "부산광역시 해운대구 우동2로 32번길 43-9", "V9-1 부산시 해운대구 우동2로 32번길 43-9 → 부산광역시 해운대구 우동2로 32번길 43-9", mv["busan"])
        check(mv["busanMemo"] == "부산광역시 해운대구 우동2로 32번길 43-9", "V9-2 괄호 메모·층·엘베 주석 제거", mv["busanMemo"])
        for k, want in (("seoul", "서울특별시 강남구 테헤란로 123"), ("daegu", "대구광역시 중구 공평로 88"), ("incheon", "인천광역시 연수구 컨벤시아대로 160"),
                        ("gwangju", "광주광역시 남구 봉선로 1"), ("daejeon", "대전광역시 유성구 대학로 99"), ("ulsan", "울산광역시 남구 삼산로 1"),
                        ("sejong", "세종특별자치시 한누리대로 2130"), ("already", "부산광역시 해운대구 우동2로 32번길 43-9"),
                        ("gyeonggiGwangju", "경기도 광주시 경충대로 1")):
            check(mv[k] == want, "V9-3 [%s] %s" % (k, want), mv[k])
        import urllib.parse
        enc_want = "https://map.naver.com/p/search/" + urllib.parse.quote("부산광역시 해운대구 우동2로 32번길 43-9")
        check(mv["url"] == enc_want and "%EB%B6%80%EC%82%B0%EA%B4%91%EC%97%AD%EC%8B%9C" in mv["url"] and urllib.parse.quote("부산광역시 해운대구 우동2로 32번길 43-9") in mv["route"],
              "V9-4 네이버 지도 링크(naverMapUrl·alarmRouteUrls) 모두 정규화 쿼리 사용", {"url": mv["url"], "route": mv["route"][:120]})
        # 실제 화면 링크에도 반영 — 오늘 현장 주소 링크(부산 축약형 주소로 렌더되는지)
        addr_href = pgC.evaluate("""() => { const a = document.querySelector('.td-card .td-addr-link'); return a ? a.getAttribute('href') : null; }""")
        check(addr_href and "map.naver.com/p/search/" in addr_href, "V9-5 오늘 현장 주소 지도 링크 렌더(naverMapUrl)", addr_href)
        report["v9"] = mv

        # ── V9b. 지도 안전장치 — 상세주소 없는 주소는 ⚠️ 뱃지 + 클릭 1번 확인
        print("\n== V9b. 오늘 현장 지도 버튼 — ⚠️ 상세주소 없음 뱃지 + 클릭 확인 =")
        STATE["quotes"] = list(QUOTES) + [Q_BUSAN_ROW]
        ctxM = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, timezone_id="Asia/Seoul", locale="ko-KR")
        pgM = ctxM.new_page()
        wire(ctxM, pgM)
        ctxM.route("**map.naver.com/**", lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body="<html><body><h1>naver-map</h1></body></html>"))
        seed(pgM, pipe={})
        pgM.goto(base + "/admin.html")
        pgM.wait_for_timeout(1300)
        mp = pgM.evaluate("""() => { const c = document.querySelector('[data-td-card="%s"]'); if (!c) return null;
            return { links: Array.from(c.querySelectorAll('a.td-addr-link')).map(a => ({href: a.getAttribute('href'), warn: a.hasAttribute('data-td-addrwarn'), txt: a.innerText.replace(/\\s+/g,' ').trim()})),
                     warns: Array.from(c.querySelectorAll('.td-addr-warn')).map(x => x.textContent.trim()) }; }""" % Q_BUSAN)
        check(mp is not None and len(mp["links"]) >= 3, "V9b-1 부산시험 카드 주소 링크 3개(주소·해체지·설치지)", mp)
        if mp:
            import urllib.parse as _up
            q_to = _up.quote("부산광역시 해운대구")
            q_from = _up.quote("부산광역시 해운대구 우동2로 32번길 43-9")
            to_link = mp["links"][0]
            check(q_to in to_link["href"] and to_link["warn"] is True, "V9b-2 ‘부산시 해운대구’ → ‘부산광역시 해운대구’로 정규화 + ⚠️ 상세주소 없음 뱃지", to_link)
            check(any(x == "⚠️ 상세주소 없음" for x in mp["warns"]), "V9b-3 뱃지 문구 ‘⚠️ 상세주소 없음’", mp["warns"])
            from_links = [l for l in mp["links"] if "%EC%9A%B0%EB%8F%992%EB%A1%9C" in l["href"]]
            check(from_links and q_from in from_links[0]["href"] and from_links[0]["warn"] is False, "V9b-4 상세주소(도로명·번지) 있는 해체지 링크는 정규화만, 경고 없음 — 1탭 즉시 오픈", from_links[:1])
        # 확인창 — 취소하면 열지 않음
        dialogs = []
        pgM.once("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
        pages0 = len(ctxM.pages)
        pgM.click('[data-td-card="%s"] a.td-addr-link[data-td-addrwarn]' % Q_BUSAN)
        pgM.wait_for_timeout(600)
        check(dialogs and "구/동까지만 있어 엉뚱한 곳으로 잡힐 수 있습니다. 계속 열까요?" in dialogs[0], "V9b-5 클릭 시 확인창 — ‘구/동까지만 있어 엉뚱한 곳으로 잡힐 수 있습니다. 계속 열까요?’", dialogs)
        check(len(ctxM.pages) == pages0, "V9b-6 확인창에서 취소하면 네이버 지도를 열지 않음", [p.url for p in ctxM.pages])
        toast_m = pgM.evaluate("() => document.getElementById('toast').textContent")
        check("지도를 열지 않았어요" in toast_m, "V9b-7 취소 시 안내 토스트", toast_m)
        # 확인창 — 확인하면 새 탭으로 오픈
        pgM.once("dialog", lambda d: d.accept())
        with ctxM.expect_page() as newp:
            pgM.click('[data-td-card="%s"] a.td-addr-link[data-td-addrwarn]' % Q_BUSAN)
        popup = newp.value
        popup.wait_for_timeout(500)
        check("map.naver.com" in popup.url and "%EB%B6%80%EC%82%B0%EA%B4%91%EC%97%AD%EC%8B%9C" in popup.url, "V9b-8 확인을 누르면 정규화된 네이버 지도 URL 새 탭 오픈", popup.url[:140])
        # 상세주소 있는 링크는 확인창 없이 바로 (이석주 카드의 ‘현장 주소’) — 다이얼로그 없음을 확인
        pgM.once("dialog", lambda d: dialogs.append("UNEXPECTED:" + d.message))
        try:
            with ctxM.expect_page(timeout=4000) as np2:
                pgM.click('[data-td-card="%s"] .td-kv a.td-addr-link:not([data-td-addrwarn])' % Q_ISEUK)
            n2 = np2.value
            n2.wait_for_timeout(300)
            check("map.naver.com" in n2.url and "567-8" in n2.url, "V9b-9 상세주소 있는 링크는 확인창 없이 1탭 즉시 오픈", n2.url[:120])
        except Exception as ex:
            check(False, "V9b-9 상세주소 있는 링크는 확인창 없이 1탭 즉시 오픈", str(ex)[:200])
        ctxM.close()
        STATE["quotes"] = list(QUOTES)
        ctxC.close()

        # =====================================================================
        # PAGE D — 1440×900 : 데스크톱 배치 · 넘침 · 캡처
        # =====================================================================
        print("\n== V10. 1440×900 ==")
        STATE["quotes"] = list(QUOTES)
        ctxD = br.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Asia/Seoul", locale="ko-KR")
        pgD = ctxD.new_page()
        wire(ctxD, pgD)
        seed(pgD, pipe=PIPE_STALE)
        pgD.goto(base + "/admin.html")
        pgD.wait_for_timeout(1300)
        pgD.evaluate("() => document.fonts.ready.then(() => true)")
        dcards = {c["name"]: c for c in pgD.evaluate(TABS_JS)}
        check(dcards.get("이석주", {}).get("tab") == "카드" and "09:00" in (dcards.get("이석주", {}).get("when") or ""), "V10-1 1440px 에서도 이석주 09:00 · 기본 탭 카드결제", dcards.get("이석주"))
        pgD.locator('[data-td-card="%s"] .td-settle' % Q_ISEUK).scroll_into_view_if_needed()
        pgD.wait_for_timeout(300)
        pgD.screenshot(path=shot("today-3tab-1440.png"))
        ovd = pgD.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        check(ovd["sw"] <= ovd["iw"] + 1, "V10-2 1440px 가로 넘침 0", ovd)
        # ext 불러오기(데스크톱)
        pgD.evaluate("(d) => window.__T.extOpenAdd(d)", REF)
        pgD.wait_for_timeout(800)
        rows_d = pgD.evaluate(rows_js)
        check(rows_d and rows_d[0]["name"] == "정문서" and "⭐ 1순위" in rows_d[0]["badges"][0], "V10-3 1440px ext 불러오기 — 1순위 정문서 + 뱃지", rows_d[0] if rows_d else None)
        pgD.evaluate("() => { const b = document.getElementById('ext-pick-box'); if (b) b.scrollIntoView({block:'start'}); }")
        pgD.wait_for_timeout(300)
        pgD.screenshot(path=shot("ext-pick-rank-1440.png"))
        pgD.evaluate("() => { document.getElementById('ext-modal').hidden = true; }")
        # qi 문서(데스크톱)
        pgD.evaluate("() => window.__T.qiOpen('', '', '이전설치')")
        pgD.wait_for_timeout(600)
        pgD.locator('#qi-pick-list [data-qipick-key]', has_text="강상담").click()
        pgD.wait_for_timeout(2700)
        pgD.evaluate("() => { const b = document.getElementById('qi-pick-badge'); if (b) b.scrollIntoView({block:'center'}); }")
        pgD.wait_for_timeout(300)
        pgD.screenshot(path=shot("doc-autofill-1440.png"))
        ovd2 = pgD.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth, qiSw: document.getElementById('qi-body').scrollWidth, qiCw: document.getElementById('qi-body').clientWidth})")
        check(ovd2["sw"] <= ovd2["iw"] + 1 and ovd2["qiSw"] <= ovd2["qiCw"] + 1, "V10-4 1440px qi 모달 가로 넘침 0", ovd2)
        ctxD.close()
        br.close()

    srv.shutdown()

    # 콘솔/JS 에러
    check(len(page_errs) == 0, "V11 콘솔·JS 페이지 에러 0", page_errs[:6])
    report["page_errors"] = page_errs
    report["pass"] = ok
    report["fails"] = fails
    (out / "verify-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n────────────────────────────────────────")
    print("PASS %d · FAIL %d" % (ok, len(fails)))
    for f in fails:
        print("  FAIL:", f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
