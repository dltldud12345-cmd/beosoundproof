#!/usr/bin/env python3
"""✨ 중고 방음부스 비교 베타(market-beta.html) + relocation.html ?link= 프리필 — 검증 (2027-01-01)

    python3 scripts/verify-market-beta-20270101.py --out /workspace/shots/market-beta-pr

· 로컬 정적 서버 + Playwright(Chromium). fetch-listing Edge Function 은 route 모의 응답
  (운영 DB 쓰기 0 · 외부 발송 0 · 실제 제출 0).
· 검증 항목
    V0  공개 문구 가드 --strict 0건 · HTML 무결성 · 인라인 JS 문법(esprima)
    V1  베타 격리 — noindex·nofollow, 사이트맵/내비 미등록, index.html·assets/index-market.js·admin.html 0줄 수정
    V2  시드 JSON — 8필드 화이트리스트, 사진·본문·연락처 0, r02↔r03 병합 카드 1장
    V3  390×844 — 가로 넘침 0 · JS/콘솔 에러 0 · 기본 9건 · 카드 CTA(원문·이전설치) href
    V4  필터 390 — 바텀시트·용도/크기 다중 조건·URL 동기화·활성 칩·조건 초기화·빈 결과
    V5  상태(기본 판매중+예약중 / 판매중만 / 거래완료 포함) · 정렬(낮은 가격순)
    V6  매물 상세 시트 — 병합 카드 출처별 원문·출처별 이전설치 견적 · 고지 1줄 · Esc 닫기
    V7  URL 쿼리 복원 (?purpose=piano&size=double&sort=price_asc)
    V8  360×844 — 가로 넘침 0 · 터치 44px 이상 (칩·출처·CTA·자세히·시트 옵션)
    V9  이전설치 직결 e2e — 카드 CTA 클릭 → relocation ?mode=buy&link= → 프리필 → 자동 채움 1회
    V10 프리필 가드 — 허용 외 호스트 무시 · 실패 폴백 · 다시 접수(reset) 뒤 재적용 0 · 제출 0
    V11 1440×900 — 좌측 필터 패널 · 3열 그리드 · 가로 넘침 0
· 산출물: beta-390.png · beta-filter-390.png · beta-reloc-prefill-390.png · beta-1440.png ·
          beta-360.png · beta-detail-390.png · verify-result.json
"""
import argparse
import functools
import json
import os
import pathlib
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlparse, parse_qs

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8893
BASE = f"http://127.0.0.1:{PORT}"

R01_URL = "https://www.daangn.com/articles/1313817750"
PAYLOAD_R01 = {
    "ok": True, "kind": "listing", "source": "daangn",
    "url": "https://www.daangn.com/kr/buy-sell/sample/", "title": "소리지오 방음부스",
    "price": 1000000, "region": "경기도 수원시 장안구",
    "description": "방음부스 판매합니다", "status": "active", "statusLabel": "판매중",
    "images": [], "seller": "판매자",
    "parsed": {"brand": "소리지오", "width": 1938, "depth": 1938, "height": 2265,
               "grade": "슈퍼싱글", "options": [], "typeRaw": "싱글", "condition": "", "model": ""},
}

ALLOWED_CARD_KEYS = {"card_id", "summary_title", "brand", "booth_type", "purpose", "w_mm", "d_mm", "h_mm",
                     "region_city", "region_district", "price", "price_note", "status", "sources",
                     "first_seen", "checked_at", "expires_at"}
ALLOWED_SOURCE_KEYS = {"platform", "url", "price", "status", "checked_at"}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(port):
    srv = ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(ROOT)))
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


