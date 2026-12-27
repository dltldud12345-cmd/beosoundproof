-- =============================================================================
-- 09-market-chat.sql — 중고마켓 실시간 채팅 "기본 1:1 대화 + 필요할 때만 베오방음 부르기"
--   2026-12-27 · PR #346(3자 상시 동석) → feat/market-chat-1on1-20261227 정책 전환 (다니엘)
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서: 01-schema → 02-admin-key → 04-relocation → 05-care-token → 06-admin-update-route
--             → 07-market-self-manage.sql → (20_admin_guard 적용분 뒤) → 08-care-delete → 이 파일(09-market-chat.sql)
--
-- ■ 정책 (2026-12-27 전환): 기본은 구매자·판매자 1:1 대화이고, 베오방음 매니저는 상시 동석하지 않습니다.
--   구매자·판매자가 대화방에서 '베오방음 부르기'를 누르면 그 방에만
--   manager_requested = true 로 표시되고 시스템 안내 메시지 1건이 남습니다.
--   관리자 화면(admin.html)은 manager_requested = true 인 '호출된 방'을 기본으로 보여주고,
--   배지(새 메시지·하단 메뉴)도 호출된 방 기준으로 집계합니다.
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 테이블·함수 본문은 고치지 않습니다)
--   1) public.market_chat_rooms · public.market_chat_messages 두 테이블 + 인덱스
--      · market_chat_rooms: manager_requested boolean default false · manager_requested_at · manager_requested_by('buyer'|'seller'|null)
--   2) RLS: anon·authenticated 직접 SELECT/INSERT 차단(정책 없음 + 권한 회수).
--      모든 접근은 SECURITY DEFINER RPC 로만 통과합니다.
--   3) 연락처 마스킹 함수 beo_private.market_chat_mask(text)
--        전화번호 · 이메일 · 카톡/인스타/텔레그램 ID · 계좌번호 · 오픈채팅 초대링크 → [연락처 비공개]
--        구매자·판매자에게는 masked_body 만, 관리자에게만 원문(body)이 나갑니다.
--        (베오방음 매니저가 보낸 메시지는 공식 안내라 마스킹하지 않습니다)
--   4) RPC 8개
--        market_chat_start(p_listing_id, p_buyer_name, p_buyer_contact, p_body)
--        market_chat_open(p_token, p_room_id, p_phone, p_pin, p_seller_token, p_after_id)
--        market_chat_send(p_body, p_token, p_room_id, p_phone, p_pin, p_seller_token)
--        market_chat_request_manager(p_room_id, p_role, p_token, p_phone, p_pin)
--        market_chat_seller_rooms(p_phone, p_pin, p_seller_token)
--        market_chat_admin_rooms(p_key)
--        market_chat_admin_open(p_key, p_room_id, p_after_id)
--        market_chat_admin_send(p_key, p_room_id, p_body)
--   5) 시스템 안내 메시지(sender_role = 'system') — 베오방음 부르기 요청 시 1건
--   6) Realtime — supabase_realtime publication 에 두 테이블을 조건부 추가하고,
--      메시지 저장 때 realtime.send 로 'market-chat-<room_id>' 공개 채널에 내용 없는 핑만 쏩니다.
--      (realtime.send 가 없는 환경이면 조용히 건너뜁니다 — 화면은 4초 폴링으로도 그대로 동작)
--   · 구매자 채팅방 토큰은 sha256 해시(buyer_token_hash)만 저장. 원문은 market_chat_start 응답에 1회만 나옵니다.
--   · 판매자 인증은 07-market-self-manage.sql 의 market_seller_auth(번호+4자리 PIN)와
--     listings.manage_token_hash(관리 링크 토큰, sha256)를 그대로 재사용합니다.
--   · 전체가 한 트랜잭션입니다. 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · 되돌리기: 파일 맨 아래 [ROLLBACK] 참고.
-- =============================================================================

begin;

set local search_path = public, extensions, pg_temp;

create extension if not exists pgcrypto;

-- 0) 사전 점검 ---------------------------------------------------------------
do $$
begin
  if not exists (select 1 from information_schema.tables
                  where table_schema = 'public' and table_name = 'listings') then
    raise exception 'public.listings 테이블을 찾을 수 없습니다. Supabase 프로젝트(beo-used-market)가 맞는지 확인하세요.';
  end if;
  if not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                  where n.nspname = 'public' and p.proname = 'market_admin') then
    raise notice '참고: public.market_admin 이 아직 없습니다 — 01-schema·02-admin-key 를 먼저 적용하세요.';
  end if;
  if not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                  where n.nspname = 'public' and p.proname = 'market_seller_auth') then
    raise notice '참고: public.market_seller_auth(07-market-self-manage.sql)가 아직 없습니다 — 07 을 먼저 적용하세요.';
  end if;
end $$;

-- 1) 테이블 ------------------------------------------------------------------
create table if not exists public.market_chat_rooms (
  id                   uuid primary key default gen_random_uuid(),
  listing_id           uuid not null references public.listings(id) on delete cascade,
  buyer_token_hash     text not null unique,
  buyer_name           text not null,
  buyer_contact        text not null,            -- 원문 — 관리자 화면에서만 내려간다
  buyer_contact_hash   text,
  listing_snapshot     jsonb not null default '{}'::jsonb,
  seller_name          text,
  seller_contact       text,                     -- 방을 열 때 매물에 적힌 판매자 연락처 스냅샷
  status               text not null default 'open',
  buyer_last_seen_at   timestamptz,
  seller_last_seen_at  timestamptz,
  admin_last_seen_at   timestamptz,
  last_message_at      timestamptz,
  last_message_preview text,
  manager_requested    boolean not null default false,   -- 베오방음 부르기 — 이 방만 매니저가 합류
  manager_requested_at timestamptz,
  manager_requested_by text,                              -- 'buyer' | 'seller' | null
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  constraint market_chat_rooms_manager_requested_by_chk
    check (manager_requested_by is null or manager_requested_by in ('buyer', 'seller'))
);

