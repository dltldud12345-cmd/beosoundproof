# 중고 매물 원본 링크 자동 점검 · 30일 만료 안전망 — 운영 런북

2026-12-31 · PR `feat/market-link-check-expiry-20261231` (다닐)

> **한 줄 요약** — 공홈 중고 매물에 원본 글 주소(`source_url`)를 붙여 두면, 하루 1회 원본 글을 읽어
> `판매완료`면 `거래완료`로 전환하고 `삭제됨`이 **2회 연속** 확인되면 숨긴다. 30일이 지난 매물은
> 안전망으로 자동 숨김 처리한다. 차단·타임아웃·404 는 절대 삭제로 단정하지 않는다(`unknown`).

---

## 1. 구성 파일

| 파일 | 역할 |
|---|---|
| `supabase/10-market-link-check-expiry.sql` | 컬럼·인덱스·트리거·RPC 4개 (멱등 · 한 트랜잭션). **아직 운영 DB 미적용** |
| `scripts/check-market-source-links.py` | 원본 링크 순차 점검 + dry-run/apply 실행기 (기본 dry-run) |
| `scripts/test_check_market_source_links.py` | 판정·간격·쿨다운·CLI·파일모드 만료 미리보기 단위 테스트 73개 (네트워크·DB 불필요) |
| `scripts/verify-market-link-check-20261231.py` | 정적 검증 (SQL 문법 pglast · 07 충돌 0 · 계약 · 테스트 실행) |
| `docs/market-link-check-workflow.yml` | GitHub Actions 워크플로 **초안** — 매일 03:30 KST 자동 실행 + 수동 실행(dry-run/apply 선택). GitHub App 에 workflows 권한이 없어 PR 에서 `.github/workflows/` 를 직접 고칠 수 없으므로 이 파일로 올렸습니다. 머지 후 대표가 `.github/workflows/check-market-links.yml` 로 복사해 커밋하면 켜집니다 |
| `docs/market-link-check-runbook.md` | 이 문서 |

`index.html` · `admin.html` · 기존 `07`/`09` SQL 은 **한 줄도 고치지 않았습니다.**

---

## 2. 동작 흐름

```
매일 03:30 KST (GitHub Actions) 또는 수동 실행
  └─ scripts/check-market-source-links.py --apply
       ① Supabase public.listings 에서 source_url 이 있는 active·reserved 매물을 읽음 (service_role)
       ② 한 건씩 · 순서대로 · 최소 3초 간격으로 원본 글 조회 (리다이렉트도 허용 호스트만)
       ③ 판정 → active / sold / deleted / unknown (+ 짧은 사유·근거)
       ④ RPC market_link_check_apply(p_rows, p_confirm=2) 로 반영
            · unknown → 상태 변경 없음 · source_fail_count +1
            · sold    가 2회 연속 → status = 'sold'  (공개 화면에 기존 '거래완료' 배지)
            · deleted 가 2회 연속 → status = 'hidden', hidden_reason = 'source_deleted'
       ⑤ RPC market_expire_stale_listings(p_dry_run=false)
            · expires_at ≤ now() 인 active·reserved → status = 'hidden', hidden_reason = 'expired'
```

### 30일 만료 안전망 (`expires_at`)

| 시점 | 동작 |
|---|---|
| 신규 등록·판매중 전환 | `expires_at = now() + 30일` (트리거) |
| 판매자 **✓ 판매중 확인** (`touch`) · **끌올** (`bump`) | `expires_at = now() + 30일` 연장 (트리거) |
| 숨김/거래완료에서 **다시 판매중으로 올리기** | `expires_at = now() + 30일` 연장 + 숨김 사유 초기화 |
| 원본 링크가 `active` 로 확인됨 | 만료일 **연장 안 함** — 30일은 판매자 확인으로만 연장 (원본 글이 오래 판매중으로 남는 경우까지 막기 위함) |
| `expires_at ≤ now()` | 일일 점검 때 `status='hidden'`, `hidden_reason='expired'` |

> 판매자 화면은 기존 버튼 그대로입니다. 만료로 숨겨진 매물은 「내 매물 관리」에 **숨김**으로 보이고
> **다시 판매중으로 올리기**(기존 `restore` 버튼)를 누르면 30일이 연장됩니다 — `index.html` 수정 0건.
> 다만 지금 화면에는 *만료되어 숨김*이라는 별도 안내가 없으므로(숨김과 동일하게 표시) 안내 문구·연장 버튼
> 라벨은 후속 UI 작업으로 분리했습니다.

---

## 3. 판정 규칙 (오판 0건 원칙)

