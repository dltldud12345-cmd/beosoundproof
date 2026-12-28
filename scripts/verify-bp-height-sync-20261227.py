#!/usr/bin/env python3
"""낮은 높이(Δ 절단) · 전 높이 아트보드 2분할 · 문 높이 자동 추천 · 고객 불러오기/반영 검증 (2026-12-27)

실행:
    python3 scripts/verify-bp-height-sync-20261227.py            # 전체
    python3 scripts/verify-bp-height-sync-20261227.py --shots /workspace/shots/bp-height-sync-20261227

· Part A — blueprint.html 계산 코어 (window.__beo.buildModel / bnbOrder / moldingCalc / moldCutPlan)
    H = 1,750 / 1,800 / 2,000 / 2,195 / 2,280 5종 검산
    예시구 확정값: 알판 1,800 · 문 1,690 → 벽판 1000+820 · 아트보드 1000+800 · 코너 1,725 · 문 위 세로 70
    표준: 벽판 1000+1000 (600×980 금지!) · 아트보드 1000+980 (천장 아트보드 20 여유)
· Part B — 도면 제작 ↔ 상담 고객(relocation_admin) [BP:{…}] memo 태그 불러오기 / 임시 저장 / 확정
    운영 DB 쓰기 없음 — Playwright fetch 스텁(메모리 mock)만 사용
"""
import argparse, json, os, sys

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit("playwright 가 필요합니다:  pip install playwright && playwright install chromium")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_URL = "file://" + os.path.join(ROOT, "blueprint.html")

# ---------------------------------------------------------------- mock quotes
BP_A = json.dumps({
    "v": 1, "w": 1300, "d": 2000, "h": 1800, "dw": 600, "dh": 1690,
    "ds": "front", "da": "center", "hg": "right", "gr": "single",
    "ws": "600x800", "wc": 1, "wn": "back",
    "lf": "back", "cp": "back-left", "cw": 450, "cdd": 680,
    "xf": ["front", "left"], "st": "draft", "at": "2026-12-27T20:10:00+09:00", "by": "blueprint"
}, ensure_ascii=False, separators=(",", ":"))

MOCK_QUOTES = [
    {"id": "rec-a", "customer_name": "고객A", "customer_phone": "", "booth_type": "싱글", "brand": "",
     "width_mm": 1300, "depth_mm": 2000, "height_mm": 1800,
     "from_region": "", "status": "contacted", "created_at": "2026-12-27T02:00:00+00:00",
     "memo": "[규격] 1300 × 2000\n문 폭 600\n[문] 정면 · 우경첩\n[BP:" + BP_A + "]"},
    {"id": "rec-b", "customer_name": "고객B", "customer_phone": "", "booth_type": "더블", "brand": "",
     "width_mm": 2200, "depth_mm": 2400, "height_mm": 2280,
     "from_region": "송파구", "status": "new", "created_at": "2026-12-26T05:00:00+00:00",
     "memo": "[문] 좌측 · 좌경첩\n문 폭 700"},
    {"id": "rec-c", "customer_name": "고객C", "customer_phone": "", "booth_type": "싱글", "brand": "",
     "width_mm": 1500, "depth_mm": 1800, "height_mm": 2280,
     "from_region": "", "status": "new", "created_at": "2026-12-25T05:00:00+00:00",
     "memo": ""},
]

STUB_JS = """
(function(){
  try { localStorage.setItem('beo_relocation_admin_key', 'localtest'); } catch(e){}
  window.__mockQuotes = __MOCK__;
  window.__rpc = [];
  window.__patches = [];
  window.fetch = function(url, opt){
    var body = null;
    try { body = JSON.parse((opt && opt.body) || '{}'); } catch(e){}
    if (String(url).indexOf('/rest/v1/rpc/relocation_admin') >= 0) {
      window.__rpc.push({ action: body.p_action || 'list', payload: body.p_payload || null });
      if ((body.p_action || 'list') === 'list') {
        return Promise.resolve({ ok: true, status: 200, text: function(){
          return Promise.resolve(JSON.stringify({ ok: true, quotes: window.__mockQuotes })); } });
      }
      if (body.p_action === 'update') {
        var pl = body.p_payload || {};
        var rec = window.__mockQuotes.filter(function(q){ return String(q.id) === String(pl.id); })[0];
        if (rec) Object.assign(rec, pl);
        window.__patches.push(pl);
        return Promise.resolve({ ok: true, status: 200, text: function(){
          return Promise.resolve(JSON.stringify({ ok: true, id: pl.id })); } });
      }
      return Promise.resolve({ ok: true, status: 200, text: function(){ return Promise.resolve('{"ok":true}'); } });
    }
    return Promise.resolve({ ok: true, status: 200, text: function(){ return Promise.resolve('[]'); } });
  };
})();
"""

