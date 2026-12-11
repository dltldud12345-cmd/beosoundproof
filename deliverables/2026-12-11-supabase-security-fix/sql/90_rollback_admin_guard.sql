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
    -- 20번에서 search_path 를 'beo_private, public' 으로 바꿨다. 원래 값이
    -- 'public' 이었으므로 되돌린다(00_preflight 0-5 의 config 값과 대조).
    execute format('alter function public.%s set search_path = public', fn);
    execute format('grant execute on function public.%s to public', fn);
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
