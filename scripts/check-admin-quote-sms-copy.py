#!/usr/bin/env python3
"""📝 admin 견적서 문자 복사 문구 — 2026-12-24 보수·깔끔 개편 검증

    python3 scripts/check-admin-quote-sms-copy.py

· admin.html 사본에만 테스트용 export 를 끼워 넣어(저장소 파일 무수정) 문자 생성 함수를
  케이스별로 직접 호출한다 — qiSmsBody(신규/이전/철거/계약서) · simpleQuoteMessage ·
  calcCustomerText · bookingConfirmMessage · qiFromQuote→qiSmsBody(접수 카드 경로).
· 운영 DB·Supabase 무접촉 (브라우저 route 모의). pageerror 0건.
"""
import json
import os
import pathlib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")

BANNED = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
RISKY = ["추가비용 없음", "추가 비용 없음", "원하시는 날짜", "별도 추가 작업", "안내 금액 외", "무조건", "사전 실측", "100%"]
NEW_LINE = "안내드린 사양 외 추가 작업이 없으면 변동 없이 진행됩니다."
CLOSE_LINE = "희망하시는 일정 알려 주시면 가능한 날짜 확인해서 안내드릴게요. 편하게 말씀해 주세요!"

EXPORT_NAMES = ["qiSmsBody", "qiSmsShipIncluded", "qiSmsNewSpecText", "qiSmsDiscLabel", "qiSmsPayBlock",
                "qiSmsNewBoothBody", "qiTotals", "qiClean", "simpleQuoteMessage", "customerData",
                "calcCustomerText", "bookingConfirmMessage", "qiContractMessage", "qiFromQuote", "qiOpen",
                "msgNoExtraLine", "msgCloseLines", "msgDateCloseText", "msgManWon"]
EXPORT_JS = ("\nwindow.__T = {" + ",".join(EXPORT_NAMES) + ","
             "setQuotes:function(a){ state.quotes = a; },"
             "setPipe:setPipe, getQI:function(){ return QI; },"
             "quote:function(id){ return quoteById(id); }};\n")

MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1, "export 삽입 지점 불일치"
PATCHED = ADMIN.replace(MARK, EXPORT_JS + MARK)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.split("?")[0] == "/admin.html":
            body = PATCHED.encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


