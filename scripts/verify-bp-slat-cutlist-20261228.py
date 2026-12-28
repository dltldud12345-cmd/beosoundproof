#!/usr/bin/env python3
"""blueprint.html — 라인타공 600×2,400×9T 장수·분할 재단표 자동 연동 검증 (2026-12-28)

01 스탠다드 / 02 투톤 / 03 시그니처 트림별로 실사용 내경(아트보드 9T 양쪽 18 공제) 기준
600×2,400×9T 라인타공 필요 장수와 분할 재단을 자동 계산하는지 검사한다.

  Case 1  1,300×2,000×1,800 단일 · 01 스탠다드 (lf=back / lf=left)
          뒷면 1,062 → 600 + 462 · 2장 / 좌측면 1,762 → 600 + 600 + 562 · 3장 · 높이 1,585(내부 마감)
  Case 2  1,300×2,000×1,800 단일 · 03 시그니처
          앞면 문 602 공제 → 460 (1) · 뒷면 600+462 (2) · 좌·우 1,762 → 600+600+562 (3+3)
          총 9조각 → 원판 600×2,400 최소 ceil(9/3)=3장 (남는 조각 0) · 상단 아트보드 1,585 − 800 = 785
          B&B 발주표: '785쪽 면치기 (상단 아트보드 · 내경 1585 − 800)' + '라인타공 600×2,400 (…) : 3장'
  Case 2b 2,000×2,000×2,195 단일 · 03 시그니처
          총 11조각 → 4장 · 남는 조각 1 · 상단 아트보드 1,980 − 800 = 1,180 · 문위틀 693×189
  Case 3  2,000×2,000×2,195 단일 · 02 투톤 (low=진그레이)
          상단 연베이지 / 하단 진그레이 — B&B 발주표 색 분리(상단 8개 · 하단 8개) + 포인트 1면 1,762 → 3장
  Case 4  ?client=1 고객 클린 모드 — 재단표·발주 장수·트림 제어판 100% 비노출 (DOM/화면 모두)
  UI      #finTrim · #bbLow 선택 → URL(fin·low) · localStorage · 새로고침 복원
  Low     외고 1,750 / 1,600 — 하단 800 고정 · 상단 = 내경 − 800 (음수·오버 0)
  Reg     check-copy-guard.py --strict 0건 (기본) · --regression 이면 check-blueprint.py 810조합

실행:
    python3 scripts/verify-bp-slat-cutlist-20261228.py --shots /workspace/shots/bp-slat-cutlist-20261228
    python3 scripts/verify-bp-slat-cutlist-20261228.py --regression          # 810조합 회귀까지 (오래 걸림)
"""
import argparse
import json
import os
import subprocess
import sys
from urllib.parse import quote

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit("playwright 가 필요합니다:  pip install playwright && playwright install chromium")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_URL = "file://" + os.path.join(ROOT, "blueprint.html")
SHOTS_DEFAULT = "/workspace/shots/bp-slat-cutlist-20261228"
SITE = quote("고객A현장")
CHACOL = quote("진그레이")

STUB_JS = """
(function(){
  try { localStorage.setItem('beo_relocation_admin_key', 'localtest'); } catch(e){}
  window.fetch = function(url, opt){
    return Promise.resolve({ ok: true, status: 200, text: function(){
      return Promise.resolve('{"ok":true,"quotes":[]}'); } });
  };
})();
"""

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))


