-- =============================================================================
-- 10-market-link-check-expiry.sql — 중고 매물 원본 링크 자동 점검 · 30일 만료 안전망 (2026-12-31)
--   feat/market-link-check-expiry-20261231 (다닐)
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서: 07-market-self-manage → 09-market-booth-type → 09-market-chat
--           → 이 파일(10-market-link-check-expiry).
--   (07 을 아직 안 넣었어도 이 파일 자체는 안전하게 실행됩니다 — 07 전용 컬럼(last_refreshed_at·
--    last_bumped_at)은 있으면 쓰고 없으면 건너뛰도록 작성했습니다. 다만 판매자 본인관리 화면의
--    '✓ 판매중 확인' 자동 연장은 07 이 들어간 뒤부터 동작합니다. 그래도 위 순서대로 07 뒤에 넣는 것을 권합니다.)
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 공개 목록·공개 JSON 함수는 고치지 않습니다)
--   1) public.listings 에 원본 링크 점검·만료용 컬럼을 추가합니다(전부 IF NOT EXISTS).
--        source_url · source_status · source_checked_at · source_fail_count · source_signal_count
--        source_last_reason · expires_at · hidden_reason   (+ hidden_at · updated_at — 07 과 같은 이름·같은 타입)
--   2) 30일 만료 안전망 — expires_at = 등록(또는 마지막 갱신) + 30일
--        · 새로 판매중(active/reserved)이 된 매물은 expires_at = now() + 30일 (트리거)
--        · 판매자 행동(✓ 판매중 확인=touch · 끌올=bump · 숨김/거래완료에서 '다시 판매중으로 올리기')
--          → expires_at = now() + 30일 로 연장 (기존 index.html 버튼 그대로 · 화면 수정 0)
--        · public.market_expire_stale_listings(p_dry_run)
--            만료된 active/reserved 매물을 status='hidden' · hidden_reason='expired' 로 내림
--            (p_dry_run=true 면 대상만 반환. 스크립트가 매일 1회 호출)
--   3) 원본 링크 점검 반영 RPC — public.market_link_check_apply(p_rows jsonb, p_confirm int default 2)
--        · service_role 전용 (public · anon · authenticated 실행 권한 회수)
--        · unknown 은 절대 숨기지 않음 → source_fail_count +1 (source_status='unknown')
--        · sold / deleted 는 '같은 신호가 연속 p_confirm 회'(기본 2회) 확인돼야 전환
--            sold    → status='sold'  (공개 목록에 기존 '거래완료' 배지로 보임 · 되돌리기 쉬움)
--            deleted → status='hidden' · hidden_reason='source_deleted' (공개 목록에서 빠짐)
--        · active  → source_fail_count=0 · source_signal_count=0 (만료일은 연장하지 않음 — 30일은 판매자 확인으로만 연장)
--   4) 관리자 도우미 (기존 public.market_admin(p_key,'list',null) 키 검증을 통과해야만 동작)
--        market_link_set_source(p_key, p_id, p_url)  원본 링크 등록·교체·해제(빈 값)
--        market_link_state(p_key)                    원본 링크 점검·만료 상태 목록
--   5) 인덱스 3개 — source_url · expires_at · hidden_reason
--
-- ■ 안전장치
--   · 전체가 한 트랜잭션입니다 — 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · 전부 IF NOT EXISTS / CREATE OR REPLACE / DROP ... IF EXISTS — 두 번 실행해도 안전합니다.
--   · 기존 RPC(market_listings · market_listings_v2 · market_create_listing · market_admin ·
--     market_seller_* · market_admin_v2)의 이름·본문을 하나도 바꾸지 않습니다.
--   · status 가 'hidden' 이면 기존 공개 목록에서 빠지고, 'sold' 는 기존 화면 그대로 '거래완료'로 보입니다.
--   · 되돌리기: 파일 맨 아래 [ROLLBACK] 참고.
-- =============================================================================

begin;

