#!/usr/bin/env python3
"""UI 회귀 방지 정적 가드 — 3D·UI 에서 실제로 터졌던 오류를 코드 수준에서 미리 잡는 읽기 전용 검사.

배경
----
2026-12-30 하루 동안 3D 시뮬레이터·공홈에서 반복 재발한 오류들을 배포 전에
정적으로 한 번에 걸러내는 시스템 가드다. 파일을 고치지 않는다(read-only).
기존 가드(`check-copy-guard.py` 공개 문구 · `check-pr-integrity.py` JS 구문/HTML 골격 ·
`check-assets-integrity.py` 자산)와 역할이 겹치지 않게 **UI 표기·토스트·구정본·모바일 그리드**만 맡는다.

검사 규칙 (9개)
---------------
[조명·색온도]
  1. lighting-kelvin-mood     색온도 무드 라벨(`아늑한 밤`/`환한 낮`)이 `COB 4000K 고정` 표기와 충돌,
                              또는 4000K↔6500K 설명이 뒤바뀐 문구
  2. lighting-bulb-count      `조명 2구 모두 켬 — 중앙등 + COB 2구` 같은 구수 불일치
                              (`조명 N구 모두` ↔ 실제 기구 수 중앙등 1구 + COB 2구 = 3구)
[토스트]
  3. toast-duplicate          카드에 이미 설명이 있는 옵션 상태(조명 장면·스타일·배경)를
                              showToast() 로 다시 안내하는 중복 토스트
  4. toast-overlap            모바일 토스트를 스테이지 상단(`r.top + N`)에 띄워 천장 조명·
                              전체화면(#fsToggle) 버튼을 가리는 자리 계산(도크·fsToggle 안전띠 없음)
[구정본 문구·수식]
  5. legacy-deposit           폐지된 계약금 정액(`DEPOSIT_BY_MODEL` · `계약금 150/200/250만`)
  6. legacy-inner-height      구 내경 높이 고정값(`2,280`/`2,300`/`2,350` — 정본은 외고−217 약 표기)
  7. legacy-slat              폐기 용어 `슬랫`(→ 라인타공, 병기 설명은 허용)
  8. legacy-name              고객 노출 페이지의 예시명 `김민수`(입력창 placeholder 예시는 허용)
[모바일]
  9. mobile-gallery-grid      index 시공사례 세로 그리드 회귀 (index-beta.html 은 2026-12-30 archive 스텁화로 제외)
                              (≤768px·769~1023px 2열 규칙 · 시공사례 Swiper/스와이프 잔존 0 · 더 보기 10↔9곳)

사용
----
    python3 scripts/check-ui-regression-guard.py                # 리포트 모드(기본 warn-only · 검출 있어도 exit 0)
    python3 scripts/check-ui-regression-guard.py --strict       # CI 게이트용 · 검출 1건 이상이면 exit 1
    python3 scripts/check-ui-regression-guard.py --warn-only    # 기본값과 같음(명시용)
    python3 scripts/check-ui-regression-guard.py --only lighting --only toast
    python3 scripts/check-ui-regression-guard.py --only legacy-slat
    python3 scripts/check-ui-regression-guard.py --json
    python3 scripts/check-ui-regression-guard.py --list-rules
    python3 scripts/check-ui-regression-guard.py --root /path/to/repo

종료 코드: 0 = 통과(또는 warn-only 검출), 1 = --strict 에서 검출 1건 이상, 2 = 사용법/입출력 오류

CI 연동 메모(후속): 지금 origin/main 에는 Slot 1 이 수정 중인 `4000K/6500K` 충돌 1건이
실제로 남아 있을 수 있으므로 기본은 warn-only 로 둔다. 그 수정이 머지된 뒤
`.github/workflows/pr-check.yml` 에 `python3 scripts/check-ui-regression-guard.py --strict`
스텝을 붙이면 재발을 자동 차단한다.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── 규칙 목록 ────────────────────────────────────────────────────────────
RULE_INFO: dict[str, tuple[str, str]] = {
    # id: (family, 한 줄 설명)
    "lighting-kelvin-mood": ("lighting", "색온도 무드 라벨(밤/낮) ↔ COB 4000K 고정 표기 충돌"),
    "lighting-bulb-count": ("lighting", "조명 구수 불일치 (N구 모두 ↔ 중앙등 1구 + COB 2구)"),
    "toast-duplicate": ("toast", "카드에 이미 보이는 옵션 상태를 showToast 로 재안내"),
    "toast-overlap": ("toast", "토스트를 스테이지 상단(r.top + N)에 띄워 전체화면 버튼·천장 조명 가림"),
    "legacy-deposit": ("legacy", "폐지된 계약금 정액(150/200/250만 · DEPOSIT_BY_MODEL) 잔존"),
    "legacy-inner-height": ("legacy", "구 내경 높이 고정값(2,280/2,300/2,350) 잔존"),
    "legacy-slat": ("legacy", "폐기 용어 '슬랫' 잔존 (→ 라인타공)"),
    "legacy-name": ("legacy", "고객 노출 페이지 예시명 '김민수' 잔존"),
    "mobile-gallery-grid": ("mobile", "index 시공사례 세로 그리드 회귀 (모바일·태블릿 2열 · Swiper 폐지)"),
}
RULE_IDS = tuple(RULE_INFO.keys())
FAMILIES = {
    "lighting": ("lighting-kelvin-mood", "lighting-bulb-count"),
    "toast": ("toast-duplicate", "toast-overlap"),
    "legacy": ("legacy-deposit", "legacy-inner-height", "legacy-slat", "legacy-name"),
    "mobile": ("mobile-gallery-grid",),
}


@dataclass
class Finding:
    rule: str
    path: str
    line: int | None
    message: str
    evidence: str = ""
    lines: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "rule": self.rule,
            "path": self.path,
            "line": self.line,
            "lines": self.lines or ([self.line] if self.line else []),
            "message": self.message,
            "evidence": self.evidence,
        }


# ── 파일 수집 ────────────────────────────────────────────────────────────
def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def _lines(text: str) -> list[str]:
    return text.splitlines()


def public_html_files(root: str) -> list[tuple[str, str]]:
    """고객 노출 루트 *.html — 관리자(admin·*-admin)는 제외(copy-guard 와 같은 경계)."""
    out: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(root, "*.html"))):
        name = os.path.basename(path)
        if name == "admin.html" or name.endswith("-admin.html"):
            continue
        out.append((name, path))
    return out


def llms_files(root: str) -> list[tuple[str, str]]:
    return [(os.path.basename(p), p) for p in sorted(glob.glob(os.path.join(root, "llms*.txt")))]


def asset_js_files(root: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(root, "assets", "*.js"))):
        name = os.path.basename(path)
        if name.endswith(".min.js") or name.startswith("three."):
            continue
        out.append((f"assets/{name}", path))
    return out


def lighting_sources(root: str) -> list[tuple[str, str]]:
    """조명·색온도·토스트 검사 대상 — 3D 시뮬레이터·옵션/케어/견적의 조명 문구가 있는 파일."""
    explicit = [
        "configurator.html",
        "configurator-beta.html",
        "options.html",
        "care-beta.html",
        "care-doc.html",
        "quote.html",
        "quote-beta.html",
        "assets/care-allin.js",
        "assets/option-select.js",
    ]
    names: list[str] = []
    for rel in explicit:
        if os.path.isfile(os.path.join(root, rel)):
            names.append(rel)
    for pattern in ("assets/configurator*.js", "assets/configurator*.css"):
        for path in sorted(glob.glob(os.path.join(root, pattern))):
            rel = f"assets/{os.path.basename(path)}"
            if os.path.basename(path).endswith(".min.js"):
                continue
            if rel not in names:
                names.append(rel)
    return [(rel, os.path.join(root, rel)) for rel in names]


def toast_sources(root: str) -> list[tuple[str, str]]:
    """showToast 자리 계산·호출이 있는 3D 스크립트."""
    out: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(root, "assets", "configurator*.js"))):
        name = os.path.basename(path)
        if name.endswith(".min.js"):
            continue
        out.append((f"assets/{name}", path))
    for name in ("configurator.html", "configurator-beta.html"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            out.append((name, path))
    return out


def legacy_sources(root: str) -> list[tuple[str, str]]:
    """구정본 문구·수식 검사 대상 — 고객 노출 HTML + llms + 공개 자산 JS."""
    out: list[tuple[str, str]] = []
    out.extend(public_html_files(root))
    out.extend(llms_files(root))
    out.extend(asset_js_files(root))
    return out


# ── JS 블록 도우미 ───────────────────────────────────────────────────────
def brace_block(text: str, open_idx: int) -> tuple[str, int]:
    """text[open_idx] == '{' 부터 짝이 맞는 '}' 까지(포함)를 돌려준다.

    문자열(' " `)·줄주석(//)·블록주석(/* */) 안의 괄호는 세지 않는다.
    템플릿 리터럴 안의 ${ … } 는 중괄호로 세어도 짝이 맞으므로 그대로 둔다.
    """
    if open_idx < 0 or open_idx >= len(text) or text[open_idx] != "{":
        return "", open_idx
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "'\"`":
            quote = c
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx : i + 1], i
        i += 1
    return text[open_idx:], n - 1


FUNC_HEAD_RE = re.compile(
    r"(?:function\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{)"
    r"|(?:(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function\s*\([^)]*\)\s*\{)"
    r"|(?:(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>\s*\{)"
)


def iter_functions(text: str):
    """(name, start_offset, body_with_braces) 를 돌려준다 — 단순 function/const 화살표 함수만."""
    for m in FUNC_HEAD_RE.finditer(text):
        name = m.group(1) or m.group(2) or m.group(3) or ""
        open_idx = text.find("{", m.end() - 1)
        body, _ = brace_block(text, open_idx)
        yield name, m.start(), body


def offset_line(text: str, offset: int) -> int:
    return text.count("\n", 0, max(0, offset)) + 1


def snippet(line: str, limit: int = 180) -> str:
    s = re.sub(r"\s+", " ", line.strip())
    return s if len(s) <= limit else s[: limit - 1] + "…"


# ── 규칙 1: 조명·색온도 표기 불일치 ────────────────────────────────────
MOOD_WORD_RE = re.compile(r"아늑한\s*밤|환한\s*낮")
FIXED_4000_RE = re.compile(
    r"(?:매립등|COB)[^\n]{0,30}4000\s*K[^\n]{0,18}(?:고정|로\s*시공)"
    r"|4000\s*K[^\n]{0,12}(?:고정|로\s*시공)"
)
KELVIN_SWAP_RES = (
    # 6500K 를 따뜻/아늑/밤 쪽으로, 4000K 를 환한 낮/맑고 선명 쪽으로 설명하면 뒤바뀐 것
    re.compile(r"6500\s*K[^\n]{0,12}(?:아늑|따뜻|밤)"),
    re.compile(r"4000\s*K[^\n]{0,12}(?:환한|맑고|선명|낮)"),
)
# 한 줄에 4000K·6500K 가 나란히 있을 때는 '/' '·' '|' 등으로 끊어 각 Kelvin 짝만 본다
KELVIN_SEG_SPLIT_RE = re.compile(r"\s*[/·|;,，]\s*|\s+—\s+")
BULB_ALL_RE = re.compile(r"조명\s*(\d+)\s*구\s*(?:모두|전부)")
# 중앙등은 '중앙등' 만 써도 1구(구수 생략 가능) · COB/레일등/직부등은 'N구' 표기가 있을 때만 센다
BULB_TOKEN_RE = re.compile(
    r"중앙등\s*(?:(\d+)\s*구)?|(COB|레일등|직부등)\s*(?:매립등\s*)?(\d+)?\s*구"
)


def check_lighting(root: str, only: set[str]) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = lighting_sources(root)
    do_mood = "lighting-kelvin-mood" in only
    do_count = "lighting-bulb-count" in only
    for rel, path in files:
        text = _read(path)
        lines = _lines(text)

        if do_mood:
            mood_lines: list[int] = []
            fixed_lines: list[int] = []
            swap_hits: list[tuple[int, str]] = []
            for ln, line in enumerate(lines, 1):
                if MOOD_WORD_RE.search(line):
                    mood_lines.append(ln)
                if FIXED_4000_RE.search(line):
                    fixed_lines.append(ln)
                for seg in KELVIN_SEG_SPLIT_RE.split(line):
                    hit = False
                    for cre in KELVIN_SWAP_RES:
                        if cre.search(seg):
                            swap_hits.append((ln, cre.pattern))
                            hit = True
                            break
                    if hit:
                        break
            if mood_lines and fixed_lines:
                findings.append(Finding(
                    rule="lighting-kelvin-mood",
                    path=rel,
                    line=mood_lines[0],
                    lines=mood_lines,
                    message=(
                        f"색온도 무드 라벨 '아늑한 밤/환한 낮' {len(mood_lines)}곳이 "
                        f"COB 4000K 고정 표기({fixed_lines[0]}행 등)과 충돌 — "
                        "주백색 4000K / 주광색 6500K 로만 표기"
                    ),
                    evidence=snippet(lines[mood_lines[0] - 1]),
                ))
            for ln, pat in swap_hits:
                findings.append(Finding(
                    rule="lighting-kelvin-mood",
                    path=rel,
                    line=ln,
                    message="Kelvin 수치와 설명이 뒤바뀜 (6500K=맑은 주광색 · 4000K=주백색)",
                    evidence=snippet(lines[ln - 1]),
                ))

        if do_count:
            for ln, line in enumerate(lines, 1):
                m = BULB_ALL_RE.search(line)
                if not m:
                    continue
                stated = int(m.group(1))
                total = 0
                tokens = []
                for tm in BULB_TOKEN_RE.finditer(line):
                    if tm.group(0).startswith("중앙등"):
                        cnt = int(tm.group(1)) if tm.group(1) else 1
                        tokens.append(f"중앙등 {cnt}구")
                    else:
                        cnt = int(tm.group(3)) if tm.group(3) else 1
                        tokens.append(f"{tm.group(2)} {cnt}구")
                    total += cnt
                if total and total != stated:
                    findings.append(Finding(
                        rule="lighting-bulb-count",
                        path=rel,
                        line=ln,
                        message=(
                            f"구수 불일치 — '조명 {stated}구 모두' 인데 실제 기구는 "
                            f"{' + '.join(tokens)} = {total}구"
                        ),
                        evidence=snippet(line),
                    ))
    return findings, len(files)


# ── 규칙 2: 토스트 ───────────────────────────────────────────────────────
def _extract_call(text: str, open_idx: int, limit: int = 600) -> str:
    """text[open_idx] == '(' 부터 짝이 맞는 ')' 안의 인자 문자열을 꺼낸다."""
    depth = 0
    i = open_idx
    n = len(text)
    end_limit = min(n, open_idx + limit)
    while i < end_limit:
        c = text[i]
        if c in "'\"`":
            quote = c
            i += 1
            while i < end_limit:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    break
                i += 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i]
        i += 1
    return text[open_idx + 1 : end_limit]


TOAST_CALL_RE = re.compile(r"(?<![\w$.])showToast\s*\(")
TOAST_RESTATE_RES = (
    re.compile(r"조명[^\n]{0,14}(?:모두\s*켬|스위치만\s*켬|무드만\s*켬)"),
    re.compile(r"(?:중앙등|COB)[^\n]{0,10}스위치만\s*켬"),
    re.compile(r"(?:스탠다드|투톤|시그니처)\s*적용"),
    re.compile(r"배경을[^\n]{0,40}바꿨습니다"),
    re.compile(r"조명\s*장면[^\n]{0,16}(?:적용|바꿨습니다)"),
)
TOAST_GUARD_RE = re.compile(r"선택할\s*수\s*없|미만|고정|해제했습니다|불가|LOW_CEIL_MSG|먼저\s*골라")


def check_toasts(root: str, only: set[str]) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = toast_sources(root)
    do_dup = "toast-duplicate" in only
    do_overlap = "toast-overlap" in only

    for rel, path in files:
        text = _read(path)
        lines = _lines(text)

        if do_dup:
            for m in TOAST_CALL_RE.finditer(text):
                open_idx = text.find("(", m.end() - 1)
                arg = _extract_call(text, open_idx)
                if not arg.strip():
                    continue
                if TOAST_GUARD_RE.search(arg):
                    continue
                for rx in TOAST_RESTATE_RES:
                    if rx.search(arg):
                        ln = offset_line(text, m.start())
                        findings.append(Finding(
                            rule="toast-duplicate",
                            path=rel,
                            line=ln,
                            message="카드에 이미 보이는 옵션 상태를 토스트로 재안내 — 중복·가림 토스트",
                            evidence=snippet(arg.strip(), 140),
                        ))
                        break

        if do_overlap:
            for name, start, body in iter_functions(text):
                if ".style.top" not in body and "placeToast" not in name and "positionToast" not in name:
                    continue
                if not re.search(r"\.style\.(?:top|bottom)\s*=", body):
                    continue
                if not re.search(r"\.top\b", body):
                    continue
                has_fs = "fsToggle" in body
                has_dock = ("stage-dock" in body) or ("dockTop" in body)
                if has_fs and has_dock:
                    continue
                # 상단(r.top + N) 기준으로 띄우는 자리 계산인지 확인
                anchor = re.search(r"\.top\s*\+\s*(\d+)", body)
                if not anchor:
                    continue
                num = int(anchor.group(1))
                if num > 40:
                    continue
                abs_off = start + body.find(anchor.group(0))
                ln = offset_line(text, abs_off)
                missing = []
                if not has_fs:
                    missing.append("#fsToggle 안전띠")
                if not has_dock:
                    missing.append(".stage-dock 기준")
                findings.append(Finding(
                    rule="toast-overlap",
                    path=rel,
                    line=ln,
                    message=(
                        f"토스트 상단 기준(.top + {num})에 {'·'.join(missing)} 없음 — "
                        "천장 조명·전체화면 버튼 가림 위험"
                    ),
                    evidence=snippet(body[anchor.start() : anchor.start() + 120], 140),
                ))
    return findings, len(files)


# ── 규칙 3: 구정본 문구·수식 ─────────────────────────────────────────────
DEPOSIT_IDENT_RE = re.compile(r"DEPOSIT_BY_MODEL")
DEPOSIT_TRIPLE_RE = re.compile(r"(?<![\d,.])150\s*/\s*200\s*/\s*250\s*만")
DEPOSIT_AMT_RE = re.compile(
    r"(?:정액|규격별|모델별)[^\n]{0,24}(?<![\d,.])(?:150|200|250)\s*만"
    r"|(?<![\d,.])(?:150|200|250)\s*만\s*원?[^\n]{0,14}(?:정액|고정)"
)
DEPOSIT_ALLOW_RE = re.compile(r"폐지|삭제|금지|구정본|구\s*기준|없앰|정액\s*아님|legacy|deprecated", re.I)

INNER_WORD_RE = re.compile(r"내경|내고")
LEGACY_H_RE = re.compile(r"(?<![\d,.])2,?280(?![\d,.])|(?<![\d,.])2,?300(?![\d,.])|(?<![\d,.])2,?350(?![\d,.])")
LEGACY_H_ALLOW_RE = re.compile(r"폐지|삭제|금지|구정본|구\s*기준|예전|legacy|알판", re.I)

SLAT_RE = re.compile(r"슬랫|슬랏")
SLAT_ALLOWS = (
    re.compile(r"라인타공\s*[\(（]?\s*슬랫"),
    re.compile(r"슬랫\s*[\)）]?\s*(?:[\(（=→:]|은|이란|즉)\s*라인타공"),
)
NAME_RE = re.compile(r"김민수")
PLACEHOLDER_ATTR_RE = re.compile(r"""placeholder\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)


