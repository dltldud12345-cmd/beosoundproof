-- =============================================================================
-- 20_admin_guard.sql — P2: 관리자 키 "서버 측" 시도 제한
--
-- 지금 상태 (2026-12-11 확인)
--   · 5회/60초 잠금은 브라우저 localStorage 에만 있다(beo-gate-key). 스크립트로
--     RPC 를 직접 때리면 잠금이 없어 무제한 대입이 가능하다.
--   · 관리자 키 하나로 고객 전체 목록·상태 변경·삭제가 가능하므로, 이 키의 강도가
--     곧 전체 보안 수준이다.
--
-- 이 파일이 하는 일 (함수 본문을 몰라도 되는 방식)
--   1) beo_private 스키마에 시도 기록 테이블 + 판정 함수를 만든다.
--   2) 기존 관리자 RPC 4개를 beo_private 로 옮기고(코드는 그대로), public 에는
--      "판정 → 원본 호출 → 기록" 만 하는 얇은 껍데기(wrapper)를 같은 이름으로 만든다.
--   3) 껍데기가 원본보다 먼저 실행되므로, 어떤 경로로 때려도 서버가 시도 횟수를 센다.
--   4) Edge Function 이 쓸 수 있는 beo_admin_check(p_key) 를 추가한다(성공/실패만 반환).
--   5) beo_private 스키마와 그 안의 함수(이동한 원본 4개 + 가드 3개)는 anon·authenticated
--      실행 권한을 회수한다. public 껍데기 4개와 beo_admin_check 는 회수하지 않는다 —
--      공홈·admin.html 이 publishable(anon) 키로 직접 부르는 정상 경로이기 때문이다.
--
-- 안전장치
--   · 원본 4개 함수의 인자 시그니처가 예상과 다르면 아무것도 바꾸지 않고 예외로 멈춘다.
--   · 원본이 public.xxx(...) 를 직접 부르는 구조면(재귀 위험) 예외로 멈춘다.
--   · 전체가 한 트랜잭션이라 중간 실패 시 롤백된다.
--   · 이미 적용된 경우(beo_marks) 다시 실행하면 멈춘다 → 90_rollback 먼저.
--
-- 선행: 00_preflight.sql 0-5 결과에서 아래를 확인
--   · relocation_admin(p_key text, p_action text, p_payload jsonb)
--   · market_admin(p_key text, p_action text, p_payload jsonb)
--   · price_admin(p_key text)
--   · relocation_admin_update(p_key text, p_payload jsonb)
--   · calls_public_admin_fn = false
--   · config 컬럼(검색경로)은 6번 단계가 원래 값을 읽어 그대로 보존하므로 수동 보정이 필요 없다.
--     앞에 beo_private, public 만 붙는다.
--     예) 원래 'public, extensions, pg_temp' → 'beo_private, public, extensions, pg_temp'
--     (2026-12-11 실제 DB 값 = 'public, extensions, pg_temp'. pgcrypto·uuid-ossp 가
--      extensions 스키마에 있어 이 값을 빼면 원본이 확장 함수를 못 찾는다.)
--
-- 실 DB 적용 상태 (2026-12-11 적용 · 2026-12-12 SQL Editor 에서 재조회해 확인)
--   · 옮긴 원본 4개  proconfig = 'search_path=beo_private, public, extensions, pg_temp'
--     (pg_catalog 은 명시돼 있지 않다 — PostgreSQL 이 항상 앞에서 찾는 내장 동작일 뿐)
--   · 가드 3개      proconfig = 'search_path=beo_private'
--   · 위 7개 함수    proacl  = {postgres=X/postgres} → anon·authenticated·public 실행권 없음
--   · public 껍데기 4개 + beo_admin_check : proacl NULL(= PUBLIC 실행) — 프론트가 anon 키로 부르는 정상 경로
--   · beo_private 스키마 ACL = {postgres=UC/postgres}, anon/authenticated USAGE 없음
--   · 테이블 3개(beo_marks·beo_admin_attempts·beo_guard_config) RLS on · 정책 0건 (아래 1-2 단계)
--   → 이 파일을 처음 실행해도 위와 같은 상태가 되도록 맞춰 두었다.
--
-- 실행 위치: Supabase 대시보드 → SQL Editor (postgres 롤)
-- 되돌리기: 90_rollback_admin_guard.sql
-- =============================================================================