-- pgcrypto 는 07 과 같은 이유로 함께 선언합니다(이 파일 단독 실행 시에도 안전).
set local search_path = public, extensions, pg_temp;
create extension if not exists pgcrypto;
create schema if not exists beo_private;   -- 07 이 먼저 만들지만, 단독 실행도 안전하게

-- 0) 사전 점검 ------------------------------------------------------------------
do $$
declare
  cols text;
begin
  if not exists (select 1 from information_schema.tables
                  where table_schema = 'public' and table_name = 'listings') then
    raise exception 'public.listings 테이블을 찾을 수 없습니다. Supabase 프로젝트(beo-used-market)가 맞는지 확인하세요.';
  end if;
  select string_agg(column_name, ', ' order by ordinal_position)
    into cols
    from information_schema.columns
   where table_schema = 'public' and table_name = 'listings';
  raise notice 'public.listings 기존 컬럼 → %', cols;
end $$;

-- 1) 컬럼 추가 (전부 IF NOT EXISTS) ---------------------------------------------
alter table public.listings add column if not exists source_url          text;
alter table public.listings add column if not exists source_status       text;
alter table public.listings add column if not exists source_checked_at   timestamptz;
alter table public.listings add column if not exists source_fail_count   integer not null default 0;
alter table public.listings add column if not exists source_signal_count integer not null default 0;
alter table public.listings add column if not exists source_last_reason  text;
alter table public.listings add column if not exists expires_at          timestamptz;
alter table public.listings add column if not exists hidden_reason       text;
-- 07 과 같은 이름·같은 타입입니다(07 을 먼저 넣었으면 IF NOT EXISTS 가 그대로 넘어갑니다).
alter table public.listings add column if not exists hidden_at           timestamptz;
alter table public.listings add column if not exists updated_at          timestamptz;

-- 1-1) 값 검사 ----------------------------------------------------------------
alter table public.listings drop constraint if exists listings_source_status_chk;
alter table public.listings add constraint listings_source_status_chk
  check (source_status is null or source_status in ('active', 'sold', 'deleted', 'unknown'));

alter table public.listings drop constraint if exists listings_hidden_reason_chk;
alter table public.listings add constraint listings_hidden_reason_chk
  check (hidden_reason is null or hidden_reason in ('expired', 'source_sold', 'source_deleted', 'manual'));

alter table public.listings drop constraint if exists listings_source_url_chk;
alter table public.listings add constraint listings_source_url_chk
  check (source_url is null or source_url = '' or source_url ~ '^https://[^[:space:]]+$');

-- 1-2) 인덱스 -----------------------------------------------------------------
create index if not exists listings_source_url_idx
  on public.listings (status) where source_url is not null;

create index if not exists listings_expires_at_idx
  on public.listings (expires_at) where expires_at is not null and status in ('active', 'reserved');

create index if not exists listings_hidden_reason_idx
  on public.listings (hidden_reason) where hidden_reason is not null;

-- 1-3) 30일 만료 백필 — 지금 판매중·예약중인 매물의 만료일 = 등록 시각 + 30일 -
--      (이미 expires_at 이 있는 매물은 건드리지 않습니다)
update public.listings
   set expires_at = coalesce(created_at, now()) + interval '30 days'
 where expires_at is null
   and status in ('active', 'reserved');

-- 2) 만료·연장 가드 트리거 ------------------------------------------------------
--    · INSERT: 판매중/예약중으로 들어오면 expires_at = now() + 30일
--    · UPDATE: 판매자가 판매중 확인(touch)·끌올(bump)·되살리기를 하면 expires_at = now() + 30일
--      (07 컬럼 last_refreshed_at · last_bumped_at 은 to_jsonb 로 읽어 — 07 적용 전에도 이 트리거가
--       깨지지 않습니다)
--    · status 가 hidden 이 되는데 hidden_reason 이 비어 있으면 'manual' (판매자 직접 내림)
create or replace function beo_private.market_listing_expiry_guard()
returns trigger
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_new jsonb;
  v_old jsonb;
  v_was_refreshed boolean := false;
  v_was_bumped    boolean := false;
