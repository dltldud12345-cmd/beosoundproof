-- ============================================================
-- 베오방음 · 이전설치 견적 수정 저장 라우팅 개통 (2026-12-17)
-- Supabase Dashboard > SQL Editor 에 이 파일 전체를 붙여 실행하세요.
-- 실행 위치: postgres 롤 (이미 운영 DB에 적용된 내용과 같은 정본입니다)
--
-- 무엇을 하나
--   public.relocation_admin 껍데기(wrapper)에 p_action = 'update' 만 추가합니다.
--   수정 로직은 새로 만들지 않고 기존 beo_private.relocation_admin_update 하나로 넘깁니다
--   (중복 구현·컬럼 화이트리스트 불일치 방지).
--   list / status / delete 는 예전과 똑같이 beo_private.relocation_admin 으로 그대로 넘깁니다.
--
-- 왜 필요했나
--   · admin.html 은 저장할 때 ① relocation_admin + p_action "update" → ② relocation_admin_update
--     → ③ quote_admin 순서로 시도합니다. 2026-12-17 이전 서버는 ①에 {"ok":false,"error":"unknown action"}
--     을 돌려줬고, 실제 저장은 ②가 하고 있었습니다(즉 저장 자체는 되고 있었습니다).
--   · 이 파일을 적용하면 ①이 바로 성공해 실패 요청 1회가 사라지고, 두 경로가 같은 함수를 씁니다.
--
-- 안전장치·성질
--   · 함수 본문(body)을 읽어 고치는 방식이 아니라 껍데기만 다시 씁니다. 실행 전 함수가 없거나
--     시그니처가 다르면 create or replace 가 새로 만들어 버리므로, 아래 0) 확인 결과가 1행인지 먼저 보세요.
--   · security definer + search_path 고정(public, beo_private) — 기존 껍데기와 같습니다.
--   · 실행 전후 관리자 시도 제한 가드(beo_guard_start / beo_guard_finish)는 그대로 돕니다.
--   · 권한(proacl)은 create or replace 로 유지됩니다. anon(publishable 키)이 부르는 정상 경로입니다.
--   · 되돌리기: 아래 90) 블록(주석 해제 후 실행) — 2026-12-11 20_admin_guard.sql 이 만든 원래 껍데기로 복원.
--
-- 2026-12-17 실측 결과 (운영 DB · publishable 키)
--   · list                      → HTTP 200 {"ok":true,...} 185건(검증용 1건 포함)
--   · relocation_admin update   → HTTP 200 {"ok":true,"id":...} · 목록 재조회에서 값 반영 확인
--   · relocation_admin_update   → HTTP 200 {"ok":true,"id":...} (같은 함수로 위임)
--   · status(new → contacted)   → HTTP 200 {"ok":true} · 원래 값 복원 확인
--   · 틀린 키로 update          → HTTP 200 {"ok":false,"error":"unauthorized"} (가드 집계 정상)
--   · 라이브 admin.html ✏️수정 저장 → DB updated_at 갱신 확인
-- ============================================================

-- 0) 적용 전 확인 — 아래가 1행이어야 합니다(껍데기·원본이 각각 존재).
select n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where p.proname in ('relocation_admin', 'relocation_admin_update')
   and n.nspname in ('public', 'beo_private')
 order by 1, 2;

begin;

create or replace function public.relocation_admin(
  p_key text, p_action text default 'list', p_payload jsonb default '{}'::jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, beo_private
as $fn$
declare v jsonb; r jsonb;
begin
  v := beo_private.beo_guard_start('relocation_admin');
  if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
  if lower(btrim(coalesce(p_action, ''))) = 'update' then
    r := beo_private.relocation_admin_update(p_key, coalesce(p_payload, '{}'::jsonb));
  else
    r := beo_private.relocation_admin(p_key, p_action, p_payload);
  end if;
  perform beo_private.beo_guard_finish('relocation_admin', r);
  return r;
end $fn$;

commit;

notify pgrst, 'reload schema';

-- 적용 후 확인 (선택) — cfg 가 'search_path=public, beo_private', public_exec 가 true 여야 합니다.
select pg_get_function_identity_arguments(p.oid) as args,
       coalesce(array_to_string(p.proconfig, ' | '), '-') as cfg,
       (p.proacl is null) as public_exec
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public' and p.proname = 'relocation_admin';

-- ============================================================
-- 90) 되돌리기 — 2026-12-11 20_admin_guard.sql 의 원래 껍데기로 복원 (update 라우팅만 제거)
-- ============================================================
-- begin;
-- create or replace function public.relocation_admin(
--   p_key text, p_action text default 'list', p_payload jsonb default '{}'::jsonb)
-- returns jsonb
-- language plpgsql
-- security definer
-- set search_path = public, beo_private
-- as $fn$
-- declare v jsonb; r jsonb;
-- begin
--   v := beo_private.beo_guard_start('relocation_admin');
--   if not coalesce((v->>'ok')::boolean, false) then return v - 'ip'; end if;
--   r := beo_private.relocation_admin(p_key, p_action, p_payload);
--   perform beo_private.beo_guard_finish('relocation_admin', r);
--   return r;
-- end $fn$;
-- commit;
-- notify pgrst, 'reload schema';