begin;

-- 0) 이미 적용됐는지 ----------------------------------------------------------
create schema if not exists beo_private;
revoke all on schema beo_private from public;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on schema beo_private from anon';
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'revoke all on schema beo_private from authenticated';
  end if;
end $$;

create table if not exists beo_private.beo_marks (
  name       text primary key,
  applied_at timestamptz not null default now()
);

do $$
begin
  if exists (select 1 from beo_private.beo_marks where name = 'guard_v1') then
    raise exception '20_admin_guard 는 이미 적용되었습니다. 다시 하려면 90_rollback_admin_guard.sql 을 먼저 실행하세요';
  end if;
end $$;

-- 1) 시도 기록 + 설정 ---------------------------------------------------------
create table if not exists beo_private.beo_admin_attempts (
  id    bigserial primary key,
  at    timestamptz not null default now(),
  ip    text,
  scope text not null,
  ok    boolean not null
);
create index if not exists beo_admin_attempts_at_idx    on beo_private.beo_admin_attempts (at desc);
create index if not exists beo_admin_attempts_ip_at_idx on beo_private.beo_admin_attempts (ip, at desc);

create table if not exists beo_private.beo_guard_config (
  id                 boolean primary key default true check (id),
  window_sec         int not null default 300,   -- 이 시간 안의 실패를 센다
  max_fail_per_ip    int not null default 8,     -- 같은 IP 실패 허용치
  global_window_sec  int not null default 300,
  max_fail_global    int not null default 60,    -- 전체(모든 IP) 실패 허용치 — 분산 공격 대비
  retry_sec          int not null default 300,   -- 잠겼을 때 안내할 대기 시간
  fail_delay_ms      int not null default 400,   -- 실패 시 지연(ms) — 자동화 대입 속도 저하
  retention_hours    int not null default 24     -- 기록 보존(개인정보 최소화)
);
insert into beo_private.beo_guard_config default values on conflict do nothing;

-- 1-2) RLS 켜기 ----------------------------------------------------------------
--   2026-12-11 대시보드가 "RLS 없는 테이블" 경고를 띄워 'Run and enable RLS' 로 실행했고,
--   실 DB 의 세 테이블은 RLS on · 정책 0건 상태다. 파일을 처음 실행해도 같은 상태가 되게 맞춘다.
--   (beo_private 스키마는 USAGE 자체가 회수돼 있고, 함수는 전부 security definer(소유자 postgres)라
--    테이블 소유자가 RLS 를 우회하므로 동작 영향은 없다 — 2026-12-12 라이브 확인.)
alter table beo_private.beo_marks          enable row level security;
alter table beo_private.beo_admin_attempts enable row level security;
alter table beo_private.beo_guard_config   enable row level security;

-- 2) 클라이언트 IP (프록시가 붙인 마지막 값 = 실제 접속 IP) -------------------
create or replace function beo_private.beo_client_ip()
returns text
language plpgsql
stable
security definer
set search_path = beo_private
as $$
declare h json; v text;
begin
  begin
    h := current_setting('request.headers', true)::json;
  exception when others then
    h := null;
  end;

  if h is not null then
    v := coalesce(h->>'x-forwarded-for', h->>'cf-connecting-ip', h->>'x-real-ip');
  end if;
  if v is null or btrim(v) = '' then
    return 'unknown';
  end if;

  -- "client, real" 형태이면 마지막(신뢰 구간이 붙인) 값을 쓴다
  v := btrim((string_to_array(v, ','))[array_length(string_to_array(v, ','), 1)]);
  return left(v, 64);
