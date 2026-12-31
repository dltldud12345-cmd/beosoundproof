#!/usr/bin/env python3
"""중고 매물 원본 링크 자동 생존 점검 + 30일 만료 안전망 (2026-12-31 · feat/market-link-check-expiry-20261231)

■ 하는 일
  1) 운영 DB(public.listings)에서 원본 링크(source_url)가 붙은 판매중·예약중 매물을 읽는다.
  2) 당근마켓·중고나라·네이버카페·번개장터의 공개 주소를 한 건씩, 순서대로, 간격을 두고 조회해
     active / sold / deleted / unknown 으로 판정한다.
  3) --apply 이면 Supabase RPC market_link_check_apply 로 결과를 반영하고
     market_expire_stale_listings 로 30일 지난 매물을 숨긴다.
     (기본은 dry-run: 아무것도 바꾸지 않고 판정·만료 미리보기만 출력)

■ 오판 0건 원칙
  · 사이트 차단(403·캡차·로그인 벽) · 요청 제한(429) · 타임아웃 · 네트워크 오류는
    절대 sold/deleted 로 판정하지 않는다 → unknown
  · HTTP 404·410 응답만으로는 deleted 로 판정하지 않는다 → unknown
    (단, 응답 본문에 플랫폼이 '삭제된 상품입니다'처럼 직접 명시한 경우만 deleted — --strict-404 로 모두 unknown 처리)
  · unknown 은 DB 에서도 매물 상태를 바꾸지 않는다 (source_fail_count 만 +1)
  · sold/deleted 는 같은 신호가 '연속 2회'(기본, --confirm) 확인돼야 전환한다 (판정·전환은 DB 함수가 한다)
  · 상태 판정은 플랫폼 페이지의 구조화 데이터(JSON-LD availability · 상태 필드)를 우선한다.
  · 상태 판정표는 fetch-listing 과 같은 정본(supabase/functions/fetch-listing/status_rules.json)을 읽는다
    (2027-01-01 · Reserved·Ongoing·productStatus 4/9·LimitedAvailability 가 두 곳에서 같은 답을 내도록).

■ 사용
  python3 scripts/check-market-source-links.py                          # dry-run · DB 읽기만 (환경변수 필요)
  python3 scripts/check-market-source-links.py --listings-file a.json   # dry-run · 파일 입력(네트워크 조회만)
  python3 scripts/check-market-source-links.py --apply                  # 실제 반영 (SUPABASE_URL·SUPABASE_SERVICE_ROLE_KEY 필요)
  python3 scripts/test_check_market_source_links.py -v                  # 단위 테스트 (네트워크·DB 불필요)

■ 환경변수 (--apply 할 때와 DB 에서 읽을 때만)
  SUPABASE_URL                예: https://jbqilpvxdzizumjvzgvm.supabase.co
  SUPABASE_SERVICE_ROLE_KEY   service_role 키 — 절대 커밋·로그·리포트에 남기지 않는다.

■ 종료 코드
  0 정상 (unknown 이 있어도 정상 종료) · 1 예기치 못한 오류 · 2 사용법·환경변수 오류
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as _dt
import html as _html
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Optional

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------
VERSION = "2027-01-01.1"

# fetch-listing Edge Function 과 같은 UA — 당근·중고나라·번개장터는 일반 브라우저 UA 를 막고
# OG 크롤러 UA 에는 서버렌더 HTML 을 그대로 내려준다 (2026-12-20 실측).
UA = "facebookexternalhit/1.1"
ACCEPT = "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"
ACCEPT_LANGUAGE = "ko-KR,ko;q=0.9,en;q=0.5"

DEFAULT_DELAY = 3.0            # 요청 간 최소 간격(초) — 한 건씩 순서대로
DEFAULT_TIMEOUT = 10.0         # 요청 1건 제한 시간(초)
MAX_BYTES = 2_500_000          # 응답 본문 최대 크기 (fetch-listing 과 동일)
MAX_ERROR_BYTES = 500_000      # 4xx/5xx 오류 본문에서 읽는 최대 크기
MAX_REDIRECTS = 5
HOST_COOLDOWN_SECONDS = 600.0  # 429·403 을 받은 호스트는 이번 실행에서 더 건드리지 않는다
DEFAULT_CONFIRM = 2
DEFAULT_LIMIT = 100

RPC_APPLY = "market_link_check_apply"
RPC_EXPIRE = "market_expire_stale_listings"

STATUSES = ("active", "sold", "deleted", "unknown")

# ---------------------------------------------------------------------------
# 판매 상태 판정 — fetch-listing 과 같은 정본을 읽는다 (2027-01-01)
#   supabase/functions/fetch-listing/status_rules.json  ·  rules = 원시 신호 → 상세 상태,
#   survival = 상세 상태 → 이 스크립트가 기록하는 4값(active/sold/deleted/unknown).
#   예) 당근 Reserved → 상세 reserved → 생존점검 active(살아 있음 · reason daangn_status_reserved)
#       번개장터 LimitedAvailability → 상세 reserved → 생존점검 active
#       당근 Ongoing·OnSale → active · 중고나라 productStatus 4 → deleted · 9 → sold
# ---------------------------------------------------------------------------
_STATUS_RULES_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "supabase", "functions", "fetch-listing", "status_rules.json"
)
with open(_STATUS_RULES_PATH, "r", encoding="utf-8") as _f:
    STATUS_RULES = json.load(_f)
PM_STATUS_RULES = STATUS_RULES["rules"]
PM_SURVIVAL_MAP = STATUS_RULES["survival"]


def canonical_status(source: str, signal: Any) -> str:
    """원시 신호 → 상세 상태(active/reserved/sold/hidden/deleted/unknown). fetch-listing 의 canonicalStatus 와 같은 표."""
    if source == "joongna":
        return PM_STATUS_RULES["joongna"].get(str(signal if signal is not None else "").strip(), "unknown")
    s = str(signal if signal is not None else "").lower().strip()
    if not s:
        return "unknown"
    for needle, st in PM_STATUS_RULES.get(source, []):
        if needle in s:
            return st
    return "unknown"


def survival_status(status: str) -> str:
    """상세 상태 → 생존 점검 4값. reserved 는 살아 있는 매물(active), hidden 은 판정 불가(unknown)."""
    return PM_SURVIVAL_MAP.get(status, "unknown")

# 원본 링크로 허용하는 호스트 → 플랫폼
HOST_SOURCE = {
    "daangn.com": "daangn",
    "www.daangn.com": "daangn",
    "joongna.com": "joongna",
    "www.joongna.com": "joongna",
    "m.joongna.com": "joongna",
    "web.joongna.com": "joongna",
    "cafe.naver.com": "naver_cafe",
    "bunjang.co.kr": "bunjang",
    "www.bunjang.co.kr": "bunjang",
    "m.bunjang.co.kr": "bunjang",
}

SOURCE_LABEL = {
    "daangn": "당근",
    "joongna": "중고나라",
    "naver_cafe": "네이버카페",
    "bunjang": "번개장터",
    "": "-",
}


# ---------------------------------------------------------------------------
# 자료 구조
# ---------------------------------------------------------------------------
@dataclass
class FetchResponse:
    http_status: int = 0
    final_url: str = ""
    body: str = ""
    error: str = ""          # "", timeout, network_error, too_large, blocked_redirect, bad_redirect, too_many_redirects, bad_url
    elapsed_ms: int = 0


@dataclass
class Verdict:
    status: str              # active | sold | deleted | unknown
    reason: str              # 짧은 사유 코드 (예: daangn_status_sold, http_429, timeout)
    evidence: str = ""       # 근거 한 줄 (예: availability=SoldOut)
    http_status: int = 0
    final_url: str = ""


@dataclass
class CheckResult:
    id: str
    title: str
    listing_status: str
    source_url: str
    source: str
    status: str
    reason: str
    evidence: str
    http_status: int
    final_url: str
    checked_at: str
    elapsed_ms: int

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


# ---------------------------------------------------------------------------
# URL 검증
# ---------------------------------------------------------------------------
_URL_IN_TEXT_RE = re.compile(r"https?://\S+", re.I)


def normalize_source_url(raw: str) -> tuple[str, str]:
    """원본 링크 문자열 → (정규화된 https URL, 플랫폼 코드). 허용 호스트가 아니면 ValueError."""
    s = str(raw or "").strip()
    m = _URL_IN_TEXT_RE.search(s)
    if not m:
        raise ValueError("bad_url")
    try:
        u = urllib.parse.urlsplit(m.group(0))
        host = (u.hostname or "").lower().rstrip(".")
    except ValueError as exc:
        raise ValueError("bad_url") from exc
    if u.scheme.lower() not in ("http", "https") or not host:
        raise ValueError("bad_url")
    if u.username or u.password or u.port not in (None, 80, 443):
        raise ValueError("bad_url")
    if host not in HOST_SOURCE:
        raise ValueError("host_not_allowed")
    path = u.path or "/"
    url = urllib.parse.urlunsplit(("https", host, path, u.query, ""))
    return url, HOST_SOURCE[host]


def host_of(url: str) -> str:
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


# ---------------------------------------------------------------------------
# HTML 도우미 (fetch-listing Edge Function 의 파서를 파이썬으로 옮김)
# ---------------------------------------------------------------------------
def _decode_entities(s: str) -> str:
    return _html.unescape(s or "")


def _parse_attrs(tag: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in re.finditer(
        r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", tag
    ):
        attrs[m.group(1).lower()] = _decode_entities(m.group(2) or m.group(3) or m.group(4) or "")
    return attrs


def get_metas(html: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in re.finditer(r"<meta\b[^>]*>", html, re.I):
        a = _parse_attrs(m.group(0))
        key = str(a.get("property") or a.get("name") or a.get("id") or a.get("itemprop") or "").strip().lower()
        if key and a.get("content") is not None and out.get(key) is None:
            out[key] = a["content"]
    return out


def get_title(html: str) -> str:
    m = re.search(r"<title[^>]*>([\s\S]*?)</title>", html, re.I)
    return _decode_entities(m.group(1)).replace("\n", " ").strip() if m else ""


def get_json_ld(html: str) -> list[Any]:
    out: list[Any] = []
    for m in re.finditer(
        r"""<script\b[^>]*type\s*=\s*["']application/ld\+json["'][^>]*>([\s\S]*?)</script>""", html, re.I
    ):
        raw = m.group(1).strip()
        if not raw:
            continue
        try:
            out.append(json.loads(raw))
        except Exception:
            try:
                out.append(json.loads(_decode_entities(raw)))
            except Exception:
                pass
    return out