begin
  if NEW.source_url is not null and btrim(NEW.source_url) = '' then
    NEW.source_url := null;
  end if;

  if TG_OP = 'INSERT' then
    if coalesce(NEW.status, '') in ('active', 'reserved') and NEW.expires_at is null then
      NEW.expires_at := now() + interval '30 days';
    end if;
    return NEW;
  end if;

  if coalesce(NEW.status, '') in ('active', 'reserved') then
    v_new := to_jsonb(NEW);
    v_old := to_jsonb(OLD);
    v_was_refreshed := coalesce((v_new->>'last_refreshed_at') is distinct from (v_old->>'last_refreshed_at'), false);
    v_was_bumped    := coalesce((v_new->>'last_bumped_at')    is distinct from (v_old->>'last_bumped_at'),    false);

    if v_was_refreshed
       or v_was_bumped
       or (coalesce(OLD.status, '') is distinct from coalesce(NEW.status, '')
           and coalesce(OLD.status, '') not in ('active', 'reserved')) then
      NEW.expires_at         := greatest(coalesce(NEW.expires_at, now()), now() + interval '30 days');
      NEW.hidden_reason      := null;
      NEW.hidden_at          := null;
      -- 다시 올린 매물이 직전 삭제/완료 신호 때문에 곧바로 내려가지 않게 연속 횟수만 초기화
      NEW.source_signal_count := 0;
    end if;
  elsif coalesce(NEW.status, '') = 'hidden'
        and coalesce(OLD.status, '') is distinct from 'hidden'
        and NEW.hidden_reason is null then
    NEW.hidden_reason := 'manual';
  end if;

  return NEW;
end $$;

drop trigger if exists trg_market_listings_expiry_guard on public.listings;
create trigger trg_market_listings_expiry_guard
  before insert or update on public.listings
  for each row execute function beo_private.market_listing_expiry_guard();

