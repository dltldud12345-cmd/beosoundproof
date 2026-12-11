-- =============================================================================
-- 15_upload_scope_anon_insert.sql — 익명 업로드를 listing-photos 한 칸으로 좁힌다
--
-- 왜 필요한가 (다닐 #2048 4항 / 대표 승인 #2055)
--   · storage.objects 에 "모든 버킷에 익명 업로드"를 허용하는 INSERT 정책이 있으면
--     누구나 아무 버킷에 파일을 밀어 넣을 수 있다(용량 소진·악성 파일 적재).
--   · 공홈이 실제로 업로드하는 곳은 listing-photos 하나뿐이다(2026-12-11 코드 확인:
--     index.html 4656 · index-beta.html 4483 · quote.html 1275 · quote-beta.html 1249 ·
--     relocation.html 1093 · relocation-beta.html 983 — 전부 /object/listing-photos/…).
--     그래서 버킷을 좁혀도 화면·접수 영향은 0이다.
--
-- 먼저 읽을 것 — INSERT 정책의 조건은 qual 이 아니라 with_check 다
--   · pg_policies 에서 INSERT 정책의 qual 은 항상 NULL 이다(INSERT 에는 USING 절이 없다).
--     그래서 "qual = NULL" 만 보고 '전 버킷 허용'이라고 단정하면 오판이다.
--     with_check 가 NULL 이거나 true 일 때만 전 버킷 허용이다.
--   · 이 스크립트는 1) 현재 INSERT 정책의 with_check 를 표로 보여 주고,
--     2) 조건이 없는 것만 지우고, 3) listing-photos 전용 정책 하나를 만든 뒤
--     4) 결과를 다시 보여 준다. 이미 좁혀져 있으면 아무것도 지우지 않는다.
--
-- 실행 순서: 00 → 10 → (이 파일) → 20 → 30
-- 선행: 없음. 10번과 독립이다(10번은 SELECT/목록, 이 파일은 INSERT).
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 되돌리기: 파일 맨 아래 ROLLBACK (권장하지 않음)
-- =============================================================================

begin;

-- 0) 버킷 확인 ---------------------------------------------------------------
do $$
begin
  if not exists (select 1 from storage.buckets where id = 'listing-photos') then
    raise exception 'listing-photos 버킷이 없습니다 — 00_preflight.sql 0-2 결과를 확인하세요';
  end if;
end $$;

-- 1) 지금 INSERT 정책 (고치기 전) --------------------------------------------
select policyname,
       array_to_string(roles, ',') as roles,
       coalesce(with_check, '(없음 = 전 버킷 허용)') as with_check,
       case when with_check is null
              or btrim(with_check) in ('true', '(true)', '1=1')
            then '← 조건 없음(고칠 대상)' else '' end as note
  from pg_policies
 where schemaname = 'storage' and tablename = 'objects' and cmd = 'INSERT'
 order by policyname;

-- 2) 조건 없는 익명 INSERT 정책만 제거 ---------------------------------------
--    (service_role 전용 정책은 건드리지 않는다 — service_role 은 RLS 를 우회한다)
do $$
declare r record; n int := 0;
begin
  for r in
    select policyname,
           array_to_string(roles, ',') as roles_txt,
           coalesce(with_check, '')    as wc
      from pg_policies
     where schemaname = 'storage'
       and tablename  = 'objects'
       and cmd        = 'INSERT'
       and ( with_check is null
             or btrim(with_check) in ('true', '(true)', '1=1') )
       and array_to_string(roles, ',') ~ '(^|,)(anon|public|authenticated)(,|$)'
  loop
    execute format('drop policy %I on storage.objects', r.policyname);
    raise notice 'DROP POLICY %  (roles=%, with_check=%)', r.policyname, r.roles_txt,
                 case when r.wc = '' then '(없음)' else r.wc end;
    n := n + 1;
  end loop;

  raise notice '조건 없는 익명 INSERT 정책 제거: %건 (0건이면 이미 좁혀져 있음)', n;
end $$;

-- 3) listing-photos 전용 익명 업로드 정책 ------------------------------------
--    경로(quote/·relocation/·listings/…)는 막지 않는다 — 지금 쓰는 세 접두사가 모두
--    이 버킷 안에 있고, 접두사 제한은 2단계(11_p1b)에서 quote-photos 로 옮길 때 건다.
drop policy if exists "listing photos anon insert" on storage.objects;

create policy "listing photos anon insert"
  on storage.objects
  for insert
  to anon
  with check (bucket_id = 'listing-photos');

-- 4) 결과 확인 ---------------------------------------------------------------
select policyname,
       array_to_string(roles, ',') as roles,
       coalesce(with_check, '(없음)') as with_check
  from pg_policies
 where schemaname = 'storage' and tablename = 'objects' and cmd = 'INSERT'
 order by policyname;

commit;

-- =============================================================================
-- 확인 (실행 후)
--   1) 위 4) 표에 조건 없는 INSERT 정책이 없어야 한다.
--   2) 공개 파일은 그대로 200: 기존 /object/public/listing-photos/... 주소 1개
--   3) 견적 폼에서 사진 1장 업로드 성공 (업로드만, 접수는 하지 않아도 됨)
--   4) 다른 버킷에 익명 업로드 시도 → 400/403 이어야 정상
--
-- ROLLBACK (다시 전 버킷 허용 — 보안상 권장하지 않음)
--   drop policy if exists "listing photos anon insert" on storage.objects;
--   create policy "listing photos anon insert" on storage.objects
--     for insert to anon with check (true);
-- =============================================================================
