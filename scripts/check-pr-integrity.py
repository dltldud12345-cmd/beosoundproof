#!/usr/bin/env python3
"""PR 자동 검증 — 인라인 `<script>` · `assets/*.js` 구문(`node --check`) · HTML 기본 무결성.

배경
----
`.github/workflows/pr-check.yml` 이 PR(`pull_request` → `main`)마다 자동 실행하는
읽기 전용 게이트의 두 축이다. 표준 라이브러리만 쓰고 저장소 파일을 고치지 않는다.
기존 검사(`check-copy-guard.py` 공개 문구, `check-assets-integrity.py` 자산 무결성)와
역할이 겹치지 않게 **JS 문법 오류**와 **HTML 기본 골격**만 맡는다.

검사 항목
---------
1. JS 구문 (`--only js`)
   - 루트 `*.html` 의 인라인 `<script>` — `src=` 외부 스크립트와 JSON-LD·JSON
     (`application/ld+json`, `application/json` 등 JS 가 아닌 `type`)은 건너뛴다.
   - `assets/*.js` (최상위 · `.min.js` 포함). CommonJS 로 먼저 검사하고, 실패하면
     ESM 단서(`import`/`export`)가 있을 때만 module(`.mjs`)로 다시 검사한다
     (한 줄로 압축된 `three.module.min.js` 의 끝 `export{…}` 대응).
   - 오류 줄번호는 HTML 원본 줄번호로 되돌려 보고한다(스크립트 앞줄 수만큼 빈 줄을 채워 검사).
2. HTML 기본 무결성 (`--only html`)
   - 핵심 공개 페이지: 파일 존재 · 1KB 이상 · 비어 있지 않은 `<title>`
   - 루트 `*.html` 전체(Google·네이버 소유확인 파일 제외): 비어 있지 않은 `<title>`
   - 고객에게 그대로 보내는 페이지(`care-beta`·`care-doc`·`care-admin`·`offer-beta`):
     가명 `김민수` 하드코딩 0건

사용
----
    python3 scripts/check-pr-integrity.py                 # JS + HTML 전부
    python3 scripts/check-pr-integrity.py --only js
    python3 scripts/check-pr-integrity.py --only html
    python3 scripts/check-pr-integrity.py --json
    NODE=/path/to/node python3 scripts/check-pr-integrity.py

종료 코드: 0 = 통과, 1 = 문제 발견, 2 = 사용법/환경 오류(node 없음 등)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 핵심 공개 페이지 — 반드시 존재하고, 비어 있지 않으며(>=1KB), <title> 이 있어야 한다.
CORE_PUBLIC_PAGES = (
    "index.html",
    "configurator.html",
    "quote.html",
    "options.html",
    "relocation.html",
    "blueprint.html",
    "clinic.html",
    "checkout.html",
    "terms.html",
    "privacy.html",
    "care-beta.html",
    "care-doc.html",
    "offer-beta.html",
    "beta.html",
    "404.html",
)
CORE_MIN_BYTES = 1024

# <title> 이 없는 것이 정상인 파일 — Google·네이버 소유확인용 정적 파일
ALLOW_NO_TITLE = frozenset({
    "googlecbdaa95ba3528ebf.html",
    "navera51fea554b6923b0db3e91e2086ceb2f.html",
})

# 고객에게 그대로 보내는 페이지 — 실고객 가명 하드코딩 금지
CUSTOMER_PAGES = ("care-beta.html", "care-doc.html", "care-admin.html", "offer-beta.html")
FORBIDDEN_CUSTOMER_NAMES = ("김민수",)

SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
TYPE_RE = re.compile(r"""\btype\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
SRC_RE = re.compile(r"""(?<![\w-])src\s*=""", re.I)
TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.I | re.S)

# 브라우저가 JS 로 실행하는 type 값 (type 속성이 없으면 classic)
JS_MIMES = frozenset({
    "",
    "text/javascript",
    "application/javascript",
    "application/ecmascript",
    "text/ecmascript",
    "module",
})
ESM_HINT_RE = re.compile(r"\b(?:import|export)\b")

NODE_TIMEOUT_SEC = 30
MAX_ERROR_CHARS = 240