-- 3) 원본 링크 점검 반영 RPC (service_role 전용) --------------------------------
--    p_rows: [{ id, status: active|sold|deleted|unknown, reason, http_status, checked_at }]
--    반환:   { ok:true, confirm, processed, results:[{ id, observed, reason, action, listing_status, signal_count, fail_count }] }
create or replace function public.market_link_check_apply(
  p_rows    jsonb,
  p_confirm integer default 2
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  r          jsonb;
  v_id       uuid;
  v_st       text;
  v_reason   text;
  v_checked  timestamptz;
  v_http     integer;
  v_now      timestamptz := now();
  v_row      public.listings%rowtype;
  v_prev     text;
  v_sig      integer;
  v_fail     integer;
  v_action   text;
  v_listing  text;
  v_confirm  integer := greatest(1, least(5, coalesce(p_confirm, 2)));
  v_out      jsonb := '[]'::jsonb;
  v_n        integer := 0;
begin
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then
    return jsonb_build_object('ok', false, 'error', 'bad_rows');
  end if;
  if jsonb_array_length(p_rows) > 500 then
    return jsonb_build_object('ok', false, 'error', 'too_many_rows', 'max', 500);
  end if;

  for r in select value from jsonb_array_elements(p_rows) loop
    v_action := 'no_change';
    v_sig := 0;
    v_fail := 0;

    begin
      v_id := nullif(btrim(coalesce(r->>'id', '')), '')::uuid;
    exception when others then
      v_id := null;
    end;
    if v_id is null then
      v_out := v_out || jsonb_build_array(jsonb_build_object('id', r->>'id', 'action', 'skipped_bad_id'));
      continue;
    end if;

    v_st := lower(btrim(coalesce(r->>'status', '')));
    v_reason := nullif(left(btrim(coalesce(r->>'reason', '')), 60), '');
    if v_st not in ('active', 'sold', 'deleted', 'unknown') then
      v_reason := coalesce(v_reason, 'bad_status');
      v_st := 'unknown';
    end if;

    begin
      v_checked := nullif(btrim(coalesce(r->>'checked_at', '')), '')::timestamptz;
    exception when others then
      v_checked := null;
    end;
    v_checked := coalesce(v_checked, v_now);

    begin
      v_http := nullif(btrim(coalesce(r->>'http_status', '')), '')::integer;
    exception when others then
      v_http := null;
    end;

    select * into v_row from public.listings l where l.id = v_id for update;
    if not found then
      v_out := v_out || jsonb_build_array(jsonb_build_object('id', v_id, 'action', 'not_found'));
      continue;
    end if;
    v_n := v_n + 1;
    v_listing := coalesce(v_row.status, '');
    v_prev := coalesce(v_row.source_status, '');

    if v_st = 'unknown' then
      -- 차단·타임아웃·404 등은 절대 숨기지 않는다 — 횟수만 센다
      v_fail := coalesce(v_row.source_fail_count, 0) + 1;
      v_sig := 0;
      update public.listings
         set source_checked_at   = v_checked,
             source_status       = 'unknown',
             source_last_reason  = coalesce(v_reason, 'unknown'),
             source_fail_count   = v_fail,
             source_signal_count = 0
       where id = v_id;
      v_action := 'unknown_recorded';

    elsif v_st = 'active' then
      v_fail := 0;
      v_sig := 0;
      update public.listings
         set source_checked_at   = v_checked,
             source_status       = 'active',
             source_last_reason  = coalesce(v_reason, 'ok'),
             source_fail_count   = 0,
             source_signal_count = 0
       where id = v_id;
      v_action := 'active_recorded';

    else
      -- sold / deleted — 같은 신호가 연속 v_confirm 회 확인돼야 전환
      if v_prev = v_st then
        v_sig := coalesce(v_row.source_signal_count, 0) + 1;
      else
        v_sig := 1;
      end if;
      v_fail := 0;

      if v_sig >= v_confirm and v_listing in ('active', 'reserved', 'pending') then
        if v_st = 'sold' then
          update public.listings
             set source_checked_at   = v_checked,
                 source_status       = 'sold',
                 source_last_reason  = coalesce(v_reason, 'sold'),
                 source_fail_count   = 0,
                 source_signal_count = v_sig,
                 status              = 'sold',
                 hidden_reason       = null,
                 updated_at          = v_now
           where id = v_id;
          v_action := 'marked_sold';
        else
          update public.listings
             set source_checked_at   = v_checked,
                 source_status       = 'deleted',
                 source_last_reason  = coalesce(v_reason, 'deleted'),
                 source_fail_count   = 0,
                 source_signal_count = v_sig,
                 status              = 'hidden',
                 hidden_at           = v_now,
                 hidden_reason       = 'source_deleted',
                 updated_at          = v_now
           where id = v_id;
          v_action := 'hidden_deleted';
        end if;
      else
        update public.listings
           set source_checked_at   = v_checked,
               source_status       = v_st,
               source_last_reason  = coalesce(v_reason, v_st),
               source_fail_count   = 0,
               source_signal_count = v_sig
         where id = v_id;
        if v_sig >= v_confirm then
          v_action := 'confirmed_but_listing_' || coalesce(nullif(v_listing, ''), 'none');
        else
          v_action := 'signal_pending';
        end if;
      end if;
    end if;

    v_out := v_out || jsonb_build_array(jsonb_build_object(
      'id', v_id, 'observed', v_st, 'reason', v_reason, 'http_status', v_http,
      'action', v_action, 'listing_status', v_listing,
      'signal_count', v_sig, 'fail_count', v_fail
    ));
  end loop;

  return jsonb_build_object('ok', true, 'confirm', v_confirm, 'processed', v_n, 'results', v_out, 'at', v_now);
end $$;

-- 4) 30일 만료 안전망 RPC (service_role 전용) -----------------------------------
--    p_dry_run=true(기본)  → 대상 목록만 반환(변경 0)
--    p_dry_run=false       → 만료된 active/reserved 를 hidden(hidden_reason='expired') 으로
create or replace function public.market_expire_stale_listings(
  p_dry_run boolean default true
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_rows jsonb;
  v_n    integer := 0;
  v_now  timestamptz := now();
begin
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', l.id, 'title', l.title, 'status', l.status,
           'expires_at', l.expires_at, 'created_at', l.created_at
         ) order by l.expires_at asc), '[]'::jsonb)
    into v_rows
    from public.listings l
   where l.status in ('active', 'reserved')
     and l.expires_at is not null
     and l.expires_at <= v_now;

  if coalesce(p_dry_run, true) then
    return jsonb_build_object('ok', true, 'dry_run', true, 'count', jsonb_array_length(v_rows),
                              'listings', v_rows, 'at', v_now);
  end if;

  update public.listings l
     set status        = 'hidden',
         hidden_at     = v_now,
         hidden_reason = 'expired',
         updated_at    = v_now
   where l.status in ('active', 'reserved')
     and l.expires_at is not null
     and l.expires_at <= v_now;
  get diagnostics v_n = row_count;

  return jsonb_build_object('ok', true, 'dry_run', false, 'hidden', v_n, 'listings', v_rows, 'at', v_now);
