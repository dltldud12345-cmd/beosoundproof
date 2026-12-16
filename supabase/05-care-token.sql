-- ============================================================
-- 베오방음 · 고객 케어 전용 페이지 토큰 연동 (2026-12-16)
-- Supabase Dashboard > SQL Editor 에 이 파일 전체를 붙여 실행하세요.
-- 실행 순서: 01-schema.sql → 02-admin-key.sql → 04-relocation.sql → 05-care-token.sql
--
-- 설계 원칙 (01·04 와 같습니다)
--   * 추가만 합니다 — 새 컬럼·새 테이블·새 함수만 만듭니다. 기존 테이블의 컬럼이나
--     기존 함수(relocation_submit·relocation_admin)는 고치지 않습니다.
--     문제가 생기면 이 파일이 만든 객체만 지우면 원래 상태로 돌아갑니다.
--   * anon(공개 키)은 테이블에 직접 접근할 수 없습니다(RLS 켬 + 권한 회수).
--     고객 페이지는 get_customer_care 하나만 쓰고, 토큰 1건 + 전화번호 뒤 4자리를 통과한
--     '그 주문 1건'의 허용된 항목만 받습니다. 목록 함수도, 토큰 없는 조회도 없습니다.
--   * 토큰은 32자리 난수(128bit)입니다. 두 주문에 같은 토큰이 붙지 않게 유니크 인덱스를 겁니다.
--   * 접수 메모는 화이트리스트 태그만 골라 내보냅니다.
--     [승인](대표 할인)·[결제링크] 같은 내부 메모는 고객에게 가지 않습니다.
-- ============================================================

create extension if not exists pgcrypto;

-- ---------------- 1. 주문별 케어 토큰 · 링크 ----------------
-- care_phone4 : 전화번호 뒤 4자리 확인을 요구할지 (주문별 옵션, 기본 켜짐)
-- care_link_3d · care_link_bp : 관리자 화면이 문자로 보내는 그 3D·도면 링크를 그대로 저장해
--   고객 페이지가 같은 화면을 열게 합니다(고객 페이지가 링크를 새로 만들지 않음).
alter table public.relocation_quotes add column if not exists care_token    text;
alter table public.relocation_quotes add column if not exists care_token_at timestamptz;
alter table public.relocation_quotes add column if not exists care_phone4   boolean not null default true;
alter table public.relocation_quotes add column if not exists care_link_3d  text;
alter table public.relocation_quotes add column if not exists care_link_bp  text;

create unique index if not exists relocation_care_token_key
  on public.relocation_quotes (care_token)
  where care_token is not null;

alter table public.relocation_quotes drop constraint if exists relocation_care_token_chk;
alter table public.relocation_quotes add constraint relocation_care_token_chk
  check (care_token is null or care_token ~ '^[0-9a-f]{32}$');

-- ---------------- 2. 고객 문의 ----------------
create table if not exists public.care_inquiries (
  id         uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  quote_id   uuid not null references public.relocation_quotes(id) on delete cascade,
  message    text not null,
  status     text not null default 'new',
  reply      text,
  replied_at timestamptz,
  constraint care_inq_msg_chk    check (char_length(message) between 5 and 2000),
  constraint care_inq_reply_chk  check (reply is null or char_length(reply) <= 2000),
  constraint care_inq_status_chk check (status in ('new', 'read', 'replied'))
);

create index if not exists care_inquiries_quote_idx  on public.care_inquiries (quote_id, created_at desc);
create index if not exists care_inquiries_status_idx on public.care_inquiries (status, created_at desc);

alter table public.care_inquiries enable row level security;
revoke all on public.care_inquiries from anon, authenticated;

-- ============================================================
-- 3. 고객 페이지 조회 — 토큰 1건 + 전화번호 뒤 4자리
--    돌려주는 것: 그 주문 1건의 허용 항목 + 그 주문에 달린 문의·답변
-- ============================================================
create or replace function public.get_customer_care(p_token text, p_phone4 text default null)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_q     public.relocation_quotes;
  v_memo  text;
  v_sim   jsonb;
  v_p4    text;
  v_inq   jsonb;
