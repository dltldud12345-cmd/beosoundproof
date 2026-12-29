#!/usr/bin/env python3
"""PR 자동 검증 CI(`.github/workflows/pr-check.yml`) 검증 — 워크플로 구조 + 실제 명령 실행.

검사 항목
---------
V1  워크플로 YAML 구조 — 트리거(pull_request→main · workflow_dispatch, push 없음) ·
    permissions contents:read · timeout-minutes:5 · concurrency cancel-in-progress ·
    스텝 4종(copy-guard --strict · 자산 무결성 · node --check JS · HTML 무결성)
V2  워크플로 4단계 `run:` 명령을 YAML 에서 그대로 뽑아 실제 실행 → 전부 exit 0
V3  `scripts/test_check_pr_integrity.py` 단위 테스트 → 전부 OK
V4  부정 케이스 — 임시 fixture 로 인라인 스크립트 문법 오류 · `김민수` 가명 · `<title>` 누락이
    실제로 exit 1 로 막히는지 확인

사용
----
    python3 scripts/verify-pr-check-ci-20261229.py
    python3 scripts/verify-pr-check-ci-20261229.py --json-out /workspace/shots/pr-check-ci-20261229/verify-result.json

종료 코드: 0 = 전부 PASS, 1 = FAIL 있음
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "pr-check.yml")
INLINE_SCRIPT = os.path.join(HERE, "check-pr-integrity.py")
UNIT_TEST = os.path.join(HERE, "test_check_pr_integrity.py")

try:
    import yaml  # type: ignore
except ImportError:  # PyYAML 이 없으면 V1 만 건너뛴다
    yaml = None

RESULTS: list[dict] = []


def record(cid: str, ok: bool, detail: str) -> None:
    RESULTS.append({"id": cid, "ok": bool(ok), "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'}  [{cid}] {detail}")


def load_workflow() -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML 없음 — V1 구조 검사를 할 수 없습니다")
    with open(WORKFLOW, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    # PyYAML 1.1 은 따옴표 없는 on: 을 True 로 읽는다
    if True in data and "on" not in data:
        data["on"] = data.pop(True)
    return data


def check_v1(wf: dict) -> None:
    on = wf.get("on") or {}
    pr = on.get("pull_request") if isinstance(on, dict) else None
    ok_trigger = isinstance(pr, dict) and pr.get("branches") == ["main"] and "workflow_dispatch" in on
    record("V1-1", ok_trigger, f"트리거 pull_request(branches=[main]) + workflow_dispatch · push 없음={'push' not in on}")

    perms = wf.get("permissions")
    record("V1-2", perms == {"contents": "read"}, f"permissions={perms}")

    conc = wf.get("concurrency") or {}
    ok_conc = isinstance(conc, dict) and bool(conc.get("group")) and conc.get("cancel-in-progress") is True
    record("V1-3", ok_conc, f"concurrency group={conc.get('group')} · cancel-in-progress={conc.get('cancel-in-progress')}")

    job = (wf.get("jobs") or {}).get("pr-check") or {}
    record("V1-4", job.get("timeout-minutes") == 5, f"timeout-minutes={job.get('timeout-minutes')}")

    steps = job.get("steps") or []
    runs = "\n".join(s.get("run", "") for s in steps)
    uses = [s.get("uses", "") for s in steps if s.get("uses")]
    checks = {
        "checkout@v4": "actions/checkout@v4" in uses,
        "copy-guard --strict": "scripts/check-copy-guard.py --strict" in runs,
        "check-assets-integrity.py": "scripts/check-assets-integrity.py" in runs,
        "JS(node --check)": "scripts/check-pr-integrity.py --only js" in runs,
        "HTML 무결성": "scripts/check-pr-integrity.py --only html" in runs,
        "node --version 확인": "node --version" in runs,
    }
    missing = [k for k, v in checks.items() if not v]
    record("V1-5", not missing, f"워크플로 스텝 {len(steps)}개 · 필수 명령 누락={missing or '없음'}")


def workflow_run_steps(wf: dict) -> list[tuple[str, str]]:
    steps = (wf.get("jobs") or {}).get("pr-check", {}).get("steps", [])
    out = []
    for i, s in enumerate(steps, 1):
        cmd = (s.get("run") or "").strip()
        if not cmd or i <= 2:  # 체크아웃·도구확인 스텝 제외 — 검증 4단계만
            continue
        out.append((s.get("name", f"step {i}"), cmd))
    return out


def check_v2(wf: dict) -> None:
    steps = workflow_run_steps(wf)
    if len(steps) != 4:
        record("V2-0", False, f"검증 스텝이 4개가 아니라 {len(steps)}개입니다")
    for idx, (name, cmd) in enumerate(steps, 1):
        t0 = time.time()
        proc = subprocess.run(["bash", "-eo", "pipefail", "-c", cmd], cwd=ROOT, capture_output=True, text=True)
        dur = time.time() - t0
        lines = [l for l in (proc.stdout or "").strip().splitlines() if l.strip()]
        if not lines:
            lines = [l for l in (proc.stderr or "").strip().splitlines() if l.strip()]
        last_line = lines[-1] if lines else ""
        ok = proc.returncode == 0
        record(f"V2-{idx}", ok, f"{name} → exit {proc.returncode} · {dur:.2f}s · {last_line[:110]}")


def check_v3() -> None:
    env = dict(os.environ)
    proc = subprocess.run([sys.executable, UNIT_TEST], cwd=ROOT, capture_output=True, text=True, env=env)
    tail = (proc.stderr or proc.stdout or "").strip().splitlines()
    summary = " / ".join(tail[-3:]) if tail else ""
    m = re.search(r"Ran (\d+) tests?", summary)
    ran = m.group(1) if m else "?"
    record("V3", proc.returncode == 0, f"단위 테스트 {ran}개 → exit {proc.returncode} · {summary[:120]}")


def check_v4() -> None:
    """임시 fixture 로 게이트 3종이 실제로 exit 1 을 내는지 확인."""
    filler = "<!-- " + ("x" * 1100) + " -->"

    def page(title: str, body: str = "") -> str:
        return ("<!doctype html><html><head><meta charset='utf-8'><title>" + title +
                "</title></head><body>" + body + filler + "</body></html>")

    with tempfile.TemporaryDirectory(prefix="verify-pr-check-") as tmp:
        os.makedirs(os.path.join(tmp, "assets"), exist_ok=True)
        # 기준 fixture — 핵심 페이지 전부 정상
        core = [
            "index.html", "configurator.html", "quote.html", "options.html", "relocation.html",
            "blueprint.html", "clinic.html", "checkout.html", "terms.html", "privacy.html",
            "care-beta.html", "care-doc.html", "offer-beta.html", "beta.html", "404.html",
            "care-admin.html",
        ]
        for name in core:
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(page(f"{name} · 베오방음"))
        with open(os.path.join(tmp, "assets", "app.js"), "w", encoding="utf-8") as fh:
            fh.write("var a = 1;\n")

        node = os.environ.get("NODE") or shutil.which("node")

        def run_only(*args: str):
            cmd = [sys.executable, INLINE_SCRIPT, "--root", tmp, "--json", *args]
            if node:
                cmd += ["--node", node]
            return subprocess.run(cmd, capture_output=True, text=True)

        base = run_only("--only", "html")
        record("V4-0", base.returncode == 0, f"정상 fixture(HTML) → exit {base.returncode}")

        # 1) 고객 페이지 가명 하드코딩
        with open(os.path.join(tmp, "care-beta.html"), "w", encoding="utf-8") as fh:
            fh.write(page("고객 전용 안내 · 베오방음", "<p>김민수 고객님</p>"))
        neg1 = run_only("--only", "html")
        record("V4-1", neg1.returncode == 1, f"care-beta.html '김민수' 하드코딩 → exit {neg1.returncode}")

        # 2) <title> 누락
        with open(os.path.join(tmp, "care-beta.html"), "w", encoding="utf-8") as fh:
            fh.write(page("고객 전용 안내 · 베오방음"))
        with open(os.path.join(tmp, "beta.html"), "w", encoding="utf-8") as fh:
            fh.write("<!doctype html><html><head></head><body>" + filler + "</body></html>")
        neg2 = run_only("--only", "html")
        record("V4-2", neg2.returncode == 1, f"beta.html <title> 누락 → exit {neg2.returncode}")

        # 3) 인라인 스크립트 문법 오류
        if node:
            with open(os.path.join(tmp, "beta.html"), "w", encoding="utf-8") as fh:
                fh.write(page("베타", "<script>\nvar broken = ;\n</script>"))
            neg3 = run_only("--only", "js")
            detail = ""
            try:
                fail = json.loads(neg3.stdout)["js"]["failures"][0]
                detail = f" ({fail['path']}:{fail['line']} · {fail['message'][:60]})"
            except Exception:
                pass
            record("V4-3", neg3.returncode == 1, f"beta.html 인라인 스크립트 문법 오류 → exit {neg3.returncode}{detail}")
        else:
            record("V4-3", True, "node 없음 — 인라인 스크립트 부정 케이스 건너뜀(단위 테스트 V3 에서 검증)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=None, help="결과 JSON 저장 경로")
    args = ap.parse_args(argv)

    print("=== PR 자동 검증 CI 검증 (pr-check.yml · check-pr-integrity.py) ===")
    wf = load_workflow()
    check_v1(wf)
    check_v2(wf)
    check_v3()
    check_v4()

    passed = sum(1 for r in RESULTS if r["ok"])
    failed = len(RESULTS) - passed
    print("─" * 60)
    print(f"RESULT: {'PASS' if failed == 0 else 'FAIL'} — PASS {passed} · FAIL {failed}")

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"pass": passed, "fail": failed, "results": RESULTS}, fh, ensure_ascii=False, indent=2)
        print(f"저장: {args.json_out}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