end $$;

-- 3) 판정: 호출 전 -----------------------------------------------------------
create or replace function beo_private.beo_guard_start(p_scope text)
returns jsonb
language plpgsql
security definer
set search_path = beo_private
as $$
declare c beo_private.beo_guard_config; v_ip text; f int; g int;
begin
  select * into c from beo_private.beo_guard_config;
  v_ip := beo_private.beo_client_ip();

  select count(*) into f
    from beo_private.beo_admin_attempts
   where not ok and ip = v_ip
     and at > now() - make_interval(secs => c.window_sec);

  select count(*) into g
    from beo_private.beo_admin_attempts
   where not ok
     and at > now() - make_interval(secs => c.global_window_sec);

  if f >= c.max_fail_per_ip or g >= c.max_fail_global then
    perform pg_sleep(c.fail_delay_ms / 1000.0);
    return jsonb_build_object(
      'ok', false,
      'error', 'too_many_attempts',
      'retry_after', c.retry_sec,
      'scope', p_scope,
      'reason', case when g >= c.max_fail_global then 'global' else 'ip' end
    );
  end if;

  return jsonb_build_object('ok', true, 'ip', v_ip);
end $$;

-- 4) 판정: 호출 후 (unauthorized 만 실패로 센다) -----------------------------
create or replace function beo_private.beo_guard_finish(p_scope text, p_res jsonb)
returns void
language plpgsql
security definer
set search_path = beo_private
as $$
declare c beo_private.beo_guard_config; v_ip text; v_ok boolean;
begin
  select * into c from beo_private.beo_guard_config;
  v_ip := beo_private.beo_client_ip();

  -- 키가 틀렸을 때만 실패. 그 밖의 오류(잘못된 단계값 등)는 "인증은 통과"로 본다.
  -- 반환값이 null 이어도 실패로 세지 않는다(null <> 'unauthorized' 는 null 이라 위험).
  v_ok := coalesce((coalesce(p_res->>'error', '') <> 'unauthorized'), true);

  insert into beo_private.beo_admin_attempts (ip, scope, ok) values (v_ip, coalesce(p_scope, '-'), v_ok);

  if v_ok then
    delete from beo_private.beo_admin_attempts where ip = v_ip and not ok;
  else
    perform pg_sleep(c.fail_delay_ms / 1000.0);
  end if;

  if random() < 0.02 then
    delete from beo_private.beo_admin_attempts where at < now() - make_interval(hours => c.retention_hours);
  end if;
end $$;

-- 5) 안전 점검: 원본 4개가 public 에 있고 시그니처가 예상과 같은지 --------------
do $$
declare exp record; n int;
begin
  for exp in
    select * from (values
      ('relocation_admin',      'p_key text, p_action text, p_payload jsonb'),
      ('market_admin',          'p_key text, p_action text, p_payload jsonb'),
      ('price_admin',           'p_key text'),
      ('relocation_admin_update','p_key text, p_payload jsonb')
    ) as t(fn, sig)
  loop
    select count(*) into n
      from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
     where ns.nspname = 'public'
       and p.proname = exp.fn
       and pg_get_function_identity_arguments(p.oid) = exp.sig;

    if n <> 1 then
      raise exception '시그니처 불일치: public.%(%) 가 정확히 1개가 아닙니다(%). 00_preflight 0-5 결과를 확인하고 이 스크립트를 그 시그니처에 맞춰 고친 뒤 다시 실행하세요.',
        exp.fn, exp.sig, n;
    end if;

    if exists (
      select 1 from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
       where ns.nspname = 'public' and p.proname = exp.fn
         and p.prosrc ~* 'public\.(relocation_admin|market_admin|price_admin|relocation_admin_update)\s*\('
    ) then
      raise exception 'public.%(%) 본문이 public.<관리자함수>(...) 를 직접 호출합니다 — 껍데기와 재귀할 수 있어 중단합니다(00_preflight 0-5 calls_public_admin_fn).', exp.fn, exp.sig;
    end if;
  end loop;
  raise notice '시그니처 확인 완료 — 이동을 시작합니다';