begin
  if p_token is null or char_length(btrim(p_token)) < 20 then
    return jsonb_build_object('ok', false, 'error', 'invalid_token');
  end if;

  select * into v_q
    from public.relocation_quotes q
   where q.care_token = btrim(p_token)
   limit 1;

  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  v_p4 := right(regexp_replace(coalesce(v_q.customer_phone, ''), '\D', '', 'g'), 4);

  if coalesce(v_q.care_phone4, true) then
    if coalesce(btrim(p_phone4), '') = '' then
      return jsonb_build_object('ok', false, 'error', 'need_phone4');
    end if;
    if right(regexp_replace(btrim(p_phone4), '\D', '', 'g'), 4) <> v_p4 then
      return jsonb_build_object('ok', false, 'error', 'bad_phone4');
    end if;
  end if;

  /* 고객에게 보여도 되는 메모 태그만 추린다 ([승인]·[결제링크] 등은 제외) */
  select coalesce(string_agg(s.t, E'\n' order by s.ord), '')
    into v_memo
    from regexp_split_to_table(coalesce(v_q.memo, ''), '\r?\n') with ordinality as s(t, ord)
   where s.t ~ '^\s*\[(SIM_SPEC|구분|진행|설치일|금액|결제·증빙|케어[123]|시뮬레이터|설계도|창문|조명|중앙등|문|아트보드 3면|라인타공 1면|바닥마감재|추가 옵션)\]';

  begin
    select (regexp_match(v_memo, '\[SIM_SPEC\]\s*(\{[^\n\r]*\})'))[1]::jsonb into v_sim;
  exception when others then
    v_sim := null;
  end;

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', i.id,
           'at', i.created_at,
           'message', i.message,
           'reply', i.reply,
           'replied_at', i.replied_at
         ) order by i.created_at desc), '[]'::jsonb)
    into v_inq
    from (
      select ci.id, ci.message, ci.reply, ci.replied_at, ci.created_at
        from public.care_inquiries ci
       where ci.quote_id = v_q.id
       order by ci.created_at desc
       limit 20
    ) i;

  return jsonb_build_object(
    'ok', true,
    'order', jsonb_build_object(
      'order_no',       'BEO ' || to_char((v_q.created_at at time zone 'Asia/Seoul'), 'YYYY.MM.DD'),
      'name',           coalesce(v_q.customer_name, ''),
      'phone_masked',   regexp_replace(coalesce(v_q.customer_phone, ''), '\d(?=\d{4}$)', '*', 'g'),
      'created_at',     v_q.created_at,
      'status',         coalesce(v_q.status, 'new'),
      'booth_type',     coalesce(v_q.booth_type, ''),
      'brand',          coalesce(v_q.brand, ''),
      'width_mm',       v_q.width_mm,
      'depth_mm',       v_q.depth_mm,
      'height_mm',      v_q.height_mm,
      'region',         coalesce(v_q.to_region, ''),
      'floor',          coalesce(v_q.to_floor, ''),
      'elevator',       coalesce(v_q.to_elevator, ''),
      'desired_date',   v_q.desired_date,
      'memo',           v_memo,
      'sim',            coalesce(v_sim, '{}'::jsonb),
      'link_3d',        coalesce(v_q.care_link_3d, ''),
      'link_bp',        coalesce(v_q.care_link_bp, ''),
      'phone_checked',  coalesce(v_q.care_phone4, true)
    ),
    'inquiries', v_inq
  );
end;
$$;