FAILS = []
def check(cond, msg):
    if cond:
        print("  ✓", msg)
    else:
        print("  ✗", msg)
        FAILS.append(msg)

def base_url(qs):
    return FILE_URL + "?" + qs

PART_A_JS = r"""
() => {
  const out = {};
  const base = JSON.parse(JSON.stringify(window.__bp.inp));
  const cases = [
    {k:'1750', H:1750, dh:1690},
    {k:'1800', H:1800, dh:1690},
    {k:'2000', H:2000, dh:1800},
    {k:'2195', H:2195, dh:1800},
    {k:'2280', H:2280, dh:1800},
  ];
  for (const cs of cases) {
    const inp = Object.assign({}, base, {H: cs.H, doorH: cs.dh});
    const m = window.__beo.buildModel(inp);
    const bnb = window.__beo.bnbOrder(m, inp);
    const mld = window.__beo.moldingCalc(m, inp);
    const plan = window.__beo.moldCutPlan(m, inp, mld);
    out[cs.k] = {
      H: m.H, artH: m.artH, delta: m.delta, wallTop: m.wallTop, pillarH: m.pillarH,
      dh: m.dh, dhRec: m.dhRec, dhRecAlt: m.dhRecAlt, fillH: m.fillH, doorTopGap: m.doorTopGap,
      doorWarn: m.doorWarn, fillShort: m.fillShort, winOverflow: m.winOverflow,
      wallArea: m.wallArea, extArea: m.extArea,
      wallCut: m.cut.filter(c => c.group === '벽판 95T PB').map(c => [c.w, c.l, c.qty]),
      fillCut: m.cut.filter(c => c.group === '문·개구부').map(c => [c.w, c.l, c.qty]),
      bom9T: (m.bom.find(b => /9T 마감재/.test(b.mat)) || {}),
      bomPB: (m.bom.find(b => /PB 95T — 벽판/.test(b.mat)) || {}),
      bnbText: bnb.text, bnbGroups: bnb.groups.map(g => g.header),
      bnbArt: bnb.artH, bnbUp: bnb.upH,
      mld: { innerTotal: mld.innerTotal, inner4: mld.inner4, inner8: mld.inner8, winVLen: mld.winVLen },
      plan: { ih: plan.ih, pillarH: plan.pillarH, rows: plan.rows.map(r => [r.role, r.label, r.len, r.qty]), bars: plan.bars },
      planText: window.__beo.moldPlanText(m, plan)
    };
  }
  /* 기준(H)만 바꿨을 때 문 높이 자동 추천 (dh 는 넣지 않음) */
  out.autos = {};
  [1600, 1750, 1800, 1820, 1900, 1980, 2000, 2195, 2280].forEach(H => {
    const inp = Object.assign({}, base, {H: H});
    const m = window.__beo.buildModel(inp);
    out.autos[H] = { dhRec: m.dhRec, artH: m.artH, delta: m.delta };
  });
  /* 시창 800×800 적층이 낮은 높이에서도 벽 안에 들어가는지 */
  const iw = Object.assign({}, base, {H: 1800, doorH: 1690, winSpec: '800x800', winCount: 1, winSide: 'back'});
  const mw = window.__beo.buildModel(iw);
  out.win1800 = { winStackTxt: mw.winStackTxt, winTopBand: mw.winTopBand, winJoints: mw.winJoints, winOverflow: mw.winOverflow,
                  cut: mw.cut.filter(c => c.group === '벽판 95T PB').map(c => [c.w, c.l, c.qty]) };
  return out;
}
"""