| 응답 | 판정 | 비고 |
|---|---|---|
| HTTP 403 · 캡차 · 로그인 벽 · 로그인 화면 리다이렉트 | `unknown` | 절대 sold/deleted 아님 |
| HTTP 429 (요청 제한) | `unknown` | 그 사이트는 **이번 실행 10분간** 더 건드리지 않음(남은 매물 `host_cooldown`) |
| 타임아웃 · 네트워크 오류 · 응답 2.5MB 초과 | `unknown` | |
| HTTP 404 · 410 | `unknown` | **삭제로 단정하지 않음.** 단, 중고나라가 응답 본문에 `삭제된 상품입니다`를 직접 명시한 경우만 `deleted` (`--strict-404` 면 그것도 `unknown`) |
| HTTP 5xx · 그 밖의 상태 | `unknown` | |
| 허용 호스트 밖 링크(예: `daangn.com.evil.com`) | `unknown` | 요청 자체를 보내지 않음 (`host_not_allowed`) |

플랫폼별 **구조화 데이터 우선** 판정 (2026-12-31 실페이지 확인):

| 플랫폼 | `active` | `sold` | `deleted` |
|---|---|---|---|
| 당근 `daangn.com` · `www.daangn.com` | 상품 status `OnSale`·`Ongoing`·`Reserved`(예약중) | status `Sold`·`Closed` (실측: `Closed` 페이지 제목 배지가 **거래완료**) | status `Deleted` 또는 "삭제된 게시글" 표시 |
| 중고나라 `web.`·`m.`·`www.`·`joongna.com` | `productStatus` 0·1, JSON-LD `InStock`·`LimitedAvailability` | `productStatus` 2·9, `SoldOut`, 상품이 있고 "판매완료/거래완료" 표시 | **"삭제된 상품입니다"** 메시지 (`productStatus` 4) — 200·404 본문 모두 |
| 번개장터 `m.`·`www.`·`bunjang.co.kr` | JSON-LD `InStock`·`LimitedAvailability`(예약중) | JSON-LD `SoldOut`, 또는 상품이 있고 본문 "판매완료" 표시 | "삭제된 상품" 표시 |
| 네이버카페 `cafe.naver.com` | 제목이 읽히면 판매중 (보수적) | **제목에** 판매완료·거래완료·판매종료 | "삭제된 게시글" 표시 |

- `hidden`(당근 status `Hidden`)·알 수 없는 상태값·구조 변경으로 근거를 못 찾은 페이지는 모두 `unknown` — 추측하지 않습니다.
- 당근·번개장터의 삭제 글은 HTTP 404(일반 404 페이지)만 돌아옵니다 → 규칙상 `unknown` 이며 리포트에 `http_404` 로 남습니다
  (자동 숨김 없음 · 사람이 확인). 중고나라 삭제 글은 본문에 삭제 메시지가 있어 `deleted` 로 잡힙니다.

### DB 상태 전환 (RPC `market_link_check_apply`, `p_confirm` 기본 2)

| 관찰 | `source_status` | `source_fail_count` | `source_signal_count` | `listings.status` |
|---|---|---|---|---|
| `unknown` | `unknown` | +1 | 0 | **변경 없음** |
| `active` | `active` | 0 | 0 | 변경 없음 |
| `sold` 1회 | `sold` | 0 | 1 | 변경 없음 (`signal_pending`) |
| `sold` 연속 2회 | `sold` | 0 | 2 | `active/reserved/pending` → **`sold`** (`hidden_reason=NULL`) |
| `deleted` 1회 | `deleted` | 0 | 1 | 변경 없음 (`signal_pending`) |
| `deleted` 연속 2회 | `deleted` | 0 | 2 | `active/reserved/pending` → **`hidden`**, `hidden_reason='source_deleted'`, `hidden_at` 기록 |

- 연속 횟수는 **같은 신호가 이어질 때만** 늘어납니다. 중간에 `active`·`unknown` 이 한 번이라도 끼면 0으로 초기화.
- 이미 `sold`·`hidden` 인 매물은 관찰만 기록하고 상태를 다시 바꾸지 않습니다.
- 공개 목록 RPC(`market_listings`, `market_listings_v2`)는 건드리지 않았습니다 — `hidden` 은 기존 필터로 빠지고
  `sold` 는 기존 '거래완료' 배지로 그대로 보입니다. 새 컬럼은 공개 응답에 나가지 않습니다(로컬 PG 실행 검증 완료).

---

## 4. 운영 적용 — 대표 1회 단계

> 운영 DB 쓰기·머지·배포는 **대표 승인 뒤**에만 진행합니다. 이 PR 은 파일만 올려 둔 상태입니다.

### ① (아직 안 했으면) 기존 07+09 스택 먼저
`deliverables/2026-12-31-ops-sql-terms-ready/SAFE_RUN_GUIDE.md` 의 `apply_market_stack_20261231.sql` 1회 실행.