-- 이미 이 파일을 한 번 실행했던 환경에서도 1:1+부르기 컬럼이 빠지지 않게 (멱등)
alter table public.market_chat_rooms add column if not exists manager_requested    boolean not null default false;
alter table public.market_chat_rooms add column if not exists manager_requested_at timestamptz;
alter table public.market_chat_rooms add column if not exists manager_requested_by text;

do $$
begin
  if not exists (select 1 from pg_constraint
                  where conrelid = 'public.market_chat_rooms'::regclass
                    and conname = 'market_chat_rooms_manager_requested_by_chk') then
    alter table public.market_chat_rooms
      add constraint market_chat_rooms_manager_requested_by_chk
      check (manager_requested_by is null or manager_requested_by in ('buyer', 'seller'));
  end if;
end $$;

create table if not exists public.market_chat_messages (
  id           bigint generated always as identity primary key,
  room_id      uuid not null references public.market_chat_rooms(id) on delete cascade,
  sender_role  text not null,
  sender_name  text,
  body         text not null,                    -- 원문 — 관리자 응답에만
  masked_body  text not null,                    -- 구매자·판매자 응답에 나가는 가림본
  masked       boolean not null default false,   -- 가림이 일어났는지
  created_at   timestamptz not null default now(),
  constraint market_chat_messages_sender_role_check
    check (sender_role in ('buyer', 'seller', 'manager', 'system'))
);

-- 예전 3자 버전(manager 까지만 허용) 제약이 남아 있으면 system 포함으로 교체 (멱등)
do $$
declare v_def text;
begin
  select pg_get_constraintdef(oid) into v_def
    from pg_constraint
   where conrelid = 'public.market_chat_messages'::regclass
     and conname = 'market_chat_messages_sender_role_check';
  if v_def is not null and v_def not like '%system%' then
    alter table public.market_chat_messages drop constraint market_chat_messages_sender_role_check;
    alter table public.market_chat_messages
      add constraint market_chat_messages_sender_role_check
      check (sender_role in ('buyer', 'seller', 'manager', 'system'));
  end if;
end $$;

create index if not exists market_chat_rooms_listing_idx   on public.market_chat_rooms (listing_id);
create index if not exists market_chat_rooms_recent_idx    on public.market_chat_rooms ((coalesce(last_message_at, created_at)) desc);
create index if not exists market_chat_rooms_contact_idx   on public.market_chat_rooms (listing_id, buyer_contact_hash);
create index if not exists market_chat_rooms_requested_idx on public.market_chat_rooms ((coalesce(last_message_at, created_at)) desc) where manager_requested = true;
create index if not exists market_chat_messages_room_idx   on public.market_chat_messages (room_id, id);
create index if not exists market_chat_messages_recent_idx on public.market_chat_messages (room_id, created_at);

-- 2) RLS · 권한 — anon·authenticated 직접 접근 차단 ----------------------------
--    정책을 하나도 만들지 않는다 = RLS 를 켠 테이블은 전부 거부.
--    SECURITY DEFINER RPC(소유자 postgres)만 테이블을 읽고 쓴다.
alter table public.market_chat_rooms    enable row level security;
alter table public.market_chat_messages enable row level security;

do $$
declare r text;
begin
  foreach r in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('revoke all on table public.market_chat_rooms from %I', r);
      execute format('revoke all on table public.market_chat_messages from %I', r);
      execute format('revoke all on sequence public.market_chat_messages_id_seq from %I', r);
    end if;
  end loop;
end $$;

revoke all on table public.market_chat_rooms    from public;
revoke all on table public.market_chat_messages from public;

-- 3) 내부 도우미 — beo_private (anon 실행 불가 스키마) --------------------------
create schema if not exists beo_private;

-- 연락처 숫자 정규화 (010-1234-5678 → 01012345678)
create or replace function beo_private.market_chat_norm_contact(p text)
returns text
language sql
immutable
as $$
  select nullif(regexp_replace(coalesce(p, ''), '[^0-9]', '', 'g'), '')
$$;

-- 연락처 패턴 마스킹 — 상대에게는 이 결과(masked_body)만 보인다
create or replace function beo_private.market_chat_mask(p_text text)
returns text
language plpgsql
immutable
set search_path = public, extensions, pg_temp
as $$
declare
  s    text := coalesce(p_text, '');
  m    text[];
  cand text;
