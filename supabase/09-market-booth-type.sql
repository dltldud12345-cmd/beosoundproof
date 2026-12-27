-- =============================================================================
-- 09-market-booth-type.sql — 중고 매물 부스 유형(booth_type) 컬럼 (2026-12-27)
--   feat/market-booth-type-20261227 (다닐)
--
-- ■ 이 파일은 아직 운영 DB 에 적용되지 않았습니다.
--   대표님 승인 후 Supabase Dashboard (beo-used-market · jbqilpvxdzizumjvzgvm)
--   → SQL Editor 에서 이 파일 전체를 붙여 한 번 실행하세요.
--   실행 순서: 07-market-self-manage.sql 적용 뒤에 실행하세요.
--
-- ■ 지금(이 파일 적용 전에도) 부스 유형은 그대로 동작합니다.
--   index.html · admin.html 은 유형을 설명 첫 줄의 저장 태그 `[부스 유형: 슈퍼싱글]` 로 보관하고,
--   화면에는 태그를 떼고 배지로만 보여 줍니다(운영 DB 스키마 변경 없음).
--   이 파일을 적용하면 그 태그를 정식 컬럼 public.listings.booth_type 으로 옮겨 두고,
--   앞으로 들어오는 설명 태그도 트리거가 자동으로 컬럼에 반영합니다(설명에서는 태그 제거).
--
-- ■ 이 파일이 하는 일 (추가만 합니다 — 기존 RPC 이름·동작은 그대로)
--   1) public.listings 에 booth_type text 컬럼 + 값 검사(CHECK) 추가
--        허용: NULL/'' 또는 '싱글','슈퍼싱글','슈퍼싱글 플러스','더블','기타'
--   2) 기존 매물의 설명 첫 줄 `[부스 유형: X]` 태그를 booth_type 으로 옮기고 설명에서는 태그를 뺍니다.
--   3) 트리거 beo_private.market_booth_type_guard (BEFORE INSERT OR UPDATE)
--        · 설명 첫 줄에 `[부스 유형: X]` 태그가 있으면 → booth_type 에 반영하고 설명 첫 줄에서 뺀다
--        · 태그가 없으면 들어온 booth_type 을 그대로 둔다(비어 있으면 NULL)
--        · 추론(제목·설명 단어로 유형을 짐작하는 것)은 DB 가 아니라 화면에서만 한다 — 저장값을 지어내지 않는다
--        · 07 의 PIN 가드(trg_market_listings_pin_guard)와 별개 트리거라 둘 다 살아 있습니다
--   4) 공개 JSON 함수 beo_private.market_public_json 을 다시 만들어 'booth_type' 키를 추가한다
--        (07 의 같은 함수 본문 + booth_type 한 줄. market_listings_v2 · market_seller_* 가 이 함수를 씁니다)
--   5) 필터용 인덱스 public.listings (status, booth_type)
--
-- ■ 안전장치
--   · 전체가 한 트랜잭션입니다 — 중간에 실패하면 아무것도 바뀌지 않습니다.
--   · 되돌리기: 파일 맨 아래 [ROLLBACK]
-- =============================================================================

-- 0) 적용 전 확인 — public.listings 의 설명·booth_type 컬럼 상태와, 남아 있는 저장 태그 건수
select column_name, data_type
  from information_schema.columns
 where table_schema = 'public' and table_name = 'listings'
   and column_name in ('booth_type', 'description');

select count(*) as tagged_rows
  from public.listings
 where description ~ '^\s*\[(?:부스\s*)?유형\s*[:：]';

begin;

set local search_path = public, extensions, pg_temp;

-- 1) 컬럼 + 값 검사 -----------------------------------------------------------
alter table public.listings add column if not exists booth_type text;

alter table public.listings drop constraint if exists listings_booth_type_chk;
alter table public.listings add constraint listings_booth_type_chk
  check (booth_type is null or booth_type = ''
         or booth_type in ('싱글', '슈퍼싱글', '슈퍼싱글 플러스', '더블', '기타'));

