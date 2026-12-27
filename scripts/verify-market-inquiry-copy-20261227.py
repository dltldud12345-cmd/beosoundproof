#!/usr/bin/env python3
"""중고마켓 문의 문구 역할 분리 검수 — 2026-12-27 (fix/market-inquiry-copy-20261227).

매물 상세 모달의 '판매자(구매 문의)' vs '베오방음(이전설치 견적 문의)' 역할 분리 문구를 확인합니다.
로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
Supabase 는 전부 모의(route 가로채기) — 운영 DB 쓰기 0 · 스키마 변경 0 · 외부 요청 0.

  A) 390×844 — 상세 모달: 1:1 채팅 CTA(판매자와 구매 문의 · 판매자와 채팅하기)
     + 이전설치 견적 문의(베오방음) 섹션 + 한 줄 안내 문구 + 버튼 줄바꿈·정렬·넘침 0
  B) 390 — '판매자와 채팅하기' 시작 모달 제목·설명 · 채팅 준비 중 안내(역할 분리 문구)
  C) 390 — 이전설치 문의 제출 실패 시 버튼 문구 복원 · 성공 화면 안내
  D) 360×800 — 상세 모달 CTA·폼 가로 넘침 0 · 버튼 한 줄 · 보조 안내 톤 · 캡처
  E) 1280×900 — 데스크톱 모달 CTA·폼 · 캡처
  F) 중고 섹션 맞춤 매칭 카드 제목 · 옛 모호 문구 잔존 0 · 금지어 10종 0
  G) 정적 검사 — index.html 안에 새 문구 존재 · 옛 문구 0

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
      python3 scripts/verify-market-inquiry-copy-20261227.py --shots /workspace/shots/market-inquiry-copy-20261227
"""
import argparse
import datetime
import functools
import http.server
import json
import os
import socketserver
import threading
import time
import uuid

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_MK_TEST_PORT", "8899"))
SHOTS_DEFAULT = "/workspace/shots/market-inquiry-copy-20261227"
SB_HOST = "jbqilpvxdzizumjvzgvm.supabase.co"

PASS, FAIL = [], []

FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]

NEW_H4_CHAT = "💬 판매자와 구매 문의 (1:1 채팅)"
NEW_CHAT_BTN = "판매자와 채팅하기"
NEW_H4_INQ = "이전설치 견적 문의 (베오방음)"
NEW_INQ_P = ("문의를 남겨 주시면 베오방음이 설치 조건과 이전 비용을 확인해 연락드립니다. "
             "해체·운반·재설치가 필요하면 직영 시공팀이 함께 진행합니다.")
NEW_INQ_NOTE = "부스 구조·규격·현장 조건에 따라 이전설치 진행 가능 여부를 확인한 뒤 안내드립니다."
NEW_INQ_BTN = "이전설치 견적 문의하기"
NEW_INQ_HINT = "연락처는 베오방음만 확인합니다."
NEW_INQ_PH = "부스 구조·규격이나 옮길 현장 조건, 이전설치 희망 시기를 적어 주세요."
NEW_CARD02_H3 = "원하는 매물 맞춤 매칭 · 이전설치 견적 문의"
OLD_STRINGS = [
    "이 부스 구매 · 이전설치 견적 문의",
    "구매 · 이전설치 문의 보내기",
    "채팅으로 바로 문의하기",
    "중고 부스 구매 · 이전설치 문의",
    "아래 구매·이전설치 문의를 이용해 주세요",
    "이전설치까지 필요한지, 희망하는 거래 시기",
    "대표님이 매물 상태와 이전 비용을 확인해",
    "연락처는 대표님만 확인합니다",
]


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}" + (f"  — {detail}" if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")


def ago(**kw):
    return iso(utcnow() - datetime.timedelta(**kw))


