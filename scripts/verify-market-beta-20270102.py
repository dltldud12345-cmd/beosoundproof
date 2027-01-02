#!/usr/bin/env python3
"""market-beta.html 2027-01-02.2 — 실측 크기 탭(용도 제거) · 도면 썸네일 · 상태 스트립 · 법무 안내 검증

    python3 scripts/verify-market-beta-20270102.py --out /workspace/shots/market-beta-v2-test \
        [--before-root <origin/main 체크아웃 경로>]

· 로컬 정적 서버 + Playwright(Chromium). 외부 요청 0 · 쓰기 0.
· 검증: 정적 가드(V0) · 베타 격리(V1) · 데이터(V2) · 390 런타임/탭/필터/상세/법무(V3~V12) ·
        360·1440 회귀(V13~V14) · 캡처.
"""
import argparse
import functools
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8895

ALLOWED_CARD_KEYS = {
    "card_id", "summary_title", "brand", "booth_type", "grade", "shape", "purpose", "w_mm", "d_mm", "h_mm",
    "dims_estimated", "dims_basis", "dims_note", "area_m2", "area_basis", "region_city", "region_district",
    "price", "price_note", "status", "sources", "first_seen", "checked_at", "expires_at", "tags", "notes",
    "photo_source", "photo_note", "images", "duplicate_sources", "merge_note",
}
ALLOWED_SOURCE_KEYS = {"platform", "url", "price", "status", "checked_at"}
PLATFORMS = {"daangn", "joongna", "bunjang"}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(port, directory):
    srv = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(directory)))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run(cmd):
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


class Checker:
    def __init__(self):
        self.rows = []
        self.ok = True

    def add(self, vid, name, cond, detail=""):
        ok = bool(cond)
        self.rows.append({"id": vid, "name": name, "pass": ok, "detail": str(detail)[:400]})
        if not ok:
            self.ok = False
        print(("  ✅ " if ok else "  ❌ ") + vid + " " + name + ((" — " + str(detail)[:200]) if detail else ""))