begin
  if s = '' then
    return s;
  end if;

  -- ① 이메일
  s := regexp_replace(s, '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '[연락처 비공개]', 'g');

  -- ② 오픈채팅 · 메신저 초대 링크
  s := regexp_replace(s, '(?i)(https?://)?(open\.kakao\.com|link\.kakao\.com|band\.us|t\.me|toss\.me|pay\.naver\.com|kko\.to)/[^[:space:]]+', '[연락처 비공개]', 'g');

  -- ③ 카카오톡 ID — "카톡 abc123" · "카톡ID: abc" · "kakao: abc" (뒤에 한글이 오는 "카톡으로" 는 그대로)
  s := regexp_replace(s, '(?i)(?<![가-힣A-Za-z])(카카오톡|카톡|카카오|오픈채팅|오픈톡|오픈카톡|kakaotalk|kakao|openchat)([[:space:]]*(ID|아이디|계정)?[[:space:]]*[:：=]?[[:space:]]*@?[A-Za-z0-9_.-]{2,})', '[연락처 비공개]', 'g');

  -- ④ 인스타 · 텔레그램 등 메신저 ID
  s := regexp_replace(s, '(?i)(?<![A-Za-z])(instagram|인스타그램|인스타|telegram|텔레그램|텔레|whatsapp|왓츠앱|wechat|위챗|discord|디스코드)([[:space:]]*(ID|아이디|계정)?[[:space:]]*[:：=]?[[:space:]]*@?[A-Za-z0-9_.-]{2,})', '[연락처 비공개]', 'g');

  -- ⑤ 휴대폰 · 유선 · 대표번호
  s := regexp_replace(s, '(?<![0-9])01[016789][-. ]?[0-9]{3,4}[-. ]?[0-9]{4}(?![0-9])', '[연락처 비공개]', 'g');
  s := regexp_replace(s, '(?<![0-9])0[2-6][0-9]?[-. ][0-9]{3,4}[-. ][0-9]{4}(?![0-9])', '[연락처 비공개]', 'g');
  s := regexp_replace(s, '(?<![0-9])1[5-8][0-9]{2}[-. ]?[0-9]{4}(?![0-9])', '[연락처 비공개]', 'g');

  -- ⑥ 구분자 없는 긴 숫자열 (계좌번호·번호만 적은 경우 · 10~16자리)
  s := regexp_replace(s, '(?<![0-9])[0-9]{10,16}(?![0-9])', '[연락처 비공개]', 'g');

  -- ⑦ 구분자가 있는 계좌번호 (110-123-456789 · 3333-01-1234567 …) — 숫자 10자리 이상만.
  --    날짜(2026-12-27 …)·시간은 건드리지 않는다.
  for m in select regexp_matches(s, '(?<![0-9])[0-9]{2,6}(?:[- ][0-9]{2,7}){2,3}(?![0-9])', 'g') loop
    cand := m[1];
    if length(regexp_replace(cand, '[^0-9]', '', 'g')) >= 10
       and cand !~ '^(19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}' then
      s := replace(s, cand, '[연락처 비공개]');
    end if;
  end loop;

  return s;
end $$;

-- Realtime 핑 — 메시지 내용 없이 "새 메시지가 있다"는 신호만 보낸다. 실패해도 저장은 그대로.
create or replace function beo_private.market_chat_ping(p_room_id uuid, p_event text default 'message')
returns void
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
begin
  begin
    if to_regprocedure('realtime.send(jsonb,text,text,boolean)') is not null then
      perform realtime.send(
        jsonb_build_object('room_id', p_room_id, 'event', p_event, 'at', now()),
        'chat_ping',
        'market-chat-' || p_room_id::text,
        false
      );
    end if;
  exception when others then
    null;   -- realtime 을 쓸 수 없는 환경이어도 메시지 저장은 성공한다
  end;
end $$;

-- 구매자·판매자에게 내려가는 메시지 1건 (가림본만)
create or replace function beo_private.market_chat_msg_json(m public.market_chat_messages)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'id', m.id,
    'sender_role', m.sender_role,
    'sender_name', coalesce(nullif(m.sender_name, ''), case m.sender_role when 'buyer' then '구매자' when 'seller' then '판매자' when 'system' then '안내' else '베오방음 매니저' end),
    'body', m.masked_body,
    'masked', m.masked,
    'created_at', m.created_at
  )
$$;

-- 관리자에게 내려가는 메시지 1건 (원문 + 가림본 + 가림 여부)
create or replace function beo_private.market_chat_admin_msg_json(m public.market_chat_messages)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'id', m.id,
    'sender_role', m.sender_role,
    'sender_name', coalesce(nullif(m.sender_name, ''), case m.sender_role when 'buyer' then '구매자' when 'seller' then '판매자' when 'system' then '안내' else '베오방음 매니저' end),
    'body', m.body,
    'masked_body', m.masked_body,
    'masked', m.masked,
    'created_at', m.created_at
  )
$$;

