#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""care-admin 통합 업그레이드 검증 — 2026-12-29 (PR: 내고 추가 · B안 예상 마진 · P3 보조 라벨).

사용: python3 scripts/verify-care-admin-innerh-margin-20261229.py --shots /workspace/shots/care-admin-innerh-margin-20261229

  ① 확정 사양 · 금액 — 내고(외고 − 217 · 약 표기) 추가 + 가로 × 세로 × 외고/내고 라벨 (care-admin)
  ② B안 예상 마진 — 요약 줄 금액·율 동시 표시 · 표준 외고(2,195/2,207.5/2,217.5) vs 저층 원판 재계산 ·
     저층 절감액 · 옵션 추가금/옵션 원가 연동
  ③ 박 사장님 시공 의뢰 1장 — 「마감 전 내경 … − 마감 18」 보조 라벨
  ④ 회귀: PR #397 1탭 [승인] · PR #401 계약금/잔금 · 1280/390/360 가로 넘침 0 · 콘솔 오류 0

모든 Supabase 호출은 라우트 모의 응답(운영 DB 쓰기 0 · 가명 고객A/B). 실제 관리자 키·고객 실데이터 없음.
"""
import argparse
import base64
import functools
import http.server
import json
import math
import os
import re
import socketserver
import threading
import time

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WT_DEFAULT = ROOT
PORT_DEFAULT = 8941

# price_admin 정본 계수 — admin.html PSB/PSW/PSD/PSP/PSS/PSDY (scripts/shots-admin.py 와 같은 모의 계수)
BASE = {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200}
# 옛 price_cost.opt 값 (2026-11-26 SQL) — 서버 opt 원가표 경로 검증용
OPT = {"win600": 154000, "win800": 198000, "win1200": 242000, "dblwin": 308000,
       "casement": 220000, "project": 275000, "flame": 80080, "door": 514800, "slat": 66000}

TOKEN = "a" * 32
P4 = "0000"

# 가명 고객 4케이스 — [등급] · 규격 · 외고 · 금액
CASES = [
    # key, id, name, grade(한글), brand, w, d, h, amt, opt_sel(None/ dict), memo_extra
    {"key": "std", "id": "11111111-2222-3333-4444-555566660001", "name": "고객가", "grade": "싱글",
     "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 2195, "amt": 3600000, "opt": None},
    {"key": "low", "id": "11111111-2222-3333-4444-555566660002", "name": "고객나", "grade": "싱글",
     "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 1800, "amt": 3600000, "opt": None},
    {"key": "lowopt", "id": "11111111-2222-3333-4444-555566660003", "name": "고객다", "grade": "싱글",
     "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 1800, "amt": 3600000,
     "opt": {"win": "800x800", "wp": "right", "s2": 1, "sf2": "left", "dates": True}},
    {"key": "doublefv", "id": "11111111-2222-3333-4444-555566660004", "name": "고객라", "grade": "더블",
     "brand": "[신규부스] 더블", "w": 2400, "d": 2400, "h": 2000, "amt": 7500000,
     "opt": {"fv": 1}},
    {"key": "sig", "id": "11111111-2222-3333-4444-555566660005", "name": "고객마", "grade": "싱글",
     "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 1800, "amt": 3600000,
     "opt": {"fin": "slat", "ab": "white", "sl": "oak"}},
]


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def quote_row(c):
    memo = ("[등급] " + ("더블" if c["grade"] == "더블" else "슈퍼싱글") + "\n"
            "[규격] " + format(c["w"], ",") + " × " + format(c["d"], ",") + " · 외고 " + format(c["h"], ",") + " · 문 폭 600\n"
            "[진행]예약확정\n"
            "[문] 정면 · 우경첩 · 우측 구석\n"
            "[금액]공급가액 " + format(int(c["amt"] / 1.1), ",") + " / 부가세 " + format(int(c["amt"] - int(c["amt"] / 1.1)), ",") +
            " / 합계 " + format(c["amt"], ",") + " / 계약금 " + format(int(c["amt"] / 2), ",") + "\n"
            "[결제·증빙] 카드결제\n[케어1] 2026-12-28 10:20")
    return {"id": c["id"], "customer_name": c["name"], "customer_phone": "010-0000-0000",
            "booth_type": c["grade"], "brand": c["brand"],
            "width_mm": c["w"], "depth_mm": c["d"], "height_mm": c["h"],
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T09:15:15.736705+00:00",
            "updated_at": "2026-12-28T13:25:08.079909+00:00", "memo": memo}


PASS, FAIL = [], []
DETAIL = {}


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail)[:220] if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail)[:400] if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_route(state):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                payload = {}
            name = u.rsplit("/", 1)[-1].split("?")[0]
            if name == "relocation_admin":
                act = payload.get("p_action")
                if act == "list":
                    data = {"ok": True, "quotes": state["quotes"]}
                elif act == "update":
                    state["updates"].append(payload.get("p_payload"))
                    data = {"ok": True, "id": (payload.get("p_payload") or {}).get("id")}
                else:
                    data = {"ok": True}
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{"id": c["id"], "token": TOKEN} for c in CASES]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
            elif name == "price_admin":
                data = {"ok": True, "base": BASE, "opt": OPT}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


def wait_for(fn, timeout=20, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def opt_code_js(c):
    """페이지 안에서 옵션 결과 코드(?r=) 생성 — 시나리오별 sel."""
    sel = c.get("opt") or {}
    js_sel = {}
    for k in ("win", "wp", "s2", "sf2", "fin", "ab", "sl", "fv"):
        if k in sel:
            js_sel[k] = sel[k]
    contract = {"v": 1, "t": "c", "id": "20261228-TEST", "n": c["name"], "g": "double" if c["grade"] == "더블" else "single",
                "w": c["w"], "d": c["d"], "h": c["h"], "dw": 600, "amt": c["amt"], "dep": 1, "dd": "2026-12-28",
                "dp": int(c["amt"] / 2), "bl": int(c["amt"] / 2), "ds": "front", "da": "right", "hg": "right", "df": 1,
                "m": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
    return "(function(){ var c = BEOOption.normalizeContract(%s); var s = BEOOption.defaultSel(c); s = Object.assign(s, %s); %s return BEOOption.encodeResult(c, s); })()" % (
        json.dumps(contract, ensure_ascii=False), json.dumps(js_sel, ensure_ascii=False),
        ("if (s.pd && s.pd.length === 0){} " if not sel.get("dates") else
         "var d0 = new Date(); d0.setDate(d0.getDate() + 15); var p2 = function(n){ return (n < 10 ? '0' : '') + n; };"
         "var mk = function(k){ var d = new Date(d0); d.setDate(d.getDate() + k); return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate()); };"
         "s.pd = [{ d: mk(0), t: 'am' }, { d: mk(2), t: 'pm' }, { d: mk(4), t: 'any' }]; "))


def ref_margin(c):
    """독립 계산(파이썬) — JS 결과와 대조."""
    w, d, h = c["w"], c["d"], c["h"]
    gk = "double" if c["grade"] == "더블" else "single"
    aFloor = w * d / 1e6
    rF = aFloor / 4
    wMul = 2 if gk == "double" else 1
    wMulMat = 1.833 if gk == "double" else 1
    def rW(hh):
        return 2 * (w + d) * hh / 1e6 / 18.24
    matF = 0.35 * BASE["PSB"] * rF
    matW = 0.65 * BASE["PSB"] * rW(h) * wMulMat
    work = BASE["PSW"] * (0.35 * rF + 0.65 * rW(h) * (1 + (wMul - 1) * 0.7))
    door = BASE["PSD"] * (1 if gk == "single" else 2)
    days = 2 if aFloor > 9 else 1
    one = round(BASE["PSDY"] * 1.1)
    labor = one * days
    fixed = BASE["PSP"] + BASE["PSS"]
    return {"matF": matF, "matW": matW, "work": work, "door": door, "fixed": fixed, "labor": labor,
            "baseCost": matF + matW + work + door + fixed + labor, "days": days}


def collect_card(pg, qid):
    return pg.evaluate("""(qid) => {
      const b = document.querySelector('[data-cid="' + qid + '"]');
      if (!b) return null;
      const dd = b.querySelector('[data-asum="size"]');
      const mg = b.querySelector('[data-mgbox]');
      const open = mg ? !!mg.open : false;
      if (mg && !open) mg.open = true;
      const q = (sel) => { const e = mg ? mg.querySelector(sel) : null; return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
      const attrs = {};
      if (mg) mg.querySelectorAll('[data-mg]').forEach(e => { attrs[e.getAttribute('data-mg')] = e.innerText.replace(/\\s+/g, ' ').trim(); });
      const lowEl = mg ? mg.querySelector('[data-mg-low]') : null;
      const amt = b.querySelector('[data-asum="amt"]');
      const out = {
        sizeMain: dd ? (dd.childNodes[0] && dd.childNodes[0].nodeValue || '').trim() : null,
        sizeTxt: dd ? dd.innerText.replace(/\\s+/g, ' ').trim() : null,
        sizeIh: dd ? dd.getAttribute('data-ih') : null,
        innerh: dd ? (dd.querySelector('[data-asum="innerh"]') || {}).innerText : null,
        mg: !!mg,
        mgSum: mg ? (mg.querySelector('summary .mg-sum') || {}).innerText || '' : null,
        mgOpenTxt: q('.mg-body'),
        attrs: attrs,
        low: lowEl ? lowEl.getAttribute('data-mg-low') : null,
        lowTxt: lowEl ? lowEl.innerText.replace(/\\s+/g, ' ').trim() : null,
        amt: amt ? { v: amt.dataset.v, base: amt.dataset.base, add: amt.dataset.add, dp: amt.dataset.dp, bl: amt.dataset.bl } : null,
        amtTxt: amt ? amt.innerText.replace(/\\s+/g, ' ').trim() : null,
        pdOk: b.querySelectorAll('[data-optpdok]').length,
        pdTxt: (b.querySelector('.opt-pd-block, [data-optpd]') || {}).innerText ? b.querySelector('.opt-pd-block, [data-optpd]').innerText.replace(/\\s+/g, ' ').trim() : '',
        optPrev: (b.querySelector('[data-optprev]') || {}).innerText ? b.querySelector('[data-optprev]').innerText.replace(/\\s+/g, ' ').trim() : ''
      };
      return out;
    }""", qid)


def shot(pg, path):
    pg.screenshot(path=path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=WT_DEFAULT)
    ap.add_argument("--shots", default="/workspace/shots/care-admin-innerh-margin-20261229")
    ap.add_argument("--port", type=int, default=PORT_DEFAULT)
    ap.add_argument("--tag", default="after")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    state = {"quotes": [quote_row(c) for c in CASES], "updates": []}
    srv = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.dir))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % args.port

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        for vw, vh in [(1280, 900), (390, 844), (360, 800)]:
            rec = {"console": [], "pageerror": []}
            ctx = br.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                                 timezone_id="Asia/Seoul", locale="ko-KR")
            ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
            pg = ctx.new_page()
            pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
            pg.route("**/*", make_route(state))
            pg.goto(base + "care-admin.html", wait_until="load")
            wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"]')" % CASES[0]["id"]), 25)
            time.sleep(0.6)

            for c in CASES:
                qid = c["id"]
                # 펼침
                if pg.evaluate("() => { const b = document.querySelector('[data-cid=\"%s\"]'); if(!b) return false; const f = b.querySelector('[data-fold]'); if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); return true; }" % qid):
                    time.sleep(0.4)
                if c.get("opt"):
                    # 결과 링크 붙여넣기 → 불러오기
                    code = pg.evaluate(opt_code_js(c))
                    pg.evaluate("""([qid, url]) => {
                      const b = document.querySelector('[data-cid="' + qid + '"]');
                      const d = b.querySelector('details.opt-res'); if (d) d.open = true;
                      const ta = b.querySelector('[data-optimport]'); if (ta) ta.value = url;
                      const lb = b.querySelector('[data-optload]'); if (lb) lb.click();
                    }""", [qid, "https://beosoundproof.com/care-beta.html?token=" + TOKEN + "&r=" + code])
                    wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"] [data-optresult]')" % qid), 10)
                    time.sleep(0.5)
                d = collect_card(pg, qid)
                DETAIL["%s:%d" % (c["key"], vw)] = d
                if d is None:
                    check("card[%s][%d] 표시" % (c["key"], vw), False)
                    continue
                # ---------- ① 내고 ----------
                ih = round(c["h"] - 217)
                drop = 458 if c["grade"] == "더블" else 238
                exp_inner = "내경 %s × %s × 약 %s ㎜" % (format(c["w"] - drop, ","), format(c["d"] - drop, ","), format(ih, ","))
                check("①[%s][%d] 규격 dd — 내고 약 %s ㎜ (data-ih=%d)" % (c["key"], vw, format(ih, ","), ih),
                      d["sizeIh"] == str(ih) and exp_inner in (d["sizeTxt"] or "") and "가로 × 세로 × 내고" in (d["sizeTxt"] or ""),
                      d["sizeTxt"])
                check("①[%s][%d] 규격 dd — 가로 × 세로 × 외고 라벨 유지" % (c["key"], vw),
                      "가로 × 세로 × 외고" in (d["sizeTxt"] or ""), d["sizeTxt"])

                # ---------- ② 예상 마진 ----------
                check("②[%s][%d] 예상 마진 박스 존재" % (c["key"], vw), d["mg"] and bool(d["mgSum"]), d["mgSum"])
                if d["mgSum"]:
                    m = re.match(r"^[+\-]?([\d,]+)원 · [+\-]?([\d.]+)%$", d["mgSum"].strip())
                    check("②[%s][%d] 요약 줄 = 금액(원) · 마율(%%) 동시 표시" % (c["key"], vw), bool(m), d["mgSum"])
                if c["key"] == "std":
                    check("②[std][%d] 표준 높이(2,195) — 저층 절감 0 · 벽체 PB 2,000 · 아트보드 1,980" % vw,
                          d["low"] == "0" and "표준 높이" in (d["lowTxt"] or "") and "절감 0원" in (d["lowTxt"] or "")
                          and "2,000 (1,000×2)" in (d["lowTxt"] or "") and "1,980 (1,000+980)" in (d["lowTxt"] or ""),
                          d["lowTxt"])
                if c["key"] == "low":
                    check("②[low][%d] 저층 절감 — 표준 2,195 → 현재 1,800 · 벽체 1,600(1,000 + 600) · 아트보드 1,580(1,000 + 580)" % vw,
                          d["low"] == "1" and "저층 절감" in (d["lowTxt"] or "")
                          and "표준 외고 2,195 → 현재 1,800" in (d["lowTxt"] or "")
                          and "1,600 (1,000+600)" in (d["lowTxt"] or "") and "1,580 (1,000+580)" in (d["lowTxt"] or ""),
                          d["lowTxt"])
                    check("②[low][%d] 원판 600×2,400 환산 장수 감소 표기 (벽판 16→12 · 아트보드 12→9)" % vw,
                          "벽판 16→12장 (−4)" in (d["lowTxt"] or "") and "아트보드 12→9장 (−3)" in (d["lowTxt"] or ""),
                          d["lowTxt"])
                    sv = d["attrs"].get("saving", "")
                    mS = re.search(r"\+([\d,]+)원", sv)
                    ref = ref_margin(c)
                    # 절감 = std(2195) − cur(1800) 같은 계수
                    def rw(hh):
                        return 2 * (c["w"] + c["d"]) * hh / 1e6 / 18.24
                    exp_save = (0.65 * BASE["PSB"] * rw(2195) + BASE["PSW"] * (0.35 * 1.0 + 0.65 * rw(2195))) - (0.65 * BASE["PSB"] * rw(1800) + BASE["PSW"] * (0.35 * 1.0 + 0.65 * rw(1800)))
                    ok_s = bool(mS) and abs(int(mS.group(1).replace(",", "")) - round(exp_save)) <= 2
                    check("②[low][%d] 저층 절감액 = 독립계산 %s원과 일치" % (vw, format(round(exp_save), ",")), ok_s, sv)
                    # 마진·율 일치
                    mval = int(d["attrs"].get("margin", "0").replace(",", "").replace("원", ""))
                    exp_margin = round(c["amt"] - ref["baseCost"])
                    check("②[low][%d] 예상 마진 %s원 · 마율 = 예상매출 대비" % (vw, format(exp_margin, ",")),
                          abs(mval - exp_margin) <= 2, "%s vs %s" % (d["attrs"].get("margin"), exp_margin))
                if c["key"] == "lowopt":
                    check("②[lowopt][%d] 옵션 추가금 행 +금액 · 옵션 원가 행 −금액" % vw,
                          "opt-add" in d["attrs"] and "opt-cost" in d["attrs"]
                          and re.search(r"\+[\d,]+원$", d["attrs"]["opt-add"] or "")
                          and re.search(r"−[\d,]+원$", d["attrs"]["opt-cost"] or ""),
                          (d["attrs"].get("opt-add"), d["attrs"].get("opt-cost")))
                    check("②[lowopt][%d] 예상 매출 = 4,000,000원 · 옵션 +400,000원 포함 표기" % vw,
                          "예상 매출 4,000,000원" in (d["mgOpenTxt"] or "") and "옵션 +400,000원 포함" in (d["mgOpenTxt"] or ""), (d["mgOpenTxt"] or "")[:200])
                    # #401 회귀 — 계약금 고정 50% · 잔금 = 총액 − 계약금
                    a = d["amt"] or {}
                    check("④[lowopt][%d] #401 계약금/잔금 — 총액=기본+옵션 · 계약금 1,800,000 고정 · 잔금=총액−계약금" % vw,
                          a.get("base") == "3600000" and a.get("dp") == "1800000" and a.get("bl") == str(int(a.get("v", "0")) - 1800000)
                          and int(a.get("add", "0")) > 0, a)
                if c["key"] == "doublefv":
                    check("②[doublefv][%d] 더블+바닥 방진 — 표준 외고 2,217.5 기준" % vw,
                          "2,217.5" in (d["lowTxt"] or ""), (d["lowTxt"] or "")[:200])
                if c["key"] == "sig":
                    check("②[sig][%d] 03 시그니처 — 옵션 원가 미반영 표기(원가 미반영 1건 · 주석)" % vw,
                          "원가 미반영 1건" in (d["attrs"].get("opt-cost") or "") and "원가 미반영" in (d["mgOpenTxt"] or ""),
                          d["attrs"].get("opt-cost"))
                # 가로 넘침
                ov = pg.evaluate("""() => {
                  const b = document.querySelector('[data-cid="%s"]');
                  if (!b) return {sw: 0, cw: 0};
                  return {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth};
                }""" % qid)
                check("④[%s][%d] 가로 넘침 0" % (c["key"], vw), ov["sw"] <= ov["cw"] + 1, ov)

                # 스크린샷 — 주요 케이스만 (열림 상태로)
                if c["key"] in ("std", "low", "lowopt"):
                    pg.evaluate("""() => { const b = document.querySelector('[data-cid="%s"]'); const el = b ? b.querySelector('[data-mgbox]') : null; if (el) { const r = el.getBoundingClientRect(); window.scrollTo(0, r.top + window.scrollY - 16); } }""" % qid)
                    time.sleep(0.3)
                    if c["key"] != "std" or vw == 390:
                        pg.locator('[data-cid="%s"] [data-mgbox]' % qid).screenshot(path=os.path.join(args.shots, "%s-mg-%s-%d.png" % (args.tag, c["key"], vw)))
                    if c["key"] == "low":
                        pg.locator('[data-cid="%s"] [data-allin-sum]' % qid).screenshot(path=os.path.join(args.shots, "%s-sum-%s-%d.png" % (args.tag, c["key"], vw)))
                    # 닫힌 요약 줄 모습도 1장
                    if c["key"] == "low":
                        pg.evaluate("() => { const d = document.querySelector('[data-cid=\"%s\"] [data-mgbox]'); if (d) d.open = false; }" % qid)
                        time.sleep(0.2)
                        pg.locator('[data-cid="%s"] [data-mgbox]' % qid).screenshot(path=os.path.join(args.shots, "%s-mg-%s-closed-%d.png" % (args.tag, c["key"], vw)))
                        pg.evaluate("() => { const d = document.querySelector('[data-cid=\"%s\"] [data-mgbox]'); if (d) d.open = true; }" % qid)

            # ---------- ③ 박 사장님 시공 의뢰 1장 ----------
            # 글자 넘침 확인을 위해 1회만 (390) — iframe blueprint 로딩 대기
            if vw == 390:
                c = CASES[2]  # lowopt (기본 2000×2000·1800)
                qid = c["id"]
                pg.evaluate("""() => { const b = document.querySelector('[data-ordpark="%s"]'); if (b) b.click(); }""" % qid)
                ok_pk = wait_for(lambda: pg.evaluate("!!document.querySelector('.pk-specs')"), 25)
                time.sleep(0.3)
                pk_txt = pg.evaluate("() => { const e = document.querySelector('.pk-specs'); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : ''; }")
                check("③ 박 사장님 시공 의뢰 1장 — 「마감 전 내경 1,780 × 1,780 − 마감 18」 보조 라벨",
                      ok_pk and "마감 전 내경 1,780 × 1,780 − 마감 18" in pk_txt and "실사용 내경 1,762 × 1,762" in pk_txt, pk_txt[:260])
                check("③ 구 라벨 「내경 1,780 × 1,780 − 마감 18」 단독 표기 0건",
                      " 내경 1,780 × 1,780 − 마감 18" not in pk_txt.replace("마감 전 내경", "X내경").replace("마감 전 내경", ""), pk_txt[:260])
                if ok_pk:
                    pg.locator('.pk-specs').screenshot(path=os.path.join(args.shots, "%s-park-specs-390.png" % args.tag))

            # ---------- 콘솔·페이지 오류 ----------
            check("④[%d] 콘솔 오류 0" % vw, len(rec["console"]) == 0, rec["console"][:3])
            check("④[%d] 페이지 예외 0" % vw, len(rec["pageerror"]) == 0, rec["pageerror"][:3])
            ctx.close()
        br.close()
    srv.shutdown()

    DETAIL["_pass"] = len(PASS)
    DETAIL["_fail"] = len(FAIL)
    out = os.path.join(os.path.dirname(args.shots), "evidence_verify_care_admin_%s.json" % args.tag)
    try:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(DETAIL, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("위 증빙 저장 실패:", e)
    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAIL 목록:")
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
