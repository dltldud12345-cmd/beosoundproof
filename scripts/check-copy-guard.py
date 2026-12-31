#!/usr/bin/env python3
"""공개 문구 가드 — 공개 페이지에 반복 재발하는 구문구·금지 표현을 한 번에 검출하는 읽기 전용 감사 CLI.

팀에서 같은 실수가 반복돼(기본 포함 6가지·같은 팀·슬랫·사전 실측·전용 차량·번호 태깅·폐기 금액/규격 등)
공개 산출물을 배포 전에 한 번에 훑는 용도다. 파일을 고치지 않는다(읽기 전용).

기본 사용:
    python3 scripts/check-copy-guard.py                    # 작업 트리 리포트 (검출이 있어도 exit 0)
    python3 scripts/check-copy-guard.py --ref origin/main  # origin/main 기준 리포트
    python3 scripts/check-copy-guard.py --strict           # 검출 1건 이상이면 exit 1 (게이트/CI용)
    python3 scripts/check-copy-guard.py --group all        # 확장 규칙(금지어 10종 등)까지
    python3 scripts/check-copy-guard.py --group strict     # 2026-12-24 문구 감사 약속성·단정 표현까지
    python3 scripts/check-copy-guard.py --group strict --path index.html --path offer-beta.html  # 지정 파일만
    python3 scripts/check-copy-guard.py --json             # JSON 출력

검사 대상(기본):
    *.html (관리자 페이지 admin.html·*-admin.html 제외)
    llms*.txt · rss.xml · assets/configurator*.js
    assets/index-*.js · assets/quote-*.js (2026-12-31 index·quote 인라인 JS 를 defer 외부 파일로 분리하며 포함)

오탐 방지(허용 맥락/제외 경로):
    --exclude GLOB            경로 제외 (예: 'quote-*.html', 'assets/**')
    --allow-file GLOB         특정 파일 제외 (의미를 분명히 남길 때)
    --allow RULE:REGEX        특정 규칙을 해당 맥락(같은 줄/속성값)에서 허용. RULE 은 '*' 가능
    --config FILE             JSON 설정 (기본으로 scripts/copy-guard.allow.json 이 있으면 자동 로드)
    --no-config               위 자동 로드를 끔

설정 파일 예(scripts/copy-guard.allow.example.json):
    {
      "allow": [
        {"rule": "same-team", "file": "index-beta.html", "context": "같은 팀이 아닌", "reason": "부정문"},
        {"rule": "slat", "context": "슬랫\\\\(라인타공\\\\)", "reason": "용어 병기 설명"}
      ],
      "allow_files": ["smartstore-preview.html"],
      "disable_rules": [],
      "exclude": []
    }

종료 코드:
    0  리포트 모드(기본) 또는 --strict 에서 검출 0건
    1  --strict 에서 검출 1건 이상
    2  사용법/입출력 오류
"""

from __future__ import annotations

import argparse
import bisect
import fnmatch
import html
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Iterable

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_INCLUDE = ("*.html", "llms*.txt", "rss.xml", "assets/configurator*.js",
                   # 2026-12-31 — index.html · quote.html 인라인 JS/JSON 을 defer 외부 파일로 분리하며
                   # 공개 문구 검사 대상에 포함(기존에는 HTML 안에 있어 함께 검사됨)
                   "assets/index-*.js", "assets/quote-*.js")
DEFAULT_EXCLUDE = (
    "admin.html",
    "*-admin.html",
    "deliverables/**",
    "docs/**",
    "scripts/**",
    "supabase/**",
    ".git/**",
    "node_modules/**",
)
DEFAULT_CONFIG_NAME = "copy-guard.allow.json"


@dataclass(frozen=True)
class Rule:
    id: str
    group: str  # "copy" | "extended"
    term: str
    pattern: re.Pattern[str]
    hint: str
    allow: tuple[re.Pattern[str], ...] = field(default_factory=tuple)


