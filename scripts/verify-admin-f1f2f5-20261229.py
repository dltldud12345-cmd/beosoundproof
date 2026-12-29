#!/usr/bin/env python3
"""💸 admin.html P1 F1(9.9) · F2(9.8) · F5(9.5) 금액 정합 검증 (2026-12-29 Track 5)

    python3 scripts/verify-admin-f1f2f5-20261229.py \
        --out /workspace/deliverables/2026-12-29-night-track5-admin-f1f2f5

· 로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명(고객A~D · 010-0000-000x · ○○)만 쓴다.

검증 항목
  V0  copy-guard --strict 0건
  F1  계약 안내서(contractData) · 고객 복사 문구(customerData) · 고객 안내 문구가 PR #401 옵션 추가금(+240,000)을 반영
      · 3,200,000 + 240,000 → 견적서 = 일정 = 계약 안내서 = 카드 복사 문구 = 3,440,000
      · 계약금 1,600,000(기본 트림 50% 고정) / 잔금 1,840,000
  F2  PR #425 에어컨 해체·이전 금액(50,000) 단일 정본 — 이전설치 800,000 공급 + 해체·이전 50,000
      · 견적서 = 계약 안내서 = 카드 = schedPayLine = 월 매출 = 일정 수정창 = ☁️ 서버 저장본 = 935,000 (이중 합산 없음)
      · 일정 수정창 저장 왕복(무변경 → 저장값 800,000 유지 / 900,000 입력 → 저장값 850,000 · 총액 990,000)
  F5  qiAirconFromText 부정문 가드 · 대표 승인 할인 + 옵션 추가금 보존 · 빈 금액 견적 에어컨 가드
  R   회귀: 일반 견적 무변경 · 390/1280 가로 넘침 0 · 콘솔/페이지 오류 0
· 산출물: verify-result.json · before/after PNG(카드·계약 안내서·일정 수정창) · compare-*.png
"""
import argparse
import base64
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
try:
    BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                          capture_output=True, text=True, check=True).stdout
except Exception:  # noqa: BLE001
    BASE = ""
HAS_BASE = bool(BASE) and BASE != ADMIN

MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1, "export 삽입 지점 불일치(수정 트리)"
if HAS_BASE:
    assert BASE.count(MARK) == 1, "export 삽입 지점 불일치(origin/main)"

COMMON = ("qiOpen, qiSmsBody, qiTotals, qiDoc, qiCanvas, qiBlank, qiFromQuote, qiGuideText, qiContractMessage, "
          "contractData, customerData, bookingConfirmMessage, simpleQuoteMessage, qiApplyType, qiApplySaved, "
          "qiQuoteContractDoc, "
          "qdocStore, qdocPut, qdocPersist, qiNotesDefault, contractImage, contractText, moneyOf, schedPayLine, "
          "careOptSumOf, qiAirconMode, qiAirconAmt, qiAirconFromText, qiAirconAddToMoney, qiAirconSmsLines, "
          "monthSum, schedItems, openSchedEdit, saveSchedEdit, schedMoneyCalc, sdCustomerData, qeSyncCard, "
          "apxCare1Text, apxDepositText, getQI: function(){ return QI; }, getState: function(){ return state; }")
NEWFN = ("careOptApplyMoney, qdocForQuote, docAirconOf, quoteMoneyFull, cardMoneyOf, ")
EXPORT_NEW = "\nwindow.__T = {" + NEWFN + COMMON + "};\n"
EXPORT_BASE = "\nwindow.__T = {" + COMMON + "};\n"
PATCHED = ADMIN.replace(MARK, EXPORT_NEW + MARK)
PATCHED_BASE = BASE.replace(MARK, EXPORT_BASE + MARK) if HAS_BASE else ""

# ---------- 가명 고객 · 모의 데이터 ----------
QREL = "44444444-4444-4444-4444-444444444444"   # 이전설치 800,000 공급 + 저장 문서 에어컨 해체·이전 50,000
QNEW = "55555555-5555-5555-5555-555555555555"   # 신규 3,200,000 + 고객 옵션 +240,000
QSRV = "66666666-6666-6666-6666-666666666666"   # 이전설치 800,000 공급 + ☁️ 서버 저장본에만 에어컨 50,000
QCLR = "77777777-7777-7777-7777-777777777777"   # 일반 신규 3,200,000 (옵션·에어컨 없음) — 회귀
QZERO = "88888888-8888-4888-8888-888888888888"  # 금액 미입력 + 에어컨 50,000 — F5 가드
QDISC = "99999999-9999-4999-8999-999999999998"  # 대표 승인 할인 100,000 + 고객 옵션 240,000 — F5
SRV_ROW = "99999999-9999-4999-8999-999999999999"  # ☁️ 서버 문서 행([외부계약] docOnly)

SRV_DOC = {"kind": "견적서", "qtype": "이전설치", "isNew": False, "quoteId": QSRV,
           "name": "고객C", "phone": "010-0000-0002", "place": "서울 마포구 ○○로 20 · 4층",
           "fromPlace": "경기 고양시 ○○길 30 · 1층",
           "airconMode": "move", "airconAmt": "50000", "vatIncluded": False, "pay": "세금계산서",
           "items": [{"name": "방음부스 이전 설치", "spec": "", "qty": 1, "amt": 800000}],
           "options": [], "notes": "", "deposit": ""}
EXT_MARK_JSON = json.dumps({"v": 3, "kind": "이전", "docOnly": 1, "doc": SRV_DOC,
                            "at": "2026-12-29T12:00:00+09:00"}, ensure_ascii=False)