class UsageError(Exception):
    """사용법·환경 오류 (exit 2)."""


@dataclass
class JsJob:
    label: str      # 사람이 읽는 대상 이름 (예: "index.html <script #3>")
    rel: str        # 저장소 기준 경로
    line: int       # 스크립트 시작 줄 (1-based)
    code: str
    module: bool
    is_asset: bool = False


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def script_type(attrs: str) -> str:
    m = TYPE_RE.search(attrs)
    if not m:
        return ""
    raw = m.group(1) or m.group(2) or m.group(3) or ""
    return raw.split(";")[0].strip().lower()


def collect_js_jobs(root: str) -> tuple[list[JsJob], dict]:
    """루트 *.html 인라인 <script> 와 assets/*.js 를 검사 작업 목록으로 만든다."""
    jobs: list[JsJob] = []
    stats = {"inline": 0, "assets": 0, "skipped_json": 0, "skipped_external": 0, "skipped_empty": 0}

    for path in sorted(glob.glob(os.path.join(root, "*.html"))):
        name = os.path.basename(path)
        text = read_text(path)
        for idx, m in enumerate(SCRIPT_RE.finditer(text), 1):
            attrs, body = m.group(1), m.group(2)
            if SRC_RE.search(attrs):
                stats["skipped_external"] += 1
                continue
            kind = script_type(attrs)
            if kind not in JS_MIMES:
                stats["skipped_json"] += 1
                continue
            if not body.strip():
                stats["skipped_empty"] += 1
                continue
            start_line = text.count("\n", 0, m.start(2)) + 1
            jobs.append(JsJob(
                label=f"{name} <script #{idx}>",
                rel=name,
                line=start_line,
                code=body,
                module=(kind == "module"),
            ))
            stats["inline"] += 1

    for path in sorted(glob.glob(os.path.join(root, "assets", "*.js"))):
        name = os.path.basename(path)
        jobs.append(JsJob(
            label=f"assets/{name}",
            rel=f"assets/{name}",
            line=1,
            code=read_text(path),
            module=False,
            is_asset=True,
        ))
        stats["assets"] += 1

    return jobs, stats


def parse_node_error(stderr: str) -> tuple[int | None, str]:
    """node --check stderr → (줄번호, 오류 한 줄). 압축 파일의 긴 줄은 잘라 낸다."""
    lines = stderr.strip().splitlines()
    line_no: int | None = None
    message = ""
    if lines:
        m = re.match(r"^(.*?):(\d+)$", lines[0].strip())
        if m:
            line_no = int(m.group(2))
    for raw in lines:
        s = raw.strip()
        if "Error" in s and ":" in s:
            message = s
            break
    if not message:
        message = lines[-1].strip() if lines else "node --check 실패"
    if len(message) > MAX_ERROR_CHARS:
        message = message[:MAX_ERROR_CHARS] + "…"
    return line_no, message


def run_node_check(node: str, tmpdir: str, seq: int, code: str, is_module: bool) -> tuple[int, str]:
    ext = ".mjs" if is_module else ".cjs"
    path = os.path.join(tmpdir, f"{seq:04d}{ext}")
    with open(path, "w", encoding="utf-8", errors="replace") as fh:
        fh.write(code)
    proc = subprocess.run(
        [node, "--check", path],
        capture_output=True,
        text=True,
        timeout=NODE_TIMEOUT_SEC,
    )
    return proc.returncode, proc.stderr


def check_one(node: str, tmpdir: str, seq: int, job: JsJob) -> dict | None:
    """작업 하나를 검사. 통과면 None, 실패면 finding dict."""
    # 인라인 스크립트는 앞줄 수만큼 빈 줄을 채워 오류 줄번호를 HTML 원본과 맞춘다.
    padded = ("\n" * (job.line - 1)) + job.code if job.line > 1 else job.code

    try:
        rc, err = run_node_check(node, tmpdir, seq, padded, job.module)

        if rc != 0 and job.is_asset and not job.module and ESM_HINT_RE.search(job.code):
            # CommonJS 로는 ESM 문법 때문에 실패 — module 로 다시 검사
            rc2, err2 = run_node_check(node, tmpdir, seq, padded, True)
            if rc2 == 0:
                return None
            err = err2

        if rc == 0:
            return None
    except subprocess.TimeoutExpired:
        return {
            "check": "js",
            "path": job.rel,
            "line": job.line,
            "target": job.label,
            "message": f"node --check 타임아웃 ({NODE_TIMEOUT_SEC}초)",
        }

    line_no, message = parse_node_error(err)
    return {
        "check": "js",
        "path": job.rel,
        "line": line_no or job.line,
        "target": job.label,
        "message": message,
    }


