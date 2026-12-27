-- =============================================================================
-- 07-market-self-manage.sql — 중고 매물 판매자 본인 관리 (B안)
--   2026-12-27 · feat/used-market-self-manage-20261227 (다닐)
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서 참고: 01-schema → 02-admin-key → 04-relocation → 05-care-token → 06-admin-update-route
--   → (20_admin_guard 적용분 뒤) 이 파일.
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 함수 본문은 고치지 않습니다)
--   1) public.listings 에 판매자 본인 관리용 컬럼을 추가합니다(전부 IF NOT EXISTS).
--        pin_hash · pin_updated_at · failed_attempts · locked_until
--        manage_token_hash · manage_token_issued_at · manage_token_revoked_at
--        seller_phone_norm · last_bumped_at · last_refreshed_at
--        previous_price · price_changed_at · hidden_at · updated_at · edit_pin
--   2) 기존 평문 edit_pin 이 남아 있으면 pgcrypto(bcrypt) 해시로 바꿔 pin_hash 에 넣고
--      edit_pin 원문은 비웁니다. 앞으로 들어오는 등록은 트리거가 같은 일을 합니다
--      → 평문 PIN 은 DB 에 남지 않습니다.
--   3) SECURITY DEFINER RPC 5개를 새로 만듭니다(기존 RPC 이름·동작은 그대로).
--        market_listings_v2()                 공개 목록 + 갱신 시각 · 끌올 · 이전 가격
--        market_create_listing_v2(p)          등록 + 관리 링크 토큰 1회 발급(해시 저장)
--        market_seller_auth(p_phone, p_pin)   휴대폰 번호 + 4자리 PIN 인증 → 내 매물
--        market_seller_token_auth(p_token)    관리 링크 토큰 인증 → 내 매물
--        market_seller_update(p_id, p_phone, p_pin, p_token, p_action, p_payload)
--                                              상태 · 가격/설명 수정 · 끌올(UP) · 판매중 확인 · 숨김 · 새 PIN
--        market_admin_v2(p_key, p_action, p_payload)
--                                              관리자: 상태 요약(list) · 비밀번호 초기화+토큰 재발급 · 토큰 폐기
--   4) 5회 연속 오입력 → 15분 잠금 (beo_private.market_pin_guard + listings.failed_attempts/locked_until).
--   5) 공개 응답에는 전화번호 · PIN 해시 · 잠금 정보 · 관리 토큰 해시가 절대 나가지 않습니다.
--
-- ■ 안전장치
--   · 전체가 한 트랜잭션입니다 — 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · 트리거는 INSERT/UPDATE 때 edit_pin 이 4자리 숫자면 bcrypt 해시로 옮기고 edit_pin 은 NULL 로 지웁니다.
--   · anon 은 테이블에 직접 접근하지 못합니다(권한 부여 없음). 공개 조회는 위 RPC 로만.
--   · 되돌리기: 파일 맨 아래 [ROLLBACK] 참고. (해시로 바꾼 PIN 원문은 되돌릴 수 없습니다)
-- =============================================================================

begin;

-- pgcrypto(crypt·gen_salt·digest·gen_random_bytes)는 Supabase 에서 보통 extensions 스키마에 있다.
set local search_path = public, extensions, pg_temp;

create extension if not exists pgcrypto;

-- 0) 사전 점검 — public.listings 컬럼 목록을 NOTICE 로 출력합니다 ---------------
do $$
declare cols text;
begin
  select string_agg(column_name || ':' || data_type ||
                    case when is_nullable = 'NO' and column_default is null then '!' else '' end,
                    ', ' order by ordinal_position)
    into cols
    from information_schema.columns
   where table_schema = 'public' and table_name = 'listings';
  if cols is null then
    raise exception 'public.listings 테이블을 찾을 수 없습니다. Supabase 프로젝트(beo-used-market)가 맞는지 확인하세요.';
  end if;
  raise notice 'public.listings 컬럼 → %', cols;
  select string_agg(column_name, ', ') into cols
    from information_schema.columns
   where table_schema = 'public' and table_name = 'listings' and column_name ilike '%pin%';
  raise notice 'PIN 관련 컬럼 → %', coalesce(cols, '(없음)');
end $$;

