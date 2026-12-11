# Supabase 보안 패치 SQL — 실행용 (브랜치 `fix/supabase-security`)

다닐 요청(`#dev #2045`)·대표 승인(`#2021`, `#2055`) 기준으로, 대시보드 SQL Editor 에서
바로 실행할 수 있는 파일만 모았습니다. **`main` 은 건드리지 않았고, 서버·DB 는 아직 아무것도
바뀌지 않았습니다.** 이 브랜치의 파일을 실행하는 사람이 실제 변경을 일으킵니다.

- 브랜치: `fix/supabase-security` (`main` `0273963` 에서 분기)
- 작성: 레이첼 · 2026-12-11

## 실행 순서 (다닐이 그대로)

| 순서 | 파일 | 무엇을 바꾸나 | 지금 실행? | 되돌리기 |
| --- | --- | --- | --- | --- |
| 0 | `00_preflight.sql` | 없음 (읽기 전용 현황 점검) | ✅ | — |
| 1 | `10_p1a_listing_lock.sql` | 익명 **목록 조회**(SELECT) 잠금 + 버킷 5MB·jpeg 제한 | ✅ (이미 실행됨) | 파일 하단 ROLLBACK |
| 1-2 | `15_upload_scope_anon_insert.sql` | 익명 **업로드(INSERT)** 를 `listing-photos` 한 칸으로 축소 | ✅ (#2048 4항 답) | 파일 하단 ROLLBACK |
| 2 | `20_admin_guard.sql` | 관리자 RPC 4개에 서버측 시도 제한(얇은 껍데기) + `beo_admin_check` | ✅ | `90_rollback_admin_guard.sql` |
| 3 | `30_quote_admin.sql` | 없는 `quote_admin` 신설 (프론트 수정 0줄) | ✅ | `drop function public.quote_admin(text,text,jsonb);` |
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
- 이 저장소는 공개 저장소입니다. 파일에 비밀 키(service_role)나 고객 정보는 넣지 않았고,
  `sb_publishable_…` 는 공홈 소스에 이미 들어 있는 공개용 키입니다. 작업이 끝나면 이 브랜치는
  지워도 됩니다(파일이 필요하면 로컬 `deliverables/` 에 원본이 있습니다).

문의는 `#dev` 로 — 레이첼.
