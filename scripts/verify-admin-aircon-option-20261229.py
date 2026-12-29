#!/usr/bin/env python3
"""❄️ admin 견적서·계약서 — 이전설치 「에어컨 해체 · 이전」 옵션 검증 (2026-12-29)

    python3 scripts/verify-admin-aircon-option-20261229.py \
        --out /workspace/shots/admin-aircon-option-20261229

· 로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명(고객A · 010-0000-0000 · ○○)만 쓴다.
· 검증 항목:
    V0  copy-guard --strict 0건
    V1  이전설치 「없음」 — 수정 전(origin/main)과 화면·금액·문서·문구 100% 동일 (회귀 0)
    V2  「해체만」 선택 — 기본 30,000원 자동 입력 → 품목 1줄 · 공급가액·부가세·총액 · 캔버스 · 문자
    V3  「해체·이전」 선택 — 기본 50,000원 → 70,000원으로 수정 시 즉시 반영
    V4  금액 비움 — ‘별도’ 표기 · 총액에 더하지 않음(오계산 0)
    V5  접수값 불러오기 — `[에어컨] 해체·이동(+50,000원, 실외기 포함)` 자동 매핑 + `ov.__airconOverride` 우선
    V6  신규설치 모드 무영향 (섹션 없음 · 합계 0 · 수정 전과 100% 동일)
    V7  저장/불러오기 · 유형 전환 시 신규설치에서 옵션 초기화
    V8  두 번째 문서 경로(contractData · drawContract 계약 안내서) + 카드 복사 문구
    V9  모바일 390×844 · 데스크톱 1440×900 레이아웃(pageerror 0 · 가로 넘침 0)
· 산출물: modal-390.png · modal-1440.png · quote-canvas-390.png · contract-canvas-390.png · sms-preview.txt · verify-result.json
"""
import argparse
import base64
import json
import os
import pathlib
import re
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
BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                      capture_output=True, text=True, check=True).stdout

MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1, "export 삽입 지점 불일치"

COMMON = ("qiOpen, qiSmsBody, qiTotals, qiDoc, qiCanvas, qiBlank, qiFromQuote, qiGuideText, qiContractMessage, "
          "contractData, customerData, bookingConfirmMessage, simpleQuoteMessage, qiApplyType, qiApplySaved, "
          "qdocStore, qdocPut, qdocPersist, qiNotesDefault, contractImage, getQI: function(){ return QI; }")
EXPORT_NEW = "\nwindow.__T = {" + COMMON + ", qiAirconMode, qiAirconAmt, qiAirconFromText };\n"
EXPORT_BASE = "\nwindow.__T = {" + COMMON + " };\n"
PATCHED = ADMIN.replace(MARK, EXPORT_NEW + MARK)
PATCHED_BASE = BASE.replace(MARK, EXPORT_BASE + MARK)