def check_js(root: str, node: str, jobs_count: int | None = None) -> tuple[dict, list[dict]]:
    jobs, stats = collect_js_jobs(root)
    failures: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="pr-check-js-") as tmpdir:
        workers = max(1, min(args_jobs(jobs_count), len(jobs) or 1))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(check_one, node, tmpdir, i, job): job for i, job in enumerate(jobs, 1)}
            for fut in concurrent.futures.as_completed(futs):
                finding = fut.result()
                if finding:
                    failures.append(finding)
    failures.sort(key=lambda f: (f["path"], f["line"] or 0, f["message"]))
    checked = len(jobs)
    result = {
        "checked": checked,
        "passed": checked - len(failures),
        "failed": len(failures),
        "inline": stats["inline"],
        "assets": stats["assets"],
        "skipped_json": stats["skipped_json"],
        "skipped_external": stats["skipped_external"],
        "skipped_empty": stats["skipped_empty"],
        "failures": failures,
    }
    return result, failures


def args_jobs(override: int | None) -> int:
    if override and override > 0:
        return override
    return min(8, os.cpu_count() or 4)


def check_html(root: str) -> tuple[dict, list[dict]]:
    findings: list[dict] = []
    root_html = sorted(glob.glob(os.path.join(root, "*.html")))
    names = [os.path.basename(p) for p in root_html]

    # 1) 핵심 공개 페이지 — 존재 · 1KB 이상 · 비어 있지 않은 <title>
    for name in CORE_PUBLIC_PAGES:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            findings.append({
                "check": "html", "path": name, "line": None,
                "message": "핵심 공개 페이지가 없습니다",
            })
            continue
        size = os.path.getsize(path)
        if size < CORE_MIN_BYTES:
            findings.append({
                "check": "html", "path": name, "line": None,
                "message": f"핵심 공개 페이지가 비어 있습니다 ({size:,}B < {CORE_MIN_BYTES:,}B)",
            })

    # 2) 루트 *.html 전체 — 비어 있지 않은 <title>
    titled = 0
    for name in names:
        if name in ALLOW_NO_TITLE:
            continue
        path = os.path.join(root, name)
        text = read_text(path)
        if not text.strip():
            findings.append({
                "check": "html", "path": name, "line": None,
                "message": "HTML 파일이 비어 있습니다",
            })
            continue
        m = TITLE_RE.search(text)
        title = m.group(1).strip() if m else ""
        if not title:
            findings.append({
                "check": "html", "path": name, "line": None,
                "message": "<title> 이 없거나 비어 있습니다",
            })
        else:
            titled += 1

    # 3) 고객 페이지 — 가명 하드코딩 0건
    customer_counts = {}
    for name in CUSTOMER_PAGES:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            findings.append({
                "check": "html", "path": name, "line": None,
                "message": "고객 페이지 파일이 없습니다",
            })
            continue
        text = read_text(path)
        hits = 0
        for term in FORBIDDEN_CUSTOMER_NAMES:
            for ln, line in enumerate(text.splitlines(), 1):
                if term in line:
                    hits += 1
                    findings.append({
                        "check": "html", "path": name, "line": ln,
                        "message": f"고객 페이지에 가명 '{term}' 하드코딩",
                    })
        customer_counts[name] = hits

    result = {
        "root_html": len(names),
        "core_pages": len(CORE_PUBLIC_PAGES),
        "titled": titled,
        "allow_no_title": len([n for n in names if n in ALLOW_NO_TITLE]),
        "customer_pages": len(CUSTOMER_PAGES),
        "customer_name_hits": sum(customer_counts.values()),
        "failed": len(findings),
        "failures": findings,
    }
    return result, findings