-- 4) RPC — 구매자: 채팅방 만들기 -----------------------------------------------
--    반환: { ok:true, room_id, chat_token, room, message }
--    · chat_token 원문(32자리 hex)은 이 응답에 1회만 나오고 DB 에는 sha256 해시만 남는다.
create or replace function public.market_chat_start(
  p_listing_id    uuid,
  p_buyer_name    text,
  p_buyer_contact text,
  p_body          text
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_listing public.listings%rowtype;
  v_lj      jsonb;
  v_name    text := left(btrim(coalesce(p_buyer_name, '')), 20);
  v_contact text := left(btrim(coalesce(p_buyer_contact, '')), 40);
  v_cdigit  text;
  v_raw     text := btrim(coalesce(p_body, ''));
  v_body    text;
  v_mbody   text;
  v_masked  boolean;
  v_tok     text;
  v_hash    text;
  v_chash   text;
  v_room_id uuid;
  v_msg_id  bigint;
  v_now     timestamptz := now();
  v_recent  int;
  v_snap    jsonb;
begin
  if p_listing_id is null then
    return jsonb_build_object('ok', false, 'error', 'bad_listing');
  end if;
  select * into v_listing from public.listings where id = p_listing_id;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found', 'message', '매물을 찾을 수 없습니다.');
  end if;
  if coalesce(v_listing.status, '') not in ('active', 'reserved') then
    return jsonb_build_object('ok', false, 'error', 'listing_unavailable', 'message', '지금은 채팅 문의를 받지 않는 매물입니다.');
  end if;
  if length(v_name) < 1 then
    return jsonb_build_object('ok', false, 'error', 'bad_name', 'message', '닉네임을 입력해 주세요.');
  end if;
  v_cdigit := beo_private.market_chat_norm_contact(v_contact);
  if v_cdigit is null or length(v_cdigit) < 8 then
    return jsonb_build_object('ok', false, 'error', 'bad_contact', 'message', '연락처를 정확히 입력해 주세요.');
  end if;
  if length(v_raw) < 1 then
    return jsonb_build_object('ok', false, 'error', 'bad_body', 'message', '첫 메시지를 입력해 주세요.');
  end if;
  if length(v_raw) > 1000 then
    return jsonb_build_object('ok', false, 'error', 'too_long', 'message', '메시지는 1,000자까지 보낼 수 있어요.');
  end if;
  v_body := v_raw;

  -- 같은 연락처가 같은 매물에 10분 안에 새 방을 5개 넘게 만들지 못하게 (도배 방지)
  v_chash := encode(digest(v_cdigit, 'sha256'), 'hex');
  select count(*) into v_recent
    from public.market_chat_rooms r
   where r.listing_id = p_listing_id
     and r.buyer_contact_hash = v_chash
     and r.created_at > v_now - interval '10 minutes';
  if v_recent >= 5 then
    return jsonb_build_object('ok', false, 'error', 'too_frequent', 'message', '잠시 후 다시 시도해 주세요.');
  end if;

  v_lj := to_jsonb(v_listing);
  v_snap := jsonb_build_object(
    'id', v_lj->'id',
    'title', v_lj->'title',
    'brand', v_lj->'brand',
    'width_mm', v_lj->'width_mm',
    'depth_mm', v_lj->'depth_mm',
    'height_mm', v_lj->'height_mm',
    'region', v_lj->'region',
    'region_detail', v_lj->'region_detail',
    'price', v_lj->'price',
    'status', v_lj->'status'
  );

  v_tok  := encode(gen_random_bytes(16), 'hex');
  v_hash := encode(digest(v_tok, 'sha256'), 'hex');

  insert into public.market_chat_rooms (
    listing_id, buyer_token_hash, buyer_name, buyer_contact, buyer_contact_hash,
    listing_snapshot, seller_name, seller_contact,
    buyer_last_seen_at, last_message_at, created_at, updated_at
  ) values (
    p_listing_id, v_hash, v_name, v_contact, v_chash,
    v_snap,
    v_lj->>'seller_name',
    coalesce(v_lj->>'seller_contact', v_lj->>'seller_phone'),
    v_now, v_now, v_now, v_now
  ) returning id into v_room_id;

  v_mbody  := beo_private.market_chat_mask(v_body);
  v_masked := (v_mbody is distinct from v_body);
  insert into public.market_chat_messages (room_id, sender_role, sender_name, body, masked_body, masked, created_at)
  values (v_room_id, 'buyer', v_name, v_body, v_mbody, v_masked, v_now)
  returning id into v_msg_id;

  update public.market_chat_rooms
     set last_message_at = v_now,
         last_message_preview = left(v_mbody, 80),
         updated_at = v_now
   where id = v_room_id;

  perform beo_private.market_chat_ping(v_room_id, 'new_room');

  return jsonb_build_object(
    'ok', true,
    'room_id', v_room_id,
    'chat_token', v_tok,
    'room', jsonb_build_object(
      'id', v_room_id,
      'listing_id', p_listing_id,
      'listing', v_snap,
      'buyer_name', v_name,
      'role', 'buyer',
      'status', 'open',
      'manager_requested', false,
      'manager_requested_at', null,
      'manager_requested_by', null,
      'created_at', v_now
    ),
    'message', jsonb_build_object(
      'id', v_msg_id,
      'sender_role', 'buyer',
      'sender_name', v_name,
      'body', v_mbody,
      'masked', v_masked,
      'created_at', v_now
    )
  );
end $$;

-- 5) RPC — 채팅방 열기 · 새 메시지 받기 (구매자 토큰 / 판매자 인증) ----------------
--    · p_token(구매자 전용 링크 토큰)          → 구매자
--    · p_room_id + p_seller_token(관리 링크 토큰) → 판매자
--    · p_room_id + p_phone + p_pin              → 판매자
--    · p_after_id 를 주면 그 id 보다 큰 메시지만 (폴링·실시간 갱신용)
--    · 열 때 안 읽은 상대 메시지가 있으면 내 last_seen 을 지금으로
create or replace function public.market_chat_open(
  p_token        text   default null,
  p_room_id      uuid   default null,
  p_phone        text   default null,
  p_pin          text   default null,
  p_seller_token text   default null,
  p_after_id     bigint default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_room   public.market_chat_rooms%rowtype;
  v_role   text;
  v_auth   jsonb;
  v_phone  text;
  v_lid    uuid;
  v_tok    text := btrim(coalesce(p_token, ''));
  v_stok   text := btrim(coalesce(p_seller_token, ''));
  v_msgs   jsonb;
  v_limit  int := 200;
begin
  if length(v_tok) >= 16 then
    select * into v_room from public.market_chat_rooms
     where buyer_token_hash = encode(digest(v_tok, 'sha256'), 'hex');
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'buyer';

  elsif v_stok <> '' then
    if p_room_id is null then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    select r.* into v_room
      from public.market_chat_rooms r
      join public.listings l on l.id = r.listing_id
     where r.id = p_room_id
       and l.manage_token_hash = encode(digest(v_stok, 'sha256'), 'hex')
       and l.manage_token_revoked_at is null;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'seller';

  else
    if p_room_id is null then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_auth := public.market_seller_auth(p_phone, p_pin);
    if not coalesce((v_auth->>'ok')::boolean, false) then
      return v_auth;
    end if;
    v_phone := beo_private.market_chat_norm_contact(p_phone);
    select r.* into v_room
      from public.market_chat_rooms r
      join public.listings l on l.id = r.listing_id
     where r.id = p_room_id
       and v_phone is not null
       and l.seller_phone_norm = v_phone;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'seller';
  end if;

  -- 안 읽은 상대 메시지가 있으면 읽음 처리
  if v_role = 'buyer' then
    if exists (select 1 from public.market_chat_messages m
                where m.room_id = v_room.id and m.sender_role <> 'buyer'
                  and m.created_at > coalesce(v_room.buyer_last_seen_at, 'epoch'::timestamptz)) then
      update public.market_chat_rooms set buyer_last_seen_at = now() where id = v_room.id;
    end if;
  elsif v_role = 'seller' then
    if exists (select 1 from public.market_chat_messages m
                where m.room_id = v_room.id and m.sender_role <> 'seller'
                  and m.created_at > coalesce(v_room.seller_last_seen_at, 'epoch'::timestamptz)) then
      update public.market_chat_rooms set seller_last_seen_at = now() where id = v_room.id;
    end if;
  end if;

  if p_after_id is not null then
    select coalesce(jsonb_agg(beo_private.market_chat_msg_json(m) order by m.id), '[]'::jsonb)
      into v_msgs
      from (select * from public.market_chat_messages
             where room_id = v_room.id and id > p_after_id
             order by id asc limit v_limit) m;
  else
    select coalesce(jsonb_agg(beo_private.market_chat_msg_json(m) order by m.id), '[]'::jsonb)
      into v_msgs
      from (select * from public.market_chat_messages
             where room_id = v_room.id
             order by id desc limit v_limit) m;
  end if;

  return jsonb_build_object(
    'ok', true,
    'role', v_role,
    'room', jsonb_build_object(
      'id', v_room.id,
      'listing_id', v_room.listing_id,
      'listing', v_room.listing_snapshot,
      'buyer_name', v_room.buyer_name,
      'status', v_room.status,
      'role', v_role,
      'manager_requested', coalesce(v_room.manager_requested, false),
      'manager_requested_at', v_room.manager_requested_at,
      'manager_requested_by', v_room.manager_requested_by,
      'created_at', v_room.created_at,
      'last_message_at', v_room.last_message_at
    ),
    'messages', v_msgs
  );
end $$;

-- 6) RPC — 메시지 보내기 (구매자 토큰 / 판매자 인증) -----------------------------
--    구매자·판매자가 보낸 메시지는 서버에서 마스킹한 masked_body 로만 응답한다.
create or replace function public.market_chat_send(
  p_body         text,
  p_token        text default null,
  p_room_id      uuid default null,
  p_phone        text default null,
  p_pin          text default null,
  p_seller_token text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_room  public.market_chat_rooms%rowtype;
  v_role  text;
  v_auth  jsonb;
  v_phone text;
  v_tok   text := btrim(coalesce(p_token, ''));
  v_stok  text := btrim(coalesce(p_seller_token, ''));
  v_raw   text := btrim(coalesce(p_body, ''));
  v_mbody text;
  v_masked boolean;
  v_msg_id bigint;
  v_now   timestamptz := now();
  v_sname text;
begin
  if length(v_raw) < 1 then
    return jsonb_build_object('ok', false, 'error', 'bad_body', 'message', '메시지를 입력해 주세요.');
  end if;
  if length(v_raw) > 1000 then
    return jsonb_build_object('ok', false, 'error', 'too_long', 'message', '메시지는 1,000자까지 보낼 수 있어요.');
  end if;

  if length(v_tok) >= 16 then
    select * into v_room from public.market_chat_rooms
     where buyer_token_hash = encode(digest(v_tok, 'sha256'), 'hex');
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'buyer';
    v_sname := v_room.buyer_name;

  elsif v_stok <> '' then
    if p_room_id is null then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    select r.* into v_room
      from public.market_chat_rooms r
      join public.listings l on l.id = r.listing_id
     where r.id = p_room_id
       and l.manage_token_hash = encode(digest(v_stok, 'sha256'), 'hex')
       and l.manage_token_revoked_at is null;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'seller';

  else
    if p_room_id is null then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_auth := public.market_seller_auth(p_phone, p_pin);
    if not coalesce((v_auth->>'ok')::boolean, false) then
      return v_auth;
    end if;
    v_phone := beo_private.market_chat_norm_contact(p_phone);
    select r.* into v_room
      from public.market_chat_rooms r
      join public.listings l on l.id = r.listing_id
     where r.id = p_room_id
       and v_phone is not null
       and l.seller_phone_norm = v_phone;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    v_role := 'seller';
  end if;

  if coalesce(v_room.status, 'open') = 'closed' then
    return jsonb_build_object('ok', false, 'error', 'closed', 'message', '종료된 채팅방입니다.');
  end if;
  if v_role = 'seller' then
    v_sname := coalesce(nullif(v_room.seller_name, ''), '판매자');
  end if;

  v_mbody  := beo_private.market_chat_mask(v_raw);
  v_masked := (v_mbody is distinct from v_raw);

  insert into public.market_chat_messages (room_id, sender_role, sender_name, body, masked_body, masked, created_at)
  values (v_room.id, v_role, v_sname, v_raw, v_mbody, v_masked, v_now)
  returning id into v_msg_id;

  update public.market_chat_rooms
     set last_message_at = v_now,
         last_message_preview = left(v_mbody, 80),
         updated_at = v_now,
         buyer_last_seen_at = case when v_role = 'buyer' then v_now else buyer_last_seen_at end,
         seller_last_seen_at = case when v_role = 'seller' then v_now else seller_last_seen_at end
   where id = v_room.id;

  perform beo_private.market_chat_ping(v_room.id, 'message');

  return jsonb_build_object(
    'ok', true,
    'message', jsonb_build_object(
      'id', v_msg_id,
      'sender_role', v_role,
      'sender_name', coalesce(nullif(v_sname, ''), ''),
      'body', v_mbody,
      'masked', v_masked,
      'created_at', v_now
    )
  );
end $$;

-- 6-1) RPC — 베오방음 부르기 (구매자 토큰 / 판매자 PIN 또는 관리 링크 토큰) ----------
--    · 기본 1:1 대화에는 매니저가 없습니다. 이 RPC 를 눌렀을 때만 그 방에 매니저가 합류합니다.
--    · p_role = 'buyer' → p_token(구매자 채팅방 토큰, sha256 해시 대조)
--    · p_role = 'seller' → p_token 이 있으면 listings.manage_token_hash(관리 링크 토큰) 대조,
--                          없으면 07의 market_seller_auth(p_phone, p_pin) + 매물 판매자 번호 대조
--    · 1회만 반영(멱등): 이미 manager_requested = true 이면 already=true 로 응답하고 메시지를 또 넣지 않는다.
--    · 요청 시 manager_requested = true · manager_requested_at = now() · manager_requested_by = role
--      + 시스템 안내 메시지 1건 "베오방음 매니저에게 이전설치·중개 도움을 요청했습니다." (sender_role = 'system')
create or replace function public.market_chat_request_manager(
  p_room_id uuid,
  p_role    text,
  p_token   text default null,
  p_phone   text default null,
  p_pin     text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_room  public.market_chat_rooms%rowtype;
  v_role  text := lower(btrim(coalesce(p_role, '')));
  v_tok   text := btrim(coalesce(p_token, ''));
  v_auth  jsonb;
  v_phone text;
  v_now   timestamptz := now();
  v_text  constant text := '베오방음 매니저에게 이전설치·중개 도움을 요청했습니다.';
  v_msg   public.market_chat_messages%rowtype;
begin
  if p_room_id is null or v_role not in ('buyer', 'seller') then
    return jsonb_build_object('ok', false, 'error', 'invalid');
  end if;

  if v_role = 'buyer' then
    if length(v_tok) < 16 then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
    select * into v_room from public.market_chat_rooms
     where id = p_room_id
       and buyer_token_hash = encode(digest(v_tok, 'sha256'), 'hex');
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;

  else
    if v_tok <> '' then
      select r.* into v_room
        from public.market_chat_rooms r
        join public.listings l on l.id = r.listing_id
       where r.id = p_room_id
         and l.manage_token_hash = encode(digest(v_tok, 'sha256'), 'hex')
         and l.manage_token_revoked_at is null;
      if not found then
        return jsonb_build_object('ok', false, 'error', 'invalid');
      end if;
    else
      v_auth := public.market_seller_auth(p_phone, p_pin);
      if not coalesce((v_auth->>'ok')::boolean, false) then
        return v_auth;
      end if;
      v_phone := beo_private.market_chat_norm_contact(p_phone);
      select r.* into v_room
        from public.market_chat_rooms r
        join public.listings l on l.id = r.listing_id
       where r.id = p_room_id
         and v_phone is not null
         and l.seller_phone_norm = v_phone;
      if not found then
        return jsonb_build_object('ok', false, 'error', 'invalid');
      end if;
    end if;
  end if;

  if coalesce(v_room.status, 'open') = 'closed' then
    return jsonb_build_object('ok', false, 'error', 'closed', 'message', '종료된 채팅방입니다.');
  end if;

  if coalesce(v_room.manager_requested, false) then
    return jsonb_build_object('ok', true, 'already', true,
      'manager_requested', true,
      'manager_requested_at', v_room.manager_requested_at,
      'manager_requested_by', v_room.manager_requested_by,
      'message', null);
  end if;

  update public.market_chat_rooms
     set manager_requested = true,
         manager_requested_at = v_now,
         manager_requested_by = v_role,
         updated_at = v_now
   where id = v_room.id;

  insert into public.market_chat_messages (room_id, sender_role, sender_name, body, masked_body, masked, created_at)
  values (v_room.id, 'system', '안내', v_text, v_text, false, v_now)
  returning * into v_msg;

  update public.market_chat_rooms
     set last_message_at = v_now,
         last_message_preview = v_text,
         buyer_last_seen_at = case when v_role = 'buyer' then v_now else buyer_last_seen_at end,
         seller_last_seen_at = case when v_role = 'seller' then v_now else seller_last_seen_at end
   where id = v_room.id;

  perform beo_private.market_chat_ping(v_room.id, 'manager_requested');

  return jsonb_build_object(
    'ok', true,
    'already', false,
    'manager_requested', true,
    'manager_requested_at', v_now,
    'manager_requested_by', v_role,
    'message', beo_private.market_chat_msg_json(v_msg)
  );
end $$;

-- 7) RPC — 판매자: 내 매물 채팅방 목록 + 안 읽은 수 ------------------------------
create or replace function public.market_chat_seller_rooms(
  p_phone        text default null,
  p_pin          text default null,
  p_seller_token text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_auth  jsonb;
  v_phone text;
  v_lid   uuid;
  v_tok   text := btrim(coalesce(p_seller_token, ''));
  v_rows  jsonb;
begin
  if v_tok <> '' then
    select l.seller_phone_norm, l.id into v_phone, v_lid
      from public.listings l
     where l.manage_token_hash = encode(digest(v_tok, 'sha256'), 'hex')
       and l.manage_token_revoked_at is null
     limit 1;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
  else
    v_auth := public.market_seller_auth(p_phone, p_pin);
    if not coalesce((v_auth->>'ok')::boolean, false) then
      return v_auth;
    end if;
    v_phone := beo_private.market_chat_norm_contact(p_phone);
  end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id,
           'listing_id', r.listing_id,
           'listing_title', coalesce(r.listing_snapshot->>'title', ''),
           'listing', r.listing_snapshot,
           'buyer_name', r.buyer_name,
           'last_message_preview', coalesce(r.last_message_preview, ''),
           'last_message_at', coalesce(r.last_message_at, r.created_at),
           'status', r.status,
           'manager_requested', coalesce(r.manager_requested, false),
           'manager_requested_at', r.manager_requested_at,
           'manager_requested_by', r.manager_requested_by,
           'created_at', r.created_at,
           'unread', (select count(*) from public.market_chat_messages m
                       where m.room_id = r.id and m.sender_role <> 'seller'
                         and m.created_at > coalesce(r.seller_last_seen_at, 'epoch'::timestamptz))
         ) order by coalesce(r.last_message_at, r.created_at) desc), '[]'::jsonb)
    into v_rows
    from public.market_chat_rooms r
    join public.listings l on l.id = r.listing_id
   where (v_phone is not null and l.seller_phone_norm = v_phone)
      or (v_lid is not null and l.id = v_lid);

  return jsonb_build_object('ok', true, 'rooms', v_rows);