# ── 규칙 ────────────────────────────────────────────────────────────────
# 문구 사이에 태그(<b>·<br> 등)나 줄바꿈이 끼어 있어도 잡히도록 보이는 글자를
# 기준으로 검사한다. 숫자 경계는 lookaround 로 막아 다른 금액/규격 오탐을 줄인다.
COPY_RULES: tuple[Rule, ...] = (
    Rule(
        id="included-six",
        group="copy",
        term="기본 포함 6가지",
        pattern=re.compile(r"기본\s*포함\s*6\s*가지"),
        hint="「기본 포함 7가지」(중앙 LED등 포함)로 통일 — 2026-12-22 확정",
    ),
    Rule(
        id="same-team",
        group="copy",
        term="같은 팀",
        pattern=re.compile(r"같은\s*팀(?!원)"),
        hint="근거 없는 뭉뚱그림 — 직영 시공팀·직접 시공 등 사실 기준 표현으로",
        allow=(re.compile(r"같은\s*팀(?:이|은|도)?\s*아(?:니|닙|닌|닐)"),),
    ),
    Rule(
        id="slat",
        group="copy",
        term="슬랫",
        pattern=re.compile(r"슬랫|슬랏"),
        hint="「라인타공」으로 통일 (2026-12-02 슬랫→라인타공)",
        allow=(
            re.compile(r"라인타공\s*[\(（]?\s*슬랫"),
            re.compile(r"슬랫\s*[\)）]?\s*(?:[\(（=→:]|은|이란|즉)\s*라인타공"),
        ),
    ),
    Rule(
        id="pre-survey",
        group="copy",
        term="사전 실측",
        pattern=re.compile(r"사전\s*실측"),
        hint="이전설치에서 뺀 표현 — 「보양·해체 준비」(신규 설치는 「현장 실측」)",
    ),
    Rule(
        id="dedicated-vehicle",
        group="copy",
        term="전용 차량",
        pattern=re.compile(r"전용\s*차량"),
        hint="이전설치 공정에서 뺀 표현 — 「해체·운반·재설치」로",
    ),
    Rule(
        id="number-tagging",
        group="copy",
        term="번호 태깅",
        pattern=re.compile(r"번호\s*태깅"),
        hint="이전설치 공정에서 뺀 표현 — 「해체·운반·재설치」로",
    ),
    Rule(
        id="price-430k",
        group="copy",
        term="430,000",
        pattern=re.compile(r"(?<![\d,.])430,?000(?![\d,])"),
        hint="폐기된 금액 — 공개 문구엔 금액 비노출, 「금액은 네이버 스토어에서」",
    ),
    Rule(
        id="price-340",
        group="copy",
        term="340만",
        pattern=re.compile(r"(?<![\d,.])340\s*만|(?<![\d,.])3,?400,?000(?![\d,])"),
        hint="폐기된 금액 — 최소 제작 1,500×1,800 = 310만 원",
    ),
    Rule(
        id="size-1500x1500",
        group="copy",
        term="1,500×1,500",
        pattern=re.compile(r"(?<![\d,])1,?500\s*[×xX✕*]\s*1,?500(?![\d,])"),
        hint="폐기된 규격 — 최소 제작 1,500×1,800",
    ),
)

# 개인번호는 평문 리터럴로 두지 않는다 — 조각을 이어 붙여 탐지 규칙만 만든다(공개 저장소·배포 산출물 대비).
PERSONAL_PHONE_PARTS = ("010", "5706", "5906")
PERSONAL_PHONE = "-".join(PERSONAL_PHONE_PARTS)
PERSONAL_PHONE_PATTERN = re.compile(r"[-.\s]?".join(PERSONAL_PHONE_PARTS))

