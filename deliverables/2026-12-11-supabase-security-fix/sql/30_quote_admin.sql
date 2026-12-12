-- =============================================================================
-- 30_quote_admin.sql — 기능 복구: 없는 RPC `quote_admin` 만들기
--
-- 왜 필요한가
--   admin.html·care-admin.html 은 메모/단계 변경을 세 경로로 시도한다.
--     ① relocation_admin + p_action "update"
--     ② relocation_admin_update(p_key, p_payload)
--     ③ quote_admin + p_action "update"      ← 서버에 함수가 없다 (404 PGRST202)
--   실제로 ③에서 404 가 나고, 결국 신규부스 견적의 메모·케어 발송 기록이
--   "그 브라우저(localStorage)"에만 남아 다른 기기·담당자에게 보이지 않는다.
--
-- 이 파일이 하는 일
--   · ③번 자리를 채우는 quote_admin(p_key, p_action, p_payload) 를 만든다.
--   · 20번과 같은 서버측 시도 제한을 함께 태운다.
--   · 접수 테이블 이름·컬럼을 DB 에서 찾아 화이트리스트로만 UPDATE 한다
--     (테이블 구조를 몰라도 되고, 없는 컬럼은 조용히 건너뛴다).
--   · 프론트엔드는 수정 불필요 — 원래 ③번을 부르도록 이미 짜여 있다.
--
-- 선행: 20_admin_guard.sql (beo_private 스키마 + 가드 + beo_private.price_admin)
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 되돌리기: drop function public.quote_admin(text,text,jsonb);
-- =============================================================================

begin;

-- 0) 선행 확인 ---------------------------------------------------------------
do $$
begin
  if to_regprocedure('beo_private.price_admin(text)') is null then
    raise exception 'beo_private.price_admin(text) 가 없습니다 — 20_admin_guard.sql 을 먼저 적용하세요';
  end if;
end $$;

create table if not exists beo_private.beo_settings (
  name       text primary key,
  value      text,
  updated_at timestamptz not null default now()
);

-- 실 DB 와 동일하게 RLS 켜기 (2026-12-11 대시보드 'Run and enable RLS' 로 적용된 상태 · 정책 0건)
--   접근은 전부 security definer(소유자 postgres) 함수 안에서 이뤄져 소유자가 RLS 를 우회한다.
alter table beo_private.beo_settings enable row level security;

-- 1) 접수 테이블 자동 탐색 ----------------------------------------------------
--    customer_name·customer_phone·memo·status·photos 를 함께 가진 public 테이블이
--    정확히 1개일 때만 자동 설정한다. 2개 이상이면 멈추고 수동 지정을 요구한다.
do $$
declare t text; n int; found text[];
begin
  if exists (select 1 from beo_private.beo_settings where name = 'quotes_table') then
    raise notice 'quotes_table 이미 설정됨: %',
      (select value from beo_private.beo_settings where name = 'quotes_table');
  else
    select array_agg(table_name) into found
      from (
        select c.table_name
          from information_schema.columns c
         where c.table_schema = 'public'
         group by c.table_name
        having count(*) filter (where c.column_name in
                 ('customer_name','customer_phone','memo','status')) = 4
           and count(*) filter (where c.column_name = 'photos') = 1
           and count(*) filter (where c.column_name = 'id') = 1
      ) s;

    n := coalesce(array_length(found, 1), 0);

    if n = 1 then
      t := found[1];
      insert into beo_private.beo_settings (name, value) values ('quotes_table', t)
      on conflict (name) do update set value = excluded.value, updated_at = now();
      raise notice 'quotes_table = public.%', t;
    else
      raise exception '접수 테이블 후보가 %개입니다(%). 00_preflight 0-7/0-8 을 보고 직접 지정하세요: insert into beo_private.beo_settings(name,value) values (''quotes_table'',''<테이블>'');',
        n, coalesce(array_to_string(found, ', '), '없음');
    end if;
  end if;

  -- id 컬럼 확인 (UPDATE ... WHERE id = ... 로 쓰기 때문)
  select value into t from beo_private.beo_settings where name = 'quotes_table';
  if not exists (
    select 1 from information_schema.columns
     where table_schema = 'public' and table_name = t and column_name = 'id'
  ) then
    raise exception 'public.% 에 id 컬럼이 없습니다 — quote_admin 은 id 로 행을 찾습니다', t;
  end if;