### ② `supabase/10-market-link-check-expiry.sql` 적용 (1회)
1. Supabase 프로젝트 **beo-used-market** (`jbqilpvxdzizumjvzgvm`) → 왼쪽 **SQL Editor** → **New query**
2. `supabase/10-market-link-check-expiry.sql` **파일 전체**를 붙여넣고 **Run**
3. `Success` + NOTICE `점검 — 새 컬럼 8/8 · RPC 4/4 · 인덱스 3/3 · 만료일 채워진 판매중 매물 N건` 확인
- 07 전에 실행해도 트리거가 깨지지 않지만, 순서는 **07 → 09 → 10** 을 권합니다.
- 두 번 붙여도 안전합니다(멱등).

### ③ 원본 링크(`source_url`) 등록 — 관리자만
관리자 키로 `market_link_set_source` RPC 를 호출하거나 SQL 로 직접 넣습니다(둘 다 p_key 인증 필요).

```sql
-- Supabase SQL Editor 예시 (id 는 admin 화면·아래 market_link_state 로 확인)
select public.market_link_set_source('<ADMIN_KEY>', '<매물 uuid>', 'https://www.daangn.com/articles/1313192604');
-- 링크 해제
select public.market_link_set_source('<ADMIN_KEY>', '<매물 uuid>', '');
-- 상태 목록 보기
select jsonb_pretty(public.market_link_state('<ADMIN_KEY>'));
```

`https://` + 당근·중고나라·네이버카페·번개장터 주소만 허용합니다. 링크를 바꾸면 점검 상태(연속 횟수)가 초기화됩니다.

### ④ 워크플로 켜기 (머지 후 대표 1회) + GitHub Secrets 등록
1. `docs/market-link-check-workflow.yml` 을 **`.github/workflows/check-market-links.yml`** 로 복사해 커밋합니다
   (GitHub 웹 UI → Add file → Create new file → 파일명 `.github/workflows/check-market-links.yml` → 초안 내용 붙여넣기).
   - GitHub App 토큰에는 `workflows` 권한이 없어 이 PR 은 초안 파일만 올렸습니다 — PR 의 CI(`PR 자동 검증`)에는 단위 테스트 단계도 함께
     들어가지 않았으니, 아래 「수동 검증」의 `python3 scripts/test_check_market_source_links.py` 를 한 번 돌려 확인합니다.
GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**
- `SUPABASE_URL` = `https://jbqilpvxdzizumjvzgvm.supabase.co`
- `SUPABASE_SERVICE_ROLE_KEY` = Supabase → Project Settings → API → **service_role** 키

값이 없으면 워크플로는 아무것도 바꾸지 않고 `notice` 만 남기고 끝납니다.
이 PR 을 **main 에 머지하고 ④ 의 워크플로 파일을 올린 뒤**부터 정기 실행(매일 03:30 KST)이 돌기 시작합니다.

### ⑤ 첫 실행 — 먼저 dry-run
GitHub → **Actions → 중고 매물 원본 링크 점검 → Run workflow → mode: `dry-run`**.
리포트 아티팩트(`market-link-report.json`)의 `checked` 에서 판정·사유를 확인한 뒤 `apply` 로 실행합니다.
로컬에서 미리 볼 수도 있습니다:

```bash
export SUPABASE_URL=https://jbqilpvxdzizumjvzgvm.supabase.co
export SUPABASE_SERVICE_ROLE_KEY=...        # 셸 기록·로그에 남기지 말 것
python3 scripts/check-market-source-links.py --report /tmp/market-link-report.json   # dry-run (기본)
python3 scripts/check-market-source-links.py --apply                                # 실제 반영
```

### 적용 후 검증 SQL (읽기 전용)
```sql
-- 1) 컬럼·함수·인덱스·트리거
select column_name, data_type from information_schema.columns
 where table_schema='public' and table_name='listings'
   and column_name in ('source_url','source_status','source_checked_at','source_fail_count',
                       'source_signal_count','source_last_reason','expires_at','hidden_reason')
 order by column_name;
select proname from pg_proc where pronamespace='public'::regnamespace
   and proname in ('market_link_check_apply','market_expire_stale_listings','market_link_set_source','market_link_state');
-- 2) 만료 미리보기 (변경 없음)
select jsonb_pretty(public.market_expire_stale_listings(true));
-- 3) 원본 링크·만료 상태
select jsonb_pretty(public.market_link_state('<ADMIN_KEY>'));
```

---

## 5. 수동 실행 옵션