# 확장 규칙: 대외 금지어 10종 + 업력·개인번호. --group extended|all 에서만 켜진다.
EXTENDED_RULES: tuple[Rule, ...] = (
    Rule(
        id="banned-thickness",
        group="extended",
        term="판 두께 표기(9T·45T·60T·95T·100T)",
        pattern=re.compile(r"(?<![0-9A-Za-z])(?:100|95|60|45|9)\s*T(?![A-Za-z0-9])"),
        hint="대외 금지어 10종 — mm 표기·등급 표현으로",
    ),
    Rule(
        id="banned-density",
        group="extended",
        term="밀도",
        pattern=re.compile(r"밀도"),
        hint="대외 금지어 10종 — 「정밀 설계 차음 구조」 등으로",
    ),
    Rule(
        id="banned-24k",
        group="extended",
        term="24K",
        pattern=re.compile(r"(?<![0-9A-Za-z])24\s*K(?![A-Za-z0-9])"),
        hint="대외 금지어 10종",
    ),
    Rule(
        id="banned-soundproof-material",
        group="extended",
        term="차음재",
        pattern=re.compile(r"차음\s*재"),
        hint="대외 금지어 10종 — 「아트보드」 등 실제 자재명으로",
    ),
    Rule(
        id="banned-multilayer",
        group="extended",
        term="다중겹",
        pattern=re.compile(r"다중\s*겹"),
        hint="대외 금지어 10종",
    ),
    Rule(
        id="banned-reinforce",
        group="extended",
        term="보강",
        pattern=re.compile(r"보강"),
        hint="대외 금지어 10종",
    ),
    Rule(
        id="years-11",
        group="extended",
        term="11년",
        pattern=re.compile(r"(?<![\d,.])11\s*년"),
        hint="업력은 「10년+」로",
    ),
    Rule(
        id="personal-phone",
        group="extended",
        term=f"개인번호 {PERSONAL_PHONE}",
        pattern=PERSONAL_PHONE_PATTERN,
        hint="대외 연락처는 010-3001-5906 — 개인번호는 웹·외부 금지",
    ),
)

ALL_RULES: tuple[Rule, ...] = COPY_RULES + EXTENDED_RULES

# 엄격 규칙 — 2026-12-24 문구 전수 감사(deliverables/2026-12-24-copy-audit/audit-report.md)에서
# 9.5점 미만으로 판정된 약속성·단정 표현. --group strict 또는 --group all 에서만 켜진다.
STRICT_RULES: tuple[Rule, ...] = (
    Rule(
        id="no-later-charge",
        group="strict",
        term="나중에 붙이지·청구하지 않습니다",
        pattern=re.compile(r"나중에\s*(?:붙이지|청구하지)\s*않"),
        hint="「견적서에 적힌 항목 외 비용이 더 필요한 경우, 진행 전에 먼저 안내하고 동의를 받은 뒤 진행합니다.」로",
    ),
    Rule(
        id="no-extra-cost",
        group="strict",
        term="추가 비용 없음·추가 비용 없이 보수",
        pattern=re.compile(r"추가\s*비용\s*없음|추가\s*비용\s*없이\s*보수"),
        hint="「1년 하자 보수(이용약관 기준)」 — 범위·조건을 뺀 무상 표현",
        allow=(re.compile(r"하자를\s*추가\s*비용\s*없이\s*보수"),),
    ),
    Rule(
        id="absolute-block",
        group="strict",
        term="완전 차단",
        pattern=re.compile(r"완전\s*차단"),
        hint="「4면 2중 구성」 — 이용약관 제09조·FAQ(100% 차단 보장 없음)와 충돌",
    ),
    Rule(
        id="absolute-soundproof",
        group="strict",
        term="확실한 방음",
        pattern=re.compile(r"확실한\s*방음"),
        hint="「더 나은 차음을 위해」 — 성능 약속으로 읽히는 표현",
    ),
    Rule(
        id="almost-none",
        group="strict",
        term="거의 없음·거의 들리지 않",
        pattern=re.compile(r"거의\s*없음|거의\s*들리지\s*않"),
        hint="「들어오는 소리 줄임」·「소리를 줄이는 구조」 — 성능 단정",
    ),
    Rule(
        id="not-possible",
        group="strict",
        term="불가합니다",
        pattern=re.compile(r"불가\s*합니다"),
        hint="「어렵습니다」 — 이용약관 제07조 표현과 통일",
    ),
    Rule(
        id="hanhe-typo",
        group="strict",
        term="수도권 한해(오타)",
        pattern=re.compile(r"수도권\s*한해"),
        hint="「수도권에 한해 무료」",
    ),
    Rule(
        id="one-day-finish",
        group="strict",
        term="하루에 끝냅니다",
        pattern=re.compile(r"하루에\s*끝냅니다"),
        hint="「오전 반입으로 시작해 검수까지 진행합니다(규격·현장에 따라 1~2일)」",
    ),
    Rule(
        id="ladder-certain",
        group="strict",
        term="사다리차 단정(참고 없음)",
        pattern=re.compile(r"사다리차\s*(?:는|가)?\s*(?:들지\s*않|없이\s*(?:바로\s*)?(?:옮깁|진행))"),
        hint="자가진단 결과 — 끝에 「(참고)」를 붙이거나 기준을 밝혀 주세요",
        allow=(re.compile(r"\(참고\)"),),
    ),
    Rule(
        id="date-promise",
        group="strict",
        term="원하시는 날짜에 맞춰",
        pattern=re.compile(r"원하시는\s*날짜에\s*맞춰"),
        hint="「희망하시는 일정 알려 주시면 가능한 날짜 확인해서 안내드릴게요」",
    ),
    Rule(
        id="instant-reserve",
        group="strict",
        term="바로 예약 확정",
        pattern=re.compile(r"바로\s*예약\s*확정"),
        hint="「계약금 입금 확인 후 예약이 확정됩니다」",
    ),
    Rule(
        id="banned-vent",
        group="strict",
        term="환기",
        pattern=re.compile(r"환기"),
        hint="고객 노출 금지어 — 「공기 순환」·「공조」",
    ),
    Rule(
        id="banned-free",
        group="strict",
        term="무상",
        pattern=re.compile(r"무상"),
        hint="고객 노출 금지어 — 「기본 포함」 등으로",
    ),
)