def _inner_height_hit(line: str) -> bool:
    for m in INNER_WORD_RE.finditer(line):
        before = line[max(0, m.start() - 30) : m.start()]
        after = line[m.end() : m.end() + 40]
        if LEGACY_H_RE.search(before) or LEGACY_H_RE.search(after):
            return True
    return False


def check_legacy(root: str, only: set[str]) -> tuple[list[Finding], int, dict]:
    findings: list[Finding] = []
    files = legacy_sources(root)
    stats = {"placeholder_names_allowed": 0}
    do_dep = "legacy-deposit" in only
    do_h = "legacy-inner-height" in only
    do_slat = "legacy-slat" in only
    do_name = "legacy-name" in only

    for rel, path in files:
        text = _read(path)
        lines = _lines(text)

        if do_dep:
            for ln, line in enumerate(lines, 1):
                if DEPOSIT_ALLOW_RE.search(line):
                    continue
                m = DEPOSIT_IDENT_RE.search(line) or DEPOSIT_TRIPLE_RE.search(line) or DEPOSIT_AMT_RE.search(line)
                if m:
                    findings.append(Finding(
                        rule="legacy-deposit",
                        path=rel,
                        line=ln,
                        message="폐지된 계약금 정액 잔존 — 정본은 '기본 트림 50%' (BEO_PAY.depositOf)",
                        evidence=snippet(line),
                    ))

        if do_h:
            for ln, line in enumerate(lines, 1):
                if LEGACY_H_ALLOW_RE.search(line):
                    continue
                if _inner_height_hit(line):
                    findings.append(Finding(
                        rule="legacy-inner-height",
                        path=rel,
                        line=ln,
                        message="구 내경 높이 고정값(2,280/2,300/2,350) 잔존 — 정본은 외고−217 · '약 …mm' 표기",
                        evidence=snippet(line),
                    ))

        if do_slat:
            for ln, line in enumerate(lines, 1):
                for m in SLAT_RE.finditer(line):
                    if any(a.search(line) for a in SLAT_ALLOWS):
                        continue
                    findings.append(Finding(
                        rule="legacy-slat",
                        path=rel,
                        line=ln,
                        message="폐기 용어 '슬랫' — '라인타공'으로 통일",
                        evidence=snippet(line),
                    ))
                    break

        if do_name:
            ph_spans: list[tuple[int, int]] = []
            for pm in PLACEHOLDER_ATTR_RE.finditer(text):
                ph_spans.append((pm.start(), pm.end()))
            for m in NAME_RE.finditer(text):
                pos = m.start()
                if any(a <= pos < b for a, b in ph_spans):
                    stats["placeholder_names_allowed"] += 1
                    continue
                ln = offset_line(text, pos)
                findings.append(Finding(
                    rule="legacy-name",
                    path=rel,
                    line=ln,
                    message="고객 노출 페이지 예시명 '김민수' — 실제 고객에게 보이는 자리에 남음",
                    evidence=snippet(lines[ln - 1]),
                ))
    return findings, len(files), stats