ID1 = "11111111-1111-4111-8111-111111111111"
ID2 = "22222222-2222-4222-8222-222222222222"


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.inq_mode = "ok"
        self.calls = []
        self.listings = [
            {"id": ID1, "title": "베오방음 슈퍼싱글 플러스 방음부스 (2025년 설치)", "brand": "베오방음",
             "width_mm": 2000, "depth_mm": 2000, "height_mm": 2200, "region": "서울", "region_detail": "강남구 역삼동",
             "floor_info": "3층 사무실", "elevator": True, "price": 2900000,
             "description": "[부스 유형: 슈퍼싱글 플러스]\n[설치시기: 2025년 4월]\n[판매사유: 이사]\n"
                            "조용한 주택가 2층 방에서 1년 조금 넘게 사용했어요.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=2), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=1), "updated_at": ago(days=1)},
            {"id": ID2, "title": "드림디자인 더블 방음부스 (이중문·이중창)", "brand": "드림디자인",
             "width_mm": 2200, "depth_mm": 2400, "height_mm": 2200, "region": "경기", "region_detail": "성남시 분당구",
             "floor_info": "2층", "elevator": False, "price": 1500000,
             "description": "4면 2중 구조의 더블 부스입니다.\n\n상태 아주 좋아요.",
             "photos": [], "status": "active",
             "created_at": ago(days=3), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=2), "updated_at": ago(days=2)},
        ]

    def public(self, l):
        keep = ["id", "title", "brand", "width_mm", "depth_mm", "height_mm", "region", "region_detail",
                "floor_info", "elevator", "price", "description", "photos", "status", "created_at",
                "previous_price", "price_changed_at", "last_bumped_at", "last_refreshed_at", "updated_at"]
        return {k: l[k] for k in keep if k in l}

    def rpc(self, name, body):
        self.calls.append((name, body))
        if name in ("market_listings_v2", "market_listings"):
            return [self.public(l) for l in self.listings]
        if name == "market_submit_inquiry":
            p = body.get("p") or {}
            if self.inq_mode == "ok":
                return {"ok": True, "id": str(uuid.uuid4()), "inquiry_id": str(uuid.uuid4())}
            return {"ok": False, "error": "접수 실패(모의)"}
        return {"ok": True}


def make_route(mock, base):
    def handler(route):
        req = route.request
        url = req.url
        if SB_HOST in url:
            if "/rest/v1/rpc/" in url:
                name = url.split("/rest/v1/rpc/")[1].split("?")[0]
                body = {}
                try:
                    body = json.loads(req.post_data or "{}")
                except Exception:
                    pass
                if name == "market_chat_start":
                    # 채팅 SQL 미적용 시나리오 — '준비 중' 안내 확인용
                    return route.fulfill(status=404, content_type="application/json",
                                         body=json.dumps({"code": "PGRST202", "message": "Could not find the function public.market_chat_start"}))
                return route.fulfill(status=200, content_type="application/json",
                                     body=json.dumps(mock.rpc(name, body)))
            return route.fulfill(status=200, content_type="application/json", body="{}")
        if url.startswith(base):
            return route.continue_()
        return route.abort()
    return handler


