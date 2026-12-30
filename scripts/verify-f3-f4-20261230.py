#!/usr/bin/env python3
"""💸 F3 + F4 확정 수정 검증 (2026-12-30 · admin.html · care-admin.html)

    python3 scripts/verify-f3-f4-20261230.py \
        --out /workspace/deliverables/2026-12-30-fix-f3-f4

· 로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명(고객A · 010-0000-0000 · ○○)만 쓴다.
· 수정 전 비교는 origin/main 의 admin.html · care-admin.html(같은 경로의 -base.html 로 서빙).

검증 항목
  V0  copy-guard --strict 0건 · HTML 무결성
  F3  에어컨 해체·이전 = 부가세 포함 고객가(30,000 / 50,000원) — 공급가액 문서에서도 33,000/55,000원으로 불어나지 않는다
      · 견적서(qiTotals) 해체만 30,000 → 910,000 / 해체·이전 50,000 → 930,000 (수정 전 913,000 / 935,000)
      · 공급가액·부가세 분할(827,273+82,727 / 845,455+84,545) · 총액 기준 문서·현금결제·금액 수정·비움·할인
      · 카드(contractData·customerData) · 계약 안내서 문구 · 일정 입금 줄 · 월 매출 · 일정 수정창 왕복 · 캔버스 품목표
      · 표기 문구 — ‘부가세 포함 고객가’ · ‘50,000원 (부가세 포함 · 총액 포함)’
  F4  care-admin 설치 희망일 [승인] — 신규·상담중 고객을 예약확정으로 함께 올려 admin.html 일정 달력에 바로 표시
      · new(1순위 오전) → 메모 [진행]예약확정 + [설치일] 09:00 · pipe.stage=reserved · status contacted
      · talk(3순위 무관) → 예약확정 전환 · 시간 없이 저장 · 토스트에 시간 미지정 안내
      · 기존 확정일이 있는 new → 확인 바에 ‘예약확정으로 함께 전환’ 1줄 → 변경 승인
      · reserved → 확인 바에 ‘단계는 그대로’ → 단계 다운그레이드 0 · [진행] 줄 중복 0
      · done / settled → 단계 유지(다운그레이드 0)
      · 꽉 찬 메모(2,000자 · [동의] 꼬리) → [설치일]·[동의] 보존 · 2,000자 이하 · [진행]예약확정
      · admin.html 쪽(모의 목록) → stageOf=reserved · schedItems 에 날짜·시간으로 올라옴 · (수정 전은 hidden)
· 산출물: verify-result.json · PNG(전/후) · compare-*.png
"""
import argparse
import base64
import json
import os
import pathlib
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
CARE = (ROOT / "care-admin.html").read_text(encoding="utf-8")
BASE_ADMIN = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                            capture_output=True, text=True, check=True).stdout
BASE_CARE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:care-admin.html"],
                           capture_output=True, text=True, check=True).stdout
HAS_BASE = bool(BASE_ADMIN) and BASE_ADMIN != ADMIN

MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1 and BASE_ADMIN.count(MARK) == 1, "export 삽입 지점 불일치"

COMMON = ("qiOpen, qiSmsBody, qiTotals, qiDoc, qiCanvas, qiBlank, qiFromQuote, qiGuideText, qiContractMessage, "
          "contractData, customerData, contractText, schedPayLine, monthSum, schedItems, openSchedEdit, saveSchedEdit, "
          "qiAirconMode, qiAirconAmt, qiAirconLine, qiAirconSmsLines, qiAirconAddToMoney, "
          "stageOf, contractImage, qdocStore, qiNotesDefault, getQI: function(){ return QI; }, "
          "getState: function(){ return state; }")
EXPORT = "\nwindow.__T = {" + COMMON + "};\n"
PATCHED = ADMIN.replace(MARK, EXPORT + MARK)
PATCHED_BASE = BASE_ADMIN.replace(MARK, EXPORT + MARK) if HAS_BASE else ""

CMARK = "})();\n</script>"
CARE_EXPORT = ("\nwindow.__C = { approveInstallDate, pdWillPromote, memoWithInstall, memoWithStage, stageOf, installOf, "
               "buildPatch, getState: function(){ return state; } };\n")
assert CARE.count(CMARK) == 1, "care-admin export 삽입 지점 불일치"
PATCHED_CARE = CARE.replace(CMARK, CARE_EXPORT + CMARK)

# ---------- 가명 고객 · 모의 데이터 (admin F3) ----------
QREL2 = "a1111111-1111-4111-8111-111111111111"   # 이전설치 800,000 공급 + 에어컨 해체·이전 50,000 (공급가액 문서)
QREM = "a2222222-2222-4222-8222-222222222222"    # 이전설치 800,000 공급 + 에어컨 해체만 30,000
QTOT = "a3333333-3333-4333-8333-333333333333"    # 총액 기준 카드 880,000 (vatIncluded 문서) + 에어컨 해체·이전 50,000
QCASH = "a4444444-4444-4444-8444-444444444444"   # 현금결제 800,000 공급 + 에어컨 해체·이전 50,000


def quote_row(qid, name="고객A"):
    return {"id": qid, "brand": "드림디자인", "customer_name": name, "customer_phone": "01000000000",
            "to_region": "서울 성동구 ○○길 15", "to_floor": "2층", "to_elevator": "있음",
            "from_region": "경기 부천시 ○○로 100", "from_floor": "3층", "from_elevator": "있음",
            "width_mm": 2330, "depth_mm": 1810, "height_mm": 2100, "booth_type": "싱글",
            "memo": "[구분] 이전설치", "status": "contacted",
            "created_at": "2026-12-20T01:00:00+00:00", "desired_date": None, "date_flexible": True}


QUOTES_F3 = [quote_row(QREL2), quote_row(QREM, "고객B"), quote_row(QTOT, "고객C"), quote_row(QCASH, "고객D")]

PIPE_F3 = {
    QREL2: {"stage": "reserved", "installDate": "2027-02-10", "installTime": "09:00",
            "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QREM: {"stage": "reserved", "installDate": "2027-02-11", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QTOT: {"stage": "reserved", "installDate": "2027-02-12", "installTime": "09:00",
           "amtBase": "total", "total": 880000, "pay": "세금계산서"},
    QCASH: {"stage": "reserved", "installDate": "2027-02-13", "installTime": "09:00",
            "amtBase": "supply", "supply": 800000, "pay": "현금결제"},
}


def doc_row(qid, name, mode, amt, vat_inc, pay, item_amt):
    return {"kind": "견적서", "qtype": "이전설치", "isNew": False, "quoteId": qid,
            "name": name, "phone": "010-0000-0000", "date": "2026-12-30",
            "place": "서울 성동구 ○○길 15 · 2층", "fromPlace": "경기 부천시 ○○로 100 · 3층",
            "headline": "방음부스 이전 설치 · 드림디자인 · 싱글 · 2,330 × 1,810 mm",
            "maker": "드림디자인", "grade": "싱글", "spec": "드림디자인 · 싱글 · 2,330 × 1,810 mm",
            "workDate": "2027-02-10", "workTime": "09:00", "workDays": 1,
            "airconMode": mode, "airconAmt": amt, "vatIncluded": vat_inc, "pay": pay,
            "items": [{"name": "방음부스 이전 설치", "spec": "드림디자인 · 싱글 · 2,330 × 1,810 mm",
                       "qty": 1, "amt": item_amt}],
            "options": [], "notes": "", "deposit": "", "disc": 0, "docNo": "BEO-Q-20261230-1000"}