end $$;

-- 5) 관리자 도우미 — 기존 관리자 키 검증(public.market_admin)을 통과한 뒤에만 동작 ---
--    원본 링크 등록·교체·해제. p_url 이 빈 값이면 링크 해제(점검 상태 초기화)
create or replace function public.market_link_set_source(
  p_key text,
  p_id  uuid,
  p_url text
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk jsonb;
  v_url text := btrim(coalesce(p_url, ''));
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;

  if v_url <> '' and v_url !~* '^https://([a-z0-9-]+\.)*(daangn\.com|joongna\.com|bunjang\.co\.kr|naver\.com)/[^[:space:]]+$' then
    return jsonb_build_object('ok', false, 'error', 'bad_source_url',
                              'message', '당근·중고나라·네이버카페·번개장터의 https 매물 주소만 넣어 주세요.');
  end if;

  update public.listings
     set source_url          = nullif(v_url, ''),
         source_status       = null,
         source_checked_at   = null,
         source_fail_count   = 0,
         source_signal_count = 0,
         source_last_reason  = null,
         updated_at          = now()
   where id = p_id;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  return jsonb_build_object('ok', true, 'id', p_id, 'source_url', nullif(v_url, ''));
end $$;

--    원본 링크 점검·만료 상태 목록 (관리자 화면·점검용)
create or replace function public.market_link_state(p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk  jsonb;
  v_rows jsonb;
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', l.id, 'title', l.title, 'status', l.status,
           'source_url', l.source_url, 'source_status', l.source_status,
           'source_checked_at', l.source_checked_at, 'source_fail_count', coalesce(l.source_fail_count, 0),
           'source_signal_count', coalesce(l.source_signal_count, 0), 'source_last_reason', l.source_last_reason,
           'expires_at', l.expires_at, 'hidden_reason', l.hidden_reason, 'hidden_at', l.hidden_at
         ) order by l.expires_at nulls last, l.created_at desc), '[]'::jsonb)
    into v_rows
    from public.listings l;

  return jsonb_build_object('ok', true, 'now', now(), 'listings', v_rows);
end $$;

-- 6) 실행 권한 ------------------------------------------------------------------
--    자동 점검 RPC 2개는 service_role 전용 — anon/authenticated 는 실행할 수 없습니다.
revoke all on function public.market_link_check_apply(jsonb, integer) from public, anon, authenticated;
grant execute on function public.market_link_check_apply(jsonb, integer) to service_role;

revoke all on function public.market_expire_stale_listings(boolean) from public, anon, authenticated;
grant execute on function public.market_expire_stale_listings(boolean) to service_role;

--    관리자 도우미 2개는 기존 market_admin 처럼 anon 키로 호출하되 p_key 검증을 반드시 통과해야 합니다.
grant execute on function public.market_link_set_source(text, uuid, text) to anon, authenticated;
grant execute on function public.market_link_state(text) to anon, authenticated;

-- 7) 적용 직후 자체 점검 (NOTICE — 결과를 캡처해 두세요) -------------------------
do $$
declare
  n_cols int;
  n_fn   int;
  n_idx  int;
  n_exp  int;