end $$;

-- 6) 원본을 beo_private 로 이동 + 권한 회수 -----------------------------------
--    search_path 는 원래 값을 읽어 그대로 뒤에 붙인다(하드코딩하지 않는다).
--    앞에 beo_private, public 을 두는 이유: ① 원본이 public 테이블을 그대로 찾고
--    ② 같은 이름 호출이 껍데기로 되돌아가지 않게 하기 위해서다.
--    2026-12-11 이 DB의 실제 값은 'public, extensions, pg_temp' 였다.
do $$
declare r record; fn text; sp text; rest text; new_path text;
begin
  for r in
    select p.proname, pg_get_function_identity_arguments(p.oid) as args, p.proconfig
      from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
     where ns.nspname = 'public'
       and p.proname in ('relocation_admin','market_admin','price_admin','relocation_admin_update')
  loop
    fn := r.proname || '(' || r.args || ')';

    -- 지금 함수에 걸린 search_path (없거나 빈 값이면 2026-12-11 DB 기본값으로 본다)
    sp := null;
    if r.proconfig is not null then
      select replace(c, 'search_path=', '') into sp
        from unnest(r.proconfig) as c
       where c like 'search_path=%'
       limit 1;
    end if;
    if sp is null or btrim(sp) in ('', '""') then
      rest := 'public, extensions, pg_temp';
    else
      rest := btrim(sp);
    end if;
    -- 새 목록 앞에 public 이 이미 있으므로 원래 값의 맨 앞 public 은 떼어 낸다
    --   'public, extensions, pg_temp' → 'extensions, pg_temp'
    --   'public'                     → ''
    if rest like 'public,%' then
      rest := btrim(substr(rest, 8));
    elsif rest = 'public' then
      rest := '';
    end if;
    if rest = '' then
      new_path := 'beo_private, public';
    else
      new_path := 'beo_private, public, ' || rest;
    end if;

    execute format('alter function public.%s set schema beo_private', fn);
    -- 원본 안에서 같은 이름을 부를 때 껍데기로 가지 않도록 검색경로를 고정
    execute format('alter function beo_private.%s set search_path = %s', fn, new_path);
    execute format('revoke all on function beo_private.%s from public', fn);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on function beo_private.%s from anon', fn);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on function beo_private.%s from authenticated', fn);
    end if;
    raise notice 'moved + locked: %  (search_path = %)', fn, new_path;
  end loop;
end $$;

-- 6-2) beo_private 함수 전체(원본 4 + 가드 3) 권한 회수 -------------------------
--   · 0단계에서 스키마 USAGE 를 이미 회수했지만(실제 DB 상태와 같다), 함수 EXECUTE 도
--     명시적으로 회수해 둔다 — 나중에 스키마 USAGE 를 되살려도 함수가 바로 열리지 않게.
--   · public 껍데기 4개와 beo_admin_check 는 여기서 건드리지 않는다.
--     (2026-12-11 라이브 확인: anon 키로 public.relocation_admin 빈 키 호출 → 200
--      {"ok":false,"error":"unauthorized"} — 즉 anon EXECUTE 는 살아 있어야 정상이다.)
do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as sig
      from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
     where ns.nspname = 'beo_private'
  loop
    execute format('revoke all on function %s from public', r.sig);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on function %s from anon', r.sig);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on function %s from authenticated', r.sig);
    end if;
  end loop;
  raise notice 'beo_private 함수 EXECUTE 회수 완료 (public/anon/authenticated) — 스키마 USAGE 도 회수 상태';
end $$;

