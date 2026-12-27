-- =============================================================================
-- 10-telegram-notify.sql — 실시간 접수 알림(텔레그램 봇) DB 트리거 (pg_net)
--   2026-12-27 · feat/telegram-notify-20261227 (다닐)
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서 참고: 01-schema → 02-admin-key → 04-relocation → 05-care-token
--   → 06-admin-update-route → 07-market-self-manage → 08-care-delete → (이 파일)
--
-- ■ 연결 방법은 두 가지입니다 — **하나만** 쓰세요 (둘 다 붙이면 알림이 두 번 옵니다)
--   A) Dashboard UI · Database → Webhooks (SQL 불필요 · 3분 가이드 4단계 참고)
--        · Table: relocation_quotes / listings / care_inquiries (+ 추후 market_chat_rooms)
--        · Events: Insert · Type: HTTP Request · Method: POST
--        · URL: https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram
--        · HTTP Header: x-webhook-secret = <TELEGRAM_WEBHOOK_SECRET 과 같은 값>
--   B) 이 파일(SQL · pg_net) — 아래 전체를 실행하고 맨 아래 4) 설정 INSERT 를 한 번 실행
--        · 이미 A 로 Webhook 을 만든 표가 있으면 그 Webhook 을 먼저 지우세요.
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 테이블·함수 본문은 고치지 않습니다)
--   1) beo_private.telegram_notify_config — Edge Function URL·시크릿 보관(1행 · anon 접근 불가)
--   2) beo_private.tg_beo_notify_telegram() — AFTER INSERT 마다 pg_net 으로
--      notify-telegram Edge Function 에 {type:'INSERT', table, schema, record} 를 비동기 POST
--      · 실패해도 접수 저장은 절대 막지 않습니다 (예외를 삼키고 경고만 남김)
--      · 설정 행이 없거나 enabled=false 면 아무 일도 하지 않습니다 (끄기 스위치)
--   3) AFTER INSERT 트리거 beo_notify_telegram 를 아래 표 중 "실제로 있는 표"에만 붙입니다
--      relocation_quotes · listings · care_inquiries · market_chat_rooms(09-market-chat.sql 적용 후)
--      → 09 가 아직 적용 전이라 market_chat_rooms 가 없으면 건너뛰고 NOTICE 만 출력합니다.
--        나중에 09 를 적용한 뒤 이 파일을 한 번 더 실행하면 그때 자동으로 붙습니다(멱등).
--
-- ■ 안전장치
--   · 전체가 한 트랜잭션입니다 — 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · 시크릿·토큰은 이 파일(git)에 넣지 않습니다. 4) 설정 INSERT 를 SQL Editor 에서만 실행하세요.
--   · beo_private 스키마는 anon·authenticated 가 읽지 못합니다(RLS + 권한 회수).
--   · 되돌리기: 맨 아래 [ROLLBACK] 블록.
-- =============================================================================

begin;

set local search_path = public, extensions, beo_private, pg_temp;

-- 0) 사전 점검 — pg_net 확장이 없으면 켜고, 정말 안 되면 여기서 멈춥니다 ----------
do $$
begin
  if not exists (select 1 from pg_extension where extname = 'pg_net') then
    begin
      execute 'create extension if not exists pg_net';
      raise notice 'pg_net 확장을 켰습니다.';
    exception when others then
      raise exception 'pg_net 확장을 켤 수 없습니다 (%). Dashboard → Database → Extensions 에서 pg_net 을 켠 뒤 다시 실행하세요.', SQLERRM;
    end;
  end if;
  if not exists (
    select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
     where p.proname = 'http_post' and n.nspname = 'net'
  ) then
    raise exception 'net.http_post 함수를 찾지 못했습니다. pg_net 확장 상태를 확인하세요.';
  end if;
  raise notice 'pg_net 확인 OK';
end $$;

-- 1) 설정 보관 (1행 고정 · 비밀값은 여기에만) -------------------------------------
create schema if not exists beo_private;

create table if not exists beo_private.telegram_notify_config (
  id             smallint primary key default 1 check (id = 1),
  edge_url       text not null,
  webhook_secret text not null,
  enabled        boolean not null default true,
  updated_at     timestamptz not null default now()
);

alter table beo_private.telegram_notify_config enable row level security;
revoke all on table beo_private.telegram_notify_config from public, anon, authenticated;

-- 2) 트리거 함수 — INSERT 본문을 notify-telegram 으로 비동기 POST -----------------
create or replace function beo_private.tg_beo_notify_telegram()
returns trigger
language plpgsql
security definer
set search_path = public, extensions, beo_private, pg_temp
as $$
declare
  cfg      record;
  v_body   jsonb;
  v_headers jsonb;
  v_req    bigint;
