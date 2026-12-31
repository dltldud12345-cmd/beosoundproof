#!/usr/bin/env python3
"""check-market-source-links.py 동작 테스트 (표준 unittest · 네트워크·DB 불필요).

실행:
    python3 scripts/test_check_market_source_links.py -v
    python3 -m unittest scripts/test_check_market_source_links.py
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import socket
import sys
import tempfile
import unittest
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "check-market-source-links.py")

spec = importlib.util.spec_from_file_location("check_market_source_links", SCRIPT)
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

FetchResponse = mod.FetchResponse


# ---------------------------------------------------------------------------
# 실측 페이지 구조를 본뜬 픽스처 (2026-12-31 당근·중고나라·번개장터 실페이지 확인)
# ---------------------------------------------------------------------------
def daangn_html(status="OnSale", title="방음부스", price="900000.0") -> str:
    ctx = {
        "state": {
            "loaderData": {
                "routes/_buy-sell-shell.kr.buy-sell.$buy_sell_id": {
                    "product": {
                        "id": "/kr/buy-sell/abc/",
                        "title": title,
                        "content": "설명",
                        "images": ["https://img.example/a.jpg"],
                        "price": price,
                        "status": status,
                    }
                }
            }
        }
    }
    return (
        "<html><head><title>방음부스 | 당근 중고거래</title></head><body>"
        "<script>window.__remixContext = " + json.dumps(ctx, ensure_ascii=False) + ";</script>"
        "</body></html>"
    )


def joongna_html(ps=0, availability="https://schema.org/InStock", name="뮤지쿠스 B-free 방음부스",
                 extra="", pid="221547745") -> str:
    ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "sku": pid,
        "name": name,
        "offers": {"@type": "Offer", "price": "850,000원", "availability": availability},
    }
    ps_frag = "" if ps is None else r'\"productStatus\":%d,' % ps
    return (
        "<html><head><title>중고나라</title>"
        '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>"
        "</head><body>" + extra + r"<script>self.__next_f.push([1,\"" + ps_frag + r"\"])</script>"
        "</body></html>"
    )


def joongna_plain_status_html(ps=0) -> str:
    """productStatus 가 이스케이프 없이 들어온 형태도 같은 결과여야 한다."""
    return ('<html><head><title>중고나라</title></head><body><script>'
            '{"productStatus":%d,"productTitle":"방음부스","availability":"https://schema.org/InStock"}'
            '</script></body></html>' % ps)


def bunjang_html(availability="https://schema.org/InStock", name="비프리 2.0 방음부스",
                 pid="421634500", section="상품 상태: 사용감 적음") -> str:
    ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "sku": pid,
        "name": name,
        "offers": {"@type": "Offer", "price": 1490000, "availability": availability},
    }
    return (
        "<html><head><title>" + name + " | 번개장터</title>"
        '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>"
        "</head><body><section><div>" + section + "</div></section></body></html>"
    )


def cafe_html(og_title="방음부스 판매합니다", body="방음부스 1년 사용했습니다.") -> str:
    return (
        '<html><head><meta property="og:title" content="' + og_title + '">'
        "<title>카페 글 | 네이버 카페</title></head><body>" + body + "</body></html>"
    )


def fr(html: str, status: int = 200, final_url: str = "https://www.daangn.com/kr/buy-sell/abc/", error: str = "") -> FetchResponse:
    return FetchResponse(http_status=status, final_url=final_url, body=html, error=error)


class FakeClock:
    def __init__(self, t0: float = 1000.0):
        self.t = t0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds

    def advance(self, seconds: float) -> None:
        self.t += seconds


def fake_fetch(results_by_url, clock: FakeClock | None = None, per_request_s: float = 0.2):
    calls: list[str] = []

    def _fetch(url: str) -> FetchResponse:
        calls.append(url)
        if clock is not None:
            clock.advance(per_request_s)
        val = results_by_url.get(url)
        if callable(val):
            val = val()
        if isinstance(val, FetchResponse):
            return val
        if isinstance(val, Exception):
            raise val
        return FetchResponse(200, url, "", "parse_failed", int(per_request_s * 1000))

    _fetch.calls = calls  # type: ignore[attr-defined]
    return _fetch


# ---------------------------------------------------------------------------
# 1) URL 검증
# ---------------------------------------------------------------------------
class UrlValidationTests(unittest.TestCase):
    def test_allowed_platforms(self):
        cases = {
            "https://www.daangn.com/articles/1313192604?share=true": "daangn",
            "https://daangn.com/articles/1313192604": "daangn",
            "https://web.joongna.com/product/221547745": "joongna",
            "https://m.joongna.com/product-detail/221547745": "joongna",
            "https://cafe.naver.com/booth/12345": "naver_cafe",
            "https://m.bunjang.co.kr/products/421634500": "bunjang",
            "https://bunjang.co.kr/products/421634500": "bunjang",
            "https://www.bunjang.co.kr/products/421634500": "bunjang",
        }
        for raw, expected in cases.items():
            url, source = mod.normalize_source_url(raw)
            self.assertEqual(source, expected, raw)
            self.assertTrue(url.startswith("https://"), raw)

    def test_http_is_upgraded_to_https(self):
        url, _ = mod.normalize_source_url("http://www.daangn.com/articles/1")
        self.assertEqual(url, "https://www.daangn.com/articles/1")

    def test_url_inside_sentence_is_extracted(self):
        url, source = mod.normalize_source_url("이거 봐주세요 https://www.daangn.com/articles/1313192604?share=true 감사합니다")
        self.assertEqual(source, "daangn")
        self.assertTrue(url.endswith("1313192604?share=true"))

    def test_lookalike_host_rejected(self):
        for bad in (
            "https://www.daangn.com.evil.com/articles/1",
            "https://web.joongna.com@evil.com/product/1",
            "https://notdaangn.com/articles/1",
            "http://169.254.169.254/latest/meta-data",
            "http://localhost:55432/x",
            "file:///etc/passwd",
            "그냥 문장만 있습니다",
            "",
        ):
            with self.assertRaises(ValueError, msg=bad) as cm:
                mod.normalize_source_url(bad)
            self.assertIn(str(cm.exception), ("bad_url", "host_not_allowed"), bad)


# ---------------------------------------------------------------------------
# 2) 플랫폼 판정 — 당근
# ---------------------------------------------------------------------------
class DaangnTests(unittest.TestCase):
    URL = "https://www.daangn.com/kr/buy-sell/abc/"

    def test_onsale_is_active(self):
        v = mod.classify("daangn", fr(daangn_html("OnSale"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "daangn_status_active"))

    def test_reserved_counts_as_active(self):
        v = mod.classify("daangn", fr(daangn_html("Reserved"), 200, self.URL))
        self.assertEqual(v.status, "active")
        self.assertEqual(v.reason, "daangn_status_reserved")

    def test_ongoing_is_active(self):
        v = mod.classify("daangn", fr(daangn_html("Ongoing"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "daangn_status_active"))

    def test_closed_is_sold(self):
        # 실측: 당근 status=Closed 페이지의 제목 앞 배지는 '거래완료' (2026-12-31)
        v = mod.classify("daangn", fr(daangn_html("Closed"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "daangn_status_sold"))

    def test_sold_is_sold(self):
        v = mod.classify("daangn", fr(daangn_html("Sold"), 200, self.URL))
        self.assertEqual(v.status, "sold")

    def test_deleted_status_is_deleted(self):
        v = mod.classify("daangn", fr(daangn_html("Deleted"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "daangn_status_deleted"))

    def test_hidden_status_is_unknown(self):
        v = mod.classify("daangn", fr(daangn_html("Hidden"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "daangn_status_hidden"))

    def test_deleted_body_marker_without_product(self):
        html = "<html><body>삭제된 게시글이에요.</body></html>"
        v = mod.classify("daangn", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "daangn_deleted_marker"))

    def test_page_without_product_is_unknown(self):
        v = mod.classify("daangn", fr("<html><head><title>당근</title></head><body>안녕</body></html>", 200, self.URL))
        self.assertEqual(v.status, "unknown")
        self.assertEqual(v.reason, "parse_failed")


# ---------------------------------------------------------------------------
# 3) 플랫폼 판정 — 중고나라
# ---------------------------------------------------------------------------
class JoongnaTests(unittest.TestCase):
    URL = "https://web.joongna.com/product/221547745"

    def test_product_status_0_is_active(self):
        v = mod.classify("joongna", fr(joongna_html(0), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "joongna_status_active"))

    def test_product_status_escaped_form_is_active(self):
        v = mod.classify("joongna", fr(joongna_plain_status_html(0), 200, self.URL))
        self.assertEqual(v.status, "active")

    def test_product_status_1_is_reserved_active(self):
        v = mod.classify("joongna", fr(joongna_html(1), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "joongna_status_reserved"))

    def test_product_status_9_is_sold(self):
        v = mod.classify("joongna", fr(joongna_html(9, "https://schema.org/SoldOut", extra="판매완료"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "joongna_status_sold"))

    def test_soldout_availability_without_status_is_sold(self):
        v = mod.classify("joongna", fr(joongna_html(None, "https://schema.org/SoldOut"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "joongna_ld_availability"))

    def test_deleted_message_on_200_is_deleted(self):
        html = '<html><body>{"message":"삭제된 상품입니다.","code":400999}</body></html>'
        v = mod.classify("joongna", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "joongna_deleted_message"))

    def test_deleted_message_on_404_is_deleted(self):
        # 실측: 삭제된 중고나라 상품 → HTTP 404 본문에 "삭제된 상품입니다." 명시
        html = '<html><body>\\"message\\":\\"삭제된 상품입니다.\\"</body></html>'
        v = mod.classify("joongna", fr(html, 404, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "joongna_deleted_message_http404"))

    def test_deleted_message_on_404_is_unknown_when_strict_404(self):
        html = '"삭제된 상품입니다."'
        v = mod.classify("joongna", fr(html, 404, self.URL), strict_404=True)
        self.assertEqual((v.status, v.reason), ("unknown", "http_404"))

    def test_plain_404_is_unknown(self):
        v = mod.classify("joongna", fr("<html><body>404</body></html>", 404, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_404"))

    def test_not_found_page_is_unknown(self):
        html = '<html><body>"페이지를 찾을 수 없습니다."</body></html>'
        v = mod.classify("joongna", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "joongna_not_found_page"))

    def test_page_without_markers_is_unknown(self):
        v = mod.classify("joongna", fr("<html><body>준비 중</body></html>", 200, self.URL))
        self.assertEqual(v.status, "unknown")


# ---------------------------------------------------------------------------
# 4) 플랫폼 판정 — 번개장터
# ---------------------------------------------------------------------------
class BunjangTests(unittest.TestCase):
    URL = "https://m.bunjang.co.kr/products/421634500"

    def test_instock_is_active(self):
        v = mod.classify("bunjang", fr(bunjang_html(), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "bunjang_availability_active"))

    def test_limited_availability_is_active_reserved(self):
        v = mod.classify("bunjang", fr(bunjang_html("https://schema.org/LimitedAvailability", section="예약중"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "bunjang_availability_reserved"))

    def test_soldout_is_sold(self):
        v = mod.classify("bunjang", fr(bunjang_html("https://schema.org/SoldOut"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "bunjang_availability_soldout"))

    def test_sold_text_when_availability_missing_is_sold(self):
        html = (
            '<html><head><script type="application/ld+json">'
            + json.dumps({"@type": "Product", "sku": "421634500", "name": "비프리 2.0 방음부스"}, ensure_ascii=False)
            + '</script></head><body><section>판매완료</section></body></html>'
        )
        v = mod.classify("bunjang", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "bunjang_sold_text"))

    def test_deleted_marker_on_200_is_deleted(self):
        html = "<html><body>삭제된 상품입니다.</body></html>"
        v = mod.classify("bunjang", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "bunjang_deleted_marker"))

    def test_missing_availability_is_unknown_not_guessed(self):
        html = (
            '<html><head><script type="application/ld+json">'
            + json.dumps({"@type": "Product", "sku": "421634500", "name": "비프리 2.0"}, ensure_ascii=False)
            + '</script></head><body><section>방음부스</section></body></html>'
        )
        v = mod.classify("bunjang", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "bunjang_availability_unknown"))

    def test_404_is_unknown(self):
        v = mod.classify("bunjang", fr("<html><body>404 Error</body></html>", 404, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_404"))


# ---------------------------------------------------------------------------
# 5) 플랫폼 판정 — 네이버 카페 (보수적)
# ---------------------------------------------------------------------------
class NaverCafeTests(unittest.TestCase):
    URL = "https://cafe.naver.com/booth/12345"

    def test_article_title_is_active(self):
        v = mod.classify("naver_cafe", fr(cafe_html("방음부스 팝니다"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("active", "naver_cafe_article_present"))

    def test_sold_in_title_is_sold(self):
        v = mod.classify("naver_cafe", fr(cafe_html("방음부스 판매완료"), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("sold", "naver_cafe_title_sold"))

    def test_deleted_marker_is_deleted(self):
        v = mod.classify("naver_cafe", fr(cafe_html("카페", "삭제된 게시글입니다."), 200, self.URL))
        self.assertEqual((v.status, v.reason), ("deleted", "naver_cafe_deleted_marker"))

    def test_sold_word_only_in_body_is_not_sold(self):
        # 본문에 '판매완료'가 있어도 제목 기준(보수적)이라 sold 로 단정하지 않는다
        v = mod.classify("naver_cafe", fr(cafe_html("방음부스 팝니다", "예전에 판매완료된 부스와 같은 모델"), 200, self.URL))
        self.assertEqual(v.status, "active")


# ---------------------------------------------------------------------------
# 6) 공통 게이트 — 404 · 429 · timeout → unknown (오삭제 0건 원칙)
# ---------------------------------------------------------------------------
class CommonGateTests(unittest.TestCase):
    URL = "https://www.daangn.com/kr/buy-sell/abc/"

    def test_429_is_unknown(self):
        v = mod.classify("daangn", fr("", 429, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_429"))

    def test_403_is_unknown(self):
        v = mod.classify("daangn", fr("Access Denied", 403, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_403"))

    def test_timeout_is_unknown(self):
        v = mod.classify("daangn", fr("", 0, self.URL, error="timeout"))
        self.assertEqual((v.status, v.reason), ("unknown", "timeout"))

    def test_network_error_is_unknown(self):
        v = mod.classify("daangn", fr("", 0, self.URL, error="network_error"))
        self.assertEqual((v.status, v.reason), ("unknown", "network_error"))

    def test_404_is_unknown_even_with_daangn_body(self):
        v = mod.classify("daangn", fr("<html><body>삭제된 게시글</body></html>", 404, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_404"))

    def test_410_is_unknown(self):
        v = mod.classify("daangn", fr("", 410, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_410"))

    def test_500_is_unknown(self):
        v = mod.classify("daangn", fr("", 502, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "http_502"))

    def test_redirect_to_login_is_unknown(self):
        v = mod.classify("daangn", fr(daangn_html("OnSale"), 200, "https://www.daangn.com/signin?callbackUrl=%2Farticles%2F1"))
        self.assertEqual((v.status, v.reason), ("unknown", "login_required"))

    def test_redirect_to_other_host_is_unknown(self):
        v = mod.classify("daangn", fr(daangn_html("OnSale"), 200, "https://www.daangn.com.evil.com/articles/1"))
        self.assertEqual(v.status, "unknown")

    def test_blocked_page_is_unknown(self):
        html = "<html><body>자동입력 방지 — captcha 를 풀어 주세요</body></html>"
        v = mod.classify("daangn", fr(html, 200, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "blocked_suspected"))

    def test_empty_body_is_unknown(self):
        v = mod.classify("daangn", fr("   ", 200, self.URL))
        self.assertEqual((v.status, v.reason), ("unknown", "empty_body"))

    def test_unknown_never_becomes_sold_or_deleted(self):
        cases = [
            fr("", 429, self.URL),
            fr("", 0, self.URL, error="timeout"),
            fr("", 404, self.URL),
            fr("<html><body>captcha</body></html>", 200, self.URL),
            fr("<html><body>알 수 없음</body></html>", 200, self.URL),
        ]
        for c in cases:
            v = mod.classify("daangn", c)
            self.assertEqual(v.status, "unknown", c)


# ---------------------------------------------------------------------------
# 7) fetch_url — 네트워크 실패를 예외 없이 error 로
# ---------------------------------------------------------------------------
class _FakeHeaders:
    def get_content_charset(self):
        return "utf-8"


class _FakeResp:
    def __init__(self, status=200, url="", body=b""):
        self.status = status
        self._url = url
        self._body = body
        self.headers = _FakeHeaders()
        self.closed = False

    def getcode(self):
        return self.status

    def geturl(self):
        return self._url

    def read(self, n=-1):
        return self._body[:n] if n and n >= 0 else self._body

    def close(self):
        self.closed = True


class _FakeOpener:
    def __init__(self, result):
        self.result = result

    def open(self, req, timeout=None):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FetchUrlTests(unittest.TestCase):
    def test_success(self):
        r = _FakeResp(200, "https://www.daangn.com/kr/buy-sell/abc/", "<html>ok</html>".encode())
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(r))
        self.assertEqual((fr_.http_status, fr_.error), (200, ""))
        self.assertIn("ok", fr_.body)
        self.assertTrue(r.closed)

    def test_timeout(self):
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(socket.timeout("timed out")))
        self.assertEqual((fr_.http_status, fr_.error), (0, "timeout"))

    def test_urlerror_timeout(self):
        err = urllib.error.URLError(socket.timeout("timed out"))
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(err))
        self.assertEqual(fr_.error, "timeout")

    def test_urlerror_network(self):
        err = urllib.error.URLError("Name or service not known")
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(err))
        self.assertEqual(fr_.error, "network_error")

    def test_http_404_reads_body_and_status(self):
        err = urllib.error.HTTPError(
            "https://web.joongna.com/product/1", 404, "Not Found", _FakeHeaders(),
            io.BytesIO('"삭제된 상품입니다."'.encode()),
        )
        fr_ = mod.fetch_url("https://web.joongna.com/product/1", opener=_FakeOpener(err))
        self.assertEqual(fr_.http_status, 404)
        self.assertIn("삭제된 상품입니다", fr_.body)
        self.assertEqual(fr_.error, "")

    def test_too_large(self):
        r = _FakeResp(200, "https://www.daangn.com/kr/buy-sell/abc/", b"x" * 50)
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(r), max_bytes=10)
        self.assertEqual(fr_.error, "too_large")

    def test_redirect_blocked(self):
        fr_ = mod.fetch_url("https://www.daangn.com/articles/1", opener=_FakeOpener(mod._RedirectBlocked("blocked_redirect")))
        self.assertEqual(fr_.error, "blocked_redirect")


class RedirectHandlerTests(unittest.TestCase):
    def test_redirect_to_disallowed_host_is_blocked(self):
        h = mod._ListingRedirectHandler()
        req = mod.urllib.request.Request("https://www.daangn.com/articles/1")
        with self.assertRaises(mod._RedirectBlocked):
            h.redirect_request(req, None, 302, "Found", {}, "https://evil.example.com/x")

    def test_redirect_to_http_is_blocked(self):
        h = mod._ListingRedirectHandler()
        req = mod.urllib.request.Request("https://www.daangn.com/articles/1")
        with self.assertRaises(mod._RedirectBlocked):
            h.redirect_request(req, None, 302, "Found", {}, "http://www.daangn.com/articles/2")

    def test_redirect_within_platform_is_allowed(self):
        h = mod._ListingRedirectHandler()
        req = mod.urllib.request.Request("https://www.daangn.com/articles/1")
        out = h.redirect_request(req, None, 302, "Found", {}, "https://www.daangn.com/kr/buy-sell/abc/")
        self.assertIsNotNone(out)
        self.assertEqual(out.full_url, "https://www.daangn.com/kr/buy-sell/abc/")


# ---------------------------------------------------------------------------
# 8) run_checks — 순차 · 간격 · 호스트 쿨다운
# ---------------------------------------------------------------------------
class RunChecksTests(unittest.TestCase):
    def test_sequential_with_delay(self):
        clock = FakeClock()
        items = [
            {"id": "1", "title": "첫째", "status": "active", "source_url": "https://www.daangn.com/articles/1"},
            {"id": "2", "title": "둘째", "status": "active", "source_url": "https://www.daangn.com/articles/2"},
            {"id": "3", "title": "셋째", "status": "active", "source_url": "https://m.bunjang.co.kr/products/421634500"},
        ]
        fetch = fake_fetch({
            "https://www.daangn.com/articles/1": fr(daangn_html("OnSale"), 200, "https://www.daangn.com/articles/1"),
            "https://www.daangn.com/articles/2": fr(daangn_html("Closed"), 200, "https://www.daangn.com/articles/2"),
            "https://m.bunjang.co.kr/products/421634500": fr(bunjang_html(), 200, "https://m.bunjang.co.kr/products/421634500"),
        }, clock=clock, per_request_s=0.2)
        results, requests = mod.run_checks(items, fetcher=fetch, sleeper=clock.sleep, clock=clock.now, delay=3.0)
        self.assertEqual(requests, 3)
        self.assertEqual([r.status for r in results], ["active", "sold", "active"])
        # 첫 요청 뒤 0.2초 소요 → 다음 요청까지 2.8초 대기, 그 뒤 또 2.8초
        self.assertEqual(len(clock.sleeps), 2)
        for s in clock.sleeps:
            self.assertAlmostEqual(s, 2.8, places=3)

    def test_429_cools_down_same_host_only(self):
        clock = FakeClock()
        items = [
            {"id": "1", "title": "A", "status": "active", "source_url": "https://www.daangn.com/articles/1"},
            {"id": "2", "title": "B", "status": "active", "source_url": "https://www.daangn.com/articles/2"},
            {"id": "3", "title": "C", "status": "active", "source_url": "https://web.joongna.com/product/221547745"},
            {"id": "4", "title": "D", "status": "active", "source_url": "https://web.joongna.com/product/233477427"},
        ]
        fetch = fake_fetch({
            "https://www.daangn.com/articles/1": fr("", 429, "https://www.daangn.com/articles/1"),
            "https://www.daangn.com/articles/2": fr(daangn_html("OnSale"), 200, "https://www.daangn.com/articles/2"),
            "https://web.joongna.com/product/221547745": fr(joongna_html(0), 200, "https://web.joongna.com/product/221547745"),
            "https://web.joongna.com/product/233477427": fr(joongna_html(9, "https://schema.org/SoldOut"), 200, "https://web.joongna.com/product/233477427"),
        }, clock=clock, per_request_s=0.2)
        results, requests = mod.run_checks(items, fetcher=fetch, sleeper=clock.sleep, clock=clock.now, delay=1.0)
        # 당근 1건(429) 뒤 같은 당근 2번째는 요청하지 않고 host_cooldown
        self.assertEqual(requests, 3)
        self.assertEqual([r.status for r in results], ["unknown", "unknown", "active", "sold"])
        self.assertEqual(results[0].reason, "http_429")
        self.assertEqual(results[1].reason, "host_cooldown")
        self.assertNotIn("https://www.daangn.com/articles/2", fetch.calls)
        self.assertEqual([r.reason for r in results[2:]], ["joongna_status_active", "joongna_status_sold"])

    def test_unsupported_host_no_request(self):
        clock = FakeClock()
        items = [{"id": "1", "title": "x", "status": "active", "source_url": "https://example.com/listing/1"}]
        fetch = fake_fetch({}, clock=clock)
        results, requests = mod.run_checks(items, fetcher=fetch, sleeper=clock.sleep, clock=clock.now, delay=1.0)
        self.assertEqual(requests, 0)
        self.assertEqual((results[0].status, results[0].reason), ("unknown", "host_not_allowed"))

    def test_missing_source_url_skipped(self):
        clock = FakeClock()
        items = [
            {"id": "1", "title": "no url", "status": "active", "source_url": ""},
            {"id": "2", "title": "null url", "status": "active"},
        ]
        fetch = fake_fetch({}, clock=clock)
        results, requests = mod.run_checks(items, fetcher=fetch, sleeper=clock.sleep, clock=clock.now, delay=1.0)
        self.assertEqual((results, requests), ([], 0))

    def test_timeout_result_is_unknown(self):
        clock = FakeClock()
        items = [{"id": "1", "title": "t", "status": "active", "source_url": "https://www.daangn.com/articles/1"}]
        fetch = fake_fetch({
            "https://www.daangn.com/articles/1": fr("", 0, "https://www.daangn.com/articles/1", error="timeout"),
        }, clock=clock)
        results, _ = mod.run_checks(items, fetcher=fetch, sleeper=clock.sleep, clock=clock.now, delay=1.0)
        self.assertEqual((results[0].status, results[0].reason), ("unknown", "timeout"))


# ---------------------------------------------------------------------------
# 9) payload · 요약
# ---------------------------------------------------------------------------
class PayloadTests(unittest.TestCase):
    def _result(self, **kw):
        base = dict(
            id="11111111-1111-1111-1111-111111111111", title="t", listing_status="active",
            source_url="https://www.daangn.com/articles/1", source="daangn", status="sold",
            reason="daangn_status_sold", evidence="status=Closed", http_status=200,
            final_url="https://www.daangn.com/articles/1", checked_at="2026-12-31T12:00:00Z", elapsed_ms=10,
        )
        base.update(kw)
        return mod.CheckResult(**base)

    def test_build_apply_rows(self):
        rows = mod.build_apply_rows([
            self._result(),
            self._result(id="", status="unknown", reason="host_not_allowed"),
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0].keys()), {"id", "status", "reason", "http_status", "checked_at"})
        self.assertEqual(rows[0]["status"], "sold")

    def test_summarize(self):
        results = [
            self._result(status="active", reason="daangn_status_active"),
            self._result(status="sold"),
            self._result(status="unknown", reason="http_404"),
        ]
        s = mod.summarize(results)
        self.assertEqual(s["total"], 3)
        self.assertEqual(s["by_status"], {"active": 1, "sold": 1, "deleted": 0, "unknown": 1})
        self.assertEqual(s["by_reason"]["daangn_status_sold"], 1)

    def test_count_actions(self):
        applied = {"ok": True, "results": [
            {"action": "marked_sold"}, {"action": "signal_pending"}, {"action": "signal_pending"},
            {"action": "hidden_deleted"}, {"action": "unknown_recorded"},
        ]}
        self.assertEqual(mod.count_actions(applied), {
            "marked_sold": 1, "signal_pending": 2, "hidden_deleted": 1, "unknown_recorded": 1,
        })


# ---------------------------------------------------------------------------
# 10) CLI · 환경변수
# ---------------------------------------------------------------------------
class CliTests(unittest.TestCase):
    def test_default_is_dry_run(self):
        args = mod.build_parser().parse_args([])
        self.assertFalse(args.apply)
        self.assertEqual(args.delay, mod.DEFAULT_DELAY)
        self.assertEqual(args.confirm, mod.DEFAULT_CONFIRM)

    def test_apply_flag(self):
        args = mod.build_parser().parse_args(["--apply"])
        self.assertTrue(args.apply)

    def test_supabase_config_none_partial_valid(self):
        self.assertIsNone(mod.supabase_config({}))
        with self.assertRaises(mod.ConfigError):
            mod.supabase_config({"SUPABASE_URL": "https://x.supabase.co"})
        with self.assertRaises(mod.ConfigError):
            mod.supabase_config({"SUPABASE_URL": "https://evil.example.com", "SUPABASE_SERVICE_ROLE_KEY": "k"})
        self.assertEqual(
            mod.supabase_config({"SUPABASE_URL": "https://abc.supabase.co/", "SUPABASE_SERVICE_ROLE_KEY": "k"}),
            ("https://abc.supabase.co", "k"),
        )

    def test_apply_without_env_exits_2(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "listings.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump([], fh)
            old = {k: os.environ.pop(k, None) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
            try:
                rc = mod.main(["--apply", "--listings-file", path])
            finally:
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertEqual(rc, 2)

    def test_no_source_exits_2(self):
        old = {k: os.environ.pop(k, None) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
        try:
            rc = mod.main([])
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v
        self.assertEqual(rc, 2)

    def test_delay_below_one_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "listings.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump([], fh)
            rc = mod.main(["--listings-file", path, "--delay", "0.5"])
            self.assertEqual(rc, 2)

    def test_dry_run_with_unsupported_host_writes_report_and_no_network(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "listings.json")
            report = os.path.join(td, "report.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump([
                    {"id": "1", "title": "외부", "status": "active", "source_url": "https://example.com/a"},
                ], fh)
            old = {k: os.environ.pop(k, None) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
            try:
                rc = mod.main(["--listings-file", path, "--report", report, "--delay", "1", "--quiet"])
            finally:
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertEqual(rc, 0)
            with open(report, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["mode"], "dry-run")
            self.assertEqual(data["requests_made"], 0)
            self.assertEqual(data["checked"][0]["reason"], "host_not_allowed")
            self.assertEqual(data["summary"]["by_status"]["unknown"], 1)
            self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY", json.dumps(data))

    def test_file_mode_expiry_preview_is_local_only(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "listings.json")
            report = os.path.join(td, "report.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump([
                    {"id": "old", "title": "만료", "status": "active", "source_url": "https://example.com/a",
                     "expires_at": "2020-01-01T00:00:00+00:00"},
                    {"id": "new", "title": "여유", "status": "active", "source_url": "https://example.com/b",
                     "expires_at": "2999-01-01T00:00:00Z"},
                ], fh)
            old = {k: os.environ.pop(k, None) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
            try:
                rc = mod.main(["--listings-file", path, "--report", report, "--delay", "1", "--quiet"])
            finally:
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertEqual(rc, 0)
            with open(report, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual([x["id"] for x in data["expiry_preview"]], ["old"])


# ---------------------------------------------------------------------------
# 9) 판매 상태 판정 단일 기준 — fetch-listing 과 같은 status_rules.json (2027-01-01)
# ---------------------------------------------------------------------------
class StatusRulesConformanceTests(unittest.TestCase):
    RULES_PATH = os.path.join(HERE, "..", "supabase", "functions", "fetch-listing", "status_rules.json")

    def setUp(self):
        with open(self.RULES_PATH, "r", encoding="utf-8") as fh:
            self.doc = json.load(fh)

    def test_module_reads_same_rules_file(self):
        self.assertEqual(mod.PM_STATUS_RULES, self.doc["rules"])
        self.assertEqual(mod.PM_SURVIVAL_MAP, self.doc["survival"])

    def test_conformance_cases(self):
        for c in self.doc["conformance"]:
            canon = mod.canonical_status(c["source"], c["signal"])
            self.assertEqual(canon, c["canonical"], f"{c['source']}:{c['signal']}")
            self.assertEqual(mod.survival_status(canon), c["survival"], f"{c['source']}:{c['signal']}")

    def test_classify_matches_conformance(self):
        # 같은 신호가 classify() 에서도 같은 생존점검 답으로 나온다
        dn = "https://www.daangn.com/kr/buy-sell/abc/"
        jo = "https://web.joongna.com/product/221547745"
        bj = "https://m.bunjang.co.kr/products/421634500"
        checks = [
            ("daangn", fr(daangn_html("OnSale"), 200, dn), "active"),
            ("daangn", fr(daangn_html("Ongoing"), 200, dn), "active"),
            ("daangn", fr(daangn_html("Reserved"), 200, dn), "active"),
            ("daangn", fr(daangn_html("Closed"), 200, dn), "sold"),
            ("daangn", fr(daangn_html("Hidden"), 200, dn), "unknown"),
            ("daangn", fr(daangn_html("Deleted"), 200, dn), "deleted"),
            ("joongna", fr(joongna_html(0), 200, jo), "active"),
            ("joongna", fr(joongna_html(1), 200, jo), "active"),
            ("joongna", fr(joongna_html(2), 200, jo), "sold"),
            ("joongna", fr(joongna_html(9), 200, jo), "sold"),
            ("joongna", fr(joongna_html(4), 200, jo), "deleted"),
            ("bunjang", fr(bunjang_html("https://schema.org/InStock"), 200, bj), "active"),
            ("bunjang", fr(bunjang_html("https://schema.org/LimitedAvailability", section="예약중"), 200, bj), "active"),
            ("bunjang", fr(bunjang_html("https://schema.org/SoldOut"), 200, bj), "sold"),
        ]
        for source, resp, expected in checks:
            v = mod.classify(source, resp)
            self.assertEqual(v.status, expected, f"{source} {resp.body[:40]}")

    def test_joongna_product_status_4_is_deleted(self):
        v = mod.classify("joongna", fr(joongna_html(4), 200, "https://web.joongna.com/product/221547745"))
        self.assertEqual((v.status, v.reason), ("deleted", "joongna_status_deleted"))

    def test_limited_availability_reserved_reason(self):
        v = mod.classify("bunjang", fr(bunjang_html("https://schema.org/LimitedAvailability"), 200, "https://m.bunjang.co.kr/products/421634500"))
        self.assertEqual((v.status, v.reason), ("active", "bunjang_availability_reserved"))

    def test_rules_cover_all_canonical_statuses(self):
        for st in self.doc["canonical"]:
            self.assertIn(st, self.doc["survival"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