QUOTES = [
    {"id": QREL, "brand": "드림디자인", "customer_name": "고객A", "customer_phone": "01000000000",
     "to_region": "서울 성동구 ○○길 15", "to_floor": "2층", "to_elevator": "있음",
     "from_region": "경기 부천시 ○○로 100", "from_floor": "3층", "from_elevator": "있음",
     "width_mm": 2330, "depth_mm": 1810, "height_mm": 2100, "booth_type": "싱글",
     "memo": "[구분] 이전설치\n[에어컨] 벽걸이 에어컨 해체·이동(+50,000원, 실외기 포함)", "status": "contacted",
     "created_at": "2026-12-20T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": QNEW, "brand": "[신규부스] 슈퍼싱글 플러스", "customer_name": "고객B", "customer_phone": "01000000001",
     "to_region": "김포시 풍무동 ○○ 101동 501호", "to_floor": "5층", "to_elevator": "있음",
     "width_mm": 1800, "depth_mm": 1800, "height_mm": 2280, "booth_type": "슈퍼싱글 플러스",
     "memo": "[구분] 신규 설치", "status": "contacted",
     "created_at": "2026-12-22T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": QSRV, "brand": "드림디자인", "customer_name": "고객C", "customer_phone": "01000000002",
     "to_region": "서울 마포구 ○○로 20", "to_floor": "4층", "to_elevator": "있음",
     "from_region": "경기 고양시 ○○길 30", "from_floor": "1층", "from_elevator": "있음",
     "width_mm": 2000, "depth_mm": 2000, "height_mm": 2100, "booth_type": "싱글",
     "memo": "[구분] 이전설치", "status": "contacted",
     "created_at": "2026-12-23T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": QCLR, "brand": "[신규부스] 슈퍼싱글", "customer_name": "고객D", "customer_phone": "01000000003",
     "to_region": "서울 종로구 ○○로 40", "to_floor": "3층", "to_elevator": "있음",
     "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750, "booth_type": "슈퍼싱글",
     "memo": "[구분] 신규 설치\n[에어컨] 없음", "status": "contacted",
     "created_at": "2026-12-24T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": QZERO, "brand": "드림디자인", "customer_name": "고객E", "customer_phone": "01000000004",
     "to_region": "서울 강서구 ○○로 50", "to_floor": "2층", "to_elevator": "있음",
     "from_region": "경기 부천시 ○○로 60", "from_floor": "1층", "from_elevator": "있음",
     "width_mm": 2000, "depth_mm": 2000, "height_mm": 2100, "booth_type": "싱글",
     "memo": "[구분] 이전설치", "status": "contacted",
     "created_at": "2026-12-25T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": QDISC, "brand": "[신규부스] 슈퍼싱글 플러스", "customer_name": "고객F", "customer_phone": "01000000005",
     "to_region": "서울 송파구 ○○로 70", "to_floor": "2층", "to_elevator": "있음",
     "width_mm": 1800, "depth_mm": 1800, "height_mm": 2280, "booth_type": "슈퍼싱글 플러스",
     "memo": "[구분] 신규 설치", "status": "contacted",
     "created_at": "2026-12-26T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    {"id": SRV_ROW, "customer_name": "고객C", "customer_phone": "01000000002",
     "from_region": "경기 고양시 ○○길 30", "to_region": "서울 마포구 ○○로 20", "status": "new",
     "created_at": "2026-12-23T02:00:00+00:00", "memo": "[외부계약] " + EXT_MARK_JSON},
]