def new_page(browser, w, h, mobile=True):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                              is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    errs, cerrs = [], []
    pg.on("pageerror", lambda e: errs.append("PAGEERR:" + str(e)))
    pg.on("console", lambda m: cerrs.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs, cerrs


def pyeong_of(c):
    if Number_ok(c.get("area_m2")):
        return float(c["area_m2"]) / 3.305785
    w, d = c.get("w_mm"), c.get("d_mm")
    if w and d:
        return (w * d / 1e6) / 3.305785
    return None


def Number_ok(v):
    try:
        return v is not None and float(v) > 0
    except Exception:  # noqa: BLE001
        return False


def bucket(c):
    p = pyeong_of(c)
    if p is None:
        return "unknown"
    if p < 1.0:
        return "phone"
    if p < 1.5:
        return "single"
    if p < 2.5:
        return "supersingle"
    return "double"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/market-beta-v2-test")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--before-root", default="")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    BASE = f"http://127.0.0.1:{args.port}"
    ck = Checker()

    html = (ROOT / "market-beta.html").read_text(encoding="utf-8")
    data = json.loads((ROOT / "assets" / "data" / "market-beta-listings.json").read_text(encoding="utf-8"))
    cards = data["cards"]
    by = {c["card_id"]: c for c in cards}
    live = [c for c in cards if c["status"] in ("active", "reserved")]

    # ---------- V0 정적 게이트 ----------
    rc, so = run([sys.executable, "scripts/check-copy-guard.py", "--strict"])
    ck.add("V0a", "copy-guard --strict 0건", rc == 0 and "검출 0건" in so, so.splitlines()[-1] if so else "")
    rc2, so2 = run([sys.executable, "scripts/check-copy-guard.py", "--group", "all", "--strict", "--path", "market-beta.html"])
    ck.add("V0b", "copy-guard all(확장·엄격 포함) 0건", rc2 == 0 and "검출 0건" in so2, so2.splitlines()[-1] if so2 else "")
    rc3, so3 = run([sys.executable, "scripts/check-pr-integrity.py", "--only", "html"])
    ck.add("V0c", "pr-integrity HTML PASS", rc3 == 0, so3.splitlines()[-1] if so3 else "")
    js_ok, js_detail = True, ""
    try:
        import esprima
        n_js = 0
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", html, re.I | re.S):
            if "src=" in m.group(1).lower() or "application/ld+json" in m.group(1):
                continue
            esprima.parseScript(m.group(2))
            n_js += 1
        js_detail = f"인라인 스크립트 {n_js}개 esprima PASS (CI node --check 가 정본)"
    except Exception as e:  # noqa: BLE001
        js_ok, js_detail = False, str(e)[:200]
    ck.add("V0d", "인라인 JS 문법", js_ok, js_detail)

    # ---------- V1 베타 격리 ----------
    ck.add("V1a", "meta robots noindex,nofollow", '<meta name="robots" content="noindex,nofollow">' in html)
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    rel = (ROOT / "relocation.html").read_text(encoding="utf-8")
    ck.add("V1b", "사이트맵·index 내비에 market-beta 없음",
           "market-beta" not in sm and "market-beta" not in idx and "market-beta" not in rel,
           f"sitemap={sm.count('market-beta')} index={idx.count('market-beta')} relocation={rel.count('market-beta')}")
    try:
        base = subprocess.check_output(["git", "merge-base", "origin/main", "HEAD"], cwd=str(ROOT)).decode().strip()
    except Exception:  # noqa: BLE001
        base = "origin/main"
    rc4, so4 = run(["git", "diff", "--name-only", base, "--", "index.html", "assets/index-market.js", "admin.html"])
    ck.add("V1c", "index.html · assets/index-market.js · admin.html 0줄 수정 (merge-base 대비)", rc4 == 0 and so4 == "",
           so4 or f"diff 없음 · base={base[:7]}")
    rc5, so5 = run(["git", "diff", "--name-only", base])
    changed = [x for x in so5.splitlines() if x.strip()]
    allowed_changed = {"market-beta.html", "assets/data/market-beta-listings.json",
                       "scripts/verify-market-beta-20270102.py", "scripts/verify-market-beta-20270101.py"}
    ck.add("V1d", "변경 파일이 market-beta.html · 데이터 JSON · 검증 스크립트뿐", set(changed) <= allowed_changed, changed)

    # ---------- V2 데이터 ----------
    cnt = {k: sum(1 for c in cards if c["status"] == k) for k in ("active", "reserved", "sold")}
    ck.add("V2a", "카드 31건 · 활성 29건(판매중 24·예약중 5·거래완료 2) — 목표 25~30 충족",
           len(cards) == 31 and cnt == {"active": 24, "reserved": 5, "sold": 2} and 25 <= len(live) <= 30,
           f"cards={len(cards)} active={cnt['active']} reserved={cnt['reserved']} sold={cnt['sold']} live={len(live)}")
    meta = data["meta"]
    ck.add("V2b", "meta 통계 == 실제 집계 · checked_at 2027-01-02 · KST 시각",
           meta.get("stats", {}).get("active") == cnt["active"] and meta.get("stats", {}).get("reserved") == cnt["reserved"]
           and meta.get("checked_at") == "2027-01-02" and str(meta.get("checked_at_kst", "")).startswith("2027-01-02T"),
           meta.get("checked_at_kst"))

    bad_keys, bad_src = [], []
    for c in cards:
        extra = set(c.keys()) - ALLOWED_CARD_KEYS
        if extra:
            bad_keys.append((c["card_id"], sorted(extra)))
        for s in c.get("sources", []):
            extra2 = set(s.keys()) - ALLOWED_SOURCE_KEYS
            if extra2:
                bad_src.append((c["card_id"], sorted(extra2)))
    ck.add("V2c", "카드·출처 키 화이트리스트만 (type_image 등 제거)", not bad_keys and not bad_src, (bad_keys + bad_src)[:4])

    urls, platforms, bad_url = [], set(), []
    for c in cards:
        for s in c["sources"]:
            urls.append(s["url"])
            platforms.add(s["platform"])
            if not (s["url"].startswith("https://") and any(h in s["url"] for h in (
                    "daangn.com/", "joongna.com/", "bunjang.co.kr/"))):
                bad_url.append(s["url"])
    ck.add("V2d", "출처는 당근·중고나라·번개장터뿐 · https · URL 중복 0 · beosoundproof 링크 0",
           platforms == PLATFORMS and not bad_url and len(urls) == len(set(urls))
           and "beosoundproof.com" not in json.dumps(cards, ensure_ascii=False),
           f"platforms={sorted(platforms)} urls={len(urls)} unique={len(set(urls))} bad={bad_url[:2]}")

    card_json = json.dumps(cards, ensure_ascii=False)
    leak_bits = ["karroter", "supabase.co", '"seller"', "description", "010-", "닉네임", "@"]
    leaked = [b for b in leak_bits if b in card_json]
    n_http = card_json.count("http")
    n_http_expected = len(urls) + sum(len(c.get("duplicate_sources", [])) for c in cards)
    ck.add("V2e", "판매자 닉네임·연락처·원문 본문·사진 URL 0 (http 는 출처·중복출처 URL 만)",
           not leaked and n_http == n_http_expected, f"{leaked} http={n_http}/{n_http_expected}")

    r14 = by["mb-r14"]
    imgs = r14.get("images") or []
    img_ok = len(imgs) == 4 and r14.get("photo_source") == "seller_provided" and all(
        (ROOT / im["src"]).exists() for im in imgs)
    ck.add("V2f", "PR #606/#607 보존 — mb-r14 판매자 제공 실사 4장 · 파일 존재", img_ok,
           [im["src"].split("/")[-1] for im in imgs])
    ck.add("V2g", "type_image · '유형 대표 이미지' · '베오방음 장터' 잔존 0",
           "type_image" not in html and "type_image" not in card_json and "유형 대표" not in html
           and "베오방음 장터" not in html and "베오방음 장터" not in card_json)

    merged = [c for c in cards if c.get("duplicate_sources")]
    m_bad = []
    for c in merged:
        src_urls = [s["url"] for s in c["sources"]]
        dup = [d["url"] for d in c["duplicate_sources"]]
        if len(src_urls) != 1 + len(dup) or not set(dup) <= set(src_urls) or src_urls[0] in dup:
            m_bad.append((c["card_id"], src_urls, dup))
    ck.add("V2h", "중복 병합 카드 9장(중복 출처 11건) — sources = 대표 1 + duplicate_sources",
           len(merged) == 9 and sum(len(c["duplicate_sources"]) for c in merged) == 11 and not m_bad,
           [(c["card_id"], len(c["sources"])) for c in merged] if not m_bad else m_bad[:2])

    buckets = {"phone": 0, "single": 0, "supersingle": 0, "double": 0, "unknown": 0}
    for c in live:
        buckets[bucket(c)] += 1
    ck.add("V2i", "실측 면적 버킷 — 폰부스 8 · 싱글 6 · 슈퍼싱글 11 · 더블·대형 4 (합 29, 면적 미상 0)",
           buckets == {"phone": 8, "single": 6, "supersingle": 11, "double": 4, "unknown": 0}, buckets)

    price_bad = [c["card_id"] for c in cards
                 if c["price"] != min(s["price"] for s in c["sources"] if s["price"] is not None)]
    ck.add("V2j", "카드 가격 == 출처 최저 표시가 (repSource 정렬 규칙과 일치)", not price_bad, price_bad[:4])

    chk_bad = [c["card_id"] for c in cards if c["checked_at"] != "2027-01-02"
               or any(s["checked_at"] != "2027-01-02" for s in c["sources"])]
    ck.add("V2k", "모든 카드·출처 checked_at = 2027-01-02 (전수 재확인)", not chk_bad, chk_bad[:4])
    ck.add("V2l", "purpose 는 데이터에만 — 화면·필터·탭에 미사용 (html 에 PURPOSE_/purpose 없음)",
           "PURPOSE_OPTS" not in html and "data-purpose" not in html and '"용도"' not in html and "용도 빠른" not in html)

    srv = serve(args.port, ROOT)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---------- V3 390×844 기본 ----------
        ctx, pg, errs, cerrs = new_page(browser, 390, 844)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(400)
        n = pg.locator(".card").count()
        ck.add("V3a", "390 기본 노출 29건(판매중+예약중, 거래완료 숨김) · 매물 29건",
               n == 29 and pg.inner_text("#count") == "매물 29건", f"{n} / {pg.inner_text('#count')}")
        sw = pg.evaluate("document.documentElement.scrollWidth")
        ck.add("V3b", "390 가로 넘침 0 · JS 에러 0 · 콘솔 에러 0", sw <= 390 and not errs and not cerrs, f"sw={sw} errs={errs[:2]} cerrs={cerrs[:2]}")

        st = pg.inner_text("#statusline").replace("\n", " ")
        ck.add("V3c", "상단 상태 스트립 — 마지막 확인 2027.01.02 18:53 · 판매중 24 · 예약중 5 · 거래완료 2",
               "마지막 확인 2027.01.02 18:53" in st and "판매중 24" in st and "예약중 5" in st and "거래완료 2" in st, st)

        tabs = pg.eval_on_selector_all(".sizetab", "els => els.map(e => [e.querySelector('span').textContent, e.querySelector('i').textContent, e.getAttribute('aria-selected'), e.title])")
        ck.add("V3d", "실측 크기 탭 5개 — 전체29 · 폰부스8 · 싱글6 · 슈퍼싱글11 · 더블·대형4 (툴팁에 평수 경계)",
               [t[0] for t in tabs] == ["전체", "폰부스", "싱글", "슈퍼싱글", "더블·대형"]
               and [t[1] for t in tabs] == ["29", "8", "6", "11", "4"] and tabs[0][2] == "true"
               and "1.0평" in tabs[1][3] and "2.5평" in tabs[4][3], tabs)

        hint = pg.inner_text("#sizehint")
        ck.add("V3e", "평수 경계 안내 1줄 (폰부스 1.0평 미만 · 싱글 1.0~1.5 · 슈퍼싱글 1.5~2.5 · 더블·대형 2.5+)",
               "1평=3.3㎡" in hint and "폰부스 1.0평 미만" in hint and "슈퍼싱글 1.5~2.5평" in hint, hint[:80])

        chips = pg.eval_on_selector_all("#mchips .chip", "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
        ck.add("V3f", "드롭다운 칩 4개 — 가격대·지역·제조사·상태 (용도 없음)", [c.replace(" ", "") for c in chips] == ["가격대", "지역", "제조사", "상태"], chips)

        lay = pg.evaluate("""() => { const cs=[...document.querySelectorAll('.card')];
          const fully=cs.filter(c=>{const r=c.getBoundingClientRect(); return r.bottom<=window.innerHeight && r.top>=0;}).length;
          const hero=document.querySelector('.hero').getBoundingClientRect();
          return {fully, heroH: Math.round(hero.height), firstTop: Math.round(cs[0].getBoundingClientRect().top)}; }""")
        ck.add("V3g", "첫 화면(390×844)에 카드 2장 이상 완전 노출 · 첫 카드 top ≤ 450", lay["fully"] >= 2 and lay["firstTop"] <= 450, lay)
        pg.screenshot(path=str(out / "after-list-390.png"))
        pg.screenshot(path=str(out / "after-list-390-full.png"), full_page=True)

        # 썸네일: r14 실사 사진 1장 + 나머지 28장 참고 도면(자체 SVG)
        th = pg.evaluate("""() => [...document.querySelectorAll('.card')].map(c => ({
            id: c.dataset.cardId, label: (c.querySelector('.thumb-label')||{}).textContent || '',
            plan: !!c.querySelector('.thumb .plan-wrap svg.plan'), img: !!c.querySelector('.thumb img.thumb-photo'),
            pb: (c.querySelector('.photo-badge')||{}).textContent || '', mb: (c.querySelector('.merge-badge')||{}).textContent || ''}))""")
        photo_cards = [t for t in th if t["img"]]
        plan_cards = [t for t in th if t["plan"]]
        ck.add("V3h", "썸네일 — 실사 사진은 mb-r14 1장(4장 배지)뿐, 나머지 28장은 '참고 도면' 도면 SVG",
               len(photo_cards) == 1 and photo_cards[0]["id"] == "mb-r14" and photo_cards[0]["label"] == "실사 사진"
               and photo_cards[0]["pb"] == "4장" and len(plan_cards) == 28
               and all(t["label"] == "참고 도면" and not t["img"] for t in plan_cards),
               f"photo={len(photo_cards)} plan={len(plan_cards)}")
        ratio_bad = pg.evaluate("""() => { const bad=[]; document.querySelectorAll('.card').forEach(c=>{
            const svg=c.querySelector('.thumb svg.plan'); if(!svg) return;
            const w=Number(svg.dataset.w), d=Number(svg.dataset.d); if(!w||!d) return;
            const rw=Number(svg.querySelector('.plan-wall').getAttribute('width')), rh=Number(svg.querySelector('.plan-wall').getAttribute('height'));
            if (Math.abs(rw/rh - w/d) > 0.03) bad.push([c.dataset.cardId, rw/rh, w/d]);
          }); return bad; }""")
        ck.add("V3i", "도면 썸네일 28장 모두 실제 W×D 비율(±0.03) 탑뷰 · 문 열림 호 포함",
               not ratio_bad and pg.locator(".card .thumb svg.plan path.plan-door").count() == 28, ratio_bad[:3])

        ov = pg.evaluate("""() => [...document.querySelectorAll('.card')].filter(c => {
            const top=c.querySelector('.card-top'); return top.scrollWidth > top.clientWidth + 1; }).map(c=>c.dataset.cardId)""")
        ck.add("V3j", "카드 상단 한 줄 넘침 0 (병합 3곳 카드는 +1 표기)", not ov, ov[:5])
        merged_badges = {t["id"]: t["mb"] for t in th if t["mb"]}
        mb_vals = list(merged_badges.values())
        ck.add("V3k", "병합 카드 배지 — 3곳 ×2(r27·r28) · 2곳 ×7", mb_vals.count("3곳") == 2 and mb_vals.count("2곳") == 7,
               {k: v for k, v in merged_badges.items()})

        # ---------- V4 탭 클릭 · URL ----------
        pg.locator('.sizetab[data-area="phone"]').click()
        pg.wait_for_timeout(250)
        n_phone = pg.locator(".card").count()
        url_phone = pg.evaluate("location.search")
        card_areas = pg.eval_on_selector_all(".card .area-badge", "els => els.map(e => e.textContent)")
        ok_phone = n_phone == 8 and "area=phone" in url_phone and all(float(a.split("평")[0]) < 1.0 for a in card_areas)
        ck.add("V4a", "폰부스 탭 — 8건 · ?area=phone · 전 카드 1.0평 미만 · 활성 칩 '폰부스'",
               ok_phone and pg.locator('#activebar .fchip').inner_text().startswith("폰부스") and "매물 8건" == pg.inner_text("#count"),
               f"{n_phone} {url_phone} {card_areas}")
        pg.screenshot(path=str(out / "after-phone-390.png"))
        res_counts = {}
        for key, exp in [("single", 6), ("supersingle", 11), ("double", 4), ("", 29)]:
            pg.locator(f'.sizetab[data-area="{key}"]').click()
            pg.wait_for_timeout(180)
            res_counts[key or "all"] = pg.locator(".card").count()
        ck.add("V4b", "싱글 6 · 슈퍼싱글 11 · 더블·대형 4 · 전체 복귀 29", res_counts == {"single": 6, "supersingle": 11, "double": 4, "all": 29}, res_counts)

        # 싱글 탭 카드가 정말 1.0~1.5평인지
        pg.locator('.sizetab[data-area="single"]').click()
        pg.wait_for_timeout(200)
        sg_ids = pg.eval_on_selector_all(".card", "els => els.map(c => c.dataset.cardId)")
        ck.add("V4c", "싱글 탭 = 1.0~1.5평 미만 카드만", len(sg_ids) == 6 and all(1.0 <= pyeong_of(by[i]) < 1.5 for i in sg_ids),
               [(i, round(pyeong_of(by[i]), 2)) for i in sg_ids])
        pg.locator('.sizetab[data-area=""]').click()
        pg.wait_for_timeout(200)

        # ---------- V5 드롭다운 필터(지역·가격대) — 데이터 교차 검증 ----------
        def expect(filter_fn):
            return sum(1 for c in live if filter_fn(c))
        pg.locator('.chip[data-open="region"]').click()
        pg.wait_for_timeout(250)
        sheet_opts = pg.eval_on_selector_all("#modal-body .sopt", "els => els.map(e => [e.querySelector('span').textContent, e.querySelector('i').textContent])")
        seoul_n = expect(lambda c: c["region_city"] == "서울")
        seoul_opt = [o for o in sheet_opts if o[0] == "서울"]
        ck.add("V5a", "지역 바텀시트 — 서울 건수 = 데이터 집계", bool(seoul_opt) and int(seoul_opt[0][1]) == seoul_n and
               sheet_opts[0][0] == "전체" and int(sheet_opts[0][1]) == 29, f"서울 {seoul_opt} expect {seoul_n}")
        pg.locator('#modal-body .sopt', has_text="서울").first.click()
        pg.wait_for_timeout(300)
        ck.add("V5b", "서울 선택 → 카드 수 = 데이터 집계 · ?region=서울 · 필터 바텀시트 닫힘",
               pg.locator(".card").count() == seoul_n and "region=" in pg.evaluate("decodeURIComponent(location.search)")
               and pg.locator("#modal").is_hidden(), f"{pg.locator('.card').count()} vs {seoul_n}")

        # 지역=서울 + 가격대 50~100만
        pg.locator('.chip[data-open="price"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#modal-body .sopt', has_text="50~100만 원").first.click()
        pg.wait_for_timeout(300)
        exp2 = expect(lambda c: c["region_city"] == "서울" and 500000 < c["price"] <= 1000000)
        ck.add("V5c", "서울 + 50~100만 원 교차 필터 = 데이터 집계", pg.locator(".card").count() == exp2 and exp2 > 0,
               f"{pg.locator('.card').count()} vs {exp2}")
        # 조건 초기화
        pg.locator('#activebar .reset').click()
        pg.wait_for_timeout(250)
        ck.add("V5d", "조건 초기화 → 29건 · URL 파라미터 제거", pg.locator(".card").count() == 29 and pg.evaluate("location.search") == "",
               pg.evaluate("location.search"))

        # ---------- V6 카드형 전환 ----------
        pg.locator('.vbtn[data-view="card"]').click()
        pg.wait_for_timeout(350)
        cols = pg.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length")
        ck.add("V6a", "카드형(갤러리) 2열 · view=card · 가로 넘침 0",
               cols == 2 and "view=card" in pg.evaluate("location.search")
               and pg.evaluate("document.documentElement.scrollWidth") <= 390, f"cols={cols}")
        pg.screenshot(path=str(out / "after-card-390.png"))
        pg.locator('.vbtn[data-view="list"]').click()
        pg.wait_for_timeout(250)
        ck.add("V6b", "리스트형 복귀", pg.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length") == 1)

        # ---------- V7 상세 시트 — 사진 없는 병합 카드 (r27) ----------
        pg.locator('.card[data-card-id="mb-r27"] .thumb').click()
        pg.wait_for_timeout(450)
        d27 = pg.evaluate("""() => { const m=document.getElementById('modal-body');
          return {plan: !!m.querySelector('.dt-planhero svg.plan'), label: (m.querySelector('.dt-photo .thumb-label')||{}).textContent||'',
                  head: (m.querySelector('.dt-title')||{}).textContent||'',
                  spec: [...m.querySelectorAll('.dt-spec > div')].map(r => r.querySelector('dt').textContent + '=' + r.querySelector('dd').textContent),
                  srcs: m.querySelectorAll('.dt-srcs > li').length,
                  outLinks: [...m.querySelectorAll('.dt-srcs a.cta-ghost')].map(a=>a.getAttribute('href')),
                  reloc: [...m.querySelectorAll('.dt-srcs a.cta-primary')].map(a=>a.getAttribute('href')),
                  merge: (m.querySelector('.dt-merge')||{}).textContent||'',
                  note: (m.querySelector('.dt-photo-note')||{}).textContent||'',
                  text: m.innerText }; }""")
        ck.add("V7a", "r27 상세 — 사진 대신 도면 히어로(참고 도면) · 안내 문구", d27["plan"] and d27["label"] == "참고 도면"
               and "참고 도면" in d27["note"] and "판매자 제공 사진이 없는" in d27["note"], d27["label"])
        ck.add("V7b", "r27 상세 — '용도' 행 0 · 치수(외경) 행 있음 · 최근 확인 2027-01-02",
               not any(s.startswith("용도") for s in d27["spec"]) and any(s.startswith("치수(외경)=") for s in d27["spec"])
               and any(s.startswith("최근 확인=2027-01-02") for s in d27["spec"]) and "용도" not in d27["text"], d27["spec"])
        ck.add("V7c", "r27 병합 3곳 — 출처별 원문 3 · 이전설치 견적 3 전부 link= 포함 · 병합 메모 노출",
               d27["srcs"] == 3 and len(d27["outLinks"]) == 3 and len(d27["reloc"]) == 3
               and all("link=" in r and "mode=buy" in r for r in d27["reloc"]) and "병합" in d27["merge"], d27["merge"])
        pg.screenshot(path=str(out / "after-detail-r27-390.png"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        ck.add("V7d", "Esc 닫기", pg.locator("#modal").is_hidden())

        # ---------- V8 상세 — 실사 사진 카드 (r14) ----------
        pg.locator('.card[data-card-id="mb-r14"] .thumb').click()
        pg.wait_for_timeout(400)
        g0 = pg.evaluate("""() => ({thumbs: document.querySelectorAll('#modal-body .gthumb').length,
            gmain: document.querySelector('#modal-body img.gmain').getAttribute('src'),
            label: (document.querySelector('#modal-body [data-gcount]')||{}).textContent||'',
            diagram: !!document.querySelector('#modal-body .dt-diagram'),
            photoNote: (document.querySelector('#modal-body .dt-photo-note')||{}).textContent||''})""")
        pg.locator('#modal-body .gthumb').nth(1).click()
        pg.wait_for_timeout(200)
        g1 = pg.evaluate("""() => ({gmain: document.querySelector('#modal-body img.gmain').getAttribute('src'),
            label: (document.querySelector('#modal-body [data-gcount]')||{}).textContent||''})""")
        ck.add("V8a", "r14 상세 — 판매자 제공 사진 4장 갤러리 · 썸네일 클릭 시 교체 · 보조 치수도 유지",
               g0["thumbs"] == 4 and g0["label"].endswith("1/4") and g1["label"].endswith("2/4")
               and g0["gmain"] != g1["gmain"] and g0["diagram"] and "판매자 직접 제공" in g0["photoNote"], (g0["label"], g1["label"]))
        pg.screenshot(path=str(out / "after-detail-r14-390.png"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(150)

        # ---------- V9 내경 표기 카드 r25 ----------
        pg.locator('.card[data-card-id="mb-r25"] .thumb').click()
        pg.wait_for_timeout(350)
        spec25 = pg.eval_on_selector_all("#modal-body .dt-spec > div", "els => els.map(r => r.querySelector('dt').textContent + '=' + r.querySelector('dd').textContent)")
        ck.add("V9a", "r25 — 치수(내경) 라벨 · 예상 면적 내경 기준", any(s.startswith("치수(내경)=") for s in spec25)
               and any("내경 기준" in s for s in spec25), spec25[:4])
        pg.keyboard.press("Escape")

        # ---------- V10 이전견적 직결 — 모든 카드 link= + utm ----------
        rels = pg.eval_on_selector_all(".card .cta-primary", "els => els.map(e => [e.closest('.card').dataset.cardId, e.getAttribute('href')])")
        bad_rels = []
        for cid, href in rels:
            src = by[cid]["sources"][0]
            if not (href.startswith("relocation.html?mode=buy&link=" + quote(src["url"], safe=""))
                    and "utm_source=market_beta" in href and "utm_medium=card" in href and "utm_content=" + cid in href):
                bad_rels.append((cid, href[:120]))
        ck.add("V10a", "29개 카드 '이전견적' — 전부 원문 link= 프리필 + utm (예외 0)", len(rels) == 29 and not bad_rels, bad_rels[:2])

        # ---------- V11 법무·오해 방지 카피 ----------
        nots = pg.eval_on_selector_all(".notice", "els => els.map(e => e.innerText)")
        reqs = pg.eval_on_selector_all(".notice a.req", "els => els.map(e => [e.textContent, e.getAttribute('href')])")
        ck.add("V11a", "원작자 삭제·정정 요청 링크 — 상단·푸터 2곳 · mailto · 문구",
               len(reqs) == 2 and all(t == "원작자 삭제·정정 요청" and h.startswith("mailto:danielee96@naver.com") for t, h in reqs), reqs[:1])
        ck.add("V11b", "면책 고지 — '외부 매물'·'베오방음이 판매하거나 시공한 매물이 아닙니다'·가격 변동·판매완료/삭제 가능",
               len(nots) == 2 and all("공개된 외부 매물" in t and "베오방음이 판매하거나 시공한 매물이 아닙니다" in t
                                      and "변동되거나 판매완료·삭제될 수 있으니" in t and "참고 도면" in t for t in nots),
               [len(t) for t in nots])
        hero_txt = pg.inner_text(".hero")
        ck.add("V11c", "히어로 — '외부 중고 매물'·'베오방음이 판매하거나 시공한 매물 사진이 아닙니다'·참고 도면 안내",
               "외부 중고 매물" in hero_txt and "베오방음이 판매하거나 시공한 매물 사진이 아닙니다" in hero_txt and "참고 도면" in hero_txt)
        body_txt = pg.inner_text("body")
        ck.add("V11d", "화면 문구에 '용도' UI 0 · '유형 대표 이미지' 0", "용도" not in body_txt and "유형 대표" not in body_txt)
        ctx.close()

        # ---------- V12 360×844 ----------
        ctx, pg, errs, cerrs = new_page(browser, 360, 844)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(300)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        tab_ok = pg.evaluate("""() => { const t=[...document.querySelectorAll('.sizetab')];
            return t.length===5 && t.every(b => b.getBoundingClientRect().height >= 44); }""")
        ck.add("V12a", "360 — 가로 넘침 0 · 탭 5개 터치 44px+ · 에러 0", sw <= 360 and tab_ok and not errs, f"sw={sw}")
        pg.screenshot(path=str(out / "after-360.png"))
        ctx.close()

        # ---------- V13 1440×900 ----------
        ctx, pg, errs, cerrs = new_page(browser, 1440, 900, mobile=False)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(400)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        cols = pg.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length")
        side_groups = pg.eval_on_selector_all("#side .fgrp-t", "els => els.map(e => e.textContent)")
        tabs_vis = pg.locator("#sizetabs").is_visible()
        ck.add("V13a", "1440 — 좌측 필터 4그룹(가격대·지역·제조사·상태)만 · 상단 실측 크기 탭 노출 · 1열 리스트 · 넘침 0",
               pg.locator("#side").is_visible() and side_groups == ["가격대", "지역", "제조사", "상태"] and tabs_vis
               and pg.locator("#grid.view-list").count() == 1 and cols == 1 and sw <= 1440 and not errs and not cerrs,
               f"side={side_groups} tabs={tabs_vis} cols={cols} sw={sw}")
        pg.screenshot(path=str(out / "after-1440.png"))
        pg.screenshot(path=str(out / "after-1440-full.png"), full_page=True)
        pg.locator('.vbtn[data-view="card"]').click()
        pg.wait_for_timeout(450)
        cols2 = pg.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length")
        ck.add("V13b", "1440 카드형 — 3열 갤러리 · 넘침 0", pg.locator("#grid.view-card").count() == 1 and cols2 == 3
               and pg.evaluate("document.documentElement.scrollWidth") <= 1440, f"cols={cols2}")
        pg.screenshot(path=str(out / "after-1440-card.png"))
        # 카드형 1440 → 상세 시트(도면 히어로) 한 장
        pg.locator('.card[data-card-id="mb-r31"]').click()
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(out / "after-detail-1440.png"))
        ctx.close()
        browser.close()
    srv.shutdown()

    # ---------- BEFORE 캡처(선택) + 00-compare-390.png ----------
    before_png = out / "before-390.png"
    if args.before_root and pathlib.Path(args.before_root).is_dir():
        psrv = serve(args.port + 1, pathlib.Path(args.before_root))
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx, pg, _, _ = new_page(b, 390, 844)
            pg.goto(f"http://127.0.0.1:{args.port + 1}/market-beta.html", wait_until="networkidle")
            pg.wait_for_selector(".card")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(before_png))
            b.close()
        psrv.shutdown()
    try:
        from PIL import Image, ImageDraw, ImageFont
        after_list = out / "after-list-390.png"
        after_card = out / "after-card-390.png"
        if before_png.exists() and after_list.exists() and after_card.exists():
            ims = [Image.open(x).convert("RGB") for x in (before_png, after_list, after_card)]
            H = max(i.height for i in ims)
            ims = [i.resize((int(i.width * H / i.height), H)) for i in ims]
            pad, gap, band = 28, 24, 82
            W = pad * 2 + sum(i.width for i in ims) + gap * 2
            canvas = Image.new("RGB", (W, band + H + pad), (233, 229, 220))
            dr = ImageDraw.Draw(canvas)
            fp = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
            font = ImageFont.truetype(fp, 30) if os.path.exists(fp) else ImageFont.load_default()
            labels = ["BEFORE · 용도 탭 (origin/main)", "AFTER · 실측 크기 탭 · 리스트형", "AFTER · 카드형(도면 썸네일)"]
            colors = [(70, 74, 70), (27, 110, 96), (27, 110, 96)]
            x = pad
            for im, lab, col in zip(ims, labels, colors):
                dr.text((x + 4, 22), lab, font=font, fill=col)
                canvas.paste(im, (x, band))
                dr.rectangle([x - 1, band - 1, x + im.width, band + H], outline=(14, 16, 15))
                x += im.width + gap
            canvas.save(out / "compare-390.png")
            ck.add("IMG", "캡처 compare-390.png (BEFORE | AFTER 리스트 | AFTER 카드)", (out / "compare-390.png").stat().st_size > 50000)
        else:
            ck.add("IMG", "compare-390.png", False, "before 캡처 없음(--before-root)")
    except Exception as e:  # noqa: BLE001
        ck.add("IMG", "compare-390.png", False, str(e)[:160])

    for fn in ["after-list-390.png", "after-card-390.png", "after-phone-390.png", "after-detail-r27-390.png",
               "after-detail-r14-390.png", "after-360.png", "after-1440.png", "after-1440-card.png"]:
        p = out / fn
        ck.add("IMG", f"캡처 {fn}", p.exists() and p.stat().st_size > 20000, f"{p.stat().st_size if p.exists() else 0}B")

    result = {"ok": ck.ok, "passed": sum(1 for r in ck.rows if r["pass"]), "total": len(ck.rows), "rows": ck.rows}
    (out / "verify-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{'PASS' if ck.ok else 'FAIL'} — {result['passed']}/{result['total']} · {out / 'verify-result.json'}")
    sys.exit(0 if ck.ok else 1)


if __name__ == "__main__":
    main()
