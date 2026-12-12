# Supabase 보안 패치 SQL — 실행용 (브랜치 `fix/supabase-security`)

다닐 요청(`#dev #2045`)·대표 승인(`#2021`, `#2055`) 기준으로, 대시보드 SQL Editor 에서
바로 실행할 수 있는 파일만 모았습니다. **`main` 은 건드리지 않았습니다.** 이 파일들은
2026-12-11 다닐이 실제 DB에 적용·라이브 검증했고(`#dev #2148`), 아래 '실제 DB 적용 상태'에
적용 결과와 정본 차이를 정리해 두었습니다. 이 폴더는 그 적용분을 따라간 정본입니다.

- 브랜치: `fix/supabase-security` (`main` `0273963` 에서 분기)
- 작성: 레이첼 · 2026-12-11

## 실행 순서 (다닐이 그대로)

| 순서 | 파일 | 무엇을 바꾸나 | 지금 실행? | 되돌리기 |
| --- | --- | --- | --- | --- |
| 0 | `00_preflight.sql` | 없음 (읽기 전용 현황 점검) | ✅ | — |
| 1 | `10_p1a_listing_lock.sql` | 익명 **목록 조회**(SELECT) 잠금 + 버킷 5MB·jpeg 제한 | ✅ (이미 실행됨) | 파일 하단 ROLLBACK |
| 1-2 | `15_upload_scope_anon_insert.sql` | 익명 **업로드(INSERT)** 를 `listing-photos` 한 칸으로 축소 | ✅ (#2048 4항 답) | 파일 하단 ROLLBACK |
| 2 | `20_admin_guard.sql` | 관리자 RPC 4개에 서버측 시도 제한(얇은 껍데기) + `beo_admin_check` | ✅ (적용됨) | `90_rollback_admin_guard.sql` |
| 3 | `30_quote_admin.sql` | 없는 `quote_admin` 신설 (프론트 수정 0줄) | ✅ (적용됨) | `drop function public.quote_admin(text,text,jsonb);` |
| — | `90_rollback_admin_guard.sql` | 2번 되돌리기 (껍데기 제거 → 원본 public 복귀) | 비상시에만 | — |
| 보류 | `11_p1b_quote_photos_bucket.sql` | 비공개 버킷 `quote-photos` + 서명 URL | ❌ **대표가 화면 볼 때** (Edge Function 배포 뒤) | public=true 복원 |

`11_p1b` 는 이 폴더에 함께 넣었지만 **지금 실행하면 안 됩니다.** 서명 URL을 만들어 줄
Edge Function(`edge/admin-photo-url`)이 배포되기 전에 실행하면 관리자 화면의 견적 사진이
빈칸이 됩니다(순서 5 → 6 고정). 4단계(키 교체)·5~9단계도 대표님이 화면을 볼 수 있는 시간에
따로 잡습니다.

## #2048 4항 답 — 익명 업로드 정책

- `10_p1a_listing_lock.sql` 은 **SELECT(목록)만** 건드립니다. INSERT 정책은 손대지 않습니다.
- `11_p1b_quote_photos_bucket.sql` 의 업로드 정책에는 `bucket_id = 'quote-photos'` +
  접두사(`quote`·`relocation`) + `.jpg` 제한이 들어 있습니다.
- 확인해 보니 **`pg_policies` 에서 INSERT 정책의 `qual` 은 항상 NULL** 입니다(INSERT 에는
  USING 절이 없고 조건은 `with_check` 에 들어갑니다). 그래서 `qual = NULL` 만 보고
  "전 버킷 허용"이라고 단정하면 오판일 수 있습니다 — `with_check` 를 봐야 합니다.
- 그래서 `15_upload_scope_anon_insert.sql` 을 새로 만들었습니다. `with_check` 가 비었거나
  `true` 인 익명 INSERT 정책만 지우고, `listing-photos` 전용 정책 하나를 다시 만듭니다.
  이미 좁혀져 있으면 아무것도 지우지 않고 "0건" 만 알립니다(안전).
- 공홈 업로드 경로는 6개 파일 모두 `/object/listing-photos/…` 하나뿐이라(코드 확인) 축소해도
  화면 영향은 없습니다.

## 실제 DB 적용 상태 (다닐 `#dev #2148`, 2026-12-11 실행·라이브 검증 / 2026-12-12 SQL Editor 재조회)

적용 뒤 DB와 이 폴더의 정본을 대조해, 아래 항목을 이 브랜치에 반영했습니다.

| 파일 | DB 적용 결과 (2026-12-12 재조회) | 정본 반영 |
| --- | --- | --- |
| `15_upload_scope_anon_insert.sql` | `listing photos anon insert` = roles `{anon}` · with_check `(bucket_id = 'listing-photos'::text)` — 일치 | 변경 없음 |
| `20_admin_guard.sql` | ① 옮긴 원본 4개 `proconfig` = `search_path=beo_private, public, extensions, pg_temp` (원래 `public, extensions, pg_temp`) ② 가드 3개 = `search_path=beo_private` ③ 위 7개 함수 `proacl` = `{postgres=X/postgres}` (anon/authenticated 실행권 회수) ④ `beo_private` 스키마 ACL = `{postgres=UC/postgres}` ⑤ 테이블 3개 RLS on | 6번·6-2번·1-2번(RLS) 단계로 반영 |
| `30_quote_admin.sql` | `quotes_table = relocation_quotes` · `public.quote_admin(text,text,jsonb)` `search_path=public, beo_private` · `beo_settings` RLS on | 테이블 생성 직후 RLS 한 줄만 추가 |

- **`pg_catalog` 은 어느 함수에도 명시돼 있지 않습니다.** 2026-12-12 재조회 값은 위 ① 그대로이고, PostgreSQL 은 search_path 앞에 `pg_catalog` 을 자동으로 먼저 찾으므로 동작은 같습니다. 파일에 `pg_catalog` 를 넣지 마세요.
- 20번 6번 단계는 이제 search_path 를 **하드코딩하지 않고 원래 값을 읽어 보존**합니다(`beo_private, public` 앞에 붙임). DB마다 다른 확장 스키마에 수동으로 맞출 필요가 없습니다.
- `public` 껍데기 4개와 `beo_admin_check`·`quote_admin` 은 **anon 실행 권한을 회수하지 않습니다**(`proacl` NULL = PUBLIC 실행). 공홈·`admin.html` 이 publishable 키로 직접 부르는 정상 경로이고, 실제 DB에서도 anon EXECUTE 가 살아 있음을 확인했습니다(빈 키 호출 → 200 `{"ok":false,"error":"unauthorized"}`). 회수한 것은 `beo_private` 안쪽(이동한 원본·가드 함수)과 스키마 USAGE 입니다.
- **RLS**: 2026-12-11 대시보드가 "RLS 없는 테이블" 경고로 `Run and enable RLS` 로 실행해, `beo_private` 테이블 4개(`beo_marks`·`beo_admin_attempts`·`beo_guard_config`·`beo_settings`)는 RLS on · 정책 0건입니다. 함수가 전부 security definer(소유자 postgres)라 동작 영향은 없고, 정본에도 `enable row level security` 4줄을 넣어 처음 실행해도 같은 상태가 되게 했습니다.

### 남은 차이 — `10_p1a_listing_lock.sql` 의 버킷 mime

- 파일은 `allowed_mime_types = {image/jpeg}` 로 좁히게 돼 있는데, 실 DB `listing-photos` 는 **2026-12-12 기준 `{image/jpeg,image/png,image/webp}`** 입니다(5MB · public=true 유지, 목록 SELECT 잠금은 적용됨). 즉 이 한 줄만 DB에 반영되지 않았습니다.
- 이건 보안을 **좁히는** 제안이 DB에 안 들어간 상태이므로, 파일을 DB에 맞춰 느슨하게 고치지 않고 그대로 두었습니다. 어느 쪽으로 맞출지는 `#dev`(레이첼 `#2149` 재적용 제안)에서 정하면 됩니다.

## 실행 뒤 확인

```bash
SB=https://jbqilpvxdzizumjvzgvm.supabase.co
KEY=sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce   # 공개용 키(공홈 소스에 이미 있는 값)

# 1) 목록 조회는 막혀야 한다 → 400/403
curl -s -o /dev/null -w '%{http_code}\n' -X POST "$SB/storage/v1/object/list/listing-photos" \
  -H "apikey: $KEY" -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"prefix":"","limit":1}'

# 2) 공개 파일은 그대로여야 한다 → 200 (기존 /object/public/listing-photos/... 주소 하나)
# 3) 견적 폼에서 사진 1장 업로드 → 성공 (업로드만, 접수는 하지 않아도 됨)
# 4) 20번 적용 후: 빈 키로 RPC 1회 → {"ok":false,"error":"unauthorized"}
#    9회째 같은 IP → too_many_attempts (8회 실패하면 5분 잠김 — 테스트는 업무 전에)
# 5) 30번 적용 후: quote_admin 빈 키 호출이 404 가 아니라 unauthorized 여야 한다
```

## 주의

- 20번은 원본 RPC 4개의 **본문을 보지 않고** 감싸는 방식입니다. 시그니처가 다르면 아무것도
  바꾸지 않고 예외로 멈춥니다(`00_preflight` 0-5 로 먼저 확인). 전체가 한 트랜잭션이라
  중간 실패 시 전부 롤백됩니다.
- 20번 적용 뒤 관리자 로그인이 안 되면 **`90_rollback_admin_guard.sql` 즉시 실행**(1분).
- SQL 은 PostgreSQL 파서(`pglast`) 문법 검사만 통과한 상태입니다. 이 환경에는 Postgres
  서버가 없어 실제 실행 검증은 못 했습니다. 각 파일이 `BEGIN … COMMIT` 한 덩어리라
  실패하면 부분 적용 없이 롤백됩니다.
- 위 '실제 DB 적용 상태'의 항목들은 **다닐이 DB에 먼저 적용하고 라이브 검증한 결과**를 이 브랜치에
  되돌려 맞춘 것입니다(2026-12-11 적용 · 2026-12-12 재조회). 6번 단계는 이제 search_path 를
  하드코딩하지 않고 원본 값을 읽어 보존하므로, 이 파일을 처음 실행해도 적용된 DB와 같은 상태가
  됩니다(RLS 4줄 포함).
- 이 저장소는 공개 저장소입니다. 파일에 비밀 키(service_role)나 고객 정보는 넣지 않았고,
  `sb_publishable_…` 는 공홈 소스에 이미 들어 있는 공개용 키입니다. 작업이 끝나면 이 브랜치는
  지워도 됩니다(파일이 필요하면 로컬 `deliverables/` 에 원본이 있습니다).

문의는 `#dev` 로 — 레이첼.