DOCS_F3 = {
    "q:" + QREL2: doc_row(QREL2, "고객A", "move", "50000", False, "세금계산서", 800000),
    "q:" + QREM: doc_row(QREM, "고객B", "remove", "30000", False, "세금계산서", 800000),
    "q:" + QTOT: doc_row(QTOT, "고객C", "move", "50000", True, "세금계산서", 880000),
    "q:" + QCASH: doc_row(QCASH, "고객D", "move", "50000", False, "현금결제", 800000),
}

# ---------- care-admin F4 ----------
KEY = "qa-readonly-key"
TOKEN = "a" * 32
QID = "11111111-2222-3333-4444-555577770001"
CID = "20261230-QA0000"
CONTRACT = {"v": 1, "t": "c", "id": CID, "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750,
            "amt": 3200000, "dw": 600, "ds": "front", "da": "left", "hg": "left", "df": 1,
            "dep": 1, "dd": "2026-12-28", "dp": 1600000, "bl": 1600000, "m": "", "nt": "",
            "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
SEL = {"fin": "off", "ab": "gray_d", "low": "gray_l", "sl": "teak", "sf": "back", "s2": 0, "sf2": "",
       "win": "none", "wp": "right", "pr": "none", "fl": "pine", "li": "slim1", "lt": "6500",
       "fm": 0, "fv": 0, "cq": [], "rq": "", "pay": "bank", "rcpt": "tax", "rcptNote": "",
       "pd": [{"d": "2027-01-12", "t": "am"}, {"d": "2027-01-14", "t": "pm"}, {"d": "2027-01-16", "t": "any"}],
       "da": "left", "hg": "left"}


def f4_quote(memo, status="new", name="고객A"):
    return {"id": QID, "customer_name": name, "customer_phone": "010-0000-0000",
            "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
            "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "지역A 모의구", "to_floor": "", "to_elevator": "있음",
            "status": status, "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T05:00:00+00:00", "updated_at": "2026-12-28T13:25:08+00:00",
            "memo": memo}


LONG_BASE = "[진행]상담중\n[설치일]2027-01-05 09:00\n[실측 메모] 지역A · 현장A · "
LONG_TAIL = "\n[동의] " + json.dumps({"v": 1, "ok": True, "at": "2026-12-28T10:00:00+09:00"}, ensure_ascii=False)
LONG_MEMO = LONG_BASE + ("가" * (2000 - len(LONG_BASE) - len(LONG_TAIL))) + LONG_TAIL
assert len(LONG_MEMO) == 2000

F4_CASES = {
    # 신규 — 1순위(오전) 승인 → 예약확정 전환 + 달력
    "new": f4_quote("[실측 메모] 지역A · 현장A · 실측 1818", "new", "고객A"),
    # 상담중 — 3순위(무관) 승인 → 예약확정 전환 · 시간 없이 저장
    "talk": f4_quote("[진행]상담중\n[실측 메모] 지역A · 현장B", "contacted", "고객B"),
    # 신규 + 기존 확정일 — 2순위(오후) → 확인 바(예약확정 전환 안내) → 변경 승인
    "new2": f4_quote("[설치일]2027-01-05 09:00\n[실측 메모] 지역A · 현장C", "new", "고객C"),
    # 예약확정 — 2순위(오후) → 확인 바(단계 유지 안내) → 변경 승인
    "reserved": f4_quote("[진행]예약확정\n[설치일]2027-01-05 09:00\n[실측 메모] 지역A · 현장D", "contacted", "고객D"),
    # 설치 완료 — 1순위(오전) → 단계 유지
    "done": f4_quote("[진행]설치 완료\n[금액] 합계 3,200,000", "done", "고객E"),
    # 잔금 완료 — 1순위(오전) → 단계 유지
    "settled": f4_quote("[진행]잔금 완료\n[금액] 합계 3,200,000", "done", "고객F"),
    # 꽉 찬 메모(2,000자) + [동의] 꼬리 — [설치일] 추가·절단 방어
    "long": f4_quote(LONG_MEMO, "new", "고객G"),
}


def rpc_body(name):
    if name == "relocation_admin":
        return {"ok": True, "quotes": QUOTES_F3}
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
        if p == "/care-admin.html":
            return self._send(PATCHED_CARE)
        if p == "/care-admin-base.html" and HAS_BASE:
            return self._send(BASE_CARE)
        return super().do_GET()


def data_url_to_bytes(url):
    return base64.b64decode(url.split(",", 1)[1])


def seed_admin():
    return ("localStorage.setItem('beo_relocation_admin_key','test-key');"
            "localStorage.setItem('beo-pipeline-v1', %s);"
            "localStorage.setItem('beo_quote_docs_v1', %s);"
            "localStorage.setItem('beo-care-option-result-v1','{}');"
            "localStorage.setItem('beo_ext_sched','[]');"
            "localStorage.removeItem('beo_ext_cache');"
            % (json.dumps(json.dumps(PIPE_F3)), json.dumps(json.dumps(DOCS_F3))))


# ---------- admin 페이지 안 조회식 ----------
JS_F3 = r"""
(ids) => {
  const T = window.__T;
  const mk = (over) => {
    const d = T.qiBlank();
    Object.assign(d, {
      kind: "견적서", pay: "세금계산서", qtype: "이전설치", isNew: false,
      name: "고객A", phone: "010-0000-0000", date: "2026-12-30",
      workDate: "2027-02-10", workTime: "09:00", workDays: 1,
      fromPlace: "경기 부천시 ○○로 100 · 3층", place: "서울 성동구 ○○길 15 · 2층",
      headline: "방음부스 이전 설치", maker: "드림디자인", grade: "싱글",
      spec: "드림디자인 · 싱글 · 2,330 × 1,810 mm",
      items: [{ name: "방음부스 이전 설치", spec: "드림디자인 · 싱글 · 2,330 × 1,810 mm", qty: 1, amt: 800000 }],
      vatIncluded: false, deposit: "", disc: 0,
      airconMode: "move", airconAmt: "50000",
      notes: "", docNo: "BEO-Q-20261230-1000"
    });
    if (over) Object.assign(d, over);
    return d;
  };
  const grab = (d) => { const t = T.qiTotals(d); const o = {sum: t.sum, supply: t.supply, vat: t.vat, total: t.total,
    rate: t.rate, disc: t.disc, totalBefore: t.totalBefore, hasAcKeys: (('acAmt' in t) || ('acSupply' in t))};
    if (t.acAmt > 0) { o.acAmt = t.acAmt; o.acSupply = t.acSupply; } return o; };
  const out = {};
  out.move = grab(mk({}));
  out.remove = grab(mk({airconMode: "remove", airconAmt: "30000"}));
  out.custom = grab(mk({airconAmt: "70000"}));
  out.empty = grab(mk({airconAmt: ""}));
  out.cash = grab(mk({pay: "현금결제"}));
  out.totalDoc = grab(mk({vatIncluded: true, items: [{name: "방음부스 이전 설치", spec: "", qty: 1, amt: 880000}]}));
  out.disc = grab(mk({disc: 30000}));
  out.none = grab(mk({airconMode: ""}));
  out.unsetPay = grab(mk({pay: ""}));
  out.docMove = T.qiDoc(mk({})).items;
  out.docTotal = T.qiDoc(mk({vatIncluded: true, items: [{name: "방음부스 이전 설치", spec: "", qty: 1, amt: 880000}]})).items;
  out.docCash = T.qiDoc(mk({pay: "현금결제"})).items;
  out.line = T.qiAirconLine(mk({}));
  out.sms = T.qiAirconSmsLines(mk({}));
  /* 카드 경로 — 저장 문서(q:<id>) */
  const byId = (id) => T.getState().quotes.filter(q => q.id === id)[0];
  const q2 = byId(ids.QREL2);
  const cd = T.contractData(q2), cu = T.customerData(q2);
  out.cd = {supply: cd.supply, vat: cd.vat, total: cd.total, deposit: cd.deposit, balance: cd.balance, rows: cd.airconRows};
  out.cu = {supply: cu.supply, vat: cu.vat, total: cu.total, balance: cu.balance, acLines: cu.acLines};
  out.ctext = T.contractText(q2);
  out.schedPay = T.schedPayLine(q2).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  const ms = T.monthSum(T.schedItems(), "2027-02");
  out.month = {sales: ms.sales, vat: ms.vat, bill: ms.bill, salesN: ms.salesN};
  const qm = byId(ids.QREM); const cm = T.contractData(qm);
  out.removeCd = {supply: cm.supply, vat: cm.vat, total: cm.total};
  const qt = byId(ids.QTOT); const ct = T.contractData(qt);
  out.totalCd = {supply: ct.supply, vat: ct.vat, total: ct.total};
  const qc = byId(ids.QCASH); const cc = T.contractData(qc);
  out.cashCd = {supply: cc.supply, vat: cc.vat, total: cc.total};
  return out;
}
"""

RENDER_DOC = r"""
async (arg) => {
  const T = window.__T;
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) { texts.push(String(s)); return orig.call(this, s, x, y, m); };
  let url = "";
  try { const cv = await T.qiCanvas(T.qiDoc(arg.doc), 2); url = cv.toDataURL("image/png"); }
  finally { CanvasRenderingContext2D.prototype.fillText = orig; }
  return { url: url, texts: texts, joined: texts.join("|") };
}
"""

JS_MODAL = r"""
(id) => {
  const T = window.__T;
  T.qiOpen(id);
  const q = T.getQI();
  const sum = (document.getElementById('qi-sumwrap') || {}).innerText || '';
  const acLabel = (document.querySelector('#qi-body .qi-ac-amt > span') || {}).textContent || '';
  const acSmall = (document.querySelector('#qi-body .qi-ac-amt > small') || {}).textContent || '';
  const brief = (document.getElementById('qi-aircon-brief') || {}).textContent || '';
  return { qtype: q.qtype, kind: q.kind, airconMode: q.airconMode, airconAmt: q.airconAmt,
           vatIncluded: q.vatIncluded, totals: T.qiTotals(q),
           sum: sum.replace(/\s+/g, ' ').trim(),
           acLabel: acLabel.trim(), acSmall: acSmall.trim(), brief: brief.trim() };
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
  return {pipe: {supply: p.supply, total: p.total, amtBase: p.amtBase}, cdTotal: cd.total, cdSupply: cd.supply, cdVat: cd.vat};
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
                 vat: document.getElementById('sd-vat').textContent,
                 bal: document.getElementById('sd-balance').textContent};
  T.saveSchedEdit();
  const p = JSON.parse(localStorage.getItem('beo-pipeline-v1'))[id] || {};
  const q = T.getState().quotes.filter(x => x.id === id)[0];
  const cd = T.contractData(q);
  return {paint: paint, pipe: {supply: p.supply, total: p.total, amtBase: p.amtBase},
          cdTotal: cd.total, cdSupply: cd.supply, cdVat: cd.vat};
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-30-fix-f3-f4")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base_url = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    ok = 0
    fails = []
    results = {"checks": [], "after": {}, "before": {}, "f4": {}}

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
    print("\n== V0. copy-guard --strict · HTML 무결성 ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"],
                        capture_output=True, text=True, cwd=str(ROOT))
    check(cg.returncode == 0, "V0-1 copy-guard --strict — 검출 0건 (exit 0)",
          (cg.stdout or "")[-500:] + (cg.stderr or "")[-200:])
    hi = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-pr-integrity.py"), "--only", "html"],
                        capture_output=True, text=True, cwd=str(ROOT))
    check(hi.returncode == 0, "V0-2 HTML 무결성 PASS", (hi.stdout or "")[-400:])

    def rpc_f3(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                             body=json.dumps(rpc_body(name)))

    def open_admin(br, path, w=1280, h=900):
        ctx = br.new_context(viewport={"width": w, "height": h}, locale="ko-KR", timezone_id="Asia/Seoul")
        ctx.route("**/rest/v1/rpc/**", rpc_f3)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.on("console", lambda m: errs.append("console:" + m.text[:300]) if m.type == "error" else None)
        pg.add_init_script(seed_admin())
        pg.goto(base_url + path, wait_until="load")
        pg.wait_for_timeout(1500)
        pg.evaluate("() => document.fonts.ready.then(() => true)")
        pg.wait_for_timeout(200)
        return ctx, pg, errs

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        ids = {"QREL2": QREL2, "QREM": QREM, "QTOT": QTOT, "QCASH": QCASH}

        # ================= F3 — AFTER =================
        print("\n== F3. 에어컨 해체·이전 부가세 포함 고객가 통일 (수정 후) ==")
        ctx, pg, errs = open_admin(br, "/admin.html")
        f3 = pg.evaluate(JS_F3, ids)
        results["after"]["F3"] = f3
        check(f3["move"]["total"] == 930000 and f3["move"]["supply"] == 845455 and f3["move"]["vat"] == 84545
              and f3["move"]["acSupply"] == 45455,
              "F3-1 견적서(qiTotals) 공급 800,000 + 해체·이전 50,000 → 총 930,000 · 공급 845,455 · 부가세 84,545 (55,000 불어남 0)",
              f3["move"])
        check(f3["remove"]["total"] == 910000 and f3["remove"]["supply"] == 827273 and f3["remove"]["vat"] == 82727
              and f3["remove"]["acSupply"] == 27273,
              "F3-2 견적서(qiTotals) 공급 800,000 + 해체만 30,000 → 총 910,000 · 공급 827,273 · 부가세 82,727 (33,000 불어남 0)",
              f3["remove"])
        check(f3["custom"]["total"] == 950000 and f3["custom"]["supply"] == 863636 and f3["custom"]["vat"] == 86364,
              "F3-3 금액 수정 70,000 → 총 950,000 · 공급 863,636 · 부가세 86,364", f3["custom"])
        check(f3["empty"]["total"] == 880000 and f3["empty"]["supply"] == 800000 and f3["empty"]["vat"] == 80000
              and f3["empty"]["hasAcKeys"] is False,
              "F3-4 금액 비움 — ‘별도’ · 총 880,000 그대로(에어컨 0원 합산 · 반환 키도 예전 그대로)", f3["empty"])
        check(f3["none"]["total"] == 880000 and f3["none"]["supply"] == 800000 and f3["none"]["vat"] == 80000
              and f3["none"]["hasAcKeys"] is False,
              "F3-5 에어컨 없음 — 880,000 / 800,000 / 80,000 (예전 산식·반환 키 그대로)", f3["none"])
        check(f3["cash"]["total"] == 850000 and f3["cash"]["supply"] == 850000 and f3["cash"]["vat"] == 0
              and f3["cash"]["rate"] == 0,
              "F3-6 현금결제 — 부가세 0 · 총 850,000 (800,000 + 50,000)", f3["cash"])
        check(f3["totalDoc"]["total"] == 930000 and f3["totalDoc"]["supply"] == 845455 and f3["totalDoc"]["vat"] == 84545,
              "F3-7 총액 기준 문서(880,000 + 50,000) — 총 930,000 · 공급 845,455 · 부가세 84,545 (같은 숫자로 수렴)", f3["totalDoc"])
        check(f3["unsetPay"]["total"] == 930000 and f3["unsetPay"]["supply"] == 845455 and f3["unsetPay"]["vat"] == 84545,
              "F3-8 결제 미정(10% 기본) — 세금계산서와 같은 930,000", f3["unsetPay"])
        check(f3["disc"]["totalBefore"] == 930000 and f3["disc"]["disc"] == 30000 and f3["disc"]["total"] == 900000
              and f3["disc"]["supply"] == 818182 and f3["disc"]["vat"] == 81818,
              "F3-9 특별 할인 30,000 — 정상가(부가세 포함) 930,000 − 30,000 = 900,000 · 공급 818,182 · 부가세 81,818", f3["disc"])
        dm = f3["docMove"]
        check(len(dm) == 2 and dm[1]["isAircon"] is True and dm[1]["amt"] == 45455
              and dm[1]["spec"] == "부가세 포함 50,000원",
              "F3-10 품목표(공급가액 문서) 에어컨 줄 = 공급가액 45,455원 · 규격 ‘부가세 포함 50,000원’", dm[1:])
        dt = f3["docTotal"]
        check(len(dt) == 2 and dt[1]["amt"] == 50000 and dt[1]["spec"] == "",
              "F3-11 품목표(총액 기준 문서) 에어컨 줄 = 50,000원 그대로", dt[1:])
        dc = f3["docCash"]
        check(dc[1]["amt"] == 50000 and dc[1]["spec"] == "",
              "F3-12 품목표(현금결제) 에어컨 줄 = 50,000원 그대로", dc[1:])
        check(f3["line"] == "에어컨 해체·이전 50,000원 (부가세 포함 · 총액 포함)"
              and f3["sms"] == ["에어컨 해체·이전 포함 (5만원 · 부가세 포함)"],
              "F3-13 문구 — 계약 안내 한 줄 · 문자 한 줄에 ‘부가세 포함’", (f3["line"], f3["sms"]))
        cd = f3["cd"]
        check(cd["total"] == 930000 and cd["supply"] == 845455 and cd["vat"] == 84545 and cd["balance"] == 930000
              and cd["rows"][0]["v"] == "50,000원 (부가세 포함 · 총액 포함)",
              "F3-14 카드→계약 안내서(contractData) = 930,000 / 845,455 / 84,545 · 잔금 930,000 · ‘부가세 포함 · 총액 포함’", cd)
        cu = f3["cu"]
        check(cu["total"] == 930000 and cu["balance"] == 930000
              and cu["acLines"] == ["에어컨 해체·이전 포함 (5만원 · 부가세 포함)"],
              "F3-15 카드 복사 문구 데이터(customerData) = 930,000 · 에어컨 한 줄", cu)
        check("총액 (청구 금액): 930,000원" in f3["ctext"] and "부가세 (공급가액 × 10%): 84,545원" in f3["ctext"]
              and "공급가액: 845,455원" in f3["ctext"],
              "F3-16 계약 안내서 문구(contractText) — 공급가액 845,455 · 부가세 84,545 · 총액 930,000",
              [l for l in f3["ctext"].split("\n") if "930,000" in l or "84,545" in l or "845,455" in l][:6])
        sp = f3["schedPay"]
        check("공급 845,455원" in sp and "부가세 84,545원" in sp and "총 930,000원" in sp and "잔금 930,000원" in sp
              and "에어컨 해체·이전 50,000원 포함" in sp,
              "F3-17 일정 입금 줄(schedPayLine) = 공급 845,455 · 부가세 84,545 · 총 930,000 · 잔금 930,000 · 에어컨 배지", sp[:300])
        m = f3["month"]
        check(m["sales"] == 3368183 and m["vat"] == 251817 and m["bill"] == 3620000 and m["salesN"] == 4,
              "F3-18 월 매출(monthSum · 2027-02) — 매출 3,368,183 · 부가세 251,817 · 청구 3,620,000 (에어컨 55,000 불어남 0)", m)
        check(f3["removeCd"]["total"] == 910000 and f3["totalCd"]["total"] == 930000 and f3["cashCd"]["total"] == 850000,
              "F3-19 카드 금액 정본 — 해체만 910,000 · 총액 기준 930,000 · 현금결제 850,000", (f3["removeCd"], f3["totalCd"], f3["cashCd"]))

        # 카드 DOM (이전설치 탭으로 이동한 뒤)
        pg.evaluate("() => { const b = document.querySelector('[data-nav=\"reloc\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(900)
        dom = pg.evaluate(r"""(id) => {
          const card = Array.from(document.querySelectorAll('.qsheet')).filter(c => c.querySelector('[data-money-id="' + id + '"]'))[0];
          if (!card) return null;
          const a = card.querySelector('[data-amt="airconsync"]');
          return {keyAmt: (card.querySelector('.qs-keyrow .amt') || {}).textContent || '',
                  bal: (card.querySelector('[data-amt="balance"]') || {}).textContent || '',
                  supplyIn: (card.querySelector('[data-money-k="supply"]') || {}).value || '',
                  totalIn: (card.querySelector('[data-money-k="total"]') || {}).value || '',
                  ac: a ? {add: a.dataset.add, total: a.dataset.total, bl: a.dataset.bl, txt: a.innerText.replace(/\s+/g, ' ')} : null};
        }""", QREL2)
        results["after"]["cardDOM"] = dom
        check(dom and dom["keyAmt"] == "930,000원" and "930,000원" in dom["bal"]
              and dom["supplyIn"] == "800000" and dom["totalIn"] == "880000"
              and dom["ac"] and dom["ac"]["add"] == "50000" and dom["ac"]["total"] == "930000",
              "F3-20 카드(고객A) — 요약 930,000원 · 잔금 930,000원 · 입력칸 저장값 800,000/880,000 · ❄️ 에어컨 +50,000원 줄", dom)

        # 일정 수정창 왕복
        se = pg.evaluate(JS_SCHED_OPEN, QREL2)
        results["after"]["schedEdit"] = se
        check(se["supply"] == "845455" and se["total"] == "930000" and se["vat"] == "84,545원"
              and se["bal"] == "930,000원" and "에어컨 해체·이전 50,000원 포함 금액" in se["note"],
              "F3-21 일정 수정창 — 공급 845,455 · 전체 930,000 · 부가세 84,545원 · 잔금 930,000원 · 에어컨 포함 안내", se)
        pg.screenshot(path=str(out / "after-sched-edit-1280.png"))
        se2 = pg.evaluate(JS_SCHED_SAVE, QREL2)
        results["after"]["schedSaveNoChange"] = se2
        check(se2["pipe"]["supply"] == 800000 and se2["pipe"]["total"] == ""
              and se2["cdTotal"] == 930000 and se2["cdSupply"] == 845455 and se2["cdVat"] == 84545,
              "F3-22 일정 수정창 그대로 저장 → 저장값 800,000 유지 · 총액 930,000 · 1원 어긋남 0", se2)
        se3 = pg.evaluate(JS_SCHED_EDIT_AMT, {"id": QREL2, "val": "900000"})
        results["after"]["schedEditAmount"] = se3
        check(se3["paint"]["total"] == "990000" and se3["paint"]["bal"] == "990,000원"
              and se3["pipe"]["supply"] == 854545 and se3["cdTotal"] == 990000 and se3["cdSupply"] == 900000,
              "F3-23 일정 수정창에서 공급 900,000 입력 → 저장값 854,545 + 에어컨 50,000 = 총액 990,000 (이중 합산 0)", se3)

        # 새로고침 후 모달·캔버스 (수정 후)
        pg.evaluate("() => { " + seed_admin() + " }")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(1500)
        pg.evaluate("() => document.fonts.ready.then(() => true)")
        mod = pg.evaluate(JS_MODAL, QREL2)
        results["after"]["modal"] = mod
        check(mod["totals"]["total"] == 930000 and "930,000원" in mod["sum"]
              and "에어컨 해체·이전" in mod["sum"] and "(부가세 포함 · 총액 합산)" in mod["sum"]
              and "부가세 포함 고객가" in mod["acLabel"] and "부가세 포함 고객가" in mod["acSmall"],
              "F3-24 모달 — 합계 줄 930,000원 · ‘에어컨 해체·이전 (부가세 포함 · 총액 합산) 50,000원’ · 입력 라벨 ‘부가세 포함 고객가’",
              (mod["sum"][-240:], mod["acLabel"], mod["acSmall"][:120]))
        check("해체·이전 · 50,000원 (부가세 포함)" in mod["brief"],
              "F3-25 접힘 요약 = ‘해체·이전 · 50,000원 (부가세 포함)’", mod["brief"])
        pg.evaluate("() => { const f = document.querySelector('#qi-body details[data-qifold=\"aircon\"]'); if (f) f.open = true; const el = document.querySelector('#qi-body [data-qi-ac-amt]'); if (el) el.scrollIntoView({block: 'center'}); }")
        pg.wait_for_timeout(300)
        pg.locator("#qi-modal").screenshot(path=str(out / "after-modal-1280.png"))
        qi_doc = pg.evaluate("() => window.__T.getQI()")
        r_after = pg.evaluate(RENDER_DOC, {"doc": qi_doc})
        (out / "after-quote.png").write_bytes(data_url_to_bytes(r_after["url"]))
        results["after"]["quoteTexts"] = r_after["texts"]
        check("930,000 원" in r_after["texts"] and "845,455 원" in r_after["texts"] and "84,545 원" in r_after["texts"]
              and "45,455 원" in r_after["texts"] and "부가세 포함 50,000원" in r_after["texts"],
              "F3-26 견적서 캔버스 — 에어컨 줄 45,455원 · ‘부가세 포함 50,000원’ · 공급 845,455원 · 부가세 84,545원 · 총 930,000원",
              [t for t in r_after["texts"] if "원" in t][-14:])
        check(not errs, "F3-27 admin 콘솔·페이지 오류 0 (수정 후)", errs[:3])
        ctx.close()

        # ================= F3 — BEFORE (origin/main) =================
        print("\n== F3. 수정 전(origin/main) 비교 ==")
        if HAS_BASE:
            ctxb, pgb, errsb = open_admin(br, "/admin-base.html")
            f3b = pgb.evaluate(JS_F3, ids)
            results["before"]["F3"] = f3b
            check(f3b["move"]["total"] == 935000 and f3b["remove"]["total"] == 913000,
                  "F3-B 수정 전 — 해체·이전 50,000 → 935,000(5,000 더) · 해체만 30,000 → 913,000(3,000 더) 확인", (f3b["move"]["total"], f3b["remove"]["total"]))
            modb = pgb.evaluate(JS_MODAL, QREL2)
            results["before"]["modal"] = modb
            pgb.evaluate("() => { const f = document.querySelector('#qi-body details[data-qifold=\"aircon\"]'); if (f) f.open = true; const el = document.querySelector('#qi-body [data-qi-ac-amt]'); if (el) el.scrollIntoView({block: 'center'}); }")
            pgb.wait_for_timeout(300)
            pgb.locator("#qi-modal").screenshot(path=str(out / "before-modal-1280.png"))
            qi_doc_b = pgb.evaluate("() => window.__T.getQI()")
            r_before = pgb.evaluate(RENDER_DOC, {"doc": qi_doc_b})
            (out / "before-quote.png").write_bytes(data_url_to_bytes(r_before["url"]))
            results["before"]["quoteTexts"] = r_before["texts"]
            ctxb.close()
        else:
            print("  (origin/main 비교 생략 — BASE 없음)")

        # ================= F4 — care-admin =================
        print("\n== F4. care-admin 설치 희망일 [승인] → 예약확정 전환 · admin 달력 (수정 후) ==")
        # 결과 코드는 care-beta 의 BEOOption 으로 만든다(로컬 · 외부 발신 0)
        ctx0 = br.new_context(viewport={"width": 800, "height": 600}, locale="ko-KR")
        pg0 = ctx0.new_page()
        pg0.goto(base_url + "/care-beta.html", wait_until="domcontentloaded")
        pg0.wait_for_function("() => !!window.BEOOption", timeout=20000)
        codes = pg0.evaluate("""(c) => ({ c: BEOOption.encodeContract(c.contract), r: BEOOption.encodeResult(c.contract, c.sel) })""",
                             {"contract": CONTRACT, "sel": SEL})
        ctx0.close()
        rc = codes["r"]

        def make_care_route(rec, quotes):
            def handler(route, request):
                u = request.url
                if "supabase.co" not in u:
                    route.continue_()
                    return
                try:
                    payload = json.loads(request.post_data or "{}")
                except Exception:
                    payload = {}

                def ok(obj=None):
                    route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                                  body=json.dumps(obj if obj is not None else {"ok": True}, ensure_ascii=False))
                if "/rest/v1/rpc/relocation_admin" in u:
                    act = payload.get("p_action")
                    if act == "list":
                        ok({"ok": True, "quotes": quotes})
                        return
                    if act == "update":
                        rec.setdefault("updates", []).append(payload.get("p_payload"))
                    ok({"ok": True})
                    return
                if "/rest/v1/rpc/care_admin" in u:
                    act = payload.get("p_action")
                    if act == "state":
                        ok({"ok": True, "orders": [{"id": QID, "token": TOKEN}]})
                        return
                    if act == "inquiries":
                        ok({"ok": True, "inquiries": []})
                        return
                    ok({"ok": True})
                    return
                if "/rest/v1/rpc/price_admin" in u:
                    ok({"ok": True, "base": {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200}, "opt": {}})
                    return
                ok({"ok": True})
            return handler

        def open_care(page_path, case_row, w=1280, h=900):
            rec = {"console": [], "pageerror": [], "updates": []}
            ctl = br.new_context(viewport={"width": w, "height": h}, timezone_id="Asia/Seoul", locale="ko-KR")
            ctl.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','%s');localStorage.setItem('beo-market-admin-key','%s');"
                                "localStorage.setItem('beo-care-option-result-v1', %s);}catch(e){}"
                                % (KEY, KEY, json.dumps(json.dumps({QID: {"code": rc, "at": "2026-12-30"}}))))
            pgc = ctl.new_page()
            pgc.on("console", lambda m: rec["console"].append(m.text[:200]) if m.type == "error" else None)
            pgc.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:200]))
            pgc.route("**/*", make_care_route(rec, [case_row]))
            pgc.goto(base_url + page_path + f"?id={QID}&care=1&qv=9911", wait_until="domcontentloaded", timeout=60000)
            pgc.wait_for_selector('[data-cid="%s"]' % QID, timeout=30000)
            if case_row.get("status") != "done":
                pgc.wait_for_selector("[data-optpdok], .opt-pd-on", timeout=30000)
            pgc.wait_for_timeout(900)
            return ctl, pgc, rec

        def read_state(pgc, rec):
            memo = rec["updates"][-1].get("memo", "") if rec["updates"] else ""
            status = rec["updates"][-1].get("status", "") if rec["updates"] else ""
            pipe = pgc.evaluate("() => JSON.parse(localStorage.getItem('beo-pipeline-v1') || '{}')[%s] || {}" % json.dumps(QID))
            toast = pgc.evaluate("() => (document.getElementById('toast') || {}).textContent || ''")
            head = pgc.evaluate("() => ((document.querySelector('.opt-pd-h') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
            note = pgc.evaluate("() => ((document.querySelector('.opt-pd-note') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
            conf = pgc.evaluate("() => ((document.querySelector('.opt-pd-cfnote') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
            return {"memo": memo, "status": status, "pipe": {k: pipe.get(k) for k in ("stage", "installDate", "installTime")},
                    "toast": toast, "head": head, "note": note, "confirmNote": conf,
                    "updates": len(rec["updates"])}

        f4_res = results["f4"]

        # --- new: 1순위(오전) 승인 → 예약확정 + 달력 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["new"])
        note_before = pgc.evaluate("() => ((document.querySelector('.opt-pd-note') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
        check("예약확정 단계로 함께 바뀌어" in note_before and "날짜만 확인됨" not in note_before,
              "F4-1 안내 문구 — ‘신규·상담중 고객은 예약확정 단계로 함께 바뀌어 admin.html 일정 달력에 바로 표시’ (거짓 안내 0)", note_before)
        pgc.locator(".opt-pd").first.screenshot(path=str(out / "f4-new-before-approve.png"))
        pgc.locator("[data-optpdok]").first.click()
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["new"] = st
        check("[진행]예약확정" in st["memo"] and "[설치일]2027-01-12 09:00" in st["memo"]
              and st["memo"].count("[진행]") == 1 and "[진행]상담중" not in st["memo"],
              "F4-2 new + 1순위(오전) 승인 → 메모 [진행]예약확정 + [설치일]2027-01-12 09:00", st["memo"].split("\n")[:4])
        check(st["status"] == "contacted" and st["pipe"]["stage"] == "reserved"
              and st["pipe"]["installDate"] == "2027-01-12" and st["pipe"]["installTime"] == "09:00",
              "F4-3 new 승인 → pipe.stage=reserved · installDate/Time 저장 · RPC status=contacted", st["pipe"])
        check("예약확정으로 함께 전환" in st["toast"] and "일정 달력에 올렸습니다" in st["toast"],
              "F4-4 토스트 — ‘예약확정으로 함께 전환 — admin.html 일정 달력에 올렸습니다’", st["toast"])
        pgc.locator(".opt-pd").first.screenshot(path=str(out / "f4-new-after-approve.png"))
        # 같은 페이지에서 2순위 → 이제는 예약확정이라 확인 바에 ‘단계 그대로’
        pgc.locator("[data-optpdok]").first.click()
        pgc.wait_for_timeout(400)
        conf = pgc.evaluate("() => ((document.querySelector('.opt-pd-cfnote') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
        pgc.locator(".opt-pd-conf").first.screenshot(path=str(out / "f4-confirm-bar-after.png"))
        pgc.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
        pgc.wait_for_timeout(900)
        st2 = read_state(pgc, rec)
        f4_res["new_second"] = st2
        check("단계는 지금 ‘예약확정’ 그대로 유지" in conf,
              "F4-5 예약확정 전환 뒤 다시 다른 순위 → 확인 바 ‘단계는 지금 ‘예약확정’ 그대로 유지됩니다’", conf)
        check("[진행]예약확정" in st2["memo"] and st2["memo"].count("[진행]") == 1
              and "[설치일]2027-01-14 13:00" in st2["memo"] and st2["status"] == "contacted",
              "F4-6 변경 승인 → [설치일]2027-01-14 13:00 · [진행] 줄 1개 유지(중복 0)", st2["memo"].split("\n")[:4])
        check(not rec["console"] and not rec["pageerror"], "F4-7 new 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- talk: 3순위(무관) 승인 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["talk"])
        pgc.locator("[data-optpdok]").last.click()
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["talk"] = st
        check("[진행]예약확정" in st["memo"] and "[설치일]2027-01-16" in st["memo"]
              and "[설치일]2027-01-16 " not in st["memo"] and "[진행]상담중" not in st["memo"]
              and st["memo"].count("[진행]") == 1,
              "F4-8 talk + 3순위(무관) 승인 → [진행]예약확정 + [설치일]2027-01-16 (시간 없이)", st["memo"].split("\n")[:4])
        check(st["status"] == "contacted" and st["pipe"]["stage"] == "reserved" and st["pipe"]["installTime"] == "",
              "F4-9 talk 승인 → 예약확정 전환 · 시간 미지정", st["pipe"])
        check("예약확정으로 함께 전환" in st["toast"] and "시간 미지정" in st["toast"] and "달력에는 시간을 넣어야" in st["toast"],
              "F4-10 토스트 — 시간 미지정은 달력에 시간을 넣어야 표시된다고 안내", st["toast"])
        check(not rec["console"] and not rec["pageerror"], "F4-11 talk 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- new2: 기존 확정일 있는 new → 확인 바(예약확정 전환 안내) → 변경 승인 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["new2"])
        pgc.locator("[data-optpdok]").first.click()   # 1순위 = 이미 확정된 2027-01-12 09:00 → 확인 바 없이 저장? (curDate 2027-01-05 → 다름 → 확인 바)
        pgc.wait_for_timeout(400)
        conf = pgc.evaluate("() => ((document.querySelector('.opt-pd-cfnote') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
        f4_res["new2_confirm"] = conf
        check("‘신규’ 단계는 예약확정으로 함께 전환" in conf and "admin.html 일정 달력에 표시" in conf,
              "F4-12 new + 기존 확정일 → 확인 바 1줄 ‘지금 ‘신규’ 단계는 예약확정으로 함께 전환되어 admin.html 일정 달력에 표시’", conf)
        pgc.locator(".opt-pd-conf").first.screenshot(path=str(out / "f4-confirm-new-1280.png"))
        pgc.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["new2"] = st
        check("[진행]예약확정" in st["memo"] and "[설치일]2027-01-12 09:00" in st["memo"]
              and st["memo"].count("[진행]") == 1 and st["memo"].count("[설치일]") == 1
              and st["pipe"]["stage"] == "reserved",
              "F4-13 확인 바 변경 승인 → [진행]예약확정 + [설치일]2027-01-12 09:00 · 중복 0 · pipe.stage=reserved", st["memo"].split("\n")[:4])
        check(not rec["console"] and not rec["pageerror"], "F4-14 new2 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- reserved: 이미 예약확정 → 단계 유지 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["reserved"])
        pgc.locator("[data-optpdok]").first.click()
        pgc.wait_for_timeout(400)
        conf = pgc.evaluate("() => ((document.querySelector('.opt-pd-cfnote') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
        pgc.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["reserved"] = st
        check("단계는 지금 ‘예약확정’ 그대로 유지" in conf,
              "F4-15 reserved 확인 바 — ‘단계는 지금 ‘예약확정’ 그대로 유지됩니다’ 안내", conf)
        check("[진행]예약확정" in st["memo"] and st["memo"].count("[진행]") == 1
              and "[설치일]2027-01-12 09:00" in st["memo"] and st["status"] == "contacted",
              "F4-16 reserved 승인 → 단계 그대로(다운그레이드 0) · 설치일만 변경", st["memo"].split("\n")[:4])
        check(not rec["console"] and not rec["pageerror"], "F4-17 reserved 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- done: 설치 완료 유지 (완료 고객은 카드에 승인 버튼이 없으므로 함수 직접 호출로 검증) ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["done"])
        pgc.evaluate("(arg) => { const C = window.__C; const q = C.getState().quotes.filter(x => x.id === arg.id)[0]; C.approveInstallDate(q, arg.d, arg.t); }",
                     {"id": QID, "d": "2027-01-12", "t": "09:00"})
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["done"] = st
        check("[진행]설치 완료" in st["memo"] and "[진행]예약확정" not in st["memo"]
              and "[설치일]2027-01-12 09:00" in st["memo"] and st["status"] == "done",
              "F4-18 done 승인 → 설치 완료 유지(예약확정으로 다운그레이드 0) · 설치일만 저장", st["memo"].split("\n")[:4])
        check("stage" not in st["pipe"] or st["pipe"].get("stage") in (None, "done"),
              "F4-19 done — pipe.stage 덮어쓰기 0", st["pipe"])
        check(not rec["console"] and not rec["pageerror"], "F4-20 done 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- settled: 잔금 완료 유지 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["settled"])
        pgc.evaluate("(arg) => { const C = window.__C; const q = C.getState().quotes.filter(x => x.id === arg.id)[0]; C.approveInstallDate(q, arg.d, arg.t); }",
                     {"id": QID, "d": "2027-01-12", "t": "09:00"})
        pgc.wait_for_timeout(1000)
        st = read_state(pgc, rec)
        f4_res["settled"] = st
        check("[진행]잔금 완료" in st["memo"] and "[진행]예약확정" not in st["memo"]
              and "[설치일]2027-01-12 09:00" in st["memo"] and st["status"] == "done",
              "F4-21 settled 승인 → 잔금 완료 유지(다운그레이드 0) · 설치일만 저장", st["memo"].split("\n")[:4])
        check(not rec["console"] and not rec["pageerror"], "F4-22 settled 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- long: 꽉 찬 메모(2,000자) + [동의] 꼬리 ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["long"])
        pgc.locator("[data-optpdok]").first.click()
        pgc.wait_for_timeout(400)
        if pgc.locator(".opt-pd-conf .opt-pd-cbtn.ok").count():
            pgc.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
            pgc.wait_for_timeout(900)
        st = read_state(pgc, rec)
        f4_res["long"] = {"len": len(st["memo"]), "head": st["memo"].split("\n")[:4], "tail": st["memo"][-80:],
                          "pipe": st["pipe"], "status": st["status"]}
        mm = st["memo"]
        tail_ok = False
        try:
            last = [l for l in mm.split("\n") if l.startswith("[동의]")][-1]
            json.loads(last[len("[동의]"):].strip())
            tail_ok = True
        except Exception:
            tail_ok = False
        check(len(mm) <= 2000 and "[설치일]2027-01-12 09:00" in mm and "[진행]예약확정" in mm and tail_ok,
              "F4-23 꽉 찬 메모(2,000자) 승인 → [진행]예약확정 · [설치일] · [동의] JSON 보존 · 2,000자 이하",
              (len(mm), st["memo"][:120], st["memo"][-120:]))
        check(not rec["console"] and not rec["pageerror"], "F4-24 long 흐름 콘솔·페이지 오류 0", (rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- 390px 레이아웃(확인 바 포함) ---
        ctl, pgc, rec = open_care("/care-admin.html", F4_CASES["new"], w=390, h=844)
        pgc.locator("[data-optpdok]").first.click()
        pgc.wait_for_timeout(1000)
        ov = pgc.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        pgc.locator(".opt-pd").first.screenshot(path=str(out / "f4-new-after-390.png"))
        check(ov == 0 and not rec["console"] and not rec["pageerror"],
              "F4-25 390×844 — 가로 넘침 0 · 콘솔·페이지 오류 0", (ov, rec["console"][:2], rec["pageerror"][:2]))
        ctl.close()

        # --- admin.html 쪽: 승인된 메모·status 로 admin 일정에 뜨는지 ---
        admin_memo = f4_res["new"]["memo"]
        admin_status = f4_res["new"]["status"]
        admin_quote = f4_quote(admin_memo, admin_status, "고객A")
        rec_a = {"console": [], "pageerror": [], "updates": []}

        def route_admin4(route, request):
            if request.method == "OPTIONS":
                return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
            name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
            body = {"ok": True, "quotes": [admin_quote]} if name == "relocation_admin" else {"ok": True}
            if name == "market_admin":
                body = {"ok": True, "listings": [], "inquiries": []}
            if name == "price_admin":
                body = {"ok": True, "items": []}
            return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                                 body=json.dumps(body))

        ca = br.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
        ca.route("**/rest/v1/rpc/**", route_admin4)
        cpa = ca.new_page()
        cpa.on("console", lambda m: rec_a["console"].append(m.text[:200]) if m.type == "error" else None)
        cpa.on("pageerror", lambda e: rec_a["pageerror"].append(str(e)[:200]))
        cpa.add_init_script("localStorage.setItem('beo_relocation_admin_key','test-key');"
                            "localStorage.setItem('beo-pipeline-v1','{}');"
                            "localStorage.setItem('beo_quote_docs_v1','{}');"
                            "localStorage.setItem('beo_ext_sched','[]');localStorage.removeItem('beo_ext_cache');")
        cpa.goto(base_url + "/admin.html", wait_until="load")
        cpa.wait_for_timeout(1500)
        admin_f4 = cpa.evaluate("""() => {
          const T = window.__T;
          const q = T.getState().quotes.filter(x => x.id === %s)[0];
          const items = T.schedItems();
          const it = items.filter(i => i.q && String(i.q.id) === %s)[0] || null;
          return {stage: q ? T.stageOf(q) : null,
                  inSched: !!it, date: it ? it.date : null, time: it ? it.time : null,
                  dateOnly: it ? it.dateOnly : null, isNew: it ? it.isNew : null,
                  total: items.length};
        }""" % (json.dumps(QID), json.dumps(QID)))
        results["f4"]["admin_after"] = admin_f4
        check(admin_f4["stage"] == "reserved" and admin_f4["inSched"] and admin_f4["date"] == "2027-01-12"
              and admin_f4["time"] == "09:00",
              "F4-26 admin.html — 승인 결과 반영 후 stageOf=reserved · 일정 달력 항목(2027-01-12 09:00)에 올라옴", admin_f4)
        # 일정 탭 화면(달력)에 실제로 그려지는지 — 일정 탭 → 다음 달(2027-01) → 12일 선택
        cpa.evaluate("() => { const b = document.querySelector('[data-nav=\"sched\"]'); if (b) b.click(); }")
        cpa.wait_for_timeout(700)
        cpa.evaluate("() => { const b = document.querySelector('[data-cal-nav=\"1\"]'); if (b) b.click(); }")
        cpa.wait_for_timeout(700)
        cpa.evaluate("() => { const b = document.querySelector('[data-cal-day=\"2027-01-12\"]'); if (b) b.click(); }")
        cpa.wait_for_timeout(700)
        sched_dom = cpa.evaluate(r"""() => {
          const pills = Array.from(document.querySelectorAll('.cal-pill')).map(e => e.textContent.trim());
          const rows = Array.from(document.querySelectorAll('.srow')).map(e => e.innerText.replace(/\s+/g, ' ').trim());
          const cells = Array.from(document.querySelectorAll('[data-cal-day]')).map(e => e.getAttribute('data-cal-day'));
          return {pills: pills, rows: rows.slice(0, 3), has12: cells.indexOf('2027-01-12') >= 0,
                  hidden: (document.querySelector('.sched-warn') || {}).innerText || ''};
        }""")
        results["f4"]["admin_dom"] = sched_dom
        on_cal = any("고객A" in x for x in sched_dom["pills"]) or any("고객A" in r for r in sched_dom["rows"])
        check(on_cal and "단계가" not in sched_dom["hidden"],
              "F4-27 admin 일정 탭 화면 — 2027-01-12 달력/카드에 ‘고객A’ 표시 · ‘단계가 …’ 숨김 경고 0",
              (sched_dom["has12"], sched_dom["pills"][:8], sched_dom["rows"][:1], sched_dom["hidden"][:80]))
        cpa.screenshot(path=str(out / "f4-admin-schedule-after-1280.png"))
        check(not rec_a["console"] and not rec_a["pageerror"], "F4-28 admin 쪽 콘솔·페이지 오류 0", (rec_a["console"][:2], rec_a["pageerror"][:2]))
        ca.close()

        # --- F4 BEFORE (origin/main care-admin) ---
        if HAS_BASE:
            print("\n== F4. 수정 전(origin/main) care-admin 비교 ==")
            ctl, pgc, rec = open_care("/care-admin-base.html", F4_CASES["new"])
            note_b = pgc.evaluate("() => ((document.querySelector('.opt-pd-note') || {}).innerText || '').replace(/\\s+/g, ' ').trim()")
            pgc.locator(".opt-pd").first.screenshot(path=str(out / "f4-new-before-base.png"))
            pgc.locator("[data-optpdok]").first.click()
            pgc.wait_for_timeout(1000)
            stb = read_state(pgc, rec)
            results["before"]["f4_new"] = stb
            pgc.locator(".opt-pd").first.screenshot(path=str(out / "f4-new-after-base.png"))
            check("[진행]예약확정" not in stb["memo"] and stb["pipe"].get("stage") in (None, ""),
                  "F4-B 수정 전 care-admin — [설치일]만 저장 · 예약확정 전환 0 · pipe.stage 없음 (문제 재현)",
                  (stb["memo"].split("\n")[:3], stb["pipe"]))
            check("날짜만 확인됨" in note_b, "F4-B 수정 전 안내 문구 — 사실과 다른 ‘「날짜만 확인됨」 목록에 표시’ 문구 확인", note_b)
            ctl.close()
            # 수정 전 결과를 admin 에 넣으면 달력에 안 뜬다
            before_quote = f4_quote(stb["memo"], stb["status"], "고객A")

            def route_admin_b(route, request):
                if request.method == "OPTIONS":
                    return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
                name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
                body = {"ok": True, "quotes": [before_quote]} if name == "relocation_admin" else {"ok": True}
                if name == "market_admin":
                    body = {"ok": True, "listings": [], "inquiries": []}
                if name == "price_admin":
                    body = {"ok": True, "items": []}
                return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                                     body=json.dumps(body))
            cb = br.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
            cb.route("**/rest/v1/rpc/**", route_admin_b)
            cpb = cb.new_page()
            cpb.add_init_script("localStorage.setItem('beo_relocation_admin_key','test-key');"
                                "localStorage.setItem('beo-pipeline-v1','{}');localStorage.setItem('beo_quote_docs_v1','{}');"
                                "localStorage.setItem('beo_ext_sched','[]');localStorage.removeItem('beo_ext_cache');")
            cpb.goto(base_url + "/admin.html", wait_until="load")
            cpb.wait_for_timeout(1500)
            admin_b = cpb.evaluate("""() => {
              const T = window.__T;
              const q = T.getState().quotes.filter(x => x.id === %s)[0];
              const items = T.schedItems();
              const it = items.filter(i => i.q && String(i.q.id) === %s)[0] || null;
              return {stage: q ? T.stageOf(q) : null, inSched: !!it, date: it ? it.date : null};
            }""" % (json.dumps(QID), json.dumps(QID)))
            results["before"]["admin_f4"] = admin_b
            check(admin_b["stage"] in ("new", "talk") and admin_b["inSched"] is False,
                  "F4-B 수정 전 결과를 admin 에 넣으면 stage=new/talk · schedItems 제외(달력에 안 뜸) — 문제 재현", admin_b)
            cb.close()

        # ================= 전/후 비교 이미지 =================
        print("\n== 전/후 비교 이미지 ==")
        try:
            from PIL import Image, ImageDraw

            def compose(left, right, lcap, rcap, dst, scale=None):
                if not (pathlib.Path(left).exists() and pathlib.Path(right).exists()):
                    return False
                a, b = Image.open(left).convert("RGB"), Image.open(right).convert("RGB")
                h = max(a.height, b.height)
                w = a.width + b.width + 24
                cv = Image.new("RGB", (w, h + 44), (246, 243, 238))
                cv.paste(a, (0, 44))
                cv.paste(b, (a.width + 24, 44))
                d = ImageDraw.Draw(cv)
                d.text((10, 12), lcap, fill=(120, 40, 30))
                d.text((a.width + 34, 12), rcap, fill=(20, 100, 60))
                if scale:
                    cv = cv.resize((int(cv.width * scale), int(cv.height * scale)))
                cv.save(dst)
                return True

            made = []
            if compose(out / "before-modal-1280.png", out / "after-modal-1280.png",
                       "BEFORE  origin/main - total 935,000 (aircon 55,000)", "AFTER  fix - total 930,000 (aircon 50,000 incl. VAT)",
                       out / "compare-f3-modal.png", scale=0.6):
                made.append("compare-f3-modal.png")
            if compose(out / "before-quote.png", out / "after-quote.png",
                       "BEFORE  quote 935,000", "AFTER  quote 930,000", out / "compare-f3-quote.png", scale=0.5):
                made.append("compare-f3-quote.png")
            if compose(out / "f4-new-before-base.png", out / "f4-new-after-approve.png",
                       "BEFORE  origin/main - stage unchanged", "AFTER  fix - reserved + admin calendar",
                       out / "compare-f4-care-admin.png", scale=0.75):
                made.append("compare-f4-care-admin.png")
            results["compare"] = made
            print("  compare:", made)
        except Exception as e:  # noqa: BLE001
            print("  (비교 이미지 생성 실패:", e, ")")

    srv.shutdown()
    results["pass"] = ok
    results["fail"] = len(fails)
    results["failed"] = fails
    (out / "verify-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n==== RESULT: PASS %d · FAIL %d ====" % (ok, len(fails)))
    if fails:
        print("FAILED:", fails)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