end $$;

-- 2) quote_admin --------------------------------------------------------------
create or replace function public.quote_admin(
  p_key text, p_action text default 'update', p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare
  v jsonb; r jsonb;
  t text;
  allowed text[];
  k text; val jsonb;
  sets text[] := '{}';
  idv text;
  n int := 0;
  raw jsonb := coalesce(p_payload, '{}'::jsonb);
begin
  -- 시도 제한 + 키 확인 (20번과 같은 가드, 같은 실패 카운터를 쓴다)
  v := beo_private.beo_guard_start('quote_admin');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;

  r := beo_private.price_admin(coalesce(p_key, ''));
  perform beo_private.beo_guard_finish('quote_admin', r);
  if not coalesce((r->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', 'unauthorized');
  end if;

  if coalesce(p_action, 'update') <> 'update' then
    return jsonb_build_object('ok', false, 'error', 'unsupported_action');
  end if;

  select value into t from beo_private.beo_settings where name = 'quotes_table';
  if t is null then
    return jsonb_build_object('ok', false, 'error', 'not_configured');
  end if;

  idv := btrim(coalesce(raw->>'id', ''));
  if idv = '' then
    return jsonb_build_object('ok', false, 'error', 'missing_id');
  end if;

  -- 화이트리스트: 실제 테이블에 있는 컬럼만 (id 제외)
  select array_agg(column_name) into allowed
    from information_schema.columns
   where table_schema = 'public' and table_name = t
     and column_name <> 'id';

  for k, val in select key, value from jsonb_each(raw) loop
    if k = 'id' then continue; end if;
    if not (k = any(coalesce(allowed, '{}'::text[]))) then
      continue;   -- 이 테이블에 없는 항목(day_cost 등)은 건너뛴다
    end if;

    if jsonb_typeof(val) = 'null' then
      sets := sets || format('%I = NULL', k);
    elsif jsonb_typeof(val) = 'number' then
      sets := sets || format('%I = %s', k, (val #>> '{}'));
    elsif jsonb_typeof(val) = 'boolean' then
      sets := sets || format('%I = %s', k, (val #>> '{}'));
    else
      sets := sets || format('%I = %L', k, (val #>> '{}'));
    end if;
  end loop;

  if coalesce(array_length(sets, 1), 0) = 0 then
    return jsonb_build_object('ok', false, 'error', 'nothing_to_update');
  end if;

  execute format('update public.%I set %s where id = %L', t, array_to_string(sets, ', '), idv);
  get diagnostics n = row_count;

  return jsonb_build_object('ok', true, 'id', idv, 'updated', n);

exception
  when others then
    -- 제약 위반(단계값 오타 등)은 프론트가 다음 경로로 넘어갈 수 있게 실패로 돌려준다.
    return jsonb_build_object('ok', false, 'error', 'server_error', 'message', sqlerrm);
end $$;

-- 3) PostgREST 스키마 캐시 갱신 ----------------------------------------------
notify pgrst, 'reload schema';

commit;

-- =============================================================================
-- 확인 (적용 후)
--
-- 1) 함수가 생겼는지: 빈 키 호출
--    curl -s -X POST "$SB/rest/v1/rpc/quote_admin" -H "apikey: $KEY" \
--      -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
--      -d '{"p_key":"","p_action":"update","p_payload":{}}'
--    기대: {"ok": false, "error": "unauthorized"}   (404 PGRST202 가 아니어야 한다)
--
-- 2) 설정 확인: select * from beo_private.beo_settings where name='quotes_table';
--
-- 3) 실사용 확인(대표 승인 후, 테스트 접수 1건에 메모 저장 → 다른 기기에서 보이는지)
--    · care-admin 에서 메모 저장 → 새로고침 후 유지 = 서버 저장 성공
--    · 브라우저 콘솔: localStorage['beo-pipeline-db-cap'] 값이 'quote_admin' 또는
--      'relocation_admin' 이면 서버 경로 성공, 'none' 이면 실패(권한·키 확인)
--
-- 주의
--   · day_cost·expense 는 접수 테이블에 컬럼이 없으면 저장되지 않는다(원가 테이블 소관).
--     필요하면 원가 저장 경로를 따로 만든다 — 이 스크립트 범위 밖.
-- =============================================================================