-- 1) 컬럼 추가 (전부 IF NOT EXISTS) -------------------------------------------
alter table public.listings add column if not exists pin_hash                text;
alter table public.listings add column if not exists pin_updated_at          timestamptz;
alter table public.listings add column if not exists failed_attempts         int not null default 0;
alter table public.listings add column if not exists locked_until            timestamptz;
alter table public.listings add column if not exists manage_token_hash       text;
alter table public.listings add column if not exists manage_token_issued_at  timestamptz;
alter table public.listings add column if not exists manage_token_revoked_at timestamptz;
alter table public.listings add column if not exists seller_phone_norm       text;
alter table public.listings add column if not exists last_bumped_at         timestamptz;
alter table public.listings add column if not exists last_refreshed_at      timestamptz;
alter table public.listings add column if not exists previous_price         bigint;
alter table public.listings add column if not exists price_changed_at       timestamptz;
alter table public.listings add column if not exists hidden_at              timestamptz;
alter table public.listings add column if not exists updated_at             timestamptz;
alter table public.listings add column if not exists edit_pin               text;

-- 1-1) 판매자 연락처 컬럼 이름 통일 — index.html 은 seller_contact, admin.html 은 seller_phone 을 읽는다.
--      어느 한쪽만 있으면 다른 쪽을 만들어 값을 채운다(둘 다 있으면 그대로 둔다).
do $$
declare has_contact boolean; has_phone boolean;
begin
  select exists (select 1 from information_schema.columns
                  where table_schema = 'public' and table_name = 'listings' and column_name = 'seller_contact') into has_contact;
  select exists (select 1 from information_schema.columns
                  where table_schema = 'public' and table_name = 'listings' and column_name = 'seller_phone') into has_phone;
  if not has_contact then execute 'alter table public.listings add column seller_contact text'; end if;
  if not has_phone   then execute 'alter table public.listings add column seller_phone text';   end if;
  if has_contact and not has_phone then
    execute 'update public.listings set seller_phone = seller_contact where seller_phone is null and seller_contact is not null';
  elsif has_phone and not has_contact then
    execute 'update public.listings set seller_contact = seller_phone where seller_contact is null and seller_phone is not null';
  end if;
end $$;

-- 1-2) 휴대폰 숫자 정규화 백필 (01012345678)
update public.listings
   set seller_phone_norm = nullif(regexp_replace(coalesce(seller_contact, seller_phone, ''), '[^0-9]', '', 'g'), '')
 where seller_phone_norm is null;

-- 1-3) 기존 평문 edit_pin → bcrypt 해시로 옮기고 원문 삭제
do $$
declare n int := 0;
begin
  update public.listings
     set pin_hash = crypt(edit_pin, gen_salt('bf')),
         pin_updated_at = now()
   where edit_pin ~ '^[0-9]{4}$' and pin_hash is null;
  get diagnostics n = row_count;
  raise notice '기존 등록 건 중 PIN 해시로 옮긴 매물: %건', n;
end $$;
update public.listings set edit_pin = null where edit_pin is not null;

-- 1-4) 인덱스 -----------------------------------------------------------------
create index if not exists listings_seller_phone_norm_idx on public.listings (seller_phone_norm);
create unique index if not exists listings_manage_token_hash_key
  on public.listings (manage_token_hash) where manage_token_hash is not null;

-- 2) 시도 제한 상태 (휴대폰 번호 기준 · 5회 실패 → 15분 잠금) -------------------
create schema if not exists beo_private;
create table if not exists beo_private.market_pin_guard (
  phone_norm      text primary key,
  failed_attempts int not null default 0,
  locked_until    timestamptz,
  last_try_at     timestamptz not null default now()
);
alter table beo_private.market_pin_guard enable row level security;
revoke all on table beo_private.market_pin_guard from public;

-- 3) 내부 도우미 함수 (beo_private — anon 실행 불가 스키마) --------------------
create or replace function beo_private.market_norm_phone(p text)
returns text
language sql
immutable
as $$
  select nullif(regexp_replace(regexp_replace(coalesce(p, ''), '[^0-9]', '', 'g'), '^82', '0'), '')
$$;

create or replace function beo_private.market_pin_state(p_phone text)
returns jsonb
language plpgsql
stable
security definer
set search_path = public, extensions, pg_temp
as $$
declare g beo_private.market_pin_guard%rowtype;
begin
  select * into g from beo_private.market_pin_guard where phone_norm = p_phone;
  if not found then
    return jsonb_build_object('locked', false, 'remaining', 5, 'locked_until', null, 'retry_after', null);
  end if;
  if g.locked_until is not null and g.locked_until > now() then
    return jsonb_build_object('locked', true, 'remaining', 0, 'locked_until', g.locked_until,
                              'retry_after', ceil(extract(epoch from (g.locked_until - now())))::int);
  end if;
  return jsonb_build_object('locked', false,
                            'remaining', greatest(0, 5 - coalesce(case when g.locked_until is not null then 0 else g.failed_attempts end, 0)),
                            'locked_until', null, 'retry_after', null);