def _flatten_ld(docs: Iterable[Any]) -> list[Any]:
    out: list[Any] = []

    def visit(x: Any) -> None:
        if not x:
            return
        if isinstance(x, list):
            for v in x:
                visit(v)
            return
        if isinstance(x, dict):
            g = x.get("@graph")
            if isinstance(g, list):
                visit(g)
            out.append(x)

    for d in docs:
        visit(d)
    return out


def _is_product(node: Any) -> bool:
    t = node.get("@type") if isinstance(node, dict) else None
    return t == "Product" or (isinstance(t, list) and "Product" in t)


def ld_products(html: str) -> list[dict]:
    return [n for n in _flatten_ld(get_json_ld(html)) if _is_product(n)]


def extract_assigned_json(html: str, marker: str) -> Any:
    """`window.__remixContext = {...}` 같은 대입형 JSON 을 중괄호 짝맞춤으로 뽑는다."""
    idx = html.find(marker)
    if idx < 0:
        return None
    eq = html.find("=", idx + len(marker))
    if eq < 0:
        return None
    brace = html.find("{", eq)
    if brace < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(brace, len(html)):
        ch = html[i]
        if in_str:
            if esc:
                esc = False
                continue
            if ch == "\\":
                esc = True
                continue
            if ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[brace : i + 1])
                except Exception:
                    return None
    return None


