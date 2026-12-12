-- =============================================================================
-- 90_rollback_admin_guard.sql — 20_admin_guard 되돌리기
--
-- 언제 쓰나
--   · 껍데기(wrapper) 적용 뒤 관리자 화면 로그인·조회가 안 될 때 (즉시)
--   · 시도 제한을 잠시 끄고 작업해야 할 때
--
-- 되돌린 뒤 상태
--   · RPC 4개가 원래대로 public 에 있고, 익명 실행 권한도 원복된다(서버측 제한 없음).
--   · 기록 테이블은 남겨 둔다(다시 켤 때 이력 유지). 지우려면 맨 아래 주석 참고.
--   · 테이블 RLS 는 켜 둔 채로 둔다(2026-12-12 실DB와 동일 · beo_private 스키마라 외부 접근 없음).
--     다시 20번을 실행해도 `alter table ... enable row level security` 는 그대로라 안전하다.
--
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- =============================================================================

begin;

-- 1) 껍데기 제거 --------------------------------------------------------------
drop function if exists public.relocation_admin(text, text, jsonb);
drop function if exists public.market_admin(text, text, jsonb);
drop function if exists public.price_admin(text);
drop function if exists public.relocation_admin_update(text, jsonb);
drop function if exists public.beo_admin_check(text);

-- 2) 원본을 public 으로 복귀 --------------------------------------------------
do $$
declare r record; fn text;
begin
  for r in
    select p.proname, pg_get_function_identity_arguments(p.oid) as args
      from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
     where ns.nspname = 'beo_private'
       and p.proname in ('relocation_admin','market_admin','price_admin','relocation_admin_update')
  loop
    fn := r.proname || '(' || r.args || ')';
    execute format('alter function beo_private.%s set schema public', fn);
    -- 20번은 원래 값을 읽어 'beo_private, public, <원래 값>' 으로 바꿨다. 되돌릴 때는
    -- 원래 값인 'public, extensions, pg_temp' 로 돌린다(2026-12-11 DB 확인값).
    -- 이 DB의 원래 값이 다르다면 이 줄만 그 값으로 고쳐서 실행한다.
    execute format('alter function public.%s set search_path = public, extensions, pg_temp', fn);
    execute format('grant execute on function public.%s to public', fn);
    -- 20번이 anon/authenticated 에서도 명시적으로 회수했으므로 함께 되살린다
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('grant execute on function public.%s to anon', fn);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('grant execute on function public.%s to authenticated', fn);
    end if;
    raise notice 'restored: %', fn;
  end loop;
end $$;

-- 3) 적용 표시 제거 -----------------------------------------------------------
delete from beo_private.beo_marks where name = 'guard_v1';

notify pgrst, 'reload schema';

commit;

-- 확인: 빈 키 호출이 다시 {"ok": false, "error": "unauthorized"} 인지,
--       그리고 연속 호출해도 too_many_attempts 가 나오지 않는지(= 제한 해제).
--
-- 기록까지 지우려면(선택):
--   drop table if exists beo_private.beo_admin_attempts;
--   drop table if exists beo_private.beo_guard_config;
--   drop function if exists beo_private.beo_guard_start(text);
--   drop function if exists beo_private.beo_guard_finish(text, jsonb);
--   drop function if exists beo_private.beo_client_ip();
--   (beo_private 스키마는 30번 quote_admin 이 쓰므로 남겨 둔다)
-- =============================================================================