end $$;

create or replace function beo_private.market_pin_fail(p_phone text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare v_n int; v_lock timestamptz;
begin
  insert into beo_private.market_pin_guard (phone_norm) values (p_phone)
    on conflict (phone_norm) do nothing;
  select failed_attempts, locked_until into v_n, v_lock
    from beo_private.market_pin_guard where phone_norm = p_phone for update;

  -- 잠금이 만료됐으면 0부터 다시 센다
  if v_lock is not null and v_lock <= now() then
    v_n := 0; v_lock := null;
  end if;
  if v_lock is not null and v_lock > now() then
    return jsonb_build_object('locked', true, 'remaining', 0, 'locked_until', v_lock,
                              'retry_after', ceil(extract(epoch from (v_lock - now())))::int);
  end if;

  v_n := coalesce(v_n, 0) + 1;
  if v_n >= 5 then
    v_lock := now() + interval '15 minutes';
    update beo_private.market_pin_guard
       set failed_attempts = 0, locked_until = v_lock, last_try_at = now()
     where phone_norm = p_phone;
    update public.listings set failed_attempts = 0, locked_until = v_lock
     where seller_phone_norm = p_phone;
    return jsonb_build_object('locked', true, 'remaining', 0, 'locked_until', v_lock, 'retry_after', 900);
  end if;

  update beo_private.market_pin_guard
     set failed_attempts = v_n, locked_until = null, last_try_at = now()
   where phone_norm = p_phone;
  update public.listings set failed_attempts = v_n, locked_until = null
   where seller_phone_norm = p_phone;
  return jsonb_build_object('locked', false, 'remaining', 5 - v_n, 'locked_until', null, 'retry_after', null);
end $$;

create or replace function beo_private.market_pin_ok(p_phone text)
returns void
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
begin
  update beo_private.market_pin_guard
     set failed_attempts = 0, locked_until = null, last_try_at = now()
   where phone_norm = p_phone;
  update public.listings
     set failed_attempts = 0, locked_until = null
   where seller_phone_norm = p_phone and (failed_attempts <> 0 or locked_until is not null);
end $$;

-- 공개 응답용 — 절대 내보내면 안 되는 컬럼(전화번호·PIN 해시·잠금·토큰 해시)은 넣지 않는다
create or replace function beo_private.market_public_json(l public.listings)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'id', l.id,
    'title', l.title,
    'brand', l.brand,
    'width_mm', l.width_mm,
    'depth_mm', l.depth_mm,
    'height_mm', l.height_mm,
    'region', l.region,
    'region_detail', l.region_detail,
    'floor_info', l.floor_info,
    'elevator', l.elevator,
    'price', l.price,
    'description', l.description,
    'photos', l.photos,
    'status', l.status,
    'created_at', l.created_at,
    'previous_price', l.previous_price,
    'price_changed_at', l.price_changed_at,
    'last_bumped_at', l.last_bumped_at,
    'last_refreshed_at', l.last_refreshed_at,
    'updated_at', l.updated_at
  )
$$;

-- 본인 인증을 통과한 판매자에게만 주는 응답 (PIN 설정 여부·토큰 보유·잠금 여부 포함, 전화번호·해시는 제외)
create or replace function beo_private.market_seller_json(l public.listings)
returns jsonb
language sql
stable
as $$
  select beo_private.market_public_json(l) || jsonb_build_object(
    'pin_set', l.pin_hash is not null,
    'has_token', l.manage_token_hash is not null and l.manage_token_revoked_at is null,
    'failed_attempts', coalesce(l.failed_attempts, 0),
    'locked_until', l.locked_until,
    'bump_ready_at', case when l.last_bumped_at is null then null else l.last_bumped_at + interval '24 hours' end
  )
$$;

