-- =============================================================================
-- 10_p1a_listing_lock.sql — P1 1단계: 익명 "목록 조회"만 잠근다
--
-- 무엇을 하나
--   1) public 버킷 listing-photos 에서 anon 이 쓰는 SELECT 정책(= 목록 조회 권한)을 지운다.
--   2) 버킷 업로드 제한을 건다(5MB, image/jpeg).
--
-- 왜 이것만으로 효과가 있나
--   · Supabase 공개 버킷은 "경로를 아는 사람"에게는 정책과 무관하게 파일을 준다.
--     (docs: 공개 버킷은 다운로드 시 access control 을 건너뛴다)
--   · 반대로 "목록(list)" 은 공개 버킷에서도 SELECT 정책이 있어야만 된다.
--     즉 SELECT 정책만 지우면 지금 열려 있는 36건 열거가 즉시 멈춘다.
--   · 공개 URL(/object/public/...)은 그대로 200 이라 화면·배포 영향이 없다.
--     → 코드 수정 0, 배포 0. 대시보드에서 이 파일만 실행하면 끝.
--
-- 남는 위험 (2단계에서 처리)
--   · 이미 URL 을 본 사람은 계속 볼 수 있다. 근본 해결은 11번(비공개 버킷 + 서명 URL).
--
-- 실행 전: 00_preflight.sql 의 0-3 결과에서 지워질 정책 이름을 확인한다.
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 되돌리기: 파일 맨 아래 ROLLBACK 참고.
-- =============================================================================

begin;

-- 1) 버킷 확인 ---------------------------------------------------------------
do $$
begin
  if not exists (select 1 from storage.buckets where id = 'listing-photos') then
    raise exception 'listing-photos 버킷이 없습니다 — 00_preflight.sql 0-2 결과를 확인하세요';
  end if;
end $$;

-- 2) 업로드 제한 (컬럼이 있는 storage 버전에서만) -----------------------------
do $$
declare has_limit boolean; has_mime boolean;
begin
  select exists (select 1 from information_schema.columns
                  where table_schema='storage' and table_name='buckets'
                    and column_name='file_size_limit') into has_limit;
  select exists (select 1 from information_schema.columns
                  where table_schema='storage' and table_name='buckets'
                    and column_name='allowed_mime_types') into has_mime;

  if has_limit then
    execute 'update storage.buckets set file_size_limit = 5242880 where id = ''listing-photos''';
    raise notice 'file_size_limit = 5MB 설정';
  else
    raise notice 'file_size_limit 컬럼 없음 — 대시보드 Storage → 버킷 설정에서 직접 제한';
  end if;

  if has_mime then
    execute 'update storage.buckets set allowed_mime_types = array[''image/jpeg''] where id = ''listing-photos''';
    raise notice 'allowed_mime_types = {image/jpeg} 설정';
  else
    raise notice 'allowed_mime_types 컬럼 없음 — 대시보드에서 직접 제한';
  end if;
end $$;

-- 3) 익명 목록을 여는 SELECT 정책 제거 ---------------------------------------
--    대상: (a) 조건에 listing-photos 가 들어간 SELECT 정책
--          (b) 조건이 true 인 전역 SELECT 정책 (이게 있으면 모든 버킷이 열린다)
do $$
declare r record; n int := 0;
begin
  for r in
    select policyname, qual
      from pg_policies
     where schemaname = 'storage'
       and tablename  = 'objects'
       and cmd        = 'SELECT'
       and ( qual ilike '%listing-photos%'
             or btrim(coalesce(qual, '')) in ('true', '(true)', '1=1') )
  loop
    execute format('drop policy %I on storage.objects', r.policyname);
    raise notice 'DROP POLICY %  (qual=%)', r.policyname, r.qual;
    n := n + 1;
  end loop;

  if n = 0 then
    raise notice '지울 SELECT 정책이 없습니다 — 0-3 결과를 확인하세요(이미 잠겼거나 조건이 다름)';
  end if;
end $$;

commit;

-- =============================================================================
-- 확인 (실행 후 반드시) — 대표/Dev 가 브라우저 주소창이 아니라 터미널에서:
--
--   SB=https://jbqilpvxdzizumjvzgvm.supabase.co
--   KEY=sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce   # 공개용 키(소스에 이미 있음)
--   curl -s -o /dev/null -w '%{http_code}\n' -X POST "$SB/storage/v1/object/list/listing-photos" \
--        -H "apikey: $KEY" -H "Authorization: Bearer $KEY" \
--        -H "Content-Type: application/json" -d '{"prefix":"","limit":1}'
--
--   기대: 400 또는 403   (정책 없음 = 목록 거부)
--   나쁨: 200            → 0-3 을 다시 보고 남은 정책을 지운다
--
--   공개 파일 URL 은 그대로여야 한다(화면 확인):
--   curl -s -o /dev/null -w '%{http_code}\n' "<기존에 쓰던 /object/public/listing-photos/... 주소>"
--   기대: 200 (이미지)   ← 이게 404/400 이면 정책을 너무 지운 것 → ROLLBACK
--
--   견적 폼에서 사진 1장 업로드가 되는지 확인(업로드만; 접수는 하지 않아도 됨).
--
-- ROLLBACK (노출 상태로 되돌림 — 권장하지 않음)
--   create policy "listing-photos anon list" on storage.objects
--     for select to anon using (bucket_id = 'listing-photos');
--   update storage.buckets set file_size_limit = null, allowed_mime_types = null
--    where id = 'listing-photos';
-- =============================================================================