PROBE_JS = r"""
() => {
  const m = window.__bp, inp = m.inp;
  const sp = window.__beo.slatPlan(m, inp);
  const b = window.__beo.bnbOrder(m, inp);
  const card = document.querySelector('[data-slat]');
  const bnb = document.querySelector('[data-bnb]');
  const kv = {};
  document.querySelectorAll('.bnb-side .bnb-kv').forEach(r=>{
    const k = (r.querySelector('span')||{}).textContent || '';
    const v = (r.querySelector('b')||{}).textContent || '';
    kv[k.trim()] = v.trim();
  });
  const rectOf = sel => { const el = document.querySelector(sel); if(!el) return null;
    const r = el.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height)}; };
  return {
    search: location.search,
    finSel: document.querySelector('#finTrim') ? document.querySelector('#finTrim').value : null,
    lowSel: document.querySelector('#bbLow') ? document.querySelector('#bbLow').value : null,
    lowRowDisplay: document.querySelector('#bbLowRow') ? document.querySelector('#bbLowRow').style.display : null,
    trimNote: document.querySelector('#trimNote') ? document.querySelector('#trimNote').innerText : null,
    fin: m.inp.fin, bbColor: m.inp.bbColor, bbLow: m.inp.bbLow, slatColor: m.inp.slatColor,
    artH: m.artH, artW: m.clearW - 18, artD: m.clearD - 18, clearW: m.clearW, clearD: m.clearD,
    dw: m.dw, doorSide: m.doorSide, lineFace: m.lineFace,
    sp: { fin: sp.fin, finName: sp.finName, mode: sp.mode, artH: sp.artH, lowerH: sp.lowerH, upperH: sp.upperH,
          sheets: sp.sheets, totalPieces: sp.totalPieces, perSheet: sp.perSheet,
          leftoverPieces: sp.leftoverPieces, wasteMm: sp.wasteMm, faceName: sp.faceName, pieces: sp.pieces,
          faces: sp.faces.map(f=>({k:f.k, name:f.name, width:f.width, isDoor:f.isDoor,
                                   deduct:f.deduct, run:f.run, pieces:f.pieces, count:f.count})) },
    bnb: { text: b.text, groups: b.groups.map(g=>({header:g.header, rows:g.rows})), fin: b.fin,
           lowColor: b.lowColor, colorLine: b.colorLine, lowN: b.lowN, upN: b.upN,
           upH: b.upH, lowH: b.lowH, artH: b.artH },
    kv,
    cardText: card ? card.innerText : null,
    cardFin: card ? card.getAttribute('data-slat-fin') : null,
    bnbText: (document.querySelector('[data-bnb-preview]')||{}).textContent || null,
    bnbHead: (document.querySelector('[data-bnb] .bnb-head .hint')||{}).textContent || null,
    parkText: (document.querySelector('[data-slat-park]')||{}).innerText || null,
    pageText: document.body.innerText,
    pageHiddenText: Array.from(document.querySelectorAll('.ref-group.closed .ref-body')).map(e=>e.innerText).join('\n'),
    panelDisplay: getComputedStyle(document.querySelector('#panel')).display,
    finRect: rectOf('#finTrim'),
    slatRect: rectOf('[data-slat]'),
    bnbRect: rectOf('[data-bnb]'),
    clientMode: document.documentElement.classList.contains('client-mode'),
    clientSvg: !!document.querySelector('svg[data-bp-client-sheet]'),
    sheetWraps: document.querySelectorAll('#sheets .sheet-wrap').length,
    stored: (()=>{ try { return JSON.parse(localStorage.getItem('beo-blueprint') || 'null'); } catch(e){ return null; } })(),
    errors: window.__bpErrors || []
  };
}
"""


def new_page(browser, vw=1440, vh=1000):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    pg = ctx.new_page()
    pg.add_init_script(STUB_JS)
    rec = {"console": [], "pageerror": []}
    pg.on("console", lambda m: rec["console"].append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)))
    return ctx, pg, rec


def goto(pg, qs, wait=1300):
    pg.goto(FILE_URL + "?" + qs, wait_until="load")
    pg.wait_for_timeout(wait)
    return pg.evaluate(PROBE_JS)


def open_acc(pg, ids):
    pg.evaluate("""(ids) => {
      document.querySelectorAll('.ref-group').forEach(g=>{
        if(ids.indexOf(g.dataset.acc) >= 0 && g.classList.contains('closed')) g.querySelector('.ref-toggle').click();
      });
    }""", list(ids))
    pg.wait_for_timeout(250)
    return pg.evaluate(PROBE_JS)


def base_qs(w=1300, d=2000, h=1800, dw=600, gr="single", lf="back", fin=None, low=None, extra=""):
    q = ["w=%d" % w, "d=%d" % d, "h=%d" % h, "dw=%d" % dw, "gr=%s" % gr,
         "ds=front", "da=center", "hg=right", "lf=%s" % lf, "site=" + SITE]
    if fin:
        q.append("fin=" + fin)
    if low:
        q.append("low=" + low)
    if extra:
        q.append(extra)
    return "&".join(q)