DETAIL_JS = """() => {
  const body = document.getElementById('mk-modal-body');
  const sheet = document.querySelector('#mk-modal .mk-sheet');
  const cta = body.querySelector('.mk-chat-cta');
  const ctaH4 = cta ? cta.querySelector('h4') : null;
  const ctaP = cta ? cta.querySelector('p') : null;
  const chatBtn = document.getElementById('mk-chat-open');
  const secs = [...body.querySelectorAll('.mk-sec')];
  const inqSec = secs.find(s => !s.classList.contains('mk-chat-cta'));
  const inqH4 = inqSec ? inqSec.querySelector('h4') : null;
  const inqPs = inqSec ? [...inqSec.querySelectorAll(':scope > p')] : [];
  const inqBtn = document.getElementById('inq-submit');
  const inqHint = inqSec ? inqSec.querySelector('.mk-foot .mk-hint') : null;
  const inqTa = document.getElementById('inq-msg-text');
  const R = (el) => el ? el.getBoundingClientRect() : null;
  const cs = (el) => el ? getComputedStyle(el) : null;
  const box = (el) => { const r = R(el); return r ? {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right} : null; };
  const btnInfo = (b) => {
    if (!b) return null;
    const c = cs(b), r = R(b), sr = R(sheet);
    return { text: b.innerText.trim(), h: r.height, w: r.width, top: r.top, bottom: r.bottom,
      oneLine: b.scrollHeight <= b.clientHeight + 1 && b.scrollWidth <= b.clientWidth + 1,
      whiteSpace: c.whiteSpace, fontSize: c.fontSize, lineHeight: c.lineHeight,
      insideSheet: r.left >= sr.left - 0.5 && r.right <= sr.right + 0.5,
      h4Bottom: null };
  };
  const out = {
    ctaH4: ctaH4 ? ctaH4.innerText.trim() : '',
    ctaP: ctaP ? ctaP.innerText.trim() : '',
    ctaH4Box: box(ctaH4), ctaPBox: box(ctaP),
    chatBtn: btnInfo(chatBtn),
    inqH4: inqH4 ? inqH4.innerText.trim() : '',
    inqPs: inqPs.map(p => p.innerText.trim()),
    inqPStyles: inqPs.map(p => { const c = cs(p); return {fs: c.fontSize, color: c.color, lh: c.lineHeight, mt: c.marginTop}; }),
    inqBtn: btnInfo(inqBtn),
    inqBtnBox: box(inqBtn), inqHintBox: box(inqHint),
    inqHint: inqHint ? inqHint.innerText.trim() : '',
    inqTaPh: inqTa ? inqTa.getAttribute('placeholder') : '',
    secOv: secs.map(s => s.scrollWidth - s.clientWidth),
    h4Ov: [ctaH4, inqH4].filter(Boolean).map(h => h.scrollWidth - h.clientWidth),
    ov: { doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          sheet: sheet.scrollWidth - sheet.clientWidth, body: body.scrollWidth - body.clientWidth },
    bodyText: body.innerText,
    modalTitle: document.getElementById('mk-modal-title').textContent.trim(),
    sheetBox: box(sheet),
    bodyBox: box(body),
    sheetScrollTop: sheet.scrollTop, bodyScrollTop: body.scrollTop,
  };
  return out;
}"""


def scroll_to(pg, sel, block="start"):
    pg.evaluate("""([sel, block]) => {
      const el = document.querySelector(sel);
      if (el) el.scrollIntoView({block: block, inline: 'nearest'});
    }""", [sel, block])
    time.sleep(0.35)


def scroll_sheet_to(pg, sel, pad=14):
    """모달 시트 안에서 붙박이 헤더(.mk-sheet-head) 높이를 빼고 대상 요소를 시트 상단에 놓는다(캡처용)."""
    pg.evaluate("""([sel, pad]) => {
      const sheet = document.querySelector('#mk-modal .mk-sheet');
      const head = sheet ? sheet.querySelector('.mk-sheet-head') : null;
      const el = document.querySelector(sel);
      if (!sheet || !el) return;
      const hh = head ? head.getBoundingClientRect().height : 0;
      sheet.scrollTop += el.getBoundingClientRect().top - sheet.getBoundingClientRect().top - hh - pad;
    }""", [sel, pad])
    time.sleep(0.35)