end $$;

-- 8) RPC — 관리자: 채팅방 목록 (전체 + 호출된 방 기준 카운트) ---------------------
--    · manager_requested / manager_requested_at / manager_requested_by 를 함께 내려준다.
--    · unread 는 전체 방 안 읽음 합, unread_called · called_count 는 '베오방음을 부른 방' 기준
--      (관리자 화면의 새 메시지·하단 메뉴 배지는 unread_called 를 쓴다)
create or replace function public.market_chat_admin_rooms(p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk jsonb;
  v_rows jsonb;
  v_unread int := 0;
  v_unread_called int := 0;
  v_called int := 0;
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id,
           'listing_id', r.listing_id,
           'listing_title', coalesce(r.listing_snapshot->>'title', ''),
           'listing', r.listing_snapshot,
           'buyer_name', r.buyer_name,
           'buyer_contact', r.buyer_contact,
           'seller_name', coalesce(nullif(r.seller_name, ''), to_jsonb(l)->>'seller_name', ''),
           'seller_contact', coalesce(nullif(r.seller_contact, ''), to_jsonb(l)->>'seller_contact', to_jsonb(l)->>'seller_phone', ''),
           'last_message_preview', coalesce(r.last_message_preview, ''),
           'last_message_at', coalesce(r.last_message_at, r.created_at),
           'status', r.status,
           'manager_requested', coalesce(r.manager_requested, false),
           'manager_requested_at', r.manager_requested_at,
           'manager_requested_by', r.manager_requested_by,
           'created_at', r.created_at,
           'unread', (select count(*) from public.market_chat_messages m
                       where m.room_id = r.id and m.sender_role <> 'manager'
                         and m.created_at > coalesce(r.admin_last_seen_at, 'epoch'::timestamptz))
         ) order by coalesce(r.last_message_at, r.created_at) desc), '[]'::jsonb)
    into v_rows
    from public.market_chat_rooms r
    join public.listings l on l.id = r.listing_id;

  select coalesce(sum((x->>'unread')::int), 0) into v_unread
    from jsonb_array_elements(v_rows) x;

  select coalesce(sum(case when (x->>'manager_requested')::boolean then (x->>'unread')::int else 0 end), 0),
         count(*) filter (where (x->>'manager_requested')::boolean)
    into v_unread_called, v_called
    from jsonb_array_elements(v_rows) x;

  return jsonb_build_object('ok', true, 'rooms', v_rows, 'unread', v_unread,
                            'unread_called', v_unread_called, 'called_count', v_called);
