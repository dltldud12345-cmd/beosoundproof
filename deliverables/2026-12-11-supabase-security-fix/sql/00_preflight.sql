-- =============================================================================
-- 00_preflight.sql — 읽기 전용 점검 (데이터 변경 없음)
--
-- 목적: 아래 10~30 스크립트를 실제 DB에 맞춰 확정하기 전에, 지금 서버 상태를
--       "값이 아니라 구조"로 확인한다. 이 파일은 SELECT / RAISE NOTICE 만 쓴다.
--       (테이블·스토리지·함수 정의를 바꾸지 않는다. 실행해도 안전하다.)
--
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 결과 해석: 0-1 ~ 0-9 각 블록의 표를 그대로 캡처해 두면 10~30 확정에 쓰인다.
-- 주의: prosrc(함수 본문)는 절대 출력하지 않는다 — 관리자 키가 본문에 박혀 있을 수 있다.
-- =============================================================================

-- 0-1. 환경 -------------------------------------------------------------------
select current_database()                as db,
       current_user                      as role,
       current_setting('server_version') as pg_version,
       (select extversion from pg_extension where extname = 'pgcrypto') as pgcrypto;

-- 0-2. 스토리지 버킷 ----------------------------------------------------------
-- file_size_limit / allowed_mime_types 는 storage 버전에 따라 없을 수 있어
-- 존재하는 컬럼만 골라 출력한다.
do $$
declare cols text; r record;
begin
  select string_agg(quote_ident(column_name), ', ' order by ordinal_position)
    into cols
    from information_schema.columns
   where table_schema = 'storage' and table_name = 'buckets';

  if cols is null then
    raise notice 'storage.buckets 를 읽을 수 없습니다 (권한 확인)';
    return;
  end if;

  for r in execute format('select %s from storage.buckets order by name', cols) loop
    raise notice 'BUCKET %', row_to_json(r);
  end loop;
end $$;

-- 0-3. storage.objects 정책 ----------------------------------------------------
-- 여기서 "listing-photos" 에 걸린 SELECT 정책 이름을 확인한다 (10번에서 지울 대상).
select policyname,
       permissive,
       roles,
       cmd,
       qual,
       with_check
  from pg_policies
 where schemaname = 'storage' and tablename = 'objects'
 order by cmd, policyname;

-- 0-4. 버킷별 오브젝트 수 (파일명은 출력하지 않는다) ---------------------------
select bucket_id,
       split_part(name, '/', 1) as top_prefix,
       count(*)                 as objects,
       min(created_at)::date    as first_day,
       max(created_at)::date    as last_day
  from storage.objects
 where bucket_id in ('listing-photos', 'quote-photos')
 group by 1, 2
 order by 1, 3 desc;

-- 0-5. 관리자 RPC 인벤토리 (본문 제외, 구조와 힌트만) --------------------------
-- has_literal_key_compare = true  → 키가 함수 본문에 문자열로 박혀 있다(교체 시 본문 수정 필요)
-- mentions_key_store      = true  → admin_key / settings 같은 키 보관 테이블을 참조한다
-- calls_public_admin_fn   = true  → 다른 관리자 함수를 public. 으로 직접 부른다(래핑 시 재귀 위험)
select p.proname,
       pg_get_function_identity_arguments(p.oid) as args,
       pg_get_function_result(p.oid)             as returns,
       p.prosecdef                               as security_definer,
       pg_get_userbyid(p.proowner)               as owner,
       coalesce(array_to_string(p.proconfig, ' | '), '') as config,
       (p.prosrc ~* 'p_key\s*(=|<>|!=)\s*''')            as has_literal_key_compare,
       (p.prosrc ~* '(admin_key|app_config|app_setting|beo_setting|secret)') as mentions_key_store,
       (p.prosrc ~* 'public\.(relocation_admin|market_admin|price_admin|relocation_admin_update)\s*\(') as calls_public_admin_fn
  from pg_proc p
  join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
   and p.proname in ('relocation_admin', 'market_admin', 'price_admin',
                     'relocation_admin_update', 'relocation_submit',
                     'market_listings', 'market_create_listing',
                     'market_submit_inquiry', 'quote_admin')
 order by p.proname;

-- 0-6. anon / authenticated 의 실행 권한 --------------------------------------
select p.proname,
       has_function_privilege('anon',          p.oid, 'EXECUTE') as anon_exec,
       has_function_privilege('authenticated', p.oid, 'EXECUTE') as auth_exec
  from pg_proc p
  join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
   and p.proname in ('relocation_admin', 'market_admin', 'price_admin',
                     'relocation_admin_update', 'relocation_submit', 'quote_admin')
 order by p.proname;

-- 0-7. 접수 테이블 후보 찾기 --------------------------------------------------
-- customer_name / customer_phone / memo / status / photos 를 함께 가진 public 테이블.
select c.table_name,
       count(*) filter (where c.column_name in
             ('customer_name','customer_phone','memo','status','photos','brand')) as signal_cols,
       count(*) as total_cols
  from information_schema.columns c
 where c.table_schema = 'public'
 group by c.table_name
having count(*) filter (where c.column_name in ('customer_name','customer_phone','memo','status')) >= 4
 order by signal_cols desc, total_cols desc;

-- 0-8. 접수 테이블 컬럼 목록 (타입까지) ---------------------------------------
do $$
declare t record; cols text;
begin
  for t in
    select c.table_name
      from information_schema.columns c
     where c.table_schema = 'public'
     group by c.table_name
    having count(*) filter (where c.column_name in ('customer_name','customer_phone','memo','status')) >= 4
  loop
    select string_agg(column_name || ':' || data_type ||
                      case when is_nullable = 'NO' then '!' else '' end, ', ' order by ordinal_position)
      into cols
      from information_schema.columns
     where table_schema = 'public' and table_name = t.table_name;
    raise notice 'TABLE public.% → %', t.table_name, cols;
  end loop;
end $$;

-- 0-9. 정비 스크립트가 만드는 객체가 이미 있는지 ------------------------------
select (select count(*) from pg_namespace where nspname = 'beo_private')       as beo_private_schema,
       (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
         where n.nspname = 'beo_private')                                       as beo_private_functions,
       (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
         where n.nspname = 'public' and p.proname = 'quote_admin')              as quote_admin_exists,
       (select count(*) from storage.buckets where id = 'quote-photos')         as quote_photos_bucket;

-- 0-10. 접수 테이블 잠금 여부 -------------------------------------------------
-- 30번(quote_admin)은 SECURITY DEFINER 로 직접 UPDATE 하므로, 테이블에
-- BEFORE UPDATE 트리거나 컬럼 제약이 있으면 영향을 받는다. 구조만 확인.
select c.relname                                as table_name,
       c.relrowsecurity                          as rls_enabled,
       (select count(*) from pg_trigger tg
         where tg.tgrelid = c.oid and not tg.tgisinternal) as user_triggers
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relkind = 'r'
 order by c.relname;