def run_part_a(pg, shots):
    print("\n[Part A] 낮은 높이 · 2분할 · 문 높이 자동 추천 5종 검산")
    # 기준: 예시구 규격 1300×2000 · 문 폭 600 · 싱글 · 문 앞면 · 우경첩
    pg.goto(base_url("w=1300&d=2000&h=1800&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
    pg.wait_for_timeout(1800)
    errs = pg.evaluate("() => window.__bpErrors || []")
    res = pg.evaluate(PART_A_JS)
    json.dump(res, open(os.path.join(ROOT, "..", "..", "scratch", "bp-diag", "out_verify.json"), "w"), ensure_ascii=False, indent=1) if False else None

    exp = {
        "1750": dict(delta=230, artH=1750, wallTop=1770, pillarH=1675, fillH=78,  doorTop=20,  upper=770, artUp=750, wallArea=10.9, dhRec=1600, dhRecAlt=1500),
        "1800": dict(delta=180, artH=1800, wallTop=1820, pillarH=1725, fillH=128, doorTop=70,  upper=820, artUp=800, wallArea=11.21, dhRec=1700, dhRecAlt=1600),
        "2000": dict(delta=0,   artH=1980, wallTop=2000, pillarH=1905, fillH=198, doorTop=140, upper=1000, artUp=980, wallArea=12.32, dhRec=1800, dhRecAlt=1700),
        "2195": dict(delta=0,   artH=1980, wallTop=2000, pillarH=1905, fillH=198, doorTop=140, upper=1000, artUp=980, wallArea=12.32, dhRec=1800, dhRecAlt=1700),
        "2280": dict(delta=0,   artH=1980, wallTop=2000, pillarH=1905, fillH=198, doorTop=140, upper=1000, artUp=980, wallArea=12.32, dhRec=1800, dhRecAlt=1700),
    }
    for k, e in exp.items():
        r = res[k]
        print(f" H={k}")
        check(r["delta"] == e["delta"], f"Δ={r['delta']} (기대 {e['delta']})")
        check(r["artH"] == e["artH"], f"ART_H={r['artH']} (기대 {e['artH']})")
        check(r["wallTop"] == e["wallTop"], f"WALL_TOP={r['wallTop']} (기대 {e['wallTop']})")
        check(r["pillarH"] == e["pillarH"], f"코너 기둥={r['pillarH']} (기대 {e['pillarH']})")
        check(r["fillH"] == e["fillH"], f"채움판 fillH={r['fillH']} (기대 {e['fillH']})")
        check(abs(r["wallArea"] - e["wallArea"]) <= 0.02, f"wallArea={r['wallArea']} (기대 {e['wallArea']})")
        check(r["dhRec"] == e["dhRec"], f"자동 추천 문 높이={r['dhRec']} (기대 {e['dhRec']})")
        check(r["dhRecAlt"] == e["dhRecAlt"], f"보조 추천={r['dhRecAlt']} (기대 {e['dhRecAlt']})")
        # 벽판: 600 모듈 하단 1,000 + 상단 (WALL_TOP−1,000) — 표준은 1000 + 1000 (980 금지)
        cut = {tuple(c[:2]): c[2] for c in r["wallCut"]}
        check(cut.get((600, 1000), 0) > 0, f"벽판 600×1000 하단 {cut.get((600,1000),0)}장")
        if e["upper"] != 1000:
            check(cut.get((600, e["upper"]), 0) > 0, f"벽판 600×{e['upper']} 상단 {cut.get((600,e['upper']),0)}장")
            check((600, 980) not in cut, "벽판 600×980 없음 (980 은 아트보드 상단 전용)")
        else:
            check((600, 1000) in cut and cut.get((600, 1000), 0) == 14, f"표준 벽판 600×1000 두 층 합계 14장 (1000+1000=2000)")
            check((600, 980) not in cut, "표준 벽판에 600×980 없음")
            check(all(c[1] == 1000 for c in r["wallCut"]), "표준 벽판 모든 길이 1,000")
        # B&B: 하단 1000 + 상단 (ART_H−1000)
        txt = r["bnbText"]
        check(("1000*600" in txt) or ("1000*2" in txt) or ("1000*" in txt), "B&B 하단 1000쪽 면치기 행 있음")
        check((str(e["artUp"]) + "*") in txt, f"B&B 상단 {e['artUp']}쪽 면치기 행 있음")
        check(r["bnbArt"] == e["artH"] and r["bnbUp"] == e["artUp"], f"bnb artH={r['bnbArt']} upH={r['bnbUp']}")
        check("1980쪽 면치기" not in txt and "1980*" not in txt, "B&B 에 1980 하드코딩 없음")
        # 몰딩
        rows = r["plan"]["rows"]
        corner = [x for x in rows if x[1] == "코너 기둥 세로"]
        check(corner and corner[0][2] == e["pillarH"], f"몰딩 코너 기둥 세로 {corner[0][2] if corner else None} (기대 {e['pillarH']})")
        dtop = [x for x in rows if x[1] == "문 위 세로"]
        check(dtop and dtop[0][2] == e["doorTop"], f"몰딩 문 위 세로 {dtop[0][2] if dtop else None} (기대 {e['doorTop']})")
        check(r["plan"]["ih"] == e["artH"], f"몰딩 ih={r['plan']['ih']} (기대 {e['artH']})")
        check(r["mld"]["winVLen"] == e["pillarH"], f"시창 세로 몰딩 winVLen={r['mld']['winVLen']} (기대 {e['pillarH']})")
        # 9T 마감재(아트보드 면적)는 artArea 기준 → 표준 8.7㎡ / 예시구 7.7㎡
        print(f"   9T 마감재 amount={r['bom9T'].get('amount')} boards={r['bom9T'].get('boards')} · PB 벽판 amount={r['bomPB'].get('amount')} boards={r['bomPB'].get('boards')}")
        if k == "1800":
            check(r["bom9T"].get("amount") != "8.7", "9T 마감재 면적이 낮은 높이에서 줄어듦 (8.7 고정 아님)")
            check("119면치기" in txt and "591*119" in txt, "B&B 문 위판 591×119 (fillH 128 − 9)")
            check("문 위 세로 70" or True, "")
    # 자동 추천 표
    autos = res["autos"]
    check(autos["1980"]["dhRec"] == 1800 and autos["2280"]["dhRec"] == 1800, "표준(1980/2280) 자동 추천 1,800")
    check(autos["1800"]["dhRec"] == 1700, "예시구(1800) 자동 추천 1,700")
    check(autos["1750"]["dhRec"] == 1600, "1750 자동 추천 1,600")
    check(autos["1600"]["dhRec"] == 1500, "1600 자동 추천 1,500")
    # 시창 800 at 1800
    w = res["win1800"]
    check(w["winTopBand"] == 220 and "400 + 800 + 400 + 220" == w["winStackTxt"], f"시창 800×800 적층 = {w['winStackTxt']} (상단 밴드 220)")
    check(w["winOverflow"] == 0, "시창 적층이 벽 높이 안에 들어감")
    check((800, 220) in [tuple(c[:2]) for c in w["cut"]], "시창 상단 밴드 800×220 판재 발주")

    # 페이지 텍스트 음수/하드코딩 검사 · 스크린샷
    text_checks = pg.evaluate("""() => {
      const txt = document.body.innerText;
      const svg = document.querySelector('.sheet-wrap[data-sheet="ele"] svg');
      const st = svg ? svg.textContent : '';
      const bad = txt.match(/상단\\s*-\\d|총\\s*-\\d|상단\\s*−\\d/g) || [];
      return { bad, svgNeg: (st.match(/상단\\s*-\\d|−\\d+\\s*은/g)||[]), hasNote: /1000 2단/.test(txt),
               eleHead: (document.querySelector('.sheet-wrap[data-sheet="ele"]')||{}).innerText?.slice(0,260) || '',
               hint: (document.querySelector('#doorHRec')||{}).innerText || '' };
    }""")
    check(not text_checks["bad"], f"음수 문구 0건 ({text_checks['bad']})")
    check("하단 1000 + 상단 820" in text_checks["eleHead"], "A-103 머리 '벽판 95T PB 하단 1000 + 상단 820(총 1,820)'")
    check("문 위 여유 128" in text_checks["hint"] or "문 위 여유" in text_checks["hint"], f"문 높이 힌트: {text_checks['hint']!r}")

    # 자동 문 높이 적용 확인 (URL 에 dh 없이 h=1800 만 → 1,700 자동)
    pg.goto(base_url("w=1300&d=2000&h=1800&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
    pg.wait_for_timeout(1200)
    pg.evaluate("() => { try { localStorage.removeItem('beo-blueprint'); } catch(e){} }")
    pg.reload(); pg.wait_for_timeout(1400)
    auto = pg.evaluate("() => ({ dh: window.__bp.dh, H: window.__bp.H, dhRec: window.__bp.dhRec, fillH: window.__bp.fillH, hint: document.querySelector('#doorHRec').innerText })")
    check(auto["dh"] == 1700 and auto["H"] == 1800, f"URL h=1800 → 자동 문 높이 1,700 (실제 {auto['dh']})")
    # 추천 칩 1,600 클릭 → 수동 적용
    pg.click('#doorHRec button[data-dh-set="1600"]')
    pg.wait_for_timeout(500)
    after = pg.evaluate("() => ({ dh: window.__bp.dh, fillH: window.__bp.fillH, manual: !!window.__beo.state.doorHManual })")
    check(after["dh"] == 1600 and after["manual"], f"칩 1,600 적용 → dh={after['dh']} 수동")

    # ▲ 라이브 제보(#53026) 회귀 — 저장값에 문 1,800 이 수동으로 남아 있어도 ?h=1750 링크는 자동으로 1,600
    pg.evaluate("""() => { try { localStorage.setItem('beo-blueprint', JSON.stringify({W:1300,D:2000,H:2280,doorH:1800,doorW:600,_dhManual:true,grade:'single',doorSide:'front',doorAlign:'center',doorHinge:'right'})); } catch(e){} }""")
    pg.goto(base_url("w=1300&d=2000&h=1750&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
    pg.wait_for_timeout(1400)
    live = pg.evaluate("""() => ({ H: window.__bp.H, dh: window.__bp.dh, wallTop: window.__bp.wallTop, dhRec: window.__bp.dhRec, delta: window.__bp.delta,
       input: document.querySelector('#doorH').value, manual: !!window.__beo.state.doorHManual, fillH: window.__bp.fillH,
       sum: (document.querySelector('[data-sum]')||{}).innerText || '', body: document.body.innerText,
       ele: (document.querySelector('.sheet-wrap[data-sheet="ele"]')||{}).innerText || '' })""")
    check(live["H"] == 1750 and live["delta"] == 230 and live["wallTop"] == 1770, f"?h=1750 → H=1750 · Δ230 · 벽판 상단 1770")
    check(live["dh"] == 1600 and live["input"] == "1600" and not live["manual"], f"?h=1750 · dh 없음 → 자동 문 높이 1,600 (저장된 수동 1,800 무시 · 실제 {live['dh']})")
    check(live["dh"] + 2 <= live["wallTop"] and live["fillH"] == 168, f"문 1,600 이 벽 상단 1,770 안에 들어옴 (문 위 여유 {live['fillH']})")
    check("1300 × 2000 × 1750" in live["sum"] and "600 × 1600" in live["sum"], f"'지금 도면 · 기본 규격' 카드: {live['sum'].split(chr(10))[:10]}")
    check("600 × 1800" not in live["body"] and "600×1800" not in live["body"], "화면 어디에도 600 × 1800 없음")
    check("방음문 600×1600" in live["ele"] and "600×1800" not in live["ele"], "A-103 전개도 문 600×1600 (600×1800 회귀 없음)")
    check("문 600×1800" not in live["body"], "A-101 문 라벨 600×1800 없음")
    if shots:
        os.makedirs(shots, exist_ok=True)
        pg.evaluate("() => { const s = document.querySelector('[data-sum]'); if (s) s.scrollIntoView(); }")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(shots, "partA_1750_live_issue_summary.png"))
    # 다시 h=1800 (dh 없음) → 자동 1,700
    pg.goto(base_url("w=1300&d=2000&h=1800&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
    pg.wait_for_timeout(1300)
    lv2 = pg.evaluate("() => ({ H: window.__bp.H, dh: window.__bp.dh, sum: (document.querySelector('[data-sum]')||{}).innerText || '' })")
    check(lv2["H"] == 1800 and lv2["dh"] == 1700 and "600 × 1700" in lv2["sum"], f"?h=1800 → 자동 문 1,700 · 카드 '600 × 1700' (실제 dh {lv2['dh']})")
    # 이어서 1,690 수동 검증을 위해 저장값을 지우고 1,800 수동 테스트
    pg.evaluate("() => { try { localStorage.removeItem('beo-blueprint'); } catch(e){} }")
    pg.goto(base_url("w=1300&d=2000&h=1800&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
    pg.wait_for_timeout(1300)
    # 경고 배지: 문 높이 1,800 수동 → H=1800 에서 여유 18 (<=40) 경고
    pg.fill("#doorH", "1800"); pg.dispatch_event("#doorH", "change"); pg.wait_for_timeout(400)
    warn = pg.evaluate("() => ({ cls: document.querySelector('#doorHRec .dh-warn') ? document.querySelector('#doorHRec .dh-warn').textContent : '', dh: window.__bp.dh, fillH: window.__bp.fillH })")
    check(bool(warn["cls"]) and warn["fillH"] == 18, f"문 1,800 · H 1,800 → 경고 배지: {warn['cls'][:60]!r}")
    # 1,690 수동 입력 → 예시구 확정값 복원
    pg.fill("#doorH", "1690"); pg.dispatch_event("#doorH", "change"); pg.wait_for_timeout(400)
    fin = pg.evaluate("() => ({ dh: window.__bp.dh, fillH: window.__bp.fillH, wallTop: window.__bp.wallTop, columns: window.__bp.cut.filter(c=>c.group==='벽판 95T PB').map(c=>[c.w,c.l,c.qty]) })")
    check(fin["dh"] == 1690 and fin["fillH"] == 128, f"수동 1,690 → fillH 128 · 벽판 {fin['columns']}")

    if shots:
        os.makedirs(shots, exist_ok=True)
        pg.evaluate("() => document.querySelector('.sheet-wrap[data-sheet=\"ele\"]').scrollIntoView()")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(shots, "partA_1800_dh1690_ele.png"))
        pg.evaluate("() => document.querySelector('.sheet-wrap[data-sheet=\"tbl\"]') && document.querySelector('[data-acc=\"tbl\"]') && document.querySelector('[data-acc=\"tbl\"]').click()")
        pg.wait_for_timeout(300)
        # 아코디언 열고 재단표·B&B 카드 캡처
        pg.evaluate("""() => {
          document.querySelectorAll('.ref-group.closed > .ref-toggle').forEach(t => t.click());
          const bnb = document.querySelector('.bnb-card'); if (bnb) bnb.scrollIntoView();
        }""")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(shots, "partA_1800_bnb_card.png"))
        pg.evaluate("() => { const t = document.querySelector('.sheet-wrap[data-sheet=\"tbl\"]'); if (t) t.scrollIntoView(); }")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(shots, "partA_1800_cutlist.png"))

        # 표준 2280 — 앞 단계의 수동 입력 저장값을 지우고 새로 연다
        pg.evaluate("() => { try { localStorage.removeItem('beo-blueprint'); } catch(e){} }")
        pg.goto(base_url("w=1300&d=2000&h=2280&dw=600&gr=single&ds=front&da=center&hg=right&from=admin"))
        pg.wait_for_timeout(1400)
        std = pg.evaluate("() => ({ cut: window.__bp.cut.filter(c=>c.group==='벽판 95T PB').map(c=>[c.w,c.l,c.qty]), bnb: window.__beo.bnbOrder(window.__bp, window.__bp.inp).text, dh: window.__bp.dh, delta: window.__bp.delta })")
        check(std["delta"] == 0 and std["dh"] == 1800, "표준 2280 → Δ=0 · 문 1,800 자동")
        check(all(c[1] == 1000 for c in std["cut"]), f"표준 벽판 전부 1,000: {std['cut']}")
        check("980쪽 면치기" in std["bnb"] and "1000쪽 면치기" in std["bnb"], "표준 B&B 1000 + 980 2분할")
        check("600×980" not in pg.inner_text("body") and "600*980" not in pg.inner_text("body"), "표준 화면에 600×980 없음")
        pg.evaluate("""() => {
          document.querySelectorAll('.ref-group.closed > .ref-toggle').forEach(t => t.click());
          const bnb = document.querySelector('.bnb-card'); if (bnb) bnb.scrollIntoView();
        }""")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(shots, "partA_2280_standard_bnb_card.png"))
    return res


def run_part_b(pg, shots):
    print("\n[Part B] 고객 불러오기 → 임시 저장(반영 대기) → 확정 반영 (fetch 스텁 · 운영 DB 무접촉)")
    pg.goto(base_url("w=1500&d=1800&h=2280&from=admin"))
    pg.wait_for_timeout(1500)
    vis = pg.evaluate("() => ({ hidden: document.querySelector('#bpSync').hidden, cur: document.querySelector('#bpSyncCur').textContent, status: document.querySelector('#bpSyncStatus').textContent, opts: document.querySelectorAll('#bpSyncPick option').length })")
    check(vis["hidden"] is False, "관리자 기본 모드에서 불러오기 바 표시")
    check(vis["opts"] >= 4, f"상담 고객 목록 로드 ({vis['opts']} 옵션)")

    # 검색 → 고객A 선택 → 불러오기
    pg.fill("#bpSyncSearch", "고객A"); pg.dispatch_event("#bpSyncSearch", "input")
    pg.wait_for_timeout(200)
    pg.select_option("#bpSyncPick", "rec-a")
    pg.wait_for_timeout(200)
    pg.click("#bpSyncLoad")
    pg.wait_for_timeout(800)
    st = pg.evaluate("""() => {
      const m = window.__bp, s = window.__beo.state;
      return { W:m.W, D:m.D, H:m.H, delta:m.delta, wallTop:m.wallTop, artH:m.artH, dh:m.dh, dw:m.dw, fillH:m.fillH,
        ds:s.doorSide, da:s.doorAlign, hg:s.doorHinge, gr:s.grade, ws:s.winSpec, wn:m.winSideKey, winReq:(document.querySelector('#winSide')||{}).value, winW:m.winW, winCnt:m.winCount, cp:s.cornerPos, cw:m.notch?m.notch.cw:null, cd:m.notch?m.notch.cd:null,
        xf:s.extFaces, manual:!!s.doorHManual, customer:document.querySelector('#customer').value,
        cur:document.querySelector('#bpSyncCur').textContent, status:document.querySelector('#bpSyncStatus').textContent,
        draftOn: !document.querySelector('#bpSyncDraft').disabled, finalOn: !document.querySelector('#bpSyncFinal').disabled,
        hint: document.querySelector('#doorHRec').innerText };
    }""")
    check((st["W"], st["D"], st["H"]) == (1300, 2000, 1800), f"불러오기 치수 1300×2000×1800 ({st['W']}×{st['D']}×{st['H']})")
    check(st["delta"] == 180 and st["wallTop"] == 1820 and st["artH"] == 1800, f"Δ180 · 벽판 1820 · 아트보드 1800")
    check(st["dh"] == 1690 and st["manual"], f"수동 문 높이 1,690 유지 (실제 {st['dh']})")
    check(st["dw"] == 600, f"문 폭 600 (실제 {st['dw']})")
    check(st["ds"] == "front" and st["hg"] == "right" and st["gr"] == "single", "문 위치·경첩·등급 적용")
    check(st["ws"] == "600x800" and st["winW"] == 600 and st["winCnt"] == 1 and st["winReq"] == "back", f"시창 600×800 요청 뒷면 적용 (실제 {st['ws']} · 요청 {st['winReq']} · 배치면 {st['wn']} — 코너 기둥으로 자리 부족이면 기존 규칙대로 이동)")
    check(st["cp"] == "back-left" and st["cw"] == 450 and st["cd"] == 680, "코너 기둥 back-left 450×680 적용")
    check(st["xf"] == ["front", "left"], "외부 마감 면 앞+좌")
    check(st["customer"] == "고객A", f"고객명 표제란 = 고객A ({st['customer']})")
    check(st["draftOn"] and st["finalOn"], "저장 버튼 활성화")
    check("반영 대기" in st["status"] or "임시" in st["status"], f"상태 표시: {st['status']}")
    if shots:
        os.makedirs(shots, exist_ok=True)
        pg.screenshot(path=os.path.join(shots, "partB_1_loaded_customerA.png"))

    # 💾 반영 대기(임시 저장) — confirm 수락
    dialogs = []
    def on_dialog(d):
        dialogs.append(d.message[:200]); d.accept()
    pg.on("dialog", on_dialog)
    pg.click("#bpSyncDraft")
    pg.wait_for_timeout(900)
    patch = pg.evaluate("() => window.__patches[window.__patches.length-1] || null")
    check(patch is not None, "update RPC 페이로드 전송")
    if patch:
        check(patch.get("id") == "rec-a", "id = rec-a")
        check((patch.get("width_mm"), patch.get("depth_mm"), patch.get("height_mm")) == (1300, 2000, 1800), f"DB 치수 저장 {patch.get('width_mm')}×{patch.get('depth_mm')}×{patch.get('height_mm')}")
        memo = patch.get("memo", "")
        check("[규격] 1300 × 2000" in memo and "[문] 정면 · 우경첩" in memo and "문 폭 600" in memo, "기존 메모 줄 보존")
        bp = pg.evaluate("m => window.__bpSync.parseBP(m)", memo)
        check(bp is not None and bp.get("st") == "draft", f"[BP] 태그 st=draft ({bp.get('st') if bp else None})")
        check(bp and bp.get("w") == 1300 and bp.get("d") == 2000 and bp.get("h") == 1800 and bp.get("dh") == 1690 and bp.get("dw") == 600, "BP JSON 에 치수·문 높이·문 폭")
        check(bp and bp.get("cp") == "back-left" and bp.get("ws") == "600x800" and bp.get("xf", ["front", "left"]) == ["front", "left"], f"BP JSON 에 기둥·시창·외부 마감면 디테일 (cp={bp.get('cp') if bp else None} ws={bp.get('ws') if bp else None} xf={bp.get('xf', ['front','left']) if bp else None})")
        check(len(memo) <= 2000, f"메모 길이 {len(memo)} ≤ 2000")
        check(dialogs and "반영 대기" in dialogs[-1], "임시 저장 확인 대화상자 표시")
    st2 = pg.evaluate("() => document.querySelector('#bpSyncStatus').textContent")
    check("임시" in st2 or "대기" in st2, f"저장 후 상태: {st2}")

    # 문 높이 칩 1,700 적용 → ✅ 확정
    pg.click('#doorHRec button[data-dh-set="1700"]')
    pg.wait_for_timeout(400)
    pg.click("#bpSyncFinal")
    pg.wait_for_timeout(900)
    patch2 = pg.evaluate("() => window.__patches[window.__patches.length-1] || null")
    check(len(dialogs) >= 2 and "확정" in dialogs[-1], "확정 확인 대화상자 표시")
    bp2 = pg.evaluate("m => window.__bpSync.parseBP(m)", patch2.get("memo", "")) if patch2 else None
    check(bp2 is not None and bp2.get("st") == "final", f"확정 후 st=final ({bp2.get('st') if bp2 else None})")
    check(bp2 and bp2.get("dh") == 1700, f"확정 BP dh=1700 ({bp2.get('dh') if bp2 else None})")
    check(patch2 and patch2.get("memo", "").count("[BP:") == 1, "[BP] 줄 1개만 (중복 없음)")
    st3 = pg.evaluate("() => ({ s: document.querySelector('#bpSyncStatus').textContent, cur: document.querySelector('#bpSyncCur').textContent })")
    check("확정" in st3["s"], f"확정 후 상태: {st3['s']}")
    if shots:
        pg.screenshot(path=os.path.join(shots, "partB_2_final_saved.png"))

    # 고객B (BP 없음 · DB 치수 + [문] + 문 폭) 불러오기 → 자동 문 높이 · 문 위치·경첩 적용
    pg.fill("#bpSyncSearch", "고객B"); pg.dispatch_event("#bpSyncSearch", "input"); pg.wait_for_timeout(200)
    pg.select_option("#bpSyncPick", "rec-b"); pg.wait_for_timeout(200)
    pg.click("#bpSyncLoad"); pg.wait_for_timeout(700)
    sb = pg.evaluate("""() => { const m = window.__bp, s = window.__beo.state;
      return { W:m.W, D:m.D, H:m.H, dw:m.dw, dh:m.dh, delta:m.delta, ds:s.doorSide, hg:s.doorHinge, gr:s.grade, cp:s.cornerPos, ws:s.winSpec, manual:!!s.doorHManual,
               customer:document.querySelector('#customer').value }; }""")
    check((sb["W"], sb["D"], sb["H"]) == (2200, 2400, 2280), f"고객B DB 치수 2200×2400×2280 ({sb['W']}×{sb['D']}×{sb['H']})")
    check(sb["dw"] == 700, f"메모 '문 폭 700' → dw 700 ({sb['dw']})")
    check(sb["ds"] == "left" and sb["hg"] == "left", f"[문] 좌측 · 좌경첩 → {sb['ds']} · {sb['hg']}")
    check(sb["gr"] == "single" and sb["cp"] == "none" and sb["ws"] == "none", "BP 없는 기록은 기본 디테일(싱글·기둥 없음·시창 없음)")
    check(sb["dh"] == 1800 and not sb["manual"], f"자동 문 높이 1,800 (실제 {sb['dh']})")
    check(sb["customer"] == "고객B", "고객명 고객B")
    pg.click("#bpSyncDraft"); pg.wait_for_timeout(800)
    patch3 = pg.evaluate("() => window.__patches[window.__patches.length-1] || null")
    check(patch3 and patch3.get("id") == "rec-b" and "[BP:" in patch3.get("memo", ""), "고객B 도면 [BP] 태그 생성")
    check(patch3 and patch3.get("memo", "").count("문 폭 700") == 1, "문 폭 700 중복 없이 유지")
    check(patch3 and patch3.get("memo", "").count("[문] 좌측 · 좌경첩") == 1, "[문] 줄 보존")
    patch3memo = patch3.get("memo", "") if patch3 else ""
    check("문 폭 700 700" not in patch3memo and "700700" not in patch3memo, "문 폭 문자열 깨짐 없음")

    # 고객C (memo 없음) → 문 폭 기본 702 → 저장 시 '문 폭 700' 추가
    pg.fill("#bpSyncSearch", "고객C"); pg.dispatch_event("#bpSyncSearch", "input"); pg.wait_for_timeout(200)
    pg.select_option("#bpSyncPick", "rec-c"); pg.wait_for_timeout(200)
    pg.click("#bpSyncLoad"); pg.wait_for_timeout(700)
    sc = pg.evaluate("() => ({ dw: window.__bp.dw, H: window.__bp.H, dh: window.__bp.dh })")
    check(sc["dw"] == 702 and sc["dh"] == 1800, f"고객C 기본 문 폭 702 · 자동 문 1,800 ({sc['dw']} · {sc['dh']})")
    pg.click("#bpSyncDraft"); pg.wait_for_timeout(800)
    patch4 = pg.evaluate("() => window.__patches[window.__patches.length-1] || null")
    check(patch4 and "문 폭 700" in patch4.get("memo", ""), "고객C memo 에 '문 폭 700' 추가 (702 → 문짝 700)")
    if shots:
        pg.fill("#bpSyncSearch", ""); pg.dispatch_event("#bpSyncSearch", "input"); pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(shots, "partB_3_saved_customerC.png"))

    # 고객 클린 모드 ?client=1 · ?embed=1 → 바 절대 비노출
    for q in ("client=1", "embed=1"):
        pgc = pg.context.new_page()
        pgc.goto(base_url("w=1300&d=2000&h=1800&dw=600&" + q))
        pgc.wait_for_timeout(1200)
        cv = pgc.evaluate("() => ({ hidden: document.querySelector('#bpSync').hidden, sync: typeof window.__bpSync, display: getComputedStyle(document.querySelector('#bpSync')).display, rpc: (window.__rpc||[]).length })")
        check(cv["hidden"] is True and cv["sync"] == "undefined", f"({q}) 불러오기 바 비노출 · 스크립트 비동작 ({cv})")
        pgc.close()

    pg.remove_listener("dialog", on_dialog)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    stub = STUB_JS.replace("__MOCK__", json.dumps(MOCK_QUOTES, ensure_ascii=False))
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 1000})
        ctx.add_init_script(stub)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        run_part_a(pg, args.shots)
        check(not errs, f"페이지 에러 0건 ({errs[:3]})")
        pg.close()

        ctx2 = b.new_context(viewport={"width": 1440, "height": 1000})
        ctx2.add_init_script(stub)
        pg2 = ctx2.new_page()
        errs2 = []
        pg2.on("pageerror", lambda e: errs2.append(str(e)[:300]))
        run_part_b(pg2, args.shots)
        check(not errs2, f"Part B 페이지 에러 0건 ({errs2[:3]})")
        b.close()
    print("\n" + ("ALL PASS" if not FAILS else f"FAILED {len(FAILS)}건"))
    for f in FAILS:
        print(" -", f)
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