| 옵션 | 기본 | 뜻 |
|---|---|---|
| `--apply` | 꺼짐(dry-run) | 실제 DB 반영. `SUPABASE_URL`·`SUPABASE_SERVICE_ROLE_KEY` 없으면 즉시 종료(코드 2) |
| `--listings-file a.json` | — | DB 대신 파일(`[{id,title,status,source_url}]`)로 점검 (오프라인 dry-run) |
| `--confirm N` | 2 | sold/deleted 연속 확인 횟수 (1~5) |
| `--delay 초` | 3.0 | 요청 간 최소 간격 (1초 미만 불가) |
| `--timeout 초` | 10 | 요청 1건 제한 시간 |
| `--limit N` | 100 | DB 에서 읽을 최대 건수 |
| `--status active,reserved` | active,reserved | DB 에서 읽을 매물 상태 |
| `--strict-404` | 꺼짐 | 404·410 은 본문 삭제 문구가 있어도 모두 unknown |
| `--skip-expiry` | 꺼짐 | 30일 만료 처리 생략 |
| `--report 경로` | — | 결과 JSON 리포트 저장 |

### 수동 검증 (머지·배포 전후 언제든 · 네트워크·DB 불필요)

```bash
python3 scripts/test_check_market_source_links.py -v      # 판정·간격·쿨다운·CLI 단위 테스트 73개
python3 scripts/verify-market-link-check-20261231.py     # pglast 문법 · 위험 문장 0 · 07 충돌 0 · 계약 · 권한 · 테스트
```

---

## 6. 롤백

```sql
-- supabase/10-market-link-check-expiry.sql 맨 아래 [ROLLBACK] 블록 참고 (트리거·함수·인덱스·제약 제거)
-- 컬럼은 남겨도 무해합니다(기존 RPC·화면은 읽지 않음). 지우려면 같은 블록의 주석을 풀어 실행.
```
GitHub Secrets 삭제 또는 워크플로 파일 되돌리기로 자동 실행만 멈출 수도 있습니다.

---

## 7. 한계 · 후속 작업 (이번 PR 범위 밖)

1. **원본 링크 입력 UI** — 지금은 관리자 RPC/SQL 로 넣습니다. `admin.html` 매물 카드에 "원본 링크" 칸·상태 배지
   (판매중 확인 시각·연속 신호·만료일)를 붙이는 후속 PR 이 필요합니다. (`admin.html` 은 이번 PR 에서 수정 0)
2. **만료·삭제 숨김 안내** — 판매자 「내 매물 관리」에서 숨김 사유가 보이지 않습니다(기존 숨김과 동일).
   `hidden_reason='expired'` 면 "30일 만료 — 다시 올리기" 라벨을 보여 주는 후속 UI.
3. **당근·번개장터 삭제 글** — 두 플랫폼은 삭제 시 일반 404만 돌아와 규칙상 자동 숨김이 되지 않습니다(`unknown`).
   리포트 `http_404` 목록을 보고 관리자가 판단하거나, 나중에 "404가 3일 연속이면 숨김" 같은 별도 규칙을
   대표 승인으로 추가할 수 있습니다. **오삭제 0건을 우선한 의도적 보수 설정입니다.**
4. **네이버카페** — 상품 상태 필드가 없어 제목 기준으로만 sold 를 판정합니다(보수적).
5. 07 적용 전에는 판매자 `touch`/`bump` 연장이 동작하지 않습니다(트리거가 깨지지 않고 건너뜀). 07 적용 후부터 동작.

---

## 8. 검증 기록 (2026-12-31 · 이 PR)

| 항목 | 결과 |
|---|---|
| 단위 테스트 `scripts/test_check_market_source_links.py` | **73/73 PASS** (active·reserved·sold·deleted·404·429·403·timeout·차단·리다이렉트·간격·쿨다운·CLI·apply 게이트) |
| 실페이지 판정 (저장 URL 59건에 실제 조회 · 간격 1.2초) | 당근 21건: active 13 · sold 4(`Closed`=거래완료 확인) · unknown 4(404) / 중고나라·번개장터 38건: active 30 · sold 1 · deleted 2 · unknown 5 |
| SQL 문법 (pglast) | 상위 문장 41개 + PL/pgSQL 함수 5개 본문 파싱 OK |
| 정적 검증 `scripts/verify-market-link-check-20261231.py` | **48/48 PASS** |
| 로컬 PostgreSQL 16.2 실제 실행 | **128/128 PASS** — 10 단독 DB · 07+09 뒤 DB 두 곳 모두 (멱등 2회 실행 · 컬럼·인덱스·트리거·권한 · unknown 반복에도 active 유지 · sold/deleted 2회 연속 전환 · 중간 unknown 시 초기화 · confirm=1 · 30일 만료 dry/apply · 되살리기 연장 · manual 사유 · CHECK · 관리자 RPC · 07 `market_listings_v2` 숨김 제외·sold 포함·source 컬럼 비노출·booth_type 유지) |
| 07·09 와 충돌 | 함수·트리거 이름 겹침 0 · 겹치는 컬럼 2개(`hidden_at`·`updated_at`) 같은 타입 IF NOT EXISTS · 기존 RPC 본문 미변경 |