def open_detail(pg, lid=ID1):
    pg.click(f'.mk-card-btn[data-id="{lid}"]')
    pg.wait_for_selector("#mk-modal.is-open")
    time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    shot = lambda n: os.path.join(args.shots, n)

    # ---------- G) 정적 검사 ----------
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    for s in [NEW_H4_CHAT, NEW_CHAT_BTN, NEW_H4_INQ, NEW_INQ_P, NEW_INQ_NOTE, NEW_INQ_BTN, NEW_INQ_HINT, NEW_INQ_PH]:
        check(f"G 정적 — 새 문구 존재: {s[:34]}", s in src)
    check("G 정적 — 새 문구 존재: 맞춤 매칭 카드 제목(nb span 포함)",
          "원하는 매물 맞춤 매칭 · <span class=\"nb\">이전설치 견적 문의</span>" in src)
    for s in OLD_STRINGS:
        check(f"G 정적 — 옛 문구 제거: {s[:30]}", s not in src)
    check("G 정적 — 채팅 CTA 보조 설명 역할 분리 문장", "구매·가격 문의는 판매자와 나누고" in src and "해체·운반·재설치 도움이 필요하면 대화방에서 베오방음을 부를 수 있습니다" in src)
    check("G 정적 — 이전설치 견적 문의하기 버튼 문구 2곳(초기·복원)", src.count('"이전설치 견적 문의하기"') == 1 and src.count('>이전설치 견적 문의하기</button>') == 1)

    mock = Mock()
    console_errs = []
    page_errs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        def new_ctx(w, h, mobile):
            ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile) if mobile \
                else browser.new_context(viewport={"width": w, "height": h})
            ctx.route("**/*", make_route(mock, base))
            pg = ctx.new_page()
            pg.on("console", lambda m: console_errs.append(f"{w}:{m.type}:{m.text}") if m.type == "error" else None)
            pg.on("pageerror", lambda e: page_errs.append(f"{w}:{e}"))
            return ctx, pg

        def run_viewport(tag, w, h, mobile):
            mock.reset()
            ctx, pg = new_ctx(w, h, mobile)
            pg.goto(base + "index.html#used", wait_until="load")
            pg.wait_for_selector(".mk-card", timeout=10000)
            time.sleep(0.5)
            # 지연 로드 이미지가 위에 끼어들어 브라우저 스크롤 앵커링으로 캡처 위치가 밀리지 않게 고정
            pg.evaluate("""() => { const st = document.createElement('style');
              st.textContent = 'html,body,.mk-sheet{overflow-anchor:none!important}'; document.head.appendChild(st); }""")
            # ---- F) 맞춤 매칭 카드(02) 제목 ----
            card2 = pg.locator("#used .used-card").nth(1)
            h3 = card2.locator("h3")
            check(f"{tag} F1 맞춤 매칭 카드 제목 = '{NEW_CARD02_H3}'", h3.inner_text().strip() == NEW_CARD02_H3, h3.inner_text().strip())
            c2ov = pg.evaluate("""() => { const c = document.querySelectorAll('#used .used-card')[1];
              const h = c.querySelector('h3');
              return {card: c.scrollWidth - c.clientWidth, h3: h.scrollWidth - h.clientWidth, text: c.innerText}; }""")
            check(f"{tag} F2 카드 가로 넘침 0 · '중고 부스 구매' 잔존 0", c2ov["card"] <= 0 and c2ov["h3"] <= 0 and "중고 부스 구매" not in c2ov["text"], json.dumps(c2ov, ensure_ascii=False)[:120])
            c2 = pg.evaluate("""() => { const c = document.querySelectorAll('#used .used-card')[1];
              const y = c.getBoundingClientRect().top + window.scrollY - 96;
              window.scrollTo({top: y, behavior: 'instant'});
              return {y}; }""")
            time.sleep(1.2)
            pg.evaluate("""() => { const c = document.querySelectorAll('#used .used-card')[1];
              const y = c.getBoundingClientRect().top + window.scrollY - 96;
              window.scrollTo({top: y, behavior: 'instant'}); }""")
            time.sleep(0.3)
            pg.screenshot(path=shot(f"{tag}-06-used-card-02.png"))
            used_txt = pg.inner_text("#used")
            forb_used = [w0 for w0 in FORBIDDEN if w0 in used_txt]
            check(f"{tag} F3 중고 섹션 금지어 10종 0", not forb_used, str(forb_used))

            # ---- A) 상세 모달 ----
            pg.locator("#mk-market").scroll_into_view_if_needed()
            time.sleep(0.4)
            open_detail(pg)
            d = pg.evaluate(DETAIL_JS)
            check(f"{tag} A1 채팅 CTA 제목", d["ctaH4"] == NEW_H4_CHAT, d["ctaH4"])
            check(f"{tag} A2 채팅 CTA 보조 설명 — 구매·가격은 판매자 · 이전설치 도움은 대화방에서 베오방음",
                  "구매·가격 문의는 판매자와 나누고" in d["ctaP"]
                  and "해체·운반·재설치 도움이 필요하면 대화방에서 베오방음을 부를 수 있습니다" in d["ctaP"]
                  and "연락처는 자동으로 가려집니다" in d["ctaP"], d["ctaP"])
            check(f"{tag} A3 채팅 버튼 = '{NEW_CHAT_BTN}'", d["chatBtn"] and d["chatBtn"]["text"] == NEW_CHAT_BTN, str(d["chatBtn"]))
            check(f"{tag} A4 채팅 버튼 한 줄·높이 44px 이상·시트 안 정렬",
                  d["chatBtn"] and d["chatBtn"]["oneLine"] and d["chatBtn"]["h"] >= 44 and d["chatBtn"]["insideSheet"],
                  json.dumps(d["chatBtn"], ensure_ascii=False))
            check(f"{tag} A5 CTA 순서 — 제목 → 설명 → 버튼 (겹침 0)",
                  d["ctaH4Box"]["bottom"] <= d["ctaPBox"]["top"] + 0.5 and d["ctaPBox"]["bottom"] <= d["chatBtn"]["top"] + 0.5,
                  f"h4Bottom={d['ctaH4Box']['bottom']:.1f} pTop={d['ctaPBox']['top']:.1f} pBottom={d['ctaPBox']['bottom']:.1f} btnTop={d['chatBtn']['top']:.1f}")
            check(f"{tag} A6 이전설치 섹션 제목 = '{NEW_H4_INQ}'", d["inqH4"] == NEW_H4_INQ, d["inqH4"])
            check(f"{tag} A7 이전설치 설명 = 새 문구", len(d["inqPs"]) >= 1 and d["inqPs"][0] == NEW_INQ_P, str(d["inqPs"][:1]))
            check(f"{tag} A8 한 줄 안내 문구 = 승인 원문 그대로", len(d["inqPs"]) == 2 and d["inqPs"][1] == NEW_INQ_NOTE, str(d["inqPs"][1:2]))
            check(f"{tag} A9 안내 줄은 설명과 같은 보조 톤(같은 글자 크기·색)",
                  len(d["inqPStyles"]) == 2 and d["inqPStyles"][0]["fs"] == d["inqPStyles"][1]["fs"]
                  and d["inqPStyles"][0]["color"] == d["inqPStyles"][1]["color"],
                  json.dumps(d["inqPStyles"], ensure_ascii=False))
            check(f"{tag} A10 제출 버튼 = '{NEW_INQ_BTN}'", d["inqBtn"] and d["inqBtn"]["text"] == NEW_INQ_BTN, str(d["inqBtn"]))
            check(f"{tag} A11 제출 버튼 한 줄·높이 44px 이상·시트 안 정렬",
                  d["inqBtn"] and d["inqBtn"]["oneLine"] and d["inqBtn"]["h"] >= 44 and d["inqBtn"]["insideSheet"],
                  json.dumps(d["inqBtn"], ensure_ascii=False))
            check(f"{tag} A12 제출 버튼 아래 연락처 안내 정렬(버튼 아래·시트 안)",
                  d["inqHintBox"]["top"] >= d["inqBtnBox"]["bottom"] - 0.5
                  and d["inqHintBox"]["left"] >= d["sheetBox"]["left"] - 0.5
                  and d["inqHintBox"]["right"] <= d["sheetBox"]["right"] + 0.5,
                  f"btnBottom={d['inqBtnBox']['bottom']:.1f} hintTop={d['inqHintBox']['top']:.1f}")
            check(f"{tag} A13 연락처 안내 = '{NEW_INQ_HINT}'", d["inqHint"] == NEW_INQ_HINT, d["inqHint"])
            check(f"{tag} A14 문의 내용 placeholder = 이전설치 중심", d["inqTaPh"] == NEW_INQ_PH, d["inqTaPh"])
            check(f"{tag} A15 모달 가로 넘침 0 (doc·sheet·body·sec·h4)",
                  d["ov"]["doc"] <= 0 and d["ov"]["sheet"] <= 0 and d["ov"]["body"] <= 0
                  and all(x <= 0 for x in d["secOv"]) and all(x <= 0 for x in d["h4Ov"]),
                  json.dumps({"ov": d["ov"], "sec": d["secOv"], "h4": d["h4Ov"]}))
            olds = [s for s in OLD_STRINGS if s in d["bodyText"]]
            check(f"{tag} A16 모달 안 옛 모호 문구 잔존 0", not olds, str(olds))
            check(f"{tag} A17 '채팅 문의하기' 잔존 0(모달)", "채팅 문의하기" not in d["bodyText"] and "이 부스 구매" not in d["bodyText"])
            forb = [w0 for w0 in FORBIDDEN if w0 in d["bodyText"]]
            check(f"{tag} A18 모달 문구 금지어 10종 0", not forb, str(forb))

            # 캡처 — 채팅 CTA (붙박이 헤더 아래로 보이게)
            scroll_sheet_to(pg, "#mk-modal-body .mk-chat-cta", 14)
            pg.screenshot(path=shot(f"{tag}-01-detail-chat-cta.png"))
            # 캡처 — 이전설치 견적 문의 (제목·설명·한 줄 안내)
            scroll_sheet_to(pg, "#mk-modal-body .mk-sec:not(.mk-chat-cta) h4", 14)
            pg.screenshot(path=shot(f"{tag}-02-detail-inq-form.png"))
            # 캡처 — 폼 버튼·안내까지
            pg.evaluate("""() => { const s = document.querySelector('#mk-modal .mk-sheet'); s.scrollTop = s.scrollHeight; }""")
            time.sleep(0.35)
            pg.screenshot(path=shot(f"{tag}-03-detail-inq-submit.png"))
            ctx.close()

        run_viewport("390", 390, 844, True)
        run_viewport("360", 360, 800, True)
        run_viewport("1280", 1280, 900, False)

        # ================= B) 390 — 판매자와 채팅하기 시작 모달 · 준비 중 안내 =================
        mock.reset()
        ctx, pg = new_ctx(390, 844, True)
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=10000)
        time.sleep(0.5)
        open_detail(pg)
        scroll_to(pg, "#mk-chat-open", "center")
        pg.click("#mk-chat-open")
        pg.wait_for_selector("#cs-form")
        time.sleep(0.4)
        t = pg.inner_text("#mk-modal-title").strip()
        desc = pg.inner_text("#mk-modal-desc").strip()
        check("B1 시작 모달 제목 = '판매자와 채팅하기'", t == "판매자와 채팅하기", t)
        check("B2 시작 모달 설명 — 구매·가격은 판매자 · 이전설치 도움은 대화방에서 베오방음",
              "구매·가격 문의는 판매자와 나누고" in desc and "베오방음을 부를 수 있습니다" in desc, desc)
        ph = pg.get_attribute("#cs-body", "placeholder")
        check("B3 첫 메시지 placeholder — 판매자 거래 문의 중심", "아직 판매 중인가요" in ph and "해체·운반·재설치까지" not in ph, ph)
        ovb = pg.evaluate("""() => { const s = document.querySelector('#mk-modal .mk-sheet'); const b = document.getElementById('mk-modal-body');
          return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, sheet: s.scrollWidth - s.clientWidth, body: b.scrollWidth - b.clientWidth}; }""")
        check("B4 시작 모달 가로 넘침 0", ovb["doc"] <= 0 and ovb["sheet"] <= 0 and ovb["body"] <= 0, json.dumps(ovb))
        pg.screenshot(path=shot("390-04-chat-start-modal.png"))
        pg.fill("#cs-name", "부스찾아요")
        pg.fill("#cs-contact", "01012345678")
        pg.fill("#cs-body", "이 부스 아직 판매 중인가요?")
        pg.check("#cs-agree")
        pg.click("#cs-submit")
        pg.wait_for_function("document.getElementById('cs-msg').textContent.length > 0", timeout=5000)
        m_txt = pg.inner_text("#cs-msg").strip()
        check("B5 채팅 준비 중 안내 — '채팅 문의를 준비 중입니다' 유지 + 이전설치 견적 문의로 안내",
              "채팅 문의를 준비 중입니다" in m_txt and "이전설치 견적 문의" in m_txt
              and "구매·이전설치" not in m_txt and "아래 구매" not in m_txt, m_txt)
        pg.screenshot(path=shot("390-05-chat-not-ready.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.5)

        # ================= C) 390 — 이전설치 문의 제출 실패 복원 · 성공 화면 =================
        open_detail(pg)
        scroll_to(pg, "#inq-submit", "center")
        pg.fill("#inq-name", "김민수")
        pg.fill("#inq-contact", "01012345678")
        pg.select_option("#inq-region", "서울")
        pg.fill("#inq-floor", "2층, 엘리베이터 없음")
        pg.fill("#inq-msg-text", "해체·운반·재설치 견적 문의드립니다.")
        mock.inq_mode = "fail"
        pg.click("#inq-submit")
        pg.wait_for_function("!document.getElementById('inq-msg').hidden && document.getElementById('inq-msg').textContent.length > 0", timeout=5000)
        time.sleep(0.3)
        btn_txt = pg.inner_text("#inq-submit").strip()
        check("C1 제출 실패 시 버튼 문구 복원 = '이전설치 견적 문의하기'", btn_txt == NEW_INQ_BTN, btn_txt)
        check("C2 실패 오류 안내 표시 · 콘솔 오류 없음(모의 오류는 화면 안내로 처리)",
              "접수 실패(모의)" in pg.inner_text("#inq-msg"))
        mock.inq_mode = "ok"
        pg.click("#inq-submit")
        pg.wait_for_selector("#mk-modal-body .mk-done", timeout=5000)
        time.sleep(0.4)
        done_txt = pg.inner_text("#mk-modal-body .mk-done")
        check("C3 접수 성공 화면 — 문의가 접수됐습니다", "문의가 접수됐습니다" in done_txt)
        check("C4 접수 성공 화면 — '베오방음이 확인 후' 연락 안내(대표님 표현 제거)",
              "베오방음이 확인 후" in done_txt and "01012345678" in done_txt and "대표님이 확인 후" not in done_txt, done_txt.replace("\n", " | "))
        pg.screenshot(path=shot("390-06-inq-done.png"))
        ovd = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("C5 완료 화면 가로 넘침 0", ovd <= 0, str(ovd))
        ctx.close()

        # 관리자/등록 화면 등은 이번 PR 무접촉 — 열지 않음
        browser.close()

    ok_console = [e for e in console_errs if "Failed to load resource" not in e and "404" not in e]
    check("Z1 콘솔 오류 0 (예상 404 = 모의 채팅 SQL 미적용 1건 제외)", not ok_console, json.dumps(console_errs[:5], ensure_ascii=False))
    check("Z2 페이지 오류 0", not page_errs, json.dumps(page_errs[:5], ensure_ascii=False))

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    if FAIL:
        print("FAILED:", *FAIL, sep="\n  - ")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