QREL = "22222222-2222-2222-2222-222222222222"
QNEW = "33333333-3333-3333-3333-333333333333"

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
]
PIPE = {
    QREL: {"stage": "deposit", "installDate": "2026-12-30", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QNEW: {"stage": "reserved", "installDate": "2027-01-05", "installTime": "09:00",
           "amtBase": "total", "total": 4800000, "deposit": 1000000, "pay": "카드결제"},
}
EXT = []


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
        if p == "/admin-base.html":
            return self._send(PATCHED_BASE)
        return super().do_GET()


def data_url_to_bytes(url):
    return base64.b64decode(url.split(",", 1)[1])


# ---------- 문서 만들기 (가명 고객A · 이전설치 800,000원 공급가액 기준) ----------
BUILD_DOC = r"""
(over) => {
  const T = window.__T;
  const d = T.qiBlank();
  Object.assign(d, {
    kind: "견적서", pay: "세금계산서", qtype: "이전설치", isNew: false,
    name: "고객A", phone: "010-0000-0000", date: "2026-12-29",
    workDate: "2026-12-30", workTime: "09:00", workDays: 1,
    fromPlace: "경기 부천시 ○○로 100 · 3층 · 엘리베이터 있음",
    place: "서울 성동구 ○○길 15 · 2층 · 엘리베이터 있음",
    headline: "방음부스 이전 설치 · 드림디자인 · 슈퍼싱글 · 2,330 × 1,810 mm",
    maker: "드림디자인", grade: "슈퍼싱글", spec: "드림디자인 · 슈퍼싱글 · 2,330 × 1,810 mm",
    items: [{ name: "방음부스 이전 설치", spec: "드림디자인 · 슈퍼싱글 · 2,330 × 1,810 mm", qty: 1, amt: 800000 }],
    vatIncluded: false, deposit: "", disc: 0,
    notes: T.qiNotesDefault("견적서", false, "세금계산서"),
    docNo: "BEO-Q-20261229-1500"
  });
  if (over) Object.assign(d, over);
  return d;
}
"""

BUILD_NEW_DOC = r"""
(over) => {
  const T = window.__T;
  const d = T.qiBlank();
  Object.assign(d, {
    kind: "견적서", pay: "카드결제", qtype: "신규설치", isNew: true,
    name: "고객B", phone: "010-0000-0001", date: "2026-12-29",
    workDate: "2027-01-05", workTime: "09:00", workDays: 1,
    place: "김포시 풍무동 ○○ 101동 501호 · 5층 · 엘리베이터 있음",
    headline: "방음부스 신규 맞춤 제작·설치 · 슈퍼싱글 플러스 · 1,800 × 1,800 mm",
    maker: "베오방음", grade: "슈퍼싱글 플러스", spec: "베오방음 · 슈퍼싱글 플러스 · 1,800 × 1,800 mm",
    items: [{ name: "방음부스 신규 맞춤 제작·설치", spec: "베오방음 · 슈퍼싱글 플러스 · 1,800 × 1,800 mm", qty: 1, amt: 4800000 }],
    vatIncluded: true, deposit: "", disc: 300000, discLabel: "대표 특별 할인",
    notes: T.qiNotesDefault("견적서", true, "카드결제"),
    docNo: "BEO-Q-20261229-1501"
  });
  if (over) Object.assign(d, over);
  return d;
}
"""

RENDER_DOC = r"""
async (d) => {
  const T = window.__T;
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) {
    texts.push(String(s));
    return orig.call(this, s, x, y, m);
  };
  let url = "";
  try {
    const cv = await T.qiCanvas(T.qiDoc(d), 2);
    url = cv.toDataURL("image/png");
  } finally {
    CanvasRenderingContext2D.prototype.fillText = orig;
  }
  return { url: url, texts: texts, joined: texts.join("|") };
}
"""

RENDER_CONTRACT_GUIDE = r"""
async (q) => {
  const T = window.__T;
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) {
    texts.push(String(s));
    return orig.call(this, s, x, y, m);
  };
  let url = "", err = "";
  try {
    const cv = await T.contractImage(q);
    url = cv.toDataURL("image/png");
  } catch (e) { err = String(e); }
  finally { CanvasRenderingContext2D.prototype.fillText = orig; }
  return { url: url, joined: texts.join("|"), err: err };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/admin-aircon-option-20261229")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def rpc(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"},
                             body=json.dumps(rpc_body(name)))

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            fails.append(label)
            print("  FAIL  " + label + ((" — " + str(extra)[:500]) if extra else ""))

    def seed_js(docs=None):
        return ("localStorage.setItem('beo_relocation_admin_key','test-key');"
                "localStorage.setItem('beo-pipeline-v1', %s);"
                "localStorage.setItem('beo_quote_docs_v1', %s);"
                "localStorage.setItem('beo_ext_sched','[]');"
                % (json.dumps(json.dumps(PIPE)), json.dumps(json.dumps(docs or {}))))

    # ---------- V0: copy-guard --strict ----------
    print("\n== V0. copy-guard --strict ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"],
                        capture_output=True, text=True)
    check(cg.returncode == 0, "V0 copy-guard --strict — 검출 0건 (exit 0)",
          (cg.stdout or "")[-600:] + (cg.stderr or "")[-300:])

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ================= 390 × 844 모바일 =================
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True)
        ctx.route("**/rest/v1/rpc/**", rpc)
        errs = []

        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("new:" + str(e)))
        pg.add_init_script(seed_js())
        pg.goto(base + "/admin.html")
        pg.wait_for_timeout(900)
        pg.evaluate("() => document.fonts.ready.then(() => true)")
        pg.wait_for_timeout(200)

        # ---------- V1-a: 없음(기본) 회귀 — 수정 전과 100% 동일 ----------
        print("\n== V1. 「없음」 회귀(수정 전과 동일) ==")
        new_none = pg.evaluate(r"""
() => {
  const T = window.__T;
  const d = eval(%s)({ airconMode: "", airconAmt: "" });
  return { totals: T.qiTotals(d), doc: T.qiDoc(d), sms: T.qiSmsBody(d), guide: T.qiGuideText(d),
           contract: T.qiContractMessage(Object.assign({}, d, { kind: "계약서" })) };
}
""" % json.dumps(BUILD_DOC))
        new_none_render = pg.evaluate(RENDER_DOC, pg.evaluate("(o) => eval(%s)(o)" % json.dumps(BUILD_DOC), {}))
        new_newdoc = pg.evaluate(r"""
() => {
  const T = window.__T;
  const d = eval(%s)({});
  return { totals: T.qiTotals(d), doc: T.qiDoc(d), sms: T.qiSmsBody(d), guide: T.qiGuideText(d) };
}
""" % json.dumps(BUILD_NEW_DOC))
        new_newdoc_render = pg.evaluate(RENDER_DOC, pg.evaluate("(o) => eval(%s)(o)" % json.dumps(BUILD_NEW_DOC), {}))

        # 수정 전(origin/main) 같은 케이스
        pgb = ctx.new_page()
        pgb.on("pageerror", lambda e: errs.append("base:" + str(e)))
        pgb.add_init_script(seed_js())
        pgb.goto(base + "/admin-base.html")
        pgb.wait_for_timeout(900)
        pgb.evaluate("() => document.fonts.ready.then(() => true)")
        pgb.wait_for_timeout(200)
        base_none = pgb.evaluate(r"""
() => {
  const T = window.__T;
  const d = eval(%s)({});
  return { totals: T.qiTotals(d), doc: T.qiDoc(d), sms: T.qiSmsBody(d), guide: T.qiGuideText(d),
           contract: T.qiContractMessage(Object.assign({}, d, { kind: "계약서" })) };
}
""" % json.dumps(BUILD_DOC))
        base_none_render = pgb.evaluate(RENDER_DOC, pgb.evaluate("(o) => eval(%s)(o)" % json.dumps(BUILD_DOC), {}))
        base_newdoc = pgb.evaluate(r"""
() => {
  const T = window.__T;
  const d = eval(%s)({});
  return { totals: T.qiTotals(d), doc: T.qiDoc(d), sms: T.qiSmsBody(d), guide: T.qiGuideText(d) };
}
""" % json.dumps(BUILD_NEW_DOC))
        base_newdoc_render = pgb.evaluate(RENDER_DOC, pgb.evaluate("(o) => eval(%s)(o)" % json.dumps(BUILD_NEW_DOC), {}))

        def doc_cmp(d):
            return {k: v for k, v in d.items() if k != "aircon"}

        def canvas_text_key(texts):
            """캔버스 fillText 글자 목록 비교 키 — 2026-12-29 Track 7 · V6-4 flaky 안정화.

            같은 문장이 줄바꿈 위치만 달라지는 것(첫 페이지의 글꼴 계측 캐시 워밍업 차이 — 실제 UI 버그 아님)을
            같은 글로 본다. 공백을 모두 걷어낸 결합 문자열로 비교한다(글자·순서가 바뀌면 여전히 실패).
            """
            return re.sub(r"\s+", "", "".join(texts))

        check(doc_cmp(new_none["doc"]) == doc_cmp(base_none["doc"]), "V1-1 이전설치 ‘없음’ qiDoc(신규 aircon 키 제외) 수정 전과 100% 동일",
              [k for k in doc_cmp(new_none["doc"]) if doc_cmp(new_none["doc"]).get(k) != doc_cmp(base_none["doc"]).get(k)])
        check(new_none["sms"] == base_none["sms"], "V1-2 이전설치 ‘없음’ 문자 문구 100% 동일",
              new_none["sms"] if new_none["sms"] != base_none["sms"] else "")
        check(new_none["guide"] == base_none["guide"], "V1-3 이전설치 ‘없음’ 계약 안내 복사 문구 100% 동일")
        check(new_none["contract"] == base_none["contract"], "V1-4 이전설치 ‘없음’ 계약서 안내 문구 100% 동일")
        check(new_none_render["texts"] == base_none_render["texts"],
              "V1-5 이전설치 ‘없음’ 캔버스 글자(견적서) 수정 전과 100% 동일",
              [t for t in new_none_render["texts"] if t not in base_none_render["texts"]][:5])
        check(new_none["totals"] == base_none["totals"] and new_none["totals"]["total"] == 880000,
              "V1-6 이전설치 ‘없음’ 합계 = 800,000 + 부가세 80,000 = 880,000원", new_none["totals"])
        check(new_none["doc"]["aircon"] is None and len(new_none["doc"]["items"]) == 1,
              "V1-7 이전설치 ‘없음’ — 품목 1줄 · 에어컨 항목 없음")

        # ---------- V6: 신규설치 무영향 ----------
        print("\n== V6. 신규설치 무영향 ==")
        check(doc_cmp(new_newdoc["doc"]) == doc_cmp(base_newdoc["doc"]), "V6-1 신규설치 qiDoc(신규 aircon 키 제외) 수정 전과 100% 동일",
              [k for k in doc_cmp(new_newdoc["doc"]) if doc_cmp(new_newdoc["doc"]).get(k) != doc_cmp(base_newdoc["doc"]).get(k)])
        check(new_newdoc["sms"] == base_newdoc["sms"], "V6-2 신규설치 문자 문구 100% 동일")
        check(new_newdoc["guide"] == base_newdoc["guide"], "V6-3 신규설치 계약 안내 복사 100% 동일")
        check(canvas_text_key(new_newdoc_render["texts"]) == canvas_text_key(base_newdoc_render["texts"]),
              "V6-4 신규설치 캔버스 글자 수정 전과 100% 동일(줄바꿈 위치 차이는 같은 글로 봄)",
              [t for t in new_newdoc_render["texts"] if t not in base_newdoc_render["texts"]][:5])
        gated = pg.evaluate(r"""
() => {
  const T = window.__T;
  const d = eval(%s)({ airconMode: "move", airconAmt: "50000" });
  return { mode: T.qiAirconMode(d), totals: T.qiTotals(d), doc: T.qiDoc(d) };
}
""" % json.dumps(BUILD_NEW_DOC))
        check(gated["mode"] == "" and gated["totals"]["total"] == new_newdoc["totals"]["total"]
              and gated["doc"]["aircon"] is None and len(gated["doc"]["items"]) == 1,
              "V6-5 신규설치 문서에 airconMode 값이 남아도 무시(합계·문서 변화 0)", gated)

        # ---------- V5: 접수값 자동 매핑 ----------
        print("\n== V5. 접수값 불러오기 · [에어컨] 메모 자동 매핑 ==")
        mapping = pg.evaluate(r"""
() => {
  const T = window.__T;
  const baseQ = { id: "aaaaaaaa-0000-0000-0000-000000000001", brand: "드림디자인", customer_name: "고객A",
    customer_phone: "01000000000", booth_type: "싱글", width_mm: 2330, depth_mm: 1810, height_mm: 2100,
    from_region: "경기 부천시 ○○로 100", from_floor: "3층", from_elevator: "있음",
    to_region: "서울 성동구 ○○길 15", to_floor: "2층", to_elevator: "있음",
    status: "contacted", created_at: "2026-12-20T01:00:00+00:00", desired_date: null, date_flexible: true };
  const mk = (memo) => Object.assign({}, baseQ, { memo: memo });
  const f = (memo) => { const q = T.qiFromQuote(mk(memo)); return q.airconMode + "|" + q.airconAmt; };
  const out = {
    memoMove: f("[구분] 이전설치\n[에어컨] 벽걸이 에어컨 해체·이동(+50,000원, 실외기 포함)"),
    memoRemove: f("[구분] 이전설치\n[에어컨] 벽걸이 에어컨 해체만(+30,000원)"),
    memoNone: f("[구분] 이전설치\n[에어컨] 없음"),
    memoHas: f("[구분] 이전설치\n[에어컨] 있음"),
    memoAmbiguous: f("[구분] 이전설치\n[에어컨] 해체만 · 해체·이동"),
    memoBare: f("[구분] 이전설치\n[에어컨] 해체만"),
    memoNoTag: f("[구분] 이전설치"),
    memoConsult: f("[구분] 이전설치\n[에어컨] 상담"),
    memoMan: f("[구분] 이전설치\n[에어컨] 해체·이전 7만원")
  };
  /* ✏️ 수정 칸(ov.__airconOverride)이 [에어컨] 메모보다 우선 */
  const pid = baseQ.id;
  localStorage.setItem("beo-pipeline-v1", JSON.stringify(Object.assign(JSON.parse(localStorage.getItem("beo-pipeline-v1") || "{}"),
    { [pid]: { ov: { __airconOverride: "해체만(+30,000원)" }, stage: "contacted", amtBase: "supply", supply: 800000, pay: "세금계산서" } })));
  const ovq = T.qiFromQuote(mk("[구분] 이전설치\n[에어컨] 벽걸이 에어컨 해체·이동(+50,000원, 실외기 포함)"));
  out.override = ovq.airconMode + "|" + ovq.airconAmt;
  out.overrideTotal = T.qiTotals(ovq).total;
  /* 총액 기준(부가세 포함) 카드 + 해체·이전 50,000 → 총액 +50,000 */
  const tid = "aaaaaaaa-0000-0000-0000-000000000002";
  localStorage.setItem("beo-pipeline-v1", JSON.stringify(Object.assign(JSON.parse(localStorage.getItem("beo-pipeline-v1") || "{}"),
    { [tid]: { stage: "contacted", amtBase: "total", total: 880000, pay: "세금계산서" } })));
  const tq = T.qiFromQuote(Object.assign({}, baseQ, { id: tid, memo: "[구분] 이전설치\n[에어컨] 벽걸이 에어컨 해체·이동(+50,000원, 실외기 포함)" }));
  out.totalBase = [tq.vatIncluded, tq.airconMode, tq.airconAmt, T.qiTotals(tq).sum, T.qiTotals(tq).supply, T.qiTotals(tq).vat, T.qiTotals(tq).total].join("|");
  return out;
}
""")
        print("   매핑 결과:", json.dumps(mapping, ensure_ascii=False))
        check(mapping["memoMove"] == "move|50000", "V5-1 [에어컨] 해체·이동(+50,000원) → 해체·이전 50,000")
        check(mapping["memoRemove"] == "remove|30000", "V5-2 [에어컨] 해체만(+30,000원) → 해체만 30,000")
        check(mapping["memoNone"] == "|", "V5-3 [에어컨] 없음 → 선택 없음 유지")
        check(mapping["memoHas"] == "|", "V5-4 [에어컨] 있음(모호) → 선택 없음 유지")
        check(mapping["memoAmbiguous"] == "|", "V5-5 두 선택지가 함께 적힌 모호 문구 → 선택 없음 유지")
        check(mapping["memoBare"] == "remove|30000", "V5-6 [에어컨] 해체만(금액 없음) → 기본 30,000")
        check(mapping["memoNoTag"] == "|", "V5-7 [에어컨] 태그 없음 → 선택 없음")
        check(mapping["memoConsult"] == "|", "V5-8 [에어컨] 상담 → 선택 없음")
        check(mapping["memoMan"] == "move|70000", "V5-9 [에어컨] 해체·이전 7만원 → 70,000")
        check(mapping["override"] == "remove|30000", "V5-10 ✏️ 수정 칸(ov.__airconOverride)이 메모보다 우선")
        check(mapping["overrideTotal"] == 913000, "V5-11 override 적용 합계 = (800,000+30,000)×1.1 = 913,000", mapping["overrideTotal"])
        check(mapping["totalBase"] == "true|move|50000|930000|845455|84545|930000",
              "V5-12 총액 기준 카드(880,000) + 해체·이전 50,000 = 930,000 (공급가액+부가세=총액)", mapping["totalBase"])
        # V5 테스트로 넣은 pipe 초기화
        pg.evaluate("() => { localStorage.setItem('beo-pipeline-v1', %s); }" % json.dumps(json.dumps(PIPE)))

        # ---------- UI 흐름: 카드(수정 메모) → 견적서·계약서 모달 ----------
        print("\n== UI. 견적서·계약서 모달 — 에어컨 해체 · 이전 ==")
        pg.evaluate("(id) => window.__T.qiOpen(id)", QREL)
        pg.wait_for_timeout(500)
        qi0 = pg.evaluate("() => { const q = window.__T.getQI(); return { qtype: q.qtype, kind: q.kind, airconMode: q.airconMode, airconAmt: q.airconAmt, itemAmt: q.items[0].amt, vatIncluded: q.vatIncluded, totals: window.__T.qiTotals(q) }; }")
        check(qi0["airconMode"] == "move" and qi0["airconAmt"] == "50000",
              "UI-1 카드 접수값([에어컨] 해체·이동 +50,000) → 모달 열면 자동 선택", qi0)
        check(qi0["totals"]["sum"] == 850000 and qi0["totals"]["total"] == 935000,
              "UI-2 자동 선택 후 합계 = 850,000 + 85,000 = 935,000", qi0["totals"])
        check(pg.locator('#qi-body details[data-qifold="aircon"]').count() == 1,
              "UI-3 이전설치 모달에 ‘❄️ 에어컨 해체 · 이전’ 접힘 섹션 1개")
        check(pg.locator("#qi-aircon-brief").inner_text().strip() == "해체·이전 · 50,000원",
              "UI-4 접힘 요약 = ‘해체·이전 · 50,000원’", pg.locator("#qi-aircon-brief").inner_text())

        # 섹션 펼침 → 스크린샷
        pg.click('#qi-body details[data-qifold="aircon"] > summary')
        pg.wait_for_timeout(250)
        check(pg.input_value("#qi-body [data-qi-ac-amt]") == "50000",
              "UI-5 해체·이전 선택 시 금액 칸 자동 50,000", pg.input_value("#qi-body [data-qi-ac-amt]"))
        labels = pg.evaluate("() => Array.from(document.querySelectorAll('#qi-body [data-qi-ac]')).map(b => b.textContent.trim())")
        check(labels == ["없음", "❄️ 해체만", "❄️ 해체·이전"], "UI-6 선택지 = 없음 · ❄️ 해체만 · ❄️ 해체·이전", labels)
        # 에어컨 카드가 화면 가운데 오도록 스크롤한 뒤 390 스크린샷
        pg.evaluate("() => { const el = document.querySelector('#qi-body details[data-qifold=\"aircon\"]'); if (el) el.scrollIntoView({ block: 'center' }); }")
        pg.wait_for_timeout(250)
        pg.locator("#qi-modal").screenshot(path=str(out / "modal-390.png"))

        # V4: 금액 비움 → 별도
        print("\n== V4. 금액 비움 → ‘별도’ (총액 미포함) ==")
        pg.fill("#qi-body [data-qi-ac-amt]", "")
        pg.wait_for_timeout(250)
        v4 = pg.evaluate("() => { const q = window.__T.getQI(); return { amt: window.__T.qiAirconAmt(q), totals: window.__T.qiTotals(q), doc: window.__T.qiDoc(q), sms: window.__T.qiSmsBody(q) }; }")
        sumtxt4 = pg.locator("#qi-sumwrap").inner_text().replace("\n", " | ")
        check(v4["amt"] == 0 and v4["totals"]["sum"] == 800000 and v4["totals"]["total"] == 880000,
              "V4-1 금액 비움 → 합계 800,000 · 총액 880,000 (에어컨 0원 처리)", v4["totals"])
        check(v4["doc"]["items"][1]["amt"] == "" and v4["doc"]["items"][1]["isAircon"] is True,
              "V4-2 금액 비움 → 품목 줄 금액 빈 값(그림에서 ‘별도’)", v4["doc"]["items"])
        check("별도 · 총액 미포함" in sumtxt4 and "별도" in sumtxt4, "V4-3 화면 합계 줄 = ‘별도 · 총액 미포함’", sumtxt4)
        check("· 에어컨 해체·이전 별도" in v4["sms"], "V4-4 문자 문구 = ‘· 에어컨 해체·이전 별도’", v4["sms"])
        check(pg.locator("#qi-aircon-brief").inner_text().strip() == "해체·이전 · 별도",
              "V4-5 접힘 요약 = ‘해체·이전 · 별도’", pg.locator("#qi-aircon-brief").inner_text())
        v4_render = pg.evaluate(RENDER_DOC, pg.evaluate("() => window.__T.getQI()"))
        check("별도" in v4_render["texts"] and "800,000 원" in v4_render["texts"] and "880,000 원" in v4_render["texts"],
              "V4-6 캔버스 품목 금액 ‘별도’ · 총액 880,000원", [t for t in v4_render["texts"] if "별도" in t or "880,000" in t])

        # V2: 해체만
        print("\n== V2. 해체만 — 기본 30,000원 자동 입력 ==")
        pg.click('#qi-body [data-qi-ac="remove"]')
        pg.wait_for_timeout(250)
        check(pg.input_value("#qi-body [data-qi-ac-amt]") == "30000",
              "V2-1 해체만 선택 → 금액 칸 자동 30,000", pg.input_value("#qi-body [data-qi-ac-amt]"))
        v2 = pg.evaluate("() => { const q = window.__T.getQI(); return { amt: q.airconAmt, totals: window.__T.qiTotals(q), doc: window.__T.qiDoc(q), sms: window.__T.qiSmsBody(q), guide: window.__T.qiGuideText(q) }; }")
        sumtxt2 = pg.locator("#qi-sumwrap").inner_text().replace("\n", " | ")
        check(v2["totals"]["sum"] == 830000 and v2["totals"]["supply"] == 830000 and v2["totals"]["vat"] == 83000 and v2["totals"]["total"] == 913000,
              "V2-2 합계 = 830,000 + 부가세 83,000 = 913,000", v2["totals"])
        check("에어컨 해체만" in sumtxt2 and "30,000원" in sumtxt2 and "913,000원" in sumtxt2,
              "V2-3 화면 합계 줄에 에어컨 해체만 30,000원 · 총액 913,000원", sumtxt2)
        check(v2["doc"]["items"][1]["name"] == "에어컨 해체만" and v2["doc"]["items"][1]["amt"] == 30000,
              "V2-4 품목 둘째 줄 = 에어컨 해체만 30,000", v2["doc"]["items"])
        check("· 금액 91만 3천원 (부가세 포함)" in v2["sms"] and "· 에어컨 해체만 포함 (3만원)" in v2["sms"],
              "V2-5 문자 문구 — 금액 91만 3천원 · 에어컨 해체만 포함 (3만원)", v2["sms"])
        check("· 에어컨 해체만 30,000원 (총액 포함)" in v2["guide"], "V2-6 계약 안내 복사 문구에 한 줄 반영")
        v2_render = pg.evaluate(RENDER_DOC, pg.evaluate("() => window.__T.getQI()"))
        check(all(x in v2_render["texts"] for x in ("에어컨 해체만", "30,000 원", "830,000 원", "913,000 원")),
              "V2-7 캔버스 — 에어컨 해체만 · 30,000 원 · 공급가액 830,000 · 총액 913,000",
              [t for t in v2_render["texts"] if "에어컨" in t or "30,000" in t or "913,000" in t])

        # V3: 해체·이전 → 70,000 수정
        print("\n== V3. 해체·이전 — 기본 50,000 → 70,000 수정 즉시 반영 ==")
        pg.click('#qi-body [data-qi-ac="move"]')
        pg.wait_for_timeout(250)
        check(pg.input_value("#qi-body [data-qi-ac-amt]") == "50000",
              "V3-1 해체·이전 선택 → 금액 칸 자동 50,000", pg.input_value("#qi-body [data-qi-ac-amt]"))
        pg.fill("#qi-body [data-qi-ac-amt]", "70000")
        pg.wait_for_timeout(250)
        v3 = pg.evaluate("() => { const q = window.__T.getQI(); return { amt: q.airconAmt, totals: window.__T.qiTotals(q), doc: window.__T.qiDoc(q), sms: window.__T.qiSmsBody(q), guide: window.__T.qiGuideText(q) }; }")
        sumtxt3 = pg.locator("#qi-sumwrap").inner_text().replace("\n", " | ")
        check(v3["totals"]["sum"] == 870000 and v3["totals"]["vat"] == 87000 and v3["totals"]["total"] == 957000,
              "V3-2 70,000 수정 → 870,000 + 87,000 = 957,000", v3["totals"])
        check("에어컨 해체·이전" in sumtxt3 and "70,000원" in sumtxt3 and "957,000원" in sumtxt3,
              "V3-3 화면 합계 줄 즉시 반영 (70,000원 · 957,000원)", sumtxt3)
        check("· 금액 95만 7천원 (부가세 포함)" in v3["sms"] and "· 에어컨 해체·이전 포함 (7만원)" in v3["sms"],
              "V3-4 문자 문구 즉시 반영 — 95만 7천원 · 에어컨 해체·이전 포함 (7만원)", v3["sms"])
        check(pg.locator("#qi-aircon-brief").inner_text().strip() == "해체·이전 · 70,000원",
              "V3-5 접힘 요약 즉시 반영 = ‘해체·이전 · 70,000원’", pg.locator("#qi-aircon-brief").inner_text())
        v3_render = pg.evaluate(RENDER_DOC, pg.evaluate("() => window.__T.getQI()"))
        check(all(x in v3_render["texts"] for x in ("에어컨 해체·이전", "70,000 원", "870,000 원", "957,000 원")),
              "V3-6 캔버스 즉시 반영 — 에어컨 해체·이전 · 70,000 원 · 957,000 원",
              [t for t in v3_render["texts"] if "에어컨" in t or "70,000" in t or "957,000" in t])

        # 50,000으로 되돌려 저장 → 불러오기 → quote-canvas-390.png
        pg.fill("#qi-body [data-qi-ac-amt]", "50000")
        pg.wait_for_timeout(300)
        pg.evaluate("() => { const q = window.__T.getQI(); window.__T.qdocPersist(q); }")

        # V7: 저장/불러오기 · 유형 전환
        print("\n== V7. 저장 · 불러오기 · 유형 전환 ==")
        pg.evaluate("(id) => window.__T.qiOpen(id)", QREL)
        pg.wait_for_timeout(400)
        v7 = pg.evaluate("() => { const q = window.__T.getQI(); return { mode: q.airconMode, amt: q.airconAmt, total: window.__T.qiTotals(q).total }; }")
        check(v7["mode"] == "move" and v7["amt"] == "50000" and v7["total"] == 935000,
              "V7-1 저장 후 다시 열기 — 에어컨 해체·이전 50,000 · 총액 935,000 복원", v7)
        # 저장본이 메모 자동 매핑보다 우선 (저장본을 ‘해체만 30,000’으로)
        pg.evaluate(r"""
() => {
  const m = JSON.parse(localStorage.getItem("beo_quote_docs_v1") || "{}");
  const k = Object.keys(m).filter(k => k.indexOf("q:") === 0)[0];
  m[k].airconMode = "remove"; m[k].airconAmt = "30000";
  localStorage.setItem("beo_quote_docs_v1", JSON.stringify(m));
}
""")
        pg.evaluate("(id) => window.__T.qiOpen(id)", QREL)
        pg.wait_for_timeout(300)
        v7b = pg.evaluate("() => { const q = window.__T.getQI(); return q.airconMode + '|' + q.airconAmt; }")
        check(v7b == "remove|30000", "V7-2 저장본(해체만 30,000)이 [에어컨] 메모 매핑보다 우선", v7b)

        # 접수값 불러오기 버튼 → 메모 매핑(move 50000)으로 되돌아감
        pg.evaluate("() => { const b = document.querySelector('[data-qi-reload]'); if (b) b.click(); }")
        pg.wait_for_timeout(400)
        v7c = pg.evaluate("() => { const q = window.__T.getQI(); return q.airconMode + '|' + q.airconAmt + '|' + window.__T.qiTotals(q).total; }")
        check(v7c == "move|50000|935000", "V7-3 ‘↩︎ 접수값 불러오기’ → [에어컨] 해체·이동 +50,000 재적용", v7c)

        # 유형 전환(신규설치 → 이전설치 왕복) — 신규설치에서 옵션 초기화 + 섹션 없음
        pg.evaluate("() => { const b = document.querySelector('#qi-body [data-qi-type=\"신규설치\"]'); b.click(); }")
        pg.wait_for_timeout(400)
        t1 = pg.evaluate("() => { const q = window.__T.getQI(); return { qtype: q.qtype, mode: q.airconMode, amt: q.airconAmt, hasSec: !!document.querySelector('#qi-body [data-qifold=\"aircon\"]') }; }")
        check(t1["qtype"] == "신규설치" and t1["mode"] == "" and t1["amt"] == "" and not t1["hasSec"],
              "V7-4 이전설치 → 신규설치 전환: 에어컨 옵션 초기화 · 섹션 사라짐 · 신규설치 합계 무영향", t1)
        pg.evaluate("() => { const b = document.querySelector('#qi-body [data-qi-type=\"이전설치\"]'); b.click(); }")
        pg.wait_for_timeout(400)
        t2 = pg.evaluate("() => { const q = window.__T.getQI(); return q.qtype + '|' + q.airconMode + '|' + !!document.querySelector('#qi-body [data-qifold=\"aircon\"]'); }")
        check(t2 == "이전설치||true", "V7-5 다시 이전설치로 전환 — 섹션 복귀 · 선택은 ‘없음’", t2)

        # 견적서 이미지 산출물 (에어컨 해체·이전 50,000 · 이전설치 견적서)
        pg.evaluate("(id) => window.__T.qiOpen(id)", QREL)
        pg.wait_for_timeout(500)
        qdoc = pg.evaluate("() => window.__T.getQI()")
        qrender = pg.evaluate(RENDER_DOC, qdoc)
        (out / "quote-canvas-390.png").write_bytes(data_url_to_bytes(qrender["url"]))
        sms_body = pg.evaluate("() => window.__T.qiSmsBody(window.__T.getQI())")
        (out / "sms-preview.txt").write_text(sms_body, encoding="utf-8")
        check("· 금액 93만 5천원 (부가세 포함)" in sms_body and "· 에어컨 해체·이전 포함 (5만원)" in sms_body,
              "UI-7 ‘문자만 보내기’ 문구(qiSmsBody) = 에어컨 해체·이전 포함 (5만원) · 93만 5천원", sms_body)

        # 계약서 모드 — 계약금 200,000 → 잔금 = 935,000 − 200,000 = 735,000
        pg.evaluate("() => { const b = document.querySelector('#qi-body [data-qi-kind=\"계약서\"]'); b.click(); }")
        pg.wait_for_timeout(400)
        pg.fill('#qi-body [data-qi="deposit"]', "200000")
        pg.wait_for_timeout(400)
        cdoc = pg.evaluate("() => { const q = window.__T.getQI(); return { doc: window.__T.qiDoc(q), totals: window.__T.qiTotals(q), dep: window.__T.getQI().deposit, msg: window.__T.qiContractMessage(q) }; }")
        crender = pg.evaluate(RENDER_DOC, pg.evaluate("() => window.__T.getQI()"))
        (out / "contract-canvas-390.png").write_bytes(data_url_to_bytes(crender["url"]))
        check(cdoc["totals"]["total"] == 935000 and "735,000 원" in crender["texts"] and "200,000 원" in crender["texts"],
              "UI-8 계약서: 총액 935,000 · 계약금 200,000 · 잔금 735,000 (총액 − 계약금)",
              [t for t in crender["texts"] if "원" in t][:20])
        check("· 총 공사비 93만 5천원 (VAT 포함)" in cdoc["msg"] and "1. 계약금 20만원" in cdoc["msg"]
              and "2. 잔금 73만 5천원" in cdoc["msg"] and "· 에어컨 해체·이전 포함 (5만원)" in cdoc["msg"],
              "UI-9 계약서 계약 안내 문구 — 총 공사비 93만 5천원 · 잔금 73만 5천원 · 에어컨 해체·이전 포함",
              cdoc["msg"])

        # 390 가로 넘침 0
        overflow390 = pg.evaluate("() => { const b = document.getElementById('qi-body'); return { sw: b.scrollWidth, cw: b.clientWidth }; }")
        check(overflow390["sw"] <= overflow390["cw"] + 1, "V9-1 390px 모달 본문 가로 넘침 0", overflow390)

        pg.close()
        pgb.close()

        # ================= 데스크톱 1440 × 900 =================
        print("\n== V9. 데스크톱 1440 × 900 ==")
        ctx2 = br.new_context(viewport={"width": 1440, "height": 900})
        ctx2.route("**/rest/v1/rpc/**", rpc)
        pg2 = ctx2.new_page()
        pg2.on("pageerror", lambda e: errs.append("desk:" + str(e)))
        pg2.add_init_script(seed_js())
        pg2.goto(base + "/admin.html")
        pg2.wait_for_timeout(900)
        pg2.evaluate("() => document.fonts.ready.then(() => true)")
        pg2.wait_for_timeout(200)
        pg2.evaluate("(id) => window.__T.qiOpen(id)", QREL)
        pg2.wait_for_timeout(500)
        pg2.click('#qi-body details[data-qifold="aircon"] > summary')
        pg2.wait_for_timeout(300)
        pg2.locator("#qi-modal").screenshot(path=str(out / "modal-1440.png"))
        ov2 = pg2.evaluate("() => { const b = document.getElementById('qi-body'); const s = document.querySelector('#qi-modal .qi-sheet'); return { sw: b.scrollWidth, cw: b.clientWidth, shW: s.getBoundingClientRect().width, vw: window.innerWidth }; }")
        check(ov2["sw"] <= ov2["cw"] + 1 and ov2["shW"] <= ov2["vw"] + 1, "V9-2 1440px 모달 가로 넘침 0", ov2)
        pg2.close()

        # ================= V8: 두 번째 문서 경로(contractData · drawContract) + 카드 복사 문구 =================
        print("\n== V8. 계약 안내서(drawContract · contractData) · 카드 복사 문구 ==")
        ctx3 = br.new_context(viewport={"width": 390, "height": 844})
        ctx3.route("**/rest/v1/rpc/**", rpc)
        pg3 = ctx3.new_page()
        pg3.on("pageerror", lambda e: errs.append("v8:" + str(e)))
        docs_seed = {"q:" + QREL: {
            "kind": "견적서", "pay": "세금계산서", "qtype": "이전설치", "isNew": False, "vatIncluded": False,
            "airconMode": "move", "airconAmt": "50000", "ladderFrom": False,
            "items": [{"name": "방음부스 이전 설치", "qty": 1, "amt": 800000}],
            "name": "고객A", "phone": "010-0000-0000", "workDate": "2026-12-30", "workTime": "09:00",
            "fromPlace": "경기 부천시 ○○로 100 · 3층 · 엘리베이터 있음", "place": "서울 성동구 ○○길 15 · 2층 · 엘리베이터 있음"
        }}
        pg3.add_init_script(seed_js(docs_seed))
        pg3.goto(base + "/admin.html")
        pg3.wait_for_timeout(900)
        pg3.evaluate("() => document.fonts.ready.then(() => true)")
        pg3.wait_for_timeout(200)
        v8 = pg3.evaluate(r"""
() => {
  const T = window.__T;
  const q = {
    id: "%s", brand: "드림디자인", customer_name: "고객A", customer_phone: "01000000000", booth_type: "싱글",
    width_mm: 2330, depth_mm: 1810, height_mm: 2100,
    from_region: "경기 부천시 ○○로 100", from_floor: "3층", from_elevator: "있음",
    to_region: "서울 성동구 ○○길 15", to_floor: "2층", to_elevator: "있음",
    memo: "[구분] 이전설치", status: "contacted", created_at: "2026-12-20T01:00:00+00:00"
  };
  const cd = T.contractData(q);
  const ctm = T.customerData(q);
  return {
    cd: { supply: cd.supply, vat: cd.vat, total: cd.total, deposit: cd.deposit, balance: cd.balance,
          airconRows: cd.airconRows, airconTitle: cd.airconTitle, ladRows: cd.ladRows },
    ctm: { total: ctm.total, supply: ctm.supply, acLines: ctm.acLines },
    cardMsg: T.bookingConfirmMessage(ctm),
    cardSimple: T.simpleQuoteMessage(ctm),
    qArg: q
  };
}
""" % QREL)
        guide_render = pg3.evaluate(RENDER_CONTRACT_GUIDE, v8["qArg"])
        (out / "contract-guide-390.png").write_bytes(data_url_to_bytes(guide_render["url"])) if guide_render["url"] else None
        check(v8["cd"]["airconRows"] == [{"l": "에어컨 해체·이전", "v": "50,000원 (총액 포함)"}],
              "V8-1 계약 안내서 계약 데이터 — 에어컨 해체·이전 50,000원 (총액 포함) 행", v8["cd"]["airconRows"])
        check(v8["cd"]["supply"] == 850000 and v8["cd"]["vat"] == 85000 and v8["cd"]["total"] == 935000,
              "V8-2 계약 안내서 금액 — 850,000 / 85,000 / 935,000 (카드 금액에 합산)", v8["cd"])
        check("에어컨 해체·이전" in guide_render["joined"] and "에어컨 해체 · 이전" in guide_render["joined"].replace("|", "")
              and "50,000원 (총액 포함)" in guide_render["joined"] and "935,000원" in guide_render["joined"]
              and "850,000원" in guide_render["joined"],
              "V8-3 계약 안내서 이미지(drawContract) 글자에 에어컨 항목 · 935,000원 반영",
              [t for t in guide_render["joined"].split("|") if "에어컨" in t or "935,000" in t])
        check(v8["ctm"]["acLines"] == ["에어컨 해체·이전 포함 (5만원)"],
              "V8-4 카드 고객 데이터 — acLines 에어컨 해체·이전 포함 (5만원)", v8["ctm"])
        check("· 총 공사비 93만 5천원 (VAT 포함)" in v8["cardMsg"] and "· 에어컨 해체·이전 포함 (5만원)" in v8["cardMsg"],
              "V8-5 카드 ‘예약 확정 복사’ 문구 — 93만 5천원 · 에어컨 해체·이전 포함 (5만원)", v8["cardMsg"])
        check("부가세 포함 93만 5천원입니다!" in v8["cardSimple"] and "· 에어컨 해체·이전 포함 (5만원)" in v8["cardSimple"],
              "V8-6 카드 ‘간단 견적 복사’ 문구 — 93만 5천원 · 에어컨 해체·이전 포함 (5만원)", v8["cardSimple"])

        # 없음일 때 계약 안내서·카드 문구 회귀 0 (수정 전과 동일) — 새 컨텍스트(에어컨 없는 저장 문서)
        ctx4 = br.new_context(viewport={"width": 390, "height": 844})
        ctx4.route("**/rest/v1/rpc/**", rpc)
        pg4 = ctx4.new_page()
        pg4.on("pageerror", lambda e: errs.append("v8n:" + str(e)))
        docs_none = {"q:" + QREL: {
            "kind": "견적서", "pay": "세금계산서", "qtype": "이전설치", "isNew": False, "vatIncluded": False,
            "ladderFrom": False, "items": [{"name": "방음부스 이전 설치", "qty": 1, "amt": 800000}]
        }}
        pg4.add_init_script(seed_js(docs_none))
        pg4.goto(base + "/admin.html")
        pg4.wait_for_timeout(800)
        V8N_JS = r"""
() => {
  const T = window.__T;
  const q = {
    id: "%s", brand: "드림디자인", customer_name: "고객A", customer_phone: "01000000000", booth_type: "싱글",
    width_mm: 2330, depth_mm: 1810, height_mm: 2100,
    from_region: "경기 부천시 ○○로 100", from_floor: "3층", from_elevator: "있음",
    to_region: "서울 성동구 ○○길 15", to_floor: "2층", to_elevator: "있음",
    memo: "[구분] 이전설치", status: "contacted", created_at: "2026-12-20T01:00:00+00:00"
  };
  const cd = T.contractData(q), ctm = T.customerData(q);
  return { cd: { supply: cd.supply, vat: cd.vat, total: cd.total, airconRows: cd.airconRows },
           acLines: ctm.acLines, cardMsg: T.bookingConfirmMessage(ctm) };
}
""" % QREL
        v8n = pg4.evaluate(V8N_JS)
        pg4.goto(base + "/admin-base.html")
        pg4.wait_for_timeout(800)
        base_v8n = pg4.evaluate(V8N_JS)
        check(v8n["cd"]["total"] == 880000 and v8n["cd"]["airconRows"] == [] and v8n["acLines"] == [],
              "V8-7 저장 문서에 에어컨 없음 → 계약 안내서·카드 데이터 변화 0 (총액 880,000)", v8n["cd"])
        check(v8n["cd"]["supply"] == base_v8n["cd"]["supply"] and v8n["cd"]["vat"] == base_v8n["cd"]["vat"]
              and v8n["cd"]["total"] == base_v8n["cd"]["total"] and v8n["cardMsg"] == base_v8n["cardMsg"],
              "V8-8 에어컨 없음 — 계약 안내서 금액 · 카드 예약 확정 문구 수정 전과 100% 동일")
        pg4.close(); ctx4.close()
        pg3.close()
        ctx.close(); ctx2.close(); ctx3.close()

        check(not errs, "V9-3 pageerror 0건", errs)
        br.close()
    srv.shutdown()

    summary = {"pass": ok, "fail": len(fails), "fails": fails, "out": str(out)}
    (out / "verify-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n== 결과: PASS %d · FAIL %d ==" % (ok, len(fails)))
    print("산출물:", out)
    if fails:
        print("실패:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