begin
  select count(*) into n_cols from information_schema.columns
   where table_schema = 'public' and table_name = 'listings'
     and column_name in ('source_url', 'source_status', 'source_checked_at', 'source_fail_count',
                         'source_signal_count', 'source_last_reason', 'expires_at', 'hidden_reason');
  select count(*) into n_fn from pg_proc
   where pronamespace = 'public'::regnamespace
     and proname in ('market_link_check_apply', 'market_expire_stale_listings',
                     'market_link_set_source', 'market_link_state');
  select count(*) into n_idx from pg_indexes
   where schemaname = 'public' and tablename = 'listings'
     and indexname in ('listings_source_url_idx', 'listings_expires_at_idx', 'listings_hidden_reason_idx');
  select count(*) into n_exp from public.listings where expires_at is not null and status in ('active', 'reserved');
  raise notice '점검 — 새 컬럼 %/8 · RPC %/4 · 인덱스 %/3 · 만료일 채워진 판매중 매물 %건',
    n_cols, n_fn, n_idx, n_exp;
end $$;

notify pgrst, 'reload schema';

commit;

-- =============================================================================
-- [적용 후 검증 SQL] — Supabase SQL Editor 에서 그대로 실행해 결과를 확인
--
-- -- 1) 새 컬럼·제약·인덱스·함수
-- select column_name, data_type from information_schema.columns
--  where table_schema = 'public' and table_name = 'listings'
--    and column_name in ('source_url','source_status','source_checked_at','source_fail_count',
--                        'source_signal_count','source_last_reason','expires_at','hidden_reason')
--  order by column_name;
--
-- select indexname from pg_indexes
--  where schemaname = 'public' and tablename = 'listings'
--    and indexname in ('listings_source_url_idx','listings_expires_at_idx','listings_hidden_reason_idx');
--
-- select proname, pg_get_function_identity_arguments(oid) as args
--   from pg_proc where pronamespace = 'public'::regnamespace
--    and proname in ('market_link_check_apply','market_expire_stale_listings',
--                    'market_link_set_source','market_link_state');
--
-- -- 2) 트리거
-- select tgname from pg_trigger
--  where tgrelid = 'public.listings'::regclass and not tgisinternal
--    and tgname in ('trg_market_listings_expiry_guard');
--
-- -- 3) 만료 미리보기 (변경 없음)
-- select jsonb_pretty(public.market_expire_stale_listings(true));
--
-- -- 4) anon 으로 자동 점검 RPC 가 막혀 있는지 (permission denied 가 정상)
-- -- curl -s -X POST "https://jbqilpvxdzizumjvzgvm.supabase.co/rest/v1/rpc/market_expire_stale_listings" \
-- --   -H "apikey: sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Authorization: Bearer sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Content-Type: application/json" -d '{"p_dry_run":true}'
-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 것만 지웁니다
-- begin;
-- drop function if exists public.market_link_state(text);
-- drop function if exists public.market_link_set_source(text, uuid, text);
-- drop function if exists public.market_expire_stale_listings(boolean);
-- drop function if exists public.market_link_check_apply(jsonb, integer);
-- drop trigger if exists trg_market_listings_expiry_guard on public.listings;
-- drop function if exists beo_private.market_listing_expiry_guard();
-- drop index if exists public.listings_hidden_reason_idx;
-- drop index if exists public.listings_expires_at_idx;
-- drop index if exists public.listings_source_url_idx;
-- alter table public.listings drop constraint if exists listings_source_url_chk;
-- alter table public.listings drop constraint if exists listings_hidden_reason_chk;
-- alter table public.listings drop constraint if exists listings_source_status_chk;
-- -- (선택) 추가한 컬럼 제거 — hidden_at·updated_at 은 07 도 쓰므로 07 을 남긴다면 지우지 마세요.
-- -- alter table public.listings drop column if exists source_url, drop column if exists source_status,
-- --   drop column if exists source_checked_at, drop column if exists source_fail_count,
-- --   drop column if exists source_signal_count, drop column if exists source_last_reason,
-- --   drop column if exists expires_at, drop column if exists hidden_reason;
-- commit;
-- =============================================================================