ALL_RULES_WITH_STRICT: tuple[Rule, ...] = ALL_RULES + STRICT_RULES


# ── 허용 설정 ────────────────────────────────────────────────────────────
@dataclass
class AllowItem:
    rule: str  # "*" 이면 모든 규칙
    context: re.Pattern[str]
    file: str | None = None
    reason: str = ""


@dataclass
class GuardConfig:
    include: tuple[str, ...] = DEFAULT_INCLUDE
    exclude: tuple[str, ...] = DEFAULT_EXCLUDE
    allow_files: list[str] = field(default_factory=list)
    disable_rules: set[str] = field(default_factory=set)
    allow: list[AllowItem] = field(default_factory=list)


def glob_match(path: str, pattern: str) -> bool:
    """경로 매칭. '/' 없는 패턴은 파일명 기준으로도 본다. '**' 는 하위 전체."""
    path = path.replace(os.sep, "/")
    pat = pattern.replace(os.sep, "/")
    if "/" not in pat:
        return fnmatch.fnmatchcase(path.rsplit("/", 1)[-1], pat)
    if pat.endswith("/**") or pat == "**":
        base = pat[:-3] if pat.endswith("/**") else ""
        if base == "":
            return True
        return path == base or path.startswith(base + "/") or fnmatch.fnmatchcase(path, pat)
    return fnmatch.fnmatchcase(path, pat)