# ── 규칙 4: 시공사례 세로 그리드 (모바일·태블릿 공통) ───────────────────
# 2026-12-30 시스템 다이어트 1-E — index-beta.html 은 archive/legacy-20261230 스텁(→ index.html 리다이렉트)화되어
# 시공사례 그리드 검사 대상은 index.html 한 곳만 남긴다.
# 2027-01-02 — 769~1023px(태블릿) 가로 스와이프(Swiper) 폐지: 시공사례는 모든 폭에서 세로 그리드다.
GALLERY_FILES = ("index.html",)
# 2026-12-31 — index.html 인라인 JS 가 defer 외부 파일(assets/index-ui.js)로 분리되어, JS 쪽 검사
# (gMQ · casesPageSize)는 index.html + 이 파일을 합쳐서 본다.
GALLERY_JS_FILES = ("assets/index-ui.js",)
MEDIA_MAX_RE = re.compile(r"@media\s*\(\s*max-width\s*:\s*(\d+)px\s*\)\s*\{", re.I)
GALLERY_2COL_RE = re.compile(
    r"\.gallery\s*\{[^}]*grid-template-columns\s*:\s*repeat\(\s*2\b", re.I | re.S
)
GMQ_STATE_MQ_RE = re.compile(
    r"gMQ\s*=\s*window\.matchMedia\(\s*['\"]\(\s*max-width\s*:\s*1023px\s*\)['\"]\s*\)"
)
GALLERY_SWIPE_RE = re.compile(
    r"\.gallery\s*\{[^}]*(?:display\s*:\s*flex|overflow-x\s*:\s*(?:auto|scroll)|scroll-snap-type)",
    re.I | re.S,
)
GALLERY_SWIPER_HTML_RE = re.compile(r"gallery-swiper|gallerySwiper|gallery-swipe-hint|gallery-pag", re.I)
GALLERY_SWIPER_JS_RE = re.compile(r"gallerySwiper\s*=\s*new\s+window\.Swiper\b|initGallerySwiper\s*\(")