begin
  -- 어떤 실패도 접수 저장(INSERT)을 막지 않는다
  begin
    select * into cfg
      from beo_private.telegram_notify_config
     where id = 1 and enabled;
    if not found then
      return new;   /* 4) 설정 전이거나 알림 꺼짐 — 조용히 통과 */
    end if;

    v_body := jsonb_build_object(
      'type',   'INSERT',
      'table',  tg_table_name,
      'schema', tg_table_schema,
      'record', to_jsonb(new)
    );
    v_headers := jsonb_build_object(
      'Content-Type',     'application/json',
      'x-webhook-secret', cfg.webhook_secret
    );

    v_req := net.http_post(
      url                  := cfg.edge_url,
      body                 := v_body,
      headers              := v_headers,
      timeout_milliseconds := 5000
    );
  exception when others then
    raise warning '[telegram-notify] 전송 예약 실패 (%): %', tg_table_name, SQLERRM;
  end;

  return new;
end $$;

-- 3) AFTER INSERT 트리거 — 실제로 존재하는 표에만 붙인다 (멱등 · 재실행 안전) ------
do $$
declare
  t       text;
  tbls    text[] := array['relocation_quotes', 'listings', 'care_inquiries', 'market_chat_rooms'];
  missing text[] := array[]::text[];
begin
  foreach t in array tbls loop
    if to_regclass(format('public.%I', t)) is null then
      missing := missing || t;
      raise notice '건너뜀: public.% 표가 아직 없습니다.', t;
      continue;
    end if;
    execute format('drop trigger if exists beo_notify_telegram on public.%I', t);
    execute format(
      'create trigger beo_notify_telegram after insert on public.%I for each row execute function beo_private.tg_beo_notify_telegram()',
      t
    );
    raise notice '알림 트리거 연결: public.%', t;
  end loop;

  if array_length(missing, 1) is not null then
    raise notice '아직 없는 표: % — 09-market-chat.sql 등으로 표가 생긴 뒤 이 파일을 한 번 더 실행하면 자동으로 붙습니다.', array_to_string(missing, ', ');
  end if;
end $$;

commit;

-- =============================================================================
-- 4) 설정값 넣기 ★대표님이 Supabase SQL Editor 에서 한 번만 실행★
--    (git 에는 비밀값을 절대 올리지 않습니다 — 아래 주석을 풀고 값만 바꿔 실행)
--    · webhook_secret : Supabase Secrets 의 TELEGRAM_WEBHOOK_SECRET 과 "똑같은" 값
--    · edge_url       : 함수 배포 주소 (프로젝트 ref 가 바뀌면 같이 바꿈)
-- =============================================================================
-- insert into beo_private.telegram_notify_config (id, edge_url, webhook_secret)
-- values (
--   1,
--   'https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram',
--   '여기에_TELEGRAM_WEBHOOK_SECRET_값'
-- )
-- on conflict (id) do update
--   set edge_url = excluded.edge_url,
--       webhook_secret = excluded.webhook_secret,
--       enabled = true,
--       updated_at = now();

-- 알림 잠깐 끄기 / 다시 켜기
-- update beo_private.telegram_notify_config set enabled = false, updated_at = now() where id = 1;
-- update beo_private.telegram_notify_config set enabled = true,  updated_at = now() where id = 1;

-- =============================================================================
-- [적용 후 검증 SQL] — 하나씩 주석을 풀어 실행
-- =============================================================================
-- ① 트리거가 어느 표에 붙었나 (4개 표 중 지금 있는 표 전부, tgenabled = 'O')
-- select tgrelid::regclass as table_name, tgname, tgenabled
--   from pg_trigger
--  where tgname = 'beo_notify_telegram'
--  order by 1;
--
-- ② 설정 행이 들어갔나 (webhook_secret 원문은 조회하지 않는다)
-- select id, edge_url, enabled, (webhook_secret is not null and length(webhook_secret) > 0) as has_secret, updated_at
--   from beo_private.telegram_notify_config;
--   → 0행이면 아직 4) 설정 INSERT 를 안 한 것 (이 상태에선 알림이 가지 않고, 접수 저장은 정상)
--
-- ③ 실제 발송 결과 (pg_net 응답 — 최근 것부터 · 401=시크릿 불일치, 500=Secrets 누락, 502=텔레그램 오류)
-- select id, status_code, left(coalesce(content::text, ''), 200) as body, created
--   from net._http_response
--  order by created desc
--  limit 5;
--
-- ④ (선택) 가짜 접수 1건으로 확인 — 운영 표에 데이터를 쓰지 않으려면 문서 5단계 curl 사용 권장
-- select beo_private.tg_beo_notify_telegram();  -- 직접 호출은 불가(트리거 전용) — 쓰지 마세요

-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 것만 되돌립니다 (기존 표·데이터 무접촉)
-- =============================================================================
-- begin;
-- drop trigger if exists beo_notify_telegram on public.relocation_quotes;
-- drop trigger if exists beo_notify_telegram on public.listings;
-- drop trigger if exists beo_notify_telegram on public.care_inquiries;
-- drop trigger if exists beo_notify_telegram on public.market_chat_rooms;
-- drop function if exists beo_private.tg_beo_notify_telegram();
-- drop table if exists beo_private.telegram_notify_config;
-- commit;