end $$;

-- 9) RPC — 관리자: 채팅방 열기 (원문 · 구매자/판매자 연락처 원문 포함) --------------
create or replace function public.market_chat_admin_open(
  p_key      text,
  p_room_id  uuid,
  p_after_id bigint default null
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk  jsonb;
  v_room public.market_chat_rooms%rowtype;
  v_lj   jsonb;
  v_msgs jsonb;
  v_limit int := 200;
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;

  select * into v_room from public.market_chat_rooms where id = p_room_id;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  if exists (select 1 from public.market_chat_messages m
              where m.room_id = v_room.id and m.sender_role <> 'manager'
                and m.created_at > coalesce(v_room.admin_last_seen_at, 'epoch'::timestamptz)) then
    update public.market_chat_rooms set admin_last_seen_at = now() where id = v_room.id;
  end if;

  select to_jsonb(l) into v_lj from public.listings l where l.id = v_room.listing_id;

  if p_after_id is not null then
    select coalesce(jsonb_agg(beo_private.market_chat_admin_msg_json(m) order by m.id), '[]'::jsonb)
      into v_msgs
      from (select * from public.market_chat_messages
             where room_id = v_room.id and id > p_after_id
             order by id asc limit v_limit) m;
  else
    select coalesce(jsonb_agg(beo_private.market_chat_admin_msg_json(m) order by m.id), '[]'::jsonb)
      into v_msgs
      from (select * from public.market_chat_messages
             where room_id = v_room.id
             order by id desc limit v_limit) m;
  end if;

  return jsonb_build_object(
    'ok', true,
    'room', jsonb_build_object(
      'id', v_room.id,
      'listing_id', v_room.listing_id,
      'listing', v_room.listing_snapshot,
      'buyer_name', v_room.buyer_name,
      'buyer_contact', v_room.buyer_contact,
      'seller_name', coalesce(nullif(v_room.seller_name, ''), v_lj->>'seller_name', ''),
      'seller_contact', coalesce(nullif(v_room.seller_contact, ''), v_lj->>'seller_contact', v_lj->>'seller_phone', ''),
      'status', v_room.status,
      'manager_requested', coalesce(v_room.manager_requested, false),
      'manager_requested_at', v_room.manager_requested_at,
      'manager_requested_by', v_room.manager_requested_by,
      'created_at', v_room.created_at,
      'last_message_at', v_room.last_message_at
    ),
    'messages', v_msgs
  );
end $$;

-- 10) RPC — 관리자: 베오방음 매니저 이름으로 메시지 보내기 --------------------------
--     매니저 메시지는 공식 안내라 마스킹하지 않는다(masked_body = body).
create or replace function public.market_chat_admin_send(
  p_key     text,
  p_room_id uuid,
  p_body    text
)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_chk   jsonb;
  v_room  public.market_chat_rooms%rowtype;
  v_raw   text := btrim(coalesce(p_body, ''));
  v_msg_id bigint;
  v_now   timestamptz := now();