-- 4) 등록 시 평문 PIN 을 해시로 바꾸는 트리거 --------------------------------
--    기존 market_create_listing 이 edit_pin 에 평문을 넣어도(INSERT/UPDATE) 여기서 bcrypt 로 옮기고 원문은 지운다.
--    seller_contact / seller_phone 둘 중 하나만 들어와도 둘 다 채우고 seller_phone_norm 을 갱신한다.
create or replace function beo_private.market_listings_pin_guard()
returns trigger
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare v_pin text; v_phone text;
begin
  v_pin := NEW.edit_pin;
  if v_pin is not null and v_pin <> '' then
    if NEW.pin_hash is null and v_pin ~ '^[0-9]{4}$' then
      NEW.pin_hash := crypt(v_pin, gen_salt('bf'));
      NEW.pin_updated_at := now();
    end if;
    NEW.edit_pin := null;
  end if;

  v_phone := coalesce(nullif(NEW.seller_contact, ''), nullif(NEW.seller_phone, ''));
  if v_phone is not null and v_phone <> '' then
    if coalesce(NEW.seller_contact, '') = '' then NEW.seller_contact := NEW.seller_phone; end if;
    if coalesce(NEW.seller_phone, '')   = '' then NEW.seller_phone   := NEW.seller_contact; end if;
    NEW.seller_phone_norm := nullif(regexp_replace(v_phone, '[^0-9]', '', 'g'), '');
  end if;
  return NEW;
end $$;

drop trigger if exists trg_market_listings_pin_guard on public.listings;
create trigger trg_market_listings_pin_guard
  before insert or update on public.listings
  for each row execute function beo_private.market_listings_pin_guard();

-- 5) 공개 목록 v2 — 기존 market_listings 와 같은 공개 항목 + 갱신·끌올·이전 가격 ---------
create or replace function public.market_listings_v2()
returns jsonb
language sql
stable
security definer
set search_path = public, extensions, pg_temp
as $$
  select coalesce(
    jsonb_agg(beo_private.market_public_json(l)
              order by greatest(l.created_at, coalesce(l.last_bumped_at, l.created_at)) desc,
                       l.created_at desc),
    '[]'::jsonb)
    from public.listings l
   where coalesce(l.status, '') in ('active', 'reserved', 'sold')
$$;