-- 2) 기존 설명 태그 → booth_type, 설명에서는 태그 제거 -------------------------
with src as (
  select id,
         description,
         regexp_match(description, '^\s*\[(?:부스\s*)?유형\s*[:：]\s*([^\]]{1,24})\]') as m
    from public.listings
   where description ~ '^\s*\[(?:부스\s*)?유형\s*[:：]'
), mapped as (
  select id,
         case replace(lower(btrim(m[1])), ' ', '')
           when '싱글' then '싱글'
           when 'single' then '싱글'
           when '슈퍼싱글' then '슈퍼싱글'
           when 'supersingle' then '슈퍼싱글'
           when 'ss' then '슈퍼싱글'
           when '슈퍼싱글플러스' then '슈퍼싱글 플러스'
           when '슈퍼싱글+' then '슈퍼싱글 플러스'
           when '슈퍼싱글plus' then '슈퍼싱글 플러스'
           when 'supersingleplus' then '슈퍼싱글 플러스'
           when 'ssp' then '슈퍼싱글 플러스'
           when 'ss+' then '슈퍼싱글 플러스'
           when '더블' then '더블'
           when 'double' then '더블'
           when 'db' then '더블'
           when '기타' then '기타'
           when 'other' then '기타'
           when 'etc' then '기타'
           else null
         end as booth_type,
         regexp_replace(description, '^\s*\[(?:부스\s*)?유형\s*[:：]\s*([^\]]{1,24})\]\s*(\r?\n)?', '') as body
    from src
)
update public.listings l
   set booth_type  = coalesce(nullif(l.booth_type, ''), mm.booth_type),
       description = mm.body
  from mapped mm
 where l.id = mm.id;

-- 3) 설명 태그 → booth_type 자동 반영 트리거 --------------------------------
--    (등록: market_create_listing / 수정: market_seller_update 'edit' 모두 이 트리거를 타고 저장됩니다)
create or replace function beo_private.market_booth_type_guard()
returns trigger
language plpgsql
security definer
set search_path = public, extensions, pg_temp
as $$
declare
  m text[];
  v text;
begin
  m := regexp_match(coalesce(NEW.description, ''), '^\s*\[(?:부스\s*)?유형\s*[:：]\s*([^\]]{1,24})\]');
  if m is not null then
    v := case replace(lower(btrim(m[1])), ' ', '')
           when '싱글' then '싱글'
           when 'single' then '싱글'
           when '슈퍼싱글' then '슈퍼싱글'
           when 'supersingle' then '슈퍼싱글'
           when 'ss' then '슈퍼싱글'
           when '슈퍼싱글플러스' then '슈퍼싱글 플러스'
           when '슈퍼싱글+' then '슈퍼싱글 플러스'
           when '슈퍼싱글plus' then '슈퍼싱글 플러스'
           when 'supersingleplus' then '슈퍼싱글 플러스'
           when 'ssp' then '슈퍼싱글 플러스'
           when 'ss+' then '슈퍼싱글 플러스'
           when '더블' then '더블'
           when 'double' then '더블'
           when 'db' then '더블'
           when '기타' then '기타'
           when 'other' then '기타'
           when 'etc' then '기타'
           else null
         end;
    if v is not null then
      NEW.booth_type := v;
      NEW.description := regexp_replace(NEW.description, '^\s*\[(?:부스\s*)?유형\s*[:：]\s*([^\]]{1,24})\]\s*(\r?\n)?', '');
    end if;
  end if;
  if NEW.booth_type is not null then
    NEW.booth_type := nullif(btrim(NEW.booth_type), '');
  end if;
  return NEW;
end $$;

drop trigger if exists trg_market_listings_booth_type_guard on public.listings;
create trigger trg_market_listings_booth_type_guard
  before insert or update on public.listings
  for each row execute function beo_private.market_booth_type_guard();

-- 4) 공개 JSON 에 booth_type 추가 (07 의 market_public_json 본문 + booth_type 한 줄) ----
create or replace function beo_private.market_public_json(l public.listings)
returns jsonb
language sql
immutable
as $$
  select jsonb_build_object(
    'id', l.id,
    'title', l.title,
    'brand', l.brand,
    'booth_type', l.booth_type,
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

-- 5) 필터용 인덱스 -------------------------------------------------------------
create index if not exists listings_status_booth_type_idx on public.listings (status, booth_type);

commit;

-- =============================================================================
-- 적용 후 확인 (읽기 전용)
--   select status, booth_type, count(*) from public.listings group by 1, 2 order by 1, 2;
--   select id, booth_type, left(description, 40) from public.listings order by created_at desc limit 5;
--   -- anon 키로: POST /rest/v1/rpc/market_listings_v2 {} → 각 행에 "booth_type" 키가 보이면 정상
-- =============================================================================
-- [ROLLBACK] — 이 파일이 만든 것만 지웁니다 (옮긴 booth_type 값은 설명으로 되돌리지 않음)
-- begin;
-- drop index if exists public.listings_status_booth_type_idx;
-- drop trigger if exists trg_market_listings_booth_type_guard on public.listings;
-- drop function if exists beo_private.market_booth_type_guard();
-- -- market_public_json 은 07-market-self-manage.sql 의 같은 함수 본문을 다시 실행해 되돌립니다.
-- alter table public.listings drop constraint if exists listings_booth_type_chk;
-- alter table public.listings drop column if exists booth_type;
-- commit;
-- =============================================================================
