#!/usr/bin/env python3
"""홈 '사용 자재 정품·친환경 인증' 섹션(mcert) 검수.

PC(1440) · 아이패드(820) · 모바일(390) 세 폭에서
  · 콘솔 오류·페이지 오류 0
  · 가로 스크롤(넘침) 0
  · 카드 3장 · 인증서 원본 모달 열기/닫기(이미지 실제 로드 · ESC 닫힘 · 포커스 복귀)
  · 섹션·모달 screenshot 저장
을 확인한다.

사용:
    python3 scripts/check-mcert.py --out tmp/mcert
"""

import argparse
import functools
import http.server
import pathlib
import socket
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]

# 캡처용 CSS
#  · 화면에 고정된 머리글·플로팅 버튼·하단바·진행선은 섹션 사진을 가리므로 감춥니다
#  · .rv(스크롤 등장)는 화면에 들어와야 나타나므로, 사진에서는 최종 상태로 고정합니다
HIDE_FIXED = (".site-head,.float,.mbar,.progress{visibility:hidden!important}"
              ".mcert .rv{opacity:1!important;transform:none!important}")


def serve(directory: pathlib.Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    socketserver.TCPServer.allow_reuse_address = True
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    httpd = socketserver.TCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


VIEWPORTS = [("pc1440", 1440, 900, 1), ("ipad820", 820, 1180, 2), ("mo390", 390, 844, 3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="tmp/mcert")
    args = ap.parse_args()
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    httpd, port = serve(ROOT)
    base = f"http://127.0.0.1:{port}/index.html"
    fails = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, w, h, dpr in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr,
                                      is_mobile=(w < 600), has_touch=(w < 600))
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.goto(base, wait_until="networkidle")
            page.wait_for_timeout(500)

            box = page.evaluate("""() => { const r = document.getElementById('home-materials').getBoundingClientRect();
                                  return {top: r.top + window.scrollY, h: r.height}; }""")
            page.evaluate(f"window.scrollTo(0, {box['top'] - 70})")
            page.wait_for_timeout(1300)  # .rv 등장 애니메이션

            overflow = page.evaluate("""() => {
              const d = document.documentElement;
              const wide = [...document.querySelectorAll('body *')]
                .filter(el => el.getBoundingClientRect().right > window.innerWidth + 1.5)
                .slice(0, 6)
                .map(el => (el.tagName.toLowerCase() + '.' + (el.className || '')).slice(0, 60));
              return {docW: d.scrollWidth, winW: window.innerWidth, wide};
            }""")

            cards = page.locator("#home-materials .mcert-card").count()
            btns = page.locator("#home-materials .mcert-doc-btn").count()
            section_h = round(page.evaluate("() => document.getElementById('home-materials').getBoundingClientRect().height"))
            # 목록형(≤877px) / 3열 카드(≥878px) 레이아웃 판정
            layout = page.evaluate("""() => {
              const vis = el => !!el && getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().height > 0;
              const sec = document.getElementById('home-materials');
              const cards = [...sec.querySelectorAll('.mcert-card')];
              return {
                sumShown: [...sec.querySelectorAll('.mcert-msum')].filter(vis).length,
                listShown: vis(sec.querySelector('.mcert-list')),
                descShown: vis(sec.querySelector('.mcert-desc')),
                cardH: cards.map(c => Math.round(c.getBoundingClientRect().height)),
                rows: new Set(cards.map(c => Math.round(c.getBoundingClientRect().top))).size,
              };
            }""")

            # 모달 열기 — 인증서 이미지가 실제로 로드되는지
            page.add_style_tag(content=HIDE_FIXED)
            page.locator("#home-materials .mcert-doc-btn").first.click()
            page.wait_for_timeout(900)
            modal = page.evaluate("""() => {
              const m = document.getElementById('mcert-modal');
              const im = m.querySelector('img');
              const sheet = m.querySelector('.mcert-sheet').getBoundingClientRect();
              return {open: !m.hidden && m.classList.contains('is-open'),
                      imgW: im ? im.naturalWidth : 0,
                      focused: document.activeElement && document.activeElement.id,
                      inView: sheet.top >= 0 && sheet.bottom <= window.innerHeight + 1,
                      title: document.getElementById('mcert-modal-title').textContent};
            }""")
            page.screenshot(path=str(out / f"mcert-{name}-modal.png"))

            # ESC 로 닫히고 포커스가 버튼으로 돌아오는지
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
            closed = page.evaluate("""() => {
              const m = document.getElementById('mcert-modal');
              return {hidden: m.hidden,
                      focusBtn: document.activeElement && document.activeElement.classList.contains('mcert-doc-btn'),
                      body: document.getElementById('mcert-modal-body').innerHTML.trim().length};
            }""")
            # 섹션 구간만 잘라 찍습니다(고정 바는 위에서 감췄고, 이어붙이기 없음)
            page.wait_for_timeout(400)
            page.screenshot(path=str(out / f"mcert-{name}-closed.png"), full_page=True,
                            clip={"x": 0, "y": box["top"], "width": w, "height": round(box["h"])})

            bad = []
            if errors:
                bad.append(f"오류 {len(errors)}: {errors[:3]}")
            if overflow["docW"] > overflow["winW"] + 1:
                bad.append(f"가로 넘침 {overflow['docW']}>{overflow['winW']} {overflow['wide']}")
            if cards != 3 or btns != 3:
                bad.append(f"카드 {cards} · 버튼 {btns}")
            if w <= 877:
                # 모바일·태블릿: 원장형 3줄 요약 리스트 (세로로 쌓지 않고 한 화면에)
                if layout["sumShown"] != 3 or layout["listShown"] or layout["descShown"]:
                    bad.append(f"목록형 아님 {layout}")
                if section_h > 620:
                    bad.append(f"섹션 높이 {section_h}px > 620px")
            else:
                # PC: 기존 3열 카드 그리드 유지
                if layout["sumShown"] or not layout["listShown"] or layout["rows"] != 1:
                    bad.append(f"PC 3열 그리드 아님 {layout}")
            if not modal["open"] or not modal["imgW"] or not modal["inView"]:
                bad.append(f"모달 {modal}")
            if not closed["hidden"] or not closed["focusBtn"] or closed["body"]:
                bad.append(f"모달 닫기 {closed}")

            print(f"[{name}] {w}x{h} · 섹션 {section_h}px · 카드 {cards} · 행높이 {layout['cardH']} · 문서폭 {overflow['docW']}/{overflow['winW']} · "
                  f"모달 {modal['title']} img {modal['imgW']}px · {'OK' if not bad else ' | '.join(bad)}")
            if bad:
                fails.append(f"{name}: {' | '.join(bad)}")
            ctx.close()

        # 모바일에서 3번째 카드(비앤비 성적서) 모달도 눈으로 확인
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                  is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto(base, wait_until="networkidle")
        page.evaluate("""() => { const r = document.getElementById('home-materials').getBoundingClientRect();
                        window.scrollTo(0, r.top + window.scrollY - 60); }""")
        page.wait_for_timeout(1000)
        page.locator("#home-materials .mcert-doc-btn").nth(2).click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(out / "mcert-mo390-modal-bnb.png"))
        ctx.close()
        browser.close()

    httpd.shutdown()
    print("\n결과:", "실패 — " + " / ".join(fails) if fails else "전부 통과")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
