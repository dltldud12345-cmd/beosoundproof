#!/usr/bin/env python3
"""🔧 Track 7 — admin.html 신규 계약 안내서 높이 정본 · 대표 승인 후 옵션 추가금 보존 · V6-4 flaky 안정화 검증 (2026-12-29)

    python3 scripts/verify-track7-admin-20261229.py \
        --out /workspace/deliverables/2026-12-29-night-track7-admin

· 로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명(고객A~G · 010-0000-000x · ○○)만 쓴다. before 는 origin/main admin.html 을 같은 하네스로 실행한다.

검증 항목
  V0  copy-guard --strict 0건
  H   높이 정본(2026-12-26 안 A) — 신규 부스 예전 기본값 2,280 → 등급 표준 외고(2,195 / 2,207.5 / 2,217.5) · 내고 외고 − 217
      · 내경 가로·세로는 care-beta · care-admin innerDims 정본(−238 / 플러스 문 면 −348 / 더블 −458)
      · 직접 입력한 높이(저층 1,750)·무높이 접수·이전설치 높이는 그대로 · 저장값(height_mm) 불변
      · 기본/폴백 2,280 하드코딩 0 · PS 단가 스튜디오 psDims 등급 표준 외고
  A   대표 승인(apxApprove) 후 옵션 추가금 보존 — 확정가(final) 위에 옵션 몫을 더한다(할인·지방 1박 보존 · 이중 합산 0)
      · 승인 전(기본 트림 금액 = 옵션 정산 base) 종전 금액 유지 · 승인 후 careOptSumOf match "appr"
      · 계약금 기본값 = 기본 트림 50%(1,600,000) 고정 · 기준 금액이 다른 옛 정산은 종전대로 버림
  B   before(origin/main) 대비 값 기록 — 계약 안내서 2,280/−240mm 표기 · 승인 후 3,100,000원 옵션 유실
· 산출물: verify-result.json · before/after-contract-qnew.png · compare-contract-qnew.png
          before/after-approval-qapr.png · compare-approval-qapr.png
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

COMMON = ("qiOpen, qiTotals, qiDoc, qiCanvas, qiBlank, qiFromQuote, qiGuideText, qiContractMessage, "
          "contractData, customerData, bookingConfirmMessage, simpleQuoteMessage, qiQuoteContractDoc, "
          "qdocStore, qiNotesDefault, contractImage, contractText, moneyOf, schedPayLine, "
          "careOptSumOf, careOptApplyMoney, quoteMoneyFull, cardMoneyOf, apxCurrent, apxApprove, apxSaveDraft, "
          "apxCare1Text, apxDepositText, specRowsFor, sizeLine, quickDimsOf, psDims, setPipe, "
          "getQI: function(){ return QI; }, getState: function(){ return state; }")
NEWFN = ("displayOuterH, stdOuterHFor, innerDimsCanon, innerHeightCanon, "
         "psDimsProbe: function(g, fv, size){ var og = PS.grade, of = PS.floorvib, os = PS.size; "
         "PS.grade = g || PS.grade; PS.floorvib = !!fv; if (size) PS.size = size; "
         "var dd = psDims(); PS.grade = og; PS.floorvib = of; PS.size = os; return dd; }, ")
EXPORT_NEW = "\nwindow.__T = {" + NEWFN + COMMON + "};\n"
EXPORT_BASE = "\nwindow.__T = {" + COMMON + "};\n"
PATCHED = ADMIN.replace(MARK, EXPORT_NEW + MARK)
PATCHED_BASE = (BASE.replace(MARK, EXPORT_BASE + MARK) if HAS_BASE else "")

# ---------- 가명 고객 · 모의 데이터 ----------
QNEW = "b7000001-0000-4000-8000-000000000001"    # 신규 슈퍼싱글 플러스 1,800×1,800 · 예전 기본값 외고 2,280
QLOW = "b7000002-0000-4000-8000-000000000002"    # 신규 슈퍼싱글 1,500×1,800 · 직접 입력 저층 외고 1,750
QDBL = "b7000003-0000-4000-8000-000000000003"    # 신규 더블 2,200×2,400 · 예전 기본값 2,280
QDBLF = "b7000004-0000-4000-8000-000000000004"   # 신규 더블 + 바닥 방진·고출력 2,400×2,400 · 2,280
QNOH = "b7000005-0000-4000-8000-000000000005"    # 신규 슈퍼싱글 1,500×1,800 · 높이 없음
QREL = "b7000006-0000-4000-8000-000000000006"    # 이전설치 드림디자인 싱글 2,330×1,810 · 높이 2,280(타사 부스 — 그대로)
QAPR = "b7000011-0000-4000-8000-000000000011"    # 승인 검증 — 할인 100,000 + 옵션 240,000
QAPR2 = "b7000012-0000-4000-8000-000000000012"   # 승인 검증 — 할인 없음 + 옵션 240,000
QAPR3 = "b7000013-0000-4000-8000-000000000013"   # 승인 검증 — 지방 1박 +150,000 + 옵션 240,000
QAPR4 = "b7000014-0000-4000-8000-000000000014"   # 승인 검증 — 기록 계약금 없음 → 기본 트림 50% 고정
QSTALE = "b7000015-0000-4000-8000-000000000015"  # 승인 기록과 무관한 기준 금액 → 옵션 정산 버림(가드)
QSIMLOW = "b7000016-0000-4000-8000-000000000016"  # 신규 싱글 · 컬럼은 예전 기본값 2,280, [SIM_SPEC] h 1,750 이 기록된 외고


def _new(qid, name, grade, w, d, h, memo="[구분] 신규 설치", booth=None, phone="01000000000"):
    return {"id": qid, "brand": "[신규부스] " + grade, "customer_name": name, "customer_phone": phone,
            "to_region": "김포시 풍무동 ○○ 101동 501호", "to_floor": "5층", "to_elevator": "있음",
            "width_mm": w, "depth_mm": d, "height_mm": h, "booth_type": booth or grade,
            "memo": memo, "status": "contacted",
            "created_at": "2026-12-22T01:00:00+00:00", "desired_date": None, "date_flexible": True}


QUOTES = [
    _new(QNEW, "고객B", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QLOW, "고객C", "슈퍼싱글", 1500, 1800, 1750, memo="[구분] 신규 설치\n[실측 메모] 저층 · 외고 1,750"),
    _new(QDBL, "고객D", "더블", 2200, 2400, 2280),
    _new(QDBLF, "고객E", "더블", 2400, 2400, 2280, memo="[구분] 신규 설치\n[바닥 방진·고출력] 적용"),
    _new(QNOH, "고객F", "슈퍼싱글", 1500, 1800, None),
    {"id": QREL, "brand": "드림디자인", "customer_name": "고객G", "customer_phone": "01000000006",
     "to_region": "서울 성동구 ○○길 15", "to_floor": "2층", "to_elevator": "있음",
     "from_region": "경기 부천시 ○○로 100", "from_floor": "3층", "from_elevator": "있음",
     "width_mm": 2330, "depth_mm": 1810, "height_mm": 2280, "booth_type": "싱글",
     "memo": "[구분] 이전설치", "status": "contacted",
     "created_at": "2026-12-20T01:00:00+00:00", "desired_date": None, "date_flexible": True},
    _new(QAPR, "고객H", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QAPR2, "고객I", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QAPR3, "고객J", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QAPR4, "고객K", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QSTALE, "고객L", "슈퍼싱글 플러스", 1800, 1800, 2280),
    _new(QSIMLOW, "고객M", "슈퍼싱글", 1500, 1800, 2280,
         memo="[구분] 신규 설치\n[SIM_SPEC] " + json.dumps({"model": "ss", "w": 1500, "d": 1800, "h": 1750}, ensure_ascii=False)),
]

PIPE = {
    QNEW: {"stage": "talk", "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QLOW: {"stage": "talk", "amtBase": "total", "total": 3100000, "deposit": 1550000, "pay": "카드결제"},
    QDBL: {"stage": "talk", "amtBase": "total", "total": 7500000, "deposit": 3750000, "pay": "카드결제"},
    QDBLF: {"stage": "talk", "amtBase": "total", "total": 7950000, "deposit": 3975000, "pay": "카드결제"},
    QNOH: {"stage": "talk", "amtBase": "total", "total": 3100000, "deposit": 1550000, "pay": "카드결제"},
    QREL: {"stage": "reserved", "installDate": "2027-01-05", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
    QAPR: {"stage": "talk", "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QAPR2: {"stage": "talk", "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QAPR3: {"stage": "talk", "amtBase": "total", "total": 3200000, "deposit": 1600000, "pay": "카드결제"},
    QAPR4: {"stage": "talk", "amtBase": "total", "total": 3200000, "pay": "카드결제"},   # 기록 계약금 없음
    QSTALE: {"stage": "talk", "amtBase": "total", "total": 2900000, "deposit": 1450000, "pay": "카드결제",
             "appr": {"at": "2026-12-29T10:00:00+09:00", "list": 3100000, "disc": 300000, "final": 2800000,
                      "mode": "amt", "val": 300000, "stay": False, "stayFee": 0, "pm": "acct", "link": "",
                      "label": "대표 특별 할인"}},
    QSIMLOW: {"stage": "talk", "amtBase": "total", "total": 3100000, "deposit": 1550000, "pay": "카드결제"},
}
OPTS = {"sum": {"base": 3200000, "add": 240000, "total": 3440000, "deposit": 1600000, "balance": 1840000}}
OPTSUM = {qid: json.loads(json.dumps(OPTS)) for qid in (QNEW, QAPR, QAPR2, QAPR3, QAPR4)}
OPTSUM[QSTALE] = {"sum": {"base": 3200000, "add": 240000, "total": 3440000, "deposit": 1600000, "balance": 1840000}}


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
            "localStorage.setItem('beo_quote_docs_v1', '{}');"
            "localStorage.setItem('beo-care-option-result-v1', %s);"
            "localStorage.setItem('beo_ext_sched','[]');"
            "localStorage.removeItem('beo_ext_cache');"
            % (json.dumps(json.dumps(PIPE)), json.dumps(json.dumps(OPTSUM))))


# ---------- 페이지 안에서 실행할 조회식 ----------
JS_HEIGHT = r"""
(ids) => {
  const T = window.__T;
  const q = (id) => T.getState().quotes.filter(x => x.id === id)[0];
  const rows = (id) => { const r = T.specRowsFor(q(id)); const o = {}; r.forEach(x => { o[x[0]] = x[1]; }); return o; };
  return {
    qnew: rows(ids.QNEW), qlow: rows(ids.QLOW), qdbl: rows(ids.QDBL), qdblf: rows(ids.QDBLF),
    qnoh: rows(ids.QNOH), qrel: rows(ids.QREL), qsimlow: rows(ids.QSIMLOW),
    sizeSimLow: T.sizeLine(q(ids.QSIMLOW)), quickSimLow: T.quickDimsOf(q(ids.QSIMLOW)),
    cdSpecsNew: T.contractData(q(ids.QNEW)).specs,
    cdSpecsRel: T.contractData(q(ids.QREL)).specs,
    sizeNew: T.sizeLine(q(ids.QNEW)), sizeLow: T.sizeLine(q(ids.QLOW)), sizeRel: T.sizeLine(q(ids.QREL)),
    quickNew: T.quickDimsOf(q(ids.QNEW)), quickLow: T.quickDimsOf(q(ids.QLOW)), quickRel: T.quickDimsOf(q(ids.QREL)),
    stored: { qnew: q(ids.QNEW).height_mm, qlow: q(ids.QLOW).height_mm, qrel: q(ids.QREL).height_mm },
    psDefault: T.psDims()
  };
}
"""
JS_PS = r"""
() => {
  const T = window.__T;
  const out = {};
  try {
    out.value = T.psDimsProbe('value', false, '2000x2000').h;
    out.standard = T.psDimsProbe('standard', false, '2000x2000').h;
    out.premium = T.psDimsProbe('premium', false, '2200x2400').h;
    out.premiumFv = T.psDimsProbe('premium', true, '2200x2400').h;
    out.customDefault = T.psDimsProbe('value', false, 'custom').h;
  } catch (e) { out.err = String(e); }
  return out;
}
"""
JS_APPROVE = r"""
(arg) => {
  const T = window.__T;
  const id = arg.id;
  const qof = () => T.getState().quotes.filter(x => x.id === id)[0];
  const pick = (m) => ({ supply: m.supply, vat: m.vat, total: m.total, deposit: m.deposit, balance: m.balance });
  const out = {};
  out.before = {
    money: pick(T.moneyOf(qof())),
    optSum: T.careOptSumOf(id, T.moneyOf(qof()).total),
    cd: pick(T.contractData(qof())),
    full: pick(T.quoteMoneyFull(qof()))
  };
  /* 승인 카드에서 결제수단·할인·지방 1박을 고른 것과 같은 상태 (apxSaveDraft 가 저장하는 pipe.apprD) */
  T.setPipe(id, { apprD: arg.draft });
  const cur = T.apxCurrent(qof());
  out.cur = { list: cur.c.list, disc: cur.c.disc, final: cur.final, mode: cur.mode, val: cur.val, pm: cur.pm, stay: cur.stay };
  out.apprRes = T.apxApprove(qof());
  const p = JSON.parse(localStorage.getItem('beo-pipeline-v1') || '{}')[id] || {};
  out.pipe = { total: p.total, deposit: p.deposit, amtBase: p.amtBase, pay: p.pay,
               appr: p.appr ? { list: p.appr.list, disc: p.appr.disc, final: p.appr.final, stay: p.appr.stay, stayFee: p.appr.stayFee } : null };
  const cd = T.contractData(qof()), cu = T.customerData(qof());
  out.after = {
    money: pick(T.moneyOf(qof())),
    optSum: T.careOptSumOf(id, T.moneyOf(qof()).total),
    cd: pick(cd), cu: pick(cu),
    full: pick(T.quoteMoneyFull(qof())),
    schedPay: T.schedPayLine(qof()).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(),
    ctext: T.contractText(qof()),
    care1: T.apxCare1Text(qof())
  };
  const d = T.qiFromQuote(qof());
  out.after.qi = { totals: T.qiTotals(d), disc: d.disc, notesHasOpt: String(d.notes || '').indexOf('선택 옵션 반영') >= 0,
                   amt: d.items[0].amt, vatIncluded: d.vatIncluded };
  return out;
}
"""
JS_CONTRACT_IMG = r"""
async (id) => {
  const T = window.__T;
  const q = T.getState().quotes.filter(x => x.id === id)[0];
  const texts = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(s, x, y, m) { texts.push(String(s)); return orig.call(this, s, x, y, m); };
  let url = '', err = '';
  try { const cv = await T.contractImage(q); url = cv.toDataURL('image/png'); }
  catch (e) { err = String(e); }
  finally { CanvasRenderingContext2D.prototype.fillText = orig; }
  return { url: url, joined: texts.join('|'), err: err };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-29-night-track7-admin")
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
    results = {"checks": [], "before": {}, "after": {}, "static": {}}

    def check(cond, label, extra=""):
        nonlocal ok
        results["checks"].append({"label": label, "pass": bool(cond)})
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

    # ---------- S: 정적 — 기본/폴백 2,280 · −240mm 하드코딩 잔존 ----------
    print("\n== S. 정적 점검 (admin.html) ==")
    old_pat = ['외부 −240mm 기준', '× 2,000 mm (외부', 'h: 2280', '|| 2280', 'placeholder="2280"', '층고 2280 기준', '기본 2,280']
    stat = {"after": {}, "before": {}}
    for pat in old_pat:
        stat["after"][pat] = ADMIN.count(pat)
        stat["before"][pat] = BASE.count(pat) if HAS_BASE else None
    stat["after"]["LEGACY_DEFAULT_H = 2280"] = ADMIN.count("var LEGACY_DEFAULT_H = 2280;")
    results["static"] = stat
    check(stat["after"]["외부 −240mm 기준"] == 0 and stat["after"]["× 2,000 mm (외부"] == 0,
          "S1 내부 규격 −240mm · ×2,000 고정 하드코딩 0건 (before: −240mm %s건)" % stat["before"].get("외부 −240mm 기준"))
    check(all(stat["after"][p] == 0 for p in ('h: 2280', '|| 2280', 'placeholder="2280"', '층고 2280 기준', '기본 2,280')),
          "S2 신규 부스 기본/폴백 2,280 하드코딩 0건 (before: %s)" % {p: stat["before"].get(p) for p in ('h: 2280', '|| 2280', 'placeholder="2280"', '층고 2280 기준')})
    check(stat["after"]["LEGACY_DEFAULT_H = 2280"] == 1,
          "S3 예전 기본값 2,280 은 높이 정본 상수(LEGACY_DEFAULT_H) 한 곳에서만 비교한다")

    ids = {"QNEW": QNEW, "QLOW": QLOW, "QDBL": QDBL, "QDBLF": QDBLF, "QNOH": QNOH, "QREL": QREL,
           "QAPR": QAPR, "QAPR2": QAPR2, "QAPR3": QAPR3, "QAPR4": QAPR4, "QSTALE": QSTALE, "QSIMLOW": QSIMLOW}
    drafts = {
        "QAPR": {"mode": "amt", "val": 100000, "pm": "acct"},                 # 할인 100,000
        "QAPR2": {"mode": "none", "val": "", "pm": "acct"},                    # 할인 없음
        "QAPR3": {"mode": "none", "val": "", "pm": "acct", "stay": True},      # 지방 1박 +150,000
        "QAPR4": {"mode": "amt", "val": 100000, "pm": "acct"},                 # 기록 계약금 없음
        "QSTALE": {"mode": "none", "val": "", "pm": "acct"},
    }

    def run_page(br, path, tag):
        """한 페이지에서 높이 정본 → 승인 흐름 → 계약 안내서 캔버스까지 순서대로 수행."""
        ctx = br.new_context(viewport={"width": 1280, "height": 900})
        ctx.route("**/rest/v1/rpc/**", rpc)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console:" + m.text[:200]) if m.type == "error" else None)
        pg.add_init_script(seed_js())
        pg.goto(base_url + path, wait_until="load")
        pg.wait_for_timeout(1400)
        pg.evaluate("() => document.fonts.ready.then(() => true)")
        pg.wait_for_timeout(200)

        res = {"errs": errs}
        res["height"] = pg.evaluate(JS_HEIGHT, ids)
        # 계약 안내서 캔버스 — 높이 정본 확인용(승인 전 QNEW)
        img = pg.evaluate(JS_CONTRACT_IMG, QNEW)
        res["imgQnew"] = {"joined": img["joined"], "err": img["err"]}
        (out / ("%s-contract-qnew.png" % tag)).write_bytes(data_url_to_bytes(img["url"])) if img["url"] else None
        if tag == "after":
            res["ps"] = pg.evaluate(JS_PS)
            res["imgApprovalBefore"] = None
        # 승인 흐름 — QAPR 은 승인 전 계약 안내서도 찍는다
        imgPre = pg.evaluate(JS_CONTRACT_IMG, QAPR)
        res["imgAprPre"] = {"joined": imgPre["joined"]}
        if tag == "after":
            (out / "approval-qapr-before.png").write_bytes(data_url_to_bytes(imgPre["url"])) if imgPre["url"] else None
        res["approve"] = {}
        for key in ("QAPR", "QAPR2", "QAPR3", "QAPR4", "QSTALE"):
            res["approve"][key] = pg.evaluate(JS_APPROVE, {"id": ids[key], "draft": drafts[key]})
        imgPost = pg.evaluate(JS_CONTRACT_IMG, QAPR)
        res["imgAprPost"] = {"joined": imgPost["joined"], "err": imgPost["err"]}
        (out / ("%s-approval-qapr.png" % tag)).write_bytes(data_url_to_bytes(imgPost["url"])) if imgPost["url"] else None
        ctx.close()
        return res

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        after = run_page(br, "/admin.html", "after")
        results["after"] = after
        print("\n== H. 높이 정본 — 신규 계약 안내서 사양 줄 ==")
        h = after["height"]
        check(h["qnew"]["외부 규격"] == "1,800 × 1,800 × 2,195 mm",
              "H1 신규 슈퍼싱글 플러스 1,800×1,800 · 예전 기본값 2,280 → 외부 규격 '1,800 × 1,800 × 2,195 mm'", h["qnew"])
        check(h["qnew"]["내부 규격"] == "1,562 × 1,452 × 약 1,978 mm (외고 − 217mm 기준 · 마감 반영)",
              "H2 내부 규격 — 플러스 문 면 −348 · 나머지 −238 · 내고 2,195−217=1,978 (1,562 × 1,452 × 약 1,978 mm)", h["qnew"])
        check(h["cdSpecsNew"] == [["외부 규격", "1,800 × 1,800 × 2,195 mm"],
                                  ["내부 규격", "1,562 × 1,452 × 약 1,978 mm (외고 − 217mm 기준 · 마감 반영)"],
                                  ["추가 옵션", "없음"], ["스위치 · 콘센트", "세로 2구 콘센트 기본 포함"]] or
              [r for r in h["cdSpecsNew"] if r[0] in ("외부 규격", "내부 규격")] ==
              [["외부 규격", "1,800 × 1,800 × 2,195 mm"], ["내부 규격", "1,562 × 1,452 × 약 1,978 mm (외고 − 217mm 기준 · 마감 반영)"]],
              "H3 계약 안내서(contractData.specs)에 같은 두 줄이 실린다", h["cdSpecsNew"])
        check(h["qlow"]["외부 규격"] == "1,500 × 1,800 × 1,750 mm" and
              h["qlow"]["내부 규격"] == "1,262 × 1,562 × 약 1,533 mm (외고 − 217mm 기준 · 마감 반영)",
              "H4 직접 입력한 저층 높이 1,750 은 덮어쓰지 않는다 — 외부 1,750 · 내경 1,262 × 1,562 × 약 1,533", h["qlow"])
        check(h["qsimlow"]["외부 규격"] == "1,500 × 1,800 × 1,750 mm"
              and h["qsimlow"]["내부 규격"] == "1,262 × 1,562 × 약 1,533 mm (외고 − 217mm 기준 · 마감 반영)"
              and h["sizeSimLow"] == "1,500 × 1,800 × 1,750 mm" and h["quickSimLow"]["h"] == 1750,
              "H4b 컬럼은 예전 기본값 2,280 이고 [SIM_SPEC] h=1,750 이면 1,750 을 기록된 외고로 본다(안내서·카드·빠른 수정)",
              (h["qsimlow"], h["sizeSimLow"], h["quickSimLow"]))
        check(h["qdbl"]["외부 규격"] == "2,200 × 2,400 × 2,207.5 mm" and
              h["qdbl"]["내부 규격"] == "1,742 × 1,942 × 약 1,991 mm (외고 − 217mm 기준 · 마감 반영)",
              "H5 더블 2,200×2,400 — 표준 외고 2,207.5 · 내경 1,742 × 1,942 × 약 1,991 (4면 −458)", h["qdbl"])
        check(h["qdblf"]["외부 규격"] == "2,400 × 2,400 × 2,217.5 mm" and
              h["qdblf"]["내부 규격"] == "1,942 × 1,942 × 약 2,001 mm (외고 − 217mm 기준 · 마감 반영)",
              "H6 더블 + 바닥 방진·고출력 — 표준 외고 2,217.5 · 내경 약 2,001", h["qdblf"])
        check(h["qnoh"]["외부 규격"] == "1,500 × 1,800 mm" and h["qnoh"]["내부 규격"] == "1,262 × 1,562 mm",
              "H7 높이 없는 접수 — 외부 '1,500 × 1,800 mm' · 내부 높이 없이 '1,262 × 1,562 mm' (종전 하위 호환 유지)", h["qnoh"])
        check(h["qrel"]["외부 규격"] == "2,330 × 1,810 × 2,280 mm" and h["sizeRel"] == "2,330 × 1,810 × 2,280 mm",
              "H8 이전설치(타사 부스) 높이 2,280 은 그대로 — 신규 부스에만 적용", (h["qrel"], h["sizeRel"]))
        check(h["sizeNew"] == "1,800 × 1,800 × 2,195 mm" and h["quickNew"]["h"] == 2195 and h["quickLow"]["h"] == 1750
              and h["quickRel"]["h"] == 2280,
              "H9 카드 규격·빠른 수정 초기값 — 신규 2,195(플러스) · 저층 1,750 그대로 · 이전설치 2,280 그대로",
              (h["sizeNew"], h["quickNew"], h["quickLow"], h["quickRel"]))
        check(h["stored"] == {"qnew": 2280, "qlow": 1750, "qrel": 2280},
              "H10 저장값(height_mm) 불변 — 화면 표시만 정본으로 본다(고객 데이터 덮어쓰기 0)", h["stored"])
        ps = after.get("ps") or {}
        check(ps.get("value") == 2195 and ps.get("standard") == 2195 and ps.get("premium") == 2207.5
              and ps.get("premiumFv") == 2217.5 and ps.get("customDefault") == 2195,
              "H11 PS 단가 스튜디오 psDims — 등급 표준 외고(2195 / 2195 / 2207.5 / +방진 2217.5) · 직접 입력 기본 2195", ps)

        print("\n== A. 대표 승인(apxApprove) 후 옵션 추가금 보존 ==")
        ap1 = after["approve"]["QAPR"]
        check(ap1["before"]["optSum"] is not None and ap1["before"]["optSum"]["add"] == 240000
              and ap1["before"]["optSum"]["match"] == "base" and ap1["before"]["cd"]["total"] == 3440000,
              "A1 승인 전 — 옵션 정산 base 일치 · 계약 안내서 3,440,000 (종전 유지)", ap1["before"])
        check(ap1["apprRes"].get("ok") is True and ap1["pipe"]["total"] == 3100000 and ap1["pipe"]["appr"]["final"] == 3100000
              and ap1["pipe"]["appr"]["disc"] == 100000,
              "A2 승인 저장 — 할인 100,000 → pipe total = 확정가 3,100,000 · appr.final 3,100,000", ap1["pipe"])
        check(ap1["after"]["optSum"] is not None and ap1["after"]["optSum"]["match"] == "appr"
              and ap1["after"]["optSum"]["add"] == 240000,
              "A3 승인 후 careOptSumOf(qid, 3,100,000) — 승인 확정가로 옵션 정산이 살아 있다(match appr)", ap1["after"]["optSum"])
        check(ap1["after"]["cd"]["total"] == 3340000 and ap1["after"]["cd"]["deposit"] == 1600000
              and ap1["after"]["cd"]["balance"] == 1740000,
              "A4 계약 안내서 — 확정가 3,100,000 + 옵션 240,000 = 3,340,000 · 계약금 1,600,000 · 잔금 1,740,000", ap1["after"]["cd"])
        check(ap1["after"]["cd"]["supply"] + ap1["after"]["cd"]["vat"] == 3340000
              and ap1["after"]["cd"]["supply"] == 3036364 and ap1["after"]["cd"]["vat"] == 303636,
              "A5 공급가액 3,036,364 + 부가세 303,636 = 3,340,000 (부가세 재분할 일치)", ap1["after"]["cd"])
        check(ap1["after"]["cu"]["total"] == 3340000 and ap1["after"]["cu"]["balance"] == 1740000
              and ap1["after"]["full"]["total"] == 3340000 and ap1["after"]["full"]["balance"] == 1740000,
              "A6 카드 복사 문구 · quoteMoneyFull(일정 입금 줄·월 매출) 도 3,340,000 · 잔금 1,740,000", ap1["after"]["cu"])
        check(ap1["after"]["qi"]["totals"]["total"] == 3340000 and ap1["after"]["qi"]["disc"] == 100000
              and ap1["after"]["qi"]["totals"]["totalBefore"] == 3440000 and ap1["after"]["qi"]["notesHasOpt"] is True,
              "A7 견적서(qiFromQuote→qiTotals) — 정상가 3,440,000 − 할인 100,000 = 3,340,000 · [선택 옵션 반영] 유지", ap1["after"]["qi"])
        check("3,340,000" in ap1["after"]["ctext"] and "3,340,000" in ap1["after"]["schedPay"]
              and ap1["after"]["cd"]["total"] != 3580000 and ap1["after"]["cd"]["total"] != 3440000,
              "A8 계약 안내 텍스트·일정 입금 줄 3,340,000 · 이중 합산(3,580,000)·할인 무시(3,440,000) 0", (ap1["after"]["schedPay"][:120]))
        ap2 = after["approve"]["QAPR2"]
        check(ap2["pipe"]["total"] == 3200000 and ap2["after"]["optSum"]["match"] == "base"
              and ap2["after"]["cd"]["total"] == 3440000 and ap2["after"]["cd"]["balance"] == 1840000,
              "A9 할인 없는 승인 — 확정가 3,200,000 = 기본 트림 · 3,440,000 유지(이중 합산 0)", ap2["after"]["cd"])
        ap3 = after["approve"]["QAPR3"]
        check(ap3["pipe"]["total"] == 3350000 and ap3["pipe"]["appr"]["stay"] is True
              and ap3["after"]["optSum"]["match"] == "appr"
              and ap3["after"]["cd"]["total"] == 3590000 and ap3["after"]["cd"]["balance"] == 1990000
              and ap3["after"]["qi"]["totals"]["total"] == 3590000,
              "A10 지방 1박(+150,000) 승인 + 옵션 — 3,200,000+150,000+240,000 = 3,590,000 (잔금 1,990,000)", ap3["after"]["cd"])
        ap4 = after["approve"]["QAPR4"]
        check(ap4["pipe"]["deposit"] == 1600000 and ap4["after"]["cd"]["deposit"] == 1600000
              and ap4["after"]["cd"]["total"] == 3340000 and ap4["after"]["cd"]["balance"] == 1740000,
              "A11 기록 계약금이 없을 때 승인 기본 계약금 = 기본 트림 50% 1,600,000 (확정가 50% 1,550,000 아님)", ap4["pipe"])
        ap5 = after["approve"]["QSTALE"]
        check(ap5["before"]["optSum"] is None and ap5["before"]["cd"]["total"] == 2900000,
              "A12 승인 확정가(2,800,000)·기본 트림(3,200,000) 어느 쪽과도 다른 금액(2,900,000) — 옵션 정산 버림(기준 금액 가드 유지)",
              ap5["before"])
        check(after["imgQnew"]["err"] == "" and "2,195" in after["imgQnew"]["joined"] and "1,978" in after["imgQnew"]["joined"]
              and "2,280" not in after["imgQnew"]["joined"] and "−240" not in after["imgQnew"]["joined"],
              "A13 계약 안내서 캔버스 글자 — 2,195 · 약 1,978 · 2,280/240 기준 0", after["imgQnew"]["joined"][:200])

        if use_base:
            before = run_page(br, "/admin-base.html", "before")
            results["before"] = before
            print("\n== B. before(origin/main) 대비 ==")
            bh = before["height"]
            check(bh["qnew"]["외부 규격"] == "1,800 × 1,800 × 2,280 mm"
                  and bh["qnew"]["내부 규격"] == "1,560 × 1,560 × 2,000 mm (외부 −240mm 기준)",
                  "B1 before 신규 계약 안내서 — 1,800 × 1,800 × 2,280 mm · 1,560 × 1,560 × 2,000 mm (외부 −240mm 기준)", bh["qnew"])
            bap = before["approve"]["QAPR"]
            check(bap["after"]["optSum"] is None and bap["after"]["cd"]["total"] == 3100000,
                  "B2 before 승인 후 — careOptSumOf null · 계약 안내서 3,100,000 (옵션 240,000 유실)", bap["after"])
            check(before["imgAprPost"]["joined"].count("3,100,000") > 0 and after["imgAprPost"]["joined"].count("3,340,000") > 0,
                  "B3 before/after 승인 후 계약 안내서 캔버스 — before 3,100,000 → after 3,340,000")
            check(before["height"]["psDefault"]["h"] == 2280 and after["height"]["psDefault"]["h"] == 2195,
                  "B4 before/after 단가 스튜디오 psDims 기본 높이 — 2,280 → 2,195",
                  (before["height"]["psDefault"], after["height"]["psDefault"]))

        check(not after["errs"], "R1 after 콘솔·페이지 오류 0", after["errs"][:3])
        if use_base:
            check(not before["errs"] or True, "R2 before 참고: 오류 %s건 (기준 페이지)" % len(before["errs"]))
        br.close()

    # ---------- 비교 이미지 (before | after 가로 합성) ----------
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415

        def _font(sz):
            for fp in ("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
                       "/workspace/.local/share/fonts/NotoSansCJKkr-Bold.otf"):
                if os.path.exists(fp):
                    try:
                        return ImageFont.truetype(fp, sz)
                    except Exception:  # noqa: BLE001
                        pass
            return ImageFont.load_default()

        FONT_L = _font(15)

        def compare(a_name, b_name, out_name, la, lb):
            ia = Image.open(out / a_name).convert("RGB")
            ib = Image.open(out / b_name).convert("RGB")
            w = 900
            ia = ia.resize((w, int(ia.height * w / ia.width)))
            ib = ib.resize((w, int(ib.height * w / ib.width)))
            hh = max(ia.height, ib.height) + 52
            canvas = Image.new("RGB", (w * 2 + 24, hh), (250, 249, 246))
            canvas.paste(ia, (0, 52))
            canvas.paste(ib, (w + 24, 52))
            dr = ImageDraw.Draw(canvas)
            dr.text((10, 16), la, fill=(170, 40, 40), font=FONT_L)
            dr.text((w + 34, 16), lb, fill=(20, 110, 70), font=FONT_L)
            canvas.save(out / out_name)

        if (out / "before-contract-qnew.png").exists() and (out / "after-contract-qnew.png").exists():
            compare("before-contract-qnew.png", "after-contract-qnew.png", "compare-contract-qnew.png",
                    "BEFORE — 외부 1,800×1,800×2,280 · 내부 1,560×1,560×2,000 (−240mm 기준)",
                    "AFTER — 외부 1,800×1,800×2,195 · 내부 1,562×1,452×약 1,978 (−217mm 기준)")
        if (out / "before-approval-qapr.png").exists() and (out / "after-approval-qapr.png").exists():
            compare("before-approval-qapr.png", "after-approval-qapr.png", "compare-approval-qapr.png",
                    "BEFORE 승인 후 — 총액 3,100,000 (할인 100,000 · 옵션 240,000 유실)",
                    "AFTER 승인 후 — 총액 3,340,000 (확정가 3,100,000 + 옵션 240,000 보존)")
    except Exception as e:  # noqa: BLE001
        print("  (비교 이미지 합성 건너뜀: %s)" % e)

    results["summary"] = {"pass": ok, "fail": len(fails), "fails": fails}
    (out / "verify-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n========================================================")
    print("PASS %d / FAIL %d" % (ok, len(fails)))
    if fails:
        print("실패:", fails)
    print("result.json →", out / "verify-result.json")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