CASES_JS = r"""
() => {
  const T = window.__T;
  const out = {};
  const base = {
    kind: "견적서", qtype: "신규설치", isNew: true, pay: "현금영수증",
    name: "테스트", phone: "010-0000-0000", date: "2026-12-24", workDate: "", workTime: "09:00", workDays: 1,
    place: "서울 강남구 역삼동", fromPlace: "", headline: "", maker: "베오방음", grade: "슈퍼싱글",
    wmm: "2300", dmm: "1700", hmm: "2280",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm · 운송 포함(수도권)",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm · 운송 포함(수도권)", qty: 1, amt: 3950000 }],
    vatIncluded: true, deposit: "", options: [],
    notes: "본 견적서의 유효기간은 작성일로부터 7일입니다.\n운송비는 김포 출발 수도권 기준으로 위 금액에 포함되어 있습니다.",
    ladderFrom: false, ladderTo: false, carryFrom: false, carryTo: false, carryFromAmt: "", carryToAmt: "",
    quoteId: "", docNo: "BEO-Q-20261224", docKey: "", disc: 100000, discLabel: "대표 특별 할인",
    simUrl: "https://beosoundproof.com/configurator.html?w=2300&d=1700&gr=ss&pj=in600&view=3d"
  };
  const mk = (o) => Object.assign({}, base, o || {});
  const q1 = { id: "q-metro", customer_name: "김수도", customer_phone: "010-1111-2222",
    brand: "[신규부스] 슈퍼싱글", booth_type: "싱글", width_mm: 2300, depth_mm: 1700,
    to_region: "수도권 · 서울 강남구 역삼동", memo: "[지역] 수도권\n[SIM_SPEC] {\"model\":\"ss\",\"w\":2300,\"d\":1700,\"sh\":\"metro\"}" };
  const q2 = { id: "q-jeju", customer_name: "박제주", customer_phone: "010-2222-3333",
    brand: "[신규부스] 슈퍼싱글", booth_type: "싱글", width_mm: 2300, depth_mm: 1700,
    to_region: "초원거리 · 제주 제주시 연동", memo: "[지역] 초원거리\n[SIM_SPEC] {\"model\":\"ss\",\"w\":2300,\"d\":1700,\"sh\":\"far2\"}" };
  const q3 = { id: "q-far", customer_name: "이지방", customer_phone: "010-3333-4444",
    brand: "[신규부스] 슈퍼싱글", booth_type: "싱글", width_mm: 2300, depth_mm: 1700,
    to_region: "초원거리 · 부산 해운대구", memo: "[지역] 초원거리\n[SIM_SPEC] {\"model\":\"ss\",\"w\":2300,\"d\":1700,\"sh\":\"far2\"}" };
  T.setQuotes([q1, q2, q3]);

  out["1_신규_할인_운송포함_3D_현금영수증"] = T.qiSmsBody(mk({}));
  out["2_신규_할인없음_운송별도_3D없음_카드"] = T.qiSmsBody(mk({
    disc: 0, pay: "카드결제", simUrl: "", spec: "슈퍼싱글 · 2,300 × 1,700 mm",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm", qty: 1, amt: 3950000 }], notes: "" }));
  out["3_신규_할인_커스텀라벨_운송현장조건_세금계산서"] = T.qiSmsBody(mk({
    pay: "세금계산서", discLabel: "겨울 프로모션", grade: "더블", wmm: "2400", dmm: "3000", disc: 500000,
    simUrl: "https://beosoundproof.com/configurator.html?w=2400&d=3000&gr=db&view=3d",
    spec: "더블 · 2,400 × 3,000 mm · 운송 포함(현장 조건)",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "더블 · 2,400 × 3,000 mm · 운송 포함(현장 조건)", qty: 1, amt: 8500000 }] }));
  out["4a_카드_수도권_운송포함"] = T.qiSmsBody(mk({ disc: 0, pay: "현금결제", simUrl: "", quoteId: "q-metro",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm", items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm", qty: 1, amt: 3850000 }], notes: "" }));
  out["4b_카드_제주_운송별도"] = T.qiSmsBody(mk({ disc: 0, pay: "세금계산서", simUrl: "", quoteId: "q-jeju",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm", items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm", qty: 1, amt: 4350000 }], notes: "" }));
  out["4c_카드_부산_운송포함"] = T.qiSmsBody(mk({ disc: 0, pay: "세금계산서", simUrl: "", quoteId: "q-far",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm", items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm", qty: 1, amt: 4350000 }], notes: "" }));
  out["4d_문서에_운송별도_명시"] = T.qiSmsBody(mk({ disc: 0, pay: "현금영수증", simUrl: "", quoteId: "q-metro",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm", items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "슈퍼싱글 · 2,300 × 1,700 mm", qty: 1, amt: 3850000 }],
    notes: "본 견적서의 유효기간은 작성일로부터 7일입니다.\n운송비는 별도입니다." }));
  out["5_금액미정_결제미정"] = T.qiSmsBody(mk({ disc: 0, pay: "", simUrl: "",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "", qty: 1, amt: "" }], spec: "슈퍼싱글 · 2,300 × 1,700 mm", notes: "" }));
  out["6_이전설치_견적서"] = T.qiSmsBody(mk({
    qtype: "이전설치", isNew: false, pay: "세금계산서", disc: 0, simUrl: "", maker: "드림디자인", grade: "더블",
    spec: "드림디자인 · 더블 · 3,000 × 4,000 mm", fromPlace: "경기 고양시 덕양구 화정동 · 3층 · 엘리베이터 없음",
    place: "서울 마포구 합정동 · 2층 · 엘리베이터 있음",
    items: [{ name: "방음부스 이전 설치", spec: "드림디자인 · 더블 · 3,000 × 4,000 mm", qty: 1, amt: 1000000 }],
    ladderFrom: true, ladderTo: false, notes: "" }));
  out["7_철거_견적서"] = T.qiSmsBody(mk({
    qtype: "철거", isNew: false, pay: "현금영수증", disc: 0, simUrl: "", spec: "슈퍼싱글 · 1,800 × 1,800 mm",
    place: "서울 송파구 잠실동 · 5층", items: [{ name: "방음부스 철거", spec: "", qty: 1, amt: 500000 }], notes: "" }));
  out["8_계약서"] = T.qiSmsBody(mk({
    kind: "계약서", pay: "현금영수증", disc: 0, deposit: 1000000, workDate: "2026-12-30", workTime: "09:00",
    spec: "슈퍼싱글 · 2,300 × 1,700 mm · 운송 포함(수도권)",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "", qty: 1, amt: 3850000 }], notes: "" }));

  const cq = { id: "q-simple", customer_name: "최간단", customer_phone: "010-9999-0000",
    brand: "[신규부스] 슈퍼싱글", booth_type: "싱글", width_mm: 2300, depth_mm: 1700,
    to_region: "수도권 · 서울 강남구 역삼동", memo: "[지역] 수도권" };
  const cd = T.customerData(cq, { total: 3950000, supply: 3590909, vat: 359091, deposit: "", balance: "", pay: "현금영수증" });
  out["9a_간단견적_신규"] = T.simpleQuoteMessage(cd);
  const cdNoPay = T.customerData(cq, { total: 3950000, supply: 3590909, vat: 359091, deposit: "", balance: "", pay: "" });
  out["9b_간단견적_결제미정"] = T.simpleQuoteMessage(cdNoPay);
  out["9c_계산기_고객전용"] = T.calcCustomerText(2300, 1700);
  out["9d_예약확정"] = T.bookingConfirmMessage(cd);

  // 10) 접수 카드 → 견적서(qiFromQuote) → 문자(qiSmsBody) 전 경로 — 승인 할인 반영 · 수도권
  const qc = { id: "q-card-1", customer_name: "김카드", customer_phone: "010-5555-6666",
    brand: "[신규부스] 슈퍼싱글", booth_type: "싱글", width_mm: 2300, depth_mm: 1700, height_mm: "",
    to_region: "수도권 · 서울 강남구 역삼동", to_floor: "", to_elevator: "", from_region: "신규설치",
    desired_date: "", date_flexible: true, photos: [], created_at: "2026-12-24T03:00:00Z",
    memo: "[등급] 슈퍼싱글\n[규격] 2,300 × 1,700\n[지역] 수도권\n[결제·증빙] 현금영수증\n[승인] 2026.12.24 10:00 · 정가 3,950,000 / 대표 특별 할인 −100,000 / 확정 3,850,000 · 계좌입금(수수료 없음)\n[SIM_SPEC] {\"model\":\"ss\",\"w\":2300,\"d\":1700,\"sh\":\"metro\"}" };
  T.setQuotes([q1, q2, q3, qc]);
  T.setPipe(qc.id, { total: 3850000, supply: "", amtBase: "total", deposit: 1000000, pay: "현금영수증",
    appr: { at: "2026-12-24T01:00:00Z", list: 3950000, base: 0, optP: 0, ship: 0, grade: "슈퍼싱글",
            mode: "final", val: 3850000, disc: 100000, final: 3850000, stay: false, stayFee: 0,
            pm: "acct", link: "", label: "대표 특별 할인" } });
  T.qiOpen("q-card-1");
  out["10_접수카드_견적서_문자"] = T.qiSmsBody();
  return out;
}
"""


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def rpc(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
        return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                             body=json.dumps({"ok": True, "quotes": [], "base": {}, "listings": [], "inquiries": []}))

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            fails.append(label)
            print("  FAIL  " + label + ((" — " + str(extra)) if extra else ""))

    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/rest/v1/rpc/**", rpc)
        pg.goto(base + "/admin.html")
        pg.wait_for_timeout(800)
        res = pg.evaluate(CASES_JS)
        br.close()
    srv.shutdown()

    for k, v in res.items():
        print("\n" + "=" * 6, k, "=" * 6)
        print(v)

    allv = list(res.values())
    r = res["1_신규_할인_운송포함_3D_현금영수증"]
    check(r.startswith("[방음부스 신규 맞춤 견적서]\n· 사양: 2,300 × 1,700 mm (슈퍼싱글)\n· 정상가: 395만 원\n· 대표 할인: −10만 원\n· 최종가: 385만 원 (부가세 포함 · 운송비 포함)\n· 결제: 현금영수증 발행"),
          "1 대표 사례 — 9.7점 문구 + 운송비 포함 분기", r[:120])
    check(NEW_LINE in r and CLOSE_LINE in r, "1 새 안내·마무리 문구")
    check("3D 미리보기 (2,300 × 1,700 기준)\nhttps://beosoundproof.com/configurator.html?w=2300&d=1700&gr=ss&pj=in600&view=3d" in r, "1 3D 링크 + 치수 기준")
    r2 = res["2_신규_할인없음_운송별도_3D없음_카드"]
    check("· 금액: 395만 원 (부가세 포함 · 운송/현장 여건 별도)" in r2 and "3D" not in r2 and "정상가" not in r2,
          "2 할인 없음·운송 별도·3D 없음 분기", r2)
    r3 = res["3_신규_할인_커스텀라벨_운송현장조건_세금계산서"]
    check("· 겨울 프로모션: −50만 원" in r3 and "운송비 포함" in r3 and "2,400 × 3,000 기준" in r3, "3 커스텀 할인 라벨·현장 조건")
    check("운송비 포함" in res["4a_카드_수도권_운송포함"], "4a 카드 수도권 → 운송비 포함")
    check("운송/현장 여건 별도" in res["4b_카드_제주_운송별도"], "4b 카드 제주 → 운송 별도")
    check("운송비 포함" in res["4c_카드_부산_운송포함"], "4c 카드 부산(지방 5구간) → 운송비 포함")
    check("운송/현장 여건 별도" in res["4d_문서에_운송별도_명시"], "4d 문서에 운송 별도 명시 → 별도 우선")
    check("· 금액: 확인 후 안내드리겠습니다." in res["5_금액미정_결제미정"], "5 금액 미정 문구")
    check(res["6_이전설치_견적서"].startswith("[방음부스 이전 설치 견적서]") and "안내드린 내용 외" in res["6_이전설치_견적서"], "6 이전설치 견적서")
    check(res["7_철거_견적서"].startswith("[방음부스 철거 견적서]") and "안내드린 내용 외" in res["7_철거_견적서"], "7 철거 견적서")
    check(res["8_계약서"].startswith("[방음부스 신규제작 계약 안내]"), "8 계약서는 기존 계약 안내 그대로")
    check(NEW_LINE in res["9a_간단견적_신규"] and CLOSE_LINE in res["9a_간단견적_신규"], "9a 간단 견적 공통 문구 통일")
    check(NEW_LINE in res["9c_계산기_고객전용"] and CLOSE_LINE in res["9c_계산기_고객전용"], "9c 계산기 고객전용 공통 문구 통일")
    check("정상가: 395만 원" in res["10_접수카드_견적서_문자"] and "운송비 포함" in res["10_접수카드_견적서_문자"],
          "10 접수 카드 → 견적서 → 문자 전 경로", res["10_접수카드_견적서_문자"])
    check(not any(w in v for v in allv for w in RISKY), "약속성 문구(추가비용 없음!·원하시는 날짜·별도 추가 작업) 0건",
          [w for v in allv for w in RISKY if w in v])
    check(not any(w.lower() in v.lower() for v in allv for w in BANNED), "금지어 10종 0건",
          [w for v in allv for w in BANNED if w.lower() in v.lower()])
    check(not any("undefined" in v or "NaN" in v for v in allv), "undefined/NaN 0건")
    check(not errs, "pageerror 0건", errs)

    print("\n== 결과: PASS %d · FAIL %d ==" % (ok, len(fails)))
    if fails:
        print("실패:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
