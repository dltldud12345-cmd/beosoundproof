-- =============================================================================
-- 08-care-delete.sql — 고객케어 개별 삭제 (2026-12-27)
--   feat/care-admin-delete-20261227 (다닐) · 테스트 건 정리용
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서 참고: 01-schema → 02-admin-key → 04-relocation → 05-care-token
--   → 06-admin-update-route → (20_admin_guard 적용분 뒤) → 07-market-self-manage → 이 파일.
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 함수·테이블·컬럼은 고치지 않습니다)
--   1) 고객케어(care-admin.html) `고객 문의` 개별 항목을 지우는 RPC 하나를 새로 만듭니다.
--        public.care_inquiry_delete(p_key text, p_id text) → jsonb
--          · 관리자 키 검증은 05-care-token.sql 의 care_admin 과 같은 방식입니다
--            (public.market_admin.id = 1 의 key_hash 와 extensions.crypt 비교).
--          · 키가 틀리면 {"ok":false,"error":"unauthorized"}, id 가 uuid 가 아니면 "bad_id",
--            없는 id 면 "not_found", 지웠으면 {"ok":true,"id":...}.
--   2) 고객케어 카드(주문/상담요청서) 삭제는 새로 만들지 않습니다 —
--      admin.html 이 이미 쓰는 public.relocation_admin(p_action = 'delete') 를 그대로 씁니다.
--      relocation_quotes 1건을 지우면 care_inquiries.quote_id 의 on delete cascade 로
--      그 주문의 고객 문의도 함께 지워지고, 그 주문의 케어 토큰(전용 링크)도 함께 사라집니다.
--
-- ■ 안전장치·성질
--   · 물리 삭제(delete) 입니다. 되돌리기 없음 — 지운 문의는 복구하지 못합니다.
--   · 전체가 한 트랜잭션입니다 — 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · SECURITY DEFINER + search_path 고정(public, extensions, pg_temp) — 05-care-token.sql 과 같습니다.
--   · anon(publishable 키)은 이 함수만 부를 수 있고, 표에 직접 접근하지는 못합니다(05 그대로).
--     관리자 키를 통과해야만 delete 가 실행됩니다.
--   · 되돌리기: 파일 맨 아래 [ROLLBACK] — 이 파일이 만든 함수 하나만 지웁니다.
-- =============================================================================

-- 0) 적용 전 확인 — 아래가 0행이어야 합니다(같은 이름·시그니처 함수가 아직 없음).
select n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
   and p.proname = 'care_inquiry_delete';

begin;

create or replace function public.care_inquiry_delete(p_key text, p_id text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  v_ok boolean;
  v_id uuid;
begin
  select exists (
    select 1 from public.market_admin
     where id = 1 and key_hash = extensions.crypt(coalesce(p_key, ''), key_hash)
  ) into v_ok;

  if not v_ok then
    return jsonb_build_object('ok', false, 'error', 'unauthorized');
  end if;

  begin
    v_id := btrim(coalesce(p_id, ''))::uuid;
  exception when others then
    return jsonb_build_object('ok', false, 'error', 'bad_id');
  end;

  delete from public.care_inquiries ci
   where ci.id = v_id;

  if not found then
    return jsonb_build_object('ok', false, 'error', 'not_found');
  end if;

  return jsonb_build_object('ok', true, 'id', v_id);
end;
$$;

revoke all on function public.care_inquiry_delete(text, text) from public;
grant execute on function public.care_inquiry_delete(text, text) to anon, authenticated;

-- 1) 실행 직후 자체 점검 (읽기 전용 — 결과를 캡처해 두세요) ----------------------
do $$
declare n_fn int; n_inq int;
begin
  select count(*) into n_fn from pg_proc p join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public' and p.proname = 'care_inquiry_delete';
  select count(*) into n_inq from public.care_inquiries;
  raise notice '점검 — care_inquiry_delete 함수: %개 (1이어야 정상) · 현재 고객 문의: %건', n_fn, n_inq;
end $$;

commit;

notify pgrst, 'reload schema';

-- =============================================================================
-- [적용 후 검증 SQL] — Supabase SQL Editor 에서 하나씩 풀어 실행해 결과를 확인
--
-- -- 1) 함수·설정 — cfg 가 'search_path=public, extensions, pg_temp', secdef 가 true 여야 정상
-- select p.proname, pg_get_function_identity_arguments(p.oid) as args,
--        coalesce(array_to_string(p.proconfig, ' | '), '-') as cfg,
--        p.prosecdef as secdef
--   from pg_proc p join pg_namespace n on n.oid = p.pronamespace
--  where n.nspname = 'public' and p.proname = 'care_inquiry_delete';
--
-- -- 2) 틀린 키 — {"ok": false, "error": "unauthorized"} 가 나와야 정상
-- select public.care_inquiry_delete('wrong-key', '00000000-0000-0000-0000-000000000000');
--
-- -- 3) 없는 id — {"ok": false, "error": "not_found"} 가 나와야 정상
-- --    (관리자 키는 SQL Editor 에 직접 적지 않고, 4) 의 화면 삭제로 확인해도 됩니다)
-- -- select public.care_inquiry_delete('<관리자 키>', '00000000-0000-0000-0000-000000000000');
--
-- -- 4) 실제 삭제 전후 — 지우기 전에 문의 1건의 id·quote_id·내용을 적어 두고,
-- --    care-admin.html `고객 문의` 항목에서 `삭제` → `삭제 확정` 후 다시 조회
-- select id, quote_id, status, left(message, 30) as msg, created_at
--   from public.care_inquiries order by created_at desc limit 20;
--
-- -- 5) anon(publishable 키)으로 함수가 보이는지 (터미널)
-- -- curl -s -X POST "https://jbqilpvxdzizumjvzgvm.supabase.co/rest/v1/rpc/care_inquiry_delete" \
-- --   -H "apikey: sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Authorization: Bearer sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" \
-- --   -H "Content-Type: application/json" -d '{"p_key":"wrong-key","p_id":"00000000-0000-0000-0000-000000000000"}'
-- --   → {"ok":false,"error":"unauthorized"} (함수가 없을 때의 PGRST202 대신 이 응답이면 적용 완료)
-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 함수 하나만 지웁니다 (05-care-token.sql 함수·데이터 무영향)
-- begin;
-- drop function if exists public.care_inquiry_delete(text, text);
-- commit;
-- notify pgrst, 'reload schema';
-- =============================================================================