begin
  v_chk := public.market_admin(p_key, 'list', null::jsonb);
  if not coalesce((v_chk->>'ok')::boolean, false) then
    return jsonb_build_object('ok', false, 'error', coalesce(v_chk->>'error', 'unauthorized'));
  end if;
  if length(v_raw) < 1 then
    return jsonb_build_object('ok', false, 'error', 'bad_body', 'message', '메시지를 입력해 주세요.');
  end if;
  if length(v_raw) > 1000 then
    return jsonb_build_object('ok', false, 'error', 'too_long', 'message', '메시지는 1,000자까지 보낼 수 있어요.');
  end if;

  select * into v_room from public.market_chat_rooms where id = p_room_id;
  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;
  if coalesce(v_room.status, 'open') = 'closed' then
    return jsonb_build_object('ok', false, 'error', 'closed', 'message', '종료된 채팅방입니다.');
  end if;

  insert into public.market_chat_messages (room_id, sender_role, sender_name, body, masked_body, masked, created_at)
  values (v_room.id, 'manager', '베오방음 매니저', v_raw, v_raw, false, v_now)
  returning id into v_msg_id;

  update public.market_chat_rooms
     set last_message_at = v_now,
         last_message_preview = left(v_raw, 80),
         updated_at = v_now,
         admin_last_seen_at = v_now
   where id = v_room.id;

  perform beo_private.market_chat_ping(v_room.id, 'message');

  return jsonb_build_object(
    'ok', true,
    'message', jsonb_build_object(
      'id', v_msg_id,
      'sender_role', 'manager',
      'sender_name', '베오방음 매니저',
      'body', v_raw,
      'masked_body', v_raw,
      'masked', false,
      'created_at', v_now
    )
  );