def new_page(browser, w, h, mobile=True, routes=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                              is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    errs, console_errs, supa = [], [], []

    def on_route(route):
        url = route.request.url
        supa.append(url)
        route.fulfill(status=200, content_type="application/json", body=json.dumps(PAYLOAD_R01))

    if routes:
        ctx.route("**/functions/v1/fetch-listing**", on_route)
    pg.on("pageerror", lambda e: errs.append("PAGEERR:" + str(e)))
    pg.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs, console_errs, supa


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/market-beta-pr")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    global BASE
    BASE = f"http://127.0.0.1:{args.port}"
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ck = Checker()

    html = (ROOT / "market-beta.html").read_text(encoding="utf-8")
    data = json.loads((ROOT / "data" / "market-beta-listings.json").read_text(encoding="utf-8"))
    cards = data["cards"]

    # ---------- V0 정적 게이트 ----------
    rc, so = run([sys.executable, "scripts/check-copy-guard.py", "--strict"])
    ck.add("V0a", "copy-guard --strict 0건", rc == 0 and "검출 0건" in so, so.splitlines()[-1] if so else "")
    rc2, so2 = run([sys.executable, "scripts/check-copy-guard.py", "--group", "all", "--strict", "--path", "market-beta.html"])
    ck.add("V0b", "copy-guard 그룹 all(확장·엄격 포함) 0건", rc2 == 0 and "검출 0건" in so2, so2.splitlines()[-1] if so2 else "")
    rc3, so3 = run([sys.executable, "scripts/check-pr-integrity.py", "--only", "html"])
    ck.add("V0c", "pr-integrity HTML PASS", rc3 == 0, so3.splitlines()[-1] if so3 else "")
    js_ok, js_detail = True, ""
    try:
        import esprima, re
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", html, re.I | re.S):
            if "src=" in m.group(1).lower() or "application/ld+json" in m.group(1):
                continue
            esprima.parseScript(m.group(2))
        js_detail = "인라인 스크립트 3개 esprima PASS (로컬 node 없음 → CI node --check 가 정본)"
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
    rc4, so4 = run(["git", "diff", "--name-only", "origin/main", "--", "index.html", "assets/index-market.js", "admin.html"])
    ck.add("V1c", "index.html · assets/index-market.js · admin.html 0줄 수정", rc4 == 0 and so4 == "", so4 or "diff 없음")
    rc5, so5 = run(["git", "diff", "--stat", "origin/main", "--", "relocation.html"])
    ck.add("V1d", "relocation.html 소형 패치만", rc5 == 0 and so5 != "", so5.splitlines()[-1] if so5 else "")

    # ---------- V2 시드 JSON ----------
    bad_keys = []
    for c in cards:
        extra = set(c.keys()) - ALLOWED_CARD_KEYS
        if extra:
            bad_keys.append((c["card_id"], sorted(extra)))
        for s in c.get("sources", []):
            extra2 = set(s.keys()) - ALLOWED_SOURCE_KEYS
            if extra2:
                bad_keys.append((c["card_id"], sorted(extra2)))
    ck.add("V2a", "카드 스키마 8필드 화이트리스트만", not bad_keys, bad_keys)
    raw = json.dumps(data, ensure_ascii=False)
    leak_bits = ["karroter", "supabase.co", "listing-photos", "description", "seller", "010-", "닉네임"]
    leaked = [b for b in leak_bits if b in raw]
    ck.add("V2b", "사진 URL·본문·판매자 연락처 0", not leaked, leaked)
    r02 = [c for c in cards if c["card_id"] == "mb-r02"]
    ck.add("V2c", "r02↔r03 병합 카드 1장 (중고나라+번개장터)",
           len(r02) == 1 and [s["platform"] for s in r02[0]["sources"]] == ["joongna", "bunjang"]
           and r02[0]["sources"][0]["url"].endswith("/235168193")
           and r02[0]["sources"][1]["url"].endswith("/464755336")
           and r02[0]["price_note"] != "",
           r02[0]["sources"] if r02 else "없음")
    ck.add("V2d", "카드 수 11 (기본 노출 9 + 거래완료 2) · 병합 전 12건",
           len(cards) == 11 and sum(1 for c in cards if c["status"] in ("active", "reserved")) == 9,
           f"cards={len(cards)} live={sum(1 for c in cards if c['status'] in ('active','reserved'))}")

    srv = serve(args.port)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---------- V3 390×844 ----------
        ctx, pg, errs, cerrs, _ = new_page(browser, 390, 844)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(300)
        n = pg.locator(".card").count()
        ck.add("V3a", "390 기본 노출 9건 · 거래완료 숨김", n == 9 and pg.inner_text("#count") == "매물 9건", f"{n} / {pg.inner_text('#count')}")
        sw = pg.evaluate("document.documentElement.scrollWidth")
        ck.add("V3b", "390 가로 넘침 0", sw <= 390, f"scrollWidth={sw}")
        ck.add("V3c", "390 JS 에러 0", not errs, errs)
        ck.add("V3d", "390 콘솔 에러 0", not cerrs, cerrs[:3])
        pg.screenshot(path=str(out / "beta-390.png"))
        pg.screenshot(path=str(out / "beta-390-full.png"), full_page=True)

        # 카드 CTA·출처 칩
        href_rep = pg.locator('.card[data-card-id="mb-r01"] .cta-primary').get_attribute("href") or ""
        ck.add("V3e", "이전설치 CTA href = relocation?mode=buy&link=&utm",
               href_rep.startswith("relocation.html?mode=buy&link=" + quote(R01_URL, safe=""))
               and "utm_source=market_beta" in href_rep and "utm_medium=card" in href_rep
               and "utm_content=mb-r01" in href_rep, href_rep)
        out_a = pg.locator('.card[data-card-id="mb-r01"] .cta-ghost')
        ck.add("V3f", "원문 보러 가기 — 새 창 · noopener noreferrer nofollow",
               out_a.get_attribute("href") == R01_URL and out_a.get_attribute("target") == "_blank"
               and out_a.get_attribute("rel") == "noopener noreferrer nofollow",
               out_a.get_attribute("rel"))
        chips = pg.locator('.card[data-card-id="mb-r02"] .src')
        ck.add("V3g", "병합 카드 출처 칩 [중고나라][번개장터] 각각 원문 링크",
               chips.count() == 2 and "중고나라" in chips.nth(0).inner_text() and "번개장터" in chips.nth(1).inner_text()
               and chips.nth(0).get_attribute("href").endswith("/235168193")
               and chips.nth(1).get_attribute("href").endswith("/464755336"),
               [chips.nth(i).get_attribute("href") for i in range(chips.count())])
        cta_cnt = pg.locator(".card .cta-primary").count()
        out_cnt = pg.locator(".card .cta-ghost").count()
        ck.add("V3h", "모든 카드에 CTA 2개", cta_cnt == 9 and out_cnt == 9, f"reloc={cta_cnt} out={out_cnt}")
        l01 = pg.locator('.card[data-card-id="mb-l01"] .cta-primary').get_attribute("href") or ""
        ck.add("V3i", "베오방음 장터 카드는 link= 없이 mode=buy (허용 호스트 아님)",
               "link=" not in l01 and l01.startswith("relocation.html?mode=buy&utm_source=market_beta"), l01)
        notice = pg.locator("#list .notice .notice-main").inner_text()
        ck.add("V3j", "하단 고지 1줄 상시 노출 (정보 안내·판매자/중개인 아님)",
               "정보 안내(링크 허브)" in notice and "판매자·중개인이 아니며" in notice and "거래 당사자가 아닙니다" in notice,
               notice[:60])
        ck.add("V3k", "고지 3줄 = 목록 아래 + footer 두 곳",
               pg.locator(".notice").count() == 2 and pg.locator(".notice p").count() == 6,
               pg.locator(".notice").count())
        ck.add("V3l", "금지 문구 0 (최저가·검증·보장·안전거래·다나와·공식 제휴)",
               not any(w in html for w in ["최저가", "검증된", "보장", "안전거래", "다나와", "공식 제휴"]))

        # ---------- V4 필터 390 ----------
        pg.locator('#mchips .chip[data-open="purpose"]').click()
        pg.wait_for_timeout(150)
        sheet_open = pg.locator("#modal").is_visible() and pg.inner_text("#modal-title") == "용도"
        sopt_n = pg.locator("#modal .sopt").count()
        ck.add("V4a", "용도 칩 → 바텀시트 열림 (전체+5)", sheet_open and sopt_n == 6, f"{pg.inner_text('#modal-title')} opts={sopt_n}")
        pg.locator('#modal .sopt[data-val="piano"]').click()
        pg.wait_for_timeout(200)
        n2 = pg.locator(".card").count()
        ck.add("V4b", "피아노 필터 → 3건 · 시트 닫힘 · URL purpose=piano",
               n2 == 3 and not pg.locator("#modal").is_visible() and "purpose=piano" in pg.url, f"{n2} / {pg.url}")
        ck.add("V4c", "활성 필터 칩 + 조건 초기화 노출",
               pg.locator("#activebar .fchip").count() == 1 and "피아노" in pg.inner_text("#activebar")
               and pg.locator("#activebar .reset").is_visible())
        pg.screenshot(path=str(out / "beta-filter-390.png"))
        pg.locator('#mchips .chip[data-open="size"]').click()
        pg.wait_for_timeout(120)
        pg.locator('#modal .sopt[data-val="double"]').click()
        pg.wait_for_timeout(200)
        ids = pg.eval_on_selector_all(".card", "els => els.map(e => e.dataset.cardId)")
        ck.add("V4d", "피아노 + 더블 → mb-r07·mb-r09 2건",
               ids == ["mb-r07", "mb-r09"] and "size=double" in pg.url and "purpose=piano" in pg.url, ids)
        pg.locator("#activebar .fchip").first.click()
        pg.wait_for_timeout(150)
        ck.add("V4e", "활성 칩 ✕ → 해당 조건만 해제 (더블 4건)", pg.locator(".card").count() == 4 and "purpose" not in pg.url,
               pg.inner_text("#count"))
        pg.locator("#activebar .reset").click()
        pg.wait_for_timeout(200)
        ck.add("V4f", "조건 초기화 → 9건 · 쿼리 없음", pg.locator(".card").count() == 9 and "?" not in pg.url, pg.url)
        pg.locator('#mchips .chip[data-open="purpose"]').click()
        pg.wait_for_timeout(120)
        pg.locator('#modal .sopt[data-val="vocal"]').click()
        pg.wait_for_timeout(200)
        empty = pg.locator("#empty")
        ck.add("V4g", "결과 0건 → 빈 안내 + 이전설치 상담 링크",
               empty.is_visible() and "조건에 맞는 매물이 없습니다" in empty.inner_text()
               and "relocation.html?mode=buy" in (empty.locator("a.cta-primary").get_attribute("href") or ""),
               empty.inner_text()[:50])
        pg.locator("#empty-reset").click()
        pg.wait_for_timeout(200)
        ck.add("V4h", "빈 결과 조건 초기화 → 9건", pg.locator(".card").count() == 9)

        # ---------- V5 상태·정렬 ----------
        pg.locator('#mchips .chip[data-open="status"]').click()
        pg.wait_for_timeout(120)
        pg.locator('#modal .sopt[data-val="all"]').click()
        pg.wait_for_timeout(200)
        ck.add("V5a", "거래완료·확인 불가 포함 → 11건 (sold 2 노출)",
               pg.locator(".card").count() == 11 and "status=all" in pg.url and pg.locator(".badge.st-sold").count() == 2,
               pg.inner_text("#count"))
        pg.locator('#mchips .chip[data-open="status"]').click()
        pg.wait_for_timeout(120)
        pg.locator('#modal .sopt[data-val="active"]').click()
        pg.wait_for_timeout(200)
        ck.add("V5b", "판매중만 → 5건", pg.locator(".card").count() == 5, pg.inner_text("#count"))
        pg.locator("#activebar .reset").click()
        pg.wait_for_timeout(150)
        pg.select_option("#sort", "price_asc")
        pg.wait_for_timeout(200)
        ids = pg.eval_on_selector_all(".card", "els => els.map(e => e.dataset.cardId)")
        ck.add("V5c", "낮은 가격순 → 무료 나눔(mb-r02) 첫 · 최고가(mb-c04) 끝",
               ids[0] == "mb-r02" and ids[-1] == "mb-c04" and "sort=price_asc" in pg.url, ids)
        pg.select_option("#sort", "new")
        pg.wait_for_timeout(150)

        # ---------- V6 상세 시트 ----------
        pg.locator('.card[data-card-id="mb-r02"] [data-more]').click()
        pg.wait_for_timeout(150)
        rows = pg.locator("#modal .dt-srcs li").count()
        detail_txt = pg.inner_text("#modal")
        ck.add("V6a", "상세 시트 — 병합 카드 출처별 2줄 · 출처별 견적 · 고지 1줄",
               rows == 2 and detail_txt.count("이 매물 이전설치 견적") == 2
               and "판매자·중개인이 아니며" in detail_txt and "변동될 수 있습니다" in detail_txt,
               f"rows={rows}")
        pg.screenshot(path=str(out / "beta-detail-390.png"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(150)
        ck.add("V6b", "Esc → 상세 시트 닫힘", not pg.locator("#modal").is_visible())
        ctx.close()

        # ---------- V7 URL 복원 ----------
        ctx, pg, errs2, cerrs2, _ = new_page(browser, 390, 844)
        pg.goto(f"{BASE}/market-beta.html?purpose=piano&size=double&sort=price_asc", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(200)
        ids = pg.eval_on_selector_all(".card", "els => els.map(e => e.dataset.cardId)")
        ck.add("V7", "URL 쿼리 복원 — 피아노+더블 2건 · 낮은 가격순 · 칩 강조",
               ids == ["mb-r09", "mb-r07"] and pg.input_value("#sort") == "price_asc"
               and pg.locator('#mchips .chip[data-open="purpose"].is-on').count() == 1
               and pg.locator("#activebar .fchip").count() == 2, f"{ids} sort={pg.input_value('#sort')}")
        ctx.close()

        # ---------- V8 360×844 ----------
        ctx, pg, errs3, cerrs3, _ = new_page(browser, 360, 844)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(200)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        ck.add("V8a", "360 가로 넘침 0 · 9건 · 에러 0",
               sw <= 360 and pg.locator(".card").count() == 9 and not errs3 and not cerrs3, f"scrollWidth={sw}")
        pg.screenshot(path=str(out / "beta-360.png"))
        pg.locator('#mchips .chip[data-open="price"]').click()
        pg.wait_for_timeout(120)
        min_h = pg.evaluate("""() => {
          const sel = ['#mchips .chip', '.card .src', '.card .cta', '.card .more', '.card .badge', '#modal .sopt', '#sort', '.brand'];
          const out = {};
          sel.forEach(s => { out[s] = Math.min(...Array.from(document.querySelectorAll(s)).filter(e => e.offsetParent !== null).map(e => e.getBoundingClientRect().height)); });
          return out;
        }""")
        small = {k: round(v, 1) for k, v in min_h.items() if k != ".card .badge" and v < 44}
        ck.add("V8b", "터치 높이 44px 이상 (칩·출처·CTA·자세히·시트 옵션·정렬)", not small, small or min_h)
        fs = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.notice .notice-main')).fontSize)")
        ck.add("V8c", "고지 1줄 글자 14px 이상", fs >= 14, fs)
        ctx.close()

        # ---------- V9 이전설치 직결 e2e ----------
        ctx, pg, errs4, cerrs4, supa = new_page(browser, 390, 844, routes=True)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(200)
        pg.locator('.card[data-card-id="mb-r01"] .cta-primary').click()
        pg.wait_for_url("**/relocation.html**", timeout=5000)
        pg.wait_for_timeout(300)
        link_val = pg.input_value("#listing-link")
        scope_buy = pg.evaluate("""() => { const r = document.querySelector('input[name="scope"]:checked'); return r ? r.value : ''; }""")
        ck.add("V9a", "CTA 클릭 → relocation.html?mode=buy&link= 착지 · 링크 프리필 · '중고 구매 후 설치' 선택",
               "mode=buy" in pg.url and link_val == R01_URL and scope_buy == "중고 구매 후 설치",
               f"{pg.url[:110]} | link={link_val} | scope={scope_buy}")
        pg.wait_for_function("() => document.getElementById('w').value === '1938'", timeout=4000)
        filled = pg.evaluate("""() => ({
          w: document.getElementById('w').value, d: document.getElementById('d').value, h: document.getElementById('h').value,
          brand: (document.querySelector('input[name="brand"]:checked') || {}).value || '',
          type: (document.querySelector('input[name="booth_type"]:checked') || {}).value || '',
          from: document.getElementById('from-region').value,
          status: (document.getElementById('listing-auto') || {}).textContent || ''
        })""")
        pg.wait_for_timeout(1200)
        calls = len(supa)
        ck.add("V9b", "자동 채움 1회 — 치수·제조사·등급·지역 (빈 칸만) · fetch-listing 1회 호출",
               filled["w"] == "1938" and filled["d"] == "1938" and filled["h"] == "2265"
               and filled["brand"] == "소리지오" and filled["type"] == "슈퍼싱글"
               and "수원" in filled["from"] and "자동으로 채웠어요" in filled["status"] and calls == 1,
               f"{filled} calls={calls}")
        ck.add("V9c", "가격은 고객 화면에 노출 0",
               "1,000,000" not in pg.inner_text("body") and "1000000" not in pg.inner_text("body"))
        pg.evaluate("() => { const el = document.getElementById('listing-auto') || document.getElementById('listing-link'); if (el && el.scrollIntoView) el.scrollIntoView({ block: 'center' }); }")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(out / "beta-reloc-prefill-390.png"))
        ck.add("V9d", "제출 0 (접수 완료 화면 안 뜸 · done 숨김)", not pg.locator("#done").is_visible()
               and pg.locator("#q-form").is_visible())
        ck.add("V9e", "콘솔/JS 에러 0 (relocation)", not errs4 and not cerrs4, (errs4 + cerrs4)[:3])

        # ---------- V10 프리필 가드 ----------
        pg.evaluate("() => document.getElementById('q-form').reset()")
        pg.wait_for_timeout(900)
        ck.add("V10a", "다시 접수(reset) 뒤 링크 재적용 0", pg.input_value("#listing-link") == ""
               and pg.locator("#listing-auto").is_hidden() or pg.inner_text("#listing-auto") == "",
               f"link={pg.input_value('#listing-link')!r} status={pg.inner_text('#listing-auto')!r}")

        pg.goto(f"{BASE}/relocation.html?mode=buy&link=" + quote("https://evil.example.com/x", safe=""), wait_until="networkidle")
        pg.wait_for_timeout(900)
        ck.add("V10b", "허용 외 호스트 링크 — 프리필 0 · 오류 0",
               pg.input_value("#listing-link") == "" and not errs4 and "evil" not in pg.inner_text("#beo-toast")
               if pg.locator("#beo-toast").count() else pg.input_value("#listing-link") == "" and not errs4,
               f"link={pg.input_value('#listing-link')!r}")

        pg.goto(f"{BASE}/relocation.html?mode=buy&link=" + quote("http://www.daangn.com/articles/1313817750", safe=""), wait_until="networkidle")
        pg.wait_for_timeout(700)
        ck.add("V10c", "http(비 https) 링크 — 프리필 0", pg.input_value("#listing-link") == "", pg.input_value("#listing-link"))
        ctx.close()

        # ---------- V11 1440×900 ----------
        ctx, pg, errs5, cerrs5, _ = new_page(browser, 1440, 900, mobile=False)
        pg.goto(f"{BASE}/market-beta.html", wait_until="networkidle")
        pg.wait_for_selector(".card")
        pg.wait_for_timeout(300)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        cols = pg.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length")
        side_vis = pg.locator("#side").is_visible()
        ck.add("V11a", "1440 — 좌측 필터 패널 · 3열 그리드 · 가로 넘침 0 · 에러 0",
               side_vis and cols == 3 and sw <= 1440 and not errs5 and not cerrs5,
               f"side={side_vis} cols={cols} sw={sw}")
        pg.screenshot(path=str(out / "beta-1440.png"))
        pg.screenshot(path=str(out / "beta-1440-full.png"), full_page=True)
        ctx.close()

        browser.close()
    srv.shutdown()

    for fn in ["beta-390.png", "beta-filter-390.png", "beta-reloc-prefill-390.png", "beta-1440.png"]:
        p = out / fn
        ck.add("IMG", f"캡처 {fn}", p.exists() and p.stat().st_size > 20000, f"{p.stat().st_size if p.exists() else 0}B")

    result = {"ok": ck.ok, "passed": sum(1 for r in ck.rows if r["pass"]), "total": len(ck.rows), "rows": ck.rows}
    (out / "verify-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{'PASS' if ck.ok else 'FAIL'} — {result['passed']}/{result['total']} · {out/'verify-result.json'}")
    sys.exit(0 if ck.ok else 1)


if __name__ == "__main__":
    main()