def load_config(path: str | None) -> GuardConfig:
    cfg = GuardConfig()
    if not path:
        return cfg
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except FileNotFoundError:
        if path == os.path.join(REPO_ROOT, "scripts", DEFAULT_CONFIG_NAME):
            return cfg  # 자동 로드 대상은 없으면 조용히 기본값
        raise SystemExit(f"config 파일을 찾을 수 없습니다: {path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"config JSON 오류 ({path}): {exc}")
    if not isinstance(raw, dict):
        raise SystemExit(f"config 최상위는 객체여야 합니다: {path}")
    if "include" in raw:
        cfg.include = tuple(raw["include"])
    if "exclude" in raw:
        cfg.exclude = tuple(raw["exclude"]) + DEFAULT_EXCLUDE
    if "allow_files" in raw:
        cfg.allow_files.extend(raw["allow_files"])
    cfg.disable_rules.update(raw.get("disable_rules", []))
    for i, item in enumerate(raw.get("allow", [])):
        if "context" not in item or "rule" not in item:
            raise SystemExit(f"config allow[{i}] 에 rule·context 가 필요합니다")
        try:
            pat = re.compile(item["context"])
        except re.error as exc:
            raise SystemExit(f"config allow[{i}] context 정규식 오류: {exc}")
        cfg.allow.append(
            AllowItem(rule=item["rule"], context=pat, file=item.get("file"), reason=item.get("reason", ""))
        )
    return cfg


# ── HTML 가시 글자 정규화 ────────────────────────────────────────────────
COMMENT_OR_TAG_RE = re.compile(r"<!--.*?-->|<[!A-Za-z/][^>]*>", re.S)
ATTR_VALUE_RE = re.compile(r"=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))")


def normalize(text: str) -> tuple[str, list[tuple[str, int]]]:
    """HTML/JS 텍스트에서 (보이는 글자, [(태그 속성값, 원문 오프셋)]) 을 만든다.

    - 주석은 공개 문구가 아니므로 지운다(줄 수는 유지).
    - 태그는 지우되 속성값(alt·content·aria-label·data-cap 등)은 공개 문구이므로 따로 모은다.
      → <b>기본 포함</b>6가지 처럼 태그가 끼어도 보이는 글자에서는 이어진다.
    """
    attrs: list[tuple[str, int]] = []
    out: list[str] = []
    pos = 0
    for m in COMMENT_OR_TAG_RE.finditer(text):
        out.append(text[pos:m.start()])
        chunk = m.group(0)
        newlines = chunk.count("\n")
        if chunk.startswith("<!--"):
            out.append("\n" * newlines)
        else:
            for am in ATTR_VALUE_RE.finditer(chunk):
                val = next(g for g in am.groups() if g is not None)
                attrs.append((html.unescape(val), m.start() + am.start()))
            out.append(" " + "\n" * newlines)
        pos = m.end()
    out.append(text[pos:])
    visible = "".join(out)
    visible = html.unescape(visible).replace("\u00a0", " ").replace("\ufeff", "")
    return visible, attrs


def line_starts(text: str) -> list[int]:
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())
    return starts


def locate(starts: list[int], offset: int) -> tuple[int, int]:
    idx = bisect.bisect_right(starts, offset) - 1
    return idx + 1, offset - starts[idx] + 1


def snippet(text: str, start: int, end: int, radius: int = 42) -> str:
    a = max(0, start - radius)
    b = min(len(text), end + radius)
    s = re.sub(r"\s+", " ", text[a:b]).strip()
    return ("…" if a > 0 else "") + s + ("…" if b < len(text) else "")