def deep_find_product(node: Any, depth: int = 0) -> Optional[dict]:
    if not node or depth > 10:
        return None
    if isinstance(node, list):
        for v in node:
            r = deep_find_product(v, depth + 1)
            if r:
                return r
        return None
    if isinstance(node, dict):
        if (
            isinstance(node.get("content"), str)
            and isinstance(node.get("title"), str)
            and isinstance(node.get("images"), list)
            and "price" in node
        ):
            return node
        for k in node.keys():
            r = deep_find_product(node.get(k), depth + 1)
            if r:
                return r
    return None


def _strip_tags_to_text(html: str) -> str:
    s = re.sub(r"<!--[\s\S]*?-->", " ", html or "")
    s = re.sub(r"<(?:br|/p|/li|/dt|/dd|/h\d|/div|/section)\b[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return _decode_entities(s)


def _offer_of(product: Any) -> dict:
    if not isinstance(product, dict):
        return {}
    offers = product.get("offers")
    if isinstance(offers, list):
        return offers[0] if offers and isinstance(offers[0], dict) else {}
    return offers if isinstance(offers, dict) else {}


def _status_from_availability(av: Any) -> str:
    """JSON-LD availability → 상세 상태(단일 표). 기록 전에는 survival_status() 로 투영한다."""
    return canonical_status("bunjang", av)


_BLOCK_MARKERS = (
    "captcha",
    "자동입력 방지",
    "자동 입력 방지",
    "access denied",
    "cf-chl",
    "just a moment...",
    "비정상적인 접근",
    "요청이 너무 많",
    "are you a robot",
)
_DELETED_TEXT_RE = re.compile(
    r"삭제된\s*(?:게시글|상품|글)|게시글이?\s*삭제|삭제되었거나|존재하지 않는 (?:게시글|상품)|페이지를 찾을 수 없습니다"
)
_NAVER_DELETED_RE = re.compile(r"삭제된\s*(?:게시글|글)|게시글이?\s*삭제|삭제되었거나|존재하지 않는 게시글")


def _looks_blocked(html: str) -> bool:
    low = (html or "")[:200_000].lower()
    return any(m in low for m in _BLOCK_MARKERS)


# ---------------------------------------------------------------------------
# 플랫폼별 판정 — 구조화 데이터 우선, 없으면 확실한 본문 표시만
# ---------------------------------------------------------------------------
def _classify_daangn(html: str, final_url: str) -> Optional[Verdict]:
    ctx = extract_assigned_json(html, "window.__remixContext")
    product = None
    if isinstance(ctx, dict):
        st = ctx.get("state")
        loader = st.get("loaderData") if isinstance(st, dict) else None
        product = deep_find_product(loader if loader is not None else ctx)
    if product:
        raw = str(product.get("status") or "").strip()
        title = str(product.get("title") or "")
        if raw:
            canon = canonical_status("daangn", raw)
            if canon == "deleted":
                return Verdict("deleted", "daangn_status_deleted", f"status={product.get('status')}")
            if canon == "reserved":
                return Verdict(survival_status(canon), "daangn_status_reserved", f"status={product.get('status')}")
            if canon == "sold":
                return Verdict(survival_status(canon), "daangn_status_sold", f"status={product.get('status')}")
            if canon == "hidden":
                return Verdict(survival_status(canon), "daangn_status_hidden", f"status={product.get('status')}")
            if canon == "active":
                return Verdict(survival_status(canon), "daangn_status_active", f"status={product.get('status')}")
            return Verdict("unknown", "daangn_status_unrecognized", f"status={product.get('status')}")
        if title:
            # 상태 필드가 없는 상품 노드 → JSON-LD availability 로만 보조 판정
            for p in ld_products(html):
                s = _status_from_availability(_offer_of(p).get("availability"))
                if s != "unknown":
                    return Verdict(survival_status(s), "daangn_ld_availability", f"availability={_offer_of(p).get('availability')}")
            return Verdict("unknown", "daangn_status_missing", f"title={title[:40]}")

    # 상품 노드가 없을 때 — 플랫폼이 삭제를 직접 표시한 경우만 deleted
    if re.search(r'"status"\s*:\s*\\?"Deleted\\?"', html) or re.search(
        r"삭제된\s*게시글|게시글이?\s*삭제|존재하지 않는 게시글", html
    ):
        return Verdict("deleted", "daangn_deleted_marker", "삭제된 게시글 표시")
    for p in ld_products(html):
        s = _status_from_availability(_offer_of(p).get("availability"))
        if s != "unknown":
            return Verdict(survival_status(s), "daangn_ld_availability", f"availability={_offer_of(p).get('availability')}")
    return None


def _classify_joongna(html: str, final_url: str) -> Optional[Verdict]:
    # 플랫폼이 본문에 직접 명시하는 삭제 메시지 (실측: 삭제 상품 → {"message":"삭제된 상품입니다."})
    if re.search(r"삭제된\s*상품입니다", html):
        return Verdict("deleted", "joongna_deleted_message", "삭제된 상품입니다")

    ps_m = re.search(r"productStatus\\*\"?\s*:\s*(\d+)", html)
    ps = int(ps_m.group(1)) if ps_m else None
    products = ld_products(html)
    product = None
    pid_m = re.search(r"/product(?:-detail)?/(\d+)", urllib.parse.urlsplit(final_url or "").path)
    if pid_m:
        for p in products:
            if str(p.get("sku") or "") == pid_m.group(1):
                product = p
                break
    if product is None and products:
        product = next((p for p in products if _offer_of(p)), None) or products[0]
    av = _offer_of(product).get("availability") if product else None

    if ps is not None:
        canon = canonical_status("joongna", ps)
        if canon == "deleted":
            return Verdict("deleted", "joongna_status_deleted", f"productStatus={ps}")
        if canon == "sold":
            return Verdict("sold", "joongna_status_sold", f"productStatus={ps}")
        if canon in ("active", "reserved"):
            reason = "joongna_status_reserved" if canon == "reserved" else "joongna_status_active"
            return Verdict(survival_status(canon), reason, f"productStatus={ps}")

    s_av = _status_from_availability(av)
    if s_av != "unknown":
        return Verdict(survival_status(s_av), "joongna_ld_availability", f"availability={av}")

    if product and str(product.get("name") or "").strip():
        # 상품 데이터는 있는데 상태 표시가 없음 — 본문 배지 글자(판매완료·거래완료)가 있을 때만 sold
        if re.search(r"판매\s?완료|거래\s?완료", html):
            return Verdict("sold", "joongna_sold_text", "판매완료/거래완료 표시")
        return Verdict("active", "joongna_product_present", f"title={str(product.get('name'))[:40]}")

    if "페이지를 찾을 수 없습니다" in html:
        return Verdict("unknown", "joongna_not_found_page", "페이지를 찾을 수 없습니다")
    return None


def _classify_bunjang(html: str, final_url: str) -> Optional[Verdict]:
    pid_m = re.search(r"/products?/(\d+)", urllib.parse.urlsplit(final_url or "").path)
    pid = pid_m.group(1) if pid_m else ""
    products = ld_products(html)
    product = None
    if pid:
        product = next((p for p in products if str(p.get("sku") or "") == pid), None)
    if product is None:
        product = next((p for p in products if _offer_of(p)), None) or (products[0] if products else None)
    av = _offer_of(product).get("availability") if product else None

    s_av = _status_from_availability(av)
    if s_av == "sold":
        return Verdict("sold", "bunjang_availability_soldout", f"availability={av}")
    if s_av in ("active", "reserved"):
        sec_m = re.search(r"<section\b[^>]*>([\s\S]*?)</section>", html, re.I)
        sec = _strip_tags_to_text(sec_m.group(1)) if sec_m else ""
        if s_av == "reserved" or "예약중" in sec or "예약 중" in sec:
            # LimitedAvailability(예약중) — 생존점검은 판매중 계열(active)로 기록한다
            return Verdict(survival_status(s_av), "bunjang_availability_reserved", f"availability={av}")
        return Verdict("active", "bunjang_availability_active", f"availability={av}")

    if re.search(r"삭제된\s*상품|삭제되었거나|게시글이\s*삭제|존재하지 않는 상품", html):
        return Verdict("deleted", "bunjang_deleted_marker", "삭제된 상품 표시")

    if product:
        sec_m = re.search(r"<section\b[^>]*>([\s\S]*?)</section>", html, re.I)
        sec = _strip_tags_to_text(sec_m.group(1)) if sec_m else ""
        name = str(product.get("name") or "").strip()
        if re.search(r"판매\s?완료|거래\s?완료", sec or html):
            return Verdict("sold", "bunjang_sold_text", "판매완료 표시")
        if name:
            # availability 가 없거나 모르는 값이면 추측하지 않는다 → unknown
            return Verdict("unknown", "bunjang_availability_unknown", f"availability={av}")
    return None


def _classify_naver_cafe(html: str, final_url: str) -> Optional[Verdict]:
    metas = get_metas(html)
    og_title = (metas.get("og:title") or "").strip()
    title = og_title or get_title(html)

    # 카페 게시글은 상품 상태 필드가 없어 보수적으로: 삭제 문구 · 제목의 판매완료 표시만 신뢰한다.
    if _NAVER_DELETED_RE.search(html):
        return Verdict("deleted", "naver_cafe_deleted_marker", "삭제된 게시글 표시")
    if title and re.search(r"판매\s?완료|거래\s?완료|판매\s?종료|팔렸", title):
        return Verdict("sold", "naver_cafe_title_sold", f"title={title[:40]}")
    if title and "cafe.naver.com" in (final_url or ""):
        return Verdict("active", "naver_cafe_article_present", f"title={title[:40]}")
    return None


# ---------------------------------------------------------------------------
# 공통 판정
# ---------------------------------------------------------------------------
_LOGIN_PATH_RE = re.compile(r"/(?:signin|sign-in|login|log-in|nidlogin|auth)(?:/|$|\?)", re.I)


def classify(source: str, fr: FetchResponse, *, strict_404: bool = False) -> Verdict:
    """FetchResponse → Verdict (active/sold/deleted/unknown + reason)."""
    hs = int(fr.http_status or 0)
    final = fr.final_url or ""
    body = fr.body or ""

    if fr.error:
        if fr.error == "timeout":
            return Verdict("unknown", "timeout", "응답 시간 초과", hs, final)
        if fr.error in ("rate_limited", "http_429"):
            return Verdict("unknown", "http_429", "요청 제한", hs, final)
        return Verdict("unknown", fr.error, "", hs, final)

    host = host_of(final)
    if host and host not in HOST_SOURCE:
        return Verdict("unknown", "redirected_away", f"다른 주소로 이동 → {host}", hs, final)
    if final and _LOGIN_PATH_RE.search(urllib.parse.urlsplit(final).path or ""):
        return Verdict("unknown", "login_required", "로그인 화면으로 이동", hs, final)

    if hs in (401, 403):
        return Verdict("unknown", f"http_{hs}", "사이트에서 자동 읽기를 막음", hs, final)
    if hs == 429:
        return Verdict("unknown", "http_429", "사이트 요청 제한", hs, final)
    if hs in (404, 410):
        # HTTP 404/410 만으로는 절대 deleted 로 판정하지 않는다.
        if (
            not strict_404
            and source == "joongna"
            and re.search(r"삭제된\s*상품입니다", body)
        ):
            return Verdict("deleted", "joongna_deleted_message_http404", "삭제된 상품입니다", hs, final)
        return Verdict("unknown", f"http_{hs}", "HTTP 404/410 — 삭제로 단정하지 않음", hs, final)
    if hs >= 500:
        return Verdict("unknown", f"http_{hs}", "사이트 오류", hs, final)
    if hs != 200:
        return Verdict("unknown", f"http_{hs}", "", hs, final)
    if not body.strip():
        return Verdict("unknown", "empty_body", "빈 응답", hs, final)

    v: Optional[Verdict] = None
    if source == "daangn":
        v = _classify_daangn(body, final)
    elif source == "joongna":
        v = _classify_joongna(body, final)
    elif source == "bunjang":
        v = _classify_bunjang(body, final)
    elif source == "naver_cafe":
        v = _classify_naver_cafe(body, final)

    if v is None:
        if _looks_blocked(body):
            return Verdict("unknown", "blocked_suspected", "차단·캡차·로그인 벽으로 보임", hs, final)
        return Verdict("unknown", "parse_failed", "페이지 구조에서 판정 근거를 찾지 못함", hs, final)

    if v.status not in STATUSES:
        v.status = "unknown"
    v.http_status = hs
    v.final_url = final
    if v.status == "unknown" and v.reason in ("", "parse_failed") and _looks_blocked(body):
        v.reason = "blocked_suspected"
    return v


# ---------------------------------------------------------------------------
# 조회 (단건 · 순차 · 간격 · 리다이렉트 화이트리스트)
# ---------------------------------------------------------------------------
class _RedirectBlocked(Exception):
    pass


class _ListingRedirectHandler(urllib.request.HTTPRedirectHandler):
    max_redirections = MAX_REDIRECTS

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        try:
            u = urllib.parse.urlsplit(newurl)
            host = (u.hostname or "").lower().rstrip(".")
        except ValueError as exc:
            raise _RedirectBlocked("bad_redirect") from exc
        if u.scheme != "https" or host not in HOST_SOURCE:
            raise _RedirectBlocked("blocked_redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def build_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_ListingRedirectHandler())


def _charset_of(headers: Any) -> str:
    try:
        cs = headers.get_content_charset() if headers is not None else None
        return cs or "utf-8"
    except Exception:
        return "utf-8"


def fetch_url(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = MAX_BYTES,
    opener: Any = None,
    clock: Callable[[], float] = time.monotonic,
) -> FetchResponse:
    """공개 URL 1건을 GET 으로 읽는다. 모든 실패는 예외 대신 FetchResponse.error 로 돌려준다."""
    op = opener or build_opener()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": ACCEPT, "Accept-Language": ACCEPT_LANGUAGE})
    t0 = clock()

    def ms() -> int:
        return int((clock() - t0) * 1000)

    res = None
    try:
        res = op.open(req, timeout=timeout)
        status = int(getattr(res, "status", None) or res.getcode() or 0)
        final = str(getattr(res, "geturl", lambda: url)() or url)
        raw = res.read(max_bytes + 1) or b""
        if len(raw) > max_bytes:
            return FetchResponse(status, final, "", "too_large", ms())
        body = raw.decode(_charset_of(getattr(res, "headers", None)), "ignore")
        return FetchResponse(status, final, body, "", ms())
    except _RedirectBlocked as exc:
        return FetchResponse(0, url, "", str(exc) or "blocked_redirect", ms())
    except urllib.error.HTTPError as exc:
        status = int(getattr(exc, "code", 0) or 0)
        try:
            raw = exc.read(MAX_ERROR_BYTES) or b""
            body = raw.decode(_charset_of(getattr(exc, "headers", None)), "ignore")
        except Exception:
            body = ""
        final = str(getattr(exc, "geturl", lambda: url)() or url)
        return FetchResponse(status, final, body, "", ms())
    except (socket.timeout, TimeoutError):
        return FetchResponse(0, url, "", "timeout", ms())
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in str(reason).lower():
            return FetchResponse(0, url, "", "timeout", ms())
        return FetchResponse(0, url, "", "network_error", ms())
    except (ssl.SSLError, OSError):
        return FetchResponse(0, url, "", "network_error", ms())
    except Exception:
        return FetchResponse(0, url, "", "network_error", ms())
    finally:
        try:
            if res is not None:
                res.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 점검 루프
# ---------------------------------------------------------------------------
def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_iso(s: Any) -> Optional[_dt.datetime]:
    try:
        d = _dt.datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
        return d if d.tzinfo is not None else d.replace(tzinfo=_dt.timezone.utc)
    except Exception:
        return None


def run_checks(
    listings: Iterable[dict],
    *,
    fetcher: Callable[[str], FetchResponse] = fetch_url,
    sleeper: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    delay: float = DEFAULT_DELAY,
    strict_404: bool = False,
    host_cooldown_s: float = HOST_COOLDOWN_SECONDS,
    log: Optional[Callable[[str], None]] = None,
) -> tuple[list[CheckResult], int]:
    """매물 목록을 한 건씩 순서대로 점검한다. 반환: (결과 목록, 실제 요청 횟수)."""
    results: list[CheckResult] = []
    requests_made = 0
    last_request_at: Optional[float] = None
    cooldown_until: dict[str, float] = {}

    for item in listings or []:
        raw_url = str(item.get("source_url") or "").strip()
        if not raw_url:
            continue
        lid = str(item.get("id") or "")
        title = str(item.get("title") or "")
        listing_status = str(item.get("status") or "")
        checked_at = _now_iso()

        try:
            url, source = normalize_source_url(raw_url)
        except ValueError as exc:
            results.append(
                CheckResult(lid, title, listing_status, raw_url, "", "unknown", str(exc), "", 0, "", checked_at, 0)
            )
            continue

        host = host_of(url)
        now = clock()
        if host in cooldown_until and now < cooldown_until[host]:
            results.append(
                CheckResult(
                    lid, title, listing_status, url, source, "unknown", "host_cooldown",
                    "같은 사이트에서 429·403 을 받아 이번 실행에서는 건너뜀", 0, "", checked_at, 0,
                )
            )
            continue

        if last_request_at is not None and delay > 0:
            wait = delay - (clock() - last_request_at)
            if wait > 0:
                sleeper(wait)
        last_request_at = clock()

        req_t0 = clock()
        fr = fetcher(url)
        requests_made += 1
        elapsed = fr.elapsed_ms or int((clock() - req_t0) * 1000)
        verdict = classify(source, fr, strict_404=strict_404)
        if fr.error == "" and fr.http_status in (429, 403):
            cooldown_until[host] = clock() + host_cooldown_s

        res = CheckResult(
            lid, title, listing_status, url, source, verdict.status, verdict.reason, verdict.evidence,
            verdict.http_status, verdict.final_url, checked_at, elapsed,
        )
        results.append(res)
        if log:
            log(format_line(res))
    return results, requests_made


def format_line(r: CheckResult) -> str:
    tag = {"active": "판매중", "sold": "판매완료", "deleted": "삭제됨", "unknown": "확인불가"}.get(r.status, r.status)
    ev = f" · {r.evidence}" if r.evidence else ""
    return f"- [{tag}] {r.source_label:<5} http {r.http_status or '-'} · {r.reason}{ev} · {r.title[:32] or r.id}"


def source_label(source: str) -> str:
    return SOURCE_LABEL.get(source, source or "-")


# CheckResult 에 표시용 라벨을 붙인다 (dataclass 필드는 유지)
CheckResult.source_label = property(lambda self: source_label(self.source))  # type: ignore[attr-defined]


def summarize(results: Iterable[CheckResult]) -> dict:
    by_status = {s: 0 for s in STATUSES}
    by_reason: dict[str, int] = {}
    for r in results:
        by_status[r.status] = by_status.get(r.status, 0) + 1
        by_reason[r.reason] = by_reason.get(r.reason, 0) + 1
    return {"total": sum(by_status.values()), "by_status": by_status, "by_reason": dict(sorted(by_reason.items()))}


def build_apply_rows(results: Iterable[CheckResult]) -> list[dict]:
    """market_link_check_apply(p_rows) 에 보낼 최소 payload."""
    rows: list[dict] = []
    for r in results:
        if not r.id:
            continue
        rows.append({
            "id": r.id,
            "status": r.status,
            "reason": r.reason,
            "http_status": r.http_status,
            "checked_at": r.checked_at,
        })
    return rows


def count_actions(apply_result: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in (apply_result or {}).get("results") or []:
        if not isinstance(row, dict):
            continue
        a = str(row.get("action") or "")
        if a:
            out[a] = out.get(a, 0) + 1
    return out


# ---------------------------------------------------------------------------
# Supabase (service_role) — 읽기 · RPC
# ---------------------------------------------------------------------------
class ConfigError(Exception):
    pass


def supabase_config(env: Optional[dict] = None) -> Optional[tuple[str, str]]:
    env = os.environ if env is None else env
    url = str(env.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = str(env.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not url and not key:
        return None
    if not url or not key:
        raise ConfigError("SUPABASE_URL 과 SUPABASE_SERVICE_ROLE_KEY 를 둘 다 지정해야 합니다.")
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not u.hostname or not u.hostname.endswith(".supabase.co"):
        raise ConfigError("SUPABASE_URL 은 https://<ref>.supabase.co 형식이어야 합니다.")
    return url, key


def _http_json(method: str, url: str, key: str, payload: Any = None, *, timeout: float = 20.0, opener: Any = None) -> Any:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "apikey": key,
        "Authorization": "Bearer " + key,
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    op = opener or urllib.request.build_opener()
    try:
        with op.open(req, timeout=timeout) as res:
            raw = res.read() or b""
            return json.loads(raw.decode("utf-8", "ignore")) if raw else None
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "ignore")[:400]
        except Exception:
            pass
        raise RuntimeError(f"Supabase {method} {url.split('/rest/v1/')[-1]} → HTTP {exc.code} {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Supabase 연결 실패: {exc.reason}") from exc


def supabase_select_listings(
    base_url: str,
    key: str,
    *,
    statuses: Iterable[str] = ("active", "reserved"),
    limit: int = DEFAULT_LIMIT,
    opener: Any = None,
) -> list[dict]:
    statuses = [s for s in statuses if s]
    params = {
        "select": "id,title,status,source_url,source_status,source_fail_count,source_signal_count,source_checked_at,expires_at",
        "source_url": "not.is.null",
        "order": "id.asc",
        "limit": str(max(1, min(int(limit), 500))),
    }
    if statuses:
        params["status"] = "in.(" + ",".join(statuses) + ")"
    url = base_url + "/rest/v1/listings?" + urllib.parse.urlencode(params)
    rows = _http_json("GET", url, key, opener=opener)
    return rows if isinstance(rows, list) else []


def supabase_rpc(base_url: str, key: str, name: str, payload: dict, *, opener: Any = None) -> Any:
    url = base_url + "/rest/v1/rpc/" + name
    return _http_json("POST", url, key, payload, opener=opener)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _load_listings_file(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("listings") or data.get("items") or []
    if not isinstance(data, list):
        raise ValueError("listings 파일은 JSON 배열이어야 합니다.")
    return [x for x in data if isinstance(x, dict)]


def _write_report(path: str, report: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="check-market-source-links.py",
        description="중고 매물 원본 링크 생존 점검 + 30일 만료 안전망 (기본 dry-run)",
    )
    p.add_argument("--apply", action="store_true",
                   help="실제 DB 반영 (기본 꺼짐=dry-run). SUPABASE_URL·SUPABASE_SERVICE_ROLE_KEY 필요")
    p.add_argument("--listings-file", default="",
                   help="DB 대신 읽을 매물 JSON 파일 [{id,title,status,source_url}]")
    p.add_argument("--confirm", type=int, default=DEFAULT_CONFIRM,
                   help=f"sold/deleted 연속 확인 횟수 (기본 {DEFAULT_CONFIRM}, 1~5)")
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY,
                   help=f"요청 간 최소 간격 초 (기본 {DEFAULT_DELAY}, 1초 미만 불가)")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help=f"요청 1건 제한 시간 초 (기본 {DEFAULT_TIMEOUT})")
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help=f"DB 에서 읽을 최대 건수 (기본 {DEFAULT_LIMIT})")
    p.add_argument("--status", default="active,reserved",
                   help="DB 에서 읽을 매물 상태 (기본 active,reserved · 빈 값이면 전체)")
    p.add_argument("--strict-404", action="store_true",
                   help="HTTP 404/410 은 본문에 삭제 문구가 있어도 모두 unknown 처리")
    p.add_argument("--skip-expiry", action="store_true", help="30일 만료 점검·처리를 건너뜀")
    p.add_argument("--report", default="", help="결과 JSON 리포트를 저장할 경로")
    p.add_argument("--quiet", action="store_true", help="건별 출력을 생략하고 요약만 출력")
    p.add_argument("--version", action="version", version=VERSION)
    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not (1 <= int(args.confirm) <= 5):
        print("--confirm 은 1~5 사이여야 합니다.", file=sys.stderr)
        return 2
    if args.delay < 1.0:
        print("--delay 는 1초 이상이어야 합니다 (사이트 예의 간격).", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("--timeout 은 0보다 커야 합니다.", file=sys.stderr)
        return 2

    try:
        cfg = supabase_config()
    except ConfigError as exc:
        print(f"환경변수 오류: {exc}", file=sys.stderr)
        return 2

    if args.apply and not cfg:
        print("--apply 에는 SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY 환경변수가 필요합니다. "
              "아무것도 바꾸지 않았습니다.", file=sys.stderr)
        return 2

    listings: list[dict] = []
    source_of_listings = ""
    if args.listings_file:
        try:
            listings = _load_listings_file(args.listings_file)
        except Exception as exc:
            print(f"매물 파일을 읽지 못했습니다: {exc}", file=sys.stderr)
            return 2
        source_of_listings = f"file:{args.listings_file}"
    elif cfg:
        statuses = [s.strip() for s in str(args.status or "").split(",") if s.strip()]
        try:
            listings = supabase_select_listings(cfg[0], cfg[1], statuses=statuses, limit=args.limit)
        except Exception as exc:
            msg = str(exc)
            hint = ""
            if "source_url" in msg or "source_status" in msg or "expires_at" in msg or "PGRST204" in msg:
                hint = " — supabase/10-market-link-check-expiry.sql 이 아직 적용되지 않았을 수 있습니다."
            print(f"매물 목록을 읽지 못했습니다: {msg}{hint}", file=sys.stderr)
            return 1
        source_of_listings = "db"
    else:
        print("매물을 읽을 곳이 없습니다 — SUPABASE_URL·SUPABASE_SERVICE_ROLE_KEY 를 주거나 "
              "--listings-file 로 파일을 지정하세요. (dry-run 도 읽기는 필요합니다)", file=sys.stderr)
        return 2

    log = (lambda s: None) if args.quiet else (lambda s: print(s, flush=True))
    mode = "apply" if args.apply else "dry-run"
    if not args.quiet:
        print(f"[중고 매물 원본 링크 점검] {VERSION} · {mode}"
              + (" · 변경 없음(미리보기)" if not args.apply else "")
              + f" · 입력 {len(listings)}건 ({source_of_listings}) · 연속확인 {args.confirm}회 · 간격 {args.delay:g}s", flush=True)

    results, requests_made = run_checks(
        listings,
        fetcher=lambda u: fetch_url(u, timeout=args.timeout),
        delay=args.delay,
        strict_404=args.strict_404,
        log=log,
    )
    summary = summarize(results)

    report: dict[str, Any] = {
        "version": VERSION,
        "generated_at": _now_iso(),
        "mode": mode,
        "confirm": args.confirm,
        "strict_404": bool(args.strict_404),
        "delay_s": args.delay,
        "input": source_of_listings,
        "requests_made": requests_made,
        "checked": [r.to_dict() for r in results],
        "summary": summary,
        "expiry_preview": None,
        "apply_result": None,
        "expire_result": None,
    }

    print(f"결과: active {summary['by_status'].get('active', 0)} · sold {summary['by_status'].get('sold', 0)}"
          f" · deleted {summary['by_status'].get('deleted', 0)} · unknown {summary['by_status'].get('unknown', 0)}"
          f" (요청 {requests_made}회)", flush=True)

    # 30일 만료 미리보기 / 적용
    #   · DB 에서 읽은 실행(Cron·수동) → RPC 미리보기( dry-run ) / 적용( apply )
    #   · --listings-file dry-run 은 DB 를 전혀 건드리지 않고 파일의 expires_at 으로만 미리보기
    expiry_listings: list[dict] = []
    if not args.skip_expiry:
        use_db_expiry = bool(cfg) and (not args.listings_file or args.apply)
        if use_db_expiry:
            try:
                exp = supabase_rpc(cfg[0], cfg[1], RPC_EXPIRE, {"p_dry_run": not args.apply})
                report["expire_result"] = exp
                expiry_listings = list((exp or {}).get("listings") or [])
                if args.apply:
                    print(f"30일 만료 처리: {int((exp or {}).get('hidden') or 0)}건 숨김", flush=True)
                else:
                    report["expiry_preview"] = expiry_listings
                    print(f"30일 만료 예정(미리보기, 변경 없음): {len(expiry_listings)}건", flush=True)
            except Exception as exc:
                print(f"30일 만료 처리에 실패했습니다: {exc}", file=sys.stderr)
                if args.apply:
                    return 1
        else:
            # 파일 입력 dry-run: 파일에 expires_at 이 있으면 로컬에서 미리보기만 (DB 호출 없음)
            now_dt = _dt.datetime.now(_dt.timezone.utc)
            for it in listings:
                exp_dt = _parse_iso(it.get("expires_at"))
                if exp_dt and str(it.get("status") or "") in ("active", "reserved") and exp_dt <= now_dt:
                    expiry_listings.append({"id": it.get("id"), "title": it.get("title"), "expires_at": it.get("expires_at")})
            report["expiry_preview"] = expiry_listings
            if expiry_listings:
                print(f"30일 만료 예정(미리보기, 변경 없음): {len(expiry_listings)}건", flush=True)

    # 원본 링크 점검 결과 반영
    if args.apply:
        rows = build_apply_rows(results)
        try:
            applied = supabase_rpc(cfg[0], cfg[1], RPC_APPLY, {"p_rows": rows, "p_confirm": args.confirm})
        except Exception as exc:
            print(f"점검 결과 반영에 실패했습니다: {exc}", file=sys.stderr)
            return 1
        report["apply_result"] = applied
        if not (applied or {}).get("ok"):
            print(f"점검 결과 반영 실패: {applied}", file=sys.stderr)
            return 1
        acts = count_actions(applied)
        trans = acts.get("marked_sold", 0) + acts.get("hidden_deleted", 0)
        print(f"DB 반영: 처리 {int((applied or {}).get('processed') or 0)}건 · 전환 {trans}건 "
              f"(거래완료 {acts.get('marked_sold', 0)} · 숨김 {acts.get('hidden_deleted', 0)})"
              f" · 신호대기 {acts.get('signal_pending', 0)} · 확인불가 기록 {acts.get('unknown_recorded', 0)}", flush=True)

    if args.report:
        _write_report(args.report, report)
        print(f"리포트 저장: {args.report}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("중단됨", file=sys.stderr)
        sys.exit(130)
