#!/usr/bin/env python3
"""💳 admin 카드결제 계약 안내 문자·계약서 문구 — 2026-12-28 검증

    python3 scripts/verify-admin-card-contract-copy-20261228.py \\
        --out /workspace/shots/admin-card-copy-20261228

· 로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(운영 DB 쓰기 0).
· 고객명·연락처·주소는 가명(고객A · 010-0000-0000 · ○○)만 쓴다.
· 비교 대상:
    - 수정 전(origin/main) admin.html 을 /admin-base.html 로 같은 export 를 끼워 나란히 호출.
    - 카드결제: bookingConfirmMessage · qiContractMessage → 계약금·잔금 분할 유지,
      '입금'·'현장 결제'·'계좌' 0건, '카드결제'·'결제 확인' 문구 확인.
    - 세금계산서 · 현금영수증 · 현금결제 · 미정: 수정 전과 100% 동일(입금 문구 보존).
    - 계약서 캔버스(qiDraw): 카드결제 케이스에 '계약금 카드결제 시 확정' · 결제 안내(페이히어) · '입금' 0건,
      계좌입금 케이스는 수정 전과 동일('계약금 입금 시 확정').
· 산출물: 계약서 PNG(card/bank) · 390px 말풍선+계약서 합성 스크린샷 · 결과 JSON.
"""
import argparse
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
BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                      capture_output=True, text=True, check=True).stdout

EXPORT_NAMES = ["bookingConfirmMessage", "qiContractMessage", "qiSmsBody", "qiNotesDefault",
                "qiBlank", "qiDoc", "qiCanvas", "qiDepositOf", "qiTotals", "customerData"]
EXPORT_JS = ("\nwindow.__T = {" + ",".join(EXPORT_NAMES) + "};\n")
MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1, "export 삽입 지점 불일치"
PATCHED = ADMIN.replace(MARK, EXPORT_JS + MARK)
PATCHED_BASE = BASE.replace(MARK, EXPORT_JS + MARK)

CARD_MSG_JS = r"""
(d) => window.__T.bookingConfirmMessage(d)
"""
CONTRACT_DOC_JS = r"""
(pay) => {
  const T = window.__T;
  const b = T.qiBlank();
  Object.assign(b, {
    kind: "계약서", pay: pay, qtype: "이전설치", isNew: false,
    name: "고객A", phone: "010-0000-0000", date: "2026-12-28",
    workDate: "2026-12-30", workTime: "09:00", workDays: 1,
    fromPlace: "경기 부천시 ○○로 100, 101동 501호 · 엘리베이터 있음",
    place: "서울 성동구 ○○길 15, 109동 501호 · 엘리베이터 있음",
    headline: "방음부스 이전 설치 · 드림디자인 슈퍼싱글 · 2,330 × 1,810 mm",
    maker: "드림디자인", grade: "슈퍼싱글", spec: "드림디자인 · 슈퍼싱글 · 2,330 × 1,810 mm",
    items: [{ name: "방음부스 이전 설치", spec: "드림디자인 · 슈퍼싱글 · 2,330 × 1,810 mm", qty: 1, amt: 800000 }],
    vatIncluded: true, deposit: 200000,
    notes: T.qiNotesDefault("계약서", false, pay)
  });
  return { raw: b, doc: T.qiDoc(b) };
}
"""
RENDER_DOC_JS = r"""
async (doc) => {
  const T = window.__T;
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) {
    texts.push(String(s));
    return orig.call(this, s, x, y, m);
  };
  let url = "";
  try {
    const cv = await T.qiCanvas(doc, 2);
    url = cv.toDataURL("image/png");
  } finally {
    CanvasRenderingContext2D.prototype.fillText = orig;
  }
  return { url: url, texts: texts, joined: texts.join("|") };
}
"""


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
    import base64
    return base64.b64decode(url.split(",", 1)[1])