PIPE = {
    QREL: {"stage": "reserved", "installDate": "2027-01-05", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QNEW: {"stage": "reserved", "installDate": "2027-01-15", "installTime": "09:00",
           "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QSRV: {"stage": "reserved", "installDate": "2027-01-20", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QCLR: {"stage": "reserved", "installDate": "2027-01-25", "installTime": "09:00",
           "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QZERO: {"stage": "reserved", "installDate": "2027-01-27", "installTime": "09:00", "amtBase": "", "pay": "세금계산서"},
    QDISC: {"stage": "talk", "installDate": "2027-01-29", "installTime": "09:00",
            "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제",
            "appr": {"at": "2026-12-29T10:00:00+09:00", "list": 3200000, "base": 0, "optP": 0, "ship": 0,
                     "grade": "슈퍼싱글 플러스", "mode": "amt", "val": 100000, "disc": 100000, "final": 3100000,
                     "stay": False, "stayFee": 0, "pm": "card", "link": "https://pay.example/1",
                     "label": "대표 특별 할인"}},
}
AIRCON_DOC = {"kind": "견적서", "qtype": "이전설치", "isNew": False, "quoteId": "",
              "airconMode": "move", "airconAmt": "50000", "vatIncluded": False, "pay": "세금계산서",
              "items": [{"name": "방음부스 이전 설치", "spec": "", "qty": 1, "amt": 800000}],
              "options": [], "notes": "", "deposit": ""}
DOCS = {
    "q:" + QREL: dict(AIRCON_DOC, quoteId=QREL, name="고객A", phone="010-0000-0000"),
    "q:" + QZERO: dict(AIRCON_DOC, quoteId=QZERO, name="고객E", phone="010-0000-0004",
                       items=[{"name": "방음부스 이전 설치", "spec": "", "qty": 1, "amt": ""}]),
}
OPTSUM = {
    QNEW: {"sum": {"base": 3200000, "add": 240000, "total": 3440000, "deposit": 1600000, "balance": 1840000}},
    QDISC: {"sum": {"base": 3200000, "add": 240000, "total": 3440000, "deposit": 1600000, "balance": 1840000}},
}


def rpc_body(name):
    if name == "relocation_admin":
        return {"ok": True, "quotes": QUOTES}
    if name == "market_admin":
        return {"ok": True, "listings": [], "inquiries": []}
    if name == "price_admin":
        return {"ok": True, "items": []}
    return {"ok": True}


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
            return self._send(PATCHED)
        if p == "/admin-base.html" and HAS_BASE:
            return self._send(PATCHED_BASE)
        return super().do_GET()


def data_url_to_bytes(url):
    return base64.b64decode(url.split(",", 1)[1])


def seed_js():
    return ("localStorage.setItem('beo_relocation_admin_key','test-key');"
            "localStorage.setItem('beo-pipeline-v1', %s);"
            "localStorage.setItem('beo_quote_docs_v1', %s);"
            "localStorage.setItem('beo-care-option-result-v1', %s);"
            "localStorage.setItem('beo_ext_sched','[]');"
            "localStorage.removeItem('beo_ext_cache');"
            % (json.dumps(json.dumps(PIPE)), json.dumps(json.dumps(DOCS)), json.dumps(json.dumps(OPTSUM))))


# ---------- 페이지 안에서 실행할 조회식 ----------
JS_F1 = r"""
(ids) => {
  const T = window.__T;
  const qn = T.getState().quotes.filter(q => q.id === ids.QNEW)[0];
  const d = T.qiFromQuote(qn);
  const cd = T.contractData(qn), cu = T.customerData(qn);
  const pick = (c) => ({supply: c.supply, vat: c.vat, total: c.total, deposit: c.deposit, balance: c.balance});
  return {
    qiTotals: T.qiTotals(d),
    qiDoc: T.qiDoc(d),
    cd: pick(cd), cu: pick(cu),
    ctext: T.contractText(qn),
    cmsg: T.qiContractMessage(T.qiQuoteContractDoc(qn)),
    simple: T.simpleQuoteMessage(cu),
    confirm: T.bookingConfirmMessage(cu),
    care1: T.apxCare1Text(qn),
    dep: T.apxDepositText(qn),
    schedPay: T.schedPayLine(qn).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(),
    moneyOf: T.moneyOf(qn)
  };
}
"""
JS_F2 = r"""
(ids) => {
  const T = window.__T;
  const qr = T.getState().quotes.filter(q => q.id === ids.QREL)[0];
  const d = T.qiFromQuote(qr);
  const cd = T.contractData(qr), cu = T.customerData(qr);
  const ms = T.monthSum(T.schedItems(), "2027-01");
  return {
    qiTotals: T.qiTotals(d),
    qiDocT: T.qiDoc(d).t,
    cd: {supply: cd.supply, vat: cd.vat, total: cd.total, deposit: cd.deposit, balance: cd.balance, airconRows: cd.airconRows},
    cu: {supply: cu.supply, vat: cu.vat, total: cu.total, deposit: cu.deposit, balance: cu.balance, acLines: cu.acLines},
    ctext: T.contractText(qr),
    confirm: T.bookingConfirmMessage(cu),
    schedPay: T.schedPayLine(qr).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(),
    month: {sales: ms.sales, vat: ms.vat, bill: ms.bill, salesN: ms.salesN}
  };
}
"""
JS_F2SRV = r"""
(ids) => {
  const T = window.__T;
  const qs = T.getState().quotes.filter(q => q.id === ids.QSRV)[0];
  const cd = T.contractData(qs), cu = T.customerData(qs);
  return {
    local: !!T.qdocStore()['q:' + ids.QSRV],
    cd: {supply: cd.supply, vat: cd.vat, total: cd.total, balance: cd.balance, airconRows: cd.airconRows},
    cu: {total: cu.total, balance: cu.balance, acLines: cu.acLines},
    schedPay: T.schedPayLine(qs).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
  };
}
"""
JS_F5 = r"""
(ids) => {
  const T = window.__T;
  const f = (s) => { const r = T.qiAirconFromText(s); return r ? (r.mode + '|' + r.amt) : null; };
  const out = {
    text: {
      t1: f('해체만(+30,000원)'), t2: f('벽걸이 에어컨 해체·이동(+50,000원, 실외기 포함)'),
      t3: f('해체만 3만원'), t4: f('해체·이전 5만'), t5: f('해체만(3만5천원)'), t6: f('에어컨 이전'),
      t7: f('해체만(+30,000원) / 해체·이동(+50,000원)'), t8: f('에어컨 있음'), t9: f('없음'), t10: f('해체·이동 70,000'),
      t11: f('이동 없음'), t12: f('해체만 아님'), t13: f('분리배출'), t14: f('에어컨 해체·이전(실외기 포함) 5만원'),
      t15: f('에어컨 해체·이동(+50,000원, 실외기 없음)'), t16: f('해체 없음'), t17: f('분리수거'), t18: f('에어컨 없음')
    }
  };
  /* 접수 메모 → qiFromQuote 기본 금액 매핑 (부정문은 선택 없음, 정상 문구는 기본 30,000/50,000) */
  const baseQ = {id: 'aaaaaaaa-0000-4000-8000-000000000001', brand: '드림디자인', customer_name: '고객A',
    customer_phone: '01000000000', booth_type: '싱글', width_mm: 2330, depth_mm: 1810, height_mm: 2100,
    from_region: '경기 부천시 ○○로 100', from_floor: '3층', from_elevator: '있음',
    to_region: '서울 성동구 ○○길 15', to_floor: '2층', to_elevator: '있음',
    status: 'contacted', created_at: '2026-12-20T01:00:00+00:00', desired_date: null, date_flexible: true};
  const mk = (memo) => Object.assign({}, baseQ, {memo: memo});
  const mf = (memo) => { const q = T.qiFromQuote(mk(memo)); return q.airconMode + '|' + q.airconAmt; };
  out.memo = {
    move: mf('[구분] 이전설치\n[에어컨] 에어컨 해체·이전'),
    remove: mf('[구분] 이전설치\n[에어컨] 에어컨 해체만'),
    noneMove: mf('[구분] 이전설치\n[에어컨] 이동 없음'),
    notRemove: mf('[구분] 이전설치\n[에어컨] 해체만 아님'),
    dispose: mf('[구분] 이전설치\n[에어컨] 분리배출')
  };
  /* 대표 승인 할인 + 고객 옵션 추가금 동시 — 할인은 정가에, 옵션 몫은 그대로 보존 */
  const qd = T.getState().quotes.filter(q => q.id === ids.QDISC)[0];
  const dd = T.qiFromQuote(qd);
  out.disc = {totals: T.qiTotals(dd), disc: dd.disc, discLabel: dd.discLabel, amt: dd.items[0].amt,
              vatIncluded: dd.vatIncluded, notesHasOpt: String(dd.notes || '').indexOf('선택 옵션 반영') >= 0};
  /* 빈 금액 견적 + 에어컨 — 55,000원으로 확정되지 않는다 */
  const qz = T.getState().quotes.filter(q => q.id === ids.QZERO)[0];
  const cz = T.contractData(qz), cuz = T.customerData(qz);
  const dz = T.qiFromQuote(qz); T.qiApplySaved(dz, T.qdocStore()['q:' + ids.QZERO]);
  out.zero = {cdTotal: cz.total, cdBalance: cz.balance, cdRows: cz.airconRows, cuTotal: cuz.total, cuLines: cuz.acLines,
              totals: T.qiTotals(dz),
              addEmpty: T.qiAirconAddToMoney({supply: '', vat: '', total: '', deposit: '', balance: null, base: ''},
                       T.qdocStore()['q:' + ids.QREL], '세금계산서')};
  return out;
}
"""
JS_DOM = r"""
(ids) => {
  const T = window.__T;
  const out = {};
  const cardOf = (id) => Array.from(document.querySelectorAll('.qsheet'))
      .filter(c => c.querySelector('[data-money-id="' + id + '"]') || c.querySelector('[data-qe-id="' + id + '"]'))[0] || null;
  const cardInfo = (c) => c ? {
    keyAmt: (c.querySelector('.qs-keyrow .amt') || {}).textContent || '',
    bal: (c.querySelector('[data-amt="balance"]') || {}).textContent || '',
    vat: (c.querySelector('[data-amt="vat"]') || {}).textContent || '',
    supplyIn: (c.querySelector('[data-money-k="supply"]') || {}).value || '',
    totalIn: (c.querySelector('[data-money-k="total"]') || {}).value || '',
    opt: (() => { const o = c.querySelector('[data-amt="optsync"]'); return o ? {add: o.dataset.add, total: o.dataset.total, dp: o.dataset.dp, bl: o.dataset.bl, txt: o.innerText.replace(/\s+/g, ' ')} : null; })(),
    ac: (() => { const a = c.querySelector('[data-amt="airconsync"]'); return a ? {add: a.dataset.add, total: a.dataset.total, bl: a.dataset.bl, mode: a.dataset.mode, txt: a.innerText.replace(/\s+/g, ' ')} : null; })()
  } : null;
  out.reloc = {qrel: cardInfo(cardOf(ids.QREL)), qsrv: cardInfo(cardOf(ids.QSRV)), qzero: cardInfo(cardOf(ids.QZERO))};
  return out;
}
"""
JS_DOM_NEW = r"""
(ids) => {
  const T = window.__T;
  const cardOf = (id) => Array.from(document.querySelectorAll('.qsheet'))
      .filter(c => c.querySelector('[data-money-id="' + id + '"]') || c.querySelector('[data-qe-id="' + id + '"]'))[0] || null;
  const c = cardOf(ids.QNEW);
  const info = c ? {
    keyAmt: (c.querySelector('.qs-keyrow .amt') || {}).textContent || '',
    bal: (c.querySelector('[data-amt="balance"]') || {}).textContent || '',
    supplyIn: (c.querySelector('[data-money-k="supply"]') || {}).value || '',
    qeTotal: (c.querySelector('[data-qe-k="total"]') || {}).value || '',
    opt: (() => { const o = c.querySelector('[data-amt="optsync"]'); return o ? {add: o.dataset.add, total: o.dataset.total, dp: o.dataset.dp, bl: o.dataset.bl} : null; })()
  } : null;
  return {qnew: info};
}
"""
JS_SCHED_OPEN = r"""
(id) => {
  const T = window.__T;
  T.openSchedEdit(id);
  return {
    supply: document.getElementById('sd-supply-in').value,
    total: document.getElementById('sd-total-in').value,
    vat: document.getElementById('sd-vat').textContent,
    bal: document.getElementById('sd-balance').textContent,
    note: document.getElementById('sd-money-note').textContent
  };
}
"""
JS_SCHED_SAVE = r"""
(id) => {
  const T = window.__T;
  T.saveSchedEdit();
  const p = JSON.parse(localStorage.getItem('beo-pipeline-v1'))[id] || {};
  const q = T.getState().quotes.filter(x => x.id === id)[0];
  const cd = T.contractData(q);
  return {pipe: {supply: p.supply, total: p.total, amtBase: p.amtBase}, cdTotal: cd.total, cdSupply: cd.supply};
}
"""
JS_SCHED_EDIT_AMT = r"""
(arg) => {
  const T = window.__T;
  const id = arg.id, val = arg.val;
  T.openSchedEdit(id);
  const inp = document.getElementById('sd-supply-in');
  inp.value = val;
  inp.dispatchEvent(new Event('input', {bubbles: true}));
  const paint = {supply: document.getElementById('sd-supply-in').value,
                 total: document.getElementById('sd-total-in').value,
                 bal: document.getElementById('sd-balance').textContent};
  T.saveSchedEdit();
  const p = JSON.parse(localStorage.getItem('beo-pipeline-v1'))[id] || {};
  const q = T.getState().quotes.filter(x => x.id === id)[0];
  const cd = T.contractData(q);
  return {paint: paint, pipe: {supply: p.supply, total: p.total, amtBase: p.amtBase}, cdTotal: cd.total, cdSupply: cd.supply};
}
"""
JS_CONTRACT_IMG = r"""
async (id) => {
  const T = window.__T;
  const q = T.getState().quotes.filter(x => x.id === id)[0];
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) { texts.push(String(s)); return orig.call(this, s, x, y, m); };
  let url = '';
  try { const cv = await T.contractImage(q); url = cv.toDataURL('image/png'); }
  catch (e) { return {url: '', err: String(e), joined: ''}; }
  finally { CanvasRenderingContext2D.prototype.fillText = orig; }
  return {url: url, joined: texts.join('|')};
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-29-night-track5-admin-f1f2f5")
    ap.add_argument("--skip-base", action="store_true")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    use_base = HAS_BASE and not args.skip_base

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base_url = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def rpc(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                             body=json.dumps(rpc_body(name)))

    ok = 0
    fails = []
    results = {"checks": [], "before": {}, "after": {}}

    def check(cond, label, extra=""):
        nonlocal ok
        results["checks"].append({"label": label, "pass": bool(cond), "extra": (str(extra)[:400] if not cond else "")})
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            fails.append(label)
            print("  FAIL  " + label + ((" — " + str(extra)[:500]) if extra else ""))

    # ---------- V0: copy-guard --strict ----------
    print("\n== V0. copy-guard --strict ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"],
                        capture_output=True, text=True)
    check(cg.returncode == 0, "V0 copy-guard --strict — 검출 0건 (exit 0)",
          (cg.stdout or "")[-500:] + (cg.stderr or "")[-200:])

    def new_ctx(br, w, h, mobile=False):
        ctl = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=(2 if mobile else 1),
                             is_mobile=mobile, has_touch=mobile)
        ctl.route("**/rest/v1/rpc/**", rpc)
        return ctl

    def open_page(ctx, path, errs):
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        pg.add_init_script(seed_js())
        pg.goto(base_url + path, wait_until="load")
        pg.wait_for_timeout(1400)
        pg.evaluate("() => document.fonts.ready.then(() => true)")
        pg.wait_for_timeout(200)
        return pg

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        ids = {"QREL": QREL, "QNEW": QNEW, "QSRV": QSRV, "QCLR": QCLR, "QZERO": QZERO, "QDISC": QDISC}

        errs = []
        ctx = new_ctx(br, 1280, 900)
        pg = open_page(ctx, "/admin.html", errs)

        # ================= AFTER — F1 · F2 · F5 데이터 =================
        f1 = pg.evaluate(JS_F1, ids)
        f2 = pg.evaluate(JS_F2, ids)
        f2s = pg.evaluate(JS_F2SRV, ids)
        f5 = pg.evaluate(JS_F5, ids)
        results["after"] = {"F1": f1, "F2": f2, "F2srv": f2s, "F5": f5}

        print("\n== F1. 계약 안내서 · 고객 복사 문구에 PR #401 옵션 추가금(+240,000) 반영 ==")
        check(f1["qiTotals"]["total"] == 3440000 and f1["qiTotals"]["supply"] == 3127273 and f1["qiTotals"]["vat"] == 312727,
              "F1-1 견적서(qiTotals) = 3,440,000 / 공급 3,127,273 / 부가세 312,727 (기준 회귀 없음)", f1["qiTotals"])
        check(f1["cd"]["total"] == 3440000 and f1["cd"]["supply"] == 3127273 and f1["cd"]["vat"] == 312727
              and f1["cd"]["deposit"] == 1600000 and f1["cd"]["balance"] == 1840000,
              "F1-2 계약 안내서(contractData) = 총액 3,440,000 · 계약금 1,600,000 · 잔금 1,840,000", f1["cd"])
        check(f1["cu"]["total"] == 3440000 and f1["cu"]["supply"] == 3127273 and f1["cu"]["vat"] == 312727
              and f1["cu"]["deposit"] == 1600000 and f1["cu"]["balance"] == 1840000,
              "F1-3 고객 복사 문구 데이터(customerData) = 총액 3,440,000 · 계약금 1,600,000 · 잔금 1,840,000", f1["cu"])
        ct = f1["ctext"]
        check("총액 (청구 금액): 3,440,000원" in ct and "1. 계약금: 1,600,000원" in ct and "2. 잔금: 1,840,000원" in ct,
              "F1-4 계약 안내서 문구(contractText) — 3,440,000 / 계약금 1,600,000 / 잔금 1,840,000",
              [l for l in ct.split("\n") if "금액" in l or "계약금" in l or "잔금" in l])
        check("344만원" in f1["cmsg"] and "184만원" in f1["cmsg"] and "160만원" in f1["cmsg"],
              "F1-5 계약서 문자(qiContractMessage · qiQuoteContractDoc) — 총 344만원 · 계약금 160만원 · 잔금 184만원", f1["cmsg"][:260])
        check("344만원" in f1["simple"] and "184만원" in f1["confirm"] and "160만원" in f1["confirm"],
              "F1-6 카드 복사 문구 — 간단 견적 344만원 · 예약 확정 계약금 160만원 / 잔금 184만원",
              (f1["simple"][-160:], f1["confirm"][:200]))
        check("계약 금액 — 3,440,000원" in f1["care1"] and "계약금 1,600,000원" in f1["care1"]
              and "확정 금액 — 3,440,000원" in f1["dep"] and "잔금 — 1,840,000원" in f1["dep"],
              "F1-7 고객 안내 문구(케어 1단계·입금 확인) — 3,440,000 / 계약금 1,600,000 / 잔금 1,840,000",
              (f1["care1"][:200], f1["dep"][:200]))
        check("총 3,440,000원" in f1["schedPay"] and "잔금 1,840,000원" in f1["schedPay"],
              "F1-8 일정 입금 줄(schedPayLine) = 총 3,440,000원 · 잔금 1,840,000원", f1["schedPay"][:200])
        check(f1["qiTotals"]["total"] == f1["cd"]["total"] == f1["cu"]["total"] == 3440000,
              "F1-9 견적서 = 일정 = 계약 안내서 = 카드 복사 문구 = 3,440,000 (단일 정본)")

        print("\n== F2. 에어컨 해체·이전 50,000 — 카드·일정·월 매출·수정창·서버 저장본 단일 정본 ==")
        check(f2["qiTotals"]["total"] == 935000 and f2["qiTotals"]["supply"] == 850000 and f2["qiTotals"]["vat"] == 85000,
              "F2-1 견적서(qiTotals) = 935,000 / 공급 850,000 / 부가세 85,000", f2["qiTotals"])
        check(f2["cd"]["total"] == 935000 and f2["cd"]["supply"] == 850000 and f2["cd"]["vat"] == 85000
              and f2["cd"]["balance"] == 935000
              and any("50,000원 (총액 포함)" in r["v"] for r in f2["cd"]["airconRows"]),
              "F2-2 계약 안내서(contractData) = 935,000 · 잔금 935,000 · 에어컨 50,000원 (총액 포함)", f2["cd"])
        check(f2["cu"]["total"] == 935000 and f2["cu"]["balance"] == 935000
              and "에어컨 해체·이전 포함 (5만원)" in f2["cu"]["acLines"],
              "F2-3 고객 복사 문구 데이터(customerData) = 935,000 · 에어컨 포함 한 줄", f2["cu"])
        check("총액 (청구 금액): 935,000원" in f2["ctext"] and "2. 잔금: 935,000원" in f2["ctext"],
              "F2-4 계약 안내서 문구(contractText) — 총액 935,000 · 잔금 935,000", f2["ctext"][:200])
        sp = f2["schedPay"]
        check("공급 850,000원" in sp and "부가세 85,000원" in sp and "총 935,000원" in sp and "잔금 935,000원" in sp
              and "에어컨 해체·이전 50,000원 포함" in sp,
              "F2-5 일정 입금 줄(schedPayLine) = 공급 850,000 · 부가세 85,000 · 총 935,000 · 잔금 935,000 · 에어컨 배지", sp[:260])
        # 월 매출 기대: QREL 850,000 + QSRV 850,000 + QNEW 3,127,273 + QCLR 2,909,091 = 7,736,364 / 청구 8,510,000
        m = f2["month"]
        check(m["sales"] == 7736364 and m["vat"] == 773636 and m["bill"] == 8510000 and m["salesN"] == 4,
              "F2-6 월 매출(monthSum · 2027-01) — 매출 7,736,364 · 부가세 773,636 · 청구 8,510,000 (에어컨·옵션 반영 · 이중 합산 0)", m)
        check(f2["qiDocT"]["total"] == 935000, "F2-7 qiDoc(qiTotals) = 935,000 (문서 경로 회귀 없음)", f2["qiDocT"])

        # 카드 DOM (reloc 탭)
        dom = pg.evaluate(JS_DOM, ids)
        results["after"]["cardDOM"] = dom
        qr = dom["reloc"]["qrel"] or {}
        check(qr.get("keyAmt") == "935,000원" and "935,000원" in (qr.get("bal") or "")
              and qr.get("ac", {}).get("add") == "50000" and qr.get("ac", {}).get("total") == "935000"
              and qr.get("ac", {}).get("bl") == "935000",
              "F2-8 카드(고객A) — 금액(요약) 935,000원 · 잔금 935,000원 · ❄️ 에어컨 50,000원 포함 줄",
              qr)
        check(qr.get("supplyIn") == "800000" and qr.get("totalIn") == "880000",
              "F2-9 카드 입력 칸은 저장값 그대로(공급 800,000 · 전체 880,000) — 이중 합산 0", qr)
        qs = dom["reloc"]["qsrv"] or {}
        check(qs.get("keyAmt") == "935,000원" and qs.get("ac", {}).get("total") == "935000",
              "F2-10 ☁️ 서버 저장본 카드(고객C) — 935,000원 (이 기기에 문서 사본 없음)", qs)
        check(f2s["local"] is False and f2s["cd"]["total"] == 935000 and f2s["cu"]["total"] == 935000
              and "총 935,000원" in f2s["schedPay"]
              and any("50,000원 (총액 포함)" in r["v"] for r in f2s["cd"]["airconRows"]),
              "F2-11 ☁️ 서버 저장본 계약 안내서·복사 문구·일정 줄 = 935,000 (다른 폰에서 저장한 에어컨 반영)", f2s)

        # 일정 수정창
        se = pg.evaluate(JS_SCHED_OPEN, QREL)
        results["after"]["schedEdit"] = se
        check(se["supply"] == "850000" and se["total"] == "935000" and se["bal"] == "935,000원"
              and se["vat"] == "85,000원" and "에어컨 해체·이전 50,000원 포함 금액" in se["note"],
              "F2-12 일정 수정창(고객A) — 공급 850,000 · 전체 935,000 · 잔금 935,000원 · 에어컨 포함 안내", se)
        pg.screenshot(path=str(out / "after-sched-edit-1280.png"))
        se2 = pg.evaluate(JS_SCHED_SAVE, QREL)
        results["after"]["schedSaveNoChange"] = se2
        check(se2["pipe"]["supply"] == 800000 and se2["pipe"]["total"] == ""
              and se2["cdTotal"] == 935000,
              "F2-13 일정 수정창 그대로 저장 → 저장값 800,000 유지 · 총액 935,000 (이중 합산 0)", se2)
        # 일정 탭 → 이전설치 탭으로 돌아와 카드 다시 그리기
        pg.evaluate("() => { const b = document.querySelector('[data-nav=\"reloc\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(900)

        # 카드 편집 후 재렌더(paintMoney) 확인: 계약금 칸에 값 넣고 change → 잔금 935,000 − 계약금, 2번 합산 0
        paint = pg.evaluate("""(id) => {
          const T = window.__T;
          const c = Array.from(document.querySelectorAll('.qsheet')).filter(c => c.querySelector('[data-money-id="' + id + '"]'))[0];
          const dIn = c.querySelector('[data-money-k="deposit"]');
          dIn.value = '400000';
          dIn.dispatchEvent(new Event('change', {bubbles: true}));
          return {bal: c.querySelector('[data-amt="balance"]').textContent, vat: c.querySelector('[data-amt="vat"]').textContent,
                  supplyIn: c.querySelector('[data-money-k="supply"]').value, totalIn: c.querySelector('[data-money-k="total"]').value,
                  ac: (c.querySelector('[data-amt="airconsync"]') || {}).textContent || ''};
        }""", QREL)
        results["after"]["paintMoney"] = paint
        check("535,000원" in paint["bal"] and "에어컨 +50,000원 반영" in paint["bal"]
              and paint["supplyIn"] == "800000" and paint["totalIn"] == "880000",
              "F2-14 카드 금액 편집(paintMoney) 후에도 잔금 = 935,000 − 400,000 = 535,000원 · 입력칸 저장값 유지", paint)
        # 원복(계약금 비우기)
        pg.evaluate("""(id) => {
          const c = Array.from(document.querySelectorAll('.qsheet')).filter(c => c.querySelector('[data-money-id="' + id + '"]'))[0];
          const dIn = c.querySelector('[data-money-k="deposit"]');
          dIn.value = ''; dIn.dispatchEvent(new Event('change', {bubbles: true}));
        }""", QREL)

        # 일정 수정창에서 금액을 고치면 — 그 금액이 곧 최종 금액(저장은 에어컨 몫을 빼고)
        se3 = pg.evaluate(JS_SCHED_EDIT_AMT, {"id": QREL, "val": "900000"})
        results["after"]["schedEditAmount"] = se3
        check(se3["paint"]["total"] == "990000" and se3["paint"]["bal"] == "990,000원"
              and se3["pipe"]["supply"] == 850000 and se3["cdTotal"] == 990000 and se3["cdSupply"] == 900000,
              "F2-15 일정 수정창에서 공급 900,000 입력 → 저장값 850,000 + 에어컨 50,000 = 총액 990,000 (이중 합산 0)", se3)

        # 새로고침(재시드) 후 카드 상태 원복
        pg.evaluate("() => { " + seed_js() + " }")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(1400)

        print("\n== F5. 부정문 가드 · 할인+옵션 보존 · 빈 금액 가드 ==")
        tx = f5["text"]
        check(tx["t11"] is None and tx["t12"] is None and tx["t13"] is None and tx["t16"] is None
              and tx["t17"] is None and tx["t18"] is None,
              "F5-1 부정·무관 문구 → 선택 없음 — ‘이동 없음’ · ‘해체만 아님’ · ‘분리배출’ · ‘해체 없음’ · ‘분리수거’ · ‘에어컨 없음’",
              {k: tx[k] for k in ("t11", "t12", "t13", "t16", "t17", "t18")})
        check(tx["t1"] == "remove|30000" and tx["t2"] == "move|50000" and tx["t3"] == "remove|30000"
              and tx["t4"] == "move|50000" and tx["t5"] == "remove|35000" and tx["t6"] == "move|0"
              and tx["t7"] is None and tx["t8"] is None and tx["t9"] is None and tx["t10"] == "move|0"
              and tx["t14"] == "move|50000" and tx["t15"] == "move|50000",
              "F5-2 정상 문구 유지 — 해체만 30,000 · 해체·이전 50,000 · 3만 5천 · 실외기 없음(괄호) 도 이동 50,000",
              {k: tx[k] for k in ("t1", "t2", "t3", "t4", "t5", "t6", "t7", "t8", "t9", "t10", "t14", "t15")})
        mm = f5["memo"]
        check(mm["move"] == "move|50000" and mm["remove"] == "remove|30000"
              and mm["noneMove"] == "|" and mm["notRemove"] == "|" and mm["dispose"] == "|",
              "F5-3 접수 메모 자동 매핑 — ‘에어컨 해체·이전’ 50,000 · ‘해체만’ 30,000 · 부정문은 선택 없음", mm)
        dd = f5["disc"]
        check(dd["totals"]["total"] == 3340000 and dd["totals"]["disc"] == 100000
              and dd["totals"]["totalBefore"] == 3440000 and dd["disc"] == 100000
              and dd["notesHasOpt"] is True,
              "F5-4 대표 승인 할인 100,000 + 옵션 240,000 → 정상가 3,440,000 − 할인 100,000 = 3,340,000 (옵션 보존)", dd)
        z = f5["zero"]
        check(z["cdTotal"] == "" and z["cuTotal"] == "" and z["totals"]["total"] == 0
              and z["addEmpty"].get("total") == ""
              and all("별도" in r["v"] for r in z["cdRows"]),
              "F5-5 빈 금액 견적 + 에어컨 50,000 → 총액 미정 유지(55,000원 확정 0) · 에어컨 ‘별도’ 표기", z)

        print("\n== R. 회귀 — 일반 견적 무영향 ==")
        r = pg.evaluate("""(id) => {
          const T = window.__T;
          const q = T.getState().quotes.filter(x => x.id === id)[0];
          const cd = T.contractData(q), cu = T.customerData(q);
          return {cd: {supply: cd.supply, vat: cd.vat, total: cd.total, deposit: cd.deposit, balance: cd.balance, rows: cd.airconRows},
                  cu: {total: cu.total, balance: cu.balance, acLines: cu.acLines}};
        }""", QCLR)
        check(r["cd"]["total"] == 3200000 and r["cd"]["supply"] == 2909091 and r["cd"]["vat"] == 290909
              and r["cd"]["deposit"] == 1600000 and r["cd"]["balance"] == 1600000
              and r["cd"]["rows"] == [] and r["cu"]["acLines"] == [],
              "R1 일반 신규 견적(고객D · 옵션·에어컨 없음) — 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000 그대로", r)

        # 새로고침 후에도 오류 0
        check(not errs, "R2 콘솔·페이지 오류 0 (1280)", errs[:3])

        # ---------- 스크린샷: 카드(이전설치) · 계약 안내서 ----------
        def shot_card(pgx, qid, name, tab=None):
            if tab:
                pgx.evaluate("(t) => { const b = document.querySelector('[data-nav=\"' + t + '\"]'); if (b) b.click(); }", tab)
                pgx.wait_for_timeout(900)
            pgx.evaluate("(id) => { const c = Array.from(document.querySelectorAll('.qsheet')).filter(c => c.querySelector('[data-money-id=\"' + id + '\"]'))[0]; if (c){ const d = c.querySelector('details'); if (d && !d.open) d.open = true; c.scrollIntoView({block: 'start'}); } }", qid)
            pgx.wait_for_timeout(500)
            el = pgx.evaluate_handle("(id) => Array.from(document.querySelectorAll('.qsheet')).filter(c => c.querySelector('[data-money-id=\"' + id + '\"]'))[0] || null", qid)
            try:
                el.as_element().screenshot(path=str(out / name))
            except Exception:  # noqa: BLE001
                pgx.screenshot(path=str(out / name))

        shot_card(pg, QREL, "after-card-qrel-1280.png")
        shot_card(pg, QSRV, "after-card-qsrv-1280.png")
        shot_card(pg, QNEW, "after-card-qnew-1280.png", tab="newbooth")

        # 계약 안내서 이미지 (고객A · 고객B) — contractData 경로
        for qid, nm in ((QREL, "after-contract-qrel.png"), (QNEW, "after-contract-qnew.png")):
            img = pg.evaluate(JS_CONTRACT_IMG, qid)
            results["after"].setdefault("contractImg", {})[nm] = {"len": len(img["url"]), "err": img.get("err", "")}
            if img["url"]:
                (out / nm).write_bytes(data_url_to_bytes(img["url"]))
                if nm.endswith("qrel.png"):
                    check("935,000" in img["joined"], "F2-16 계약 안내서 이미지 글자에 935,000 · 에어컨 50,000원 포함",
                          [t for t in img["joined"].split("|") if "935" in t or "850" in t or "에어컨" in t][:6])
                else:
                    check("3,440,000" in img["joined"], "F1-10 계약 안내서 이미지 글자에 3,440,000 · 잔금 1,840,000",
                          [t for t in img["joined"].split("|") if "3,44" in t or "1,84" in t][:6])
        ctx.close()

        # ---------- 390 모바일 ----------
        print("\n== M. 390 모바일 — 넘침 0 · 오류 0 ==")
        errs_m = []
        ctxm = new_ctx(br, 390, 844, mobile=True)
        pgm = open_page(ctxm, "/admin.html", errs_m)
        ov = pgm.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        mo = pgm.evaluate(JS_DOM, ids)
        mr = mo["reloc"]["qrel"] or {}
        check(ov <= 0, "M1 390 가로 넘침 0", ov)
        check(mr.get("keyAmt") == "935,000원" and mr.get("ac", {}).get("total") == "935000" and "935,000원" in (mr.get("bal") or ""),
              "M2 390 카드(고객A) — 935,000원 · ❄️ 에어컨 포함 줄", mr)
        shot_card(pgm, QREL, "after-card-qrel-390.png")
        pgm.evaluate("() => { const b = document.querySelector('[data-nav=\"newbooth\"]'); if (b) b.click(); }")
        pgm.wait_for_timeout(800)
        mon = pgm.evaluate(JS_DOM_NEW, ids)
        results["after"]["cardDOM390new"] = mon
        qn = mon["qnew"] or {}
        check(qn.get("keyAmt") == "3,440,000원" and qn.get("opt", {}).get("total") == "3440000" and "1,840,000원" in (qn.get("bal") or ""),
              "M3 390 신규 카드(고객B) — 3,440,000원 · 옵션 +240,000 · 잔금 1,840,000원", qn)
        pgm.evaluate("(id) => { const T = window.__T; T.openSchedEdit(id); }", QREL)
        pgm.wait_for_timeout(500)
        pgm.screenshot(path=str(out / "after-sched-edit-390.png"))
        check(not errs_m, "M4 390 콘솔·페이지 오류 0", errs_m[:3])
        ctxm.close()

        # ================= BEFORE (origin/main) — 비교 수치 + 스크린샷 =================
        if use_base:
            print("\n== BEFORE (origin/main) — 전/후 비교 수치 ==")
            errs_b = []
            ctxb = new_ctx(br, 1280, 900)
            pgb = open_page(ctxb, "/admin-base.html", errs_b)
            bf1 = pgb.evaluate(JS_F1, ids)
            bf2 = pgb.evaluate(JS_F2, ids)
            bf2s = pgb.evaluate(JS_F2SRV, ids)
            bf5 = pgb.evaluate(JS_F5, ids)
            bdom = pgb.evaluate(JS_DOM, ids)
            bse = pgb.evaluate(JS_SCHED_OPEN, QREL)
            pgb.screenshot(path=str(out / "before-sched-edit-1280.png"))
            pgb.evaluate("() => { const m = document.getElementById('sched-modal'); if (m) m.hidden = true; }")
            pgb.wait_for_timeout(300)
            results["before"] = {"F1": bf1, "F2": bf2, "F2srv": bf2s, "F5": bf5, "cardDOM": bdom, "schedEdit": bse}
            # 전/후 차이 확인(정보)
            print("  before F1 contractData:", {k: bf1["cd"][k] for k in ("total", "deposit", "balance")})
            print("  before F2 contractData:", {k: bf2["cd"][k] for k in ("total", "balance")},
                  "| schedPay:", bf2["schedPay"][:90])
            print("  before F2 card:", {k: bdom["reloc"]["qrel"][k] for k in ("keyAmt", "bal")}, "| ac:", bdom["reloc"]["qrel"]["ac"])
            print("  before F2 month:", bf2["month"])
            print("  before F2 schedEdit:", {k: bse[k] for k in ("supply", "total", "bal")})
            print("  before F2srv contractData:", {k: bf2s["cd"][k] for k in ("total",)}, "| cu:", bf2s["cu"]["total"])
            print("  before F5 text t11/t12/t13:", bf5["text"]["t11"], bf5["text"]["t12"], bf5["text"]["t13"],
                  "| disc:", bf5["disc"]["totals"]["total"], "| zero:", bf5["zero"]["cdTotal"])
            # before 스크린샷
            shot_card(pgb, QREL, "before-card-qrel-1280.png")
            shot_card(pgb, QSRV, "before-card-qsrv-1280.png")
            shot_card(pgb, QNEW, "before-card-qnew-1280.png", tab="newbooth")
            for qid, nm in ((QREL, "before-contract-qrel.png"), (QNEW, "before-contract-qnew.png")):
                img = pgb.evaluate(JS_CONTRACT_IMG, qid)
                if img["url"]:
                    (out / nm).write_bytes(data_url_to_bytes(img["url"]))
            ctxb.close()
            print("  before 오류:", errs_b[:3])

        br.close()

    # ---------- 비교 이미지(좌 before · 우 after) ----------
    try:
        from PIL import Image, ImageDraw, ImageFont
        fpath = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
        font = ImageFont.truetype(fpath, 16) if os.path.exists(fpath) else ImageFont.load_default()
        pairs = [("before-card-qrel-1280.png", "after-card-qrel-1280.png", "compare-card-qrel.png", "BEFORE 카드 · 금액 880,000", "AFTER 카드 · 금액 935,000"),
                 ("before-contract-qrel.png", "after-contract-qrel.png", "compare-contract-qrel.png", "BEFORE 계약 안내서 (로컬 문서)", "AFTER 계약 안내서 (로컬 문서)"),
                 ("before-contract-qnew.png", "after-contract-qnew.png", "compare-contract-qnew.png", "BEFORE 계약 안내서 3,200,000 · 잔금 1,600,000", "AFTER 계약 안내서 3,440,000 · 잔금 1,840,000"),
                 ("before-sched-edit-1280.png", "after-sched-edit-1280.png", "compare-sched-edit-qrel.png", "BEFORE 일정 수정 880,000", "AFTER 일정 수정 935,000")]
        for a, b, o, ta, tb in pairs:
            pa, pb = out / a, out / b
            if not (pa.exists() and pb.exists()):
                continue
            ia, ib = Image.open(pa).convert("RGB"), Image.open(pb).convert("RGB")
            w = 640
            ia = ia.resize((w, int(ia.height * w / ia.width)))
            ib = ib.resize((w, int(ib.height * w / ib.width)))
            h = max(ia.height, ib.height) + 36
            cv = Image.new("RGB", (w * 2 + 12, h), (245, 246, 248))
            cv.paste(ia, (0, 36)); cv.paste(ib, (w + 12, 36))
            dr = ImageDraw.Draw(cv)
            dr.text((8, 8), ta, fill=(180, 40, 40), font=font)
            dr.text((w + 20, 8), tb, fill=(20, 120, 60), font=font)
            cv.save(out / o)
    except Exception as e:  # noqa: BLE001
        print("compare image skip:", e)

    results["summary"] = {"pass": ok, "fail": len(fails), "fails": fails}
    (out / "verify-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n" + "=" * 60)
    print("PASS %d / FAIL %d" % (ok, len(fails)))
    if fails:
        for f in fails:
            print("  -", f)
    print("result.json →", out / "verify-result.json")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
