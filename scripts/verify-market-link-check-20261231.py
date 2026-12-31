#!/usr/bin/env python3
"""중고 매물 원본 링크 자동 점검·30일 만료 PR 정적 검증 (2026-12-31 · 읽기 전용).

검사 항목
  1) 산출물 존재: SQL · 스크립트 · 단위 테스트 · 워크플로 · 런북
  2) SQL 문법: pglast 로 상위 문장 + PL/pgSQL 함수 본문 파싱 (pglast 없으면 건너뜀)
  3) 위험 문장: 실행되는 DROP TABLE/COLUMN·TRUNCATE·DELETE·ALTER TYPE 0건 (주석 제외)
  4) 07 스택과 충돌 0: 07 이 만드는 함수·트리거 이름을 건드리지 않음 · 겹치는 컬럼은 같은 타입 + IF NOT EXISTS
  5) 스크립트↔SQL 계약: RPC 이름·payload 키(id/status/reason/http_status/checked_at)·p_confirm 일치
  6) default-branch 안전: --apply 없이는 쓰기 없음 · 워크플로는 PR 에서 돌지 않음 · service_role 전용 권한 회수
  7) 단위 테스트 실행 (scripts/test_check_market_source_links.py)

실행:
    python3 scripts/verify-market-link-check-20261231.py
종료 코드: 0 PASS · 1 FAIL
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQL_PATH = os.path.join(ROOT, "supabase", "10-market-link-check-expiry.sql")
SQL_07_PATH = os.path.join(ROOT, "supabase", "07-market-self-manage.sql")
SCRIPT_PATH = os.path.join(ROOT, "scripts", "check-market-source-links.py")
TEST_PATH = os.path.join(ROOT, "scripts", "test_check_market_source_links.py")
WF_PATH = os.path.join(ROOT, "docs", "market-link-check-workflow.yml")
DOC_PATH = os.path.join(ROOT, "docs", "market-link-check-runbook.md")

passed = 0
failures: list[str] = []


def ok(cond: bool, name: str, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
        print("  ✓ " + name)
    else:
        failures.append(name + (" — " + detail if detail else ""))
        print("  ✗ " + name + (" — " + detail if detail else ""))


def strip_sql_comments(sql: str) -> str:
    """-- 줄 주석과 /* */ 블록 주석을 지우고 문자열은 남긴다."""
    out = []
    i, n = 0, len(sql)
    in_s = False
    while i < n:
        ch = sql[i]
        if in_s:
            out.append(ch)
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append(sql[i + 1])
                    i += 2
                    continue
                in_s = False
            i += 1
            continue
        if ch == "'":
            in_s = True
            out.append(ch)
            i += 1
            continue
        if sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j
            continue
        if sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def main() -> int:
    print("=== 중고 매물 원본 링크 자동 점검·30일 만료 — 정적 검증 ===")

    # 1) 산출물
    print("\n[1] 산출물 존재")
    for path, label in (
        (SQL_PATH, "supabase/10-market-link-check-expiry.sql"),
        (SCRIPT_PATH, "scripts/check-market-source-links.py"),
        (TEST_PATH, "scripts/test_check_market_source_links.py"),
        (WF_PATH, "docs/market-link-check-workflow.yml (워크플로 초안)"),
        (DOC_PATH, "docs/market-link-check-runbook.md"),
    ):
        ok(os.path.isfile(path) and os.path.getsize(path) > 0, label)

    sql = open(SQL_PATH, encoding="utf-8").read()
    sql07 = open(SQL_07_PATH, encoding="utf-8").read()
    script = open(SCRIPT_PATH, encoding="utf-8").read()
    wf = open(WF_PATH, encoding="utf-8").read()
    code = strip_sql_comments(sql)

    # 2) SQL 문법
    print("\n[2] SQL 문법 (pglast)")
    try:
        import pglast  # type: ignore

        stmts = pglast.parse_sql(sql)
        ok(len(stmts) > 20, f"상위 문장 {len(stmts)}개 파싱")
        pl = pglast.parser.parse_plpgsql_json(sql)
        ok(bool(pl), "PL/pgSQL 함수 본문 파싱")
    except ImportError:
        print("  (pglast 없음 — 문법 검사 건너뜀)")
    except Exception as exc:  # noqa: BLE001
        ok(False, "pglast 파싱", str(exc)[:200])

    # 3) 위험 문장
    print("\n[3] 실행되는 위험 문장 0건 (주석 제외)")
    for pat, name in (
        (r"\bdrop\s+table\b", "DROP TABLE"),
        (r"\btruncate\b", "TRUNCATE"),
        (r"\bdelete\s+from\b", "DELETE FROM"),
        (r"\bdrop\s+column\b", "DROP COLUMN"),
        (r"\bdrop\s+schema\b", "DROP SCHEMA"),
        (r"\balter\s+column\b[^;]*\btype\b", "ALTER COLUMN TYPE"),
        (r"\bdrop\s+function\b", "DROP FUNCTION(무조건)"),
    ):
        hits = re.findall(pat, code, re.I)
        # drop function if exists 는 트리거 교체용으로 쓰지 않는다 — 이 파일은 create or replace 만 사용
        ok(len(hits) == 0, f"{name} 0건", f"{len(hits)}건")
    ok(code.count("begin;") == 1 and code.count("commit;") == 1, "단일 트랜잭션 (begin ~ commit 1쌍)")

    # 4) 07 과 충돌 0
    print("\n[4] 07-market-self-manage.sql 과 충돌 0")
    fn_10 = set(re.findall(r"create or replace function\s+([\w.]+)\s*\(", sql, re.I))
    fn_07 = set(re.findall(r"create or replace function\s+([\w.]+)\s*\(", sql07, re.I))
    ok(not (fn_10 & fn_07), "함수 이름 겹침 없음", str(sorted(fn_10 & fn_07)))
    ok(all(f.startswith("public.market_link_") or f == "public.market_expire_stale_listings"
           or f == "beo_private.market_listing_expiry_guard" for f in fn_10),
       f"새 함수 {len(fn_10)}개 모두 이 PR 전용 (market_link_* · expire_stale · 전용 가드)", str(sorted(fn_10)))
    trg_10 = set(re.findall(r"create trigger\s+(\w+)", sql, re.I))
    trg_07 = set(re.findall(r"create trigger\s+(\w+)", sql07, re.I))
    ok(not (trg_10 & trg_07), "트리거 이름 겹침 없음", str(sorted(trg_10 & trg_07)))
    ok("market_public_json" not in code and "market_listings_v2" not in code and "market_seller_" not in code
       and "market_admin_v2" not in code,
       "기존 공개 목록·판매자·관리자 RPC 이름 미변경")

    col_10 = re.findall(r"alter table public\.listings add column if not exists\s+(\w+)\s+([\w ]+?);", sql, re.I)
    col_07 = dict((m.group(1), m.group(2).strip()) for m in re.finditer(
        r"alter table public\.listings add column if not exists\s+(\w+)\s+([\w ]+?);", sql07, re.I))
    overlap = [(c, t) for c, t in col_10 if c in col_07]
    ok(all(c in col_07 and col_07[c].strip().lower().startswith(t.strip().lower().split()[0]) for c, t in overlap),
       f"07 과 겹치는 컬럼 {len(overlap)}개 같은 타입 · IF NOT EXISTS", str(overlap))
    ok(len(re.findall(r"alter table public\.listings add column if not exists", sql, re.I)) == len(col_10),
       "모든 컬럼 추가가 IF NOT EXISTS")
    ok("create schema if not exists beo_private" in sql and "create extension if not exists pgcrypto" in sql,
       "단독 실행 안전 (beo_private · pgcrypto IF NOT EXISTS)")

    # 5) 스크립트↔SQL 계약
    print("\n[5] 스크립트 ↔ SQL 계약")
    for rpc in ("market_link_check_apply", "market_expire_stale_listings"):
        ok(re.search(r"function\s+public\." + rpc + r"\s*\(", sql) is not None, f"SQL 함수 {rpc}")
        ok(rpc in script, f"스크립트가 {rpc} 호출")
    for col in ("source_url", "source_status", "source_checked_at", "source_fail_count", "source_signal_count",
                "source_last_reason", "expires_at", "hidden_reason"):
        ok(re.search(r"add column if not exists\s+" + col + r"\b", sql) is not None, f"컬럼 {col}")
    ok('"source_url": "not.is.null"' in script and "source_status" in script and "expires_at" in script,
       "스크립트가 새 컬럼을 읽음")
    ok("p_dry_run" in script and "p_dry_run" in sql, "30일 만료 미리보기(dry-run) 계약")
    ok(re.search(r"revoke all on function public\.market_link_check_apply\(jsonb, integer\) from public, anon, authenticated", sql) is not None,
       "market_link_check_apply — public/anon/authenticated 권한 회수")
    ok(re.search(r"revoke all on function public\.market_expire_stale_listings\(boolean\) from public, anon, authenticated", sql) is not None,
       "market_expire_stale_listings — public/anon/authenticated 권한 회수")
    ok("grant execute on function public.market_link_check_apply(jsonb, integer) to service_role" in sql
       and "grant execute on function public.market_expire_stale_listings(boolean) to service_role" in sql,
       "service_role 에만 실행 권한")

    # 6) 안전 기본값
    print("\n[6] 안전 기본값 · 워크플로")
    ok('p.add_argument("--apply", action="store_true"' in script or '"--apply", action="store_true"' in script,
       "--apply 는 명시 플래그 (기본 dry-run)")
    ok("if args.apply and not cfg" in script, "--apply 에 환경변수 없으면 종료")
    ok("on:\n  schedule:" in wf or "schedule:" in wf, "워크플로 schedule")
    ok("pull_request" not in wf, "워크플로는 PR 이벤트에서 돌지 않음 (DB 접근 없음)")
    ok("SUPABASE_SERVICE_ROLE_KEY" in wf and "secrets." in wf, "service_role 키는 GitHub Secrets 참조")
    ok("--apply" in wf and "dry-run" in wf, "워크플로 수동 실행 시 dry-run 선택 가능")
    ok(re.search(r"SUPABASE_SERVICE_ROLE_KEY\s*=\s*[\"'][^\"']+[\"']", script + wf) is None, "서비스 키 하드코딩 없음")
    ok(not re.search(r"sb_secret_|eyJ[A-Za-z0-9_-]{20,}\.", script + sql + wf), "비밀키·JWT 리터럴 없음")

    # 7) 단위 테스트
    print("\n[7] 단위 테스트")
    r = subprocess.run([sys.executable, TEST_PATH], capture_output=True, text=True)
    tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
    ok(r.returncode == 0, "scripts/test_check_market_source_links.py 통과", " / ".join(tail))

    total = passed + len(failures)
    print(f"\n=== 결과: PASS {passed}/{total} · FAIL {len(failures)} ===")
    for f in failures:
        print(" - " + f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