-- ============================================================
-- 4. 고객 문의 접수 — 같은 토큰·전화번호 뒤 4자리로만
-- ============================================================
create or replace function public.care_inquiry_submit(p_token text, p_phone4 text, p_message text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_q      public.relocation_quotes;
  v_msg    text;
  v_recent integer;
  v_id     uuid;
begin
  if p_token is null or char_length(btrim(p_token)) < 20 then
    return jsonb_build_object('ok', false, 'error', 'invalid_token');
  end if;

  select * into v_q
    from public.relocation_quotes q
   where q.care_token = btrim(p_token)
   limit 1;

  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  if coalesce(v_q.care_phone4, true) then
    if coalesce(btrim(p_phone4), '') = '' then
      return jsonb_build_object('ok', false, 'error', 'need_phone4');
    end if;
    if right(regexp_replace(btrim(p_phone4), '\D', '', 'g'), 4)
       <> right(regexp_replace(coalesce(v_q.customer_phone, ''), '\D', '', 'g'), 4) then
      return jsonb_build_object('ok', false, 'error', 'bad_phone4');
    end if;
  end if;

  v_msg := btrim(coalesce(p_message, ''));
  if char_length(v_msg) < 5 then
    return jsonb_build_object('ok', false, 'error', 'too_short');
  end if;
  if char_length(v_msg) > 2000 then
    v_msg := left(v_msg, 2000);
  end if;

  /* 같은 주문에서 10분에 5건이 넘으면 막는다 (연타·자동 입력 방지) */
  select count(*) into v_recent
    from public.care_inquiries ci
   where ci.quote_id = v_q.id
     and ci.created_at > now() - interval '10 minutes';
  if v_recent >= 5 then
    return jsonb_build_object('ok', false, 'error', 'too_many');
  end if;

  insert into public.care_inquiries (quote_id, message)
  values (v_q.id, v_msg)
  returning id into v_id;

  return jsonb_build_object('ok', true, 'id', v_id, 'at', now());
end;
$$;

-- ============================================================
-- 5. 관리자 — 토큰 발급/회수, 문의 조회·답변 (기존 relocation_admin 키 해시 사용)
-- ============================================================
create or replace function public.care_admin(p_key text, p_action text, p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_ok    boolean;
  v_id    uuid;
  v_token text;
  v_out   jsonb;
begin
  select exists (
    select 1 from public.market_admin
     where id = 1 and key_hash = extensions.crypt(coalesce(p_key, ''), key_hash)
  ) into v_ok;

  if not v_ok then
    return jsonb_build_object('ok', false, 'error', 'unauthorized');
  end if;

  if p_payload ? 'id' then
    begin
      v_id := (p_payload->>'id')::uuid;
    exception when others then
      return jsonb_build_object('ok', false, 'error', 'bad_id');
    end;
  end if;

  if p_action in ('issue', 'revoke', 'reply', 'read') and v_id is null then
    return jsonb_build_object('ok', false, 'error', 'bad_id');
  end if;

  if p_action = 'issue' then
    /* 이미 발급한 토큰은 그대로 둔다 — 고객에게 보낸 링크가 갑자기 죽지 않게.
       새 링크가 필요하면 revoke 후 issue. */
    update public.relocation_quotes q
       set care_token    = coalesce(q.care_token, encode(extensions.gen_random_bytes(16), 'hex')),
           care_token_at = coalesce(q.care_token_at, now()),
           care_link_3d  = coalesce(nullif(btrim(coalesce(p_payload->>'link_3d', '')), ''), q.care_link_3d),
           care_link_bp  = coalesce(nullif(btrim(coalesce(p_payload->>'link_bp', '')), ''), q.care_link_bp),
           updated_at    = now()
     where q.id = v_id
    returning q.care_token into v_token;

    if v_token is null then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;

    return jsonb_build_object('ok', true, 'token', v_token,
                              'path', 'care-beta.html?token=' || v_token);

  elsif p_action = 'revoke' then
    update public.relocation_quotes q
       set care_token = null, care_token_at = null, updated_at = now()
     where q.id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    return jsonb_build_object('ok', true);

  elsif p_action = 'phone4' then
    update public.relocation_quotes q
       set care_phone4 = case when p_payload->>'on' in ('true', 'false')
                              then (p_payload->>'on')::boolean else true end,
           updated_at = now()
     where q.id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    return jsonb_build_object('ok', true);

  elsif p_action = 'state' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'id', s.id,
             'token', s.care_token,
             'token_at', s.care_token_at,
             'phone4', s.care_phone4,
             'has_3d', (s.care_link_3d is not null and s.care_link_3d <> ''),
             'has_bp', (s.care_link_bp is not null and s.care_link_bp <> ''),
             'inquiries_new', s.inquiries_new,
             'inquiries_all', s.inquiries_all,
             'last_inquiry_at', s.last_inquiry_at
           )), '[]'::jsonb)
      into v_out
      from (
        select q.id, q.care_token, q.care_token_at, q.care_phone4, q.care_link_3d, q.care_link_bp,
               (select count(*) from public.care_inquiries ci
                 where ci.quote_id = q.id and ci.status = 'new') as inquiries_new,
               (select count(*) from public.care_inquiries ci2
                 where ci2.quote_id = q.id) as inquiries_all,
               (select max(ci3.created_at) from public.care_inquiries ci3
                 where ci3.quote_id = q.id) as last_inquiry_at
          from public.relocation_quotes q
         where q.care_token is not null
      ) s;
    return jsonb_build_object('ok', true, 'orders', v_out);

  elsif p_action = 'inquiries' then
    select coalesce(jsonb_agg(jsonb_build_object(
             'id', x.id,
             'quote_id', x.quote_id,
             'customer_name', x.customer_name,
             'customer_phone', x.customer_phone,
             'message', x.message,
             'status', x.status,
             'reply', x.reply,
             'replied_at', x.replied_at,
             'created_at', x.created_at
           ) order by x.created_at desc), '[]'::jsonb)
      into v_out
      from (
        select ci.id, ci.quote_id, ci.message, ci.status, ci.reply, ci.replied_at, ci.created_at,
               q.customer_name, q.customer_phone
          from public.care_inquiries ci
          join public.relocation_quotes q on q.id = ci.quote_id
         where v_id is null or ci.quote_id = v_id
         order by ci.created_at desc
         limit 100
      ) x;
    return jsonb_build_object('ok', true, 'inquiries', v_out);

  elsif p_action = 'reply' then
    update public.care_inquiries ci
       set reply      = left(btrim(coalesce(p_payload->>'reply', '')), 2000),
           replied_at = now(),
           status     = 'replied'
     where ci.id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    return jsonb_build_object('ok', true);

  elsif p_action = 'read' then
    update public.care_inquiries ci
       set status = case when ci.status = 'new' then 'read' else ci.status end
     where ci.id = v_id;
    if not found then
      return jsonb_build_object('ok', false, 'error', 'not_found');
    end if;
    return jsonb_build_object('ok', true);
  end if;

  return jsonb_build_object('ok', false, 'error', 'unknown action');
end;
$$;

grant execute on function public.get_customer_care(text, text)        to anon, authenticated;
grant execute on function public.care_inquiry_submit(text, text, text) to anon, authenticated;
grant execute on function public.care_admin(text, text, jsonb)         to anon, authenticated;

-- ============================================================
-- 확인용 (실행 후 아래 select 를 하나씩 풀어 확인)
-- ============================================================
-- select column_name, data_type from information_schema.columns
--  where table_schema = 'public' and table_name = 'relocation_quotes'
--    and column_name like 'care%';
-- select p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
--  where n.nspname = 'public' and p.proname in ('get_customer_care','care_inquiry_submit','care_admin');
-- select count(*) from public.care_inquiries;