-- 7) 껍데기(wrapper) — public 이름은 그대로라 프론트엔드는 수정 불필요 ---------
create or replace function public.relocation_admin(
  p_key text, p_action text default 'list', p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('relocation_admin');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
  r := beo_private.relocation_admin(p_key, p_action, p_payload);
  perform beo_private.beo_guard_finish('relocation_admin', r);
  return r;
end $$;

create or replace function public.market_admin(
  p_key text, p_action text default 'list', p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('market_admin');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
  r := beo_private.market_admin(p_key, p_action, p_payload);
  perform beo_private.beo_guard_finish('market_admin', r);
  return r;
end $$;

create or replace function public.price_admin(p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('price_admin');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
  r := beo_private.price_admin(p_key);
  perform beo_private.beo_guard_finish('price_admin', r);
  return r;
end $$;

create or replace function public.relocation_admin_update(
  p_key text, p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('relocation_admin_update');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
  r := beo_private.relocation_admin_update(p_key, p_payload);
  perform beo_private.beo_guard_finish('relocation_admin_update', r);
  return r;
end $$;

-- 8) Edge Function 용 확인 함수 (성공/실패만 반환, 원가·고객정보 없음) ---------
create or replace function public.beo_admin_check(p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('admin_check');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;

  r := beo_private.price_admin(coalesce(p_key, ''));
  perform beo_private.beo_guard_finish('admin_check', r);

  if coalesce((r->>'ok')::boolean, false) then
    return jsonb_build_object('ok', true);
  end if;
  return jsonb_build_object('ok', false, 'error', coalesce(r->>'error', 'unauthorized'));
end $$;

-- 9) 표시 + PostgREST 스키마 캐시 갱신 ---------------------------------------
insert into beo_private.beo_marks (name) values ('guard_v1') on conflict do nothing;

notify pgrst, 'reload schema';

commit;

-- =============================================================================
-- 확인 (적용 후)
--
-- 1) 빈 키로 1회 — 정상 응답이어야 한다(껍데기 정상 동작):
--    curl -s -X POST "$SB/rest/v1/rpc/relocation_admin" -H "apikey: $KEY" \
--      -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
--      -d '{"p_key":"","p_action":"list"}'
--    기대: {"ok": false, "error": "unauthorized"}
--
-- 2) 위 호출을 9번 반복하면(같은 IP) 그다음부터:
--    기대: {"ok": false, "error": "too_many_attempts", "retry_after": 300, ...}
--    → 브라우저에서 대표 키를 넣어도 잠깐 막힌다. 5분 뒤(또는 아래로 초기화) 풀린다.
--    ※ 테스트는 대표 승인 하에, 실제 업무 시간 전에 한다. 테스트 뒤 초기화:
--       delete from beo_private.beo_admin_attempts where scope <> 'x';
--
-- 3) 정상 키로 로그인 → 관리자 화면이 여전히 열리는지(껍데기가 원본을 잘 부르는지).
--    실패하면 즉시 90_rollback_admin_guard.sql.
--
-- 4) 기록 확인(값은 IP 뿐, 고객정보 없음):
--    select scope, ok, count(*) from beo_private.beo_admin_attempts
--     group by 1,2 order by 3 desc;
--
-- 5) 권한 확인 — beo_private 안의 함수는 anon/authenticated 실행 불가여야 한다:
--    select p.oid::regprocedure as fn, r.rolname,
--           has_function_privilege(r.rolname, p.oid, 'EXECUTE') as can_exec
--      from pg_proc p join pg_namespace ns on ns.oid = p.pronamespace
--      cross join (values ('anon'), ('authenticated')) as r(rolname)
--     where ns.nspname = 'beo_private'
--     order by 1, 2;                       → can_exec 전부 false
--    같은 방식으로 public 껍데기는 anon = true 여야 한다(프론트가 쓰는 경로):
--    select has_function_privilege('anon', 'public.relocation_admin(text,text,jsonb)', 'EXECUTE');  → true
--
-- 임계값 조정: update beo_private.beo_guard_config set max_fail_per_ip = 10;
-- =============================================================================