def group_by(rs, header):
    return next((g for g in rs["bnb"]["groups"] if g["header"] == header), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--regression", action="store_true", help="check-blueprint.py 810조합 회귀까지 실행")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    # ---------- 0) 정적 회귀 — copy-guard --strict 0건 ----------
    cg = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--strict"],
                        cwd=ROOT, capture_output=True, text=True)
    check("V0 check-copy-guard.py --strict — 검출 0건 (exit 0)",
          cg.returncode == 0 and "검출 0건" in (cg.stdout + cg.stderr),
          (cg.stdout + cg.stderr).strip().splitlines()[-1] if (cg.stdout + cg.stderr).strip() else "")

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox"])

        # ================= Case 1 — 01 스탠다드 =================
        print("\n[Case 1] 1,300×2,000×1,800 단일 · 01 스탠다드 — 포인트 1면 장수·분할")
        for tag, lf, exp_face, exp_pieces, exp_sheets in [
            ("뒷면", "back", "뒷면", [600, 462], 2),
            ("좌측면", "left", "좌측면", [600, 600, 562], 3),
        ]:
            ctx, pg, rec = new_page(br)
            r = goto(pg, base_qs(lf=lf, fin="off"))
            r = open_acc(pg, ["bnb", "slat", "park"])
            sp = r["sp"]
            check("C1[%s] fin=off · 01 스탠다드 인식" % tag,
                  r["fin"] == "off" and r["finSel"] == "off" and sp["fin"] == "off" and sp["finName"] == "01 스탠다드",
                  "fin=%s finSel=%s name=%s" % (r["fin"], r["finSel"], sp["finName"]))
            face_w = 1062 if lf == "back" else 1762
            check("C1[%s] 내경 높이 1585 · 실사용 내경 폭 %d" % (tag, face_w),
                  sp["artH"] == 1585 and sp["mode"] == "single" and sp["faceName"] == exp_face
                  and sp["faces"][0]["width"] == face_w,
                  json.dumps({"artH": sp["artH"], "faceName": sp["faceName"], "width": sp["faces"][0]["width"]}, ensure_ascii=False))
            check("C1[%s] 분할 %s · 조각 %d · 원판 %d장 (높이 1,585 기준)" % (
                    tag, " + ".join(map(str, exp_pieces)), len(exp_pieces), exp_sheets),
                  sp["pieces"] == exp_pieces and sp["totalPieces"] == len(exp_pieces)
                  and sp["sheets"] == exp_sheets and sp["perSheet"] == 1 and sp["wasteMm"] == 815,
                  json.dumps({"pieces": sp["pieces"], "sheets": sp["sheets"], "wasteMm": sp["wasteMm"]}, ensure_ascii=False))
            check("C1[%s] 재단표 카드 — 분할·장수 표시" % tag,
                  r["cardFin"] == "off" and (" + ".join(map(str, exp_pieces)) in (r["cardText"] or ""))
                  and ("%d장" % exp_sheets in (r["cardText"] or "")) and ("01 스탠다드" in (r["cardText"] or "")),
                  (r["cardText"] or "").replace("\n", " ")[:130])
            bt = r["bnb"]["text"]
            check("C1[%s] B&B 발주 문구 — '라인타공 600×2,400 (…) : %d장' + 분할 요약" % (tag, exp_sheets),
                  ("라인타공 600×2,400 (내추럴 오크) : %d장" % exp_sheets) in bt
                  and ("%s %d → %s (%d조각) · 높이 1585" % (exp_face, 1762 if lf == "left" else 1062,
                                                          " + ".join(map(str, exp_pieces)), len(exp_pieces))) in bt,
                  bt.splitlines()[-8:])
            check("C1[%s] 기존 B&B 아트보드 산출 유지 (하단 1,000 + 상단 585)" % tag,
                  group_by(r, "1000쪽 면치기 (하단 1,000)") is not None
                  and group_by(r, "585쪽 면치기 (상단 · 절단 Δ395)") is not None
                  and "상단 연베이지 / 하단" not in bt,
                  [g["header"] for g in r["bnb"]["groups"]])
            check("C1[%s] B&B 정보칸 라인타공 %d장" % (tag, exp_sheets),
                  r["kv"].get("라인타공 600×2,400") == "내추럴 오크 · %d장 · %s 1면" % (exp_sheets, exp_face),
                  r["kv"].get("라인타공 600×2,400"))
            check("C1[%s] 콘솔·페이지 오류 0" % tag, not rec["console"] and not rec["pageerror"] and not r["errors"],
                  rec["console"][:2] + rec["pageerror"][:2])
            ctx.close()

        # ================= Case 2 — 03 시그니처 (1,300×2,000×1,800) =================
        print("\n[Case 2] 1,300×2,000×1,800 단일 · 03 시그니처 — 4면 분할 + ceil(조각/3) + 상단 내경−800")
        ctx, pg, rec = new_page(br)
        r = goto(pg, base_qs(fin="slat"))
        r = open_acc(pg, ["bnb", "slat", "park"])
        sp = r["sp"]
        exp_faces = [
            {"name": "앞면", "width": 1062, "deduct": 602, "run": 460, "pieces": [460]},
            {"name": "뒷면", "width": 1062, "deduct": 0, "run": 1062, "pieces": [600, 462]},
            {"name": "좌측면", "width": 1762, "deduct": 0, "run": 1762, "pieces": [600, 600, 562]},
            {"name": "우측면", "width": 1762, "deduct": 0, "run": 1762, "pieces": [600, 600, 562]},
        ]
        check("C2[03 시그니처] 하단 800 · 상단 785 (내경 1,585 − 800) · 모드 all",
              sp["fin"] == "slat" and sp["mode"] == "all" and sp["artH"] == 1585
              and sp["lowerH"] == 800 and sp["upperH"] == 785 and r["finSel"] == "slat",
              json.dumps({"artH": sp["artH"], "lowerH": sp["lowerH"], "upperH": sp["upperH"]}, ensure_ascii=False))
        for i, ef in enumerate(exp_faces):
            got = sp["faces"][i]
            check("C2 각 면 분할 — %s: %d%s → %s (%d조각)" % (
                    ef["name"], ef["width"], (" − 문 %d = %d" % (ef["deduct"], ef["run"])) if ef["deduct"] else "",
                    " + ".join(map(str, ef["pieces"])), len(ef["pieces"])),
                  got["name"] == ef["name"] and got["width"] == ef["width"] and got["deduct"] == ef["deduct"]
                  and got["run"] == ef["run"] and got["pieces"] == ef["pieces"] and got["count"] == len(ef["pieces"]),
                  json.dumps(got, ensure_ascii=False))
        check("C2 총 조각 9 · 600×800 3조각/판(로스 0) · 원판 최소 ceil(9/3)=3장 · 남는 조각 0",
              sp["totalPieces"] == 9 and sp["perSheet"] == 3 and sp["sheets"] == 3
              and sp["leftoverPieces"] == 0 and sp["wasteMm"] == 0,
              json.dumps({k: sp[k] for k in ("totalPieces", "perSheet", "sheets", "leftoverPieces", "wasteMm")}))
        ct = r["cardText"] or ""
        check("C2 재단표 카드 — 3장 · 9조각 · 남는 조각 0 · 800 + 785 · 4면 분할표",
              all(s in ct for s in ["3장", "9조각", "남는 조각 0", "800 + 785", "1,062", "1,762", "600 + 600 + 562",
                                     "문 602 공제 → 460", "460", "600 + 462", "4면 합계"]),
              ct.replace("\n", " ")[:170])
        bt = r["bnb"]["text"]
        check("C2 B&B 발주 문구 — 상단 아트보드 785 한 줄 (1,000/585 2분할 제거)",
              ("785쪽 면치기 (상단 아트보드 · 내경 1585 − 800)") in bt
              and "1000쪽 면치기" not in bt and "585쪽 면치기" not in bt
              and "785*478 1개" in bt and "785*600 3개" in bt,
              [g["header"] for g in r["bnb"]["groups"]])
        check("C2 B&B 발주 문구 — '라인타공 600×2,400 (내추럴 오크) : 3장' + 4면 분할 요약 + 상단 아트보드 785",
              ("라인타공 600×2,400 (내추럴 오크) : 3장") in bt
              and "하단 세로결 800 · 600×800 3조각/판(로스 0) · 총 9조각 → 원판 3장 · 남는 조각 0" in bt
              and "앞면 1062 − 문 602 = 460 → 460 (1조각)" in bt
              and "뒷면 1062 → 600 + 462 (2조각)" in bt
              and "좌측면 1762 → 600 + 600 + 562 (3조각)" in bt
              and "우측면 1762 → 600 + 600 + 562 (3조각)" in bt
              and "상단 아트보드 785 (내경 1585 − 800) · 4면" in bt,
              bt.splitlines()[-9:])
        check("C2 B&B 정보칸 — 상단 아트보드 785 · 발주 면 4면 · 라인타공 3장",
              r["kv"].get("상단 아트보드 높이") == "785 (내경 1585 − 800)"
              and r["kv"].get("발주 면") == "4면 상단 아트보드 + 천장"
              and r["kv"].get("라인타공 600×2,400") == "내추럴 오크 · 3장 · 4면 9조각"
              and r["bnbHead"] == "03 시그니처 · 상단 아트보드 4면 + 천장",
              json.dumps({k: r["kv"].get(k) for k in ("상단 아트보드 높이", "발주 면", "라인타공 600×2,400")}, ensure_ascii=False))
        check("C2 박사장님 시트 — 라인타공 600×2,400×9T 재단 블록 (원판 3장 · 9조각)",
              "라인타공 600×2,400×9T 재단" in (r["parkText"] or "")
              and "원판 3장 · 9조각" in (r["parkText"] or "")
              and "600 + 600 + 562" in (r["parkText"] or ""),
              (r["parkText"] or "").replace("\n", " ")[:140])
        check("C2 트림 안내(제어판) — 03 시그니처 3장 · 785",
              "03 시그니처" in (r["trimNote"] or "") and "785" in (r["trimNote"] or "")
              and "3장" in (r["trimNote"] or ""), r["trimNote"])
        check("C2 음수·오버 문구 0건",
              not any(s in r["pageText"] for s in ["상단 -", "총 -", "남는 조각 -", "− -"]),
              [s for s in ["상단 -", "총 -", "남는 조각 -", "− -"] if s in r["pageText"]])
        check("C2 콘솔·페이지 오류 0", not rec["console"] and not rec["pageerror"] and not r["errors"],
              rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= Case 2b — 03 시그니처 (2,000×2,000×2,195) =================
        print("\n[Case 2b] 2,000×2,000×2,195 단일 · 03 시그니처 — 표준 높이 (상단 1,180 · 11조각 → 4장)")
        ctx, pg, rec = new_page(br)
        r = goto(pg, base_qs(w=2000, d=2000, h=2195, dw=700, fin="slat"))
        r = open_acc(pg, ["bnb", "slat", "park"])
        sp = r["sp"]
        check("C2b[표준] 내경 1,980 · 하단 800 · 상단 아트보드 1,180 (내경 − 800)",
              sp["artH"] == 1980 and sp["lowerH"] == 800 and sp["upperH"] == 1180,
              json.dumps({"artH": sp["artH"], "upperH": sp["upperH"]}))
        check("C2b[표준] 앞면 1,762 − 문 702 = 1,060 → 600 + 460 (2조각) · 뒷면·좌·우 1,762 → 3조각씩",
              sp["faces"][0]["deduct"] == 702 and sp["faces"][0]["pieces"] == [600, 460]
              and sp["faces"][1]["pieces"] == [600, 600, 562]
              and sp["faces"][2]["pieces"] == [600, 600, 562] and sp["faces"][3]["pieces"] == [600, 600, 562],
              json.dumps(sp["faces"], ensure_ascii=False)[:260])
        check("C2b[표준] 총 11조각 → 원판 최소 ceil(11/3)=4장 · 남는 조각 1",
              sp["totalPieces"] == 11 and sp["perSheet"] == 3 and sp["sheets"] == 4 and sp["leftoverPieces"] == 1,
              json.dumps({k: sp[k] for k in ("totalPieces", "sheets", "leftoverPieces")}))
        bt = r["bnb"]["text"]
        check("C2b[표준] B&B — 1180쪽 상단 아트보드 + 문위틀 693×189 + 라인타공 4장/남는 조각 1",
              "1180쪽 면치기 (상단 아트보드 · 내경 1980 − 800)" in bt
              and "189면치기" in bt and "693*189 1개" in bt
              and "라인타공 600×2,400 (내추럴 오크) : 4장" in bt
              and "총 11조각 → 원판 4장 · 남는 조각 1" in bt
              and "앞면 1762 − 문 702 = 1060 → 600 + 460 (2조각)" in bt,
              bt.splitlines()[-10:])
        check("C2b[표준] 콘솔·페이지 오류 0", not rec["console"] and not rec["pageerror"] and not r["errors"],
              rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= Case 3 — 02 투톤 =================
        print("\n[Case 3] 2,000×2,000×2,195 단일 · 02 투톤 (low=진그레이) — 상·하단 색 분리 + 포인트 1면 3장")
        ctx, pg, rec = new_page(br)
        r = goto(pg, base_qs(w=2000, d=2000, h=2195, dw=700, fin="art", low=CHACOL))
        r = open_acc(pg, ["bnb", "slat", "park"])
        sp = r["sp"]
        check("C3[02 투톤] URL fin=art · low=진그레이 복원 · 하단 색 행 표시",
              r["finSel"] == "art" and r["lowSel"] == "진그레이" and r["lowRowDisplay"] == ""
              and r["fin"] == "art" and r["bbLow"] == "진그레이" and r["bbColor"] == "연베이지",
              json.dumps({"finSel": r["finSel"], "lowSel": r["lowSel"], "lowRow": r["lowRowDisplay"]}, ensure_ascii=False))
        check("C3[02 투톤] 포인트 1면(뒷면) 1,762 → 600 + 600 + 562 · 3장 · 높이 1,980",
              sp["fin"] == "art" and sp["faceName"] == "뒷면" and sp["faces"][0]["width"] == 1762
              and sp["pieces"] == [600, 600, 562] and sp["sheets"] == 3 and sp["artH"] == 1980 and sp["wasteMm"] == 420,
              json.dumps({"pieces": sp["pieces"], "sheets": sp["sheets"], "artH": sp["artH"], "wasteMm": sp["wasteMm"]}))
        bt = r["bnb"]["text"]
        check("C3[02 투톤] B&B 원단 줄 — '상단 연베이지 / 하단 진그레이 아트보드 비방염'",
              r["bnb"]["colorLine"] == "상단 연베이지 / 하단 진그레이 아트보드 비방염"
              and bt.splitlines()[4] == "상단 연베이지 / 하단 진그레이 아트보드 비방염",
              bt.splitlines()[:6])
        g_low = group_by(r, "1000쪽 면치기 (하단 1,000) · 진그레이")
        g_up = group_by(r, "980쪽 면치기 (상단 · 천장 아트보드 20 여유) · 연베이지")
        g_ceil = group_by(r, "1775 면치기 (천장 · 연베이지)")
        low_q = sum(x["q"] for x in g_low["rows"]) if g_low else -1
        up_q = sum(x["q"] for x in g_up["rows"]) if g_up else -1
        check("C3[02 투톤] B&B 발주표 상·하단 색 분리 — 하단 1,000(진그레이) %d개 · 상단 980(연베이지) %d개 · 천장 연베이지" % (low_q, up_q),
              g_low is not None and g_up is not None and g_ceil is not None and low_q == 8 and up_q == 8
              and r["bnb"]["lowN"] == 8 and r["bnb"]["upN"] == 8,
              json.dumps({"low": g_low and g_low["rows"], "up": g_up and g_up["rows"]}, ensure_ascii=False)[:220])
        check("C3[02 투톤] B&B 정보칸 — 상단 아트보드 · 하단 아트보드 장수 구분",
              r["kv"].get("상단 아트보드") == "연베이지 · 8개 (980쪽 면치기)"
              and r["kv"].get("하단 아트보드") == "진그레이 · 8개 (1000쪽 면치기)",
              json.dumps({k: r["kv"].get(k) for k in ("상단 아트보드", "하단 아트보드")}, ensure_ascii=False))
        check("C3[02 투톤] B&B 발주 문구 — 라인타공 600×2,400 (내추럴 오크) : 3장 + 분할",
              "라인타공 600×2,400 (내추럴 오크) : 3장" in bt
              and "뒷면 1762 → 600 + 600 + 562 (3조각) · 높이 1980" in bt
              and r["bnbHead"] == "02 투톤 · 상·하 아트보드 · 포인트 1면 제외",
              bt.splitlines()[-3:])
        check("C3[02 투톤] 재단표 카드 — 색 분리 요약 (상단 연베이지 8개 · 하단 진그레이 8개)",
              "02 투톤 아트보드" in (r["cardText"] or "")
              and "상단 연베이지 8개" in (r["cardText"] or "") and "하단 진그레이 8개" in (r["cardText"] or ""),
              (r["cardText"] or "").replace("\n", " ")[-130:])
        check("C3[02 투톤] 콘솔·페이지 오류 0", not rec["console"] and not rec["pageerror"] and not r["errors"],
              rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= Case 4 — 고객 클린 모드 =================
        print("\n[Case 4] ?client=1 고객 클린 모드 — 재단표·발주 장수·트림 제어판 100% 비노출")
        ctx, pg, rec = new_page(br, 1440, 1000)
        qs4 = base_qs(fin="slat", low=CHACOL) + "&client=1&cu=" + quote("고객AA")
        r = goto(pg, qs4)
        forbid = ["라인타공 재단표", "600×2,400", "600×2400", "원판", "박사장님", "박 사장님", "비앤비",
                  "03 시그니처", "02 투톤", "01 스탠다드", "마감 구조 트림", "문 공제", "상단 아트보드",
                  "재단표", "발주 장수", "하단 세로결"]
        hits = [w for w in forbid if w in (r["pageText"] or "")]
        check("C4[고객] client-mode · A-101 고객용 SVG 1장만 렌더 · 일반 시트/카드 0",
              r["clientMode"] and r["clientSvg"] and not r["slatRect"] and not r["bnbRect"]
              and r["sheetWraps"] == 0,
              json.dumps({"client": r["clientMode"], "svg": r["clientSvg"], "slat": r["slatRect"],
                          "bnb": r["bnbRect"], "wraps": r["sheetWraps"]}))
        check("C4[고객] 화면 글자에 재단표·장수·트림·발주 문구 0건",
              len(hits) == 0, hits)
        check("C4[고객] 패널(트림 제어판 #finTrim) 비표시 — display none · 폭 0",
              r["panelDisplay"] == "none" and r["finRect"] is not None and r["finRect"]["w"] == 0
              and r["finRect"]["h"] == 0,
              json.dumps({"panel": r["panelDisplay"], "finRect": r["finRect"]}))
        check("C4[고객] 콘솔·페이지 오류 0", not rec["console"] and not rec["pageerror"] and not r["errors"],
              rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= UI · URL · 저장 복원 =================
        print("\n[UI] #finTrim·#bbLow 선택 → URL(fin·low) · localStorage · 새로고침 복원")
        ctx, pg, rec = new_page(br)
        r = goto(pg, base_qs())
        r = open_acc(pg, ["slat"])
        check("UI1 기본값 — 01 스탠다드 · URL 에 fin 없음 · 하단 색 행 숨김",
              r["finSel"] == "off" and "fin=" not in r["search"] and r["lowRowDisplay"] == "none"
              and r["cardFin"] == "off",
              json.dumps({"finSel": r["finSel"], "search": r["search"][:90], "low": r["lowRowDisplay"]}, ensure_ascii=False))
        pg.select_option("#finTrim", "slat")
        pg.wait_for_timeout(600)
        r2 = pg.evaluate(PROBE_JS)
        check("UI2 #finTrim=slat — 즉시 갱신 · URL fin=slat · 저장값 fin=slat",
              r2["finSel"] == "slat" and "fin=slat" in r2["search"] and r2["cardFin"] == "slat"
              and r2["stored"] and r2["stored"].get("fin") == "slat"
              and r2["bnbHead"] == "03 시그니처 · 상단 아트보드 4면 + 천장",
              json.dumps({"search": r2["search"][:110], "storedFin": r2["stored"] and r2["stored"].get("fin")}, ensure_ascii=False))
        pg.select_option("#finTrim", "art")
        pg.wait_for_timeout(500)
        pg.select_option("#bbLow", "진그레이")
        pg.wait_for_timeout(600)
        r3 = pg.evaluate(PROBE_JS)
        check("UI3 #finTrim=art → 하단 색 행 표시 · #bbLow=진그레이 → URL fin=art&low=진그레이 · 저장",
              r3["finSel"] == "art" and r3["lowRowDisplay"] == "" and r3["lowSel"] == "진그레이"
              and "fin=art" in r3["search"] and ("low=" + CHACOL) in r3["search"]
              and r3["stored"] and r3["stored"].get("fin") == "art" and r3["stored"].get("bbLow") == "진그레이",
              json.dumps({"search": r3["search"][:140], "stored": {k: (r3["stored"] or {}).get(k) for k in ("fin", "bbLow")}}, ensure_ascii=False))
        r4 = goto(pg, r3["search"].lstrip("?"))
        check("UI4 새로고침(같은 URL) — 02 투톤 · 진그레이 · 카드·B&B 유지",
              r4["finSel"] == "art" and r4["lowSel"] == "진그레이" and r4["cardFin"] == "art"
              and r4["bnb"]["colorLine"] == "상단 연베이지 / 하단 진그레이 아트보드 비방염",
              json.dumps({"finSel": r4["finSel"], "lowSel": r4["lowSel"]}, ensure_ascii=False))
        pg.select_option("#finTrim", "off")
        pg.wait_for_timeout(600)
        r5 = pg.evaluate(PROBE_JS)
        check("UI5 #finTrim=off 복귀 — URL 에서 fin·low 제거 · 01 스탠다드 카드",
              r5["finSel"] == "off" and "fin=" not in r5["search"] and "low=" not in r5["search"]
              and r5["cardFin"] == "off" and r5["lowRowDisplay"] == "none",
              r5["search"][:110])
        check("UI 콘솔·페이지 오류 0", not rec["console"] and not rec["pageerror"] and not r5["errors"],
              rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= Low — 낮은 높이 1,750 / 1,600 =================
        print("\n[Low] 낮은 외고 1,750 / 1,600 · 03 시그니처 — 하단 800 고정 · 상단 = 내경 − 800 (음수 0)")
        for h, art_h, up_h in [(1750, 1535, 735), (1600, 1385, 585)]:
            ctx, pg, rec = new_page(br)
            r = goto(pg, base_qs(h=h, fin="slat"))
            r = open_acc(pg, ["bnb", "slat"])
            sp = r["sp"]
            check("Low[H=%d] 내경 %d · 하단 800 · 상단 아트보드 %d (내경 − 800) · 음수 0" % (h, art_h, up_h),
                  sp["artH"] == art_h and sp["lowerH"] == 800 and sp["upperH"] == up_h
                  and sp["upperH"] > 0 and sp["sheets"] == 3 and sp["totalPieces"] == 9,
                  json.dumps({"artH": sp["artH"], "upperH": sp["upperH"], "sheets": sp["sheets"]}, ensure_ascii=False))
            check("Low[H=%d] B&B — '%d쪽 면치기 (상단 아트보드 · 내경 %d − 800)' + 음수 문구 0" % (h, up_h, art_h),
                  (("%d쪽 면치기 (상단 아트보드 · 내경 %d − 800)" % (up_h, art_h)) in r["bnb"]["text"])
                  and not any(s in r["pageText"] for s in ["상단 -", "총 -", "남는 조각 -"]),
                  [g["header"] for g in r["bnb"]["groups"]])
            check("Low[H=%d] 카드 — 상단 %d 표시 · 콘솔 오류 0" % (h, up_h),
                  ("800 + %d" % up_h) in (r["cardText"] or "") and not rec["console"] and not rec["pageerror"],
                  (r["cardText"] or "").replace("\n", " ")[:110])
            ctx.close()

        # ================= Unit — slatSplit 규칙 =================
        print("\n[Unit] slatSplit — 600 모듈 + 자투리 (<40 이면 600 반분)")
        ctx, pg, rec = new_page(br)
        goto(pg, base_qs())
        sp_u = pg.evaluate("""() => {
          const f = window.__beo.slatSplit;
          const out = {};
          [[1762],[1062],[460],[1218],[2400],[1840]].forEach(([w])=>{ out[w] = f(w, 600); });
          return out;
        }""")
        ok_u = (sp_u["1762"] == [600, 600, 562] and sp_u["1062"] == [600, 462] and sp_u["460"] == [460]
                and sum(sp_u["1218"]) == 1218 and max(sp_u["1218"]) <= 600
                and sum(sp_u["2400"]) == 2400 and sum(sp_u["1840"]) == 1840
                and all(sum(v) == k and max(v) <= 600 for k, v in
                        [(1762, sp_u["1762"]), (1062, sp_u["1062"]), (460, sp_u["460"]),
                         (1218, sp_u["1218"]), (2400, sp_u["2400"]), (1840, sp_u["1840"])]))
        check("U1 slatSplit — 합 = 원폭 · 모든 조각 ≤ 600 (1218 → 600+310+308)",
              ok_u, json.dumps(sp_u, ensure_ascii=False))
        ctx.close()

        # ================= 스크린샷 =================
        if not args.no_shots:
            print("\n[Shots] 스크린샷 저장 — slat-sig-1800-1440.png · slat-sig-1800-390.png")
            shot_qs = base_qs(fin="slat")
            for vw, vh, fname in [(1440, 1000, "slat-sig-1800-1440.png"), (390, 844, "slat-sig-1800-390.png")]:
                ctx, pg, rec = new_page(br, vw, vh)
                goto(pg, shot_qs)
                open_acc(pg, ["bnb", "slat", "park"])
                # 촬영 동안에만 고정 상단바·패널 토글을 숨겨 겹침 없이 담는다 (원상 복구)
                pg.evaluate("""() => {
                  const st = document.createElement('style'); st.id = 'shot-hide';
                  st.textContent = '.topbar,.panel-toggle,.panel{display:none !important} .layout{display:block !important;padding:0 !important}';
                  document.head.appendChild(st);
                }""")
                pg.wait_for_timeout(300)
                box = pg.evaluate("""() => {
                  const a = document.querySelector('[data-bnb]').getBoundingClientRect();
                  const b = document.querySelector('[data-slat]').getBoundingClientRect();
                  return { top: a.top + scrollY, bottom: b.bottom + scrollY,
                           left: Math.min(a.left, b.left), right: Math.max(a.right, b.right) };
                }""")
                clip = {"x": max(0, box["left"] - 6), "y": max(0, box["top"] - 6),
                        "width": min(vw, box["right"] - box["left"] + 12),
                        "height": box["bottom"] - box["top"] + 12}
                pg.screenshot(path=os.path.join(args.shots, fname), full_page=True, clip=clip)
                pg.evaluate("() => { const s = document.getElementById('shot-hide'); if(s) s.remove(); }")
                check("SHOT %s — B&B 발주표 + 라인타공 재단표 (%d px)" % (fname, clip["height"]),
                      os.path.exists(os.path.join(args.shots, fname)) and clip["height"] > 400,
                      os.path.join(args.shots, fname))
                ctx.close()

        br.close()

    # ---------- 810조합 회귀 (선택) ----------
    if args.regression:
        print("\n[Regression] check-blueprint.py 810조합 — 시간이 걸립니다 (약 20~25분)")
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu:" + env.get("LD_LIBRARY_PATH", "")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-blueprint.py")],
                           cwd=ROOT, capture_output=True, text=True, env=env)
        lines = (r.stdout + r.stderr).strip().splitlines()
        tail = lines[-3:] if lines else []
        check("R1 check-blueprint.py 810조합 — 0 조합 실패 (exit 0)",
              r.returncode == 0 and any("0 조합 실패" in ln for ln in lines), tail)

    print("\n" + "=" * 60)
    print("결과: PASS %d · FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("실패:")
        for f in FAIL:
            print(" -", f)
        sys.exit(1)
    print("전체 통과 ✓")


if __name__ == "__main__":
    main()