-- 6) 등록 v2 — 기존 market_create_listing 으로 저장한 뒤 관리 링크 토큰을 1회 발급 ----------
--    · p 는 기존 등록 payload 와 같다(edit_pin 포함).
--    · 반환: { ok:true, id, manage_token } — manage_token 원문은 이 응답에만 나오고 DB 에는 sha256 해시만 남는다.
create or replace function public.market_create_listing_v2(p jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_pin    text := btrim(coalesce(p->>'edit_pin', p->>'pin', ''));
  v_phone  text := beo_private.market_norm_phone(coalesce(p->>'seller_contact', p->>'seller_phone', ''));
  v_title  text := btrim(coalesce(p->>'title', ''));
  v_before uuid[];
  v_res    jsonb;
  v_id     uuid;
  v_tok    text;
  v_hash   text;
begin
  if v_pin !~ '^[0-9]{4}$' then
    return jsonb_build_object('ok', false, 'error', 'bad_pin', 'message', '관리용 비밀번호는 숫자 4자리로 정해 주세요.');
  end if;
  if v_phone is null or length(v_phone) < 9 then
    return jsonb_build_object('ok', false, 'error', 'bad_phone', 'message', '휴대폰 번호를 정확히 입력해 주세요.');
  end if;

  select coalesce(array_agg(l.id), array[]::uuid[]) into v_before
    from public.listings l where l.seller_phone_norm = v_phone;

  v_res := public.market_create_listing(p);
  if not coalesce((v_res->>'ok')::boolean, false) then
    return v_res;
  end if;

  begin
    v_id := nullif(v_res->>'id', '')::uuid;
  exception when others then
    v_id := null;
  end;
  if v_id is null then
    select l.id into v_id
      from public.listings l
     where l.seller_phone_norm = v_phone
       and l.title = v_title
       and not (l.id = any(v_before))
     order by l.created_at desc
     limit 1;
  end if;
  if v_id is null then
    return v_res;
  end if;

  v_tok  := encode(gen_random_bytes(16), 'hex');
  v_hash := encode(digest(v_tok, 'sha256'), 'hex');

  update public.listings
     set pin_hash = coalesce(pin_hash, crypt(v_pin, gen_salt('bf'))),
         pin_updated_at = coalesce(pin_updated_at, now()),
         manage_token_hash = v_hash,
         manage_token_issued_at = now(),
         manage_token_revoked_at = null,
         edit_pin = null,
         seller_phone_norm = coalesce(seller_phone_norm, v_phone)
   where id = v_id;

  return jsonb_build_object('ok', true, 'id', v_id, 'manage_token', v_tok);
end $$;

-- 7) 본인 인증 — 휴대폰 번호 + 4자리 PIN --------------------------------------
--    없는 번호 / 비번 불일치 모두 같은 오류(error:'invalid')와 같은 모양의 응답을 준다.
--    5회 연속 실패 → 15분 잠금(error:'locked', locked_until, retry_after).
--    PIN 을 한 번도 설정하지 않은 매물만 있으면 error:'no_pin'.
create or replace function public.market_seller_auth(p_phone text, p_pin text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_phone text := beo_private.market_norm_phone(p_phone);
  v_pin   text := btrim(coalesce(p_pin, ''));
  v_state jsonb;
  v_total int; v_with_pin int;
  v_ok    boolean := false;
  r record;
  v_rows jsonb;
begin
  if v_phone is null or length(v_phone) < 9 then
    return jsonb_build_object('ok', false, 'error', 'invalid', 'remaining', 4, 'locked', false);
  end if;

  v_state := beo_private.market_pin_state(v_phone);
  if (v_state->>'locked')::boolean then
    return jsonb_build_object('ok', false, 'error', 'locked') || v_state;
  end if;

  select count(*), count(*) filter (where pin_hash is not null)
    into v_total, v_with_pin
    from public.listings
   where seller_phone_norm = v_phone;

  if v_total = 0 then
    v_state := beo_private.market_pin_fail(v_phone);   -- 없는 번호도 실패로 센다 (응답 모양 동일)
    return jsonb_build_object('ok', false, 'error', 'invalid') || v_state;
  end if;

  if v_with_pin = 0 then
    return jsonb_build_object('ok', false, 'error', 'no_pin');
  end if;

  if v_pin ~ '^[0-9]{4}$' then
    for r in select pin_hash from public.listings where seller_phone_norm = v_phone loop
      if r.pin_hash is not null and crypt(v_pin, r.pin_hash) = r.pin_hash then
        v_ok := true;
        exit;
      end if;
    end loop;
  end if;

  if not v_ok then
    v_state := beo_private.market_pin_fail(v_phone);
    return jsonb_build_object('ok', false, 'error', 'invalid') || v_state;
  end if;

  perform beo_private.market_pin_ok(v_phone);

  select coalesce(jsonb_agg(beo_private.market_seller_json(l) order by l.created_at desc), '[]'::jsonb)
    into v_rows
    from public.listings l
   where l.seller_phone_norm = v_phone;

  return jsonb_build_object('ok', true, 'via', 'pin', 'listings', v_rows);
end $$;

-- 8) 본인 인증 — 관리 링크 토큰 (비번 분실 대비 · 1회성 랜덤 토큰) ---------------
--    p_token 은 32자리 hex 원문. DB 에는 sha256 해시만 있다.
create or replace function public.market_seller_token_auth(p_token text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_tok   text := btrim(coalesce(p_token, ''));
  v_hash  text;
  v_row   public.listings%rowtype;
  v_phone text;
  v_rows  jsonb;
begin
  if length(v_tok) < 16 then
    return jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  v_hash := encode(digest(v_tok, 'sha256'), 'hex');

  select * into v_row
    from public.listings
   where manage_token_hash = v_hash
     and manage_token_revoked_at is null
   limit 1;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'invalid');
  end if;

  v_phone := v_row.seller_phone_norm;
  select coalesce(jsonb_agg(beo_private.market_seller_json(l) order by l.created_at desc), '[]'::jsonb)
    into v_rows
    from public.listings l
   where l.id = v_row.id
      or (v_phone is not null and l.seller_phone_norm = v_phone);

  return jsonb_build_object('ok', true, 'via', 'token', 'listings', v_rows);
end $$;