def _media_blocks(text: str, px: int) -> list[str]:
    blocks: list[str] = []
    for m in MEDIA_MAX_RE.finditer(text):
        if int(m.group(1)) != px:
            continue
        open_idx = text.find("{", m.start())
        body, _ = brace_block(text, open_idx)
        blocks.append(body)
    return blocks


def check_mobile_gallery(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    checked = 0
    for name in GALLERY_FILES:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            findings.append(Finding(
                rule="mobile-gallery-grid", path=name, line=None,
                message="파일이 없습니다",
            ))
            continue
        checked += 1
        text = _read(path)
        lines = _lines(text)
        # JS 검사용 텍스트 = index.html + 분리된 외부 JS(없으면 index.html 만)
        js_parts = [text]
        for extra in GALLERY_JS_FILES:
            ep = os.path.join(root, extra)
            if os.path.isfile(ep):
                js_parts.append(_read(ep))
        js_text = "\n".join(js_parts)
        js_lines = _lines(js_text)
        blocks_768 = _media_blocks(text, 768)
        blocks_1023 = _media_blocks(text, 1023)
        block_768_text = "\n".join(blocks_768)
        block_1023_text = "\n".join(blocks_1023)

        def add(ln: int | None, message: str, evidence: str = "") -> None:
            findings.append(Finding(
                rule="mobile-gallery-grid", path=name, line=ln,
                message=message, evidence=evidence,
            ))

        if not blocks_768:
            add(None, "≤768px 미디어 쿼리(@media (max-width:768px)) 없음 — 모바일 2열 그리드 회귀")
        else:
            m_ln = offset_line(text, MEDIA_MAX_RE.search(text).start()) if MEDIA_MAX_RE.search(text) else None
            if not GALLERY_2COL_RE.search(block_768_text):
                add(m_ln, "≤768px .gallery 세로 2열 그리드(repeat(2,…)) 규칙 없음 — 가로 스와이프 회귀")
            if GALLERY_SWIPE_RE.search(block_768_text):
                add(m_ln, "≤768px .gallery 에 가로 스와이프(display:flex/overflow-x/scroll-snap) 규칙 재도입")

        # 2027-01-02 · 769~1023px(태블릿)도 세로 2열 그리드 — 가로 한 줄(Swiper) 회귀 차단
        if not GALLERY_2COL_RE.search(block_1023_text):
            add(None, "≤1023px(태블릿) .gallery 세로 2열 그리드(repeat(2,…)) 규칙 없음 — 가로 한 줄 회귀")
        if GALLERY_SWIPE_RE.search(block_1023_text):
            add(None, "≤1023px .gallery 에 가로 스와이프(display:flex/overflow-x/scroll-snap) 규칙 재도입")

        m_h = GALLERY_SWIPER_HTML_RE.search(text)
        if m_h:
            add(offset_line(text, m_h.start()), "index.html 에 시공사례 Swiper 잔존(gallery-swiper/gallerySwiper/힌트/페이지네이션) — 모든 폭 세로 그리드 원칙 위배",
                snippet(lines[offset_line(text, m_h.start()) - 1]))
        m_j = GALLERY_SWIPER_JS_RE.search(js_text)
        if m_j:
            ln = offset_line(js_text, m_j.start())
            add(ln, "시공사례(gallerySwiper)를 다시 Swiper 로 초기화함 — 태블릿 가로 한 줄 회귀",
                snippet(js_lines[ln - 1]))

        if not GMQ_STATE_MQ_RE.search(js_text):
            add(None, "gMQ = matchMedia('(max-width:1023px)') 선언 없음")

        page_line = None
        page_ok = False
        for ln, line in enumerate(js_lines, 1):
            if re.search(r"function\s+casesPageSize\s*\(\s*\)", line):
                page_line = ln
                has10 = re.search(r"\b10\b", line) is not None
                has9 = re.search(r"\b9\b", line) is not None
                page_ok = ("gMQ" in line) and has10 and has9
                break
        if page_line is None:
            add(None, "function casesPageSize() 없음 — 2열 10곳/3열 9곳 더 보기 단위 확인 불가")
        elif not page_ok:
            add(page_line, "casesPageSize 가 gMQ(≤1023px) 기준 10곳(3열 데스크톱 9곳)을 반환하지 않음",
                snippet(js_lines[page_line - 1]))
    return findings, checked


# ── 실행 ─────────────────────────────────────────────────────────────────
def resolve_only(values: list[str] | None) -> tuple[set[str], str | None]:
    if not values:
        return set(RULE_IDS), None
    chosen: set[str] = set()
    for v in values:
        v = v.strip()
        if v in FAMILIES:
            chosen.update(FAMILIES[v])
        elif v in RULE_INFO:
            chosen.add(v)
        else:
            return set(), f"알 수 없는 규칙/계열: {v} (가능: {', '.join(list(FAMILIES) + list(RULE_IDS))})"
    return chosen, None


def run_all(root: str, only: set[str]) -> tuple[list[Finding], dict]:
    findings: list[Finding] = []
    stats: dict = {"files": {}}

    if only & set(FAMILIES["lighting"]):
        got, n = check_lighting(root, only)
        findings += got
        stats["files"]["lighting"] = n
    if only & set(FAMILIES["toast"]):
        got, n = check_toasts(root, only)
        findings += got
        stats["files"]["toast"] = n
    if only & set(FAMILIES["legacy"]):
        got, n, lstats = check_legacy(root, only)
        findings += got
        stats["files"]["legacy"] = n
        stats["placeholder_names_allowed"] = lstats["placeholder_names_allowed"]
    if only & set(FAMILIES["mobile"]):
        got, n = check_mobile_gallery(root)
        findings += got
        stats["files"]["mobile_index"] = n

    order = {rid: i for i, rid in enumerate(RULE_IDS)}
    findings.sort(key=lambda f: (order.get(f.rule, 99), f.path, f.line or 0))
    return findings, stats


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="UI 회귀 방지 정적 가드 — 3D·UI 재발 패턴 read-only 검사",
    )
    ap.add_argument("--root", default=ROOT, help="저장소 루트 (기본: 이 스크립트의 부모)")
    ap.add_argument("--strict", action="store_true", help="검출 1건 이상이면 exit 1 (CI 게이트)")
    ap.add_argument("--warn-only", action="store_true", help="검출이 있어도 exit 0 (기본값)")
    ap.add_argument("--only", action="append", metavar="RULE",
                    help="규칙 id 또는 계열(lighting·toast·legacy·mobile)만 검사 (반복 가능)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="JSON 출력")
    ap.add_argument("--list-rules", action="store_true", help="규칙 목록만 출력")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_rules:
        for rid in RULE_IDS:
            fam, desc = RULE_INFO[rid]
            print(f"{rid:24s} [{fam}] {desc}")
        return 0

    if args.strict and args.warn_only:
        print("❌ --strict 와 --warn-only 는 함께 쓸 수 없습니다", file=sys.stderr)
        return 2

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"❌ --root 디렉터리가 없습니다: {root}", file=sys.stderr)
        return 2

    only, err = resolve_only(args.only)
    if err:
        print(f"❌ {err}", file=sys.stderr)
        return 2

    findings, stats = run_all(root, only)
    strict = bool(args.strict)
    ok = not findings

    if args.as_json:
        print(json.dumps({
            "ok": ok,
            "mode": "strict" if strict else "warn-only",
            "root": root,
            "rules": [
                {"id": rid, "family": RULE_INFO[rid][0], "desc": RULE_INFO[rid][1]}
                for rid in RULE_IDS if rid in only
            ],
            "files": stats,
            "findings_count": len(findings),
            "findings": [f.to_dict() for f in findings],
        }, ensure_ascii=False))
        return 0 if (ok or not strict) else 1

    print("🛡️ UI 회귀 방지 정적 가드 — 3D·UI 재발 패턴 read-only 검사")
    print("────────────────────────────────────────────────────────────")
    print(f"대상: {root}")
    label = {"lighting": "조명·색온도·자산", "toast": "토스트 자리·문구",
             "legacy": "구정본·공개 HTML/llms/자산 JS", "mobile": "모바일 시공사례"}
    file_bits = [f"{label.get(k, k)} {v}파일" for k, v in stats.get("files", {}).items()]
    if file_bits:
        print("검사 파일: " + " · ".join(file_bits)
              + (f" · placeholder 예시명 허용 {stats.get('placeholder_names_allowed', 0)}곳"
                 if "placeholder_names_allowed" in stats else ""))
    print("────────────────────────────────────────────────────────────")

    by_rule: dict[str, list[Finding]] = {}
    for f in findings:
        by_rule.setdefault(f.rule, []).append(f)

    for rid in RULE_IDS:
        if rid not in only:
            continue
        fam, desc = RULE_INFO[rid]
        got = by_rule.get(rid, [])
        if got:
            print(f"⚠️  {rid} [{fam}] — {len(got)}건 · {desc}")
            for f in got:
                loc = f"{f.path}:{f.line}" if f.line else f.path
                extra = ""
                if len(f.lines) > 1:
                    extra = " (해당 행: " + ", ".join(str(x) for x in f.lines) + ")"
                print(f"     - {loc} — {f.message}{extra}")
                if f.evidence:
                    print(f"       근거: {f.evidence}")
        else:
            print(f"✅ {rid} [{fam}] — 0건 · {desc}")

    print("────────────────────────────────────────────────────────────")
    if ok:
        print("RESULT: PASS — 검출 0건")
    elif strict:
        print(f"RESULT: FAIL — {len(findings)}건 (--strict → exit 1)")
    else:
        print(f"RESULT: WARN — {len(findings)}건 (warn-only · 기존 CI 무회귀 · --strict 시 exit 1)")
    return 0 if (ok or not strict) else 1


if __name__ == "__main__":
    sys.exit(main())
