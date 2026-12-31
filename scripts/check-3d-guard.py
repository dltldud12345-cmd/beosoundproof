#!/usr/bin/env python3
"""3D·UI 재발 방지 CI 가드 — 2026-12-30 하루에 실제로 터진 6개 결함 계열을 배포 전에 정적으로 잡는 읽기 전용 검사.

배경
----
2026-12-30 대표 지시: "9.5, 10점으로 가기 위한 오늘과 같은 오류 전수조사 점검. 시스템적으로 더 향상될 걸 가자."
이 스크립트는 파일을 고치지 않는다(read-only). 표준 라이브러리만 쓴다.

기존 가드와의 관계
------------------
- `check-ui-regression-guard.py` (PR #475) : 조명 구수·토스트·구정본 문구·모바일 그리드 **구조** 검사
- `check-3d-guard.py` (이 스크립트)       : **3D 카메라(내부 축소 트랩) · 계약금 정액 상수 · 경쟁사 블랙리스트 이미지 ID ·
  공개 토큰/전화번호 · Kelvin/무드 옵션 라벨 충돌 · 모바일 갤러리 `sizes`/`warmGalleryImages`** 검사
  (겹치는 항목은 의도적으로 제3의 관점까지 본다 — 하나가 놓쳐도 다른 하나가 잡는다.)

검사 규칙 (6개)
---------------
[3D·문구]
  1. kelvin-mood-conflict     색온도 토글(LEDTEMP 4000K·6500K / 무드 라벨)이 있는데 조명 옵션 라벨에
                              `COB 매립등 4000K` 처럼 Kelvin 고정 표기가 있어 6500K 선택 시 표기가 충돌
                              또는 4000K↔6500K 설명이 뒤바뀜
[3D·카메라]
  2. interior-zoom-trap       `내부`(interior) 시점 핀치/휠 축소가 화각(FOV)만 넓히고 카메라 거리는 rHome 이하로
                              묶여 벽 앞에서 정지(한곳 뱅뱅) · clampR 내부 상한이 벽 한계(maxInsideR) 그대로 ·
                              OrbitControls `enableZoom=false` · `maxDistance < 2.5` · `minDistance === maxDistance`
[결제]
  3. fixed-deposit-regression 폐지된 계약금 정액(`DEPOSIT_BY_MODEL`, 모델별 1,500,000/2,000,000/2,500,000) 상수 잔존
                              (정본은 `BEO_PAY.depositOf(base)` = 기본 트림 50%)
[모바일]
  4. mobile-gallery-sizes     index 시공사례 ≤640px 2열 그리드인데 sizes 가 `(max-width:1023px) 82vw` (index-beta.html 은 2026-12-30 archive 스텁화로 제외)
                              로 되돌아가 1000w 과대 로딩, 또는 warmGalleryImages 가 gGridMQ(≤768)에서 조기 반환 없음
[자산·보안]
  5. blacklist-image-id       대표님이 직접 판별한 경쟁사(타사) 블랙리스트 이미지 ID
                              (IMG_9728·IMG_9604·IMG_9802·IMG_9686·IMG_9684·IMG_9415)가
                              HTML/JS/manifest 어디에도 참조되지 않아야 함
  6. pii-secret-leak          공개 HTML/JS 에 care 토큰 원문 hex 리터럴(?token=… / careToken="…") 또는
                              마스킹 안 된 개인 휴대폰 번호 (사업자 공개번호 010-3001-5906 · 예시/플레이스홀더 제외).
                              저장소에 남은 공개 산출물 폴더(deliverables/·shots/·qa/·audit-tmp/)와 그 안 텍스트도
                              같은 규칙으로 검사 — 2026-12-31 감사에서 deliverables/ 28파일(P0 7·P1 13)이
                              HTTP 200 으로 공개돼 있던 유출 경로를 가드로 막음

게이트 구분
-----------
- HARD(하드 블로커) : blacklist-image-id · fixed-deposit-regression · pii-secret-leak — 들어오면 즉시 머지 금지
- PENDING(수정 대기) : kelvin-mood-conflict · interior-zoom-trap (Slot 1 3D 4-bug 수정 PR 대기)
                       mobile-gallery-sizes (PR #478 대기)
  → 두 수정이 머지되면 자동으로 0건이 되고, 그 뒤 CI 를 `--strict-all` 로 올리면 6규칙 전부 차단 게이트가 된다.

사용
----
    python3 scripts/check-3d-guard.py                 # 리포트 모드(기본 · --report 와 같음 · exit 0)
    python3 scripts/check-3d-guard.py --report        # 대기 경고까지 명시적으로 표시 (CI 무회귀 · exit 0)
    python3 scripts/check-3d-guard.py --strict        # CI 게이트용 · HARD(하드 블로커) 1건 이상이면 exit 1
    python3 scripts/check-3d-guard.py --strict-all    # 수정 대기 경고까지 포함해 1건 이상이면 exit 1 (전체 머지 후)
    python3 scripts/check-3d-guard.py --only camera --only blacklist
    python3 scripts/check-3d-guard.py --json
    python3 scripts/check-3d-guard.py --list-rules
    python3 scripts/check-3d-guard.py --root /path/to/repo

종료 코드: 0 = 통과(또는 리포트/대기 경고), 1 = --strict(HARD 있음) 또는 --strict-all(검출 있음), 2 = 사용법/입출력 오류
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
# gate: "hard" = 즉시 머지 금지(CI --strict 차단) · "pending" = 수정 PR 머지 대기(경고만)
RULE_INFO: dict[str, dict[str, str]] = {
    "kelvin-mood-conflict": {
        "family": "copy",
        "gate": "pending",
        "pending": "Slot 1 · 3D 색온도 문구 통일 PR",
        "desc": "색온도 토글(LEDTEMP 4000K·6500K) ↔ 조명 옵션 라벨 'COB … 4000K' 고정 표기 충돌",
    },
    "interior-zoom-trap": {
        "family": "camera",
        "gate": "pending",
        "pending": "Slot 1 · 3D 내부 줌아웃 수정 PR",
        "desc": "내부(interior) 시점 축소가 화각만 넓히고 카메라 거리는 rHome 이하 고정 · OrbitControls 줌 잠금",
    },
    "fixed-deposit-regression": {
        "family": "deposit",
        "gate": "hard",
        "pending": "",
        "desc": "폐지된 계약금 정액 상수(DEPOSIT_BY_MODEL · 1,500,000/2,000,000/2,500,000) 잔존",
    },
    "mobile-gallery-sizes": {
        "family": "mobile",
        "gate": "pending",
        "pending": "PR #478 · index 모바일 2열 그리드 sizes/warm 수정",
        "desc": "index 시공사례 ≤640px 2열 그리드 sizes 82vw 회귀 · warmGalleryImages 조기 반환 없음",
    },
    "blacklist-image-id": {
        "family": "blacklist",
        "gate": "hard",
        "pending": "",
        "desc": "경쟁사(타사) 블랙리스트 이미지 ID(IMG_9728·9604·9802·9686·9684·9415) 참조",
    },
    "pii-secret-leak": {
        "family": "pii",
        "gate": "hard",
        "pending": "",
        "desc": "공개 HTML/JS·산출물 텍스트의 care 토큰 원문 hex 리터럴 · 마스킹 안 된 개인 휴대폰 번호 · 저장소에 남은 deliverables/ 등 산출물 폴더",
    },
}
RULE_IDS: tuple[str, ...] = tuple(RULE_INFO.keys())
FAMILIES: dict[str, tuple[str, ...]] = {
    "copy": ("kelvin-mood-conflict",),
    "camera": ("interior-zoom-trap",),
    "deposit": ("fixed-deposit-regression",),
    "mobile": ("mobile-gallery-sizes",),
    "blacklist": ("blacklist-image-id",),
    "pii": ("pii-secret-leak",),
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
        info = RULE_INFO[self.rule]
        return {
            "rule": self.rule,
            "family": info["family"],
            "gate": info["gate"],
            "pending": info["pending"],
            "path": self.path,
            "line": self.line,
            "lines": self.lines or ([self.line] if self.line else []),
            "message": self.message,
            "evidence": self.evidence,
        }


# ── 파일 도우미 ──────────────────────────────────────────────────────────
def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def _lines(text: str) -> list[str]:
    return text.splitlines()


def offset_line(text: str, offset: int) -> int:
    return text.count("\n", 0, max(0, offset)) + 1


def snippet(line: str, limit: int = 180) -> str:
    s = re.sub(r"\s+", " ", line.strip())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def mask_comments(text: str) -> str:
    """주석(HTML `<!-- -->` · JS `//` · `/* */`)을 같은 길이의 공백으로 바꿔 행 번호는 유지한다.

    문자열 리터럴(' " `) 안의 내용은 JS 주석으로 보지 않는다 (URL `https://` 보호).
    """
    chars = list(text)
    # 1) HTML 주석 (템플릿 리터럴 안의 <!-- ... --> 포함)
    for m in re.finditer(r"<!--.*?-->", text, re.S):
        for i in range(m.start(), m.end()):
            if chars[i] != "\n":
                chars[i] = " "
    masked = list(chars)
    n = len(masked)
    i = 0
    state: str | None = None
    quote = ""
    while i < n:
        c = masked[i]
        if state == "line":
            if c == "\n":
                state = None
            else:
                masked[i] = " "
            i += 1
            continue
        if state == "block":
            if c == "*" and i + 1 < n and masked[i + 1] == "/":
                masked[i] = " "
                masked[i + 1] = " "
                i += 2
                state = None
                continue
            if c != "\n":
                masked[i] = " "
            i += 1
            continue
        if state == "str":
            if c == "\\":
                i += 2
                continue
            if c == quote:
                state = None
            i += 1
            continue
        # normal state
        if c in "'\"`":
            state = "str"
            quote = c
            i += 1
            continue
        if c == "/" and i + 1 < n and masked[i + 1] == "/":
            masked[i] = " "
            masked[i + 1] = " "
            i += 2
            state = "line"
            continue
        if c == "/" and i + 1 < n and masked[i + 1] == "*":
            masked[i] = " "
            masked[i + 1] = " "
            i += 2
            state = "block"
            continue
        i += 1
    return "".join(masked)


def brace_block(text: str, open_idx: int) -> tuple[str, int]:
    """text[open_idx] == '{' 부터 짝이 맞는 '}' 까지(포함)를 돌려준다. 문자열·주석 안의 괄호는 세지 않는다."""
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
            q = c
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == q:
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
    """(name, start_offset, body_with_braces) — 단순 function / const 화살표 함수."""
    for m in FUNC_HEAD_RE.finditer(text):
        name = m.group(1) or m.group(2) or m.group(3) or ""
        open_idx = m.start() + text[m.start() : m.end()].rfind("{")
        body, _ = brace_block(text, open_idx)
        yield name, m.start(), body


def find_function(masked: str, name: str) -> tuple[int, str] | None:
    for fname, start, body in iter_functions(masked):
        if fname == name:
            return start, body
    return None


# ── 파일 수집 ────────────────────────────────────────────────────────────
def config_sources(root: str) -> list[tuple[str, str]]:
    """3D 시뮬레이터 생산 파일 — configurator.html·configurator-beta.html 이 실제 로드하는 스크립트."""
    out: list[tuple[str, str]] = []
    for rel in ("configurator.html", "configurator-beta.html", "assets/configurator-beta.js"):
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            out.append((rel, path))
    return out


def web_sources(root: str, include_assets_json: bool = False) -> list[tuple[str, str]]:
    """뿌리 *.html + assets JS(번들 three·min 제외). scripts/·docs/ 는 검사 대상에서 뺀다(가드 자기 문서 오탐 방지)."""
    out: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(root, "*.html"))):
        out.append((os.path.basename(path), path))
    for path in sorted(glob.glob(os.path.join(root, "assets", "**", "*.js"), recursive=True)):
        base = os.path.basename(path)
        if base.endswith(".min.js") or base.startswith("three."):
            continue
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        out.append((rel, path))
    for path in sorted(glob.glob(os.path.join(root, "manifest*.json"))):
        out.append((os.path.basename(path), path))
    if include_assets_json:
        for path in sorted(glob.glob(os.path.join(root, "assets", "**", "*.json"), recursive=True)):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            out.append((rel, path))
    return out


def public_sources(root: str) -> list[tuple[str, str]]:
    """고객이 직접 받는 공개 HTML + 공개 자산 JS — 관리자 페이지(admin.html·*-admin.html)는 제외."""
    out: list[tuple[str, str]] = []
    for path in sorted(glob.glob(os.path.join(root, "*.html"))):
        name = os.path.basename(path)
        if name == "admin.html" or name.endswith("-admin.html"):
            continue
        out.append((name, path))
    for path in sorted(glob.glob(os.path.join(root, "assets", "**", "*.js"), recursive=True)):
        base = os.path.basename(path)
        if base.endswith(".min.js") or base.startswith("three."):
            continue
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        out.append((rel, path))
    return out


# ── 규칙 1: Kelvin / Mood 옵션 라벨 충돌 ─────────────────────────────────
MOOD_WORDS_RE = re.compile(r"아늑한\s*밤|환한\s*낮")
LED_TEMP_BOTH_RE = re.compile(
    r"LEDTEMP\s*=\s*\[[^\]]*?['\"]4000['\"][^\]]*?['\"]6500['\"]", re.S
)
OPTION_LABEL_4000K_RE = re.compile(
    r"label\s*:\s*['\"`][^'\"`\n]*COB[^'\"`\n]*4000\s*K"
    r"|<button\b[^>]*>[^<]{0,60}COB[^<]{0,40}4000\s*K",
    re.I,
)
SWAP_RES = (
    re.compile(r"6500\s*K[^\n]{0,12}(?:아늑|따뜻|밤)"),
    re.compile(r"4000\s*K[^\n]{0,12}(?:환한|맑고|선명|낮)"),
)
KELVIN_SEG_SPLIT_RE = re.compile(r"\s*[/·|;,，]\s*|\s+—\s+")


def check_kelvin(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = config_sources(root)
    for rel, path in files:
        raw = _read(path)
        masked = mask_comments(raw) if rel.endswith(".js") else re.sub(
            r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw, flags=re.S
        )
        lines = _lines(masked)
        raw_lines = _lines(raw)

        has_mood = bool(
            MOOD_WORDS_RE.search(masked) or LED_TEMP_BOTH_RE.search(masked)
        )
        if not has_mood:
            continue

        hits: list[int] = []
        for ln, line in enumerate(lines, 1):
            if OPTION_LABEL_4000K_RE.search(line):
                hits.append(ln)
        if hits:
            findings.append(Finding(
                rule="kelvin-mood-conflict",
                path=rel,
                line=hits[0],
                lines=hits,
                message=(
                    "색온도 토글(LEDTEMP 4000K·6500K / 무드 라벨)이 있는데 조명 옵션 라벨에 "
                    f"'COB … 4000K' 고정 표기 {len(hits)}곳 — 6500K 선택 시 화면 문구가 서로 충돌"
                ),
                evidence=snippet(raw_lines[hits[0] - 1]),
            ))

        for ln, line in enumerate(lines, 1):
            hit = False
            for seg in KELVIN_SEG_SPLIT_RE.split(line):
                if any(rx.search(seg) for rx in SWAP_RES):
                    hit = True
                    break
            if hit:
                findings.append(Finding(
                    rule="kelvin-mood-conflict",
                    path=rel,
                    line=ln,
                    message="Kelvin 수치와 설명이 뒤바뀜 (6500K=맑은 주광색 · 4000K=주백색)",
                    evidence=snippet(raw_lines[ln - 1]),
                ))
    return findings, len(files)


# ── 규칙 2: 내부(interior) 줌아웃 트랩 · OrbitControls 경계 ──────────────
def _rhs_allows_growth(rhs: str, defs: dict[str, str], depth: int = 0) -> bool:
    """카메라 거리 대입 우변(rhs)이 rHome 상한을 넘어 물러날 수 있는 식인지 판정한다."""
    if depth > 2:
        return False
    rhs = rhs.strip()
    ident = re.fullmatch(r"([A-Za-z_$][\w$]*)", rhs)
    if ident and ident.group(1) in defs:
        return _rhs_allows_growth(defs[ident.group(1)], defs, depth + 1)
    # rHome 으로 Math.min 상한을 걸면 절대 rHome 밖으로 못 나간다
    if re.search(r"Math\.min\(\s*rHome\b", rhs):
        return False
    # 벽 한계/클램프 기반 상한은 물러날 수 있다
    if re.search(r"\b(?:clampR|maxInsideR|maxOrbitR|interiorMaxR)\s*\(", rhs):
        return True
    # 제스처 배율(k)을 곱하는 식 — rHome 상한이 없으면 성장
    if re.search(r"\*\s*k\b", rhs):
        return True
    # rHome 을 곱해서 고정(예: rHome * (1 - 0.22 * t))하는 식은 성장이 아니다
    if re.search(r"\brHome\b", rhs):
        return False
    # 덧셈으로 물러나는 식 (예: cam.r + step)
    if "+" in rhs:
        return True
    return False


def _zoomout_block_allows_retreat(branch: str) -> bool:
    defs: dict[str, str] = {}
    for m in re.finditer(
        r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*([^;\n]+)", branch
    ):
        defs[m.group(1)] = m.group(2)
    # 복합 대입 (+=) 은 그 자체로 물러나는 시도
    if re.search(r"\bcam(?:Target)?\.r\s*\+=\s*(?!-)", branch):
        return True
    # cam.r = camTarget.r = <rhs>  또는  cam.r = <rhs>
    for m in re.finditer(
        r"\bcam(?:Target)?\.r\s*=\s*(?:camTarget\.r\s*=\s*)?([^;\n]+)", branch
    ):
        if _rhs_allows_growth(m.group(1), defs):
            return True
    return False


ORBIT_DISABLED_RE = re.compile(r"enableZoom\s*[:=]\s*false")
MAX_DIST_RE = re.compile(r"\bmaxDistance\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)")
MIN_DIST_RE = re.compile(r"\bminDistance\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)")


def check_camera(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = config_sources(root)
    for rel, path in files:
        raw = _read(path)
        if rel.endswith(".js"):
            masked = mask_comments(raw)
        else:
            masked = re.sub(
                r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw, flags=re.S
            )
        raw_lines = _lines(raw)
        lines = _lines(masked)

        # (a) OrbitControls 계열 — enableZoom=false · maxDistance < 2.5 · min==max 잠금
        for ln, line in enumerate(lines, 1):
            if ORBIT_DISABLED_RE.search(line):
                findings.append(Finding(
                    rule="interior-zoom-trap", path=rel, line=ln,
                    message="OrbitControls enableZoom=false — 휠·핀치 줌아웃 잠김",
                    evidence=snippet(raw_lines[ln - 1]),
                ))

        max_vals: list[tuple[int, float]] = []
        min_vals: list[tuple[int, float]] = []
        for ln, line in enumerate(lines, 1):
            for m in MAX_DIST_RE.finditer(line):
                v = float(m.group(1))
                max_vals.append((ln, v))
                if v < 2.5:
                    findings.append(Finding(
                        rule="interior-zoom-trap", path=rel, line=ln,
                        message=f"OrbitControls maxDistance={m.group(1)} (< 2.5) — 내부 시점 축소 여유 없음",
                        evidence=snippet(raw_lines[ln - 1]),
                    ))
            for m in MIN_DIST_RE.finditer(line):
                min_vals.append((ln, float(m.group(1))))
        if max_vals and min_vals:
            for ln, mx in max_vals:
                for _, mn in min_vals:
                    if abs(mx - mn) < 1e-9 or mn > mx:
                        findings.append(Finding(
                            rule="interior-zoom-trap", path=rel, line=ln,
                            message="OrbitControls minDistance === maxDistance — 카메라 거리 잠금(한곳 뱅뱅)",
                            evidence=snippet(raw_lines[ln - 1]),
                        ))
                        break

        # (b) 이 저장소의 커스텀 카메라 (cam.r / applyZoomGesture / clampR)
        az = find_function(masked, "applyZoomGesture")
        if az:
            az_start, az_body = az
            az_ln = offset_line(masked, az_start)
            inside_branch = None
            inside_off = 0
            # `if (inside) {` 또는 `if (state.view === 'interior') {`
            for pat in (
                r"if\s*\(\s*inside\s*\)\s*\{",
                r"if\s*\(\s*state\.view\s*===\s*['\"]interior['\"]\s*\)\s*\{",
            ):
                m = re.search(pat, az_body)
                if m:
                    open_idx = az_body.find("{", m.start())
                    body, _ = brace_block(az_body, open_idx)
                    inside_branch = body
                    inside_off = open_idx
                    break
            if inside_branch:
                # 축소 분기: if (k > 1) { ... }
                mz = re.search(r"if\s*\(\s*k\s*>\s*1\s*\)\s*\{", inside_branch)
                if mz:
                    open_idx = inside_branch.find("{", mz.start())
                    zout, _ = brace_block(inside_branch, open_idx)
                    zline = offset_line(masked, az_start) + az_body.count("\n", 0, inside_off) + inside_branch.count("\n", 0, mz.start())
                    if not _zoomout_block_allows_retreat(zout):
                        findings.append(Finding(
                            rule="interior-zoom-trap",
                            path=rel,
                            line=zline,
                            message=(
                                "내부(interior) 핀치 축소(k>1)가 화각(FOV)만 넓히고 카메라 거리는 rHome 이하로 묶임 — "
                                "벽 앞에서 축소 정지(한곳 뱅뱅). 거리를 rHome 밖/벽 한계까지 물릴 수 있어야 함"
                            ),
                            evidence=snippet(raw_lines[zline - 1] if zline - 1 < len(raw_lines) else ""),
                        ))
            else:
                # 내부 전용 분기 자체가 없으면 범용 clampR 경로로 물러난다 — 아래 clampR 검사로 판정
                pass

        cr = find_function(masked, "clampR")
        if cr:
            cr_start, cr_body = cr
            m = re.search(r"if\s*\(\s*state\.view\s*===\s*['\"]interior['\"]\s*\)\s*\{", cr_body)
            if m:
                open_idx = cr_body.find("{", m.start())
                ib, _ = brace_block(cr_body, open_idx)
                iln = offset_line(masked, cr_start) + cr_body.count("\n", 0, m.start())
                mul = re.search(r"\blim\s*\*\s*([0-9]+(?:\.[0-9]+)?)", ib)
                no_margin = re.search(r"\bMath\.min\(\s*lim\s*,\s*r\s*\)", ib)
                if no_margin or (mul and float(mul.group(1)) <= 1.05):
                    findings.append(Finding(
                        rule="interior-zoom-trap",
                        path=rel,
                        line=iln,
                        message=(
                            "clampR 내부(interior) 상한이 벽 한계(maxInsideR) 그대로 — "
                            "벽 밖으로 물러날 여유(배율 > 1)가 없어 축소가 벽에 막힘"
                        ),
                        evidence=snippet(raw_lines[iln - 1] if iln - 1 < len(raw_lines) else ""),
                    ))
    return findings, len(files)


# ── 규칙 3: 폐지된 계약금 정액 상수 잔존 ────────────────────────────────
DEPOSIT_IDENT_RE = re.compile(r"\bDEPOSIT_BY_MODEL\b")
DEPOSIT_NUM = r"(?:1[_,]?500[_,]?000|2[_,]?000[_,]?000|2[_,]?500[_,]?000)"
DEPOSIT_ASSIGN_RE = re.compile(
    r"\b(?:deposit|DEPOSIT|Deposit|contractDeposit|depositByModel|계약금)\w*\s*[:=]\s*"
    r"(?:\{[^}]*?" + DEPOSIT_NUM + r"[^}]*?\}|" + DEPOSIT_NUM + r")\b"
)
DEPOSIT_TERNARY_RE = re.compile(
    r"계약금|deposit|\bdep\b",
    re.I,
)
DEPOSIT_MODEL_MAP_RE = re.compile(
    r"[\{,]\s*['\"]?(?:ss|ssp|s|m|l|slim|standard|signature|기본|스탠다드|시그니처)['\"]?\s*:\s*"
    + DEPOSIT_NUM + r"\b",
    re.I,
)


def check_deposit(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = web_sources(root)
    for rel, path in files:
        raw = _read(path)
        if rel.endswith(".json"):
            masked = raw
        elif rel.endswith(".js"):
            masked = mask_comments(raw)
        else:
            masked = re.sub(
                r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw, flags=re.S
            )
            # 한 줄 주석 // 은 문장 안 URL 보호를 위해 줄머리만 제거
            masked = re.sub(r"(?m)^\s*//.*$", lambda m: " " * len(m.group(0)), masked)
        raw_lines = _lines(raw)
        for ln, line in enumerate(_lines(masked), 1):
            hit = False
            if DEPOSIT_IDENT_RE.search(line):
                hit = True
            elif DEPOSIT_ASSIGN_RE.search(line):
                hit = True
            elif DEPOSIT_MODEL_MAP_RE.search(line):
                hit = True
            elif DEPOSIT_TERNARY_RE.search(line) and re.search(
                r"\?\s*" + DEPOSIT_NUM + r"\b", line
            ):
                hit = True
            if hit:
                findings.append(Finding(
                    rule="fixed-deposit-regression",
                    path=rel,
                    line=ln,
                    message=(
                        "폐지된 계약금 정액 상수 잔존 — 정본은 BEO_PAY.depositOf(base) = 기본 트림 50%"
                    ),
                    evidence=snippet(raw_lines[ln - 1]),
                ))
    return findings, len(files)


# ── 규칙 4: 모바일 시공사례 sizes · warmGalleryImages 회귀 ────────────────
# 2026-12-30 시스템 다이어트 1-E — index-beta.html 은 archive/legacy-20261230 스텁(→ index.html 리다이렉트)화되어
# 시공사례 갤러리 검사 대상은 index.html 한 곳만 남긴다.
GALLERY_FILES = ("index.html",)
# 2026-12-31 — index.html 인라인 JS 가 defer 외부 파일(assets/index-ui.js)로 분리되어
# warmGalleryImages() 함수는 index.html + 이 파일을 합친 텍스트에서 찾는다.
GALLERY_JS_FILES = ("assets/index-ui.js",)
IMG_TAG_RE = re.compile(r"<img\b[^>]*?>", re.I | re.S)
SIZES_ATTR_RE = re.compile(r"sizes\s*=\s*\"([^\"]*)\"", re.I)
MOBILE_OK_RE = re.compile(r"\(max-width\s*:\s*(?:640|768)px\)\s*(?:calc\()?50vw", re.I)
BAD_WIDE_RE = re.compile(r"82vw", re.I)


def check_mobile_gallery(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    checked = 0
    for name in GALLERY_FILES:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            findings.append(Finding(
                rule="mobile-gallery-sizes", path=name, line=None,
                message="파일이 없습니다",
            ))
            continue
        checked += 1
        raw = _read(path)
        raw_lines = _lines(raw)

        bad: list[tuple[int, str]] = []
        total_gallery = 0
        for m in IMG_TAG_RE.finditer(raw):
            tag = m.group(0)
            sm = SIZES_ATTR_RE.search(tag)
            if not sm:
                continue
            sizes = sm.group(1)
            # 시공사례 카드 이미지 판별: sizes 에 1023px/1300px 31vw·82vw 등 갤러리형 조건이 있음
            is_gallery = ("(max-width:1023px)" in sizes and "31vw" in sizes) or "82vw" in sizes
            if not is_gallery:
                continue
            total_gallery += 1
            if not MOBILE_OK_RE.search(sizes) and BAD_WIDE_RE.search(sizes):
                bad.append((offset_line(raw, m.start()), sizes))
        if bad:
            first_ln, first_sizes = bad[0]
            findings.append(Finding(
                rule="mobile-gallery-sizes",
                path=name,
                line=first_ln,
                lines=[x[0] for x in bad],
                message=(
                    f"시공사례 모바일 2열 그리드 {len(bad)}/{total_gallery}장의 sizes 가 "
                    f"'(max-width:1023px) 82vw' — ≤640px 카드(≈174px)에 1000w 과대 로딩 회귀 "
                    "(PR #478: '(max-width:640px) calc(50vw - 21px)' 필요)"
                ),
                evidence=snippet(f'sizes="{first_sizes}"'),
            ))

        js_raw = raw
        for extra in GALLERY_JS_FILES:
            ep = os.path.join(root, extra)
            if os.path.isfile(ep):
                js_raw += "\n" + _read(ep)
        js_lines = _lines(js_raw)
        masked = mask_comments(js_raw)
        wg = find_function(masked, "warmGalleryImages")
        if wg:
            wstart, wbody = wg
            wln = offset_line(masked, wstart)
            if not re.search(r"if\s*\(\s*gGridMQ\.matches\s*\)\s*return\b", wbody):
                findings.append(Finding(
                    rule="mobile-gallery-sizes",
                    path=name,
                    line=wln,
                    message=(
                        "warmGalleryImages() 가 ≤768px 2열 그리드(gGridMQ)에서 조기 반환 없음 — "
                        "갤러리 진입 즉시 전 카드 loading=eager + decode 선로딩 회귀"
                    ),
                    evidence=snippet(js_lines[wln - 1] if wln - 1 < len(js_lines) else ""),
                ))
    return findings, checked


# ── 규칙 5: 경쟁사 블랙리스트 이미지 ID ──────────────────────────────────
# 대표님 직접 판별(2026-12-05 #general #1079 · #marketing #1080) — 타사·경쟁사 부스 컷 ID.
BLACKLIST_IDS = ("IMG_9728", "IMG_9604", "IMG_9802", "IMG_9686", "IMG_9684", "IMG_9415")
BLACKLIST_RE = re.compile(
    r"(?i)img[_\-]?(?:9728|9604|9802|9686|9684|9415)(?!\d)"
)


def check_blacklist(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = web_sources(root, include_assets_json=True)
    for rel, path in files:
        raw = _read(path)
        if not BLACKLIST_RE.search(raw):
            continue
        for ln, line in enumerate(_lines(raw), 1):
            for m in BLACKLIST_RE.finditer(line):
                findings.append(Finding(
                    rule="blacklist-image-id",
                    path=rel,
                    line=ln,
                    message=(
                        f"경쟁사 블랙리스트 이미지 ID '{m.group(0)}' 참조 — 대표님 판별 제외 대상, "
                        "어떤 HTML/JS/manifest 에도 쓰면 안 됨"
                    ),
                    evidence=snippet(line),
                ))
    return findings, len(files)


# ── 규칙 6: 공개 PII · 토큰 원문 리터럴 ─────────────────────────────────
PUBLIC_BUSINESS_PHONE_DIGITS = {"01030015906"}  # 대표님이 공개한 사업자 상담번호
DUMMY_PHONE_DIGITS = {
    "01000000000",
    "01012345678",
}
PHONE_RE = re.compile(r"(?<![\d.])01[016789][-.\s]?(\d{3,4})[-.\s]?(\d{4})(?!\d)")
TOKEN_HEX_RE = re.compile(
    r"(?:[?&](?:care[-_]?token|token)=|care[-_]?token['\"]?\s*[:=]\s*['\"]?|\b(?:careToken|care_token|TOKEN)\s*[:=]\s*['\"])"
    r"[a-f0-9]{16,}",
    re.I,
)


def _mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return digits[:3] + "-****-" + digits[-4:] if len(digits) >= 7 else "****"


# 저장소에 커밋되면 GitHub Pages 로 그대로 공개되는 산출물 폴더(.gitignore 대상).
# QA·관리자 화면 캡처에는 실고객 이름·전화번호, 매출·원가·마진이 담기므로 폴더 안에 파일이 남아 있으면 그 자체가 HARD 다.
ARTIFACT_DIRS = ("deliverables", "shots", "qa", "audit-tmp")
ARTIFACT_TEXT_EXT = (".md", ".txt", ".py", ".json", ".html", ".htm", ".js", ".csv", ".log", ".xml", ".yml", ".yaml")


def artifact_sources(root: str) -> list[tuple[str, str]]:
    """저장소 안에 남아 있는 공개 산출물 폴더(deliverables/·shots/·qa/·audit-tmp/)의 파일 전체."""
    out: list[tuple[str, str]] = []
    for d in ARTIFACT_DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for path in sorted(glob.glob(os.path.join(base, "**", "*"), recursive=True)):
            if os.path.isfile(path):
                out.append((os.path.relpath(path, root).replace(os.sep, "/"), path))
    return out


def check_pii(root: str) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    files = public_sources(root)
    artifacts = artifact_sources(root)
    # ① 산출물 폴더가 저장소에 남아 있으면 이미지 캡처까지 그대로 공개됨 — 폴더 단위 HARD
    for d in ARTIFACT_DIRS:
        inside = [rel for rel, _ in artifacts if rel.startswith(d + "/")]
        if inside:
            findings.append(Finding(
                rule="pii-secret-leak",
                path=d + "/",
                line=None,
                message=(
                    f"공개 산출물 폴더 {d}/ 에 파일 {len(inside)}개가 저장소에 있음 — "
                    "QA·관리자 화면 캡처에는 실고객 PII·매출/마진이 담기므로 커밋 금지(.gitignore 대상)"
                ),
                evidence=snippet(", ".join(inside[:3]) + (f" 외 {len(inside) - 3}개" if len(inside) > 3 else "")),
            ))
    # ② 산출물 텍스트는 주석까지 그대로 공개되므로 마스킹 없이 원문 그대로 토큰·전화번호를 스캔
    artifact_text = [
        (rel, path) for rel, path in artifacts
        if os.path.splitext(path)[1].lower() in ARTIFACT_TEXT_EXT
    ]
    targets = [(rel, path, False) for rel, path in files] + [(rel, path, True) for rel, path in artifact_text]
    for rel, path, is_artifact in targets:
        raw = _read(path)
        if is_artifact:
            masked = raw
        elif rel.endswith(".js"):
            masked = mask_comments(raw)
        else:
            masked = re.sub(
                r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw, flags=re.S
            )
            masked = re.sub(r"(?m)^\s*//.*$", lambda m: " " * len(m.group(0)), masked)
        raw_lines = _lines(raw)
        masked_lines = _lines(masked)

        for ln, line in enumerate(masked_lines, 1):
            tm = TOKEN_HEX_RE.search(line)
            if tm:
                findings.append(Finding(
                    rule="pii-secret-leak",
                    path=rel,
                    line=ln,
                    message="공개 페이지/스크립트에 care 토큰 원문 hex 리터럴 — 토큰은 Supabase 에서 런타임 조회해야 함",
                    evidence=snippet(
                        TOKEN_HEX_RE.sub("[REDACTED_TOKEN]", raw_lines[ln - 1])
                    ),
                ))
            for pm in PHONE_RE.finditer(line):
                digits = "010" + pm.group(1) + pm.group(2)
                if digits in PUBLIC_BUSINESS_PHONE_DIGITS or digits in DUMMY_PHONE_DIGITS:
                    continue
                # 예시용 반복/순차 번호(예: 010-1111-1111, 010-2222-2222) 는 제외
                if len(set(pm.group(1))) == 1 and len(set(pm.group(2))) == 1:
                    continue
                findings.append(Finding(
                    rule="pii-secret-leak",
                    path=rel,
                    line=ln,
                    message=(
                        f"{'공개 산출물' if is_artifact else '공개 HTML/JS'}에 마스킹 안 된 개인 휴대폰 번호 {_mask_phone(pm.group(0))} — "
                        "중간 4자리는 마스킹하거나 서버 전달값만 사용"
                    ),
                    evidence=snippet(
                        PHONE_RE.sub(lambda x: _mask_phone(x.group(0)), raw_lines[ln - 1])
                    ),
                ))
    return findings, len(files) + len(artifacts)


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

    if only & set(FAMILIES["copy"]):
        got, n = check_kelvin(root)
        findings += got
        stats["files"]["copy"] = n
    if only & set(FAMILIES["camera"]):
        got, n = check_camera(root)
        findings += got
        stats["files"]["camera"] = n
    if only & set(FAMILIES["deposit"]):
        got, n = check_deposit(root)
        findings += got
        stats["files"]["deposit"] = n
    if only & set(FAMILIES["mobile"]):
        got, n = check_mobile_gallery(root)
        findings += got
        stats["files"]["mobile"] = n
    if only & set(FAMILIES["blacklist"]):
        got, n = check_blacklist(root)
        findings += got
        stats["files"]["blacklist"] = n
    if only & set(FAMILIES["pii"]):
        got, n = check_pii(root)
        findings += got
        stats["files"]["pii"] = n

    order = {rid: i for i, rid in enumerate(RULE_IDS)}
    findings.sort(key=lambda f: (order.get(f.rule, 99), f.path, f.line or 0))
    return findings, stats


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="3D·UI 재발 방지 CI 가드 — 2026-12-30 반복 결함 6계열 read-only 검사",
    )
    ap.add_argument("--root", default=ROOT, help="저장소 루트 (기본: 이 스크립트의 부모)")
    ap.add_argument("--report", action="store_true",
                    help="리포트 모드(기본과 같음) — 대기 경고까지 표시하고 항상 exit 0 (CI 무회귀)")
    ap.add_argument("--strict", action="store_true",
                    help="CI 게이트 — HARD(하드 블로커: 블랙리스트·계약금 정액·PII/토큰) 1건 이상이면 exit 1")
    ap.add_argument("--strict-all", action="store_true", dest="strict_all",
                    help="전체 게이트 — 수정 대기 경고까지 포함해 검출 1건 이상이면 exit 1")
    ap.add_argument("--only", action="append", metavar="RULE",
                    help="규칙 id 또는 계열(copy·camera·deposit·mobile·blacklist·pii)만 검사 (반복 가능)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="JSON 출력")
    ap.add_argument("--list-rules", action="store_true", help="규칙 목록만 출력")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_rules:
        for rid in RULE_IDS:
            info = RULE_INFO[rid]
            print(f"{rid:26s} [{info['family']:9s}] [{info['gate']:7s}] {info['desc']}")
        return 0

    modes = [bool(args.report), bool(args.strict), bool(args.strict_all)]
    if sum(modes) > 1:
        print("❌ --report / --strict / --strict-all 은 한 번에 하나만 쓸 수 있습니다", file=sys.stderr)
        return 2
    mode = "strict-all" if args.strict_all else ("strict" if args.strict else "report")

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"❌ --root 디렉터리가 없습니다: {root}", file=sys.stderr)
        return 2

    only, err = resolve_only(args.only)
    if err:
        print(f"❌ {err}", file=sys.stderr)
        return 2

    findings, stats = run_all(root, only)
    hard = [f for f in findings if RULE_INFO[f.rule]["gate"] == "hard"]
    pending = [f for f in findings if RULE_INFO[f.rule]["gate"] == "pending"]

    if mode == "strict-all":
        failed = bool(findings)
    elif mode == "strict":
        failed = bool(hard)
    else:
        failed = False

    if args.as_json:
        result = "FAIL" if failed else ("WARN" if findings else "PASS")
        print(json.dumps({
            "ok": not findings,
            "result": result,
            "mode": mode,
            "root": root,
            "rules": [
                {"id": rid, "family": RULE_INFO[rid]["family"], "gate": RULE_INFO[rid]["gate"],
                 "pending": RULE_INFO[rid]["pending"], "desc": RULE_INFO[rid]["desc"]}
                for rid in RULE_IDS if rid in only
            ],
            "files": stats,
            "findings_count": len(findings),
            "hard_count": len(hard),
            "pending_count": len(pending),
            "findings": [f.to_dict() for f in findings],
        }, ensure_ascii=False))
        return 1 if failed else 0

    print("🛡️ 3D·UI 재발 방지 CI 가드 — 2026-12-30 반복 결함 6계열 read-only 검사")
    print("────────────────────────────────────────────────────────────")
    print(f"대상: {root}")
    label = {
        "copy": "3D 색온도 문구", "camera": "3D 카메라 경계", "deposit": "계약금 정본",
        "mobile": "모바일 시공사례", "blacklist": "블랙리스트 ID", "pii": "공개 PII·토큰",
    }
    file_bits = [f"{label.get(k, k)} {v}파일" for k, v in stats.get("files", {}).items()]
    if file_bits:
        print("검사 파일: " + " · ".join(file_bits))
    print(f"모드: {mode} (HARD {len(hard)}건 · 수정 대기 {len(pending)}건)")
    print("────────────────────────────────────────────────────────────")

    by_rule: dict[str, list[Finding]] = {}
    for f in findings:
        by_rule.setdefault(f.rule, []).append(f)

    for rid in RULE_IDS:
        if rid not in only:
            continue
        info = RULE_INFO[rid]
        got = by_rule.get(rid, [])
        gate = info["gate"]
        tag = "HARD" if gate == "hard" else "pending"
        if got:
            icon = "❌" if gate == "hard" else "⚠️ "
            wait = f" — 수정 대기: {info['pending']}" if info["pending"] else ""
            print(f"{icon} {rid} [{info['family']}·{tag}] — {len(got)}건 · {info['desc']}{wait}")
            for f in got:
                loc = f"{f.path}:{f.line}" if f.line else f.path
                extra = ""
                if len(f.lines) > 1:
                    shown = ", ".join(str(x) for x in f.lines[:8])
                    extra = f" (해당 행: {shown}{' …' if len(f.lines) > 8 else ''})"
                print(f"     - {loc} — {f.message}{extra}")
                if f.evidence:
                    print(f"       근거: {f.evidence}")
        else:
            print(f"✅ {rid} [{info['family']}·{tag}] — 0건 · {info['desc']}")

    print("────────────────────────────────────────────────────────────")
    if not findings:
        print("RESULT: PASS — HARD 0건 · 수정 대기 0건")
    elif failed:
        if mode == "strict":
            print(f"RESULT: FAIL — HARD {len(hard)}건 (--strict → exit 1 · 수정 대기 {len(pending)}건 별도)")
        else:
            print(f"RESULT: FAIL — 전체 {len(findings)}건 (--strict-all → exit 1)")
    else:
        if mode == "strict":
            print(
                f"RESULT: WARN — HARD 0건 · 수정 대기 {len(pending)}건 "
                "(CI GREEN — --strict 하드 블로커 게이트 통과 · --strict-all 시 exit 1)"
            )
        else:
            print(
                f"RESULT: WARN — HARD 0건 · 수정 대기 {len(pending)}건 "
                "(리포트 모드 · CI GREEN · --strict 통과 · --strict-all 시 exit 1)"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