CASE_D = {
    "isNew": False, "cat": "이전설치",
    "date": "2026-12-30", "time": "09:00", "days": 1, "endDate": "2026-12-30",
    "from": "경기 부천시 ○○로 100, 101동 501호 · 엘리베이터 있음",
    "to": "서울 성동구 ○○길 15, 109동 501호 · 엘리베이터 있음",
    "supply": 722273, "vat": 72727, "total": 800000,
    "deposit": 200000, "balance": 600000, "lad": []
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/admin-card-copy-20261228")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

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
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        pg = br.new_page(viewport={"width": 390, "height": 844})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/rest/v1/rpc/**", rpc)
        pg.goto(base + "/admin.html")
        pg.wait_for_timeout(600)

        pays = ["카드결제", "세금계산서", "현금영수증", "현금결제", ""]
        msgs = {}
        for pay in pays:
            d = dict(CASE_D, pay=pay)
            msgs["new|" + (pay or "미정")] = pg.evaluate(CARD_MSG_JS, d)
        docs = {p_: pg.evaluate(CONTRACT_DOC_JS, p_) for p_ in pays}
        # 카드 계약서 캔버스 렌더 + 그려진 글자 수집
        card_doc = docs["카드결제"]["doc"]
        bank_doc = docs["세금계산서"]["doc"]
        card_render = pg.evaluate(RENDER_DOC_JS, card_doc)
        bank_render = pg.evaluate(RENDER_DOC_JS, bank_doc)
        # 계약서 편집 창 '문자 보내기' 경로(qiSmsBody → qiContractMessage → bookingConfirmMessage)
        card_sms = pg.evaluate(r"(raw) => window.__T.qiSmsBody(raw)", docs["카드결제"]["raw"])
        bank_sms = pg.evaluate(r"(raw) => window.__T.qiSmsBody(raw)", docs["세금계산서"]["raw"])

        # 수정 전(origin/main) — 같은 케이스
        base_msgs = {}
        pg.goto(base + "/admin-base.html")
        pg.wait_for_timeout(600)
        for pay in pays:
            d = dict(CASE_D, pay=pay)
            base_msgs["base|" + (pay or "미정")] = pg.evaluate(CARD_MSG_JS, d)
        base_docs = {p_: pg.evaluate(CONTRACT_DOC_JS, p_) for p_ in pays}
        base_card_render = pg.evaluate(RENDER_DOC_JS, base_docs["카드결제"]["doc"])
        base_bank_render = pg.evaluate(RENDER_DOC_JS, base_docs["세금계산서"]["doc"])
        br.close()
    srv.shutdown()

    card = msgs["new|카드결제"]
    print("\n===== 계약서 캔버스 카드결제 글자(앞부분) =====\n" + " · ".join(card_render["texts"][:40]))
    print("\n===== 카드결제 계약 안내 문자 (수정 후) =====\n" + card)
    print("\n===== 카드결제 계약 안내 문자 (수정 전) =====\n" + base_msgs["base|카드결제"])
    print("\n===== 세금계산서 계약 안내 문자 (수정 후 = 수정 전) =====\n" + msgs["new|세금계산서"])

    # 1) 카드결제 문자
    check("1. 계약금 20만원 (카드결제)" in card, "카드1 계약금 줄에 (카드결제)")
    check("2. 잔금 60만원" in card and "· 잔금: 작업 완료 후 카드결제" in card, "카드2 잔금 줄 = 작업 완료 후 카드결제")
    check("계약금 20만원 결제 확인되면" in card and "바로 예약 확정됩니다!" in card,
          "카드3 마무리 = 계약금 20만원 결제 확인되면 / 바로 예약 확정됩니다!")
    check(all(w not in card for w in ("입금", "현장 결제", "계좌")),
          "카드4 카드결제 문자에 '입금'·'현장 결제'·'계좌' 0건",
          [w for w in ("입금", "현장 결제", "계좌") if w in card])
    check("· 결제 방법: 비대면 카드결제" in card and "이 번호로 링크 보내드립니다" in card,
          "카드5 결제 방법(비대면 카드결제 · 링크 안내) 유지")
    # 2) 비카드 100% 보존
    for pay in ["세금계산서", "현금영수증", "현금결제", ""]:
        k = pay or "미정"
        check(msgs["new|" + k] == base_msgs["base|" + k], "보존 " + k + " 계약 안내 문자 수정 전과 100% 동일",
              msgs["new|" + k] if msgs["new|" + k] != base_msgs["base|" + k] else "")
    check("1. 계약금 20만원" in msgs["new|세금계산서"] and "계약금 20만원 입금해 주시면" in msgs["new|세금계산서"]
          and "· 잔금: 작업 완료 후 현장 결제" in msgs["new|세금계산서"],
          "보존 세금계산서 = 기존 계약금/잔금/입금해 주시면/현장 결제 문구 그대로")

    # 3) 계약서 캔버스(qiDraw) 글자
    ctext = card_render["joined"]
    btext = bank_render["joined"]
    check("계약금 카드결제 시 확정" in ctext, "계약서 카드1 머리글 '계약금 카드결제 시 확정'")
    check("계약금 입금 시 확정" not in ctext and "입금" not in ctext.replace("|", ""),
          "계약서 카드2 '입금' 0건", "입금" if "입금" in ctext.replace("|", "") else "")
    check("페이히어(PayHere) 비대면 카드결제" in ctext, "계약서 카드3 결제 안내 = 페이히어 비대면 카드결제")
    check("계약금" in ctext and "잔금" in ctext and "200,000 원" in ctext and "600,000 원" in ctext,
          "계약서 카드4 상단 총 계약 금액·계약금·잔금 칸 유지(200,000 / 600,000)")
    check("계약금 카드결제가 확인되면 예약이 확정됩니다." in ctext, "계약서 카드5 특약 = 계약금 카드결제가 확인되면…")
    check("계약금 입금 시 확정" in btext and "301-115608-04-019" in btext.replace("|", ""),
          "계약서 계좌1 세금계산서 머리글 '계약금 입금 시 확정' · 계좌 그대로")
    check(bank_render["texts"] == base_bank_render["texts"], "계약서 계좌(세금계산서) 수정 전과 100% 동일",
          [t for t in bank_render["texts"] if t not in base_bank_render["texts"]][:5])
    diff_card_texts = sorted(set(t for t in card_render["texts"] if t not in base_card_render["texts"]))
    print("\n카드 계약서에서 달라진 글자:", diff_card_texts)
    check(diff_card_texts == ["계약금 카드결제 시 확정"],
          "계약서 카드6 수정 전과 달라진 글자는 '계약금 카드결제 시 확정' 1곳뿐", diff_card_texts)

    # 3b) 계약서 편집 창 '문자 보내기' 경로
    check("(카드결제)" in card_sms and "작업 완료 후 카드결제" in card_sms and "입금" not in card_sms
          and "결제 확인되면" in card_sms,
          "문자 보내기 경로(qiSmsBody) 카드결제 문구 동일 · '입금' 0건", card_sms)
    check("입금 계좌" in bank_sms and "계약금 20만원 입금해 주시면" in bank_sms,
          "문자 보내기 경로(qiSmsBody) 계좌입금 문구 보존", bank_sms)

    # 4) 산출물 저장
    (out / "card-contract.png").write_bytes(data_url_to_bytes(card_render["url"]))
    (out / "bank-contract.png").write_bytes(data_url_to_bytes(bank_render["url"]))
    (out / "card-message.txt").write_text(card, encoding="utf-8")
    (out / "bank-message.txt").write_text(msgs["new|세금계산서"], encoding="utf-8")

    # 5) 390px 합성 스크린샷 — 아이폰 문자 말풍선 + 계약서
    import base64

    def composite(page, label, msg, png_b64, path):
        html = """<!doctype html><meta charset="utf-8">
        <style>
          body{margin:0;background:#000;font-family:-apple-system,'Apple SD Gothic Neo','Noto Sans KR',sans-serif;}
          .wrap{width:390px;padding:18px 14px 24px;box-sizing:border-box;}
          .bubble{background:#0b84ff;color:#fff;font-size:17px;line-height:1.32;border-radius:20px;
                  padding:10px 14px;white-space:pre-wrap;word-break:keep-all;margin:0 0 16px auto;max-width:255px;width:fit-content;}
          img{width:100%;display:block;border-radius:12px;}
          .tag{color:#9a9a9a;font-size:12px;margin:0 0 6px;}
        </style>
        <div class="wrap">
          <p class="tag">계약 안내 문자 (""" + label + """ · 가명 고객A)</p>
          <div class="bubble">""" + msg.replace("&", "&amp;").replace("<", "&lt;") + """</div>
          <p class="tag">계약서 이미지</p>
          <img src="data:image/png;base64,""" + png_b64 + """">
        </div>"""
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=str(path), full_page=True)

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        pg = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        composite(pg, "카드결제", card, base64.b64encode((out / "card-contract.png").read_bytes()).decode(),
                  out / "card-contract-390.png")
        composite(pg, "계좌입금(세금계산서)", msgs["new|세금계산서"],
                  base64.b64encode((out / "bank-contract.png").read_bytes()).decode(),
                  out / "bank-contract-390.png")
        br.close()

    check(not errs, "pageerror 0건", errs)
    check(all(not ("undefined" in v or "NaN" in v) for v in list(msgs.values())), "undefined/NaN 0건")

    summary = {"pass": ok, "fail": len(fails), "fails": fails, "out": str(out),
               "card_message": card, "card_changed_texts": diff_card_texts}
    (out / "verify-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n== 결과: PASS %d · FAIL %d ==" % (ok, len(fails)))
    print("산출물:", out)
    if fails:
        print("실패:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()