def resolve_node(node_arg: str | None) -> str:
    if node_arg:
        if os.path.sep in node_arg:
            if not (os.path.isfile(node_arg) and os.access(node_arg, os.X_OK)):
                raise UsageError(f"node 실행 파일을 찾을 수 없습니다: {node_arg}")
            return node_arg
        found = shutil.which(node_arg)
        if not found:
            raise UsageError(f"node 실행 파일을 찾을 수 없습니다: {node_arg}")
        return found
    found = shutil.which("node")
    if not found:
        raise UsageError(
            "node 실행 파일을 찾을 수 없습니다 — Node.js 를 설치하거나 NODE=/경로/node 로 지정하세요"
        )
    return found


def node_version(node: str) -> str:
    try:
        proc = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10)
        return proc.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def print_findings(findings: list[dict]) -> None:
    for f in findings:
        loc = f"{f['path']}:{f['line']}" if f.get("line") else f["path"]
        print(f"  - {loc} — {f['message']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="PR 자동 검증 — JS 구문(node --check) · HTML 기본 무결성",
    )
    ap.add_argument("--root", default=ROOT, help="저장소 루트 (기본: 이 스크립트의 부모)")
    ap.add_argument("--node", default=os.environ.get("NODE"), help="node 실행 파일 (기본: PATH 의 node 또는 NODE 환경변수)")
    ap.add_argument("--only", choices=("all", "js", "html"), default="all", help="검사 종류 선택 (기본 all)")
    ap.add_argument("--jobs", type=int, default=0, help="node --check 병렬 워커 수 (기본 CPU 수 최대 8)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="JSON 출력")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"❌ --root 디렉터리가 없습니다: {root}", file=sys.stderr)
        return 2

    do_js = args.only in ("all", "js")
    do_html = args.only in ("all", "html")

    node = ""
    if do_js:
        try:
            node = resolve_node(args.node)
        except UsageError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2

    js_result = None
    js_failures: list[dict] = []
    html_result = None
    html_failures: list[dict] = []

    if do_js:
        js_result, js_failures = check_js(root, node, args.jobs or None)
        js_result["node"] = node_version(node)
    if do_html:
        html_result, html_failures = check_html(root)

    ok = not js_failures and not html_failures

    if args.as_json:
        print(json.dumps({"ok": ok, "root": root, "js": js_result, "html": html_result}, ensure_ascii=False))
        return 0 if ok else 1

    print("🔍 PR 자동 검증 — JS 구문 · HTML 기본 무결성 (읽기 전용)")
    print("────────────────────────────────────────────────────────────")
    if do_js:
        r = js_result
        print(
            f"[JS] node {r['node']} · 인라인 <script> {r['inline']}개 · assets/*.js {r['assets']}개 "
            f"→ {r['checked']}개 검사 "
            f"(건너뜀: JSON-LD·JSON {r['skipped_json']} · 외부 src {r['skipped_external']} · 빈 스크립트 {r['skipped_empty']})"
        )
        if r["failed"]:
            print(f"❌ JS 구문 FAIL — {r['failed']}건")
            print_findings(js_failures)
        else:
            print(f"✅ JS 구문 PASS — {r['passed']}/{r['checked']} · FAIL 0")
        print("────────────────────────────────────────────────────────────")
    if do_html:
        r = html_result
        print(
            f"[HTML] 루트 *.html {r['root_html']}개 · 핵심 공개 페이지 {r['core_pages']}개 · "
            f"<title> 확인 {r['titled']}개(소유확인 {r['allow_no_title']}개 제외) · "
            f"고객 페이지 {r['customer_pages']}개 가명 검사"
        )
        if r["failed"]:
            print(f"❌ HTML 무결성 FAIL — {r['failed']}건")
            print_findings(html_failures)
        else:
            print(f"✅ HTML 무결성 PASS — FAIL 0 (가명 하드코딩 0건)")
        print("────────────────────────────────────────────────────────────")

    parts = []
    if do_js:
        parts.append(f"JS {js_result['passed']}/{js_result['checked']}")
    if do_html:
        parts.append(f"HTML FAIL {html_result['failed']}")
    print(f"RESULT: {'PASS' if ok else 'FAIL'} — " + " · ".join(parts))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