-- 9) 판매자 본인 작업 — 상태 · 가격/설명 · 끌올 · 최신화 · 숨김 · 새 PIN ---------
--    p_action: 'status' | 'edit' | 'bump' | 'touch' | 'set_pin'
--    인증: p_token(관리 링크) 또는 p_phone + p_pin
create or replace function public.market_seller_update(
  p_id      uuid,
  p_action  text,
  p_payload jsonb default '{}'::jsonb,
  p_phone   text  default null,
  p_pin     text  default null,
  p_token   text  default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_row   public.listings%rowtype;
  v_ok    boolean := false;
  v_phone text;
  v_state jsonb;
  v_p     jsonb := coalesce(p_payload, '{}'::jsonb);
  v_now   timestamptz := now();
  v_st    text;
  v_price bigint;
  v_old   bigint;
  v_prev  bigint;
  v_desc  text;
  v_ready timestamptz;
  v_pin2  text;
begin
  select * into v_row from public.listings where id = p_id for update;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  if p_token is not null and btrim(p_token) <> '' then
    if v_row.manage_token_hash is not null
       and v_row.manage_token_revoked_at is null
       and v_row.manage_token_hash = encode(digest(btrim(p_token), 'sha256'), 'hex') then
      v_ok := true;
    end if;
  else
    v_phone := beo_private.market_norm_phone(p_phone);
    if v_phone is not null and v_row.seller_phone_norm = v_phone then
      v_state := beo_private.market_pin_state(v_phone);
      if (v_state->>'locked')::boolean then
        return jsonb_build_object('ok', false, 'error', 'locked') || v_state;
      end if;
      if v_row.pin_hash is not null and coalesce(p_pin, '') ~ '^[0-9]{4}$'
         and crypt(p_pin, v_row.pin_hash) = v_row.pin_hash then
        v_ok := true;
      else
        v_state := beo_private.market_pin_fail(v_phone);
        return jsonb_build_object('ok', false, 'error', 'invalid') || v_state;
      end if;
    end if;
  end if;

  if not v_ok then
    return jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  if v_phone is not null then
    perform beo_private.market_pin_ok(v_phone);
  end if;

  -- 상태 원탭 변경: active(판매중) · reserved(예약중) · sold(거래완료) · hidden(숨김)
  if p_action = 'status' then
    v_st := v_p->>'status';
    if v_st is null or v_st not in ('active', 'reserved', 'sold', 'hidden') then
      return jsonb_build_object('ok', false, 'error', 'bad_status');
    end if;
    update public.listings
       set status = v_st,
           last_refreshed_at = case when v_st in ('active', 'reserved') then v_now else last_refreshed_at end,
           hidden_at = case when v_st = 'hidden' then v_now else null end,
           updated_at = v_now
     where id = p_id;
    return jsonb_build_object('ok', true, 'status', v_st);

  -- 가격 · 설명 수정 (가격을 내리면 previous_price 에 이전 가격을 남긴다)
  elsif p_action = 'edit' then
    v_old := v_row.price;
    v_price := nullif(regexp_replace(coalesce(v_p->>'price', ''), '[^0-9]', '', 'g'), '')::bigint;
    if v_price is null then v_price := 0; end if;
    if v_price < 0 or v_price > 1000000000 then
      return jsonb_build_object('ok', false, 'error', 'bad_price');
    end if;
    v_desc := left(btrim(coalesce(v_p->>'description', v_row.description, '')), 2000);

    if v_price < coalesce(v_old, 0) and coalesce(v_old, 0) > 0 then
      v_prev := v_old;
    elsif v_price = coalesce(v_old, 0) then
      v_prev := v_row.previous_price;
    else
      v_prev := null;
    end if;

    update public.listings
       set price = v_price,
           description = v_desc,
           previous_price = v_prev,
           price_changed_at = case
             when v_prev is null then null
             when v_price < coalesce(v_old, 0) then v_now
             else v_row.price_changed_at
           end,
           updated_at = v_now
     where id = p_id;
    return jsonb_build_object('ok', true, 'price', v_price, 'previous_price', v_prev, 'description', v_desc);

  -- 끌올(UP) — 판매중 매물만 · 24시간 쿨타임(서버 검증)
  elsif p_action = 'bump' then
    if coalesce(v_row.status, '') <> 'active' then
      return jsonb_build_object('ok', false, 'error', 'not_active');
    end if;
    if v_row.last_bumped_at is not null and v_row.last_bumped_at + interval '24 hours' > v_now then
      v_ready := v_row.last_bumped_at + interval '24 hours';
      return jsonb_build_object('ok', false, 'error', 'cooldown', 'ready_at', v_ready,
                                'retry_after', ceil(extract(epoch from (v_ready - v_now)))::int);
    end if;
    update public.listings set last_bumped_at = v_now, updated_at = v_now where id = p_id;
    return jsonb_build_object('ok', true, 'last_bumped_at', v_now, 'ready_at', v_now + interval '24 hours');

  -- 판매중 확인(최신화) — 목록 카드의 '마지막 갱신' 시각을 지금으로
  elsif p_action = 'touch' then
    if coalesce(v_row.status, '') not in ('active', 'reserved') then
      return jsonb_build_object('ok', false, 'error', 'not_active');
    end if;
    update public.listings set last_refreshed_at = v_now, updated_at = v_now where id = p_id;
    return jsonb_build_object('ok', true, 'last_refreshed_at', v_now);

  -- 새 4자리 PIN 설정 (관리자 초기화 후 관리 링크로 들어온 판매자용)
  elsif p_action = 'set_pin' then
    v_pin2 := btrim(coalesce(v_p->>'pin', ''));
    if v_pin2 !~ '^[0-9]{4}$' then
      return jsonb_build_object('ok', false, 'error', 'bad_pin');
    end if;
    update public.listings
       set pin_hash = crypt(v_pin2, gen_salt('bf')),
           pin_updated_at = v_now,
           failed_attempts = 0,
           locked_until = null,
           updated_at = v_now
     where id = p_id;
    if v_row.seller_phone_norm is not null then
      perform beo_private.market_pin_ok(v_row.seller_phone_norm);
    end if;
    return jsonb_build_object('ok', true);

  else
    return jsonb_build_object('ok', false, 'error', 'bad_action');
  end if;
end $$;

-- 10) 관리자 v2 — 기존 관리자 키 검증(public.market_admin 'list')을 통과한 뒤에만 동작 -----
--     p_action: 'state' (판매자 관리 상태 목록) | 'reset_pin' (잠금 해제 + PIN 초기화 + 관리 링크 재발급)
--               | 'revoke_token' (관리 링크 폐기) | 'unlock' (잠금만 해제)
create or replace function public.market_admin_v2(
  p_key     text,
  p_action  text,
  p_payload jsonb default '{}'::jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk   jsonb;
  v_p     jsonb := coalesce(p_payload, '{}'::jsonb);
  v_id    uuid;
  v_phone text;
  v_new   text;
  v_tok   text;
  v_hash  text;
  v_rows  jsonb;
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;

  if p_action = 'state' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'id', l.id,
             'pin_set', l.pin_hash is not null,
             'has_token', l.manage_token_hash is not null and l.manage_token_revoked_at is null,
             'failed_attempts', coalesce(l.failed_attempts, 0),
             'locked_until', l.locked_until,
             'last_bumped_at', l.last_bumped_at,
             'last_refreshed_at', l.last_refreshed_at,
             'previous_price', l.previous_price,
             'price_changed_at', l.price_changed_at,
             'updated_at', l.updated_at
           )), '[]'::jsonb)
      into v_rows
      from public.listings l;
    return jsonb_build_object('ok', true, 'listings', v_rows);

  elsif p_action = 'reset_pin' then
    begin
      v_id := nullif(v_p->>'id', '')::uuid;
    exception when others then
      return jsonb_build_object('ok', false, 'error', 'bad_id');
    end;
    select seller_phone_norm into v_phone from public.listings where id = v_id for update;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    v_new := nullif(btrim(coalesce(v_p->>'new_pin', '')), '');
    v_tok := encode(gen_random_bytes(16), 'hex');
    v_hash := encode(digest(v_tok, 'sha256'), 'hex');

    update public.listings
       set pin_hash = case when v_new ~ '^[0-9]{4}$' then crypt(v_new, gen_salt('bf')) else null end,
           pin_updated_at = case when v_new ~ '^[0-9]{4}$' then now() else null end,
           failed_attempts = 0,
           locked_until = null,
           edit_pin = null,
           manage_token_hash = v_hash,
           manage_token_issued_at = now(),
           manage_token_revoked_at = null,
           updated_at = now()
     where id = v_id;

    if v_phone is not null then
      perform beo_private.market_pin_ok(v_phone);
      update beo_private.market_pin_guard set failed_attempts = 0, locked_until = null where phone_norm = v_phone;
    end if;
    return jsonb_build_object('ok', true, 'id', v_id, 'manage_token', v_tok,
                              'pin_set', (v_new ~ '^[0-9]{4}$'));

  elsif p_action = 'revoke_token' then
    begin
      v_id := nullif(v_p->>'id', '')::uuid;
    exception when others then
      return jsonb_build_object('ok', false, 'error', 'bad_id');
    end;
    update public.listings
       set manage_token_hash = null, manage_token_revoked_at = now(), updated_at = now()
     where id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    return jsonb_build_object('ok', true);

  elsif p_action = 'unlock' then
    begin
      v_id := nullif(v_p->>'id', '')::uuid;
    exception when others then
      return jsonb_build_object('ok', false, 'error', 'bad_id');
    end;
    select seller_phone_norm into v_phone from public.listings where id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    update public.listings set failed_attempts = 0, locked_until = null where id = v_id;
    if v_phone is not null then
      update beo_private.market_pin_guard set failed_attempts = 0, locked_until = null where phone_norm = v_phone;
      update public.listings set failed_attempts = 0, locked_until = null where seller_phone_norm = v_phone;
    end if;
    return jsonb_build_object('ok', true);

  else
    return jsonb_build_object('ok', false, 'error', 'bad_action');
  end if;