end $$;

-- 11) Realtime — supabase_realtime publication 조건부 추가 ----------------------
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    if not (select puballtables from pg_publication where pubname = 'supabase_realtime') then
      if not exists (select 1 from pg_publication_tables
                      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'market_chat_messages') then
        execute 'alter publication supabase_realtime add table public.market_chat_messages';
      end if;
      if not exists (select 1 from pg_publication_tables
                      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'market_chat_rooms') then
        execute 'alter publication supabase_realtime add table public.market_chat_rooms';
      end if;
    end if;
    raise notice 'supabase_realtime publication 준비 완료';
  else
    raise notice 'supabase_realtime publication 이 없습니다 — 화면은 4초 폴링으로 동작합니다';
  end if;
exception when others then
  raise notice 'supabase_realtime publication 추가를 건너뜁니다: %', sqlerrm;
end $$;

-- 12) 실행 직후 자체 점검 (읽기 전용) -------------------------------------------
do $$
declare n_fn int; n_tbl int; n_col int;
begin
  select count(*) into n_tbl from information_schema.tables
   where table_schema = 'public' and table_name in ('market_chat_rooms', 'market_chat_messages');
  select count(*) into n_col from information_schema.columns
   where table_schema = 'public' and table_name = 'market_chat_rooms'
     and column_name in ('manager_requested', 'manager_requested_at', 'manager_requested_by');
  select count(*) into n_fn from pg_proc p join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public' and p.proname in ('market_chat_start', 'market_chat_open', 'market_chat_send',
         'market_chat_request_manager', 'market_chat_seller_rooms', 'market_chat_admin_rooms',
         'market_chat_admin_open', 'market_chat_admin_send');
  raise notice '점검 — 채팅 테이블 %/2 · 부르기 컬럼 %/3 · RPC %/8 (8개여야 정상)', n_tbl, n_col, n_fn;
end $$;

commit;

-- =============================================================================
-- [적용 후 검증 SQL] — Supabase SQL Editor 에서 그대로 실행해 결과를 확인
--
-- -- 1) 테이블·RLS·함수·부르기 컬럼 확인
-- select tablename, rowsecurity from pg_tables
--  where schemaname = 'public' and tablename in ('market_chat_rooms', 'market_chat_messages');
-- select column_name, data_type, column_default from information_schema.columns
--  where table_schema = 'public' and table_name = 'market_chat_rooms'
--    and column_name in ('manager_requested','manager_requested_at','manager_requested_by');
-- select proname, pg_get_function_identity_arguments(oid) as args
--   from pg_proc where pronamespace = 'public'::regnamespace
--    and proname in ('market_chat_start','market_chat_open','market_chat_send','market_chat_request_manager',
--                    'market_chat_seller_rooms','market_chat_admin_rooms','market_chat_admin_open','market_chat_admin_send');
--
-- -- 2) anon 은 테이블을 직접 못 읽는다 (둘 다 0 이어야 정상)
-- select has_table_privilege('anon', 'public.market_chat_rooms', 'select') as rooms_anon_select,
--        has_table_privilege('anon', 'public.market_chat_messages', 'select') as msgs_anon_select;
--
-- -- 3) 마스킹 함수가 연락처를 가리는지 (전부 [연락처 비공개] 가 나와야 정상)
-- select beo_private.market_chat_mask('010-1234-5678 로 연락주세요') as phone,
--        beo_private.market_chat_mask('abc@naver.com') as email,
--        beo_private.market_chat_mask('카톡 abc123') as kakao,
--        beo_private.market_chat_mask('110-123-456789') as account,
--        beo_private.market_chat_mask('2026-12-27 14:30 맞는 시간?') as date_kept;
--
-- -- 4-1) 호출된 방만 집계되는지 (manager_requested true 인 방만 called_count·unread_called 에)
-- select id, manager_requested, manager_requested_by,
--        (select count(*) from market_chat_messages m where m.room_id = r.id and m.sender_role = 'system') as sys_msgs
--   from market_chat_rooms r order by created_at desc limit 10;
--
-- -- 4) realtime publication 에 들어갔는지
-- select tablename from pg_publication_tables where pubname = 'supabase_realtime'
--    and tablename in ('market_chat_messages', 'market_chat_rooms');
--
-- -- 5) anon 으로 RPC 가 보이는지 (터미널)
-- -- curl -s -X POST "https://jbqilpvxdzizumjvzgvm.supabase.co/rest/v1/rpc/market_chat_open" \
-- --   -H "apikey: sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Authorization: Bearer sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Content-Type: application/json" -d '{"p_token":"0"}'
-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 것만 지웁니다 (채팅 기록도 함께 사라집니다)
-- begin;
-- drop function if exists public.market_chat_admin_send(text, uuid, text);
-- drop function if exists public.market_chat_admin_open(text, uuid, bigint);
-- drop function if exists public.market_chat_admin_rooms(text);
-- drop function if exists public.market_chat_seller_rooms(text, text, text);
-- drop function if exists public.market_chat_request_manager(uuid, text, text, text, text);
-- drop function if exists public.market_chat_send(text, text, uuid, text, text, text);
-- drop function if exists public.market_chat_open(text, uuid, text, text, text, bigint);
-- drop function if exists public.market_chat_start(uuid, text, text, text);
-- drop function if exists beo_private.market_chat_admin_msg_json(public.market_chat_messages);
-- drop function if exists beo_private.market_chat_msg_json(public.market_chat_messages);
-- drop function if exists beo_private.market_chat_ping(uuid, text);
-- drop function if exists beo_private.market_chat_mask(text);
-- drop function if exists beo_private.market_chat_norm_contact(text);
-- drop table if exists public.market_chat_messages;
-- drop table if exists public.market_chat_rooms;
-- -- (선택) publication 에서 빼기
-- -- alter publication supabase_realtime drop table public.market_chat_messages;
-- -- alter publication supabase_realtime drop table public.market_chat_rooms;
-- commit;
-- =============================================================================
