-- =============================================================================
-- 11_p1b_quote_photos_bucket.sql — P1 2단계: 견적·이전설치 사진을 비공개 버킷으로 분리
--
-- 전제: 이 스크립트는 "서명 URL을 만들어 줄 경로"가 먼저 준비된 뒤에 실행한다.
--       (edge/admin-photo-url 배포 완료 + 20번·30번 SQL 적용 완료)
--       순서를 지키지 않으면 관리자 화면의 사진이 빈칸이 된다.
--
-- 이 파일이 하는 일
--   · quote-photos 버킷을 비공개(public = false)로 만든다.
--   · 익명(anon)에게는 "업로드(INSERT)"만 허용한다 — 읽기·목록·수정·삭제는 전부 금지.
--   · 업로드 경로를 quote/ · relocation/ 두 접두사로 제한하고 .jpg 만 허용한다.
--   · 5MB 제한.
--
-- 설계 근거 (Supabase docs)
--   · 비공개 버킷은 다운로드도 RLS 를 탄다. anon 에게 SELECT 정책을 주지 않으면
--     목록도, 원본 열람도, 서명 URL 발급도 불가능하다.
--   · 비밀 키(service_role)로 만든 요청은 정책을 건너뛴다 → Edge Function 이
--     서명 URL을 만들어 관리자 화면에만 내려 준다.
--   · 업로드만 INSERT 정책으로 열어 두면, 견적 폼(비로그인 고객)은 지금처럼 올릴 수 있다.
--     올린 사람도 다시 읽지는 못한다(고객 화면은 업로드 직후 로컬 미리보기만 쓴다 — 코드 확인됨).
--
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 되돌리기: 이 버킷을 지우면 안 된다(사진이 들어간 뒤). 되돌리려면 public=true 로 바꾸고
--           anon SELECT 정책을 다시 만든다 — 단, 그 순간 다시 전체 공개가 된다.
-- =============================================================================

begin;

-- 1) 버킷 생성/설정 -----------------------------------------------------------
insert into storage.buckets (id, name, public)
values ('quote-photos', 'quote-photos', false)
on conflict (id) do nothing;

do $$
declare has_limit boolean; has_mime boolean;
begin
  select exists (select 1 from information_schema.columns
                  where table_schema='storage' and table_name='buckets'
                    and column_name='file_size_limit') into has_limit;
  select exists (select 1 from information_schema.columns
                  where table_schema='storage' and table_name='buckets'
                    and column_name='allowed_mime_types') into has_mime;

  execute 'update storage.buckets set public = false where id = ''quote-photos''';

  if has_limit then
    execute 'update storage.buckets set file_size_limit = 5242880 where id = ''quote-photos''';
  end if;
  if has_mime then
    execute 'update storage.buckets set allowed_mime_types = array[''image/jpeg''] where id = ''quote-photos''';
  end if;
  raise notice 'quote-photos: private, 5MB, image/jpeg';
end $$;

-- 2) 익명 업로드만 허용 -------------------------------------------------------
drop policy if exists "quote-photos anon upload" on storage.objects;

create policy "quote-photos anon upload"
  on storage.objects
  for insert
  to anon
  with check (
    bucket_id = 'quote-photos'
    and (storage.foldername(name))[1] in ('quote', 'relocation')
    and lower(storage.extension(name)) = 'jpg'
  );

-- 3) 이 버킷에 붙은 읽기/목록/수정/삭제 정책은 전부 제거 ----------------------
do $$
declare r record; n int := 0;
begin
  for r in
    select policyname, cmd
      from pg_policies
     where schemaname = 'storage'
       and tablename  = 'objects'
       and cmd in ('SELECT', 'UPDATE', 'DELETE', 'ALL')
       and coalesce(qual, '') ilike '%quote-photos%'
  loop
    execute format('drop policy %I on storage.objects', r.policyname);
    raise notice 'DROP % POLICY %', r.cmd, r.policyname;
    n := n + 1;
  end loop;
  raise notice 'quote-photos 읽기/수정/삭제 정책 제거: %건', n;
end $$;

-- 4) 남은 정책 확인용 뷰 ------------------------------------------------------
select policyname, cmd, roles, qual, with_check
  from pg_policies
 where schemaname = 'storage' and tablename = 'objects'
   and (coalesce(qual, '') ilike '%quote-photos%' or coalesce(with_check, '') ilike '%quote-photos%')
 order by cmd;

commit;

-- =============================================================================
-- 확인 방법 (적용 후)
--
-- 1) 익명 목록은 실패해야 한다:
--    curl -s -o /dev/null -w '%{http_code}\n' -X POST "$SB/storage/v1/object/list/quote-photos" \
--      -H "apikey: $KEY" -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
--      -d '{"prefix":"quote/","limit":1}'          → 기대 400/403
--
-- 2) 익명 업로드는 성공해야 한다(작은 테스트 jpg 로 1회):
--    curl -s -X POST "$SB/storage/v1/object/quote-photos/quote/2026/_selftest.jpg" \
--      -H "apikey: $KEY" -H "Authorization: Bearer $KEY" -H "Content-Type: image/jpeg" \
--      --data-binary @tiny.jpg                      → 기대 200 {"Key":"quote/2026/_selftest.jpg"}
--    ※ 테스트 파일은 확인 후 service_role 로 지운다(대시보드 Storage 에서 삭제).
--
-- 3) 익명 원본 열람은 실패해야 한다:
--    curl -s -o /dev/null -w '%{http_code}\n' "$SB/storage/v1/object/public/quote-photos/quote/2026/_selftest.jpg"
--    → 기대 400 (비공개 버킷은 public 경로로 안 준다)
-- =============================================================================

-- =============================================================================
-- [3단계 · 마이그레이션이 끝난 뒤에만] listing-photos 의 익명 업로드 구역 줄이기
--
-- 프론트 수정(quote.html·relocation.html …)이 배포되어 새 사진이 모두 quote-photos 로
-- 올라가고, scripts/migrate_quote_photos.mjs 로 기존 36건이 옮겨진 **뒤에** 실행한다.
-- 그 전에 실행하면 지금 견적 폼의 사진 업로드가 막힌다(경로가 아직 listing-photos/quote/…).
--
-- begin;
-- drop policy if exists "listing-photos anon upload listings only" on storage.objects;
-- create policy "listing-photos anon upload listings only"
--   on storage.objects as restrictive for insert to anon
--   with check (name like 'listings/%' and lower(storage.extension(name)) = 'jpg');
-- commit;
--
-- 확인: 견적 폼(quote.html)에서 사진 업로드 → 200 이어야 하고,
--       경로가 listing-photos/quote/… 로는 더 이상 올라가지 않아야 한다.
-- =============================================================================