end $$;

-- 11) 실행 직후 자체 점검 (읽기 전용 SELECT — 결과를 캡처해 두세요) -------------
do $$
declare n_bad int; n_tok int;
begin
  select count(*) into n_bad from public.listings where edit_pin is not null;
  select count(*) into n_tok from public.listings where manage_token_hash is not null;
  raise notice '점검 — edit_pin 평문 잔존: %건 (0이어야 정상) · 관리 토큰 발급된 매물: %건', n_bad, n_tok;
end $$;

commit;

-- =============================================================================
-- [적용 후 검증 SQL] — Supabase SQL Editor 에서 그대로 실행해 결과를 확인
--
-- -- 1) 새 컬럼·함수 확인
-- select column_name, data_type from information_schema.columns
--  where table_schema='public' and table_name='listings'
--    and column_name in ('pin_hash','failed_attempts','locked_until','manage_token_hash',
--                        'seller_phone_norm','last_bumped_at','last_refreshed_at',
--                        'previous_price','price_changed_at','edit_pin','updated_at')
--  order by column_name;
--
-- select proname, pg_get_function_identity_arguments(oid) as args
--   from pg_proc where pronamespace = 'public'::regnamespace
--    and proname in ('market_listings_v2','market_create_listing_v2','market_seller_auth',
--                    'market_seller_token_auth','market_seller_update','market_admin_v2');
--
-- -- 2) 평문 PIN 이 남아 있지 않은지 (0 이어야 정상)
-- select count(*) filter (where edit_pin is not null) as plain_pin_left,
--        count(*) filter (where pin_hash is not null) as hashed,
--        count(*) as total
--   from public.listings;
--
-- -- 3) 공개 응답에 전화번호·해시가 새지 않는지 (응답에 seller·phone·pin·token·hash 키가 없어야 정상)
-- select jsonb_pretty(public.market_listings_v2());
--
-- -- 4) anon 으로 RPC 가 보이는지 (터미널)
-- -- curl -s -X POST "https://jbqilpvxdzizumjvzgvm.supabase.co/rest/v1/rpc/market_listings_v2" \
-- --   -H "apikey: sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Authorization: Bearer sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Content-Type: application/json" -d '{}'
-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 것만 지웁니다 (PIN 원문 복구는 불가)
-- begin;
-- drop function if exists public.market_admin_v2(text, text, jsonb);
-- drop function if exists public.market_seller_update(uuid, text, jsonb, text, text, text);
-- drop function if exists public.market_seller_token_auth(text);
-- drop function if exists public.market_seller_auth(text, text);
-- drop function if exists public.market_create_listing_v2(jsonb);
-- drop function if exists public.market_listings_v2();
-- drop trigger if exists trg_market_listings_pin_guard on public.listings;
-- drop function if exists beo_private.market_listings_pin_guard();
-- drop function if exists beo_private.market_seller_json(public.listings);
-- drop function if exists beo_private.market_public_json(public.listings);
-- drop function if exists beo_private.market_pin_ok(text);
-- drop function if exists beo_private.market_pin_fail(text);
-- drop function if exists beo_private.market_pin_state(text);
-- drop function if exists beo_private.market_norm_phone(text);
-- drop table if exists beo_private.market_pin_guard;
-- drop index if exists public.listings_manage_token_hash_key;
-- drop index if exists public.listings_seller_phone_norm_idx;
-- -- (선택) 추가한 컬럼 제거
-- -- alter table public.listings drop column if exists pin_hash, drop column if exists pin_updated_at,
-- --   drop column if exists failed_attempts, drop column if exists locked_until,
-- --   drop column if exists manage_token_hash, drop column if exists manage_token_issued_at,
-- --   drop column if exists manage_token_revoked_at, drop column if exists seller_phone_norm,
-- --   drop column if exists last_bumped_at, drop column if exists last_refreshed_at,
-- --   drop column if exists previous_price, drop column if exists price_changed_at,
-- --   drop column if exists hidden_at, drop column if exists updated_at, drop column if exists edit_pin;
-- commit;
-- =============================================================================