# ── 파일 수집 ────────────────────────────────────────────────────────────
def discover_files(root: str, ref: str | None, cfg: GuardConfig) -> list[str]:
    if ref:
        try:
            out = subprocess.run(
                ["git", "-C", root, "ls-tree", "-r", "--name-only", "-z", ref],
                check=True,
                capture_output=True,
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            raise SystemExit(f"git ref '{ref}' 를 읽을 수 없습니다: {exc}")
        paths = [p for p in out.decode("utf-8", "replace").split("\0") if p]
    else:
        paths = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules",)]
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                paths.append(rel)
    selected = []
    for p in paths:
        if not any(glob_match(p, pat) for pat in cfg.include):
            continue
        if any(glob_match(p, pat) for pat in cfg.exclude):
            continue
        if any(glob_match(p, pat) for pat in cfg.allow_files):
            continue
        selected.append(p)
    return sorted(set(selected))


def read_file(root: str, ref: str | None, path: str) -> str:
    if ref:
        res = subprocess.run(
            ["git", "-C", root, "show", f"{ref}:{path}"],
            capture_output=True,
        )
        if res.returncode != 0:
            return ""
        return res.stdout.decode("utf-8", "replace")
    with open(os.path.join(root, path), "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


# ── 검사 ────────────────────────────────────────────────────────────────
def is_allowed(rule: Rule, path: str, line_text: str, cfg: GuardConfig) -> bool:
    for pat in rule.allow:
        if pat.search(line_text):
            return True
    for item in cfg.allow:
        if item.rule != "*" and item.rule != rule.id:
            continue
        if item.file and not glob_match(path, item.file):
            continue
        if item.context.search(line_text):
            return True
    return False


def scan_text(
    path: str,
    raw: str,
    rules: Iterable[Rule],
    cfg: GuardConfig,
) -> tuple[list[dict], int]:
    visible, attrs = normalize(raw)
    v_starts = line_starts(visible)
    raw_starts = line_starts(raw)
    v_lines = visible.split("\n")
    findings: list[dict] = []
    allowed = 0

    # 1) 보이는 글자
    for rule in rules:
        for m in rule.pattern.finditer(visible):
            line_no, col = locate(v_starts, m.start())
            line_text = v_lines[line_no - 1] if 0 < line_no <= len(v_lines) else ""
            if is_allowed(rule, path, line_text, cfg):
                allowed += 1
                continue
            findings.append(
                {
                    "rule": rule.id,
                    "term": rule.term,
                    "file": path,
                    "line": line_no,
                    "col": col,
                    "match": m.group(0),
                    "via": "text",
                    "snippet": snippet(visible, m.start(), m.end()),
                    "hint": rule.hint,
                }
            )

    # 2) 태그 속성값 (alt·content·aria-label·data-title·data-cap 등)
    for value, raw_off in attrs:
        if not value:
            continue
        a_lines = value.split("\n")
        for rule in rules:
            for m in rule.pattern.finditer(value):
                if "\n" in m.group(0):
                    a_line_no, a_col = locate(line_starts(value), m.start())
                    line_text = a_lines[a_line_no - 1]
                else:
                    line_text = value
                    a_line_no, a_col = 1, m.start() + 1
                if is_allowed(rule, path, line_text, cfg):
                    allowed += 1
                    continue
                line_no, _ = locate(raw_starts, raw_off)
                findings.append(
                    {
                        "rule": rule.id,
                        "term": rule.term,
                        "file": path,
                        "line": line_no,
                        "col": a_col,
                        "match": m.group(0),
                        "via": "attr",
                        "snippet": snippet(value, m.start(), m.end()),
                        "hint": rule.hint,
                    }
                )

    findings.sort(key=lambda f: (f["line"], f["col"], f["rule"]))
    return findings, allowed


def select_rules(group: str, only: list[str] | None) -> list[Rule]:
    if group == "copy":
        rules = list(COPY_RULES)
    elif group == "extended":
        rules = list(EXTENDED_RULES)
    elif group == "strict":
        rules = list(STRICT_RULES)
    else:
        rules = list(ALL_RULES_WITH_STRICT)
    if only:
        wanted = set(only)
        known = {r.id for r in ALL_RULES_WITH_STRICT}
        unknown = wanted - known
        if unknown:
            raise SystemExit(f"알 수 없는 규칙 id: {', '.join(sorted(unknown))}")
        rules = [r for r in ALL_RULES_WITH_STRICT if r.id in wanted]
    return rules


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check-copy-guard.py",
        description="공개 문구 가드 — 반복 재발 구문구·금지 표현 읽기 전용 검사",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("기본 사용:")[1] if "기본 사용:" in __doc__ else None,
    )
    ap.add_argument("--root", default=REPO_ROOT, help="저장소 루트 (기본: 이 스크립트의 부모)")
    ap.add_argument("--ref", default=None, help="작업 트리 대신 git ref(예: origin/main) 기준으로 검사")
    ap.add_argument("--strict", action="store_true", help="검출 1건 이상이면 exit 1")
    ap.add_argument("--json", action="store_true", dest="as_json", help="JSON 으로 출력")
    ap.add_argument("--group", choices=("copy", "extended", "strict", "all"), default="copy", help="규칙 그룹 (기본: copy · all 은 copy+extended+strict)")
    ap.add_argument("--rule", action="append", metavar="ID", help="특정 규칙만 검사 (반복 가능)")
    ap.add_argument("--path", action="append", metavar="PATH", help="이 파일만 검사 (반복 가능 · include/exclude 보다 우선, 내부·관리자 파일 검증용)")
    ap.add_argument("--include", action="append", metavar="GLOB", help="검사 대상 글롭 (기본값 대체)")
    ap.add_argument("--exclude", action="append", metavar="GLOB", help="제외할 경로 글롭 (추가)")
    ap.add_argument("--allow-file", action="append", metavar="GLOB", help="통째로 제외할 파일 글롭")
    ap.add_argument("--allow", action="append", metavar="RULE:REGEX", help="허용 맥락 (RULE 은 '*' 가능)")
    ap.add_argument("--config", default=None, help="허용 설정 JSON 경로")
    ap.add_argument("--no-config", action="store_true", help="scripts/copy-guard.allow.json 자동 로드 끔")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        raise SystemExit(f"root 디렉터리가 없습니다: {root}")

    config_path = args.config
    if config_path is None and not args.no_config:
        default_cfg = os.path.join(root, "scripts", DEFAULT_CONFIG_NAME)
        if os.path.exists(default_cfg):
            config_path = default_cfg
    cfg = load_config(config_path)

    if args.include:
        cfg.include = tuple(args.include)
    if args.exclude:
        cfg.exclude = cfg.exclude + tuple(args.exclude)
    if args.allow_file:
        cfg.allow_files.extend(args.allow_file)
    for spec in args.allow or []:
        if ":" not in spec:
            raise SystemExit(f"--allow 형식은 RULE:REGEX 입니다: {spec}")
        rule_id, regex = spec.split(":", 1)
        try:
            pat = re.compile(regex)
        except re.error as exc:
            raise SystemExit(f"--allow 정규식 오류 ({spec}): {exc}")
        cfg.allow.append(AllowItem(rule=rule_id, context=pat))

    rules = select_rules(args.group, args.rule)
    rules = [r for r in rules if r.id not in cfg.disable_rules]
    if not rules:
        raise SystemExit("검사할 규칙이 없습니다 (--rule / disable_rules 확인)")

    if args.path:
        files = []
        for p in args.path:
            rel = os.path.relpath(os.path.abspath(p), root).replace(os.sep, "/") if os.path.isabs(p) else p.replace(os.sep, "/")
            if not os.path.isfile(os.path.join(root, rel)):
                raise SystemExit(f"파일이 없습니다: {p}")
            if rel not in files:
                files.append(rel)
        files.sort()
    else:
        files = discover_files(root, args.ref, cfg)

    all_findings: list[dict] = []
    allowed_total = 0
    scanned = 0
    for path in files:
        raw = read_file(root, args.ref, path)
        scanned += 1
        found, allowed = scan_text(path, raw, rules, cfg)
        all_findings.extend(found)
        allowed_total += allowed

    by_rule: dict[str, list[dict]] = {}
    for f in all_findings:
        by_rule.setdefault(f["rule"], []).append(f)
    hit_files = sorted({f["file"] for f in all_findings})

    summary = {
        "findings": len(all_findings),
        "files_hit": len(hit_files),
        "files_scanned": scanned,
        "rules_total": len(rules),
        "rules_hit": len(by_rule),
        "allowed_suppressed": allowed_total,
        "by_rule": {k: len(v) for k, v in by_rule.items()},
    }

    if args.as_json:
        print(
            json.dumps(
                {
                    "ref": args.ref or "working-tree",
                    "root": root,
                    "group": args.group,
                    "summary": summary,
                    "findings": all_findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        src = f"{args.ref}" if args.ref else f"작업 트리 {root}"
        print("🛡️ 공개 문구 가드 — 읽기 전용 감사 리포트")
        print(f"기준: {src} · 대상 {scanned}개 파일 · 규칙 {len(rules)}개 (그룹: {args.group})")
        print("─" * 72)
        if not all_findings:
            print("✅ 검출 0건 — 공개 문구 가드 통과")
        for rule in rules:
            hits = by_rule.get(rule.id)
            if not hits:
                continue
            print(f"✖ [{rule.id}] 「{rule.term}」 — {rule.hint} ({len(hits)}건)")
            for f in hits:
                mark = "attr" if f["via"] == "attr" else "text"
                print(f"    {f['file']}:{f['line']}:{f['col']} [{mark}] {f['snippet']}")
        if all_findings:
            print("─" * 72)
        print(
            f"요약: 검출 {len(all_findings)}건 · 파일 {len(hit_files)}개/{scanned}개 · "
            f"규칙 {len(by_rule)}/{len(rules)}종 · 허용 맥락 제외 {allowed_total}건"
        )
        if args.strict:
            if all_findings:
                print(f"❌ --strict: 검출 {len(all_findings)}건 → exit 1")
            else:
                print("✅ --strict: 검출 0건 → exit 0")

    if args.strict and all_findings:
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except BrokenPipeError:
        sys.exit(0)
