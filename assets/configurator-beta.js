/* =========================================================================
   BEO SOUNDPROOF — 3D 견적 시뮬레이터
   -------------------------------------------------------------------------
   [1] 단가 테이블  ← 단가를 받으면 여기 숫자만 넣으면 견적 박스가
                      자동 합산으로 바뀝니다. null 은 "상담 시 확정".
   [2] 옵션 정의
   [3] UI (옵션 패널 · 요약 · 사양 복사)
   [4] 3D 씬 (Three.js)
   ========================================================================= */

import * as THREE from './three.module.min.js';
/* 실사 PBR 시안(스튜디오 HDRI · 고해상도 텍스처 · 접촉 그림자) — 2026-12-17.
   ?pbr=0 으로 끄면 예전 화면 그대로입니다. 자세한 원칙은 모듈 머리말 참고. */
import { BEO_PBR } from './beo-studio-pbr.js?v=20261231a';
/* 2026-12-21 — 미니멀 디자이너 토이 피규어 v3 (assets/beo-character-v3.js) 미리보기.
   사람 얼굴 흉내를 버린 매트 세라믹 토이 피규어 · 골격 계약(userData.j 20키)은 v2와 동일. */
import { buildCharacter as buildCharacterV2, updateCharacter as updateCharacterV2 } from './beo-character-v3.js?v=20270102a';
const LAB_CHARACTER_ENABLED = true;

/* 2026-12-28 공홈 승격 — 룸 어쿠스틱은 베타(configurator-beta.html) 전용 기능으로 둔다.
   정식 configurator.html 도 이 파일 하나를 같이 쓰되(중복 코드 0), 룸 어쿠스틱 옵션 섹션·3D 장착·
   사양 요약·별도 상담 배지·사양 텍스트·공유 코드·저장 조합에서 모두 빠진다(화면·문구 노출 0건).
   베타 테스트와 향후 재오픈은 configurator-beta.html 그대로 — 경로로만 갈린다. */
/* 2027-01-01 — 확장자 없는 /configurator-beta 도 베타로 판별한다(GitHub Pages 가 200 으로 서빙). */
const IS_BETA_PAGE = /\/configurator-beta(?:\.html)?$/.test(location.pathname);
const ROOM_ACOUSTIC = IS_BETA_PAGE;
/* 2027-01-01 — 계약금 결제(checkout-beta.html)는 베타 페이지 전용. 정식 configurator.html 에서는
   견적 영역 #payZone · 상담 모달 .modal-pay · [data-checkout-3d] 클릭을 모두 닫아
   상담·견적 신청(quote.html) 동선만 남긴다. */
const DEPOSIT_CHECKOUT_ENABLED = IS_BETA_PAGE;
if (!DEPOSIT_CHECKOUT_ENABLED) document.querySelectorAll('.modal-pay').forEach(el => el.remove());

/* ============================ [1] 단가 · 판매가 엔진 ============================
   가격 계산은 **assets/ps-pricing.js** 한 곳에서만 한다.
   · 규격이 10cm(100mm) 커질 때마다 금액이 반드시 달라지는 분할 단가 (고정 구간 0)
   · 최소 규격 기준가 310만 / 480만 / 750만 정확
   · admin.html(단가·견적 스튜디오 · 표준 단가 계산기 · 접수 정가)도 같은 파일을 쓰므로
     화면 간 1원 오차가 없다.
   금액은 모두 부가세 포함(고객 안내가 기준)입니다.                                  */
const GRADE_KEY = { ss:'value', ssp:'standard', db:'premium' };
const PSP = window.PSPricing;
if (!PSP) throw new Error('ps-pricing.js 를 먼저 불러와야 합니다');
const PRICE_H = 2280;       // 단가 기준 높이(mm) — 높이는 판매가에 넣지 않는다
/* 2026-12-15 — 최대 규격을 4,000×4,000mm까지 넓히고,
   슬라이더(10cm)는 그대로 두되 숫자를 직접 눌러 5cm(50mm) 단위로도 넣을 수 있게 한다. */
const MAX_DIM = PSP.MAX_DIM || 4000;
const DIM_FINE = PSP.STEP_FINE || 50;
/* 실내건축업 면허 기준(1,500만 원 미만) 유지 — 총액이 이 금액 이상이면 부스 본체와
   음향·추가 품목을 분리해 맞춤 상담으로 안내한다(2026-12-15 · 결제를 막지는 않는다). */
const BIG_CONTRACT_MIN = 15000000;
/* 부스 기본가 — 규격·등급만으로 정해집니다 (운송은 맨 마지막에 따로 더함).
   최소 규격 아래로 내려간 값은 그 등급 최소 규격 금액으로 보정됩니다. */
function boothBasePrice(gkey, dim){
  return PSP.price(gkey, dim.w, dim.d);
}
/* 등급별 최소 제작 규격 (등급 카드 안내용) */
const PS_MIN = {
  value:    PSP.GRADES.value.min,
  standard: PSP.GRADES.standard.min,
  premium:  PSP.GRADES.premium.min
};

/* 옵션 판매가(부가세 포함) — admin.html PS_OPTS 와 같은 금액 */
const OPT_PRICE = {
  win600: 240000, win800: 280000, win1200: 350000, dblwin: 450000, casement: 380000,
  project: 350000, project600: 230000, flame: 220000, door: 900000, slat: 120000, railu: 100000,
  floorvib: 450000, floorvibLarge: 600000
};
/* 창 종류(state.window) → 옵션 키 */
const WIN_OPT = { none:'', '600x800':'win600', '800x800':'win800', '1200x800':'win1200', double1200:'dblwin', casement:'casement' };
/* 운송 5구간 — 김포(구래동) 출발 편도 거리 기준.
   표는 assets/ps-regions.js 한 곳에서 온다(빠른 견적·관리자와 같은 값).
   (2026-12-09: 220km~ 를 원거리 220~300km · 초원거리 300km~ 로 분리) */
const BEO_REGIONS = window.BEO_REGIONS;
if (!BEO_REGIONS) throw new Error('assets/ps-regions.js 를 먼저 불러와야 합니다');
const SHIP = BEO_REGIONS.SHIP.map(s => ({ v: s.k, label: s.l, sub: s.d + ' · ' + s.t, add: s.add }));

/* ============================ [2] 옵션 정의 ============================ */
/* 등급별 용도 기준 — 2026-12-06(3단 라인업).
   · 01 도어 1짝 · 02 정면 2중·도어 2짝 · 03 4면 2중·도어 2짝 (그 위 등급 표기는 넣지 않음)
   · 드럼은 등급 표에 넣지 않고 별도 상담으로 안내합니다 */
const MODELS = [
  { id:'ss',  name:'슈퍼싱글',       w:1500, d:1800, tag:'주력',     door:'도어 1짝',          use:'보컬·성악·방송·청력검사실 · 주간 피아노·현악' },
  { id:'ssp', name:'슈퍼싱글 플러스', w:2000, d:2000, tag:'차음 상위', door:'정면 2중 · 도어 2짝', use:'문 방향 소리 2중 차단 · 피아노·현악·목관·미디' },
  { id:'db',  name:'더블',           w:2200, d:2400, tag:'고차음',   door:'4면 2중 · 도어 2짝', use:'심야 연주까지 고려한 구성 · 그랜드피아노·금관·스튜디오' }
];

/* 색은 여기에 한 줄만 추가하면 패널·3D·사양 요약에 동시에 반영됩니다.
   아트보드 = 실제 멜란지 흡음 펠트 견본 / 라인타공 = RG-LT3203 8종 */
/* 아트보드 6색 — 2026-12-28 실물 샘플판(비앤비 아트보드 비방염·방염 12색 중 뉴트럴 6색) 정본.
   · 연베이지 · 진베이지 · 연그레이 · 진그레이 · 화이트 · 블랙 (인기 없는 원색은 쓰지 않는다).
   · 배열 순서 = 공유 링크(?s=) 인덱스 정본(option-select.js ARTBOARD 와 동일).
     새 색 진베이지(beige_d)는 기존 링크를 깨지 않도록 **맨 뒤에 추가**.
   · 화면 표시 순서는 ARTBOARD_UI.
   · hex·rough 는 IMG_0805/0806 실물 멜란지 펠트 색감에 맞춘 값(진그레이가 먹색으로 보이지 않도록 #6E6D6B).
   2027-01-01 색온도 보정 — 샘플판(IMG_0805·0806)의 흰 펠트는 누린 크림이 아닌 중성 흰색이라
     white #F2EEE5 → #EFEEEA · gray_l #C3C0B8 → #C6C5C1 로 중성화(화이트·연그레이가 4000K에서도 제 색으로). */
const ARTBOARD = [
  { v:'beige',   label:'연베이지', sub:'기본', hex:'#DCC8A4', rough:0.97 },
  { v:'white',   label:'화이트',   sub:'',     hex:'#EFEEEA', rough:0.96 },
  { v:'gray_l',  label:'연그레이', sub:'',     hex:'#C6C5C1', rough:0.97 },
  { v:'gray_d',  label:'진그레이', sub:'',     hex:'#6E6D6B', rough:0.96 },
  { v:'black',   label:'블랙',     sub:'',     hex:'#26292C', rough:0.95 },
  { v:'beige_d', label:'진베이지', sub:'',     hex:'#B8926E', rough:0.97 }
];
const AB_LEGACY = { charcoal:'gray_d' };
/* 이전 명칭(구 라벨)로 넘어온 링크 호환 — ?bb= 에 구 표기가 실려도 새 키로 받는다 */
const AB_LABEL_LEGACY = { '\uCC28\uCF5C':'gray_d', '\uB77C\uC774\uD2B8\uADF8\uB808\uC774':'gray_l' };
const ARTBOARD_UI = ['beige','beige_d','gray_l','gray_d','white','black'].map(v => ARTBOARD.find(a => a.v === v)).filter(Boolean);
/* 몰딩 3종 — 실제 수급 가능한 색만 사용하고, 아트보드 색에 맞춰 자동으로 골라집니다 */
/* 2027-01-01 — 화이트 몰딩 #F3EFE6 은 따뜻한 크림(탁한 화이트)이라 실물 화이트 반광 몰딩(#F7F6F3)으로 중성화. */
const MOLDING = [
  { v:'white', label:'화이트', hex:'#F7F6F3', rough:0.5 },
  { v:'maple', label:'메이플', hex:'#D9C09A', rough:0.55 },
  { v:'black', label:'블랙',   hex:'#2F3236', rough:0.46 }
];
const AB_MOLDING = { white:'white', beige:'maple', beige_d:'maple', gray_l:'white', gray_d:'black', black:'black' };
/* 라인타공 8종 → 몰딩 3종(화이트·메이플·블랙) 자동 매칭 (2026-12-05 A안)
   · 아트보드를 고르면 그 색에, 라인타공을 고르면 그 색에 맞춰
     **부스 전체 상하부·기둥 몰딩(state.molding)** 이 함께 바뀝니다 — 면별 분리가 아닙니다. */
const SLAT_MOLDING = {
  white:'white', whitewash:'white',
  maple:'maple', oak:'maple', ash:'maple',
  walnut:'black', teak:'black', dark:'black'
};
function moldForArtboard(v){ return AB_MOLDING[v] || 'white'; }
function moldForSlat(v){ return SLAT_MOLDING[v] || moldForArtboard(state.artboard); }
/* 색 무드 4종의 정본 몰딩 (2027-01-01) — 무드마다 실물 몰딩 3종(white·maple·black) 중 하나를 명시합니다.
   · 스튜디오 베스트 → 메이플 · 클린 화이트 → 화이트 · 모던 다크 → 블랙 · 블랙 & 화이트 → 블랙
   · 모던 다크(연그레이+008 다크 월넛)는 아트보드 자동 매칭(AB_MOLDING gray_l→white)만 따르면
     탁한 화이트 몰딩이 떠서 무드와 어긋났습니다 — 무드가 정한 몰딩이 아트보드 기본값보다 우선합니다.
   · 02 투톤·03 시그니처는 하단(앵커) 재질 기준(autoMoldingFor) 그대로입니다. */
function presetMoldingFor(artboard, slat){
  const p = PRESETS.find(x => x.set.artboard === artboard && x.set.slat === slat);
  return (p && p.set.molding) || '';
}
function moldingPick(){
  return pick(MOLDING, state.molding || moldForArtboard(state.artboard));
}
/* 라인타공 RG-LT3203 8종 — 실물 샘플판 IMG_0804 색감(001~008) 기준 */
const SLAT = [
  { v:'oak',      label:'내추럴 오크', hex:'#CBB594', grain:'#8C6E44', code:'001' },
  { v:'walnut',   label:'미디엄 월넛', hex:'#A08063', grain:'#5C3F27', code:'002' },
  { v:'white',    label:'화이트',      hex:'#F2F1ED', grain:'#C6C3B8', code:'003' },
  { v:'whitewash',label:'화이트워시',  hex:'#DBD9D3', grain:'#A7A193', code:'004' },
  { v:'maple',    label:'메이플',      hex:'#E0CBA6', grain:'#A98B5D', code:'005' },
  { v:'teak',     label:'티크',        hex:'#BD8B65', grain:'#7B4E30', code:'006' },
  { v:'ash',      label:'애쉬 오크',   hex:'#B1A28C', grain:'#786A57', code:'007' },
  { v:'dark',     label:'다크 월넛',   hex:'#514032', grain:'#281C14', code:'008' }
];
/* 조명 기구 3종 — 색온도(4000K/6500K)는 아래 '조명 무드' 글라스 토글이 정합니다.
   2026-12-30 — 버튼에 '4000K' 를 박아 두면 무드 6500K 와 화면에서 서로 모순돼 보였습니다. */
const LIGHT = [
  { v:'cob4000', label:'COB 매립등', sub:'2구' },
  { v:'rail',    label:'레일등',           sub:'대형 공간' },
  { v:'rail_u',  label:'레일등 ㄷ자',      sub:'문 쪽 제외 3면 · 400 이격' }
];
const LEDTEMP = [
  { v:'4000', label:'주백색 4000K', hex:'#FFF6E6', light:'#FFF0D8', wash:'#FFF4E4' },
  { v:'6500', label:'주광색 6500K', hex:'#E3F0FF', light:'#CBE0FF', wash:'#D6E6FF' }
];
const FLOOR = [
  { v:'oak',  label:'멜로우 오크', hex:'#C6A47E', grain:'#8E7048' },
  { v:'pine', label:'화이트 파인', hex:'#E6E1D8', grain:'#B9B0A0' }
];
/* ---- 2단 투톤 마감 (2026-12-26) ----
   허리 몰딩 없이 600×1,000 아트보드 두 장을 세로로 맞댄 상·하단 투톤.
   · art  = 기본 투톤 · 상단 아트보드(위 6색) + 하단 아트보드(아래 6색)
   · slat = 프리미엄 세로결 · 상단 아트보드 + 하단 세로결 라인타공 실제 5색 (001·002·004·007·008)
   해상도·글자 대비와 무관한 마감 시안이라 금액(정가)은 바꾸지 않습니다. */
const TONE_MODES = [
  { v:'off',  label:'기본 1단' },
  { v:'art',  label:'아트보드 2단' },
  { v:'slat', label:'세로결 라인타공' }
];
const TONE_SPLIT_Y = 1.0;              // 2026-12-30 정본 "아트보드는 반반" — 02 투톤 상·하 50:50 (표준 벽체 2,000 → 하단 1,000 / 상단 1,000 · 월드 y=1.0)
const TONE_SPLIT_SLAT_Y = 0.8;         // 03 시그니처 — 하단 세로결 800mm(790mm 재단) · 상단 아트보드 1,200mm 유지 (표준 벽체 2,000)
/* ---- 위아래 2톤 분할 — 실제 벽체 판재 분할 연동 (2026-12-30) ------------------------
   · 02 투톤(상·하 아트보드) = 항상 반반 50:50. 표준 벽체 2,000 → 1,000 / 1,000 · 저층도 벽체 높이의 절반
       (예: 외고 1,800 → 벽체 1,600 → 800 / 800) — option-select.js artSplitOf(h) 와 같은 정본.
   · 03 시그니처(하단 세로결 + 상단 아트보드) = 아래 toneSplitForHeight 그대로. 표준 벽체 하단 800 / 상단 1,200,
       낮은 벽체(2,000mm 미만)는 벽체 PB 적층 규칙(하단 1,000 고정 + 상단 자투리) — 라인타공판 600×2,400 3조각·로스 0 유지.
   · 벽체 높이 = 외고(h) − 200 (바닥 골조 90 + 천장 세움띠 110) · 표준 외고(2,195 이상)는 2,000 으로 캡. */
const TONE_WALL_STD_MM = 2000, TONE_STD_LOW_MM = 800, TONE_STD_HIGH_MM = 1200, TONE_LOW_FIXED_MM = 1000, TONE_H_DROP_MM = 200, TONE_EXT_STD_MM = 2195;
function toneWallHeightFor(hMm){
  const h = Number(hMm) || 0;
  if (!(h > 0) || h >= TONE_EXT_STD_MM) return TONE_WALL_STD_MM;   /* 표준 외고 2,195 이상 → 벽체 2,000 */
  const wall = Math.min(TONE_WALL_STD_MM, Math.round(h - TONE_H_DROP_MM));
  return wall > 0 ? wall : TONE_WALL_STD_MM;
}
/* 02 투톤 — 상·하 반반 (option-select.js artSplitOf(h) 와 같은 값) */
function artSplitForHeight(hMm){
  const wall = toneWallHeightFor(hMm);
  const low = Math.floor(wall / 2);
  return { low: low, high: wall - low, wall: wall, standard: wall === TONE_WALL_STD_MM };
}
/* 03 시그니처 — 하단 세로결 800 / 상단 아트보드 1,200 (저층은 하단 1,000 고정 + 상단 자투리) */
function toneSplitForHeight(hMm){
  const h = Number(hMm) || 0;
  const std = { low: TONE_STD_LOW_MM, high: TONE_STD_HIGH_MM, wall: TONE_WALL_STD_MM, standard: true };
  if (!(h > 0) || h >= TONE_EXT_STD_MM) return std;   /* 표준 외고 2,195 이상 → 벽체 2,000 */
  const wall = Math.min(TONE_WALL_STD_MM, Math.round(h - TONE_H_DROP_MM));
  if (wall <= 0) return std;
  const low = Math.min(TONE_LOW_FIXED_MM, wall);
  return { low: low, high: wall - low, wall: wall, standard: false };
}
/* 지금 트림의 분할 — 02 투톤은 반반, 03 시그니처는 800/1,200 (그 외 off 는 03 값과 무관하게 쓰이지 않음) */
function toneSplitNow(){ return state.tone === 'art' ? artSplitForHeight(CUSTOM_H_MM) : toneSplitForHeight(CUSTOM_H_MM); }
/* 3D 분할선 월드 y — 견본 그룹은 tone 과 무관하게 같이 만들어 두므로(restyleInPlace 전환) 변형별로 따로 계산한다.
   표준은 02 투톤 1.0(반반) · 03 시그니처 0.8, 저층은 벽체 안쪽면(Y0=-0.12 ~ WALL_TOP)에서 하단 비율(low/wall) 위치 */
function artSplitWorldY(){
  const t = artSplitForHeight(CUSTOM_H_MM);
  if (t.standard) return TONE_SPLIT_Y;
  return -0.12 + (t.low / t.wall) * (WALL_TOP + 0.12);
}
function slatSplitWorldY(){
  const t = toneSplitForHeight(CUSTOM_H_MM);
  if (t.standard) return TONE_SPLIT_SLAT_Y;
  return -0.12 + (t.low / t.wall) * (WALL_TOP + 0.12);
}
const TONE_LOW_DEFAULT = 'beige_d';   // 2026-12-30 정본 — 아트보드 2단 기본 하단 색: 연베이지 상단 + 진베이지 하단
const TONE_SLAT = ['oak','walnut','whitewash','ash','dark'];   // 세로결 라인타공 시공 5종 (001·002·004·007·008)
const TONE_SLAT_PITCH = 0.032;         // 세로 홈 피치 32mm
const TONE_SLAT_GROOVE = 0.003;        // 세로 홈 폭 3mm
/* ---- 02 투톤 · 03 시그니처 색 조합 짝 (2026-12-30) ----
   · 위(상단) 아트보드 색을 고르거나 색 무드를 누르면, 아래(하단) 색이 이 표의 짝으로 같은 클릭에 맞춰집니다.
   · 02 투톤 4조합은 option-select.js 추천 조합과 같은 값(연베이지×진베이지 BEST · 화이트×연베이지 ·
     연그레이×블랙), 나머지 상단 색들도 같은 원칙(밝은 위 → 한 단계 어두운 앵커 아래)으로 채웠습니다.
   · 03 시그니처는 시공 5색(TONE_SLAT)만 — 추천 4조합(연베이지×오크 · 화이트×화이트워시 ·
     진베이지×월넛 · 블랙×다크월넛)을 그대로 쓰고 연그레이→애쉬오크 · 진그레이→다크월넛. */
const TONE_LOW_PAIR = {
  beige:'beige_d',     /* 연베이지 × 진베이지 — 웜 톤온톤 (추천 BEST) */
  white:'beige',       /* 화이트 × 연베이지 — 소프트 브라이트 (추천) */
  gray_l:'black',      /* 연그레이 × 블랙 — 하이엔드 대비 (추천) */
  gray_d:'black',      /* 진그레이 × 블랙 — 딥 모던 */
  beige_d:'black',     /* 진베이지 × 블랙 — 딥 웜 대비 */
  black:'gray_d'       /* 블랙 × 진그레이 — 딥 모노 */
};
const TONE_SLAT_PAIR = {
  beige:'oak',         /* 연베이지 × 내추럴 오크 (추천) */
  white:'whitewash',   /* 화이트 × 화이트워시 (추천) */
  beige_d:'walnut',    /* 진베이지 × 미디엄 월넛 (추천) */
  black:'dark',        /* 블랙 × 다크 월넛 (추천) */
  gray_l:'ash',        /* 연그레이 × 애쉬 오크 */
  gray_d:'dark'        /* 진그레이 × 다크 월넛 */
};
function toneLowPairFor(ab){ const v = TONE_LOW_PAIR[ab]; return ARTBOARD.some(a => a.v === v) ? v : TONE_LOW_DEFAULT; }
function toneSlatPairFor(ab){ const v = TONE_SLAT_PAIR[ab]; return TONE_SLAT.indexOf(v) >= 0 ? v : TONE_SLAT[0]; }
/* 지금 마감의 자동 몰딩 — 실재 몰딩 3종(화이트·메이플·블랙)만 사용합니다.
   01 스탠다드 = 아트보드 색 · 02 투톤 = 하단(앵커) 아트보드 색 · 03 시그니처 = 하단 세로결 색.
   (상·하 조합이 바뀌면 몰딩도 같은 클릭에서 함께 — 흰/연회색→화이트 · 베이지/오크→메이플 · 진회색/블랙/월넛→블랙) */
function autoMoldingFor(tone, artboard, toneLow, slat){
  const t = tone || 'off';
  if (t === 'slat') return moldForSlat(slat);
  if (t === 'art') return moldForArtboard(toneLow || TONE_LOW_DEFAULT);
  /* 01 스탠다드 — 색 무드 조합(아트보드+라인타공)이면 무드의 정본 몰딩, 아니면 아트보드 정본(AB_MOLDING).
     무드는 마루까지 포함해 4종이지만 몰딩은 벽(아트보드·라인타공) 조합에만 따르게 합니다. */
  return presetMoldingFor(artboard, slat) || moldForArtboard(artboard);
}
function autoMolding(){ return autoMoldingFor(state.tone, state.artboard, state.toneLow, state.slat); }
/* 조명 장면 3번째 버튼 이름 — 지금 조명 기구에 맞춰 '레일등만' / 'COB 무드만' (2026-12-30) */
function lampIsRail(){ return state.light === 'rail' || state.light === 'rail_u'; }
function lampMoodWord(){ return lampIsRail() ? '레일등만' : 'COB 무드만'; }
function lampSwitchWord(){ return state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 2구'); }
/* 받침 조사 — '레일등'은 은 · 'COB 2구'는 는 */
function josaEun(word){
  const ch = String(word || '').trim().slice(-1);
  if (!ch) return '은';
  const n = ch.charCodeAt(0);
  if (n < 0xAC00 || n > 0xD7A3) return '은';
  return ((n - 0xAC00) % 28) ? '은' : '는';
}
/* 조명 2구 스위치 연출 — 중앙등 1구 / COB 2구(또는 레일등)를 실제 스위치처럼 따로 */
const LAMP_MODES = [
  { v:'all',    label:'전체 ON' },
  { v:'center', label:'중앙등만' },
  { v:'cob',    label:'COB 무드만' }
];
function toneOn(){ return state.tone === 'art' || state.tone === 'slat'; }
function toneLowAb(){ return pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT); }
function toneSlatObj(){ const s = pick(SLAT, state.slat); return TONE_SLAT.indexOf(s.v) >= 0 ? s : SLAT[0]; }
function lampModeNow(){ return LAMP_MODES.some(m => m.v === state.lampMode) ? state.lampMode : 'all'; }
function toneFaceOpts(side){
  if (!toneOn()) return null;
  if (state.tone === 'art'){
    const lo = toneLowAb();
    return { mode:'art', lowHex: lo.hex, lowRough: lo.rough, side: side || null };
  }
  const s = toneSlatObj();
  return { mode:'slat', slatHex: s.hex, slatGrain: s.grain, side: side || null };
}
const DOORS = [
  { v:'left',   label:'좌측 구석' },
  { v:'center', label:'가운데' },
  { v:'right',  label:'우측 구석' }
];
/* 문 개구부 폭(m) — 기본 3D 값 0.86 은 그대로 두고, 옵션 선택 계약 링크가 넘긴 &dw=(mm)가 있으면
   그 문 폭으로 그린다(2026-12-27 · 계약 문 폭·문 위치 도면 연동). ?dw= 가 없으면 예전과 100% 같다. */
const DOOR_W_BASE = 0.86;
const DOOR_DW_MIN_MM = 500, DOOR_DW_MAX_MM = 1200, DOOR_DW_DEFAULT_MM = 860;
let DOOR_W = DOOR_W_BASE;
let doorWidthParamMm = DOOR_DW_DEFAULT_MM;
/* 문 폭 파라미터(mm) — 계약 범위(500~1,200mm)로 맞춰 잡는다. 잘못된 값·없는 값은 기본 860mm */
function setDoorWidthMm(mm){
  const n = Math.round(+mm);
  if (!Number.isFinite(n) || n <= 0){ DOOR_W = DOOR_W_BASE; doorWidthParamMm = DOOR_DW_DEFAULT_MM; return false; }
  const c = Math.max(DOOR_DW_MIN_MM, Math.min(DOOR_DW_MAX_MM, n));
  DOOR_W = c / 1000;
  doorWidthParamMm = c;
  return true;
}
/* 실제로 그리는 문 개구부 폭(m) — 부스 안쪽 가로 폭(양옆 벽 두께 포함)을 넘지 않게 한 번 더 막는다 */
function doorWidthM(){
  const W = innerDims().w / 1000;
  const maxW = Math.max(0.35, W - 2 * (T + 0.02));
  return Math.min(DOOR_W, maxW);
}
/* 문은 항상 정면(가로 벽)에 있고 좌/가운데/우로만 이동합니다 (front 벽은 rotY=π 이므로 바깥 기준 좌=+X, 우=-X) */
function doorX0Of(){
  const W = innerDims().w / 1000;
  const dw = doorWidthM();
  /* 2026-12-28 — W 는 이미 내경(양옆 벽 안쪽 면 사이)이다. 좌/우 구석 문은 옆벽 안쪽 면에 딱 붙인다.
     (종전에는 옆벽 두께 T + 2cm 를 또 빼서 문 옆에 13~14cm 가짜 벽 자투리가 남아 양쪽 다 마감된 것처럼 보였다.
      시공 원칙: 문은 한쪽 구석 벽에 딱 붙이고 나머지 한쪽만 마감 — 가운데 문만 양쪽 마감.) */
  if (state.door === 'left')  return  W/2 - dw;
  if (state.door === 'right') return -W/2;
  return -dw/2;
}
const HINGES = [
  { v:'right', label:'우경첩' },
  { v:'left',  label:'좌경첩' }
];
const WINDOWS = [
  { v:'none',       label:'없음',        w:0,   h:0,   sub:'' },
  { v:'600x800',    label:'600×800',     w:0.6, h:0.8, sub:'600 모듈 1칸' },
  { v:'1200x800',   label:'1200×800',    w:1.2, h:0.8, sub:'600 모듈 2칸' },
  { v:'800x800',    label:'800×800',     w:0.8, h:0.8, sub:'검사시창' },
  { v:'double1200', label:'이중창 1200', w:1.2, h:0.8, sub:'1,200×800 · 돌출', isDouble:true },
  { v:'casement',   label:'여닫이창',    w:0.6, h:0.6, sub:'캐스먼트 600×600 · 직접 개폐' }
];
const PROJECTS = [
  { v:'none',  label:'없음' },
  { v:'in',    label:'1,200×600', priceKey:'project' },
  { v:'in600', label:'600×600',   priceKey:'project600' }
];
/* 천장 프로젝트창 — 1,200×600(in · 350,000원) / 600×600(in600 · 230,000원) */
function projectOn(){ return state.project === 'in' || state.project === 'in600'; }
function projectPriceKey(v){ return v === 'in600' ? 'project600' : 'project'; }
function projectSizeLabel(v){ return v === 'in600' ? '600×600' : (v === 'in' ? '1,200×600' : ''); }
/* 시창·타공판을 놓을 수 있는 세 벽 (문은 항상 정면) */
const WALLS3 = [
  { v:'left',  label:'좌측' },
  { v:'back',  label:'후면' },
  { v:'right', label:'우측' }
];
const WALL_LABEL = { left:'좌측', back:'후면', right:'우측' };
const FREE_ORDER = ['back', 'left', 'right'];

/* ============================ [2-C] 룸 어쿠스틱 (B&B) ============================
   2026-12-03 베타 시안 — 차를 살 때 트림을 고르듯
   ① 용도 4종 → ② 패키지(기본·실속·스튜디오 풀·직접 선택)를 고르면
   3D 부스 안에 베이스트랩·원목 디퓨저·천장 클라우드가 실시간 장착됩니다.
   금액은 비앤비(BNB) 12월 출시 예정이라 화면에 숫자를 쓰지 않고
   "비앤비(BNB) 출시 연동 예정 · 상담 시 안내"로만 표기합니다. */
const ACOUSTIC_USES = [
  { v:'vocal', label:'보컬 · 방송', sub:'보이스 · 팟캐스트',
    desc:'목소리 저역의 웅웅거림을 먼저 잡고, 마이크에 들어오는 잔향을 짧게 만듭니다.' },
  { v:'piano', label:'피아노 · 현악기', sub:'어쿠스틱 악기',
    desc:'현의 배음은 살리고 뒷벽 반사만 흩어, 녹음이 답답하지 않게 합니다.' },
  { v:'midi', label:'미디 · 스피커', sub:'모니터링 · 믹싱',
    desc:'스피커 저역이 벽 모서리에 뭉치지 않게 잡아, 믹스 판단이 흔들리지 않게 합니다.' },
  { v:'drum', label:'드럼 · 관악기', sub:'고음압 연주',
    desc:'가장 큰 음압을 견디는 구성. 코너 상·하단과 뒷벽, 천장까지 채웁니다.' }
];
/* 용도별 추천 트림 — 카드의 '추천' 배지가 이 값을 따라 움직입니다 */
const ACOUSTIC_REC = { vocal:'value', piano:'value', midi:'studio', drum:'studio' };
/* 용도별 자동 구성 수량 (베이스트랩 · 뒷벽 디퓨저 · 천장 클라우드) */
const ACOUSTIC_KIT = {
  vocal: { value:{ bass:2, diff:0, cloud:0 }, studio:{ bass:4, diff:0, cloud:1 } },
  piano: { value:{ bass:0, diff:2, cloud:0 }, studio:{ bass:2, diff:4, cloud:0 } },
  midi:  { value:{ bass:4, diff:0, cloud:0 }, studio:{ bass:4, diff:2, cloud:1 } },
  drum:  { value:{ bass:4, diff:0, cloud:0 }, studio:{ bass:8, diff:4, cloud:1 } }
};
const AC_PKG_LABEL = { none:'기본', value:'실속 패키지', studio:'스튜디오 풀 패키지', custom:'직접 선택' };
const AC_PKG_SUB = { none:'옵션 없음 · 가성비', value:'용도별 핵심만', studio:'용도별 풀 조합', custom:'개별 조절' };
const AC_BASS_STEPS = [0, 2, 4, 8];
const AC_DIFF_STEPS = [0, 2, 4];
const AC_CLOUD_STEPS = [0, 1];
const AC_PRICE_NOTE = '비앤비(BNB) 출시 연동 예정 · 상담 시 안내';
/* 3D 장착 치수(m) — 코너 베이스트랩 한 변, 한 층 높이, 상·하단 기준 */
const AC_TRAP_LEG = 0.36;
const AC_TRAP_H = 0.66;
const AC_TRAP_TOP = 1.90;
const AC_TRAP_BOT = 0.06;
/* 뒷벽 디퓨저 기본 하단 높이(m) — 눈높이 900~1,700 */
const AC_DIFF_BOTTOM = 1.10;
/* 3D 악기·가구의 윗면 높이(m). 뒤벽에 놓인 장비가 디퓨저를 가리면 그 위로 올립니다.
   2026-12-16 — 미디 책상 모니터(3D 기준 1.33 m)가 원목 디퓨저를 통째로 가렸습니다.
   목소리·색소폰은 얇은 스탠드라 목록에 없습니다(올리지 않음). */
const AC_LAB_TOP = { desk: 1.36, drum: 1.34, upright: 1.28, digital: 0.98 };
/* 디퓨저 하단 높이 — 장비가 뒤벽에 있으면 그 윗면 위로, 천장 여유(H−0.06) 안까지만 */
function acDiffBottom(totalH){
  const labTop = (lab.on && AC_LAB_TOP[lab.inst]) ? AC_LAB_TOP[lab.inst] : 0;
  const wantBottom = labTop ? labTop + 0.02 : AC_DIFF_BOTTOM;
  return Math.min(wantBottom, Math.max(AC_DIFF_BOTTOM, H - 0.06 - totalH));
}
/* 이미 놓인 디퓨저의 높이만 다시 맞춥니다 — 악기·가구를 바꿀 때 3D를 통째로 다시 만들지 않고 */
function syncDiffuserY(){
  const g = parts.acoustic && parts.acoustic.getObjectByName('acoustic-diffuser');
  const u = g && g.userData.acDiff;
  if (!u) return;
  const y = acDiffBottom(u.totalH) - u.base;
  if (Math.abs(g.position.y - y) > 0.0005){ g.position.y = y; invalidate(2); }
}

/* ---- 룸 어쿠스틱: 상태 · 문구 · 배치 계산 ---- */
function acUseInfo(){ return ACOUSTIC_USES.find(u => u.v === state.acoustic.use) || ACOUSTIC_USES[0]; }
function acCounts(){
  const a = state.acoustic;
  return { bass: a.bass | 0, diff: a.diff | 0, cloud: a.cloud | 0 };
}
function acActive(){ if (!ROOM_ACOUSTIC) return false; const c = acCounts(); return (c.bass + c.diff + c.cloud) > 0; }
function acKitFor(use, pkg){
  const k = ACOUSTIC_KIT[use] || ACOUSTIC_KIT.vocal;
  return pkg === 'value' ? k.value : (pkg === 'studio' ? k.studio : { bass:0, diff:0, cloud:0 });
}
function acCompText(c){
  const p = [];
  if (c.bass) p.push(`코너 베이스트랩 ${c.bass}개`);
  if (c.diff) p.push(`뒷벽 원목 디퓨저 ${c.diff}장`);
  if (c.cloud) p.push(`천장 클라우드 ${c.cloud}장`);
  return p.join(' · ');
}
function acPackComposition(pkg){
  const a = state.acoustic;
  if (pkg === 'none') return '룸 어쿠스틱 없이 기본 사양';
  if (pkg === 'custom') return acCompText(acCounts()) || '수량을 직접 고릅니다';
  return acCompText(acKitFor(a.use, pkg));
}
function acTitle(){
  if (!acActive()) return '없음';
  return `${acUseInfo().label} · ${AC_PKG_LABEL[state.acoustic.pkg] || AC_PKG_LABEL.custom}`;
}
function acFullSummary(){
  if (!acActive()) return '없음';
  return `${acTitle()} (${acCompText(acCounts())})`;
}
function acSummaryFromSpec(sp){
  const a = (sp && sp.ac) || null;
  if (!a || !a.pkg || a.pkg === 'none') return '없음';
  const u = ACOUSTIC_USES.find(x => x.v === a.use) || ACOUSTIC_USES[0];
  return `${u.label} · ${AC_PKG_LABEL[a.pkg] || a.pkg}`;
}
function acNearest(v, steps){
  const n = Math.max(0, +v || 0);
  return steps.reduce((best, s) => Math.abs(s - n) < Math.abs(best - n) ? s : best, steps[0]);
}
/* 링크·저장값에서 들어온 룸 어쿠스틱 값을 상태에 맞춘다 */
function assignAcoustic(src){
  if (!ROOM_ACOUSTIC || !src) return;
  const a = state.acoustic;
  if (ACOUSTIC_USES.some(u => u.v === src.use)) a.use = src.use;
  if (['none','value','studio','custom'].includes(src.pkg)) a.pkg = src.pkg;
  if (a.pkg === 'value' || a.pkg === 'studio'){
    const k = acKitFor(a.use, a.pkg);
    a.bass = k.bass; a.diff = k.diff; a.cloud = k.cloud;
  } else if (a.pkg === 'none'){
    a.bass = 0; a.diff = 0; a.cloud = 0;
  } else {
    a.bass = acNearest(src.bass, AC_BASS_STEPS);
    a.diff = acNearest(src.diff, AC_DIFF_STEPS);
    a.cloud = acNearest(src.cloud, AC_CLOUD_STEPS);
  }
}
/* 용도·패키지가 바뀌면 수량을 다시 계산하고 화면·3D를 함께 갱신 */
function acApply(){
  const a = state.acoustic;
  if (a.pkg === 'value' || a.pkg === 'studio'){
    const k = acKitFor(a.use, a.pkg);
    a.bass = k.bass; a.diff = k.diff; a.cloud = k.cloud;
  } else if (a.pkg === 'none'){
    a.bass = 0; a.diff = 0; a.cloud = 0;
  }
  syncUI();
  if (!swapAcousticOnly()) rebuild();
}
/* 룸 어쿠스틱 옵션 전환 — 부스 전체를 다시 짓지 않고 어쿠스틱 그룹만 갈아 끼웁니다 (2026-12-19). */
function swapAcousticOnly(){
  if (!booth) return false;
  if (parts.acoustic){
    if (parts.acoustic.parent) parts.acoustic.parent.remove(parts.acoustic);
    parts.acoustic.traverse(o => {
      if (o.geometry && !o.geometry.userData._keep) o.geometry.dispose();
      if (o.material){
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(m => { if (!(m.userData && m.userData._keep)) m.dispose(); });
      }
    });
    parts.acoustic = null;
  }
  parts.acoustic = acActive() ? buildAcousticGroup() : null;
  if (parts.acoustic){ booth.add(parts.acoustic); parts.acoustic.updateMatrixWorld(true); }
  applyViewState();
  shadowDirty = true;
  invalidate(2);
  return true;
}
/* 3D 장착 배치 — 코너 4곳과 뒷벽 여유 폭을 실제 개구부(문·시창)로 계산한다.
   (2026-12-04 통합 — 규격은 외경, 부스 안 좌표는 실제 내경 기준)
   베이스트랩은 문·시창·코너와 겹치지 않게 그 방향 길이를 줄이고,
   남는 폭이 100mm 미만이면 그 코너는 비운다(3D·안내문이 같은 값을 쓴다). */
function acLayout(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const c = acCounts();
  const slatName = state.slatPos || 'back';
  const slatNames = [slatName].concat(state.slat2 ? [state.slat2] : []);
  const winWall = winWallOf();
  const wSpec = pick(WINDOWS, state.window);
  const winAvail = Math.max(0.4, (wallDesc(winWall).innerW || D) - 0.36);
  const winW = (wSpec && wSpec.w > 0) ? Math.min(wSpec.w, winAvail) : 0;
  /* 시창은 600 모듈 이음선에 맞춰 중앙에서 벗어날 수 있으므로, 코너 여유는
     그 벽에서 창의 실제 좌·우 테두리까지의 거리로 계산합니다. */
  const winX0 = (winW > 0) ? windowX0For(winWall, wallDesc(winWall).innerW || D, winW) : 0;
  const winOn = winW > 0 ? winWall : '';
  /* 벽 로컬 x → 월드: 후면은 그대로, 좌벽은 -z, 우벽은 +z 방향입니다.
     창틀은 개구부보다 30~42㎜ 밖으로 나오므로 그만큼 더 띄웁니다. */
  const winFrame = 0.045;
  const backClearL  = (winOn === 'back')  ? Math.max(0,  winX0 - winFrame + W/2)              : W/2;
  const backClearR  = (winOn === 'back')  ? Math.max(0,  W/2 - (winX0 + winW + winFrame))     : W/2;
  const leftClearB  = (winOn === 'left')  ? Math.max(0, -winX0 - winW - winFrame + D/2)      : D/2;
  const leftClearF  = (winOn === 'left')  ? Math.max(0,  D/2 + winX0 - winFrame)             : D/2;
  const rightClearB = (winOn === 'right') ? Math.max(0,  winX0 - winFrame + D/2)             : D/2;
  const rightClearF = (winOn === 'right') ? Math.max(0,  D/2 - (winX0 + winW + winFrame))    : D/2;
  /* 문 개구부는 정면(가로 벽)의 로컬 x → 월드 x 는 부호가 반대 */
  const doorX0 = doorX0Of();
  const doorWx0 = -(doorX0 + doorWidthM()), doorWx1 = -doorX0;
  const frontL = Math.max(0, doorWx0 + W/2);
  const frontR = Math.max(0, W/2 - doorWx1);

  /* rot 값은 삼각 기둥의 +x·+z 다리 방향을 그 코너 벽에 맞추기 위한 회전 */
  const corners = [
    { id:'bl', label:'뒤좌', x:-W/2, z:-D/2, rot:0,           clearX:backClearL,  clearZ:leftClearB },
    { id:'br', label:'뒤우', x: W/2, z:-D/2, rot:-Math.PI/2,  clearX:rightClearB, clearZ:backClearR },
    { id:'fl', label:'앞좌', x:-W/2, z: D/2, rot: Math.PI/2,  clearX:leftClearF,  clearZ:frontL     },
    { id:'fr', label:'앞우', x: W/2, z: D/2, rot: Math.PI,    clearX:frontR,      clearZ:rightClearF }
  ].map(k => {
    const lx = Math.min(AC_TRAP_LEG, k.clearX);
    const lz = Math.min(AC_TRAP_LEG, k.clearZ);
    return Object.assign(k, { legX: lx, legZ: lz, fits: lx >= 0.1 && lz >= 0.1 });
  });
  const byId = Object.fromEntries(corners.map(k => [k.id, k]));

  const traps = [];
  const skipped = [];
  if (c.bass > 0){
    const ids = c.bass >= 4 ? ['bl','br','fl','fr'] : ['bl','br'];
    const ys = c.bass >= 8
      ? [AC_TRAP_TOP - AC_TRAP_H, AC_TRAP_BOT]
      : [AC_TRAP_TOP - AC_TRAP_H];
    ids.forEach(id => {
      const k = byId[id];
      if (!k.fits){ skipped.push(k); return; }
      ys.forEach(y => traps.push({ x:k.x, z:k.z, rot:k.rot, lx:k.legX, lz:k.legZ, y, h:AC_TRAP_H, corner:id }));
    });
  }

  /* 뒷벽 디퓨저 — 코너 베이스트랩 사이의 남는 폭에 2장 또는 4장(2×2) */
  let diff = null, diffSkip = '';
  if (c.diff > 0){
    if (winW > 0 && winWall === 'back'){
      diffSkip = 'window';
    } else if (state.slatPos === 'back' || state.slat2 === 'back'){
      diffSkip = 'slat';
    } else {
      const leftEdge  = -W/2 + (byId.bl.fits ? byId.bl.legX : 0) + 0.02;
      const rightEdge =  W/2 - (byId.br.fits ? byId.br.legZ : 0) - 0.02;
      const clearW = rightEdge - leftEdge;
      const cols = 2, rows = c.diff >= 4 ? 2 : 1, gap = 0.02;
      const panelW = Math.min(0.60, (clearW - gap) / cols);
      if (panelW < 0.26){
        diffSkip = 'narrow';
      } else {
        const totalW = cols * panelW + gap;
        const totalH = rows * 0.40 + (rows - 1) * gap;
        /* 장비가 뒤벽을 쓰고 있으면 그 윗면 위로 올립니다 — 천장 여유(H−0.06) 안까지만.
           2단(4장)은 올릴 자리가 모자라 아랫줄이 책상 뒤로 들어가고 윗줄만 드러납니다. */
        const bottom = acDiffBottom(totalH);
        diff = { cols, rows, panelW, panelH:0.40, gap, totalW, totalH,
                 cx: (leftEdge + rightEdge) / 2, cy: bottom + totalH / 2,
                 z: -D/2 + 0.012, count: c.diff };
      }
    }
  }

  /* 천장 클라우드 — 중앙 원형등(반지름 185)을 정통으로 가리지 않게 앉힙니다.
     ① 타공판 쪽 띠(중앙등 바로 뒤~COB 앞): 1차 반사점 위라 음향상 가장 알맞은 자리.
        단 레일등은 타공판 앞을 길게 쓰므로 그 때는 ②로 갑니다.
     ② 문 쪽 반쪽: ①이 좁거나 프로젝트창과 부딪치면 이쪽으로 내립니다.
     둘 다 코너 베이스트랩·중앙등·COB·프로젝트창을 피해 앉힙니다. */
  let cloud = null, cloudSkip = '';
  if (c.cloud > 0){
    const LED_R = 0.185 + 0.06;                 // 중앙등 반지름 + 여백
    const wallGap = 0.06;
    const trapIn = AC_TRAP_LEG + 0.03;
    const xFree = [-W/2 + trapIn, W/2 - trapIn];      // 코너 트랩 사이
    const zFree = [-D/2 + trapIn, D/2 - trapIn];
    const slat = state.slatPos || 'back';
    const win = projectOn() ? projectWindowRect(W, D, state.project) : null;
    const winR = win ? { x0: win.x0 - 0.04, x1: win.x0 + win.w + 0.04,
                         z0: win.z0 - 0.04, z1: win.z0 + win.d + 0.04 } : null;
    const cand = [];
    /* ① 타공판 앞 띠 — COB가 벽에서 200㎜(반경·여백 포함 260㎜) 안쪽까지 차지.
       두 COB 사이 폭으로 좁혀 등기구를 가리지 않습니다. */
    if (state.light !== 'rail' && state.light !== 'rail_u'){
      const back = 0.20 + 0.06;
      const half = Math.max(0, (slat === 'back' ? W : D) / 6 - 0.075);
      if (slat === 'back')      cand.push({ x0:Math.max(xFree[0], -half), x1:Math.min(xFree[1], half), z0:-(D/2 - back), z1:-LED_R });
      else if (slat === 'left') cand.push({ x0:-(W/2 - back), x1:-LED_R, z0:Math.max(zFree[0], -half), z1:Math.min(zFree[1], half) });
      else                      cand.push({ x0:LED_R, x1:W/2 - back, z0:Math.max(zFree[0], -half), z1:Math.min(zFree[1], half) });
    }
    /* ② 문 쪽 반쪽 */
    cand.push({ x0:xFree[0], x1:xFree[1], z0:LED_R, z1:D/2 - wallGap });

    for (const r of cand){
      let x0 = r.x0, x1 = r.x1, z0 = r.z0, z1 = r.z1;
      /* 프로젝트창(천장 앞좌)과 겹치면 그 오른쪽으로 피해 앉힙니다 */
      if (winR && winR.z1 > z0 && winR.z0 < z1 && winR.x1 > x0 && winR.x0 < x1){
        x0 = Math.max(x0, winR.x1);
      }
      const cw = Math.min(0.64, x1 - x0);
      const cd = Math.min(0.86, z1 - z0);
      if (cw >= 0.34 && cd >= 0.34){
        cloud = { w: cw, d: cd, x: (x0 + x1)/2, z: (z0 + z1)/2, y: H - 0.145, t: 0.046 };
        break;
      }
    }
    if (!cloud) cloudSkip = 'room';
  }

  return { W, D, traps, skipped, diff, diffSkip, cloud, cloudSkip };
}

/* ---- 레일등 ㄷ자 배치 (2026-12-04) ----
   문이 있는 면(정면)은 아예 빼고, 문 없는 3면(좌·뒤·우)에 벽 안쪽면 400mm 이격.
   세 줄이 문 반대면 양 모서리에서 ㄱ자 코너 커넥터로 만난다. 스팟은 각 변 500mm당 1개. */
function railUPlan(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const INSET = 0.40;
  const X0 = -W/2 + INSET, X1 = W/2 - INSET;
  const Z0 = -D/2 + INSET, Z1 = D/2 - INSET;
  const mk = (k, x0, z0, x1, z1) => {
    const len = Math.hypot(x1-x0, z1-z0);
    const ax = k === 'left' ? -1 : (k === 'right' ? 1 : 0);
    const az = k === 'back' ? -1 : (k === 'front' ? 1 : 0);
    return { k, x0, z0, x1, z1, len, ax, az,
             heads: Math.max(1, Math.round(len*1000/500)) };
  };
  const runs = [
    mk('left',  X0, Z0, X0, Z1),
    mk('back',  X0, Z0, X1, Z0),
    mk('right', X1, Z0, X1, Z1)
  ];
  const corners = [{ x: X0, z: Z0 }, { x: X1, z: Z0 }];
  return { W, D, INSET, runs, corners, exK: 'front',
           heads: runs.reduce((a,r)=> a + r.heads, 0) };
}
/* 색 무드 4종 — 각 무드가 어울리는 실물 몰딩(white·maple·black)을 set.molding 으로 함께 명시합니다 (2027-01-01).
   무드 클릭 → 아트보드·라인타공·마루와 같은 클릭에 몰딩까지 무드의 정본 값으로 맞춰집니다. */
const PRESETS = [
  { id:'studio', label:'스튜디오 베스트', sw:['#DCC8A4','#E0CBA6','#C6A47E'], set:{ artboard:'beige',  slat:'maple',     floor:'oak',   light:'cob4000', molding:'maple' } },
  { id:'clean',  label:'클린 화이트',     sw:['#EFEEEA','#DBD9D3','#E6E1D8'], set:{ artboard:'white',  slat:'whitewash', floor:'pine',  light:'cob4000', molding:'white' } },
  { id:'dark',   label:'모던 다크',       sw:['#C6C5C1','#514032','#C6A47E'], set:{ artboard:'gray_l', slat:'dark',      floor:'oak',   light:'cob4000', molding:'black' } },
  { id:'bw',     label:'블랙 & 화이트',   sw:['#26292C','#F2F1ED','#E6E1D8'], set:{ artboard:'black',  slat:'white',     floor:'pine',  light:'cob4000', molding:'black' } }
];
/* ---- 4기둥 '02 스타일' — 벽체 마감 트림 3종 (2026-12-27 · 현대차·테슬라식 3트림) ----
   ㅁ 1줄 통 아트보드 → 2줄 투톤 아트보드 → 3줄 세로결 + 아트보드.
   색·분위기(색 무드 · 아트보드 색상 · 라인타공 색 · 마루)는 아래 세부 영역에서 따로 고릅니다
   — 트림은 **벽체 구조(state.tone)**만 고르고, 색은 지금 고른 색을 그대로 유지합니다.
   세부의 중복 토글('2단 투톤 마감')은 2026-12-28 제거 — 구조는 위 3트림에서 한 번만 고릅니다.
   마감 시안이라 금액(정가)은 그대로입니다. */
const STYLE_TRIMS = [
  { id:'plain',     no:'01', name:'스탠다드 · 통 아트보드',
    desc:'포인트 1면 라인타공 기본 + 나머지 <span class="nw">통 아트보드</span>',
    set:{ tone:'off' } },
  { id:'tone',      no:'02', name:'투톤 · 상·하 아트보드',
    desc:'포인트 1면 라인타공 기본 + 나머지 상·하 반반 <span class="nw">(50:50) 투톤</span>',
    set:{ tone:'art' } },
  { id:'signature', no:'03', name:'시그니처 · 하단 세로결 800 + 상단 아트보드 1,200',
    desc:'포인트 1면 풀 라인타공 + 3면 하단 세로결 800mm · 같은 색·결 통일',
    set:{ tone:'slat' } }
];
/* 트림 이름·설명 — 저층 현장은 실제 벽체 판재 분할(하단 1,000 / 상단 600 등)을 그대로 쓴다 */
function styleTrimName(t){
  if (!t) return '';
  const ts = toneSplitForHeight(CUSTOM_H_MM);
  if (t.id !== 'signature' || ts.standard) return t.name;
  return '시그니처 · 하단 세로결 ' + fmt(ts.low) + ' + 상단 아트보드 ' + fmt(ts.high);
}
function styleTrimDesc(t){
  if (!t) return '';
  const ts = toneSplitForHeight(CUSTOM_H_MM);
  if (t.id !== 'signature' || ts.standard) return t.desc;
  return '포인트 1면 풀 라인타공 + 3면 하단 세로결 ' + fmt(ts.low) + 'mm · 상단 아트보드 ' + fmt(ts.high) + 'mm · 같은 색·결 통일';
}
/* 트림 가격 라벨 — 01·02 는 기본 포함, 03 시그니처는 내경 둘레 구간별 자동 계산(signatureTrimAmountAt).
   ≤7,500mm +120,000원, 초과분 2m당 +30,000원 무한 확장. */
function styleTrimCostText(id){
  if (id === 'signature') return '+' + fmt(signatureTrimAmount()) + '원';
  return '기본 포함';
}
const STYLE_TRIM_BY_TONE = { off: 'plain', art: 'tone', slat: 'signature' };
/* 4기둥 탭 — 01 사이즈 · 02 스타일 · 03 옵션 · 04 견적 */
const PILLAR_TABS = [
  { n:1, no:'01', label:'사이즈' },
  { n:2, no:'02', label:'스타일' },
  { n:3, no:'03', label:'옵션' },
  { n:4, no:'04', label:'견적' }
];

/* ============================ [2-E] 별도 상담 · 견적 상담 동선 (2026-12-28) ============================
   비표준·상담 필요 항목을 골라도 뒤쪽 옵션(스타일·아트보드·라인타공·색상·조명·마루)을 잠그지 않고,
   해당 항목에만 '별도 상담' 작은 배지를 붙입니다.
   · 하단 고정 바: 중간 스텝(01~03) = '상담만 먼저' 링크 + '다음 단계' 주 버튼
                    마지막 04 견적 = '이 사양으로 견적 상담' 주 버튼
   · 선택한 별도 상담 항목은 마지막 견적의 상담 신청(모달 요약 · 사양 텍스트 · 접수 메모)에 함께 전달됩니다. */
const CONSULT_BADGE_HTML = '<span class="consult-badge">별도 상담</span>';
let consultUiKey = '';
function consultItems(){
  const out = [];
  if (isCustomDims()) out.push({ k:'dims', label:'계약 특주 치수', tx:`외경 ${dimText()} — 등급 최소 규격과 다른 특주 치수` });
  if (heightPreviewOn()) out.push({ k:'height', label:'특주 높이', tx:`외경 높이 ${fmt(CUSTOM_H_MM)}mm — 표준 ${fmt(Math.round(standardOuterHeightMm()))}mm와 다른 주문 높이` });
  if (Number(estimate().total) >= BIG_CONTRACT_MIN) out.push({ k:'big', label:'대형 규격·고액 구성', tx:'부스 본체와 음향·추가 품목을 나누어 맞춤 상담으로 안내' });
  if (acActive()) out.push({ k:'acoustic', label:'룸 어쿠스틱', tx:acFullSummary() });
  if (lab.on && lab.inst === 'drum') out.push({ k:'drum', label:'드럼 배치', tx:'전자드럼 — 진동·음량이 커서 별도 상담으로 확인' });
  return out;
}
/* 하단 고정 바 라벨·동작 — 마지막 04 견적에서만 '이 사양으로 견적 상담', 그 전에는 '다음 단계' */
function syncFooterFlow(){
  const last = activePillar >= 4;
  const cta = $('#ctaMain');
  if (cta){
    const mode = last ? 'consult' : 'next';
    if (cta.dataset.flow !== mode){
      cta.dataset.flow = mode;
      cta.innerHTML = (last ? '이 사양으로 견적 상담' : '다음 단계')
        + ' <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h13M12 5l7 7-7 7"/></svg>';
    }
  }
  const first = $('#ctaConsultFirst');
  if (first) first.hidden = last;
}
/* 상담 필요 항목 배지 — 01~04 각 스텝의 안내 줄과 견적 요약에 같은 내용을 맞춥니다 */
function syncConsultUI(){
  const items = consultItems();
  const key = items.map(i => i.k + ':' + i.label + ':' + i.tx).join('|');
  if (key === consultUiKey) return;
  consultUiKey = key;
  const lines = items.map(i => `<p class="consult-line">${CONSULT_BADGE_HTML}<span><b>${escHtml(i.label)}</b> · ${escHtml(i.tx)}</span></p>`).join('');
  panel.querySelectorAll('[data-consult-reminder]').forEach(el => {
    const n = +el.dataset.consultReminder || 0;
    if (!items.length){ el.hidden = true; el.innerHTML = ''; return; }
    const tail = n >= 4
      ? '이 사양 그대로 상담 신청서에 함께 전달됩니다.'
      : '별도 상담 항목이어도 다음 단계 옵션까지 그대로 고를 수 있습니다.';
    el.innerHTML = lines + `<p class="consult-note-sub">${tail}</p>`;
    el.hidden = false;
  });
  const bigNote = $('#bigNote');
  if (bigNote) bigNote.hidden = !items.some(i => i.k === 'big');
}

const DEFAULTS = { artboard:'beige', slat:'maple', light:'cob4000', floor:'oak', ledTemp:'4000', door:'right' };
/* 기본 포함 7가지 — index·quote·llms와 같은 7항목: COB 매립등 2구와 중앙 LED등을 나눈다 (2026-12-24) */
const INCLUDED = ['세로 2구 콘센트','강화마루','3면 아트보드','1면 라인타공','COB 매립등 2구','중앙 LED등','시스템도어'];
/* 기본 포함 목록 — 저층 공간(≤1,850)은 상부 매립등 대신 원형 직부등 1구 (2026-12-28) */
function includedNow(){
  if (!lowCeilOn()) return INCLUDED;
  /* 저층 공간(≤1,850)은 상부 매립등(COB 2구)이 없고 원형 직부등 1구 하나로 — 중앙 LED등과 합쳐 한 항목만 남긴다 */
  return INCLUDED.map(x => (x === 'COB 매립등 2구' || x === '중앙 LED등') ? '원형 직부등 1구' : x)
    .filter((x, i, a) => a.indexOf(x) === i);
}
const PHONE = '010-3001-5906';
const DOOR_OPEN = 1.92;   // 문이 바깥으로 여는 각도(rad ≈ 110°)
/* 실측(헤드리스 900×700, 문짝 0.83m·손잡이 포함 샘플 495점) 상 문틀·벽체에 새로 닿는 각도는
   112.5°(좌·가운데·우, 슈퍼싱글·플러스·더블 공통)라 2.5° 여유를 두고 110°로 잡았습니다. */
const DOOR_SWING_MS = 620; // 여닫이 애니메이션 길이(ms) — 프레임률과 무관하게 같은 속도로 돕니다

const state = {
  model:'ss', w:1500, d:1800,
  artboard:'beige', slat:'maple', slatPos:'back', molding:'maple', light:'cob4000', floor:'oak', ledTemp:'4000',
  door:'right', hinge:'right', open:false, window:'none', winPos:'right', project:'none', ac:false,
  /* 2026-12-26 — 2단 투톤 마감(베타 시안) · 조명 2구 스위치 연출 */
  tone:'off', toneLow:'beige_d', lampMode:'all',
  /* 대기업식 옵션 판매: 개별 옵션 상태와 운송 구간 */
  flame:false, slat2:'', floorvib:false, ship:'metro',
  /* 룸 어쿠스틱(B&B) — ac 는 에어컨 라인 플래그라 이름을 겹치지 않게 acoustic 으로 둡니다 */
  acoustic:{ use:'vocal', pkg:'none', bass:0, diff:0, cloud:0 },
  view:'exterior'
};

/* ---- GA4 이벤트 (2026-12-16) -------------------------------------------------
   3D 안에서 실제로 무엇을 누르고 어디서 멈추는지 단계별로 남깁니다.
   · gtag 가 없거나(광고 차단·스크립트 실패) 오류가 나도 화면 동작은 그대로입니다.
   · 이름·전화번호·주소 같은 개인정보는 파라미터에 절대 넣지 않습니다.
   · 슬라이더·드래그처럼 잦은 조작은 손을 뗀 뒤 마지막 값으로 한 번만 보냅니다(GA4 쿼터).
   베타는 page_variant='beta' 로 보내 정식 트래픽과 섞이지 않게 합니다. */
const GA_VARIANT = IS_BETA_PAGE ? 'beta' : 'live';
function gaEvent(name, params){
  try {
    if (typeof window.gtag !== 'function') return;   // 분석 스크립트가 없으면 조용히 넘어갑니다
    window.gtag('event', name, Object.assign({
      page_variant: GA_VARIANT,
      booth_tier: state.model,
      booth_w: state.w,
      booth_d: state.d
    }, params || {}));
  } catch (e){ /* 분석이 화면을 막지 않습니다 */ }
}
function gaOption(option, value, on){
  gaEvent('booth_option_toggle', { option: option, value: String(value == null ? '' : value), on: !!on });
}
function gaView(action, value){
  gaEvent('booth_preset_or_view', { action: action, value: String(value == null ? '' : value) });
}
function gaCta(cta, placement, extra){
  gaEvent('booth_quote_cta_click', Object.assign({ cta: cta, placement: placement }, extra || {}));
}
/* 규격 변경 — 슬라이더·드래그·숫자 입력은 멈춘 뒤 한 번만 */
let gaSizeTimer = 0;
function gaSizeChanged(source){
  if (gaSizeTimer) clearTimeout(gaSizeTimer);
  gaSizeTimer = setTimeout(() => {
    gaSizeTimer = 0;
    gaEvent('booth_size_change', { source: source, w: state.w, d: state.d, tier: state.model });
  }, 900);
}
/* 체험 조작(키 슬라이더·장비 규격) — 연속 입력을 한 번으로 묶습니다 */
let gaViewTimer = 0;
function gaViewChanged(action, value){
  if (gaViewTimer) clearTimeout(gaViewTimer);
  gaViewTimer = setTimeout(() => {
    gaViewTimer = 0;
    gaView(action, value);
  }, 900);
}
/* 견적·상담으로 나가는 링크는 한 곳에서 셉니다 — 전화 · 문자 · 카톡 · 견적서 · 이전설치 · 결제 */
document.addEventListener('click', e => {
  const a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
  if (!a) return;
  const href = a.getAttribute('href') || '';
  let cta = '';
  if (/^tel:/i.test(href)) cta = 'tel';
  else if (/^sms:/i.test(href)) cta = 'sms';
  else if (/pf\.kakao\.com/i.test(href)) cta = 'kakao';
  else if (/quote(-\w+)?\.html/i.test(href)) cta = 'quote_form';
  else if (/relocation(-\w+)?\.html/i.test(href)) cta = 'relocation_form';
  else if (/checkout(-\w+)?\.html/i.test(href)) cta = 'checkout';
  if (!cta) return;
  const placement = a.closest('.panel-foot') ? 'panel_foot'
    : a.closest('.modal') ? 'modal'
    : a.closest('.topbar') ? 'header'
    : a.closest('.stage') ? 'stage'
    : a.closest('.panel') ? 'panel'
    : 'other';
  gaCta(cta, placement);
}, true);

/* 실사 모드 사용 여부 — 2026-12-03 3D 단독 모드 배포.
   화면의 실사/3D 토글은 숨겼고, 실사 코드·에셋은 그대로 남겨 둔다.
   새 촬영본으로 실사 모드를 되살릴 때는 이 값을 true 로 바꾸고
   configurator.html 의 #modeSwitch hidden/display:none 만 지우면 된다. */
const PHOTO_MODE_ENABLED = false;

/* ---- 최소 제작 규격 (등급별) ----
   등급마다 최소 규격이 다르고, 그 아래로는 내려가지 않는다.
     · 슈퍼싱글       1,500 × 1,800
     · 슈퍼싱글 플러스 2,000 × 2,000
     · 더블           2,200 × 2,400
   가로·세로 각각 그 등급의 최소치로 막는다 — 1,500×2,000 처럼 한 쪽만 큰 조합은 만들 수 있다. */
const MIN_SIDE_MM = 1500;      // (실험실 장비 배치) 한 변 최소
const MIN_LONG_MM = 1800;      // (실험실 장비 배치) 긴 변 최소
function modelMin(model){
  const g = PSP.GRADES[GRADE_KEY[model || state.model]] || PSP.GRADES.value;
  return { w: g.min.w, d: g.min.d };
}
function fitDims(w, d, model){
  const m = modelMin(model);
  return {
    w: Math.min(MAX_DIM, Math.max(m.w, Math.round(Number(w) || m.w))),
    d: Math.min(MAX_DIM, Math.max(m.d, Math.round(Number(d) || m.d)))
  };
}
/* ---- 특주(계약) 치수 (2026-12-27) ----------------------------------------
   고객 옵션·계약 링크(?s= … · ?w=&d=)로 등급 최소 규격보다 작은 실제 제조 치수(예: 1,300×2,000)가
   들어오면 3D·요약 표기는 그 치수를 그대로 보여 줍니다.
   · 금액은 기존 단가 정책 그대로 — PSP 가 등급 최소 규격(1,500×1,800 등) 기준으로 계산합니다.
   · 화면 슬라이더·−/＋ 하한도 그 축의 계약 치수까지 내려가고, 그 아래로는 못 내려갑니다. */
let contractFloor = null;   // { w?, d? } — 링크로 들어온 최소 미만 계약 치수(축별)
function dimLo(axis){
  const m = modelMin();
  const base = axis === 'w' ? m.w : m.d;
  const cf = contractFloor && contractFloor[axis];
  return cf ? Math.min(base, cf) : base;
}
function fitDimsLo(w, d){
  const lw = dimLo('w'), ld = dimLo('d');
  return {
    w: Math.min(MAX_DIM, Math.max(lw, Math.round(Number(w) || lw))),
    d: Math.min(MAX_DIM, Math.max(ld, Math.round(Number(d) || ld)))
  };
}
function isCustomDims(){ const m = modelMin(); return state.w < m.w || state.d < m.d; }

/* ---- 조명 규칙 ----
   색온도는 조명 무드 토글(주백색 4000K ↔ 주광색 6500K)이 정하고 기본은 주백색 4000K.
   '라인타공 면 내부 유효 길이' 2,100mm 이상이면 레일등이 필수(자동 선택)이고,
   그 미만은 COB 매립등 2구가 기본(레일등 선택 가능).
   blueprint.html 과 같은 기준(finOf · 양 끝 벽 두께)을 씁니다. */
const LIGHT_RAIL_MIN_MM = 2100;
/* 레일등 ㄷ자(3면) 최소 사이즈 — 짧은 변이 이보다 짧으면 3면 레일이 너무 좁아 고를 수 없습니다 */
const RAIL_U_MIN_SHORT_MM = 2000;
const FIN_MM = 110;          // 외벽 액자틀 두께 (blueprint CFG.FIN)
let lightAuto = true;   // 지금 조명 선택이 규격 때문에 자동으로 정해진 것인지(사용자가 누르면 false)
let labPicked = false;  // 고객이 악기 칩을 직접 눌러 고른 적이 있는지 — 공유 요약의 악기 이름 표시 기준 (#4282③)

/* 등급별 2중 벽면 — blueprint GRADE_DEF.faces 와 같다 (플러스는 정면만) */
function dblFace(k){
  if (state.model === 'db') return true;
  if (state.model === 'ssp') return k === 'front';
  /* 도어 2짝은 등급(플러스·더블)에 이미 포함된 사양이라 별도 옵션으로 두지 않습니다.
     슈퍼싱글은 1중 벽체 그대로입니다. */
  return false;
}
/* ---- 등급별 벽체 단면 (2026-12-03 기준) ----
   · 슈퍼싱글       : 4면 모두 1중 110
   · 슈퍼싱글 플러스 : 정면만 2중 — 외벽 110 + 내벽 110 (맞붙은 두 겹)
   · 더블           : 4면 모두 2중 — 외벽 110 → 공기층 30 → 내벽 80
   실내 클리어 치수(state.w·d)는 등급과 무관하게 고정하고, 두꺼워지는 만큼은
   벽이 바깥으로 쌓입니다(아트보드·마루·천장 등 실내 마감은 제자리). */
const WALL_T_OUT = 0.11;    // 외벽 판
const WALL_T_IN_DB = 0.08;  // 더블 내벽 판
const WALL_T_AIR = 0.03;    // 더블 공기층
function wallLayers(name){
  if (!dblFace(name)) return [{ t: WALL_T_OUT, k: 'panel' }];
  if (state.model === 'db') return [{ t: WALL_T_IN_DB, k: 'inner' }, { t: WALL_T_AIR, k: 'air' }, { t: WALL_T_OUT, k: 'outer' }];
  return [{ t: WALL_T_OUT, k: 'inner' }, { t: WALL_T_OUT, k: 'outer' }];
}
/* 안쪽 면·바깥 면까지의 거리 — zIn 은 벽 그룹 로컬 +z(실내 쪽) 기준 */
function wallStack(name){
  const layers = wallLayers(name);
  const tIn = layers[0].t;
  const tTot = layers.reduce((a, L) => a + L.t, 0);
  return { layers, tIn, tTot, zIn: tIn/2, zOut: -(tTot - tIn/2) };
}
/* ---- 외경(state.w·d) → 실제 내경 (2026-12-04) ----
   규격은 도면(blueprint.html)과 같은 **외경** 기준이고, 벽 두께는 모두 안쪽으로 들어옵니다.
   · 슈퍼싱글        4면 110             → 내경 (W-220) × (D-220)
   · 슈퍼싱글 플러스 정면 220 · 나머지 110 → 내경 (W-220) × (D-330)
   · 더블            4면 220(110+30+80)  → 내경 (W-440) × (D-440) */
function innerFor(w, d){
  const tW = (wallStack('left').tTot + wallStack('right').tTot) * 1000;
  const tD = (wallStack('front').tTot + wallStack('back').tTot) * 1000;
  return {
    w: Math.max(700, Math.round(w - tW)),
    d: Math.max(700, Math.round(d - tD))
  };
}
function innerDims(){ return innerFor(state.w, state.d); }

/* ---- 중앙등 분기 — 실내(내경) 면적 기준 (2026-12-13) ----
   · 4.0㎡ 미만 : 원형 중앙등 18~20W (Ø370 플러시 — 지금까지 쓰던 등)
   · 4.0㎡ 이상 : 고와트 정사각 520×520 · 50W 한 가지
        (2027-01-02 — 640×640 은 천장 폭에 비해 너무 커서 520×520 으로 축소)
   면적은 외경이 아니라 안쪽 면 사이 실제 내경(innerDims)으로 잰다 —
   2,400×3,000 더블이면 내경 1,960×2,560 = 5.02㎡ 라 사각등, 2,200×2,400 더블은
   1,760×1,960 = 3.45㎡ 라 원형등, 싱글 2,000×2,000 은 1,780×1,780 = 3.17㎡ 라 원형등이다. */
const CEN_LIGHT_MIN_SQM = 4.0;      /* 이 면적부터 고와트 사각등 */
const CEN_PANEL_MM = 520;           /* 사각 면조명 한 변 — 정사각 단일 규격 */
function centralLightPlan(){
  const inn = innerDims();
  const area = (inn.w * inn.d) / 1e6;
  const short = Math.max(1, Math.min(inn.w, inn.d));
  const ratio = Math.max(inn.w, inn.d) / short;
  /* 저층 공간(외고 ≤ 1,850)은 규격과 상관없이 원형 직부등 1구 고정 — 4.0㎡ 이상 대형도 사각 520×520 50W 로 바뀌지 않는다 */
  if (area < CEN_LIGHT_MIN_SQM || lowCeilOn()){
    return { type:'round', area, ratio, w:0.37, d:0.37, watt:'18~20W', size:'Ø370',
             label: lowCeilOn() ? '원형 직부등 1구' : '원형 18~20W', short: lowCeilOn() ? '원형 직부등' : '원형', gain:1 };
  }
  const sd = CEN_PANEL_MM / 1000, st = CEN_PANEL_MM + '×' + CEN_PANEL_MM;
  return { type:'square', area, ratio, w:sd, d:sd, watt:'50W', size:st,
           label:'사각 ' + st + ' 50W', short:'사각 면조명', gain:1.12 };
}
/* 중앙등 한 줄 이름 — 패널·사양 카드·3D 머리말이 같은 말을 쓴다 */
function centralLightLabel(){ const p = centralLightPlan(); return p.label + ' · 실내 ' + p.area.toFixed(2) + '㎡'; }

/* 중앙등 소제목 — 규격이 바뀔 때마다 지금 형태·면적으로 (rebuild 마다 돈다) */
function syncCenNote(){
  const el = $('#cenLedNote');
  if (el) el.textContent = '천장 중앙 ' + centralLightLabel();
}
function outerDims(){ return { w: state.w, d: state.d }; }

/* 라인타공 면의 내부 유효 길이(mm) — 그 면 양 끝의 벽 두께를 뺀다.
   뒷면은 좌·우 끝, 좌/우측면은 앞·뒤 끝이 벽이 된다 (blueprint lineEnds 와 동일). */
function slatLineLen(){
  const face = state.slatPos || 'back';
  const outer = (face === 'back') ? state.w : state.d;
  const ends = (face === 'back') ? ['left', 'right'] : ['back', 'front'];
  const fin = k => FIN_MM * (dblFace(k) ? 2 : 1);
  return Math.max(300, outer - fin(ends[0]) - fin(ends[1]));
}
function railRequired(){ return slatLineLen() >= LIGHT_RAIL_MIN_MM; }
/* 지금 치수에서 3면 레일등을 고를 수 있는지 — 짧은 변(가로·세로 중 작은 쪽) 기준 */
function railUAllowed(w, d){
  return Math.min(w == null ? state.w : w, d == null ? state.d : d) >= RAIL_U_MIN_SHORT_MM;
}
/* 이미 3면 레일등을 골랐는데 치수가 줄어 못 쓰게 되면 기본 조명으로 되돌립니다.
   railRequired()가 참이면 syncUI의 enforceLightRule이 레일등으로 다시 맞춥니다. */
function guardRailU(notify){
  if (state.light !== 'rail_u' || railUAllowed()) return false;
  state.light = railRequired() ? 'rail' : 'cob4000';
  lightAuto = true;
  if (notify) showToast('짧은 변이 2,000mm 미만이라 레일등 ㄷ자(문 쪽 제외 3면)를 해제했습니다.');
  return true;
}
function defaultLight(){ return railRequired() ? 'rail' : 'cob4000'; }
/* 레일 길이 — blueprint 와 같이 내부 길이로 1m / 1.5m / 2m 를 자동 추천하고,
   내부보다 길면 줄인다. 스팟 헤드는 레일 500mm 당 1개(1m 2개 · 1.5m 3개 · 2m 4개). */
function railLenMM(){
  const len = slatLineLen();
  const want = len >= 2700 ? 2000 : (len >= LIGHT_RAIL_MIN_MM ? 1500 : 1000);
  return Math.max(400, Math.min(want, len - 80));
}
function railHeadCount(lenMM){ return Math.max(2, Math.round(lenMM / 500)); }
function enforceLightRule(){
  /* 저층 공간(?h=≤1,850)은 규격과 상관없이 원형 직부등 1구(slim1) 고정 — 레일등 자동 전환을 하지 않는다 */
  if (lowCeilOn()) return;
  if (railRequired()){
    if (state.light !== 'rail' && state.light !== 'rail_u'){ state.light = 'rail'; lightAuto = true; }
  } else if (lightAuto && (state.light === 'rail' || state.light === 'rail_u')){
    state.light = 'cob4000';
  }
}

const $ = (s, r = document) => r.querySelector(s);
const fmt = n => Number(n).toLocaleString('ko-KR');
const pick = (arr, v) => arr.find(o => o.v === v) || arr[0];
/* 조명 이름 한 곳에서 */
function lightName(v){
  return v === 'slim1' ? '원형 직부등 1구' : (v === 'rail' ? '레일등' : (v === 'rail_u' ? '레일등 ㄷ자' : 'COB 2구'));
}
/* 금액 부호 — 할인(−)도 같은 모양으로 */
const signedWon = n => (n < 0 ? '−' : '+') + fmt(Math.abs(n));

/* ============================ [2-B] 조합 저장 · 설계도 연동 ============================
   · 현재 옵션을 1안~3안으로 저장(이 브라우저 localStorage)
   · 같은 옵션을 쿼리 파라미터로 blueprint.html / configurator.html 에 넘긴다
   · 관리자(admin.html)도 같은 키로 링크를 만든다 → 한 곳에서 정의한 키만 쓰면 된다  */
const SLOT_KEY = 'beo-sim-slots-v1';
const BLUEPRINT_FILE = 'blueprint.html';

function simSpec(){
  const sp = {
    w: state.w, d: state.d, model: state.model,
    ab: state.artboard, sl: state.slat, sp: state.slatPos || 'back',
    sl2: state.slat2 || '',
    mo: state.molding || moldForArtboard(state.artboard),
    /* 저층 공간(?h=≤1,850)은 원형 직부등 1구(slim1) — COB 를 싣지 않는다 (2026-12-28) */
    light: state.light, lt: state.ledTemp, fl: state.floor,
    door: state.door, hg: state.hinge, d2: false, fm: !!state.flame,
    win: state.window, wp: state.winPos || 'left', pr: state.project,
    fv: !!state.floorvib, sh: state.ship,
    tone: state.tone || 'off', tl: state.toneLow || TONE_LOW_DEFAULT, lamp: lampModeNow(),
    ac: { use: state.acoustic.use, pkg: state.acoustic.pkg,
          bass: state.acoustic.bass, diff: state.acoustic.diff, cloud: state.acoustic.cloud }
  };
  /* ?h= 높이 미리보기에서만 높이(mm)를 싣는다 — 상담 접수·도면 링크가 저층(≤1,850)을 알아보게. 일반 높이는 키 없음 */
  if (heightPreviewOn()) sp.h = CUSTOM_H_MM;
  return sp;
}
function winName(sp){
  const w = pick(WINDOWS, sp.win);
  if(!sp.win || sp.win === 'none') return '없음';
  return (w.isDouble ? '이중창 1,200' : w.label) + ' · ' + (WALL_LABEL[sp.wp] || '좌측');
}
function specSummary(sp){
  if (!sp) return '';
  const a = pick(ARTBOARD, sp.ab), s = pick(SLAT, sp.sl), f = pick(FLOOR, sp.fl);
  const d = DOORS.find(x => x.v === sp.door) || DOORS[0];
  const fit = fitDims(sp.w, sp.d, sp.model);
  const toneTxt = sp.tone === 'art'
    ? `2단 투톤 아트보드 (상단 ${a.label}·하단 ${pick(ARTBOARD, sp.tl || TONE_LOW_DEFAULT).label})`
    : (sp.tone === 'slat' ? `2단 투톤 세로결 라인타공 (하단 ${s.label})` : '');
  return [
    `${fmt(fit.w)}×${fmt(fit.d)}`,
    `아트보드 ${a.label}`,
    toneTxt || `타공 ${s.label}·${WALL_LABEL[sp.sp] || '후면'}`,
    ...(sp.light === 'slim1'
      ? [`원형 직부등 1구 (${sp.lt === '6500' ? '주광색 6500K' : '주백색 4000K'})`]
      : [(sp.light === 'rail' ? '레일등' : (sp.light === 'rail_u' ? '레일등 ㄷ자(문 쪽 제외 3면)' : 'COB 2구')), `중앙등 ${sp.lt === '6500' ? '6500K' : '4000K'}`]),
    `마루 ${f.label}`,
    `문 ${d.label}·${sp.hg === 'left' ? '좌경첩' : '우경첩'}`,
    sp.win === 'casement' ? `여닫이창 600×600 (캐스먼트) · ${WALL_LABEL[sp.wp] || '좌측'}` : `시창 ${winName(sp)}`,
    sp.pr === 'in' ? '프로젝트창 1,200×600 포함' : (sp.pr === 'in600' ? '프로젝트창 600×600 포함' : ''),
    (ROOM_ACOUSTIC && sp.ac && sp.ac.pkg && sp.ac.pkg !== 'none') ? `룸튜닝 ${AC_PKG_LABEL[sp.ac.pkg] || ''}` : ''
  ].filter(Boolean).join(' · ');
}
/* 등급 → 링크 파라미터(gr). 도면 blueprint.html 이 읽는 single/plus/double 로 넘기고,
   시뮬레이터도 같은 값을 별칭으로 읽는다. */
const GRADE_Q = { ss:'single', ssp:'plus', db:'double' };
function simQueryStr(sp){
  sp = sp || simSpec();
  const q = new URLSearchParams();
  q.set('sim', '1');
  /* 어느 시뮬레이터에서 왔는지 — 상담 신청서의 '3D에서 다시 보기'가
     같은 시뮬레이터로 돌아가도록 (beta 는 sv=b · 정식 configurator.html 은 sv 없음 = 신청서 기본값 configurator.html) */
  if (IS_BETA_PAGE) q.set('sv', 'b');
  q.set('w', sp.w); q.set('d', sp.d);
  /* ?h= 높이 미리보기는 높이(mm)를 그대로 넘긴다 — 도면(blueprint)·3D 가 저층(≤1,850)을 같은 기준으로 그린다 */
  if (heightPreviewOn()) q.set('h', String(CUSTOM_H_MM));
  if (GRADE_Q[sp.model]) q.set('gr', GRADE_Q[sp.model]);
  q.set('da', sp.door); q.set('hg', sp.hg); q.set('lf', sp.sp);
  /* 저층 원형 직부등 1구(slim1)는 lm 을 싣지 않는다 — options.html 정본과 같은 규칙(COB 누출 0) */
  if (sp.light !== 'slim1') q.set('lm', sp.light === 'rail_u' ? 'rail_u' : (sp.light === 'rail' ? 'rail' : 'cob'));
  if (sp.win && sp.win !== 'none'){ q.set('ws', sp.win); q.set('wc', '1'); q.set('wn', sp.wp); }
  if (sp.pr === 'in') q.set('pj', 'in');
  else if (sp.pr === 'in600') q.set('pj', 'in600');
  if (sp.sl2) q.set('sl2', sp.sl2);
  if (sp.fm) q.set('fm', '1');
  if (sp.d2) q.set('d2', '1');
  if (sp.fv) q.set('fv', '1');
  if (sp.sh && sp.sh !== 'metro') q.set('sh', sp.sh);
  q.set('bb', pick(ARTBOARD, sp.ab).label);
  q.set('sl', pick(SLAT, sp.sl).label);
  q.set('mo', pick(MOLDING, sp.mo || moldForArtboard(sp.ab)).label);
  q.set('fl', pick(FLOOR, sp.fl).label);
  /* 02 스타일 트림(#4516) — 03 시그니처 추가금·요약을 상담 신청서가 같은 기준으로 읽도록 */
  if (sp.tone === 'slat' || sp.tone === 'art'){ q.set('tone', sp.tone); if (sp.tone === 'art') q.set('tl', sp.tl || TONE_LOW_DEFAULT); }
  if (sp.lt !== '4000') q.set('lt', sp.lt);
  /* 룸 어쿠스틱 — 용도·패키지·수량을 상담 신청서와 3D 복귀 링크에 그대로 싣습니다 (베타 전용) */
  if (ROOM_ACOUSTIC && sp.ac && sp.ac.pkg && sp.ac.pkg !== 'none'){
    q.set('acu', sp.ac.use);
    q.set('acp', sp.ac.pkg);
    q.set('acb', sp.ac.bass);
    q.set('acd', sp.ac.diff);
    q.set('acc', sp.ac.cloud);
  }
  return q.toString();
}
function blueprintHref(sp){ return BLUEPRINT_FILE + '?' + simQueryStr(sp); }
function selfHref(sp){
  const base = location.origin && /^https?:/.test(location.protocol) ? location.origin + location.pathname : 'configurator.html';
  return base + '?' + simQueryStr(sp);
}

/* ---- 저장 조합 읽기·쓰기 (2026-12-14 안정화) — 정식 configurator.js 와 같은 규칙 ----------
   localStorage 값은 언제든 깨질 수 있습니다(다른 탭이 반쯤 쓴 값·옛 버전 키).
     · JSON 이 깨지면 원본을 `beo-sim-slots-v1-broken` 에 보관하고 빈 목록 — 화면은 그대로
     · 배열이 아니면 무시, 3칸을 넘으면 자름
     · 각 안은 slotSpec() 으로 정규화 — 빠진 키는 기본값, 범위를 벗어난 수치는 등급 최소 규격
   베타는 룸 어쿠스틱까지 저장하므로 그 값(ac)도 같이 정규화합니다. */
const SLOT_BROKEN_KEY = SLOT_KEY + '-broken';
function slotNum(v, fb){
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Math.round(n) : fb;
}
function slotPick(list, v, fb){ return list.some(x => x.v === v) ? v : fb; }
function gradeForDims(w, d){
  if (w >= PSP.GRADES.premium.min.w && d >= PSP.GRADES.premium.min.d) return 'db';
  if (w >= PSP.GRADES.standard.min.w && d >= PSP.GRADES.standard.min.d) return 'ssp';
  return 'ss';
}
function slotAc(raw){
  if (!ROOM_ACOUSTIC || !raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const a = state.acoustic;
  return {
    use: ACOUSTIC_USES.some(x => x.v === raw.use) ? raw.use : a.use,
    pkg: ['none','value','studio','custom'].includes(raw.pkg) ? raw.pkg : 'none',
    bass: acNearest(raw.bass, AC_BASS_STEPS),
    diff: acNearest(raw.diff, AC_DIFF_STEPS),
    cloud: acNearest(raw.cloud, AC_CLOUD_STEPS)
  };
}
function slotSpec(raw){
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const w = slotNum(raw.w, 0), d = slotNum(raw.d, 0);
  if (!w || !d) return null;
  const model = MODELS.some(x => x.id === raw.model) ? raw.model : gradeForDims(w, d);
  const fit = fitDims(w, d, model);
  const sp = slotPick(WALLS3, raw.sp, 'back');
  const ab = slotPick(ARTBOARD, AB_LEGACY[raw.ab] || raw.ab, DEFAULTS.artboard);
  const light = raw.light === 'slim1' ? 'slim1' : slotPick(LIGHT, raw.light, 'cob4000');
  return {
    w: fit.w, d: fit.d, model,
    ab,
    sl: slotPick(SLAT, raw.sl, DEFAULTS.slat),
    sp,
    sl2: (WALLS3.some(x => x.v === raw.sl2) && raw.sl2 !== sp) ? raw.sl2 : '',
    mo: slotPick(MOLDING, raw.mo, moldForArtboard(ab)),
    light: (light === 'rail_u' && Math.min(fit.w, fit.d) < RAIL_U_MIN_SHORT_MM) ? 'cob4000' : light,
    lt: slotPick(LEDTEMP, raw.lt, DEFAULTS.ledTemp),
    fl: slotPick(FLOOR, raw.fl, DEFAULTS.floor),
    door: slotPick(DOORS, raw.door, DEFAULTS.door),
    hg: slotPick(HINGES, raw.hg, 'right'),
    win: slotPick(WINDOWS, raw.win, 'none'),
    wp: slotPick(WALLS3, raw.wp, 'left'),
    pr: slotPick(PROJECTS, raw.pr, 'none'),
    fm: raw.fm === true,
    fv: raw.fv === true,
    sh: slotPick(SHIP, raw.sh, SHIP[0].v),
    tone: slotPick(TONE_MODES, raw.tone, 'off'),
    tl: slotPick(ARTBOARD, AB_LEGACY[raw.tl] || raw.tl, TONE_LOW_DEFAULT),
    lamp: slotPick(LAMP_MODES, raw.lamp, 'all'),
    ac: slotAc(raw.ac)
  };
}
function readSlots(){
  let raw = null;
  try { raw = localStorage.getItem(SLOT_KEY); }
  catch (e){ return []; }
  if (!raw) return [];
  let a;
  try { a = JSON.parse(raw); }
  catch (e){
    console.warn('[저장 조합] 저장값이 깨져 초기화합니다:', e && (e.message || e));
    try { localStorage.setItem(SLOT_BROKEN_KEY, String(raw).slice(0, 4000)); } catch (_){}
    try { localStorage.removeItem(SLOT_KEY); } catch (_){}
    return [];
  }
  if (!Array.isArray(a)) return [];
  return a.slice(0, 3).map(slotSpec);
}
function writeSlots(a){
  try { localStorage.setItem(SLOT_KEY, JSON.stringify((Array.isArray(a) ? a : []).slice(0, 3))); }
  catch (e){ console.warn('[저장 조합] 이 브라우저에 저장하지 못했습니다:', e && (e.message || e)); }
}
function assignSpec(sp){
  /* 등급(state.model)과 치수(state.w·d)는 서로 다른 축이다 — 2,200×2,400 이 곧 더블이 아니다.
     링크·저장값이 등급을 지정하면 치수가 표준 규격과 달라도 그 등급을 그대로 유지하고,
     등급이 없는 옛 링크·저장값만 치수로 등급을 추정한다. */
  const asked = (sp.model && (sp.model === 'custom' || MODELS.some(x => x.id === sp.model))) ? sp.model : null;
  if (asked && asked !== 'custom') state.model = asked;
  /* 치수는 정해진 등급의 최소 규격으로 보정한다 — 등급을 먼저 정하고 치수를 맞춰야 최소치가 어긋나지 않는다 */
  const fit = fitDims(sp.w || state.w, sp.d || state.d, state.model);
  state.w = fit.w; state.d = fit.d;
  /* 계약·옵션 링크의 특주 치수 — 등급 최소 미만이어도 실제 제조 치수를 그대로 반영 */
  if (sp.contractDims){
    const m0 = modelMin(state.model);
    const aw = Math.round(Number(sp.w) || 0), ad = Math.round(Number(sp.d) || 0);
    if (aw >= 600 && aw <= MAX_DIM){ state.w = aw; if (aw < m0.w) contractFloor = Object.assign({}, contractFloor, { w: aw }); }
    if (ad >= 600 && ad <= MAX_DIM){ state.d = ad; if (ad < m0.d) contractFloor = Object.assign({}, contractFloor, { d: ad }); }
  }
  if (sp.sl2 && WALLS3.some(x => x.v === sp.sl2) && sp.sl2 !== sp.sp) state.slat2 = sp.sl2; else state.slat2 = '';
  if (typeof sp.fm === 'boolean') state.flame = sp.fm;
  if (typeof sp.fv === 'boolean') state.floorvib = sp.fv && state.model === 'db';
  if (SHIP.some(x => x.v === sp.sh)) state.ship = sp.sh;
  if (ARTBOARD.some(x => x.v === (AB_LEGACY[sp.ab] || sp.ab))) state.artboard = AB_LEGACY[sp.ab] || sp.ab;
  if (SLAT.some(x => x.v === sp.sl)) state.slat = sp.sl;
  /* 몰딩은 링크·저장값에 실린 색을 그대로 따릅니다(없는 옛 링크는 아트보드 색으로 계산) */
  state.molding = MOLDING.some(x => x.v === sp.mo) ? sp.mo : autoMolding();
  if (WALLS3.some(x => x.v === sp.sp)) state.slatPos = sp.sp;
  /* 저장한 조합·링크가 조명을 지정했으면 그 값을 사용자의 선택으로 봅니다 (2026-12-14 수정).
     예전에는 지정 값만 넣고 lightAuto 를 그대로 둬서, 저장해 둔 '레일등 ㄷ자' 조합을
     불러오면 enforceLightRule 이 곧바로 COB 로 되돌렸습니다 — 불러온 안과 비교표 금액이
     100,000원 어긋나던 원인입니다. (applyQueryParams 의 lm 처리와 같은 기준) */
  if (LIGHT.some(x => x.v === sp.light)){
    if (state.light !== sp.light) lightAuto = false;
    state.light = sp.light;
  }
  if (LEDTEMP.some(x => x.v === sp.lt)) state.ledTemp = sp.lt;
  if (FLOOR.some(x => x.v === sp.fl)) state.floor = sp.fl;
  if (DOORS.some(x => x.v === sp.door)) state.door = sp.door;
  if (HINGES.some(x => x.v === sp.hg)) state.hinge = sp.hg;
  if (WINDOWS.some(x => x.v === sp.win)) state.window = sp.win;
  if (WALLS3.some(x => x.v === sp.wp)) state.winPos = sp.wp;
  if (PROJECTS.some(x => x.v === sp.pr)) state.project = sp.pr;
  /* 2단 투톤·조명 2구 스위치는 있을 때만 — 옛 저장값·링크는 건드리지 않습니다 */
  if (TONE_MODES.some(x => x.v === sp.tone)) state.tone = sp.tone;
  if (ARTBOARD.some(x => x.v === (AB_LEGACY[sp.tl] || sp.tl))) state.toneLow = AB_LEGACY[sp.tl] || sp.tl;
  if (LAMP_MODES.some(x => x.v === sp.lamp)) state.lampMode = sp.lamp;
  if (state.tone === 'slat' && TONE_SLAT.indexOf(state.slat) < 0) state.slat = TONE_SLAT[0];
  if (state.tone !== 'off') state.slat2 = '';
  if (sp.ac) assignAcoustic(sp.ac);
  if (state.window !== 'none' && state.winPos === state.slatPos){
    state.winPos = FREE_ORDER.find(w => w !== state.slatPos) || 'left';
  }
  /* 링크·저장값으로 들어온 조합도 같은 기준 — 짧은 변 2,000mm 미만이면 3면 레일등은 쓰지 않는다 */
  guardRailU(false);
}
function applySpec(sp){ assignSpec(sp); syncUI(); rebuild(); }

/* 등급 파라미터 별칭 — 관리자 등급키(ss/ssp/db) · 도면 등급키(single/plus/double) · 단가 스튜디오 키(value/standard/premium)를 모두 받는다 */
const GRADE_ALIAS = {
  ss:'ss', value:'ss', single:'ss',
  ssp:'ssp', standard:'ssp', plus:'ssp',
  db:'db', double:'db', premium:'db',
  custom:'custom'
};
/* 링크로 넘어온 등급(gr / grade / model)을 state.model 키로 — 없으면 null(치수로만 추정) */
function gradeFromQuery(q){
  const raw = q.get('gr') || q.get('grade') || q.get('model');
  if (raw == null || String(raw).trim() === '') return null;
  return GRADE_ALIAS[String(raw).trim().toLowerCase()] || null;
}

/* 관리자·설계도에서 넘긴 쿼리 파라미터로 시작 상태를 맞춘다 */
/* 쇼룸 '04 나만의 커스텀'에서 넘어왔는지 — 넘어오면 규격 슬라이더로 안내합니다 */
let customEntry = false;

/* 결제 화면에서 돌아온 경우(?from=checkout) — 같은 탭 sessionStorage 에 남긴
   마지막 3D 구성(checkoutData 의 s·hp)을 등급이 같을 때만 돌려준다. */
function checkoutBackSaved(){
  try {
    const q = new URLSearchParams(location.search);
    if (q.get('from') !== 'checkout') return null;
    const raw = sessionStorage.getItem('beo_checkout_from_3d');
    if (!raw) return null;
    const d = JSON.parse(raw);
    if (!d || !d.s) return null;
    if (d.ts && (Date.now() - d.ts) > 1000 * 60 * 180) return null;
    const gr = q.get('gr') || q.get('grade') || q.get('model');
    if (gr && GRADE_ALIAS[String(gr).trim().toLowerCase()] && GRADE_ALIAS[String(gr).trim().toLowerCase()] !== d.tier) return null;
    return d;
  } catch (e){ return null; }
}
function applyQueryParams(){
  const q = new URLSearchParams(location.search);
  /* 문 폭 &dw=(mm) — 옵션 선택 계약 링크에서 넘어온 문 폭. ?s= 유무와 무관하게 먼저 읽는다(공유 코드 밖 파라미터) */
  if (q.has('dw')) setDoorWidthMm(q.get('dw'));
  /* 꾸민 상태 공유 링크(?s=…) — 있으면 이 값이 최우선입니다(예전 파라미터는 읽지 않습니다).
     깨진 값이면 조용히 기본 사양으로 열고, 아래 예전 경로를 그대로 탑니다. */
  if (q.get(SHARE_PARAM)){
    const shared = decodeShare(q.get(SHARE_PARAM));
    if (shared){
      applyShareSpec(shared);
      shareIn = shared;
      customEntry = false;
      return;
    }
    console.warn('[공유 링크] 주소가 손상되어 기본 사양으로 엽니다');
  }
  /* 결제 화면(checkout-beta)의 '3D에서 다시 보기' — ?from=checkout&gr=..&w=..&d=.. 로만 돌아와
     구성이 초기화되던 문제. checkoutData() 가 sessionStorage 에 남긴 공유 코드를 같은 등급일 때만 되살린다. */
  if (q.get('from') === 'checkout'){
    const cs = checkoutBackSaved();
    if (cs){
      const shared = decodeShare(cs.s);
      if (shared){
        applyShareSpec(shared);
        shareIn = shared;
        customEntry = false;
        return;
      }
    }
  }
  customEntry = gradeFromQuery(q) === 'custom';
  if (!q.has('w') && !q.has('ws') && !q.has('bb') && !q.has('sl') && !q.has('lm')
      && !q.has('gr') && !q.has('grade') && !q.has('model') && !q.has('tone')
      && !q.has('acu') && !q.has('acp')) return;
  const byLabel = (arr, v) => (arr.find(x => x.label === v) || {}).v;
  const w = +q.get('w') || state.w, d = +q.get('d') || state.d;
  /* 등급은 링크 값을 최우선 — 등급이 없을 때만 assignSpec 이 치수로 추정한다 */
  assignSpec({
    w, d, contractDims: true,
    model: gradeFromQuery(q) || undefined,
    ab: byLabel(ARTBOARD, q.get('bb')) || AB_LABEL_LEGACY[q.get('bb')] || state.artboard,
    sl: byLabel(SLAT, q.get('sl')) || state.slat,
    mo: byLabel(MOLDING, q.get('mo')),
    sp: q.get('lf') || state.slatPos,
    light: (q.get('lm') === 'rail' || q.get('lm') === 'cob' || q.get('lm') === 'rail_u') ? (q.get('lm') === 'rail' ? 'rail' : (q.get('lm') === 'rail_u' ? 'rail_u' : 'cob4000')) : state.light,
    lt: q.get('lt') === '6500' ? '6500' : '4000',
    fl: byLabel(FLOOR, q.get('fl')) || state.floor,
    tone: q.get('tone') || undefined, tl: q.get('tl') || undefined,
    door: DOORS.some(x => x.v === q.get('da')) ? q.get('da') : state.door,
    hg: q.get('hg') === 'left' ? 'left' : 'right',
    win: WINDOWS.some(x => x.v === q.get('ws')) ? q.get('ws') : 'none',
    wp: WALLS3.some(x => x.v === q.get('wn')) ? q.get('wn') : 'left',
    pr: (q.get('pj') === 'in' || q.get('pj') === 'in600') ? q.get('pj') : 'none',
    sl2: WALLS3.some(x => x.v === q.get('sl2')) ? q.get('sl2') : '',
    fm: q.get('fm') === '1', d2: q.get('d2') === '1', fv: q.get('fv') === '1',
    sh: SHIP.some(x => x.v === q.get('sh')) ? q.get('sh') : state.ship
  });
  /* 조명 방식이 파라미터로 명시되면 그 값을 그대로 존중 — 자동 규칙이 처음부터 덮지 않게 */
  if (q.get('lm') === 'rail' || q.get('lm') === 'cob' || q.get('lm') === 'rail_u') lightAuto = false;
  if (q.has('acu') || q.has('acp')){
    assignAcoustic({
      use: q.get('acu'), pkg: q.get('acp'),
      bass: +q.get('acb') || 0, diff: +q.get('acd') || 0, cloud: +q.get('acc') || 0
    });
  }
}
/* 관리자·견적 안내 링크가 3D 뷰로 바로 열어 달라고 하면 그 뷰로 시작한다.
   view=3d(또는 exterior/interior/door/top) · 파라미터가 없으면 3D 기본 */
function applyViewParam(){
  const q = new URLSearchParams(location.search);
  const v = String(q.get('view') || '').toLowerCase();
  const map = { '3d': 'exterior', 'exterior': 'exterior', 'interior': 'interior', 'door': 'door', 'top': 'top', 'cut': 'cut' };
  const target = map[v];
  if (!target) return false;
  setView(target, true);
  return true;
}

/* ============================ [2-D] 꾸민 상태 한 줄 공유 (?s=) ============================
   2026-12-18 — 3D에서 꾸민 그대로를 카톡 한 줄로 보내고, 받은 사람이 같은 화면을 보게 합니다.
   GitHub 오픈소스(RoomCraft 등)의 URL 상태 압축 공유 방식을 베오방음 3D에 맞게 옮겼습니다.

   · 정식(configurator.html)은 건드리지 않습니다 — 베타에서만 동작합니다.
   · 외부 CDN·압축 라이브러리를 쓰지 않습니다. 값 배열을 JSON 한 줄로 만들고
     UTF-8 안전 base64url 로 감쌉니다(TextEncoder → btoa). 지금 값은 모두 영문 코드지만,
     나중에 한글 값이 들어와도 btoa 가 깨지지 않게 인코딩을 거칩니다. 오프라인·모바일에서도 즉시 동작.
   · 주소는 ?s=... 하나뿐입니다. 예전 링크(?sim=1&w=…&bb=…)도 그대로 열립니다 — s 가 있으면 s 가 우선.
   · 깨진 값(잘린 주소·옛 버전·범위 밖 숫자)은 조용히 기본값으로 돌아갑니다. 화면은 멈추지 않습니다.
   · **항목 순서가 곧 형식입니다.** 항목을 더할 때는 반드시 맨 뒤에 넣고 SHARE_VERSION 을 올립니다.
     (앞에 끼워 넣으면 지난주에 보낸 카톡 링크가 다른 사양으로 열립니다)
   · 15회차(2026-12-23): 맨 뒤에 치수 가이드·내 방 크기 4항목(dim · ron · rw · rd)을 덧붙여 v2 가 됐습니다.
     읽기는 v1 도 그대로 받습니다(없는 꼬리 항목은 기본값 — 옛 ?s= 링크 100% 호환).
     기본값(OFF)일 때는 꼬리를 잘라 보내 URL 길이를 늘리지 않습니다.                        */
const SHARE_VERSION = 3;
const SHARE_MIN_VERSION = 1;     /* 이 버전부터 계속 읽습니다 — 맨 뒤 추가만 한 바뀜은 하위 호환 */
const SHARE_PARAM = 's';
const SHARE_FILE = IS_BETA_PAGE ? 'configurator-beta.html' : 'configurator.html';
const SHARE_VIEWS = ['exterior', 'cut', 'interior', 'door', 'top'];
const SHARE_MOTIONS = ['play', 'sit', 'stand'];
const SHARE_AC_PKGS = ['none', 'value', 'studio', 'custom'];
/* list 는 함수로 둡니다 — BG_THEMES·LAB_INST 는 이 파일 아래쪽에서 정의되므로
   여기서 바로 읽으면 TDZ 오류로 3D 가 통째로 열리지 않습니다. 처음 쓸 때 한 번만 읽습니다. */
const SHARE_FIELDS = [
  { k:'w',      kind:'num',  def:1500, min:600, max:4000 },
  { k:'d',      kind:'num',  def:1800, min:600, max:4000 },
  { k:'model',  kind:'list', list: () => MODELS.map(x => x.id),        def:'ss' },
  { k:'ab',     kind:'list', list: () => ARTBOARD.map(x => x.v),       def:'beige' },
  { k:'sl',     kind:'list', list: () => SLAT.map(x => x.v),           def:'maple' },
  { k:'sp',     kind:'list', list: () => WALLS3.map(x => x.v),         def:'back' },   // 라인타공 면
  { k:'sl2',    kind:'list', list: () => [''].concat(WALLS3.map(x => x.v)), def:'' }, // 라인타공 추가 면
  { k:'mo',     kind:'list', list: () => MOLDING.map(x => x.v),        def:'maple' },
  { k:'light',  kind:'list', list: () => LIGHT.map(x => x.v).concat(['slim1']), def:'cob4000' },   // slim1 = 저층 원형 직부등 1구(맨 뒤 추가 · 기존 인덱스 0~2 그대로)
  { k:'lt',     kind:'list', list: () => LEDTEMP.map(x => x.v),        def:'4000' },
  { k:'fl',     kind:'list', list: () => FLOOR.map(x => x.v),          def:'oak' },
  { k:'door',   kind:'list', list: () => DOORS.map(x => x.v),          def:'right' },
  { k:'hg',     kind:'list', list: () => HINGES.map(x => x.v),         def:'right' },
  { k:'win',    kind:'list', list: () => WINDOWS.map(x => x.v),        def:'none' },
  { k:'wp',     kind:'list', list: () => WALLS3.map(x => x.v),         def:'right' },  // 시창 벽
  { k:'pr',     kind:'list', list: () => PROJECTS.map(x => x.v),       def:'none' },
  { k:'fm',     kind:'bit' },                                    // 방염 아트보드
  { k:'fv',     kind:'bit' },                                    // 바닥 방진·고출력
  { k:'sh',     kind:'list', list: () => SHIP.map(x => x.v),           def:'metro' },
  { k:'acu',    kind:'list', list: () => ACOUSTIC_USES.map(x => x.v),  def:'vocal' },
  { k:'acp',    kind:'list', list: () => SHARE_AC_PKGS,                def:'none' },
  { k:'acb',    kind:'num',  def:0, min:0, max:8 },              // 베이스트랩 수량
  { k:'acd',    kind:'num',  def:0, min:0, max:4 },              // 디퓨저 수량
  { k:'acc',    kind:'num',  def:0, min:0, max:1 },              // 천장 클라우드 수량
  { k:'view',   kind:'list', list: () => SHARE_VIEWS,                  def:'cut' },    // 3D 시점
  { k:'open',   kind:'bit' },                                    // 문 열기
  { k:'labOn',  kind:'bit' },                                    // 내 공간 체험(악기 배치) 켜짐
  { k:'inst',   kind:'list', list: () => LAB_INST.map(x => x.id),      def:'vocal' },
  { k:'h',      kind:'num',  def:175, min:150, max:195 },        // 캐릭터 키(cm)
  { k:'motion', kind:'list', list: () => SHARE_MOTIONS,                def:'play' },
  { k:'charOn', kind:'bit' },                                    // 캐릭터 표시
  { k:'bg',     kind:'list', list: () => BG_THEMES.map(x => x.v),      def:'showroom' },
  { k:'px',     kind:'num',  def:0, min:-4000, max:4000 },       // 악기 자리 x(mm · 부스 좌표)
  { k:'pz',     kind:'num',  def:0, min:-4000, max:4000 },       // 악기 자리 z(mm)
  { k:'rot',    kind:'num',  def:0, min:-360, max:360 },         // 악기 회전(도)
  { k:'dims',   kind:'str' },                                    // 직접 넣은 악기 규격 "digital:1320x380"
  /* ---- 2026-12-23 15회차 — 맨 뒤에만 추가 (v1 링크는 꼬리 없음 = 기본값) ---- */
  { k:'dim',    kind:'bit' },                                    // 3D 치수 가이드(치수선·문 열림 스윙) ON
  { k:'ron',    kind:'bit' },                                    // 내 방 크기 ON
  { k:'rw',     kind:'num',  def:3000, min:1500, max:8000 },     // 내 방 가로(mm)
  { k:'rd',     kind:'num',  def:3400, min:1500, max:8000 },     // 내 방 세로(mm)
  /* ---- 2026-12-26 17회차 — 맨 뒤에만 추가 (v1·v2 링크는 꼬리 없음 = 기본값) ---- */
  { k:'tone',   kind:'list', list: () => TONE_MODES.map(x => x.v),     def:'off' },       // 2단 투톤 (off·art·slat)
  { k:'toneLow',kind:'list', list: () => ARTBOARD.map(x => x.v),       def:'beige_d' }, // 아트보드 2단 하단 색 — 2026-12-30 기본값 진베이지
  { k:'lamp',   kind:'list', list: () => LAMP_MODES.map(x => x.v),     def:'all' }        // 조명 2구 스위치 연출
];
/* 꼬리 7항목(치수 가이드·내 방 크기 4 · 2단 투톤 3) — 기본값이면 잘라 보내 URL 을 부풀리지 않습니다 */
const SHARE_TAIL = 7;
function shareList(f){
  if (!f._list) f._list = (typeof f.list === 'function' ? f.list() : (f.list || []));
  return f._list;
}

/* ---- UTF-8 안전 base64url (외부 라이브러리 없음) ---- */
function b64uEncode(str){
  try {
    const bytes = new TextEncoder().encode(String(str));
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000){
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  } catch (e){ return ''; }
}
function b64uDecode(s){
  if (!s || typeof s !== 'string') return '';
  const b = s.trim().replace(/-/g, '+').replace(/_/g, '/').replace(/[^A-Za-z0-9+/=]/g, '');
  if (!b) return '';
  const pad = b.length % 4 ? '='.repeat(4 - (b.length % 4)) : '';
  let bin;
  try { bin = atob(b + pad); } catch (e){ return ''; }
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  try { return new TextDecoder().decode(bytes); } catch (e){ return ''; }
}

/* ---- 악기 직접 규격(가로×깊이 mm) — 쓰는 악기만 "id:가로x깊이" 로 ---- */
function shareDimsStr(){
  const out = [];
  const dims = lab.dims || {};
  Object.keys(dims).forEach(id => {
    const d = dims[id];
    if (!d || !(+d.w > 0) || !(+d.d > 0)) return;
    out.push(id + ':' + Math.round(+d.w) + 'x' + Math.round(+d.d));
  });
  return out.join(',');
}
function shareParseDims(str){
  const out = {};
  String(str || '').split(',').forEach(part => {
    const m = /^([a-z]+):(\d{2,4})x(\d{2,4})$/.exec(part.trim());
    if (!m) return;
    const w = Math.round(+m[2]), d = Math.round(+m[3]);
    if (!(w > 0) || !(d > 0)) return;
    out[m[1]] = { w, d };
  });
  return out;
}

/* ---- 지금 화면의 모든 값 (state + 내 공간 체험 lab + 시점) ---- */
function shareSnapshot(){
  return {
    w: state.w, d: state.d, model: state.model,
    ab: state.artboard, sl: state.slat,
    sp: state.slatPos || 'back', sl2: state.slat2 || '',
    mo: state.molding || moldForArtboard(state.artboard),
    light: state.light, lt: state.ledTemp, fl: state.floor,
    door: state.door, hg: state.hinge,
    win: state.window, wp: state.winPos || 'left', pr: state.project,
    fm: !!state.flame, fv: !!state.floorvib, sh: state.ship,
    acu: state.acoustic.use, acp: state.acoustic.pkg,
    acb: state.acoustic.bass, acd: state.acoustic.diff, acc: state.acoustic.cloud,
    view: SHARE_VIEWS.includes(state.view) ? state.view : 'exterior',
    open: !!state.open,
    labOn: !!lab.on, inst: lab.inst, h: lab.h, motion: lab.motion, charOn: !!lab.charOn,
    bg: lab.bg,
    px: lab.pos ? Math.round(lab.pos.x * 1000) : 0,
    pz: lab.pos ? Math.round(lab.pos.z * 1000) : 0,
    rot: lab.pos ? Math.round(lab.pos.rot * 180 / Math.PI) : 0,
    dims: shareDimsStr(),
    dim: !!dimGuide.on,
    ron: !!roomCheck.on,
    rw: roomCheck.w, rd: roomCheck.d,
    tone: TONE_MODES.some(t => t.v === state.tone) ? state.tone : 'off',
    toneLow: ARTBOARD.some(a => a.v === state.toneLow) ? state.toneLow : TONE_LOW_DEFAULT,
    lamp: lampModeNow()
  };
}

/* ---- 값 → 한 줄 코드 (배열 순서 고정) ---- */
function encodeShare(snap){
  const s = snap || shareSnapshot();
  const arr = [SHARE_VERSION];
  SHARE_FIELDS.forEach(f => {
    const v = s[f.k];
    if (f.kind === 'bit') arr.push(v ? 1 : 0);
    else if (f.kind === 'num') arr.push(Number.isFinite(+v) ? Math.round(+v) : f.def);
    else if (f.kind === 'str') arr.push(typeof v === 'string' ? v : '');
    else {
      const list = shareList(f);
      let i = list.indexOf(v);
      if (i < 0) i = list.indexOf(f.def);
      arr.push(i < 0 ? 0 : i);
    }
  });
  /* 맨 뒤 7항목(치수 가이드·내 방 크기 4 · 2단 투톤 3)은 기본값일 때 꼬리를 잘라냅니다 —
     기본 상태면 예전 v1 과 같은 길이로 줄어 QR 버전이 낮아집니다(2027-01-01 20회차: 목록 항목도
     기본값 인덱스와 비교 — 이전에는 목록 항목에서 바로 멈춰 꼬리를 한 칸도 자르지 못했습니다).
     decode 는 빠진 꼬리 항목을 기본값으로 채우므로 그대로 되읽힙니다. */
  for (let i = SHARE_FIELDS.length - 1; i >= SHARE_FIELDS.length - SHARE_TAIL; i--){
    const f = SHARE_FIELDS[i];
    let d0;
    if (f.kind === 'bit') d0 = 0;
    else if (f.kind === 'num') d0 = f.def;
    else if (f.kind === 'str') d0 = '';
    else { const list = shareList(f); d0 = Math.max(0, list.indexOf(f.def)); }
    if (arr[i + 1] !== d0) break;
    arr.pop();
  }
  return b64uEncode(JSON.stringify(arr));
}

/* ---- 한 줄 코드 → 값 (없는 항목·범위 밖 값은 기본값) ---- */
function decodeShare(raw){
  const txt = b64uDecode(raw);
  if (!txt) return null;
  let arr;
  try { arr = JSON.parse(txt); } catch (e){ return null; }
  if (!Array.isArray(arr) || !arr.length) return null;
  const ver = Math.round(+arr[0]);
  /* v1(치수·내 방 항목 없음)은 꼬리 기본값으로 그대로 읽습니다. 범위 밖 버전만 거절 */
  if (!Number.isFinite(ver) || ver < SHARE_MIN_VERSION || ver > SHARE_VERSION) return null;
  const out = {};
  SHARE_FIELDS.forEach((f, i) => {
    const v = arr[i + 1];
    if (v === undefined || v === null){
      out[f.k] = f.kind === 'bit' ? false : (f.kind === 'str' ? '' : f.def);
      return;
    }
    if (f.kind === 'bit') out[f.k] = (v === 1 || v === true || v === '1');
    else if (f.kind === 'num'){
      const n = Math.round(+v);
      out[f.k] = Number.isFinite(n) ? Math.max(f.min, Math.min(f.max, n)) : f.def;
    } else if (f.kind === 'str') out[f.k] = typeof v === 'string' ? v.slice(0, 200) : '';
    else {
      const list = shareList(f);
      const idx = Math.round(+v);
      out[f.k] = (Number.isFinite(idx) && idx >= 0 && idx < list.length) ? list[idx] : f.def;
    }
  });
  return out;
}

/* ---- 값 → 화면 (state 쪽: 옵션·규격·마감·시창·어쿠스틱) ---- */
function applyShareSpec(o){
  if (!o) return;
  assignSpec({
    w: o.w, d: o.d, model: o.model, contractDims: true,
    ab: o.ab, sl: o.sl, sp: o.sp, sl2: o.sl2 && o.sl2 !== o.sp ? o.sl2 : '', mo: o.mo,
    light: o.light, lt: o.lt, fl: o.fl, door: o.door, hg: o.hg,
    win: o.win, wp: o.wp, pr: o.pr, fm: !!o.fm, fv: !!o.fv, sh: o.sh,
    ac: { use: o.acu, pkg: o.acp, bass: o.acb, diff: o.acd, cloud: o.acc }
  });
  /* 링크가 지정한 조명은 사용자의 선택으로 봅니다 — 자동 규칙이 곧바로 덮지 않게 */
  if (LIGHT.some(x => x.v === o.light)) lightAuto = false;
  state.open = !!o.open;
  /* 2단 투톤·조명 2구 스위치 연출 — 없는 옛 링크는 기본값 */
  state.tone = TONE_MODES.some(t => t.v === o.tone) ? o.tone : 'off';
  state.toneLow = ARTBOARD.some(a => a.v === o.toneLow) ? o.toneLow : TONE_LOW_DEFAULT;
  state.lampMode = LAMP_MODES.some(m => m.v === o.lamp) ? o.lamp : 'all';
  if (state.tone === 'slat' && TONE_SLAT.indexOf(state.slat) < 0) state.slat = TONE_SLAT[0];
  if (state.tone !== 'off') state.slat2 = '';
  if (o.tone && o.tone !== 'off') state.molding = autoMoldingFor(state.tone, state.artboard, state.toneLow, state.slat);
}

/* ---- 값 → 3D (악기·사람·배경·시점) — 3D 씬이 선 뒤에만 부를 수 있습니다 ---- */
function applyShareLab(o){
  if (!o || !scene) return false;
  if (BG_THEMES.some(t => t.v === o.bg)) bgApply(o.bg);
  lab.motion = SHARE_MOTIONS.includes(o.motion) ? o.motion : lab.motion;
  lab.h = Math.max(150, Math.min(195, Math.round(+o.h) || 175));
  lab.charOn = !!o.charOn;
  if (o.labOn){
    lab.inst = LAB_INST.some(p => p.id === o.inst) ? o.inst : lab.inst;
    /* 기본값(보컬)이 아닌 악기를 실은 링크면 '직접 고른 악기'로 본다 — 공유 요약에 이름을 보여 준다 */
    if (LAB_INST.some(p => p.id === o.inst) && o.inst !== 'vocal') labPicked = true;
    /* 직접 넣은 악기 규격은 악기를 세우기 전에 넣어야 그 크기로 만들어집니다 */
    const dims = shareParseDims(o.dims);
    Object.keys(dims).forEach(id => { lab.dims[id] = dims[id]; });
    lab.on = true;
    labBuild();
    /* 자리·회전 — 좌표는 부스 좌표(규격이 같으므로 그대로 살아납니다). 벽을 넘지 않게 한 번 더 잡습니다. */
    if (lab.pos){
      lab.pos = labClampPos({ x: (+o.px || 0) / 1000, z: (+o.pz || 0) / 1000, rot: (+o.rot || 0) * Math.PI / 180 });
      labApplyPlace();
      labMeasure();
    }
    /* 펼침 섹션 '내 공간 체험' 을 열어 둡니다 — 받은 사람이 바로 악기·키를 보게 */
    const sec = document.querySelector('[data-xsec="space"]');
    if (sec) xsecSet(sec, true, true);
  } else {
    lab.on = false;
    labBuild();
  }
  labSyncMotionButtons();
  labUpdateCard();
  /* 주소에 view= 가 직접 있으면 그 시점이 링크 안의 시점보다 우선합니다 */
  const vq = String(new URLSearchParams(location.search).get('view') || '').toLowerCase();
  const vmap = { '3d':'exterior', exterior:'exterior', interior:'interior', door:'door', top:'top', cut:'cut' };
  setView(vmap[vq] || (SHARE_VIEWS.includes(o.view) ? o.view : 'exterior'), true);
  /* 치수 가이드 · 내 방 크기 (2026-12-23 15회차) — 규격·시점이 선 지금에야 그립니다 */
  applyShareExtras(o);
  return true;
}

/* ---- 공유 링크의 치수 가이드 ON/OFF · 내 방 크기 ON/OFF·가로×세로 복원 ---- */
function applyShareExtras(o){
  if (!o) return;
  /* 치수 가이드 — 버튼 상태와 3D 치수선·문 열림 스윙을 함께 맞춥니다 (내부 시점은 syncDimGuide 가 알아서 숨김) */
  const wantDim = !!o.dim;
  dimGuide.on = wantDim;
  const dmg = $('#dimToggle');
  if (dmg) dmg.setAttribute('aria-pressed', wantDim ? 'true' : 'false');
  syncDimGuide();
  /* 내 방 크기 — 1,500~8,000mm 밖·비정상 숫자는 한계값/기본값으로 안전하게 */
  const rnum = (v, fb) => {
    const n = Math.round(+v);
    if (!Number.isFinite(n) || n <= 0) return fb;
    return Math.max(1500, Math.min(8000, n));
  };
  roomCheck.w = rnum(o.rw, 3000);
  roomCheck.d = rnum(o.rd, 3400);
  roomCheck.on = !!o.ron;
  buildRoomBoundary();
  roomRenderCard();                 /* 토글·입력·프리셋·판정 카드·01 규격 배지까지 한 번에 동기화 */
  if (roomCheck.on){
    const sec = document.querySelector('[data-xsec="space"]');
    if (sec) xsecSet(sec, true, true);   /* 받은 사람이 내 방 크기 컨트롤을 바로 보게 */
  }
  syncInnerFitBar();
  invalidate(2);
}

/* 링크로 들어온 공유 상태 — start() 가 3D 를 세운 뒤 악기 배치까지 되살립니다 */
let shareIn = null;

/* ---- 주소 만들기 · 주소창 맞추기 ---- */
function shareBaseUrl(){
  try {
    if (/^https?:/.test(location.protocol)) return location.origin + location.pathname;
    return location.href.split(/[?#]/)[0];
  } catch (e){ return 'https://beosoundproof.com/' + SHARE_FILE; }
}
function shareUrl(){
  const u = shareBaseUrl() + '?' + SHARE_PARAM + '=' + encodeShare();
  /* ?h= 높이 미리보기(저층≤1,850)는 공유 링크에도 붙는다 — 받은 사람이 같은 높이·같은 원형 직부등 화면을 연다 */
  return heightPreviewOn() ? u + '&h=' + CUSTOM_H_MM : u;
}
let shareUrlTimer = 0;
let shareUrlLast = '';
function shareUrlSoon(){
  clearTimeout(shareUrlTimer);
  shareUrlTimer = setTimeout(shareUrlSync, 400);
}
function shareUrlSync(){
  clearTimeout(shareUrlTimer);
  shareUrlTimer = 0;
  if (!simUrlArmed) return;                             // 첫 화면(복원·시점 포함)이 다 선 뒤부터 주소를 합칩니다 — ?view= 같은 진입 파라미터를 먼저 지우지 않게
  if (!/^https?:/.test(location.protocol)) return;      // 파일로 열었을 때는 주소를 건드리지 않음
  const url = simShareUrl();
  if (!url || url === shareUrlLast || url === location.href){ shareUrlLast = url; return; }
  shareUrlLast = url;
  try { history.replaceState(history.state, '', url); } catch (e){ /* 주소를 못 바꿔도 화면은 그대로 */ }
}
/* ---- 주소창 조합 동기화 (공식 PR #182 이식 — 베타는 꾸민 상태 전체를 ?s= 한 줄 코드로) ----
   베타는 꾸민 상태 전체(사양 + 시점 + 내 공간 체험)를 ?s= 한 줄 코드로 주소에 담습니다.
   다만 주소 갱신이 syncUI 끝의 shareUrlSoon() 0.4초 디바운스뿐이라, 옵션을 바꾸고 0.4초 안에
   '상담 신청서'로 넘어가면 히스토리에 바뀌기 전 주소가 남아 뒤로가기 때 조합이 처음 상태로
   돌아갔습니다(공식 configurator.js PR #182 대응).
   · 조합이 확정된 syncUI(!light)에서 syncCtaLinks 와 함께 syncSimUrl() 을 즉시 실행합니다.
   · 첫 화면(복원 포함) 조합은 armSimUrl() 로 기준만 잡고, 조합이 바뀐 뒤부터 주소를 씁니다.
   · ?sim=·w= 처럼 정식 시뮬레이터의 조합 파라미터는 SIM_URL_KEYS 로 지우고 지금 조합의 ?s= 코드로
     다시 씁니다. 그 밖의 파라미터(warm=·noadapt·refl=·nofocus 등 스위치)는 그대로 보존합니다. */
const SIM_URL_KEYS = ['sim','sv','s','view','from','w','d','gr','grade','model','da','hg','lf','lm','ws','wc','wn','pj','sl2','fm','d2','fv','sh','bb','sl','mo','fl','lt','acu','acp','acb','acd','acc'];
let simUrlBase = null;      /* 첫 화면(applyQueryParams 적용 뒤) 조합 — simQueryStr 기준 */
let simUrlArmed = false;    /* 첫 syncUI 뒤에만 주소 동기화 시작 */
let simUrlDirty = false;    /* 사용자가 조합을 바꿔 주소를 다시 쓰기 시작했는지 */
function simShareUrl(){
  const next = new URLSearchParams();
  new URLSearchParams(location.search).forEach((v, k) => {
    if (SIM_URL_KEYS.indexOf(k) < 0 && !next.has(k)) next.append(k, v);
  });
  const code = encodeShare();
  if (!code) return '';
  next.set(SHARE_PARAM, code);
  return location.pathname + '?' + next.toString() + location.hash;
}
/* 주소 갱신 판단 열쇠 — 조합 + 치수 가이드/내 방 크기(공유 ?s= 꼬리 4항목) */
function simUrlKey(){
  return simQueryStr(simSpec()) + '|' + (dimGuide.on ? 1 : 0) + (roomCheck.on ? 1 : 0) + ':' + roomCheck.w + 'x' + roomCheck.d;
}
function armSimUrl(){ simUrlBase = simUrlKey(); simUrlArmed = true; }
function syncSimUrl(){
  if (!simUrlArmed) return;
  try {
    const key = simUrlKey();
    if (!simUrlDirty){
      if (key === simUrlBase) return;   /* 첫 진입 조합 그대로 — 주소를 건드리지 않는다 */
      simUrlDirty = true;               /* 조합이 바뀐 뒤부터 주소를 지금 조합으로 맞춘다 */
    }
    const url = simShareUrl();
    if (!url || url === location.pathname + location.search + location.hash) return;
    shareUrlLast = url;
    history.replaceState(history.state, '', url);
  } catch (_) { /* 주소를 바꿀 수 없는 환경(파일 열기 등) — 화면 동작은 그대로 */ }
}

/* ---- 공유 요약 한 줄 (2026-12-25 16회차) ----
   링크(?s=)에 실제로 담기는 조건을 복사하기 전에 한눈에 보여 줍니다:
   모델·외경(W×D) · 배치 악기(선택 시) · 치수 가이드 ON/OFF · 내 방 W×D(판정, ON 시).
   복사 영역(#shareSummary)과 확인 토스트에 같은 문구를 쓰고, '요약+링크 함께 복사' 는
   이 한 줄 + 줄바꿈 + 주소를 복사합니다(카톡·문자에 바로 붙여넣기).
   금액·약속성 문구는 넣지 않습니다. */
function shareSummarySegs(){
  const segs = [];
  segs.push({ t: `${modelName()} ${fmt(state.w)}×${fmt(state.d)}`, cls: 'ss-m' });
  /* 악기를 직접 고른 경우에만 이름 표시 — 첫 진입 기본(보컬 자동 배치)은 요약에 넣지 않는다 (#4282③) */
  if (lab.on && labPicked) segs.push({ t: labPreset().name, cls: 'ss-i' });
  segs.push({ t: `치수 ${dimGuide.on ? 'ON' : 'OFF'}`, cls: 'ss-dim ' + (dimGuide.on ? 'on' : 'off') });
  if (roomCheck.on){
    const ev = roomCheckEval();
    const vt = ev.status === 'ok' ? '설치 가능' : (ev.status === 'tight' ? '여유 빠듯' : '방보다 큼');
    segs.push({ t: `내 방 ${fmt(roomCheck.w)}×${fmt(roomCheck.d)}(${vt})`, cls: 'ss-room ' + ev.status });
  } else {
    segs.push({ t: '내 방 OFF', cls: 'ss-room off' });
  }
  return segs;
}
function shareSummaryLine(){ return shareSummarySegs().map(s => s.t).join(' · '); }
function syncShareSummary(){
  const el = $('#shareSummary');
  if (!el) return;
  const segs = shareSummarySegs();
  const line = segs.map(s => s.t).join(' · ');
  if (el.dataset.summary === line) return;
  el.dataset.summary = line;
  el.setAttribute('aria-label', line);
  el.innerHTML = segs.map((s, i) =>
    `<span class="ss-seg ${s.cls}">${escHtml(s.t)}${i < segs.length - 1 ? '<i class="ss-dot" aria-hidden="true"> · </i>' : ''}</span>`
  ).join('');
}

/* ---- 공유 링크 복사 (버튼 한 곳에서) ---- */
function shareFallbackCopy(text){
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, text.length);
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch (e){ return false; }
}
/* 공유 확인 토스트 — 제목 · 요약(조각 단위 줄바꿈) · 안내 3줄.
   좁은 폰에서도 '내 방' 처럼 한 조건이 중간에서 끊기지 않게 조각(.ts-seg)으로 그립니다. */
function showShareToast(title, segs, ms){
  const t = $('#toast');
  if (!t) return;
  t.classList.remove('warn');
  t.classList.add('multi');
  t.style.top = ''; t.style.bottom = '';   // 필 토스트가 남긴 인라인 자리 정리(공유 토스트는 CSS 하단 자리)
  t.innerHTML = `<b class="toast-h">${escHtml(title)}</b>`
    + `<span class="toast-s">${segs.map((s, i) => `<span class="ts-seg">${escHtml(s.t)}${i < segs.length - 1 ? '<i class="ss-dot" aria-hidden="true"> · </i>' : ''}</span>`).join('')}</span>`
    + `<span class="toast-n">카톡·문자에 붙여넣으면 이 3D 화면 그대로 열립니다</span>`;
  t.classList.add('on');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { t.classList.remove('on'); }, ms || 3600);
}
async function copyShareLink(placement, withSummary){
  shareUrlSync();                       // 주소창을 지금 사양으로 먼저 맞춥니다
  const url = shareUrl();
  const summary = shareSummaryLine();
  const text = withSummary ? (summary + '\n' + url) : url;   // 16회차: 요약+링크 함께 복사는 두 줄 텍스트
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; }
  catch (e){ ok = shareFallbackCopy(text); }
  if (ok){
    /* 확인 메시지에도 방금 복사한 구성 요약을 그대로 보여 줍니다 */
    showShareToast(withSummary ? '요약+링크를 함께 복사했습니다' : '공유 링크를 복사했습니다',
                   shareSummarySegs(), withSummary ? 4200 : 3600);
  } else {
    showToast('복사가 막혔습니다 · 주소창의 주소를 복사해 주세요', 3600, 'warn');
  }
  gaEvent('booth_share_copy', { placement: placement || 'panel', mode: withSummary ? 'summary' : 'link', result: ok ? 'ok' : 'fail' });
}
/* 패널·모달 어느 버튼을 눌러도 같은 곳으로 — 폰에서 버튼 묶음이 옮겨 다녀도 살아 있습니다 */
document.addEventListener('click', e => {
  const b = e.target && e.target.closest ? e.target.closest('[data-copy-share]') : null;
  if (!b) return;
  e.preventDefault();
  const src = b.getAttribute('data-copy-share') || 'panel';
  copyShareLink(src === 'summary' ? 'panel' : src, src === 'summary');
});

/* =========================================================================
   2026-12-30 18회차 — 견적 카드 이미지 (지금 3D 화면 + 규격·주요 사양·금액 → PNG 한 장)
   -------------------------------------------------------------------------
   · 04 견적 → 공유 영역의 '견적 카드 이미지로 저장'(#ctaCard) → 미리보기 모달(#cardModal).
   · 카드에는 지금 카메라에 보이는 3D 장면(현재 배경·시점 그대로)과 규격·주요 사양·
     예상 금액(estimate() 와 같은 값 · 부가세 포함 기본 정가)이 담깁니다.
   · 저장: <a download> PNG / 공유: navigator.share({files}) 가 되는 기기(폰)에서만
     나타나며 카카오톡·사진 앱으로 바로 보냅니다. 공유가 막히면 저장으로 대체합니다.
   · 금액·약속 문구는 화면의 문구를 그대로 씁니다(새 약속·보증 없음 · 금지어 0).
   ========================================================================= */
const CARD_FONT = '"Pretendard","Noto Sans CJK KR","Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",sans-serif';
const CARD_COLOR = { paper:'#FBF9F5', ink:'#101315', ink2:'#2B3237', body:'#4F585F', muted:'#6E757B',
  accentDark:'#1E7566', cream:'#F3EFE6', hair:'rgba(16,19,21,.14)', warn:'#9A5B12', bad:'#B42318' };
const CARD_LAB_COLOR = { roomy:'#1E7566', ok:'#1E7566', caution:'#9A5B12', narrow:'#9A5B12', tight:'#9A5B12', blocked:'#B42318' };
let cardObjUrl = '', cardFile = null, cardMeta = null, cardLogoImg, cardBusy = false, cardLastFocus = null;

function cardLoadLogo(){
  if (cardLogoImg !== undefined) return Promise.resolve(cardLogoImg);
  return new Promise((resolve) => {
    const im = new Image();
    im.onload = () => { cardLogoImg = im.naturalWidth ? im : null; resolve(cardLogoImg); };
    im.onerror = () => { cardLogoImg = null; resolve(null); };
    im.src = 'assets/logo-horizontal.png';
  });
}
/* 카드 한 장에 들어갈 지금 구성 — 화면(사양 요약·견적)과 같은 함수·같은 값을 씁니다 */
function quoteCardData(){
  const est = estimate();
  const inn = innerDims();
  const trim = currentStyleTrim();
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat), f = pick(FLOOR, state.floor);
  const d = pick(DOORS, state.door);
  const ltP = pick(LEDTEMP, state.ledTemp);
  const winSpec = pick(WINDOWS, state.window);
  const slatPos = state.slatPos === 'left' ? '좌측' : (state.slatPos === 'right' ? '우측' : '후면');
  const chips = [];
  chips.push({ k:'스타일', v: styleTrimName(trim) });
  if (state.tone === 'art'){
    const lowAb = pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT);
    chips.push({ k:'아트보드', v:`상단 ${a.label} · 하단 ${lowAb.label}` + (state.flame ? ' · 방염' : '') });
  } else {
    chips.push({ k:'아트보드', v:`${a.label} · 3면` + (state.flame ? ' · 방염' : '') });
  }
  chips.push({ k:'라인타공', v:`${s.label}${s.code ? ' ' + s.code : ''} · ${slatPos}` + (slatFaces() > 1 ? ` + ${WALL_LABEL[state.slat2] || ''} 1면` : '') });
  let lightTxt;
  if (lowCeilOn()) lightTxt = `원형 직부등 1구 · ${ltP.label}`;
  else {
    const mainLight = state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등 2구');
    lightTxt = `${mainLight} · ${ltP.label}` + (lampModeNow() === 'all' ? '' : (lampModeNow() === 'center' ? ' · 중앙등만 ON' : ` · ${lampMoodWord()} ON`));
  }
  chips.push({ k:'조명', v: lightTxt });
  chips.push({ k:'바닥', v: `${f.label} · 강화마루` + (state.floorvib ? ' · 방진·고출력' : '') });
  chips.push({ k:'문', v: `${d.label} · ${state.hinge === 'right' ? '우경첩' : '좌경첩'} · ${state.model === 'ss' ? '1짝' : '2짝'}` });
  if (state.window !== 'none'){
    const wTxt = state.window === 'casement' ? '여닫이창 600×600' : (winSpec.isDouble ? '이중창 1,200×800' : `${winSpec.label} 시창`);
    chips.push({ k:'시창', v: `${wTxt} · ${WALL_LABEL[state.winPos || 'left'] || '좌측'}` });
  }
  if (projectOn()) chips.push({ k:'천장 프로젝트창', v: `${projectSizeLabel(state.project)} · 개폐형` });
  if (state.window === 'none' && !projectOn()) chips.push({ k:'창호', v:'없음' });
  let labInfo = null;
  if (lab.on && labPicked && lab.inst){
    try {
      const sp = labSpace();
      labInfo = { name: labPreset().name, status: sp.status, label: LAB_STATUS_SHORT[sp.status] || LAB_STATUS_LABEL[sp.status] || '' };
      chips.push({ k:'악기 배치', v: `${labInfo.name} · ${labInfo.label}`, tone: sp.status });
    } catch (e){ labInfo = null; }
  }
  return {
    model: modelName(), dims: `${fmt(state.w)} × ${fmt(state.d)}`, inner: `내경 ${fmt(inn.w)} × ${fmt(inn.d)}mm`,
    trimName: styleTrimName(trim), total: est.total, base: est.base,
    items: est.items.map(i => ({ label: i.label, amount: i.amount })), optSum: est.optSum,
    shipLabel: est.shipLabel, shipAdd: est.ship, consult: consultItems().map(x => x.label),
    chips, lab: labInfo
  };
}
/* 지금 3D 캔버스 한 장 — preserveDrawingBuffer:false 라서 render() 직후 같은 tick 에 복사합니다 */
function captureStageFrame(){
  try {
    if (!renderer || !scene || !camera || !canvas || !canvas.width || !canvas.height) return null;
    renderer.render(scene, camera);
    const out = document.createElement('canvas');
    out.width = canvas.width; out.height = canvas.height;
    const g = out.getContext('2d');
    if (!g) return null;
    g.fillStyle = '#14171A'; g.fillRect(0, 0, out.width, out.height);
    g.drawImage(canvas, 0, 0);
    return out;
  } catch (e){ return null; }
}
function cardRR(g, x, y, w, h, r){
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  g.beginPath();
  g.moveTo(x + rr, y); g.lineTo(x + w - rr, y); g.quadraticCurveTo(x + w, y, x + w, y + rr);
  g.lineTo(x + w, y + h - rr); g.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  g.lineTo(x + rr, y + h); g.quadraticCurveTo(x, y + h, x, y + h - rr);
  g.lineTo(x, y + rr); g.quadraticCurveTo(x, y, x + rr, y); g.closePath();
}
/* 줄바꿈 — 어절(띄우쓰기) 단위, 한 어절이 칸보다 길면 글자 단위로 자릅니다.
   줄바꿈 없는 공백(\u00A0)으로 묶은 낱말은 한 어절로 유지합니다(예: '바닥\u00A0방진'). */
function cardWrapLines(g, text, maxW){
  const words = String(text || '').split(/ +/).filter(Boolean);
  const lines = []; let cur = '';
  for (const w of words){
    const t = cur ? cur + ' ' + w : w;
    if (g.measureText(t).width <= maxW){ cur = t; continue; }
    if (cur){ lines.push(cur); cur = ''; }
    if (g.measureText(w).width <= maxW){ cur = w; continue; }
    let part = '';
    for (const ch of w){
      if (part && g.measureText(part + ch).width > maxW){ lines.push(part); part = ch; }
      else part += ch;
    }
    cur = part;
  }
  if (cur) lines.push(cur);
  return lines.length ? lines : [''];
}
/* 한 줄에 들어가게 글자를 줄이고, 최소 크기에서도 넘치면 말줄임 */
function cardFitText(g, text, maxW, startPx, minPx, weight){
  let px = startPx;
  while (px > minPx){
    g.font = `${weight || 700} ${px}px ${CARD_FONT}`;
    if (g.measureText(text).width <= maxW) return { text, px };
    px -= 1;
  }
  g.font = `${weight || 700} ${minPx}px ${CARD_FONT}`;
  let t = text;
  while (t.length > 1 && g.measureText(t + '…').width > maxW) t = t.slice(0, -1);
  return { text: t + '…', px: minPx };
}
/* 카드 그리기 — 넉넉한 임시 캔버스에 그린 뒤 실제 높이만큼 잘라 돌려줍니다 */
function drawQuoteCard(data, frame, logo, qr){
  const W = 1080, M = 60, CW = W - M * 2;
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = 2800;
  const g = cv.getContext('2d');
  if (!g) return null;
  g.textBaseline = 'top';
  g.fillStyle = CARD_COLOR.paper; g.fillRect(0, 0, W, cv.height);
  const F = (px, wt) => `${wt || 700} ${px}px ${CARD_FONT}`;

  /* ---------- 머리글: 로고 + 카드 이름 ---------- */
  const topY = 50;
  if (logo){ const lh = 68, lw = Math.round(logo.width * lh / logo.height); g.drawImage(logo, M, topY + 2, lw, lh); }
  else { g.font = F(40, 800); g.fillStyle = CARD_COLOR.ink; g.fillText('베오방음', M, topY + 8); }
  g.textAlign = 'right';
  g.font = F(26, 800); g.fillStyle = CARD_COLOR.ink; g.fillText('3D 견적 카드', W - M, topY + 4);
  g.font = F(21, 600); g.fillStyle = CARD_COLOR.muted; g.fillText('beosoundproof.com', W - M, topY + 40);
  g.textAlign = 'left';
  let y = topY + 68 + 26;

  /* ---------- 3D 장면 ---------- */
  const HERO_H = 560;
  g.save();
  cardRR(g, M, y, CW, HERO_H, 18); g.clip();
  if (frame){
    const iw = frame.width, ih = frame.height;
    const sc = Math.max(CW / iw, HERO_H / ih);
    const sw = CW / sc, sh = HERO_H / sc;
    g.drawImage(frame, (iw - sw) / 2, (ih - sh) * 0.5, sw, sh, M, y, CW, HERO_H);
  } else {
    const lg = g.createLinearGradient(0, y, 0, y + HERO_H);
    lg.addColorStop(0, '#2B3235'); lg.addColorStop(1, '#232A2D');
    g.fillStyle = lg; g.fillRect(M, y, CW, HERO_H);
    g.textAlign = 'center'; g.font = F(28, 700); g.fillStyle = 'rgba(255,255,255,.74)';
    g.fillText('3D 장면을 담지 못해 사양·금액만 담았습니다', W / 2, y + HERO_H / 2 - 16);
    g.textAlign = 'left';
  }
  g.restore();
  y += HERO_H + 38;

  /* ---------- 제목: 모델 · 외경 / 내경 · 스타일 ---------- */
  g.font = F(58, 800); g.fillStyle = CARD_COLOR.ink;
  g.fillText(`${data.model}  ${data.dims}`, M, y);
  y += 72;
  g.font = F(27, 600); g.fillStyle = CARD_COLOR.body;
  g.fillText(`${data.inner}  ·  ${data.trimName}`, M, y);
  y += 42 + 38;

  /* ---------- 금액 패널 ---------- */
  const PANEL_H = 212, padIn = 36;
  cardRR(g, M, y, CW, PANEL_H, 16);
  g.fillStyle = CARD_COLOR.cream; g.fill();
  g.strokeStyle = 'rgba(16,19,21,.10)'; g.lineWidth = 1.5; g.stroke();
  const px0 = M + padIn;
  g.font = F(24, 700); g.fillStyle = CARD_COLOR.muted;
  g.fillText('총액 · 부가세 포함', px0, y + 28);
  const numTxt = fmt(data.total);
  g.font = F(84, 800); g.fillStyle = CARD_COLOR.ink;
  g.fillText(numTxt, px0, y + 72);
  const numW = g.measureText(numTxt).width;
  g.font = F(44, 800); g.fillText('원', px0 + numW + 8, y + 72 + 36);
  const rx = W - M - padIn, lx = M + 566;
  const led = [
    ['부스 기본', `${fmt(data.base)}원`],
    [data.items.length ? `옵션 ${data.items.length}개` : '옵션 없음', data.items.length ? `+${fmt(data.optSum)}원` : '—'],
    [`운송 ${data.shipLabel}`, data.shipAdd ? `+${fmt(data.shipAdd)}원` : '무료']
  ];
  led.forEach((r, i) => {
    const ly = y + 36 + i * 52;
    g.font = F(24, 600); g.fillStyle = CARD_COLOR.body;
    const lf = cardFitText(g, r[0], lx + 190 - lx, 24, 18, 600);
    g.font = F(lf.px, 600); g.fillText(lf.text, lx, ly + (24 - lf.px) / 2);
    g.textAlign = 'right';
    g.font = F(26, 800); g.fillStyle = i === 0 ? CARD_COLOR.ink : CARD_COLOR.ink2; g.fillText(r[1], rx, ly - 1);
    g.textAlign = 'left';
  });
  y += PANEL_H + 20;

  /* ---------- 옵션 내역 · 별도 상담 ---------- */
  if (data.items.length){
    g.font = F(24, 600); g.fillStyle = CARD_COLOR.body;
    const lines = cardWrapLines(g, '옵션 · ' + data.items.map(i => `${i.label} +${fmt(i.amount)}원`).join(' · '), CW);
    lines.slice(0, 3).forEach((ln, i) => g.fillText(ln, M, y + i * 34));
    y += Math.min(lines.length, 3) * 34 + 12;
  }
  if (data.consult.length){
    g.font = F(24, 700); g.fillStyle = CARD_COLOR.warn;
    const lines = cardWrapLines(g, '별도 상담 · ' + data.consult.join(' · '), CW);
    lines.slice(0, 2).forEach((ln, i) => g.fillText(ln, M, y + i * 34));
    y += Math.min(lines.length, 2) * 34 + 12;
  }
  y += 12;

  /* ---------- 주요 사양 칩 (2열) ---------- */
  g.font = F(22, 800); g.fillStyle = CARD_COLOR.accentDark;
  g.fillText('주요 사양', M, y);
  y += 38;
  const gapX = 16, gapY = 12, colW = (CW - gapX) / 2, chipH = 92;
  const chipN = data.chips.length;
  data.chips.forEach((c, i) => {
    /* 홀수로 남은 마지막 칩은 두 칸을 다 채워 아래 줄이 비어 보이지 않게 */
    const full = (i === chipN - 1) && (chipN % 2 === 1);
    const cw = full ? CW : colW;
    const cx = M + (i % 2) * (colW + gapX), cy = y + Math.floor(i / 2) * (chipH + gapY);
    cardRR(g, cx, cy, cw, chipH, 10);
    g.fillStyle = '#FFFFFF'; g.fill();
    g.strokeStyle = 'rgba(16,19,21,.10)'; g.lineWidth = 1.5; g.stroke();
    g.font = F(21, 700); g.fillStyle = CARD_COLOR.muted;
    g.fillText(c.k, cx + 20, cy + 13);
    const fit = cardFitText(g, c.v, cw - 40, 29, 21, 700);
    g.font = F(fit.px, 700);
    g.fillStyle = (c.tone && CARD_LAB_COLOR[c.tone]) || CARD_COLOR.ink;
    g.fillText(fit.text, cx + 20, cy + 44 + Math.round((29 - fit.px) / 2));
  });
  y += Math.ceil(chipN / 2) * (chipH + gapY) - gapY + 40;

  /* ---------- 3D 공유 QR 밴드 (2027-01-01 19회차) — 스캔하면 지금 조합 그대로 열림 ---------- */
  if (qr && qr.modules){
    /* 2027-01-01 20회차 — 카드를 360px 로 줄이면 모듈이 1.67px 밑으로 내려가 zxing 이 못 읽던 문제.
       기본 300px 박스에서 모듈 5px 가 안 나오는 버전 9~11(53~61모듈 · 공유 URL 193~321자)은
       박스를 305~345px 로 키워 모듈 5px 를 지킵니다(360px 축소 시 ≈1.67px). 버전 8 이하·12 이상은 기존 그대로. */
    const qn = qr.size, qm = qn + 8, bandPad = 28;
    let qpx = Math.max(2, Math.floor(300 / qm));
    if (qpx < 5 && qm * 5 <= 345) qpx = 5;
    const qside = qpx * qm;
    const qrBox = Math.max(300, qside), bandH = qrBox + bandPad * 2;
    cardRR(g, M, y, CW, bandH, 18);
    g.fillStyle = '#FFFFFF'; g.fill();
    g.strokeStyle = 'rgba(16,19,21,.10)'; g.lineWidth = 1.5; g.stroke();
    const qx = M + bandPad + Math.floor((qrBox - qside) / 2), qy = y + Math.floor((bandH - qside) / 2);
    g.fillStyle = '#FFFFFF'; g.fillRect(qx, qy, qside, qside);
    g.fillStyle = '#101315';
    for (let r = 0; r < qn; r++){
      const row = qr.modules[r];
      for (let c = 0; c < qn; c++) if (row[c]) g.fillRect(qx + (c + 4) * qpx, qy + (r + 4) * qpx, qpx, qpx);
    }
    const tx = M + bandPad + qrBox + 30, tw = W - M - bandPad - tx;
    g.font = F(34, 800);
    const tLines = cardWrapLines(g, '스캔하면 지금 이 구성 그대로', tw);
    g.font = F(23, 600);
    const sLines = cardWrapLines(g, '휴대폰 카메라로 QR을 비추면 규격·마감·옵션이 그대로 담긴 3D 화면이 열립니다.', tw);
    const blockH = 22 + 12 + tLines.length * 44 + 10 + sLines.length * 33 + 18 + 24;
    let ty = y + Math.max(bandPad, Math.floor((bandH - blockH) / 2));
    g.font = F(22, 800); g.fillStyle = CARD_COLOR.accentDark;
    g.fillText('3D 화면 바로 열기', tx, ty);
    ty += 22 + 12;
    g.font = F(34, 800); g.fillStyle = CARD_COLOR.ink;
    tLines.forEach((ln, i) => g.fillText(ln, tx, ty + i * 44));
    ty += tLines.length * 44 + 10;
    g.font = F(23, 600); g.fillStyle = CARD_COLOR.body;
    sLines.forEach((ln, i) => g.fillText(ln, tx, ty + i * 33));
    ty += sLines.length * 33 + 18;
    g.font = F(22, 700); g.fillStyle = CARD_COLOR.muted;
    g.fillText('beosoundproof.com', tx, ty);
    y += bandH + 34;
  }

  /* ---------- 바닥글 ---------- */
  g.strokeStyle = CARD_COLOR.hair; g.lineWidth = 1.5;
  g.beginPath(); g.moveTo(M, y); g.lineTo(W - M, y); g.stroke();
  y += 24;
  g.font = F(22, 600); g.fillStyle = CARD_COLOR.muted;
  const note = '금액은 규격·사양으로 바로 계산한 부가세 포함 기본 정가입니다. 현장 조건(사다리차·바닥\u00A0방진·특수\u00A0치수)만 상담으로 확정합니다.';
  const nLines = cardWrapLines(g, note, CW);
  nLines.forEach((ln, i) => g.fillText(ln, M, y + i * 32));
  y += nLines.length * 32 + 22;
  g.font = F(24, 800); g.fillStyle = CARD_COLOR.ink;
  g.fillText('베오방음 · 3D 견적 시뮬레이터', M, y);
  g.textAlign = 'right'; g.font = F(24, 700); g.fillStyle = CARD_COLOR.body;
  g.fillText('beosoundproof.com', W - M, y);
  g.textAlign = 'left';
  y += 36 + 46;

  const H = Math.ceil(y);
  const out = document.createElement('canvas');
  out.width = W; out.height = H;
  const og = out.getContext('2d');
  og.drawImage(cv, 0, 0, W, H, 0, 0, W, H);
  return out;
}
function cardBlobFromCanvas(cv){
  return new Promise(resolve => {
    try {
      cv.toBlob(b => {
        if (b){ resolve(b); return; }
        try { resolve(dataUrlToBlob(cv.toDataURL('image/png'))); } catch (e){ resolve(null); }
      }, 'image/png');
    } catch (e){ resolve(null); }
  });
}
function dataUrlToBlob(url){
  const parts = String(url).split(',');
  const bin = atob(parts[1] || '');
  const buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return new Blob([buf], { type: 'image/png' });
}
function cardFileName(data){
  return `베오방음-견적카드-${data.model}-${state.w}x${state.d}.png`;
}
async function buildQuoteCard(){
  const data = quoteCardData();
  const frame = captureStageFrame();
  const logo = await cardLoadLogo();
  const qr = quoteCardQr();
  const cv = drawQuoteCard(data, frame, logo, qr);
  if (!cv) throw new Error('card_canvas');
  const blob = await cardBlobFromCanvas(cv);
  if (!blob) throw new Error('card_blob');
  const file = new File([blob], cardFileName(data), { type: 'image/png' });
  cardMeta = { data, frame: frame ? { w: frame.width, h: frame.height } : null,
    qr: qr ? { url: qr.url, has: !!qr.modules, version: qr.version || 0, size: qr.size || 0, mask: (qr.mask === undefined ? null : qr.mask) } : null,
    width: cv.width, height: cv.height, bytes: blob.size, name: file.name };
  return { canvas: cv, blob, file, data };
}
function cardCanShare(){
  try { return !!(cardFile && navigator.canShare && navigator.canShare({ files: [cardFile] })); }
  catch (e){ return false; }
}
/* 화면의 카메라 이동(시점 전환 트윈)이 끝나기를 잠깐 기다립니다 — 움직이는 도중을 담으면
   대각으로 치우친 장면이 찍히기 때문입니다(최대 maxMs · 그 안에 안 끝나면 지금 화면 그대로). */
function cardWaitIdle(maxMs){
  return new Promise(resolve => {
    const t0 = performance.now();
    const tick = () => {
      if (camAnim && performance.now() - t0 < (maxMs || 900)){ setTimeout(tick, 60); return; }
      resolve();
    };
    tick();
  });
}
async function openQuoteCard(){
  if (cardBusy) return;
  cardBusy = true;
  const btn = $('#ctaCard');
  if (btn) btn.classList.add('is-busy');
  hideToast();
  try {
    try { if (document.fonts && document.fonts.ready) await document.fonts.ready; } catch (e){}
    await cardWaitIdle(900);
    const res = await buildQuoteCard();
    if (cardObjUrl){ try { URL.revokeObjectURL(cardObjUrl); } catch (e){} }
    cardObjUrl = URL.createObjectURL(res.blob);
    cardFile = res.file;
    const prev = $('#cardPreview'); if (prev) prev.src = cardObjUrl;
    const canShare = cardCanShare();
    const shareBtn = $('#cardShareBtn'), saveBtn = $('#cardSaveBtn');
    if (shareBtn){ shareBtn.hidden = !canShare; shareBtn.classList.toggle('btn-primary', canShare); shareBtn.classList.toggle('btn-ink2', !canShare); }
    if (saveBtn){ saveBtn.classList.toggle('btn-primary', !canShare); saveBtn.classList.toggle('btn-ink2', canShare); }
    const noteEl = $('#cardNote');
    if (noteEl) noteEl.textContent = canShare
      ? '저장하거나 카카오톡·문자로 그대로 보낼 수 있습니다.'
      : '내려받은 이미지를 카카오톡·문자에 붙여 보내면 됩니다.';
    cardLastFocus = document.activeElement;
    const m = $('#cardModal');
    if (m){ m.classList.add('on'); document.body.style.overflow = 'hidden'; const card = m.querySelector('.modal-card'); if (card) { try { card.focus({ preventScroll: true }); } catch (e){} } }
    gaEvent('booth_card_image', { action: 'open', result: 'ok' });
  } catch (e){
    showToast('견적 카드를 만들지 못했습니다 · 잠시 후 다시 시도해 주세요', 3200, 'warn');
    gaEvent('booth_card_image', { action: 'open', result: 'fail' });
  } finally {
    cardBusy = false;
    if (btn) btn.classList.remove('is-busy');
  }
}
function closeQuoteCard(){
  const m = $('#cardModal');
  if (m) m.classList.remove('on');
  if (!($('#specModal') && $('#specModal').classList.contains('on'))) document.body.style.overflow = '';
  if (cardLastFocus && cardLastFocus.focus){ try { cardLastFocus.focus({ preventScroll: true }); } catch (e){} }
}
function saveQuoteCard(){
  if (!cardObjUrl || !cardFile) return;
  const a = document.createElement('a');
  a.href = cardObjUrl; a.download = cardFile.name; a.rel = 'noopener';
  document.body.appendChild(a); a.click(); a.remove();
  gaEvent('booth_card_image', { action: 'save', result: 'ok' });
  showToast('견적 카드 이미지로 저장했습니다', 2400);
}
async function shareQuoteCard(){
  if (!cardFile) return;
  try {
    await navigator.share({ files: [cardFile], title: '베오방음 3D 견적 카드', text: '베오방음 3D 견적 카드입니다.' });
    gaEvent('booth_card_image', { action: 'share', result: 'ok' });
  } catch (e){
    if (e && e.name === 'AbortError') return;   /* 사용자가 공유 시트를 닫음 */
    gaEvent('booth_card_image', { action: 'share', result: 'fail' });
    saveQuoteCard();
  }
}

/* =========================================================================
   2027-01-01 19회차 — 견적 카드 QR 코드 (외부 라이브러리·CDN 없이 이 파일 안에서 생성)
   -------------------------------------------------------------------------
   · 견적 카드 이미지 아래에 지금 조합의 공유 링크(shareUrl() · ?s= 코드 · h= 포함)를 담은
     QR 코드를 넣습니다. 카톡·인쇄물로 받은 카드를 휴대폰 카메라로 비추면 그 3D 화면이 그대로 열립니다.
   · 바이트 모드 · 오류정정 L · 버전 1~15 자동 선택 · 8개 마스크 중 벌점 최소 선택.
     (URL 이 길어 담을 수 없으면 밴드를 넣지 않고 기존 카드 그대로 만듭니다.)
   · 밴드 문구는 안내만 담습니다 — 새 약속·보증 없음 · 금지어 0.
   ========================================================================= */
/* 버전별 [오류정정 바이트 수, [[블록 수, 블록당 데이터 바이트], ...]] (L) */
const QR_L = {
  1:[7,[[1,19]]], 2:[10,[[1,34]]], 3:[15,[[1,55]]], 4:[20,[[1,80]]], 5:[26,[[1,108]]],
  6:[18,[[2,68]]], 7:[20,[[2,78]]], 8:[24,[[2,97]]], 9:[30,[[2,116]]],
  10:[18,[[2,68],[2,69]]], 11:[20,[[4,81]]], 12:[24,[[2,92],[2,93]]], 13:[26,[[4,107]]],
  14:[30,[[3,115],[1,116]]], 15:[22,[[5,87],[1,88]]]
};
/* 버전별 얼라인먼트 패턴 중심 좌표 */
const QR_ALIGN = { 1:[], 2:[6,18], 3:[6,22], 4:[6,26], 5:[6,30], 6:[6,34], 7:[6,22,38], 8:[6,24,42],
  9:[6,26,46], 10:[6,28,50], 11:[6,30,54], 12:[6,32,58], 13:[6,34,62], 14:[6,26,46,66], 15:[6,26,48,70] };
const QR_MAX_LEN = 520;   /* 15버전 L 데이터 용량 523바이트 — 넘으면 QR 생략 */
const QR_GF = (() => {
  const exp = new Uint8Array(512), log = new Uint8Array(256);
  let x = 1;
  for (let i = 0; i < 255; i++){ exp[i] = x; log[x] = i; x <<= 1; if (x & 0x100) x ^= 0x11D; }
  for (let i = 255; i < 512; i++) exp[i] = exp[i - 255];
  return { exp, log };
})();
function qrMul(a, b){ return (a && b) ? QR_GF.exp[QR_GF.log[a] + QR_GF.log[b]] : 0; }
function qrBytes(text){
  const s = String(text);
  if (typeof TextEncoder !== 'undefined'){ try { return Array.from(new TextEncoder().encode(s)); } catch (e){} }
  const out = [];
  for (let i = 0; i < s.length; i++){
    const c = s.charCodeAt(i);
    if (c < 0x80) out.push(c);
    else if (c < 0x800){ out.push(0xC0 | (c >> 6), 0x80 | (c & 63)); }
    else { out.push(0xE0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63)); }
  }
  return out;
}
/* 리드솔로몬 나머지(오류정정 바이트) — 다항식은 높은 차수부터 */
function qrRsRem(data, ecLen){
  let gen = [1];
  for (let i = 0; i < ecLen; i++){
    const f = QR_GF.exp[i], ng = new Array(gen.length + 1).fill(0);
    for (let j = 0; j < gen.length; j++){ ng[j] ^= qrMul(gen[j], f); ng[j + 1] ^= gen[j]; }
    gen = ng;
  }
  gen.reverse();                                /* 높은 차수(1)부터 나오게 정리 */
  const res = new Uint8Array(data.length + ecLen);
  res.set(data);
  for (let i = 0; i < data.length; i++){
    const c = res[i];
    if (!c) continue;
    for (let j = 0; j < gen.length; j++) res[i + j] ^= qrMul(gen[j], c);
  }
  return Array.from(res.subarray(data.length));
}
/* 코드워드: 모드·길이·데이터·종료·패딩 → 블록 분할 → 오류정정 → 인터리브 */
function qrCodewords(bytes, ver){
  const ecLen = QR_L[ver][0], groups = QR_L[ver][1];
  const totalData = groups.reduce((a, g) => a + g[0] * g[1], 0);
  const capBits = totalData * 8;
  const bits = [];
  const push = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push((v >>> i) & 1); };
  push(4, 4);                                   /* 바이트 모드 */
  push(bytes.length, ver <= 9 ? 8 : 16);
  for (const b of bytes) push(b, 8);
  for (let i = 0; i < 4 && bits.length < capBits; i++) bits.push(0);
  while (bits.length % 8) bits.push(0);
  const data = [];
  for (let i = 0; i < bits.length; i += 8){ let v = 0; for (let j = 0; j < 8; j++) v = (v << 1) | bits[i + j]; data.push(v); }
  for (let k = 0; data.length < totalData; k++) data.push(k % 2 ? 0x11 : 0xEC);
  const blocks = []; let p = 0;
  for (const g of groups) for (let i = 0; i < g[0]; i++){
    const d = data.slice(p, p + g[1]); p += g[1];
    blocks.push({ d, e: qrRsRem(d, ecLen) });
  }
  const out = [];
  const maxD = Math.max.apply(null, blocks.map(b => b.d.length));
  for (let i = 0; i < maxD; i++) for (const b of blocks) if (i < b.d.length) out.push(b.d[i]);
  for (let i = 0; i < ecLen; i++) for (const b of blocks) out.push(b.e[i]);
  return out;
}
/* 마스크 벌점(규칙 1~4) — 작을수록 읽기 좋은 배치 */
function qrPenalty(g, n){
  let p = 0;
  const P1 = [1,0,1,1,1,0,1,0,0,0,0], P2 = [0,0,0,0,1,0,1,1,1,0,1];
  const line = (get) => {
    let s = 0, run = 1;
    for (let i = 1; i < n; i++){
      if (get(i) === get(i - 1)) run++;
      else { if (run >= 5) s += 3 + (run - 5); run = 1; }
    }
    if (run >= 5) s += 3 + (run - 5);
    for (let i = 0; i <= n - 11; i++){
      let a = true, b = true;
      for (let j = 0; j < 11; j++){ const v = get(i + j); if (v !== P1[j]) a = false; if (v !== P2[j]) b = false; }
      if (a) s += 40;
      if (b) s += 40;
    }
    return s;
  };
  for (let r = 0; r < n; r++) p += line(i => g[r][i]);
  for (let c = 0; c < n; c++) p += line(i => g[i][c]);
  let dark = 0;
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++){
    if (r < n - 1 && c < n - 1){
      const v = g[r][c];
      if (v === g[r][c + 1] && v === g[r + 1][c] && v === g[r + 1][c + 1]) p += 3;
    }
    dark += g[r][c];
  }
  p += Math.floor(Math.abs(dark * 100 / (n * n) - 50) / 5) * 10;
  return p;
}
/* 글자 → QR 모듈 행렬 { version, size, mask, modules } — 담을 수 없으면 null */
function qrEncode(text){
  const str = String(text || '');
  if (!str || str.length > QR_MAX_LEN) return null;
  const bytes = qrBytes(str);
  let ver = 0;
  for (let v = 1; v <= 15; v++){
    const totalData = QR_L[v][1].reduce((a, g) => a + g[0] * g[1], 0);
    if (4 + (v <= 9 ? 8 : 16) + bytes.length * 8 <= totalData * 8){ ver = v; break; }
  }
  if (!ver) return null;
  let cw;
  try { cw = qrCodewords(bytes, ver); } catch (e){ return null; }
  const size = 17 + ver * 4;
  const m = Array.from({ length: size }, () => new Uint8Array(size));
  const fn = Array.from({ length: size }, () => new Uint8Array(size));   /* 1 = 기능 패턴(마스크 제외) */
  const set = (r, c, v, f) => {
    if (r < 0 || c < 0 || r >= size || c >= size) return;
    m[r][c] = v ? 1 : 0;
    if (f) fn[r][c] = 1;
  };
  /* 파인더 패턴 + 흰 구분선 */
  const finder = (r0, c0) => {
    for (let r = -1; r <= 7; r++) for (let c = -1; c <= 7; c++){
      const rr = r0 + r, cc = c0 + c;
      if (rr < 0 || cc < 0 || rr >= size || cc >= size) continue;
      const on = r >= 0 && r <= 6 && c >= 0 && c <= 6 &&
        (r === 0 || r === 6 || c === 0 || c === 6 || (r >= 2 && r <= 4 && c >= 2 && c <= 4));
      set(rr, cc, on, true);
    }
  };
  finder(0, 0); finder(0, size - 7); finder(size - 7, 0);
  /* 타이밍 패턴 */
  for (let i = 8; i < size - 8; i++){
    if (!fn[6][i]) set(6, i, i % 2 === 0, true);
    if (!fn[i][6]) set(i, 6, i % 2 === 0, true);
  }
  /* 얼라인먼트 패턴 */
  const ac = QR_ALIGN[ver], af = ac[0], al = ac[ac.length - 1];
  for (const r of ac) for (const c of ac){
    if ((r === af && c === af) || (r === af && c === al) || (r === al && c === af)) continue;
    for (let dr = -2; dr <= 2; dr++) for (let dc = -2; dc <= 2; dc++){
      set(r + dr, c + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1, true);
    }
  }
  /* 검은 기준 모듈 + 형식 정보 자리 예약 */
  set(4 * ver + 9, 8, 1, true);
  for (let c = 0; c <= 8; c++) if (c !== 6 && !fn[8][c]){ fn[8][c] = 1; }
  for (let r = 0; r <= 8; r++) if (r !== 6 && !fn[r][8]){ fn[r][8] = 1; }
  for (let c = size - 8; c < size; c++){ fn[8][c] = 1; }
  for (let r = size - 7; r < size; r++){ fn[r][8] = 1; }
  /* 버전 정보(7버전 이상) — 18비트 BCH */
  if (ver >= 7){
    let d = ver << 12;
    for (let i = 17; i >= 12; i--) if ((d >>> i) & 1) d ^= (0x1F25 << (i - 12));
    const vb = (ver << 12) | d;
    for (let i = 0; i < 18; i++){
      const bit = (vb >>> i) & 1, r = Math.floor(i / 3), c = i % 3;
      set(r, size - 11 + c, bit, true);
      set(size - 11 + c, r, bit, true);
    }
  }
  /* 데이터 배치 — 오른쪽 아래에서 위·아래 지그재그, 세로 타이밍 줄(6열) 건너뜀 */
  const bits = [];
  for (const b of cw) for (let i = 7; i >= 0; i--) bits.push((b >>> i) & 1);
  let bi = 0, up = true;
  for (let col = size - 1; col > 0; col -= 2){
    if (col === 6) col--;
    for (let i = 0; i < size; i++){
      const r = up ? size - 1 - i : i;
      for (let j = 0; j < 2; j++){
        const c = col - j;
        if (fn[r][c]) continue;
        m[r][c] = bi < bits.length ? bits[bi++] : 0;
      }
    }
    up = !up;
  }
  /* 8개 마스크 — 벌점 최소 선택 (L = 01) */
  const maskFn = [
    (r, c) => (r + c) % 2 === 0, (r, c) => r % 2 === 0, (r, c) => c % 3 === 0, (r, c) => (r + c) % 3 === 0,
    (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0, (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
    (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0, (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2 === 0
  ];
  let best = null;
  for (let k = 0; k < 8; k++){
    const g = m.map(row => Uint8Array.from(row));
    for (let r = 0; r < size; r++) for (let c = 0; c < size; c++) if (!fn[r][c] && maskFn[k](r, c)) g[r][c] ^= 1;
    const d5 = (1 << 3) | k;                    /* 오류정정 L = 01 */
    let df = d5 << 10;
    for (let i = 14; i >= 10; i--) if ((df >>> i) & 1) df ^= (0x537 << (i - 10));
    const fb = ((d5 << 10) | df) ^ 0x5412;
    for (let i = 0; i < 15; i++){
      const bit = (fb >>> i) & 1;
      if (i < 6) g[i][8] = bit; else if (i < 8) g[i + 1][8] = bit; else g[size - 15 + i][8] = bit;
      if (i < 8) g[8][size - i - 1] = bit; else g[8][i === 8 ? 7 : 14 - i] = bit;
    }
    const sc = qrPenalty(g, size);
    if (!best || sc < best.sc) best = { sc, k, g };
  }
  return { version: ver, size, mask: best.k, modules: best.g };
}
/* 카드에 담을 QR — 지금 조합의 공유 링크(shareUrl()) 그대로 */
function quoteCardQr(){
  try {
    const url = shareUrl();
    const q = qrEncode(url);
    return q ? { url, version: q.version, size: q.size, mask: q.mask, modules: q.modules } : { url, version: 0, size: 0, modules: null };
  } catch (e){ return null; }
}

/* ============================ [3] UI ============================ */
const panel = $('#panelBody');

/* 문(정면) 기준 배치도 — 지금 고른 벽을 진하게, 같이 놓는 다른 요소는 연하게 */
function miniPlan(kind){
  const slat = state.slatPos || 'back';
  const win = state.winPos || 'left';
  const hasWin = state.window !== 'none';
  const mine = kind === 'slat' ? slat : win;
  const other = kind === 'slat' ? win : slat;
  const mineCol = kind === 'slat' ? '#9A7448' : '#2E9C86';
  const otherCol = kind === 'slat' ? '#2E9C86' : '#9A7448';
  const line = (wall) => {
    if (wall === 'back')  return 'x1="8" y1="8" x2="52" y2="8"';
    if (wall === 'left')  return 'x1="8" y1="8" x2="8" y2="64"';
    if (wall === 'right') return 'x1="52" y1="8" x2="52" y2="64"';
    return 'x1="8" y1="64" x2="52" y2="64"';
  };
  /* 시창을 아직 안 골랐으면 타공판 배치도에 시창 줄을 그리지 않습니다 */
  const otherLine = (kind === 'slat' && !hasWin) ? ''
    : `<line ${line(other)} stroke="${otherCol}" stroke-width="3" stroke-linecap="round" opacity=".34"/>`;
  return `<svg class="plan" viewBox="0 0 60 78" aria-hidden="true">
    <rect x="8" y="8" width="44" height="56" rx="3" fill="#FBF8F2" stroke="#DDD7C9" stroke-width="1.5"/>
    <line x1="8" y1="64" x2="23" y2="64" stroke="#DDD7C9" stroke-width="1.5"/>
    <line x1="37" y1="64" x2="52" y2="64" stroke="#DDD7C9" stroke-width="1.5"/>
    ${otherLine}
    <line ${line(mine)} stroke="${mineCol}" stroke-width="5.5" stroke-linecap="round"/>
    <text x="30" y="73" text-anchor="middle" font-size="12" fill="#8A867E">문</text>
  </svg>`;
}
function posBlock(kind){
  const isSlat = kind === 'slat';
  const group = isSlat ? 'slatPos' : 'winPos';
  const block = `<div class="pos-block">
    <span class="planwrap" data-plan="${kind}">${miniPlan(kind)}</span>
    <div class="pos-body">
      <div class="pos-h"><b>${isSlat ? '라인타공 위치' : '시창 위치'}</b><small>문 기준 · 좌/후/우</small></div>
      <div class="seg three">
        ${WALLS3.map(w => `<button type="button" data-group="${group}" data-value="${w.v}" aria-pressed="false">${w.label}</button>`).join('')}
      </div>
      <p class="pos-note" data-posnote="${kind}"></p>
    </div>
  </div>`;
  if (isSlat) return block;
  /* 시창 위치는 '없음'을 고르면 통째로 접힙니다 — 시창이 없는데 어느 벽에 놓을지
     고르는 줄이 남아 있으면 화면만 복잡해집니다.
     display:none 대신 높이를 재서 접어야 위아래 요소가 덜컥거리지 않습니다. */
  return `<div class="pos-fold" data-fold="win"><div class="pos-fold-in">${block}</div></div>`;
}

function buildPanel(){
  const optRow = (k, title, sub, badgeKey) => `
      <div class="opt-row">
        <div class="otx"><b>${title}</b><small data-opt-sub="${k}">${sub}</small></div>
        <span class="opt-badge" data-opt-price="${badgeKey || k}"></span>
        <button type="button" class="switch" data-opt-toggle="${k}" role="switch" aria-checked="false" aria-label="${title}"><i aria-hidden="true"></i></button>
      </div>`;

  panel.innerHTML = `
    <!-- 2026-12-26 4기둥 대기업형 UI — 01 사이즈 · 02 스타일 · 03 옵션 · 04 견적.
         한 화면에는 지금 고른 1기둥만 크게 보이고, 세부 조절은 각 기둥의 '세부 커스텀 더 보기 (선택)' 안에 그대로 있습니다. -->
    <div class="pillars" role="tablist" aria-label="견적 단계 — 01 사이즈 · 02 스타일 · 03 옵션 · 04 견적">
      ${PILLAR_TABS.map(p => `<button type="button" class="pillar" id="pillarTab${p.n}" role="tab" aria-selected="${p.n === 1 ? 'true' : 'false'}" aria-controls="pillar${p.n}" data-pillar="${p.n}" tabindex="${p.n === 1 ? '0' : '-1'}"><em>${p.no}</em><b>${p.label}</b></button>`).join('')}
    </div>
    <div class="pillar-steps">

    <!-- ===== 01 사이즈 ===== -->
    <section class="step" id="pillar1" data-step="1" role="tabpanel" aria-labelledby="pillarTab1">
    <section class="sec trim-sec" data-seckey="trim">
      <div class="sec-h"><span class="n">01</span><h2>등급 · 사이즈 선택</h2><span class="tag">외경 기준·3단</span></div>
      <div class="consult-note" data-consult-reminder="1" hidden></div>
      <div class="trims">
        ${MODELS.map(m => `<button type="button" class="trim" data-grade="${m.id}" aria-pressed="false">
          <span class="trim-top"><b>${m.name}</b><i class="pill">${m.tag}</i></span>
          <span class="trim-size">${fmt(m.w)} × ${fmt(m.d)}</span>
          <span class="trim-price" data-grade-price>—</span>
          <span class="trim-note" data-grade-note></span>
          <span class="trim-use">${m.use}</span>
        </button>`).join('')}
      </div>
      <p class="model-use" id="modelUse" aria-live="polite"></p>

      <div class="sliders">
        <div class="sl-row">
          <span class="lb">가로(외경)</span>
          <button type="button" class="stp" data-dim-step="w" data-step-dir="-1" aria-controls="slW" aria-label="외경 가로 10cm 줄이기">−</button>
          <input type="range" id="slW" min="1500" max="${MAX_DIM}" step="${DIM_FINE}" value="${state.w}" aria-label="외경 가로 치수(mm)">
          <button type="button" class="stp" data-dim-step="w" data-step-dir="1" aria-controls="slW" aria-label="외경 가로 10cm 늘리기">+</button>
          <span class="vl"><input type="number" class="vl-in" id="inW" inputmode="numeric" min="1000" max="${MAX_DIM}" step="${DIM_FINE}" value="${state.w}" aria-label="외경 가로 직접 입력(mm)"><span>mm</span></span>
        </div>
        <div class="sl-row">
          <span class="lb">세로(외경)</span>
          <button type="button" class="stp" data-dim-step="d" data-step-dir="-1" aria-controls="slD" aria-label="외경 세로 10cm 줄이기">−</button>
          <input type="range" id="slD" min="1800" max="${MAX_DIM}" step="${DIM_FINE}" value="${state.d}" aria-label="외경 세로 치수(mm)">
          <button type="button" class="stp" data-dim-step="d" data-step-dir="1" aria-controls="slD" aria-label="외경 세로 10cm 늘리기">+</button>
          <span class="vl"><input type="number" class="vl-in" id="inD" inputmode="numeric" min="1000" max="${MAX_DIM}" step="${DIM_FINE}" value="${state.d}" aria-label="외경 세로 직접 입력(mm)"><span>mm</span></span>
        </div>
      </div>
      <p class="sl-hint">입력·슬라이더 <b>5cm(50mm)</b> 단위 · <b>−/+</b> 10cm씩 · 최대 <b>4,000 × 4,000mm</b></p>
      <p class="split-alert" id="splitAlert" hidden></p>
      <p class="note lab-inner-note" id="innerNote"></p>
      <div class="inner-fit-bar" id="innerFitBar" hidden></div>
      <p class="note" id="sizeNote"></p>
      <p class="note" id="splitNote"></p>
    </section>
      <div class="step-nav"><button type="button" class="step-next" data-pillar-go="2">다음 · 스타일 <span aria-hidden="true">→</span></button></div>
    </section>

    <!-- ===== 02 스타일 ===== -->
    <section class="step" id="pillar2" data-step="2" role="tabpanel" aria-labelledby="pillarTab2" hidden>
      <div class="pillar-h"><span class="n">02</span><h2>스타일</h2><span class="tag">벽체 마감 3트림</span></div>
      <div class="consult-note" data-consult-reminder="2" hidden></div>
      <div class="style-trims" role="group" aria-label="벽체 마감 트림 3종 — 누르면 바로 적용">
        ${STYLE_TRIMS.map(t => `<button type="button" class="strim" data-strim="${t.id}" aria-pressed="false">
          <span class="strim-sw" aria-hidden="true" data-kind="${t.id}"><i></i></span>
          <span class="strim-tx">
            <span class="strim-hd"><em class="strim-no">${t.no}</em><b>${styleTrimName(t)}</b></span>
            <em class="strim-cost" data-strim-cost="${t.id}">${styleTrimCostText(t.id)}</em>
            <small>${styleTrimDesc(t)}</small>
          </span>
          <span class="strim-check" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span>
        </button>`).join('')}
      </div>
      <!-- 02 투톤·03 시그니처 색 조합을 '세부 커스텀 더 보기' 밖으로 올려서
           트림을 고르자마자 상단·하단(앵커) 색을 바로 보고 누를 수 있게 합니다.
           위 색을 누르면 어울리는 아래 색으로 같은 클릭에 맞춰지고, 아래 색은 따로 골라 섞을 수도 있습니다. -->
      <div class="tone-pair" id="tonePair" hidden>
        <div class="tp-h"><b id="tonePairTitle">투톤 색 조합</b><small id="tonePairSub">상단 6색 · 하단 6색</small></div>
        <div class="tp-row">
          <div class="rl"><b id="toneTopTitle">상단 아트보드 색</b><small id="toneTopSub">위 1,000mm</small></div>
          <div class="sw-circles five six" id="toneTopRow">
            ${ARTBOARD_UI.map(a => `<button type="button" class="csw" data-group="artboard" data-value="${a.v}" aria-pressed="false" title="상단 ${a.label}">
              <span class="cc" style="--c:${a.hex}"></span><span class="cl">${a.label}</span>
            </button>`).join('')}
          </div>
        </div>
        <div class="tp-row" id="toneLowWrap" hidden>
          <div class="rl"><b id="toneLowTitle">하단 아트보드 색</b><small id="toneLowSub">1,000mm 아래를 채우는 아랫장</small></div>
          <div class="sw-circles five six" id="toneLowRow">
            ${ARTBOARD_UI.map(a => `<button type="button" class="csw" data-group="toneLow" data-value="${a.v}" aria-pressed="false" title="하단 ${a.label}">
              <span class="cc" style="--c:${a.hex}"></span><span class="cl">${a.label}</span>
            </button>`).join('')}
          </div>
        </div>
        <div class="tp-row" id="toneSlatWrap" hidden>
          <div class="rl"><b id="toneSlatTitle">하단 세로결 라인타공</b><small id="toneSlatSub">800mm 아래 · 시공 5색</small></div>
          <div class="sw-circles five" id="toneSlatRow">
            ${TONE_SLAT.map(v => SLAT.find(x => x.v === v) || SLAT[0]).map(s => `<button type="button" class="csw wood" data-group="slat" data-value="${s.v}" aria-pressed="false" title="하단 ${s.label} ${s.code || ''}" data-code="${s.code || ''}">
              <span class="cc" style="--c:${s.hex}"></span><span class="cl"><em class="cn">${s.code || ''}</em>${s.label}</span>
            </button>`).join('')}
          </div>
        </div>
        <p class="note" id="tonePairNote"></p>
      </div>
      <details class="sub-custom" id="styleMore">
        <summary>
          <span class="sc-tx"><b>세부 커스텀 더 보기</b><em>(선택)</em><small>색 무드 · 아트보드 6색 · 하단 색 · 라인타공 · 마루</small></span>
          <span class="sc-arw" aria-hidden="true"></span>
        </summary>
        <div class="sc-body">

    <section class="sec" style="background:transparent" data-seckey="preset">
      <div class="sec-h"><span class="n">05</span><h2>색 무드</h2><span class="tag">4가지</span></div>
      <div class="presets">
        ${PRESETS.map(p => `<button type="button" class="preset" data-preset="${p.id}" aria-pressed="false">
          <span class="sw" aria-hidden="true">${p.sw.map(c => `<i style="background:${c}"></i>`).join('')}</span>
          <span class="ps-tx"><b>${p.label}</b><em class="ps-sel" aria-hidden="true">선택됨</em></span>
          <span class="ps-check" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span>
        </button>`).join('')}
      </div>
      <p class="mood-state" id="moodState" aria-live="polite"></p>
    </section>

    <section class="sec" data-seckey="artboard">
      <div class="sec-h"><span class="n">06</span><h2>아트보드 색상</h2><span class="tag" id="artTag">3면 · 6색</span></div>
      <div class="sw-circles five six" id="artRow">
        ${ARTBOARD_UI.map(a => `<button type="button" class="csw" data-group="artboard" data-value="${a.v}" aria-pressed="false" title="${a.label}">
          <span class="cc" style="--c:${a.hex}"></span><span class="cl">${a.label}</span>
        </button>`).join('')}
      </div>
      <p class="note" id="artNote">실제 멜란지 흡음 펠트 6색입니다. 연베이지가 기본이고, 이 색을 고르면 부스 전체 몰딩(화이트·메이플·블랙)이 함께 맞춰집니다.</p>

    </section>

    <section class="sec" data-seckey="slat">
      <div class="sec-h"><span class="n">07</span><h2 id="slatSecTitle">라인타공 포인트</h2><span class="tag" id="slatTag">1면 · 8종</span></div>
      <div class="sw-circles" id="slatRow">
        ${SLAT.map(s => `<button type="button" class="csw wood" data-group="slat" data-value="${s.v}" aria-pressed="false" title="${s.label}" data-code="${s.code || ''}">
          <span class="cc" style="--c:${s.hex}"></span><span class="cl"><em class="cn">${s.code || ''}</em>${s.label}</span>
        </button>`).join('')}
      </div>
      <div id="slatPosWrap">${posBlock('slat')}</div>
      <p class="note" id="slatNote">RG-LT3203 라인타공 8종. 선 사이로는 검정 흉음 펠트가 보입니다. 라인타공을 고르면 부스 전체 상하부·기둥 몰딩도 그 색에 맞춘 화이트·메이플·블랙으로 함께 바뀝니다.</p>
      <div class="tone-hint" id="toneHint" role="status" hidden>
        <span class="th-ico" aria-hidden="true">💡</span>
        <span class="th-tx">대비가 강한 조합이에요</span>
        <button type="button" class="th-go" id="toneHintGo">추천 조합으로 보기</button>
        <button type="button" class="th-x" id="toneHintX" aria-label="안내 닫기">×</button>
      </div>
    </section>

    <section class="sec" data-seckey="floor">
      <div class="sec-h"><span class="n">09</span><h2>바닥 마루</h2><span class="tag">강화마루</span></div>
      <div class="sw-grid">
        ${FLOOR.map(f => `<button type="button" class="sw tight" data-group="floor" data-value="${f.v}" aria-pressed="false">
          <span class="dot" style="background:${f.hex}"></span>
          <span class="tx">${f.label}</span>
        </button>`).join('')}
      </div>
    </section>
        </div>
      </details>
      <div class="step-nav"><button type="button" class="step-next" data-pillar-go="3">다음 · 옵션 <span aria-hidden="true">→</span></button></div>
    </section>

    <!-- ===== 03 옵션 ===== -->
    <section class="step" id="pillar3" data-step="3" role="tabpanel" aria-labelledby="pillarTab3" hidden>
      <div class="pillar-h"><span class="n">03</span><h2>옵션</h2><span class="tag">핵심만 먼저</span></div>
      <div class="consult-note" data-consult-reminder="3" hidden></div>

      <div class="core-opts">
        <div class="core-grp">
          <div class="core-h"><b>조명 장면</b><small id="lampHeadSub">전체 ON / 중앙등만 / COB 무드만</small></div>
          <div class="seg three" id="lampSeg" role="group" aria-label="조명 2구 스위치 연출">
            ${LAMP_MODES.map(l => `<button type="button" data-group="lampMode" data-value="${l.v}" aria-pressed="false">${l.label}</button>`).join('')}
          </div>
          <p class="note" id="lampNote"></p>
        </div>
        <div class="core-grp">
          <div class="core-h"><b>벽면 창호</b><small>한 면에 하나 · 위치는 아래에서</small></div>
          <div class="opt-grid">
            ${WINDOWS.map(w => `<button type="button" class="opt-chip" data-group="window" data-value="${w.v}" aria-pressed="false">
              <b>${w.isDouble ? '이중창 1200' : (w.v === 'none' ? '없음' : w.label)}</b><i data-win-price="${w.v}"></i>
            </button>`).join('')}
          </div>
          <p class="note win-note" id="winNote" hidden></p>
          ${posBlock('win')}
        </div>
        <div class="core-grp">
          <div class="core-h"><b>천장 프로젝트창</b><small>천장 에어컨 바람을 부스 안으로 · 하나 선택</small></div>
          <div class="opt-grid">
            ${PROJECTS.map(p => `<button type="button" class="opt-chip" data-group="project" data-value="${p.v}" aria-pressed="false"><b>${p.label}</b><i data-proj-price="${p.v}"></i></button>`).join('')}
          </div>
        </div>
      </div>

      <details class="sub-custom" id="optMore">
        <summary>
          <span class="sc-tx"><b>세부 커스텀 더 보기</b><em>(선택)</em><small>방염 · 라인타공 추가 · 바닥 방진 · 문 방향 · 악기 배치</small></span>
          <span class="sc-arw" aria-hidden="true"></span>
        </summary>
        <div class="sc-body">

    <section class="sec" data-seckey="option">
      <div class="sec-h"><span class="n">02</span><h2>추가 옵션</h2><span class="tag">누르면 바로 반영</span></div>

      <div class="opt-list">
        ${optRow('flame', '방염 아트보드', '3면 아트보드를 방염 사양으로', 'flame')}
        ${optRow('slat2', '라인타공 추가 1면', '기본 1면에 한 면 더 · 몰딩 색 자동', 'slat')}
        ${optRow('railu', '레일등 ㄷ자', '문 쪽 제외 3면 · 벽 안쪽 400 이격', 'railu')}
        ${optRow('floorvib', '바닥 방진·고출력', '저음·진동까지 잡는 바닥 · 더블 전용', 'floorvib')}
      </div>

      <div class="opt-grp" style="margin-top:12px">
        <div class="opt-h"><b>문 위치</b><small>문이 있는 쪽이 정면입니다</small></div>
        <div class="seg">
          ${DOORS.map(d => `<button type="button" data-group="door" data-value="${d.v}" aria-pressed="false">${d.label}</button>`).join('')}
        </div>
        <div class="opt-h" style="margin-top:12px"><b>문 경첩</b><small>바깥에서 볼 때 경첩이 붙는 쪽</small></div>
        <div class="seg two">
          ${HINGES.map(h => `<button type="button" data-group="hinge" data-value="${h.v}" aria-pressed="false">${h.label}</button>`).join('')}
        </div>
      </div>
    </section>

    ${labSectionHTML()}

    <section class="sec" data-seckey="light">
      <div class="sec-h"><span class="n">08</span><h2>조명</h2><span class="tag" id="lightSecTag">기본 포함 · 2구 스위치</span></div>
      <div class="seg">
        ${LIGHT.map(l => `<button type="button" data-group="light" data-value="${l.v}" aria-pressed="false">${l.label}</button>`).join('')}
        <!-- 저층 공간(≤1,850) 전용 표시 — syncUI 가 lowC 일 때만 이 칩을 보이고 위 3칩은 숨긴다 -->
        <button type="button" class="light-slim" data-group="light" data-value="slim1" aria-pressed="false" hidden>원형 직부등 1구</button>
      </div>
      <div class="row" style="display:block;padding:10px 0 2px">
        <div class="rl" style="margin-bottom:7px"><b>조명 무드</b><small id="cenLedNote">천장 중앙 원형등</small></div>
        <!-- 2026-12-30 @mengto식 글라스 조명 무드 전환 — 4000K(아늑한 밤) / 6500K(환한 낮).
             누르면 지금까지처럼 swapLightOnly() 로 발광색만 0.32s 페이드(기하 재빌드 0 · GPU 부담 0). -->
        <div class="mood-glass" id="ledMoodSeg" role="group" aria-label="조명 무드 전환 · 4000K 밤 · 6500K 낮">
          ${LEDTEMP.map(t => `<button type="button" class="mg-btn" data-group="ledTemp" data-value="${t.v}" aria-pressed="false" aria-label="${t.label} — ${t.v === '4000' ? '아늑한 밤 무드' : '환한 낮 무드'}">
            <span class="mg-orb" aria-hidden="true" style="--c:${t.hex}"></span>
            <span class="mg-tx"><b>${t.v}K</b><em>${t.v === '4000' ? '아늑한 밤' : '환한 낮'}</em></span>
            <span class="mg-check" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span>
          </button>`).join('')}
        </div>
      </div>
      <p class="note" id="lightNote">COB 매립등 2구를 시공합니다. 조명 무드 주백색 4000K · 아늑한 밤 · 원하시면 레일등으로 바꾸실 수 있습니다.</p>
    </section>
        </div>
      </details>
      <div class="step-nav"><button type="button" class="step-next" data-pillar-go="4">다음 · 견적 <span aria-hidden="true">→</span></button></div>
    </section>

    <!-- ===== 04 견적 ===== -->
    <section class="step" id="pillar4" data-step="4" role="tabpanel" aria-labelledby="pillarTab4" hidden>
      <div class="pillar-h"><span class="n">04</span><h2>견적</h2><span class="tag">확인하고 상담 신청</span></div>
      <p class="quote-line" id="quoteLine" aria-live="polite"></p>
      <div class="consult-note" data-consult-reminder="4" hidden></div>

    <div class="quote">
      <span class="lab">YOUR ESTIMATE</span>
      <div class="amt" id="quoteAmt">—</div>
      <div class="quote-pick" id="quotePick"></div>
      <p class="qnote" id="quoteNote"></p>
      <p class="big-note" id="bigNote" hidden>${CONSULT_BADGE_HTML} 대형 규격·옵션 구성은 부스 본체와 음향·추가 품목을 분리해 맞춤 상담으로 안내드립니다.</p>
      <dl class="est" id="estList"></dl>
      <p class="est-month" id="estMonth"></p>
      ${DEPOSIT_CHECKOUT_ENABLED ? `
      <div class="pay-zone" id="payZone">
        <div class="pz-top">
          <span class="pz-k">계약금만 결제하고 일정 확정</span>
          <span class="pz-chip">3D 사양 그대로</span>
        </div>
        <div class="pz-row"><span>오늘 결제 · 계약금</span><b id="pzDep">—</b></div>
        <button type="button" class="pz-btn" id="ctaDeposit" data-checkout-3d>
          이 구성으로 계약금 결제하기
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h13M12 5l7 7-7 7"/></svg>
        </button>
        <p class="pz-note">이름·연락처·설치 지역 세 칸만 적으면 됩니다. 잔금은 실측 후 총액에서 계약금을 뺀 금액으로 안내드립니다.</p>
      </div>` : ''}
      <div class="inc">
        <b id="incTitle">${lowCeilOn() ? '기본 포함' : '기본 포함 7가지'} — 따로 값을 받지 않습니다</b>
        <ul>${includedNow().map(i => `<li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>${i}</li>`).join('')}</ul>
      </div>
      <p class="fine">금액은 규격·사양으로 바로 계산한 <b>부가세 포함 기본 정가</b>입니다. <span class="nw">현장 조건(사다리차·바닥 방진·특수 치수)만</span> 상담으로 확정합니다. 견적서에 적혀진 항목 외 비용이 더 필요한 경우, 진행 전에 먼저 안내하고 동의를 받은 뒤 진행합니다.</p>
    </div>

    <section class="sec" data-seckey="ship">
      <div class="sec-h"><span class="n">10</span><h2>운송 지역</h2><span class="tag">김포 출발</span></div>
      <div class="ships">
        ${SHIP.map(s => `<button type="button" class="ship" data-ship="${s.v}" aria-pressed="false">
          <b>${s.label}</b><small>${s.sub}</small><em></em>
        </button>`).join('')}
      </div>
      <div class="ship-q">
        <input id="shipQ" list="shipList" autocomplete="off" inputmode="search" aria-describedby="shipQMsg"
               placeholder="시·군·구 검색 (예: 구미, 전주, 분당)">
        <datalist id="shipList"></datalist>
        <p class="ship-qmsg" id="shipQMsg" role="status" aria-live="polite">지역 이름을 치면 운송 구간이 자동으로 골라집니다.</p>
      </div>
      <p class="note">설치 지역까지 편도 거리 기준입니다. 제주·도서는 별도 협의하며, 사다리차가 필요한 현장은 해당 비용이 따로 듭니다.</p>
    </section>

    <section class="sec" data-seckey="summary">
      <div class="sec-h"><span class="n">12</span><h2>사양 요약</h2><span class="tag" id="sumCount"></span></div>
      <dl class="sum" id="sumList"></dl>
    </section>

    <!-- 2026-12-27 A안 미니멀 — 하단 바에서 걷어낸 보조 액션·요약·사업자 고지가 여기로 들어갑니다 (buildPanel 끝에서 이동) -->
    <div class="quote-extras" id="quoteExtrasHost"></div>

      <details class="sub-custom" id="quoteMore">
        <summary>
          <span class="sc-tx"><b>조합 저장 더 보기</b><em>(선택)</em><small>1안 · 2안 · 3안을 저장해 나란히 비교</small></span>
          <span class="sc-arw" aria-hidden="true"></span>
        </summary>
        <div class="sc-body">

    <section class="sec" data-seckey="slot">
      <div class="sec-h"><span class="n">11</span><h2>조합 저장</h2><span class="tag">최대 3개</span></div>
      <div class="slots" id="slotList"></div>
      <div class="slot-tools">
        <button type="button" class="btn btn-ink2" id="slotSave">⭐ 현재 조합 저장</button>
      </div>
      <p class="note">1안 · 2안 · 3안을 저장해 견적 상담 때 나란히 비교할 수 있습니다.</p>
    </section>

        </div>
      </details>
      <div class="step-nav"><button type="button" class="step-back" data-pillar-go="1"><span aria-hidden="true">←</span> 처음 · 사이즈로</button></div>
    </section>

    </div>
  `;
  $('#slW').addEventListener('input', onSlide);
  $('#slD').addEventListener('input', onSlide);
  /* 숫자 직접 입력 — 5cm(50mm) 단위로 다듬어 3D·견적에 바로 반영 (2026-12-15) */
  const inW = $('#inW'), inD = $('#inD');
  if (inW) inW.addEventListener('input', onDimType);
  if (inD) inD.addEventListener('input', onDimType);
  [inW, inD].forEach((el) => {
    if (!el) return;
    el.addEventListener('blur', onDimCommit);
    el.addEventListener('change', onDimCommit);
    el.addEventListener('keydown', (e) => { if (e.key === 'Enter'){ e.preventDefault(); el.blur(); } });
  });
  panel.addEventListener('click', onPanelClick);
  panel.addEventListener('keydown', onPillarKeys);
  /* 2026-12-27 A안 미니멀 — 하단 바는 총액 + 견적 상담 한 줄만. 나머지 액션·요약·사업자 고지는
     04 견적 탭 안(#quoteExtrasHost)으로 같은 노드를 그대로 옮깁니다 (ID·핸들러·동작 무손실). */
  const xHost = $('#quoteExtrasHost'), xBox = $('#quoteExtras');
  if (xHost && xBox){ xHost.appendChild(xBox); xBox.hidden = false; xBox.classList.add('moved'); }
  /* 운송 지역 — 지역명 검색. 입력하면 해당 구간을 골라 3D 견적·요약까지 한 번에 바뀐다. */
  const shipQ = $('#shipQ'), shipList = $('#shipList');
  if (shipList) shipList.innerHTML = BEO_REGIONS.datalist().map(x => `<option value="${x.n}"></option>`).join('');
  if (shipQ) shipQ.addEventListener('input', onShipQuery);
  renderSlots();
  initSections();
}

/* ============================ [3-B] 4기둥 스텝 (2026-12-26 대기업형 UI) ============================
   현대차·테슬라식 「큰 기둥 4개 원탭 → 세부는 펼침」:
     01 사이즈  → 02 스타일(스타일 트림 4장 원탭)  → 03 옵션(핵심 옵션 · 조명 장면)  → 04 견적
   · 한 화면에는 지금 고른 1기둥(.step)만 보입니다. 나머지 기둥은 hidden.
   · 이전의 섹션 접기 아코디언(.sec.foldable)은 없앴습니다 — 기둥이 이미 나눠 주므로,
     세부 조절은 각 기둥 안 '세부 커스텀 더 보기 (선택)' details 하나로만 접힙니다.
   · 기존 initSections 가 해 주던 일은 .sec-b > .sec-in 래퍼(패딩)와 data-sec-key 지정뿐입니다. */
const ACC_KEYS = ['trim','option','space','ac','preset','artboard','slat','light','floor','ship','slot','summary'];
let activePillar = 1;

/* 기둥 전환 — 탭 상태(aria-selected)와 패널 표시를 함께 맞춥니다. */
function setPillar(n, opts){
  const k = Math.max(1, Math.min(4, +n || 1));
  activePillar = k;
  panel.querySelectorAll('.pillar').forEach(b => {
    const on = +b.dataset.pillar === k;
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.setAttribute('tabindex', on ? '0' : '-1');
  });
  panel.querySelectorAll('.step').forEach(st => {
    if (+st.dataset.step === k) st.removeAttribute('hidden');
    else st.setAttribute('hidden', '');
  });
  /* 2026-12-28 견적 상담 동선 — 중간 스텝은 '다음 단계', 마지막 04 견적에서만 '이 사양으로 견적 상담' */
  syncFooterFlow();
  /* 다른 기둥으로 넘어가면 그 기둥 맨 위부터 — 이전 스크롤 위치가 남지 않게 */
  if (!opts || !opts.keepScroll) panel.scrollTop = 0;
}

/* 4기둥 탭 줄 키보드 이동 — 좌우 화살표로 탭을 옮기고, Home/End 는 처음·끝 */
function onPillarKeys(e){
  const t = e.target && e.target.closest ? e.target.closest('.pillar') : null;
  if (!t) return;
  const cur = +t.dataset.pillar;
  let to = 0;
  if (e.key === 'ArrowRight') to = cur === 4 ? 1 : cur + 1;
  else if (e.key === 'ArrowLeft') to = cur === 1 ? 4 : cur - 1;
  else if (e.key === 'Home') to = 1;
  else if (e.key === 'End') to = 4;
  if (!to) return;
  e.preventDefault();
  setPillar(to);
  const nb = panel.querySelector(`.pillar[data-pillar="${to}"]`);
  if (nb) nb.focus();
}

/* 스타일 트림 3종 원탭 — 벽체 구조(state.tone)만 전환하고 3D 는 in-place 로 바꿉니다(2026-12-27).
   · 재질 참조·벽 변형 보이기만 교체 → 지오메트리 dispose/재생성 0
   · 색은 아래 세부(아트보드 색상 · 색 무드 · 라인타공 · 마루)에서 고른 값을 그대로 유지 */
function applyStyleTrim(id){
  const t = STYLE_TRIMS.find(x => x.id === id);
  if (!t) return;
  const prevTone = state.tone || 'off';
  Object.assign(state, t.set);
  /* 2026-12-30 — 02 투톤·03 시그니처로 들어올 때, 지금 상단 아트보드 색에 어울리는 하단(앵커) 색으로 바로 맞춥니다 */
  if (state.tone === 'art'){
    if (prevTone !== 'art' || !ARTBOARD.some(a => a.v === state.toneLow)) state.toneLow = toneLowPairFor(state.artboard);
  }
  if (state.tone === 'slat' && (prevTone !== 'slat' || TONE_SLAT.indexOf(state.slat) < 0)) state.slat = toneSlatPairFor(state.artboard);
  if (state.tone !== 'off') state.slat2 = '';
  state.molding = autoMolding();
  guardRailU(true);
  syncUI();
  if (!restyleInPlace()) rebuild();
  flashOption('artboard');
  /* 2026-12-30 — 스타일 카드 선택 상태·강조가 화면에 이미 보이므로 중복 토스트 없음 */
  gaEvent('booth_style_trim', { trim: t.id });
}

/* 지금 상태의 벽체 구조와 같은 트림에 표시 — state.tone → 카드 id (색은 보지 않습니다) */
function currentStyleTrim(){
  return STYLE_TRIMS.find(t => t.id === STYLE_TRIM_BY_TONE[state.tone || 'off']) || STYLE_TRIMS[0];
}
function syncStyleTrims(){
  const cur = currentStyleTrim();
  panel.querySelectorAll('[data-strim]').forEach(b => {
    b.setAttribute('aria-pressed', cur && b.dataset.strim === cur.id ? 'true' : 'false');
  });
  /* 가격 라벨 — 03 시그니처는 규격(내경 둘레)·등급이 바뀔 때마다 자동 재계산 */
  panel.querySelectorAll('[data-strim-cost]').forEach(el => {
    const id = el.dataset.strimCost;
    const txt = styleTrimCostText(id);
    if (el.textContent !== txt) el.textContent = txt;
    el.classList.toggle('plus', id === 'signature');
  });
  /* 견본 바의 상단 아트보드 색을 지금 고른 색으로 — 색을 바꾸면 즉시 반영(0ms) */
  const host = panel.querySelector('.style-trims');
  if (host){
    const ab = pick(ARTBOARD, state.artboard);
    const low = pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT);
    const sl = toneSlatObj();
    host.style.setProperty('--c-top', ab.hex);
    host.style.setProperty('--c-low', low.hex);
    host.style.setProperty('--c-slat', sl.hex);
  }
}

function initSections(){
  [...panel.querySelectorAll('section.sec')].forEach((sec, i) => {
    const head = sec.querySelector('.sec-h');
    if (!head) return;
    sec.dataset.secKey = sec.dataset.seckey || sec.dataset.xsec || ACC_KEYS[i] || ('sec' + i);
    /* 체험·룸어쿠스틱은 자체 접이식(xsec) — 공통 래퍼를 씌우지 않습니다 */
    if (sec.dataset.xsec) return;
    const body = document.createElement('div');
    body.className = 'sec-b';
    const inner = document.createElement('div');
    inner.className = 'sec-in';
    [...sec.children].forEach(ch => { if (ch !== head) inner.appendChild(ch); });
    body.appendChild(inner);
    sec.appendChild(body);
  });
  setPillar(activePillar, { keepScroll: true });
}

/* 접힌 줄에 보이는 현재 선택값 */
function syncAccValues(){
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat), f = pick(FLOOR, state.floor);
  const winSpec = pick(WINDOWS, state.window);
  const est = estimate();
  const map = {
    space: lab.on ? `${labPreset().name} · ${LAB_STATUS_LABEL[labSpace().status]}` : '악기 없음',
    ac: acActive() ? `${acUseInfo().label} · ${AC_PKG_LABEL[state.acoustic.pkg]}` : '기본',
    trim: `${modelName()} · ${dimText()}`,
    option: est.items.length ? `옵 ${est.items.length}개 · ${signedWon(est.optSum)}` : '옵션 없음',
    preset: `${PRESETS.length}가지 무드`,
    artboard: `${state.tone === 'off' ? '' : '상단 '}${a.label}${state.flame ? ' · 방염' : ''}`
      + (state.tone === 'slat' ? ' · 하단 세로결 ' + fmt(toneSplitForHeight(CUSTOM_H_MM).low) : ''),
    slat: state.tone === 'art' ? `포인트 1면 ${s.label} (${s.code || ''}) · 하단 ${fmt(toneSplitNow().low)}` : (state.tone === 'slat' ? `포인트 1면 풀 + 3면 하단 세로결 · ${s.label} (${s.code || ''})`
      : `${s.label} · ${WALL_LABEL[state.slatPos || 'back']}${slatFaces() > 1 ? ' · 2면' : ''}`),
    light: lowCeilOn() ? '원형 직부등 1구 (' + (state.ledTemp === '6500' ? '주광색 6500K' : '주백색 4000K') + ')'
      : ((state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등 2구')) + ' · ' + (state.ledTemp === '6500' ? '주광색 6500K' : '주백색 4000K')
      + (lampModeNow() === 'all' ? '' : (lampModeNow() === 'center' ? ' · 중앙등만' : ` · ${lampMoodWord()}`))),
    floor: f.label,
    ship: est.ship ? `${est.shipLabel} +${fmt(est.ship)}` : '수도권 무료',
    slot: `${readSlots().filter(Boolean).length}/3안`,
    summary: `${fmt(est.total)}원`
  };
  panel.querySelectorAll('section.sec').forEach(sec => {
    const el = sec.querySelector('.sec-val');
    if (!el) return;
    const key = sec.dataset.secKey;
    const v = map[key];
    /* 2026-12-28 별도 상담 — 룸 어쿠스틱 · 드럼 배치 값 옆에 작은 배지를 함께 (잠금 없음) */
    if (key === 'ac' || key === 'space'){
      const badge = (key === 'ac' && acActive()) || (key === 'space' && lab.on && lab.inst === 'drum');
      el.innerHTML = `<span class="sv-tx">${escHtml(v || '')}</span>` + (badge ? ' ' + CONSULT_BADGE_HTML : '');
    } else {
      el.textContent = v || '';
    }
  });
}

/* 운송 지역 검색 — 입력한 시·군·구를 구간으로 바꿔 바로 적용한다.
   이름이 겹치는 곳(고성·광주)은 임의로 고르지 않고 도·시 이름을 함께 적으라고 안내만 한다. */
/* #3695: '광주'는 지역표에 광주광역시(초원거리) 한 줄만 '광주'라 find()가 곧바로 초원거리로
   고르므로, quote.html(#3671)과 같이 동명 안내로 막고 '경기 광주' / '광주광역시' 중 하나를 적게 한다.
   동명인 동안에는 지금 구간·운송비를 바꾸지 않는다(총액 변동 없음). */
const SHIP_HOMONYM = {
  '광주': '이 이름은 두 곳 이상이라 임의로 고르지 않았습니다 — 도·시 이름을 함께 적어 주세요 (예: 경기 광주 / 광주광역시).'
};
function onShipQuery(e){
  const q = String(e.target.value || '').trim();
  const msg = $('#shipQMsg');
  const say = (text, cls) => { if (msg){ msg.className = 'ship-qmsg' + (cls ? ' ' + cls : ''); msg.textContent = text; } };
  if (!q){ say('지역 이름을 치면 운송 구간이 자동으로 골라집니다.'); return; }
  const homo = SHIP_HOMONYM[BEO_REGIONS.norm(q)];
  if (homo){ say(homo, 'warn'); return; }
  const r = BEO_REGIONS.find(q);
  if (r.k){
    state.ship = r.k;
    syncUI();
    say(BEO_REGIONS.line(r.k, q), 'on');
  } else {
    say(r.msg || '지역을 찾지 못했습니다 — 시·군 이름으로 적어 주세요.', 'warn');
  }
}

function onPanelClick(e){
  /* ---- 4기둥 탭 전환 (01 사이즈 · 02 스타일 · 03 옵션 · 04 견적) ---- */
  const pTab = e.target.closest('[data-pillar]');
  if (pTab){ setPillar(+pTab.dataset.pillar); gaView('pillar', pTab.dataset.pillar); return; }
  const pGo = e.target.closest('[data-pillar-go]');
  if (pGo){ setPillar(+pGo.dataset.pillarGo); gaView('pillar', pGo.dataset.pillarGo); return; }
  /* ---- 02 스타일 트림 4장 원탭 ---- */
  const sTrim = e.target.closest('[data-strim]');
  if (sTrim){ applyStyleTrim(sTrim.dataset.strim); return; }
  /* ---- 트림 (등급) ---- */
  const gr = e.target.closest('[data-grade]');
  if (gr){
    const m = MODELS.find(x => x.id === gr.dataset.grade);
    if (m){
      state.model = m.id;
      /* 등급 전환 — 지금 치수가 그 등급 최소 규격보다 작을 때만 최소치로 올린다(크면 그대로 둔다) */
      const fit = fitDims(state.w, state.d, m.id);
      state.w = fit.w; state.d = fit.d;
      /* 등급을 바꾸면 그 등급에 없는 옵션은 끕니다 (바닥 방진은 더블 전용) */
      if (m.id !== 'db') state.floorvib = false;
      guardRailU(true);
      syncUI(); rebuild();
      gaEvent('booth_tier_select', { tier: m.id, tier_name: m.name, w: state.w, d: state.d, trigger: 'grade' });
    }
    return;
  }
  /* ---- 개별 옵션 토글 ----
     스위치뿐 아니라 옵션 줄(.opt-row)의 이름·설명을 눌러도 켜지게 합니다.
     손가락으로는 54px 스위치만 정확히 누르기 어렵다는 지적(2026-12-09 UX 점검). */
  let tg = e.target.closest('[data-opt-toggle]');
  if (!tg){
    const row = e.target.closest('.opt-row');
    if (row) tg = row.querySelector('[data-opt-toggle]');
  }
  if (tg){
    const k = tg.dataset.optToggle;
    if (k === 'floorvib'){
      if (state.model !== 'db'){ showToast('바닥 방진·고출력은 더블 전용입니다'); return; }
      state.floorvib = !state.floorvib;
      syncUI(); rebuild();
      cameraFocus('floor');
      flashOption('floor');
      gaOption('floorvib', state.floorvib, state.floorvib);
      return;
    }
    if (k === 'slat2'){
      if (toneOn()){
        showToast('2단 투톤에서는 하단 전체가 라인타공으로 바뀌어 추가 면을 따로 넣지 않습니다');
        return;
      }
      if (state.slat2){
        state.slat2 = '';
      } else {
        /* 시창·문이 없는 면을 먼저 — 기본 1면과 같은 벽에는 놓지 않습니다 */
        const busy = [state.slatPos || 'back', state.window !== 'none' ? (state.winPos || 'left') : ''].filter(Boolean);
        const face = FREE_ORDER.find(w => w !== state.slatPos);
        const pick2 = ['left','right','back'].find(w => busy.indexOf(w) < 0) || face;
        state.slat2 = pick2;
      }
      syncUI(); rebuild();
      cameraFocus('wall', state.slat2);
      flashOption('slat');
      gaOption('slat2', state.slat2 || 'none', !!state.slat2);
      return;
    }
    if (k === 'flame'){ state.flame = !state.flame; syncUI(); rebuild({ noShadow: true }); flashOption('artboard'); gaOption('flame', state.flame, state.flame); return; }
    if (k === 'project'){
      /* 예전 옵션 줄 토글 — 지금은 위 칩(1,200×600 · 600×600)으로 고른다 */
      state.project = projectOn() ? 'none' : 'in';
      syncUI(); rebuild();
      cameraFocus('project');
      flashOption('ceiling');
      gaOption('project', state.project, projectOn());
      return;
    }
    if (k === 'railu'){
      /* 저층 공간(≤1,850) — 조명은 원형 직부등 1구 고정이라 레일등 ㄷ자 스위치는 켜지지 않는다 (#4449) */
      if (lowCeilOn()){
        showToast('저층 공간(외고 1,850㎜ 이하)은 원형 직부등 1구 고정 — 레일등 ㄷ자는 선택할 수 없습니다.');
        return;
      }
      if (state.light !== 'rail_u' && !railUAllowed()){
        showToast('3면 레일등은 짧은 변 2,000mm 이상부터 선택할 수 있습니다.');
        return;
      }
      if (state.light === 'rail_u'){ state.light = railRequired() ? 'rail' : 'cob4000'; }
      else { state.light = 'rail_u'; lightAuto = false; }
      syncUI(); swapLightOnly();
      cameraFocus('light');
      flashOption('light');
      gaOption('railu', state.light, state.light === 'rail_u');
      return;
    }
    return;
  }
  /* ---- 운송 구간 ---- */
  const sh = e.target.closest('[data-ship]');
  if (sh){
    state.ship = sh.dataset.ship;
    syncUI();
    gaOption('ship', state.ship, true);
    return;
  }
  /* 조합 저장 슬롯 */
  const sv = e.target.closest('[data-slot-save]');
  if (sv){
    const i = +sv.dataset.slotSave;
    const a = readSlots();
    while (a.length <= i) a.push(null);
    a[i] = Object.assign({ savedAt: Date.now() }, simSpec());
    writeSlots(a);
    renderSlots();
    showToast(`${i + 1}안에 지금 조합을 저장했습니다`);
    gaView('slot_save', i + 1);
    return;
  }
  const ld = e.target.closest('[data-slot-load]');
  if (ld){
    const sp = readSlots()[+ld.dataset.slotLoad];
    if (!sp) return;
    applySpec(sp);
    showToast(`${+ld.dataset.slotLoad + 1}안을 불러왔습니다`);
    gaView('slot_load', +ld.dataset.slotLoad + 1);
    return;
  }
  const dl = e.target.closest('[data-slot-del]');
  if (dl){
    const i = +dl.dataset.slotDel;
    const a = readSlots(); a[i] = null; writeSlots(a);
    renderSlots();
    showToast(`${i + 1}안을 지웠습니다`);
    return;
  }
  if (e.target.closest('#slotCmp')){
    const out = $('#slotCmpOut');
    if (!out) return;
    out.hidden = !out.hidden;
    if (!out.hidden) renderCompare();
    return;
  }
  /* 색 대비 안내 — 추천 프리셋으로 이동 / 닫기 */
  if (e.target.closest('#toneHintGo')){
    const p = tonePreset();
    Object.assign(state, p.set);
    if (state.tone === 'art') state.toneLow = toneLowPairFor(state.artboard);
    else if (state.tone === 'slat') state.slat = toneSlatPairFor(state.artboard);
    state.molding = autoMolding();
    syncUI(); rebuild();
    gaView('tone_fix', p.id);
    return;
  }
  if (e.target.closest('#toneHintX')){
    toneHintClosed = state.artboard + '|' + state.slat;
    updateToneHint();
    return;
  }
  const preset = e.target.closest('[data-preset]');
  if (preset){
    const p = PRESETS.find(x => x.id === preset.dataset.preset);
    if (p){
      const prevLight = state.light;
      Object.assign(state, p.set);
      /* 색 무드도 조합 — 상단이 바뀌면 02 투톤 하단 · 03 시그니처 세로결이 짝으로 바로 맞춰지고, 몰딩은 하단(앵커) 색을 따릅니다 (2026-12-30) */
      if (state.tone === 'art') state.toneLow = toneLowPairFor(state.artboard);
      else if (state.tone === 'slat') state.slat = toneSlatPairFor(state.artboard);
      state.molding = autoMolding();
      guardRailU(true);
      syncUI();
      if (state.light !== prevLight) swapLightOnly();
      if (!restyleInPlace()) rebuild();
      flashOption('artboard');
      gaView('preset', p.id);
    }
    return;
  }
  const btn = e.target.closest('[data-group]');
  if (!btn) return;
  const { group, value } = btn.dataset;
  /* ---- 2단 투톤 마감 (2026-12-26 · 베타 시안) — 금액 변동 없이 마감만 바뀝니다 ---- */
  if (group === 'tone'){
    const prevTone = state.tone || 'off';
    state.tone = value;
    if (value === 'slat'){
      if (prevTone !== 'slat' || TONE_SLAT.indexOf(state.slat) < 0) state.slat = toneSlatPairFor(state.artboard);
    } else if (value === 'art'){
      if (prevTone !== 'art' || !ARTBOARD.some(a => a.v === state.toneLow)) state.toneLow = toneLowPairFor(state.artboard);
    }
    state.molding = autoMolding();
    if (value !== 'off' && state.slat2){ state.slat2 = ''; }
    gaOption('tone', value, value !== 'off');
    syncUI();
    if (!restyleInPlace()) rebuild();
    flashOption('artboard');
    return;
  }
  if (group === 'toneLow'){
    state.toneLow = value;
    /* 하단(앵커) 색을 직접 골라도 몰딩은 그 앵커 색에 맞춰 같은 클릭에 바뀝니다 */
    state.molding = autoMolding();
    gaOption('toneLow', value, true);
    syncUI();
    if (!restyleInPlace()) rebuild({ noShadow: true });
    flashOption('artboard');
    return;
  }
  /* ---- 조명 2구 스위치 연출 — 구조 재조명 없이 발광·스포트·광량만 바뀝니다 ----
     2026-12-27 — 3D에서 조명만 슬쩍 자연스럽게 fade in/out.
     · 시점을 강제로 안쪽으로 돌리지 않습니다 — 지금 보는 화면 그대로 조명만 0.32s ease-in-out 으로 켜지고 꺼집니다.
     · 전환 중 다시 누르면 지금까지 올라가던/내려가던 값에서 이어서 새 목표로 보간합니다. */
  if (group === 'lampMode'){
    if (lowCeilOn() && value !== 'center'){ showToast(LOW_CEIL_MSG); return; }
    state.lampMode = value;
    gaOption('lampMode', value, value !== 'all');
    syncToneUI();
    applyLampMode({ animate: true });
    syncUI();
    flashOption('light');
    /* 2026-12-30 — 조명 장면은 버튼 선택 상태 + 카드 바로 아래 #lampNote 가 같은 문구를
       이미 보여 주므로 3D 위 중복 토스트를 없앤다 (천장 조명·전체화면 버튼 가림 0). */
    return;
  }
  if (group === 'model'){
    const m = MODELS.find(x => x.id === value);
    if (m){
      state.model = m.id; state.w = m.w; state.d = m.d; guardRailU(true); syncUI(); rebuild();
      gaEvent('booth_tier_select', { tier: m.id, tier_name: m.name, w: state.w, d: state.d, trigger: 'model' });
    }
    return;
  }
  if (group === 'slatPos' || group === 'winPos'){
    const prevWinWall = state.window !== 'none' ? winWallOf() : '';
    const prevSlatPos = state.slatPos;
    state[group] = value;
    /* 라인타공 추가 면이 같은 벽이 되면 다른 빈 벽으로 */
    if (state.slat2 && state.slat2 === value){
      state.slat2 = FREE_ORDER.find(w => w !== value && w !== state.slatPos) || '';
      showToast(`라인타공 추가 면을 ${state.slat2 ? WALL_LABEL[state.slat2] + ' 벽으로 옮겼습니다' : '뺐습니다'}`);
    }
    /* 시창과 타공판은 같은 벽에 함께 시공할 수 없습니다 — 방금 고른 쪽을 남기고 다른 쪽을 빈 벽으로 옮깁니다 */
    if (state.window !== 'none' && (state.winPos || 'left') === (state.slatPos || 'back')){
      const moveKey = group === 'slatPos' ? 'winPos' : 'slatPos';
      const target = FREE_ORDER.find(w => w !== value && w !== state.slat2) || 'back';
      state[moveKey] = target;
      showToast(`${group === 'slatPos' ? '시창' : '타공판'}을 ${WALL_LABEL[target]} 벽으로 함께 옮겼습니다. 같은 벽에는 같이 시공할 수 없습니다.`);
    }
    if (group === 'winPos' && state.window === 'none'){
      showToast(`${WALL_LABEL[value]} 벽으로 지정했습니다. 시창 종류를 고르면 그 벽에 시공됩니다.`);
    }
    gaOption(group === 'slatPos' ? 'slat_position' : 'window_position', value, true);
    syncUI();
    /* 창호 위치만 바뀌었고 라인타공 면이 그대로면 바뀐 벽만 교체 (2026-12-19) */
    const winSwap = (group === 'winPos' && state.slatPos === prevSlatPos) ? swapWindowOnly(prevWinWall) : false;
    if (!winSwap) rebuild({ noShadow: true });
    cameraFocus('wall', group === 'winPos' ? state.winPos : state.slatPos);
    flashOption(group === 'winPos' ? 'window' : 'slat');
    return;
  }
  const prevWinWall = state.window !== 'none' ? winWallOf() : '';
  if (group === 'window'){
    state.window = value;
    /* 시창을 고르면 타공판과 겹치지 않는 벽으로 바로 잡아 줍니다 */
    if (value !== 'none' && (state.winPos || 'left') === (state.slatPos || 'back')){
      const target = FREE_ORDER.find(w => w !== (state.slatPos || 'back') && w !== state.slat2) || 'left';
      state.winPos = target;
      showToast(`시창을 ${WALL_LABEL[target]} 벽에 넣었습니다. ${WALL_LABEL[state.slatPos || 'back']} 벽의 타공판과는 같이 시공할 수 없습니다.`);
    }
  }
  /* ---- 조명 무드(색온도) — 4000K 아늑한 밤 ↔ 6500K 환한 낮 ----------------
     2026-12-30 — rebuild 없이 재질 색·세기만 0.32초 페이드(카메라 이동 0 · 지오 재생성 0). */
  if (group === 'ledTemp'){
    if (state.ledTemp === value) return;
    state.ledTemp = value;
    gaOption('ledTemp', value, true);
    syncUI();
    applyLedTemp(true);
    flashOption('light');
    return;
  }
  if (group === 'project') state.project = value;
  else state[group] = value;
  /* 저층 공간(?h=≤1,850) — 조명은 원형 직부등 1구 고정. 칩은 숨겨 두었지만 키보드·프로그램 클릭도 막는다 */
  if (group === 'light' && lowCeilOn()){
    state.light = 'slim1';
    syncUI();
    showToast(LOW_CEIL_MSG);
    return;
  }
  /* 레일등 ㄷ자(3면)는 짧은 변 2,000mm 이상에서만 — 조명 세그에서 눌러도 같이 막는다 */
  if (group === 'light' && value === 'rail_u' && !railUAllowed()){
    state.light = railRequired() ? 'rail' : 'cob4000';
    lightAuto = true;
    syncUI(); rebuild();
    showToast('3면 레일등은 짧은 변 2,000mm 이상부터 선택할 수 있습니다.');
    return;
  }
  /* 몰딩 자동 연동 — 01 스탠다드=아트보드 색 · 02 투톤=하단(앵커) 색 · 03 시그니처=하단 세로결 색 (2026-12-30)
     · 상단 색을 누르면 02 투톤은 하단 색 · 03 시그니처는 세로결이 그 색의 짝으로 바로 맞춰집니다.
     · 하단(하단 아트보드·세로결)을 직접 누를 때는 상단을 건드리지 않아 어떤 위×아래 조합이든 섞을 수 있습니다. */
  if (group === 'artboard'){
    if (state.tone === 'art') state.toneLow = toneLowPairFor(value);
    else if (state.tone === 'slat') state.slat = toneSlatPairFor(value);
  }
  state.molding = autoMolding();
  if (group === 'light') lightAuto = false;
  gaOption(group, value, true);
  syncUI();
  /* 색만 바뀌는 옵션은 그림자맵을 다시 그릴 이유가 없습니다 (2026-12-16) */
  const colorOnly = (group === 'artboard' || group === 'slat' || group === 'floor' || group === 'ledTemp');
  /* 조명만 바뀌는 클릭은 천장 판·조명 기구만 갈아 끼웁니다 (2026-12-18) */
  if (group === 'light') swapLightOnly();
  else if (group === 'window' && swapWindowOnly(prevWinWall)) { /* 바뀐 벽만 교체 */ }
  else if ((group === 'door' || group === 'hinge') && swapDoorOnly()) { /* 문 면만 교체 */ }
  /* 02 스타일 색·마감(아트보드·라인타공·마루) — 벽을 다시 짓지 않고 공유 재질 참조만 교체 (2026-12-27) */
  else if ((group === 'artboard' || group === 'slat' || group === 'floor') && restyleInPlace()) { /* in-place */ }
  else rebuild({ noShadow: colorOnly });
  /* 옵션을 고르면 그 부위만 은은하게 한 번 빛냅니다 — "방금 이게 바뀌었구나"가 바로 보이도록 (2026-12-16).
     2026-12-29 — 색·마감(라인타공·LED 색온도) 변경은 시점을 유지하고 카메라를 흔들지 않습니다(바로바로 전환) */
  if (group === 'window'){ cameraFocus('wall', state.winPos); flashOption('window'); }
  else if (group === 'slat'){ flashOption('slat'); }
  else if (group === 'artboard'){ cameraFocus('artboard'); flashOption('artboard'); }
  else if (group === 'floor'){ cameraFocus('floor'); flashOption('floor'); }
  else if (group === 'light'){ cameraFocus('light'); flashOption('light'); }
  else if (group === 'ledTemp'){ flashOption('light'); }
  else if (group === 'project'){ cameraFocus('project'); flashOption('ceiling'); }
}

/* 직접 입력칸 — 타이핑 중에도 5cm(50mm) 단위·최소~최대 안에서 바로 3D·금액에 반영한다.
   다만 타이핑 중간값(예: "2500" 의 '2' → 최소 1,500mm 로 보정된 값)은 확정된 규격이 아니므로
   그 값으로 유료 옵션(레일등 ㄷ자)을 해제하거나 안내하지 않는다 (#4362).
   확정(Enter·blur·change)된 최종 클램핑 값에서만 옵션 조건을 판정한다. */
let dimDraft = false;           // 직접 입력칸에 아직 확정되지 않은 타이핑이 있는지
function dimFieldInfo(el){
  const axis = el && el.id === 'inD' ? 'd' : 'w';
  return { axis: axis, lo: dimLo(axis) };
}
function onDimType(e){
  dimDraft = true;              // 아직 확정 전 — syncUI 의 옵션 해제 판정을 멈춘다
  const info = dimFieldInfo(e.target);
  const raw = String(e.target.value || '').replace(/[^0-9]/g, '');
  if (!raw) return;                       // 지우고 다시 적는 중에는 건드리지 않는다
  const v = PSP.snapDim(raw, info.lo);
  if (!v) return;
  if (info.axis === 'w') state.w = v; else state.d = v;
  syncUI();                     /* 타이핑 중 — 숫자·금액만 (옵션 해제는 확정 때) */
  scheduleRebuild();
  gaSizeChanged('input');
}
function onDimCommit(e){
  dimDraft = false;             // 확정된 최종 클램핑 값 — 이제 옵션 조건을 판정한다
  const info = dimFieldInfo(e.target);
  const v = PSP.snapDim(String(e.target.value || '').replace(/[^0-9]/g, ''), info.lo);
  if (!v) return;
  if (info.axis === 'w') state.w = v; else state.d = v;
  e.target.value = v;                     // 5cm 단위로 다듬은 값을 칸에 되돌려 적는다
  guardRailU(true);
  syncUI();
  scheduleRebuild();
  gaSizeChanged('input_commit');
}

function onSlide(e){
  cancelSizeEase();
  const raw = { w: +$('#slW').value, d: +$('#slD').value };
  const fit = fitDimsLo(raw.w, raw.d);
  if (fit.w !== raw.w || fit.d !== raw.d){
    $('#slW').value = fit.w; $('#slD').value = fit.d;
    const m = modelMin();
    showToast(`${modelName()} 최소 규격은 가로 ${fmt(m.w)} × 세로 ${fmt(m.d)}입니다.`);
  }
  const w = fit.w, d = fit.d;
  /* 치수 슬라이더는 치수만 바꾼다 — 등급은 사용자가 등급 버튼으로 고른 값을 그대로 둔다 */
  state.w = w; state.d = d;
  guardRailU(true);
  syncUI(true);                 /* 드래그 중 — 숫자·금액만, 요약·판정 카드는 손 뗀 뒤 */
  scheduleRebuild();
  gaSizeChanged('slider');
}

let rebuildRaf = 0;
function cancelSizeEase(){
  if (sizeEaseRaf){ cancelAnimationFrame(sizeEaseRaf); sizeEaseRaf = 0; }
}
function scheduleRebuild(){
  /* 규격 조작 — 드래그 중에는 '가벼운 규격 반영'만 프레임마다, 손을 뗀 뒤 정밀 조립 한 번 */
  sizeLive = true;
  markSizeGesture();
  armSizeSettle();
  if (rebuildRaf) return;
  rebuildRaf = requestAnimationFrame(() => { rebuildRaf = 0; rebuild(); });
}
function armSizeSettle(){
  if (sizeSettleTimer) clearTimeout(sizeSettleTimer);
  sizeSettleTimer = setTimeout(settleSize, 140);
}
function settleSize(){
  if (sizeSettleTimer){ clearTimeout(sizeSettleTimer); sizeSettleTimer = 0; }
  if (!sizeLive) return;
  sizeLive = false;
  sizeGestureUntil = 0;
  syncUI();
  rebuild();
  shadowDirty = true;
  invalidate(2);
}

/* 큰 규격 변화 버튼은 220ms easeOutCubic 으로 스르륵 — 작은 변화(10cm 스텝)는 즉시 */
function easeSizeTo(w, d, ms){
  w = Math.round(w); d = Math.round(d);
  const w0 = state.w, d0 = state.d;
  if (!w || !d || (w === w0 && d === d0)) return false;
  if (sizeEaseRaf){ cancelAnimationFrame(sizeEaseRaf); sizeEaseRaf = 0; }
  const dist = Math.max(Math.abs(w - w0), Math.abs(d - d0));
  if (dist < 200){
    state.w = w; state.d = d;
    guardRailU(true);
    syncUI(true);
    scheduleRebuild();
    return true;
  }
  ms = ms || 220;
  const t0 = performance.now();
  sizeLive = true;
  markSizeGesture(ms + 260);
  armSizeSettle();
  const step = now => {
    const u = Math.min(1, Math.max(0, (now - t0) / ms));
    const e = 1 - Math.pow(1 - u, 3);
    state.w = Math.round((w0 + (w - w0) * e) / 50) * 50;
    state.d = Math.round((d0 + (d - d0) * e) / 50) * 50;
    guardRailU(true);
    syncUI(true);
    rebuild();
    if (u < 1){ sizeEaseRaf = requestAnimationFrame(step); return; }
    sizeEaseRaf = 0;
    state.w = w; state.d = d;
    guardRailU(true);
    settleSize();
  };
  sizeEaseRaf = requestAnimationFrame(step);
  return true;
}

/* ---- 조합 저장 슬롯 UI (1안 · 2안 · 3안) ---- */
function escHtml(s){
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[c]));
}
function renderSlots(){
  const host = $('#slotList');
  if (!host) return;
  const a = readSlots();
  const names = ['1안', '2안', '3안'];
  const cards = names.map((nm, i) => {
    const sp = a[i];
    if (!sp){
      return `<div class="slot is-empty">
        <div class="slot-h"><b>${nm}</b><span>비어 있음</span></div>
        <button type="button" class="slot-btn" data-slot-save="${i}">현재 조합 저장</button>
      </div>`;
    }
    return `<div class="slot">
      <div class="slot-h"><b>${nm}</b><span>${escHtml(specSummary(sp))}</span></div>
      <div class="slot-row">
        <button type="button" class="slot-btn on" data-slot-load="${i}">불러오기</button>
        <button type="button" class="slot-btn" data-slot-save="${i}">덮어쓰기</button>
        <button type="button" class="slot-btn del" data-slot-del="${i}">삭제</button>
      </div>
    </div>`;
  }).join('');
  const count = a.filter(Boolean).length;
  host.innerHTML = cards
    + (count > 1 ? '<button type="button" class="slot-cmp" id="slotCmp">📊 저장한 조합 나란히 비교</button>' : '')
    + '<div class="cmp-out" id="slotCmpOut" hidden></div>';
}
function renderCompare(){
  const out = $('#slotCmpOut');
  if (!out) return;
  try { renderCompareBody(out); }
  catch (err){
    /* 한 안의 저장값이 이상해도 패널 전체를 잃지 않습니다 — 비교표만 안내로 바꿉니다 */
    console.warn('[비교표] 그리지 못했습니다:', err && (err.message || err));
    out.innerHTML = '<p class="cmp-fail">비교표를 열지 못했습니다. 저장한 조합을 다시 저장하면 정상으로 돌아갑니다.</p>';
  }
}
function renderCompareBody(out){
  const a = readSlots();
  const cols = [];
  a.forEach((sp, i) => { if (sp) cols.push({ sp, name: `${i + 1}안` }); });
  const rows = [
    ['규격', sp => `${fmt(sp.w)} × ${fmt(sp.d)}`],
    ['아트보드', sp => pick(ARTBOARD, sp.ab).label],
    ['라인타공', sp => `${pick(SLAT, sp.sl).label} · ${WALL_LABEL[sp.sp] || '후면'}`],
    ['조명', sp => sp.light === 'slim1' ? '원형 직부등 1구' : (sp.light === 'rail' ? '레일등' : (sp.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등 2구'))],
    ['중앙등', sp => sp.lt === '6500' ? '주광색 6500K' : '주백색 4000K'],
    ['바닥 마루', sp => pick(FLOOR, sp.fl).label],
    ['문 · 경첩', sp => `${(DOORS.find(d => d.v === sp.door) || DOORS[0]).label} · ${sp.hg === 'left' ? '좌경첩' : '우경첩'}`],
    ['시창', sp => winName(sp)],
    ['프로젝트창', sp => sp.pr === 'in' ? '1,200×600 포함' : (sp.pr === 'in600' ? '600×600 포함' : '없음')]
  ];
  /* 룸 어쿠스틱은 베타 페이지에서만 비교표에 나온다 (정식 configurator.html 은 노출 0) */
  if (ROOM_ACOUSTIC) rows.push(['룸 어쿠스틱', sp => acSummaryFromSpec(sp)]);
  const head = `<div class="cmp-row cmp-head"><span>항목</span>${cols.map(c => `<b>${c.name}</b>`).join('')}</div>`;
  const body = rows.map(([label, fn]) => {
    const vals = cols.map(c => fn(c.sp));
    const diff = new Set(vals).size > 1;
    return `<div class="cmp-row${diff ? ' diff' : ''}"><span>${label}</span>${vals.map(v => `<i>${escHtml(v)}</i>`).join('')}</div>`;
  }).join('');
  /* 예상 금액 — 비교표 맨 아래에 1·2·3안 금액을 나란히.
     estimate() 와 같은 공식·같은 순서(기본가 → 옵션 → 운송), 부가세 포함.
     가장 낮은 안을 기준으로 차액을 적어 어느 안이 얼마나 다른지 바로 읽힙니다. */
  const priced = cols.map(c => ({ name: c.name, total: estimateForSpec(c.sp) }));
  const known = priced.map(p => p.total).filter(t => typeof t === 'number' && isFinite(t));
  const low = known.length ? Math.min.apply(null, known) : 0;
  const multi = priced.length > 1;
  const priceRow = `<div class="cmp-row cmp-price"><span>예상 금액<em>부가세 포함</em></span>` +
    priced.map(p => {
      if (typeof p.total !== 'number' || !isFinite(p.total)) return `<b><span>금액 확인 중</span></b>`;
      const diff = p.total - low;
      const sub = multi ? `<span>${diff === 0 ? '세 안 중 최저' : '+' + fmt(diff) + '원'}</span>` : '';
      return `<b${diff === 0 ? ' class="low"' : ''}>${fmt(p.total)}원${sub}</b>`;
    }).join('') + `</div>`;
  out.innerHTML = `<div class="cmp-table" style="--n:${cols.length}">${head}${body}${priceRow}</div>`;
}

function modelName(){
  const m = MODELS.find(x => x.id === state.model);
  return m ? m.name : '직접 설정';
}
function dimText(){ return `${fmt(state.w)} × ${fmt(state.d)}`; }

/* ---- 사양 행 ---- */
function specRows(){
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat);
  const f = pick(FLOOR, state.floor);
  const d = pick(DOORS, state.door);
  const rows = [];
  rows.push({ k:'규격', v:`${modelName()} ${dimText()}`, chg:false,
              chip:'', sub:`실내 ${((innerDims().w / 1000)*(innerDims().d / 1000)).toFixed(2)}㎡` });
  const tsm = toneSplitNow();
  rows.push({ k:'아트보드', v:a.label + (state.flame ? ' · 방염' : ''), chg:(state.artboard !== DEFAULTS.artboard || state.flame), chip:a.hex, sub:(state.tone === 'off' ? '3면' : '나머지 3면 · 상단 ' + fmt(tsm.high) + 'mm') });
  const mold = moldingPick();
  rows.push({ k:'몰딩', v:mold.label, chg:state.molding !== moldForArtboard(DEFAULTS.artboard), chip:mold.hex, sub:'선택 자재 색 연동 자동' });
  const slatPosLabel = state.slatPos === 'left' ? '좌측' : (state.slatPos === 'right' ? '우측' : '후면');
  const slatFaceRow = { k:'라인타공', v:`${s.label} · ${slatPosLabel}` + (s.code ? ` (${s.code})` : '') + (slatFaces() > 1 ? ` · ${WALL_LABEL[state.slat2]} 1면 추가` : ''), chg:(state.slat !== DEFAULTS.slat || (state.slatPos && state.slatPos !== 'back') || slatFaces() > 1), chip:s.hex, sub:`${slatFaces()}면` };
  if (state.tone === 'art'){
    const low = pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT);
    rows.push(slatFaceRow);
    rows.push({ k:'투톤 아트보드', v:`상단 ${a.label} · 하단 ${low.label}`, chg:true, chip:low.hex, sub:`포인트 1면 제외 3면 · 하단 ${fmt(tsm.low)} / 상단 ${fmt(tsm.high)}` });
  } else if (state.tone === 'slat'){
    rows.push(slatFaceRow);
    rows.push({ k:'시그니처 트림', v:`하단 세로결 ${fmt(tsm.low)} + 상단 아트보드 ${fmt(tsm.high)}`, chg:true, chip:s.hex, sub:`${s.label}${s.code ? ` (${s.code})` : ''} · 포인트 1면 제외 3면 · 같은 색·결 통일` });
  } else {
    rows.push(slatFaceRow);
  }
  const lowCeil = lowCeilOn();
  if (lowCeil){
    /* 저층 공간 — 조명은 원형 직부등 1구 하나(색온도 포함). 중앙등 행을 따로 두지 않는다 */
    const ltP = pick(LEDTEMP, state.ledTemp);
    rows.push({ k:'조명', v:`원형 직부등 1구 (${ltP.label})`, chg:true, chip:ltP.hex, sub:`저층 공간(외고 ${fmt(CUSTOM_H_MM)}mm 이하) · 상부 매립등 없음` });
  } else {
    rows.push({ k:'조명', v:(state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자 · 문 쪽 제외' : 'COB 매립등 2구')) + (lampModeNow() === 'all' ? '' : (lampModeNow() === 'center' ? ' · 중앙등만 ON' : ` · ${lampMoodWord()} ON`)), chg:(state.light !== defaultLight() || lampModeNow() !== 'all'), chip:'', sub:(state.light === 'rail_u' ? '문 쪽 제외 · 400 이격 · 스팟 '+railUPlan().heads+'개' : (state.light === 'rail' ? (railRequired() ? '내부 '+fmt(slatLineLen())+'mm · 자동 레일' : '천장 트랙') : '2구 스위치 분리')) });
    rows.push({ k:'중앙등', v:pick(LEDTEMP, state.ledTemp).label, chg:state.ledTemp !== DEFAULTS.ledTemp, chip:pick(LEDTEMP, state.ledTemp).hex, sub:'천장 ' + centralLightPlan().label });
  }
  rows.push({ k:'바닥', v:f.label + (state.floorvib ? ' · 방진·고출력' : ''), chg:(state.floor !== DEFAULTS.floor || state.floorvib), chip:f.hex, sub:'강화마루' });
  rows.push({ k:'문', v:`${d.label} · ${state.hinge === 'right' ? '우경첩' : '좌경첩'} · ${state.model === 'ss' ? '1짝' : '2짝'}`, chg:(state.door !== DEFAULTS.door || state.hinge !== 'right' || doorWidthParamMm !== DOOR_DW_DEFAULT_MM), chip:'', sub:'시스템도어' + (doorWidthParamMm !== DOOR_DW_DEFAULT_MM ? ' · 문 폭 ' + Math.round(doorWidthM() * 1000) + 'mm' : '') });
  const winSpec = pick(WINDOWS, state.window);
  const winPosLabel = WALL_LABEL[state.winPos || 'left'];
  rows.push({ k:'시창', v:(state.window === 'none' ? '없음' : (state.window === 'casement' ? '여닫이창 600×600 (캐스먼트)' : (winSpec.isDouble ? '이중창 1,200×800' : `${winSpec.label} 시창`)) + ` · ${winPosLabel}`), chg:(state.window !== 'none'), chip:'', sub:(state.window === 'none' ? '' : `${winPosLabel} 벽`) });
  rows.push({ k:'프로젝트창', v:(projectOn() ? '포함 · ' + projectSizeLabel(state.project) : '없음'), chg:projectOn(), chip:'', sub:'천장 개폐형' });
  if (ROOM_ACOUSTIC) rows.push({ k:'룸 어쿠스틱', v:acFullSummary(), chg:acActive(), chip:'', sub:(acActive() ? 'BNB 출시 연동 예정' : '') });
  return rows;
}

/* ---- 견적 합산 ----
   관리자 승인 화면과 같은 순서: 부스 기본가 → 옵션 → 운송. 모두 부가세 포함. */
function floorvibAmount(dim){
  return (dim.w <= 2400 && dim.d <= 2400) ? OPT_PRICE.floorvib : OPT_PRICE.floorvibLarge;
}
function slatFaces(){ return state.slat2 ? 2 : 1; }
/* 시창이 놓이는 벽 — 라인타공 면(기본·추가)과 겹치면 빈 벽으로 비켜 놓습니다 */
function winWallOf(){
  const slats = [state.slatPos || 'back', state.slat2].filter(Boolean);
  let w = state.winPos || 'left';
  if (slats.indexOf(w) >= 0) w = ['left','right','back'].find(x => slats.indexOf(x) < 0) || 'left';
  return w;
}
/* ---- 03 시그니처 트림 (하단 세로결 800 + 상단 아트보드 1,200) 추가금 ----
   유색 필름 없이 기존 라인타공판(600×2,400, 29,000원/장) 그대로,
   하단 800mm(790mm 재단) · 상단 1,200mm(로스 0). 전 등급 통일, 등급 차등 없음.
   내경 둘레 2×(inW+inD) 기준: ≤ 7,500mm +120,000원 / 7,500mm 초과 2m당 +30,000원 무한 확장
   (7.5~9.5m +150,000 / 9.5~11.5m +180,000 / 11.5~13.5m +210,000 / 13.5~15.5m(4,000×4,000) +240,000). */
const SIG_TRIM_BASE = 120000;
const SIG_TRIM_BASE_MM = 7500;
const SIG_TRIM_STEP_MM = 2000;
const SIG_TRIM_STEP_WON = 30000;
function signatureTrimAmountAt(inn){
  const perim = 2 * (inn.w + inn.d);
  if (perim <= SIG_TRIM_BASE_MM) return SIG_TRIM_BASE;
  return SIG_TRIM_BASE + Math.ceil((perim - SIG_TRIM_BASE_MM) / SIG_TRIM_STEP_MM) * SIG_TRIM_STEP_WON;
}
function signatureTrimAmount(inn){ return signatureTrimAmountAt(inn || innerDims()); }
function signatureTrimLabel(){ const ts = toneSplitForHeight(CUSTOM_H_MM); return `시그니처 세로결 ${fmt(ts.low)} + 아트보드 ${fmt(ts.high)}`; }
function innerForModel(w, d, model){
  const keep = state.model; state.model = model;
  const r = innerFor(w, d); state.model = keep; return r;
}

function estimate(){
  const dim = { w: state.w, d: state.d, h: PRICE_H };
  const gkey = GRADE_KEY[state.model] || 'value';
  const sp = PSP.parts(gkey, dim.w, dim.d, PRICE_H);   // 기본 정가 + 천장 분할 할증 내역
  const base = sp.total;
  const items = [];
  const winKey = WIN_OPT[state.window] || '';
  const winSpec = pick(WINDOWS, state.window);
  if (winKey && OPT_PRICE[winKey]){
    const nm = winSpec.isDouble ? '이중창 1,200×800' : (state.window === 'casement' ? '여닫이창 600×600 (캐스먼트)' : `시창 ${winSpec.label}`);
    items.push({ k:'win', label:nm, amount:OPT_PRICE[winKey] });
  }
  if (projectOn()) items.push({ k:'project', label:'천장 프로젝트창 ' + projectSizeLabel(state.project), amount:OPT_PRICE[projectPriceKey(state.project)] });
  if (state.flame) items.push({ k:'flame', label:'방염 아트보드', amount:OPT_PRICE.flame });
  if (slatFaces() > 1) items.push({ k:'slat', label:'라인타공 추가 1면', amount:OPT_PRICE.slat });
  if (state.light === 'rail_u') items.push({ k:'railu', label:'레일등 ㄷ자', amount:OPT_PRICE.railu });
  if (state.floorvib && state.model === 'db') items.push({ k:'floorvib', label:'바닥 방진·고출력', amount: floorvibAmount(dim), large: !(dim.w <= 2400 && dim.d <= 2400) });
  if ((state.tone || 'off') === 'slat') items.push({ k:'sigtrim', label: signatureTrimLabel(), amount: signatureTrimAmount() });
  const optSum = items.reduce((s, i) => s + i.amount, 0);
  const shipRow = SHIP.find(s => s.v === state.ship) || SHIP[0];
  return { base, split: sp, items, optSum, ship: shipRow.add, shipLabel: shipRow.label, total: base + optSum + shipRow.add };
}
/* 저장된 한 안의 예상 금액 — estimate() 와 같은 공식·같은 순서(기본가 → 옵션 → 운송),
   state 는 건드리지 않고 정규화된 저장 스펙만 씁니다. 룸 어쿠스틱은 아직 금액 연동 전
   (AC_PRICE_NOTE = BNB 출시 연동 예정)이라 estimate() 와 마찬가지로 금액을 더하지 않습니다.
   옛 저장값에 키가 빠져 있어도 slotSpec() 이 기본값을 채우므로 NaN 이 끼지 않습니다. */
function estimateForSpec(spRaw){
  const sp = slotSpec(spRaw);
  if (!sp) return null;
  const dim = { w: sp.w, d: sp.d, h: PRICE_H };
  const gkey = GRADE_KEY[sp.model] || 'value';
  const total = PSP.parts(gkey, dim.w, dim.d, PRICE_H).total;
  if (typeof total !== 'number' || !isFinite(total)) return null;
  let sum = total;
  const winKey = WIN_OPT[sp.win] || '';
  if (winKey && OPT_PRICE[winKey]) sum += OPT_PRICE[winKey];
  if (sp.pr === 'in') sum += OPT_PRICE.project;
  else if (sp.pr === 'in600') sum += OPT_PRICE.project600;
  if (sp.fm) sum += OPT_PRICE.flame;
  if (sp.sl2) sum += OPT_PRICE.slat;
  if (sp.light === 'rail_u') sum += OPT_PRICE.railu;
  if (sp.fv && sp.model === 'db') sum += floorvibAmount(dim);
  if (sp.tone === 'slat') sum += signatureTrimAmountAt(innerForModel(sp.w, sp.d, sp.model));
  const shipRow = SHIP.find(s => s.v === sp.sh) || SHIP[0];   /* 저장 스펙의 운송 키는 sh */
  const out = sum + (shipRow ? shipRow.add : 0);
  return isFinite(out) ? out : null;
}
/* 다른 외경으로 바꿨을 때의 예상 합계 — 추천 두 안(가성비·넉넉)을 같은 옵션 조건으로
   나란히 비교하려고 estimate()와 같은 순서로 계산합니다. state 는 건드리지 않습니다. */
function estimateTotalAt(w, d){
  const gkey = GRADE_KEY[state.model] || 'value';
  const dim = { w, d };
  let sum = PSP.price(gkey, w, d, PRICE_H);
  const winKey = WIN_OPT[state.window] || '';
  if (winKey && OPT_PRICE[winKey]) sum += OPT_PRICE[winKey];
  if (projectOn()) sum += OPT_PRICE[projectPriceKey(state.project)];
  if (state.flame) sum += OPT_PRICE.flame;
  if (slatFaces() > 1) sum += OPT_PRICE.slat;
  if (state.light === 'rail_u') sum += OPT_PRICE.railu;
  if (state.floorvib && state.model === 'db') sum += floorvibAmount(dim);
  if ((state.tone || 'off') === 'slat') sum += signatureTrimAmountAt(innerFor(w, d));
  const shipRow = SHIP.find(s => s.v === state.ship) || SHIP[0];
  return sum + shipRow.add;
}
/* 옵션 하나의 금액 (배지 표시용) */
function optAmountOf(k, dim){
  if (k === 'floorvib') return floorvibAmount(dim || { w: state.w, d: state.d });
  return OPT_PRICE[k] || 0;
}

/* ---- 부드러운 접힘 (2026-12-10) ------------------------------------------
   시창 없음이면 시창 위치가 부드럽게 사라져야 합니다.
   display:none 으로 툭 사라지면 위아래 요소가 덜컥 튑니다. 실제 높이를 재서
   height·opacity 를 전이시키고, 다 펼쳐지면 height:auto 로 풀어 내용 변화에
   다시 맞춥니다. 접힌 동안에는 inert + aria-hidden 으로 탭·스크린리더에서도 빠집니다.
   prefers-reduced-motion 사용자는 애니메이션 없이 즉시 전환합니다. */
const FOLD_MS = 300;
function foldReduced(){
  return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}
function foldA11y(el, open){
  if (open){ el.removeAttribute('aria-hidden'); } else { el.setAttribute('aria-hidden', 'true'); }
  if ('inert' in HTMLElement.prototype){ el.inert = !open; return; }
  /* inert 미지원 브라우저(Safari 15.4 이하)용 — 탭 순서에서만 뺍니다 */
  el.querySelectorAll('button,input,select,textarea,a[href]').forEach(x => {
    if (open) x.removeAttribute('tabindex');
    else if (!x.hasAttribute('tabindex')) x.setAttribute('tabindex', '-1');
  });
}
/* el 에 opt.cls(기본 is-open)를 달고 여닫습니다. opt.immediate 면 애니메이션 없음 */
function foldTo(el, open, opt){
  if (!el) return;
  opt = opt || {};
  const cls = opt.cls || 'is-open';
  const want = !!open;
  const was = el.classList.contains(cls);
  /* 처음 맞추는 상태(첫 syncUI)는 애니메이션 없이 — 로딩 때 펼쳐지는 움직임 방지 */
  const first = el.dataset.foldInit !== '1';
  el.dataset.foldInit = '1';
  foldA11y(el, want);
  if ((was === want && !first) && el._foldT) return;   /* 전이 중 — 그대로 둔다 */
  if (opt.immediate || foldReduced() || first || was === want){
    clearTimeout(el._foldT);
    el._foldT = null;
    el.classList.toggle(cls, want);
    el.style.height = want ? '' : '0px';
    return;
  }
  const h0 = el.getBoundingClientRect().height;
  el.style.height = h0 + 'px';
  void el.offsetHeight;               /* 시작 높이를 먼저 고정해야 전이가 걸립니다 */
  el.classList.toggle(cls, want);
  const h1 = want ? el.scrollHeight : 0;
  el.style.height = h1 + 'px';
  el._foldT = setTimeout(() => {
    el._foldT = null;
    /* 펼친 뒤엔 height:auto — 안쪽 내용이 늘어도 잘리지 않게 */
    el.style.height = el.classList.contains(cls) ? '' : '0px';
  }, FOLD_MS + 40);
}

/* ---- UI 동기화 ---- */
function syncUI(light){
  /* light = 규격 조작 중 — 숫자·금액만 맞추고 무거운 DOM 재조립은 손 뗀 뒤로 미룹니다 */
  /* 레일등 ㄷ자(3면)는 짧은 변 2,000mm 이상에서만 — 줄어들었으면 먼저 되돌린다.
     직접 입력칸 타이핑 중(dimDraft)에는 중간값이 확정 규격이 아니므로 해제·자동판정을 미룬다 (#4362) */
  if (!dimDraft){
    guardRailU(false);
    /* 라인타공 면 내부 2,100mm 이상이면 레일등 필수 */
    enforceLightRule();
    /* 저층 특주(≤1,850mm) — 중앙등 1구 고정 */
    applyLowCeilRule();
  }
  syncPhotoOutHinge();

  panel.querySelectorAll('[data-group]').forEach(b => {
    const on = state[b.dataset.group] === b.dataset.value;
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.classList.toggle('on', on);
  });
  /* 배치도·안내문도 현재 선택을 따라갑니다 */
  if (!light) panel.querySelectorAll('[data-plan]').forEach(el => { el.innerHTML = miniPlan(el.dataset.plan); });
  /* 시창 없음이면 '시창 위치' 선택을 끕니다 */
  const winOff = state.window === 'none';
  const winPlan = panel.querySelector('.pos-block [data-plan="win"]');
  if (winPlan){
    const blk = winPlan.closest('.pos-block');
    blk.classList.toggle('is-off', winOff);
    blk.setAttribute('aria-disabled', winOff ? 'true' : 'false');
    blk.querySelectorAll('[data-group="winPos"]').forEach(b => {
      b.disabled = winOff;
      b.setAttribute('aria-disabled', winOff ? 'true' : 'false');
      b.setAttribute('tabindex', winOff ? '-1' : '0');
    });
  }
  panel.querySelectorAll('[data-posnote]').forEach(el => {
    el.textContent = el.dataset.posnote === 'slat'
      ? '시창과 같은 벽이 되면 시창이 옆 벽으로 이동합니다.'
      : (winOff
          ? '시창 없음 — 시창을 고르면 위치를 정할 수 있습니다.'
          : '타공판과 같은 벽이 되면 타공판이 옆 벽으로 이동합니다.');
  });
  const lockRail = railRequired();
  const lowC = lowCeilOn();
  const lightTag = $('#lightSecTag');
  if (lightTag) lightTag.textContent = lowC ? '기본 포함 · 1구 스위치' : '기본 포함 · 2구 스위치';
  panel.querySelectorAll('[data-group="light"]').forEach(b => {
    const isSlim = b.dataset.value === 'slim1';
    /* 저층 공간 — 원형 직부등 1구 칩 하나만 선택 상태로 보여 주고, 상부 매립(COB·레일등·레일등 ㄷ자) 칩은 숨긴다 */
    b.hidden = isSlim ? !lowC : lowC;
    const lock = isSlim ? lowC : ((lockRail && b.dataset.value !== 'rail' && b.dataset.value !== 'rail_u') || lowC);
    b.disabled = lock;
    b.setAttribute('aria-disabled', lock ? 'true' : 'false');
    if (lowC) b.title = LOW_CEIL_MSG; else b.removeAttribute('title');
  });
  syncCenNote();
  syncToneUI();
  const moodK = state.ledTemp === '6500' ? '주광색 6500K · 환한 낮' : '주백색 4000K · 아늑한 밤';
  if ($('#lightNote')) $('#lightNote').textContent = lowC
    ? LOW_CEIL_MSG
    : (lockRail
        ? '라인타공 면 내부 ' + fmt(slatLineLen()) + 'mm(2,100mm 이상)은 레일등(천장 트랙)으로 시공합니다. COB 매립등은 이 규격에서 선택할 수 없습니다.'
        : (state.light === 'rail'
            ? '레일등을 선택하셨습니다. 현재 조명 무드 ' + moodK + ' · COB 매립등 2구로 바꾸실 수 있습니다.'
            : (state.light === 'rail_u'
                ? '레일등 ㄷ자 — 문 쪽을 뺀 좌·뒤·우 3면에 벽 안쪽면 400mm 이격으로 3줄을 깝니다. ㄱ자 코너 2개 · 스팟 '+railUPlan().heads+'개 + 중앙등 1구 · ' + moodK + '.'
                : 'COB 매립등 2구를 시공합니다. 조명 무드 ' + moodK + ' · 원하시면 레일등으로 바꾸실 수 있습니다.')));
  syncPresetUI();
  const swAc = $('#swAc');
  if (swAc) swAc.setAttribute('aria-checked', state.ac ? 'true' : 'false');

  const slW = $('#slW'), slD = $('#slD');
  /* 슬라이더 범위도 등급 최소 규격을 따른다 — 등급을 바꾸면 그 등급 아래로는 못 내려간다
     (계약 특주 치수가 더 작으면 그 축만 그 값까지 내려가게) */
  const mn = modelMin();
  const loW = dimLo('w'), loD = dimLo('d');
  if (slW){
    if (+slW.min !== loW) slW.min = loW;
    if (+slW.max !== MAX_DIM) slW.max = MAX_DIM;
    if (document.activeElement !== slW) slW.value = state.w;
  }
  if (slD){
    if (+slD.min !== loD) slD.min = loD;
    if (+slD.max !== MAX_DIM) slD.max = MAX_DIM;
    if (document.activeElement !== slD) slD.value = state.d;
  }
  /* 직접 입력칸 — 슬라이더와 같은 값을 보여 준다(입력 중에는 건드리지 않는다) */
  const inW = $('#inW'), inD = $('#inD');
  if (inW){
    if (+inW.min !== loW) inW.min = loW;
    inW.max = MAX_DIM;
    if (document.activeElement !== inW) inW.value = state.w;
  }
  if (inD){
    if (+inD.min !== loD) inD.min = loD;
    inD.max = MAX_DIM;
    if (document.activeElement !== inD) inD.value = state.d;
  }
  /* − / + 버튼도 최소·최대 규격에서 비활성 */
  panel.querySelectorAll('[data-dim-step]').forEach(b => {
    const axis = b.dataset.dimStep, dir = +b.dataset.stepDir;
    const lo = axis === 'w' ? loW : loD;
    const cur = axis === 'w' ? state.w : state.d;
    b.disabled = dir < 0 ? cur <= lo : cur >= MAX_DIM;
  });
  if ($('#sizeNote')){
    const custom = isCustomDims();
    $('#sizeNote').innerHTML = `<b>${modelName()}</b> 최소 규격 외경 <b>${fmt(mn.w)} × ${fmt(mn.d)}</b> · 가로·세로 <b>10cm</b>마다 금액이 달라집니다 · 드럼은 별도 상담`
      + (custom ? ` · <b>계약 특주 치수 ${dimText()}</b> 그대로 표시(금액은 등급 최소 규격 기준)` : '');
  }
  if ($('#splitNote')){
    $('#splitNote').textContent = `지금 규격에서 10cm 키울 때 — ${PSP.splitText(GRADE_KEY[state.model] || 'value', state.w, state.d)}`;
  }
  /* 시창 위치 블록 — 시창이 '없음'이면 접고, 종류를 고르면 부드럽게 펼침 */
  const winFold = panel.querySelector('[data-fold="win"]');
  if (winFold && !light) foldTo(winFold, state.window !== 'none');
  /* 여닫이창 안내 — "창을 열어 공기를 바꿀 수 있다"는 사실만 긍정적으로 (금지어 사용 안 함) */
  const winNote = $('#winNote');
  if (winNote){
    const isCasement = state.window === 'casement';
    winNote.hidden = !isCasement;
    winNote.textContent = isCasement
      ? '직접 열고 닫아 바깥 공기를 들일 수 있어요. 연주 중에는 닫아 두고, 쉬는 사이 잠깐 열어 공기를 바꾸는 창입니다.'
      : '';
  }
  /* 천장 분할 안내 — 슬라이더로 2,400 → 2,500을 넘기는 순간 이유가 같이 보이게 */
  syncSplitAlert();
  const innerN = $('#innerNote');
  if (innerN){
    const inn = innerDims();
    innerN.innerHTML = `벽 두께는 안쪽으로 들어갑니다 — 실제 내경 <b>${fmt(inn.w)} × ${fmt(inn.d)}</b>`;
  }
  const badgeDim = $('#badgeDim');
  if (badgeDim) badgeDim.textContent = dimText();

  const dtBtn = $('#doorToggle');
  if (dtBtn){
    dtBtn.setAttribute('aria-pressed', state.open ? 'true' : 'false');
    dtBtn.textContent = state.open ? '문 닫기' : '문 열기';
  }
  if ($('#badgeModel')) $('#badgeModel').textContent = modelName();
  if ($('#smModel')) $('#smModel').textContent = modelName();
  if ($('#modelUse')){
    const md = MODELS.find(m => m.id === state.model);
    $('#modelUse').innerHTML = md
      ? `<b>${md.name} · ${md.door}</b><span>${md.use}</span>`
      : '';
  }
  if ($('#badgeDim')) $('#badgeDim').textContent = dimText();
  if ($('#smDim')) $('#smDim').textContent = dimText();

  /* 사양 요약 — 규격 조작 중(light)에도 지금 숫자로 맞춥니다. 예전에는 손을 뗀 뒤에만
     다시 그려서, 상단 금액·패널 규격은 새 값인데 사양 요약만 예전 규격으로 남았습니다 (#4063-1). */
  {
    const rows = specRows();
    const changed = rows.filter(r => r.chg).length;
    if ($('#sumCount')) $('#sumCount').textContent = changed ? `${changed}개 변경` : '기본 사양';
    if ($('#sumList')) $('#sumList').innerHTML = rows.map(r => `
    <div class="sum-row"><dt>${r.k}</dt><dd>
      <span class="chip">${r.chip ? `<i style="background:${r.chip}"></i>` : ''}${r.v}</span>
      ${r.sub ? `<span style="color:var(--muted);font-weight:600;font-size:11.5px">${r.sub}</span>` : ''}
      ${r.chg ? '<span class="chg">선택</span>' : ''}
    </dd></div>`).join('');
  }

  syncEstimate();
  syncAcoustic();
  syncFooterFlow();
  /* 슬라이더 드래그 중(light)에는 별도 상담 배지를 매 프레임 다시 그리지 않고, 손을 뗀 뒤 한 번에 맞춥니다 */
  if (!light) syncConsultUI();

  if (!light){
    updateLegend();
    updateToneHint();
    updateSpecText();
    syncAccValues();
    syncStyleTrims();
    syncCtaLinks();
    labUpdateCard();
  }
  /* 사양이 바뀌면 공유 주소·공유 요약도 따라갑니다(주소는 0.4초 묶어서) — 주소창 복사도 같은 화면 */
  syncShareSummary();
  shareUrlSoon();
}

/* ---- 색 무드(프리셋) 선택 상태 — 2026-12-30: 선택/커스텀을 분명하게 ----
   4가지 무드는 '색'의 조합이라 아트보드·라인타공·마루 색으로 비교합니다(조명 기구·투톤 하단 색은 무드가 분리).
   어느 무드와도 다르면 지금 조합이 '커스텀 무드'임을 한 줄로 분명히 알립니다. */
const PRESET_MATCH_KEYS = ['artboard','slat','floor'];
function presetMatchNow(){
  return PRESETS.find(p => PRESET_MATCH_KEYS.every(k => state[k] === p.set[k])) || null;
}
function syncPresetUI(){
  const cur = presetMatchNow();
  panel.querySelectorAll('[data-preset]').forEach(b => {
    const p = PRESETS.find(x => x.id === b.dataset.preset);
    const on = !!(cur && p && cur.id === p.id);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  const st = $('#moodState');
  if (st){
    st.dataset.match = cur ? cur.id : 'custom';
    st.innerHTML = cur
      ? `<i class="ms-dot" aria-hidden="true"></i><span><b>${cur.label}</b> 무드로 선택되어 있습니다</span>`
      : `<i class="ms-dot" aria-hidden="true"></i><span><b>커스텀 무드</b> · 지금 고른 색은 4가지 무드에 없는 직접 조합입니다</span>`;
  }
}

/* ---- 2단 투톤 · 조명 2구 스위치 UI 동기화 (2026-12-26) ---- */
function syncToneUI(){
  const tone = state.tone || 'off';
  const tsT = toneSplitNow();
  /* 02 투톤·03 시그니처 색 조합 — 트림을 고르면 '세부 커스텀 더 보기'를 열지 않아도 바로 보이게 (2026-12-30) */
  const tPair = $('#tonePair');
  if (tPair) tPair.hidden = tone === 'off';
  const artSec = panel.querySelector('section[data-seckey="artboard"]');
  if (artSec) artSec.hidden = tone !== 'off';      /* 투톤·시그니처에서는 위 색 조합 블록이 상단 색을 겸합니다(중복 0) */
  const tw = $('#toneLowWrap');
  if (tw) tw.hidden = tone !== 'art';
  const tsw = $('#toneSlatWrap');
  if (tsw) tsw.hidden = tone !== 'slat';
  const pairTitle = $('#tonePairTitle'), pairSub = $('#tonePairSub');
  if (pairTitle) pairTitle.textContent = tone === 'slat' ? '시그니처 색 조합' : '투톤 색 조합';
  if (pairSub) pairSub.textContent = tone === 'slat' ? '상단 6색 · 하단 세로결 5색' : '상단 6색 · 하단 6색';
  const topSub = $('#toneTopSub');
  if (topSub) topSub.textContent = `위 ${fmt(tsT.high)}mm`;
  const tLowSub = $('#toneLowSub');
  if (tLowSub) tLowSub.textContent = fmt(tsT.low) + 'mm 아래를 채우는 아랫장';
  const tSlatSub = $('#toneSlatSub');
  if (tSlatSub) tSlatSub.textContent = fmt(tsT.low) + 'mm 아래 세로결 · 시공 5색';
  const pairNote = $('#tonePairNote');
  if (pairNote){
    pairNote.textContent = tone === 'slat'
      ? `위 상단 아트보드 색을 누르면 어울리는 세로결 색으로 바로 맞춰집니다. 아래 5색(001·002·004·007·008)은 따로 골라 섞어도 됩니다.`
      : `위 상단 아트보드 색을 누르면 어울리는 하단 색으로 바로 맞춰집니다. 하단은 6색 안에서 따로 골라 섞어도 됩니다.`;
  }
  const artNote = $('#artNote'), artTag = $('#artTag');
  if (artTag) artTag.textContent = '3면 · 6색';
  if (artNote) artNote.textContent = '실제 멜란지 흡음 펠트 6색입니다. 연베이지가 기본이고, 이 색을 고르면 부스 전체 몰딩(화이트·메이플·블랙)이 함께 맞춰집니다.';
  const lowTitle = $('#toneLowTitle');
  if (lowTitle) lowTitle.textContent = '하단 아트보드 색';

  const slatTitle = $('#slatSecTitle'), slatTag = $('#slatTag'), slatNote = $('#slatNote'), slatPosWrap = $('#slatPosWrap');
  if (slatTitle) slatTitle.textContent = tone === 'slat' ? '세로결 라인타공' : '라인타공 포인트';
  if (slatTag) slatTag.textContent = tone === 'slat' ? '5종 · 같은 색·결' : '1면 · 8종';
  /* 포인트 1면 라인타공은 세 트림 모두 항상 들어가므로 위치 선택을 계속 쓸 수 있습니다 */
  if (slatPosWrap) slatPosWrap.hidden = false;
  if (slatNote) slatNote.textContent = tone === 'slat'
    ? `RG-LT3203 세로결 라인타공 5종 — 001 내추럴 오크 · 002 미디엄 월넛 · 004 화이트워시 · 007 애쉬 오크 · 008 다크 월넛. 포인트 1면은 풀 라인타공, 나머지 3면은 하단 ${fmt(tsT.low)}mm${tsT.standard ? '(790 재단)' : ''} 세로결로 같은 색·결을 씁니다.`
    : (tone === 'art'
        ? `포인트 1면은 라인타공 8종 그대로이고, 나머지 3면만 상·하 투톤(하단 ${fmt(tsT.low)} / 상단 ${fmt(tsT.high)})입니다. 이 색을 고르면 포인트 1면 라인타공과 몰딩 색이 함께 맞춰집니다.`
        : 'RG-LT3203 라인타공 8종. 선 사이로는 검정 흡음 펠트가 보입니다. 라인타공을 고르면 부스 전체 상하부·기둥 몰딩도 그 색에 맞춘 화이트·메이플·블랙으로 함께 바뀝니다.');
  panel.querySelectorAll('#slatRow .csw').forEach(b => {
    const okSl = TONE_SLAT.indexOf(b.dataset.value) >= 0;
    const dis = tone === 'slat' && !okSl;
    b.disabled = dis;
    b.setAttribute('aria-disabled', dis ? 'true' : 'false');
    const label = (SLAT.find(x => x.v === b.dataset.value) || {}).label || '';
    b.title = (b.dataset.code ? b.dataset.code + ' ' : '') + label;
  });
  const slat2Btn = panel.querySelector('[data-opt-toggle="slat2"]');
  if (slat2Btn){
    const dis = tone !== 'off';
    slat2Btn.disabled = dis;
    slat2Btn.setAttribute('aria-disabled', dis ? 'true' : 'false');
    const row = slat2Btn.closest('.opt-row');
    if (row) row.classList.toggle('is-off', dis);
    const sub = panel.querySelector('[data-opt-sub="slat2"]');
    if (sub) sub.textContent = dis ? '투톤·시그니처 트림에서는 포인트 1면 외 추가 면이 없습니다' : '기본 1면에 한 면 더 · 몰딩 색 자동';
  }
  const ln = $('#lampNote');
  const lowC2 = lowCeilOn();
  const moodWord = lampMoodWord(), swW = lampSwitchWord();
  /* 저층 공간 — 조명 장면(전체 ON·COB 무드) 칩은 숨기고 원형 직부등 1구 고정 안내만 남긴다 (#4449) */
  const lampSeg = $('#lampSeg');
  if (lampSeg) lampSeg.hidden = lowC2;
  const lampHead = $('#lampHeadSub');
  if (lampHead) lampHead.textContent = lowC2 ? '원형 직부등 1구 고정 · 1구 스위치' : `전체 ON / 중앙등만 / ${moodWord}`;
  panel.querySelectorAll('#lampSeg [data-group="lampMode"]').forEach(b => {
    const dis = lowC2 && b.dataset.value !== 'center';
    b.disabled = dis;
    b.setAttribute('aria-disabled', dis ? 'true' : 'false');
    if (dis) b.title = LOW_CEIL_MSG; else b.removeAttribute('title');
    /* 조명 장면 3번째 버튼 — 지금 조명 기구에 맞춰 '레일등만' / 'COB 무드만' (2026-12-30) */
    if (b.dataset.value === 'cob' && b.textContent !== moodWord) b.textContent = moodWord;
  });
  if (ln){
    const lm = lampModeNow();
    const eun = josaEun(swW);
    ln.textContent = lowC2
      ? LOW_CEIL_MSG
      : (lm === 'all'
          ? `두 스위치 모두 켜짐 — 중앙등 1구 + ${swW}`
          : (lm === 'center'
              ? `중앙등 1구만 켜짐 — ${swW}${eun} 꺼짐`
              : `${lampIsRail() ? '레일등만' : '매립등만'} 켜짐 — 중앙등은 꺼짐`));
  }
}

/* ---- 실시간 금액 표시 — 상단 요약(3D 아래 헤더)과 하단 바에 같은 문자열을 넣습니다 ----
   사이즈 슬라이더 드래그(input)·옵션·등급·운송 변경 모두 syncUI → syncEstimate 한 길로
   들어오므로 두 곳이 1원도 어긋나지 않습니다. 값이 바뀌면 상단 카드가 잠깐 강조됩니다. */
let lastLivePrice = '';
function setLivePrice(won){
  const top = $('#topPrice');
  const foot = $('#footPrice');
  if (top && top.textContent !== won) top.textContent = won;
  if (foot && foot.textContent !== won) foot.textContent = won;
  if (!won || won === lastLivePrice) return;
  const first = lastLivePrice === '';
  lastLivePrice = won;
  if (first) return;
  const box = $('#nowEst');
  if (!box) return;
  box.classList.add('bump');
  clearTimeout(setLivePrice._t);
  setLivePrice._t = setTimeout(() => { const el = $('#nowEst'); if (el) el.classList.remove('bump'); }, 620);
}

/* ---- 지금 고른 사양 한눈에 보기 ----
   견적 박스(quotePick)와 견적 신청 창(#msum)이 같은 재료를 씁니다.
   등급·규격·내경 → 추가 옵션 → 색·마감 → 운송 → 총액 순서로, 견적 신청 직전까지
   견적서와 같은 읽기 순서를 유지합니다. (2026-12-08 대기업급 UX 점검) */
function pickGroups(est){
  est = est || estimate();
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat), f = pick(FLOOR, state.floor);
  return {
    est,
    opts: est.items.map(i => ({ tx:i.label, add:i.amount })),
    colors: [
      { tx:`아트보드 ${a.label}`, hex:a.hex },
      { tx:`라인타공 ${s.label}${slatFaces() > 1 ? ' · 2면' : ''}`, hex:s.hex },
      { tx:`마루 ${f.label}`, hex:f.hex }
    ]
  };
}
let lastPickHTML = '', lastSumHTML = '';
function syncPick(est){
  const el = $('#quotePick');
  if (!el) return;
  const g = pickGroups(est);
  const inn = innerDims();
  const parts = [`<span class="qp qp-key">${modelName()} ${dimText()}</span>`,
                 `<span class="qp qp-in">내경 ${fmt(inn.w)} × ${fmt(inn.d)}</span>`];
  g.opts.forEach(o => parts.push(`<span class="qp qp-add">${o.tx}<i>${signedWon(o.add)}</i></span>`));
  if (!g.opts.length) parts.push('<span class="qp qp-none">추가 옵션 없음</span>');
  parts.push(`<span class="qp qp-ship">운송 ${g.est.shipLabel}<i>${g.est.ship ? '+' + fmt(g.est.ship) : '무료'}</i></span>`);
  consultItems().forEach(i => parts.push(`<span class="qp qp-consult">${CONSULT_BADGE_HTML}${escHtml(i.label)}</span>`));
  const html = `<div class="qp-h">지금 고른 사양<em>${g.est.items.length ? '옵션 ' + g.est.items.length + '개' : ''}</em></div>`
    + `<div class="qp-list">${parts.join('')}</div>`;
  if (html !== lastPickHTML){ el.innerHTML = html; lastPickHTML = html; }
}
function syncSpecSummary(est){
  const el = $('#msum');
  if (!el) return;
  const g = pickGroups(est);
  const inn = innerDims();
  const optChips = g.opts.map(o => `<span class="ms-c">${o.tx}<i>${signedWon(o.add)}원</i></span>`).join('')
    || '<span class="ms-c ms-none">추가 옵션 없음</span>';
  const colorChips = g.colors.map(c => `<span class="ms-c">${c.hex ? `<i class="ms-sw" style="background:${c.hex}"></i>` : ''}${c.tx}</span>`).join('');
  const ci = consultItems();
  const consultRow = ci.length
    ? `<div class="ms-row"><span class="ms-k">별도 상담</span><div class="ms-chips">${ci.map(i => `<span class="ms-c ms-consult">${CONSULT_BADGE_HTML}${escHtml(i.label)} · ${escHtml(i.tx)}</span>`).join('')}</div></div>`
    : '';
  const html = `
    <div class="ms-row"><span class="ms-k">등급 · 규격</span><b>${modelName()} · ${dimText()}</b><em>내경 ${fmt(inn.w)} × ${fmt(inn.d)}</em></div>
    <div class="ms-row"><span class="ms-k">추가 옵션</span><div class="ms-chips">${optChips}</div></div>
    <div class="ms-row"><span class="ms-k">색 · 마감</span><div class="ms-chips">${colorChips}</div></div>
    <div class="ms-row"><span class="ms-k">운송</span><b>${g.est.shipLabel}</b><em>${g.est.ship ? '+' + fmt(g.est.ship) + '원' : '무료'}</em></div>
    ${consultRow}
    <div class="ms-total"><span>합계 · 부가세 포함</span><b>${fmt(g.est.total)}원</b></div>`;
  if (html !== lastSumHTML){ el.innerHTML = html; lastSumHTML = html; }
}

/* 하단 총액 아래 한 줄 — 등급 카드의 기본가(부스 본체)와 총액이 달라 보이는 이유를 그 자리에서 설명합니다 (2027-01-01).
   예: 창호 1200×800 (+35만) 포함 · 창호 1200×800 외 1개 (+38만) 포함
   · 항목이 여러 개면 첫 항목 + '외 N개' + 옵션 합계로 줄입니다. 운송비가 있으면 같은 줄 끝에 붙입니다.
   · 옵션이 없으면 null → 그 줄을 숨깁니다(카드 가격 = 총액). */
function footDiffInfo(est){
  const items = (est && est.items) || [];
  if (!items.length) return null;
  const first = items[0];
  const nm = String(first.label || '').replace(/^시창\s+/, '창호 ');
  const amt = est.optSum || 0;
  const amtTx = (amt % 10000 === 0) ? `+${fmt(amt / 10000)}만` : `+${fmt(amt)}원`;
  const head = items.length > 1 ? `${nm} 외 ${items.length - 1}개` : nm;
  const shipTx = est.ship ? ` · 운송 +${fmt(Math.round(est.ship / 10000))}만` : '';
  return `${head} (${amtTx}) 포함${shipTx}`;
}

/* ---- 실시간 기본 정가 · 옵션 배지 · 등급 카드 상태 ---- */
function syncEstimate(){
  const est = estimate();
  const total = est.total;
  const won = `${fmt(total)}원`;

  /* 등급 카드 — 고객이 지금 고른 w × d 기준 금액으로 실시간 비교 */
  const curW = state.w, curD = state.d;
  const curSize = `${fmt(curW)} × ${fmt(curD)}`;
  panel.querySelectorAll('[data-grade]').forEach(b => {
    const id = b.dataset.grade;
    const m = MODELS.find(x => x.id === id);
    if (!m) return;
    b.setAttribute('aria-pressed', state.model === id ? 'true' : 'false');
    b.setAttribute('data-grade-size', curW + 'x' + curD);
    /* 2026-12-27 — 규격 라벨은 '등급 최소 규격' 고정이 아니라 **이 금액을 계산한 규격**을 보여 준다.
       라벨이 1,500×1,800 에 멈춘 채 금액만 지금 규격(4,000×1,800 = 4,858,000원)으로 바뀌어,
       '슈퍼싱글 1,500×1,800 = 4,858,000원' 처럼 읽히던 것을 막습니다.
       금액은 등급 최소보다 작은 축을 최소로 올린 규격(clampDims)으로 계산되고, 그 등급을 누르면 fitDims 로
       바로 그 규격이 됩니다 — 라벨과 금액이 같은 규격을 가리킵니다. */
    const gk = GRADE_KEY[id] || 'value';
    const gd = PSP.clampDims(gk, curW, curD);
    /* 계약 특주 치수(등급 최소 미만)로 열린 경우 — 지금 고른 등급 카드는 실제 계약 치수를 그대로 적고,
       금액은 기존 단가 규칙(등급 최소 규격 기준) 그대로임을 한 줄로 밝혀 둡니다. */
    const customSelf = (state.model === id) && isCustomDims();
    const sz = b.querySelector('.trim-size');
    if (sz) sz.textContent = customSelf ? curSize : `${fmt(gd.w)} × ${fmt(gd.d)}`;
    const pr = b.querySelector('[data-grade-price]');
    if (pr) pr.textContent = `${fmt(boothBasePrice(gk, { w: gd.w, d: gd.d, h: PRICE_H }))}원`;
    /* 최소 제작 규격보다 작으면 그 규격 기준가 안내, 아니면 지금 사이즈 기준임을 표기 */
    const note = b.querySelector('[data-grade-note]');
    if (note){
      const mn = PS_MIN[GRADE_KEY[id]];
      if (customSelf){
        note.textContent = '계약 특주 치수 그대로 · 금액은 등급 최소 규격 기준';
        note.classList.add('is-min');
      } else if (mn && (curW < mn.w || curD < mn.d)){
        /* 고객이 지금 고른 사이즈로는 이 등급을 만들 수 없습니다 —
           바로 위 줄이 그 등급의 규격을 이미 보여 주므로 숫자를 또 읽지 않게 짧게 안내합니다. */
        note.textContent = '이 규격부터 제작 · 선택하면 맞춰집니다';
        note.classList.add('is-min');
      } else {
        /* 2026-12-27 A안 미니멀 — '지금 2,400×3,000 기준' 같은 반복 문구는 걷어냅니다.
           바로 위 가격이 지금 규격으로 실시간 계산된 금액입니다. */
        note.textContent = '';
        note.classList.remove('is-min');
      }
    }
  });

  /* 개별 옵션 배지 */
  panel.querySelectorAll('[data-opt-price]').forEach(el => {
    const k = el.dataset.optPrice;
    const dim = { w: state.w, d: state.d };
    if (k === 'door'){
      el.textContent = state.model === 'ss' ? `+${fmt(OPT_PRICE.door)}원` : '플러스·더블 기본';
      return;
    }
    if (k === 'floorvib'){
      el.textContent = state.model === 'db' ? `+${fmt(floorvibAmount(dim))}원` : '더블 전용';
      return;
    }
    if (k === 'slat'){
      el.textContent = `+${fmt(OPT_PRICE.slat)}원`;
      return;
    }
    const v = OPT_PRICE[k] || 0;
    el.textContent = v ? `+${fmt(v)}원` : '기본 포함';
  });
  panel.querySelectorAll('[data-win-price]').forEach(el => {
    const k = WIN_OPT[el.dataset.winPrice] || '';
    el.textContent = k ? `+${fmt(OPT_PRICE[k])}원` : '기본';
  });
  panel.querySelectorAll('[data-proj-price]').forEach(el => {
    const v = el.dataset.projPrice;
    el.textContent = v === 'none' ? '기본' : `+${fmt(OPT_PRICE[projectPriceKey(v)])}원`;
  });

  /* 토글 스위치 상태 — optRow 로 만든 스위치는 다섯 개입니다.
     project·railu 가 빠져 있어서, 켜면 금액은 오르는데 스위치는 꺼진 모양 그대로였습니다
     (한 번 더 누르면 꺼져서 같은 자리에서 켜짐/꺼짐이 반복됨). 2026-12-09 수정. */
  const sw = {
    flame: !!state.flame,
    slat2: slatFaces() > 1,
    railu: state.light === 'rail_u',
    floorvib: !!state.floorvib
  };
  Object.keys(sw).forEach(k => {
    const b = panel.querySelector(`[data-opt-toggle="${k}"]`);
    if (!b) return;
    b.setAttribute('aria-checked', sw[k] ? 'true' : 'false');
    b.setAttribute('aria-disabled', (k === 'floorvib' && state.model !== 'db') ? 'true' : 'false');
  });
  /* 레일등 ㄷ자 — 짧은 변 2,000mm 미만 또는 저층 공간(≤1,850)이면 옵션 줄을 잠그고 이유를 부제에 적는다 */
  const railuOff = lowCeilOn() || !railUAllowed();
  const railuRow = panel.querySelector('[data-opt-toggle="railu"]');
  if (railuRow){
    railuRow.setAttribute('aria-disabled', railuOff ? 'true' : 'false');
    const rowEl = railuRow.closest('.opt-row');
    if (rowEl) rowEl.classList.toggle('is-off', railuOff);
    const subEl = panel.querySelector('[data-opt-sub="railu"]');
    if (subEl) subEl.textContent = lowCeilOn()
      ? '저층 공간(외고 1,850㎜ 이하) 선택 불가 · 원형 직부등 1구 고정'
      : (railuOff ? '짧은 변 2,000mm 이상부터 · 벽 안쪽 400 이격' : '문 쪽 제외 3면 · 벽 안쪽 400 이격');
  }

  /* 운송 구간 */
  panel.querySelectorAll('[data-ship]').forEach(b => {
    const s = SHIP.find(x => x.v === b.dataset.ship);
    b.setAttribute('aria-pressed', state.ship === b.dataset.ship ? 'true' : 'false');
    const pr = b.querySelector('em');
    if (pr && s) pr.textContent = s.add ? `+${fmt(Math.round(s.add / 10000))}만` : '무료';
  });

  /* 건적 내역 카드 */
  const nest = $('#estList');
  if (nest){
    const row = (label, amount, sub) => `<div class="est-row"><dt>${label}${sub ? `<span>${sub}</span>` : ''}</dt><dd>${amount === 0 ? '무료' : `${amount < 0 ? '−' : ''}${fmt(Math.abs(amount))}원`}</dd></div>`;
    nest.innerHTML = row(`부스 기본 <b>${modelName()}</b>`, est.base, `${dimText()} mm · VAT 포함`)
      + est.items.map(i => row(i.label, i.amount)).join('')
      + row(`운송 <b>${est.shipLabel}</b>`, est.ship, est.ship ? '' : '김포 출발 · 편도 기준')
      + `<div class="est-row total"><dt>합계 <span>부가세 포함</span></dt><dd>${won}</dd></div>`;
  }
  const monthly = Math.round(total / 36 / 1000) * 1000;
  if ($('#estMonth')) $('#estMonth').innerHTML = `36개월 할부 시 월 약 ${fmt(monthly)}원 <span class="nw">· 카드사 조건에 따라 달라집니다</span>`;

  /* 하단 견적 바 + 상단 요약 — 같은 문자열을 한 번에 넣어 1원도 어긋나지 않게
     2026-12-26 — "부스 8,500,000 · 옵션 2개 +470,000 · 운송 무료"처럼 항목·금액 사이를
     띄어 읽기 좋게. (768~900 에서 display:flex 가 공백을 먹어 '부스8,500,000·…'처럼 붙던 것도 함께 고침) */
  setLivePrice(won);
  /* 2027-01-01 — 하단 총액 바로 아래 차이 내역 1줄 (창호 1200×800 (+35만) 포함) */
  const footDiff = $('#footDiff');
  if (footDiff){
    const info = footDiffInfo(est);
    if (info){
      if (footDiff.textContent !== info) footDiff.textContent = info;
      if (footDiff.hidden) footDiff.hidden = false;
    } else if (!footDiff.hidden){
      footDiff.hidden = true; footDiff.textContent = '';
    }
  }
  const split = $('#footSplit');
  if (split){
    const pfs = (k, v) => `<span class="pfs"><span class="pfs-k">${k}</span>${v != null ? ` <b>${v}</b>` : ''}</span>`;
    const sep = ' <span class="pfs-sep" aria-hidden="true">·</span> ';
    split.innerHTML = pfs('부스', fmt(est.base))
      + sep + (est.optSum ? pfs(`옵션 ${est.items.length}개`, signedWon(est.optSum)) : pfs('옵션 없음'))
      + sep + pfs('운송', est.ship ? '+' + fmt(est.ship) : '무료');
  }
  /* 견적 박스 안 "지금 고른 사양" · 견적 신청 창 요약 */
  syncPick(est);
  syncSpecSummary(est);

  /* 4기둥 04 견적 — 고를 때마다 상담 문장이 실시간으로 완성됩니다 (선택 즉시 반영) */
  const ql = $('#quoteLine');
  if (ql){
    const st = currentStyleTrim();
    const optTx = est.items.length ? `옵션 ${est.items.length}개 ${signedWon(est.optSum)}` : '추가 옵션 없음';
    const shipTx = est.ship ? `${est.shipLabel} +${fmt(est.ship)}` : '수도권 무료';
    const html = `<span class="ql-lead">지금 고른 사양</span><b>${modelName()} ${dimText()}</b> · ${st ? st.name : '세부 커스텀'} · ${optTx} · 운송 ${shipTx}<span class="ql-end">이 사양 그대로 견적 상담으로 이어집니다.</span>`;
    if (ql.innerHTML !== html) ql.innerHTML = html;
  }

  /* 견적 박스 */
  if ($('#quoteAmt')) $('#quoteAmt').innerHTML = `${won} <span class="won">VAT 포함</span>`;
  /* 2026-12-31 — "사다리차·바닥"이 줄 첫머리로 떨어지지 않게 현장 조건 구를 통째로(.nw) */
  if ($('#quoteNote')) $('#quoteNote').innerHTML =
    `운송은 선택한 지역 기준입니다. <span class="nw">사다리차·바닥 방진·특수 치수</span>처럼 현장에서만 정해지는 조건만 상담으로 확정합니다.`;
  /* 1,500만 원 이상 — 분리 계약 안내 한 줄 (막지 않고 안내만) */
  const bigNote = $('#bigNote');
  if (bigNote) bigNote.hidden = !(Number(total) >= BIG_CONTRACT_MIN);

  syncPayZone(est);
}


/* ---- 룸 어쿠스틱 UI 동기화 (용도·트림 설명·추천 배지·수량) ---- */
function syncAcoustic(){
  if (!panel || !ROOM_ACOUSTIC) return;
  const a = state.acoustic;
  const use = acUseInfo();
  panel.querySelectorAll('[data-ac-use]').forEach(b => {
    const on = b.dataset.acUse === a.use;
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.classList.toggle('on', on);
  });
  panel.querySelectorAll('[data-ac-pkg]').forEach(b => {
    const p = b.dataset.acPkg;
    b.setAttribute('aria-pressed', a.pkg === p ? 'true' : 'false');
    const comp = b.querySelector('[data-ac-comp]');
    if (comp) comp.textContent = acPackComposition(p);
    const badge = b.querySelector('.ac-badge');
    if (badge) badge.classList.toggle('on', ACOUSTIC_REC[a.use] === p);
  });
  if ($('#acUseDesc')){
    $('#acUseDesc').innerHTML = `<b>${use.label}</b> 추천은 <b>${AC_PKG_LABEL[ACOUSTIC_REC[a.use]]}</b>. ${use.desc}`;
  }
  if ($('#acCustom')) $('#acCustom').hidden = a.pkg !== 'custom';
  panel.querySelectorAll('[data-ac-bass]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.acBass === acCounts().bass ? 'true' : 'false'));
  panel.querySelectorAll('[data-ac-diff]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.acDiff === acCounts().diff ? 'true' : 'false'));
  panel.querySelectorAll('[data-ac-cloud]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.acCloud === acCounts().cloud ? 'true' : 'false'));
  if ($('#acNote')) $('#acNote').textContent = acNoteText();
  if ($('#acView3d')) $('#acView3d').hidden = !acActive();
  const v = $('#xsecAcVal');
  if (v){
    const svTx = acActive() ? `${acUseInfo().label.split(' ')[0]} · ${AC_PKG_LABEL[state.acoustic.pkg]}` : '기본';
    v.innerHTML = `<span class="sv-tx">${escHtml(svTx)}</span>` + (acActive() ? ' ' + CONSULT_BADGE_HTML : '');
  }
}
/* STEP 1 용도 클릭 안내 — 추천 조합이 바로 장착됐다는 한 줄 */
function acShowApplied(on = true){
  const el = $('#acUseApplied');
  if (!el) return;
  if (!on){ el.hidden = true; el.classList.remove('on'); return; }
  el.hidden = false;
  /* 다시 눌러도 애니메이션이 처음부터 */
  el.classList.remove('on');
  void el.offsetWidth;
  el.classList.add('on');
}
function acNoteText(){
  if (!acActive()) return '용도와 패키지를 고르면 3D 부스 안에 그대로 장착됩니다.';
  const L = acLayout();
  const msg = [];
  if (L.cloudSkip === 'room') msg.push('천장 여백이 좁아 클라우드를 비웠습니다. 상담 시 위치를 조정합니다.');
  if (L.diffSkip === 'window') msg.push('뒷벽에 시창이 있어 원목 디퓨저 자리를 비웠습니다. 상담 시 위치를 조정합니다.');
  else if (L.diffSkip === 'slat') msg.push('뒷벽이 라인타공 면이라 원목 디퓨저 자리를 비웠습니다. 상담 시 위치를 조정합니다.');
  else if (L.diffSkip === 'narrow') msg.push('뒷벽 여유 폭이 좁아 디퓨저를 비웠습니다. 상담 시 위치를 조정합니다.');
  if (L.skipped.length) msg.push(`${L.skipped.map(k => k.label).join('·')} 코너는 문·시창과 겹쳐 베이스트랩을 비웠습니다.`);
  msg.push('3D의 위치는 미리보기이고, 실제 장착 위치는 실측에서 정합니다.');
  return msg.join(' ');
}

/* ---- 원클릭 연동 — 지금 화면의 3D 조합 그대로 상담 신청서로 넘깁니다 ----
   폰(767px 이하)에서는 configurator-mobile.js 가 '상담 신청서' 링크 묶음(.pf-links)을
   옵션 스크롤 맨 아래로 옮겼다가 패널이 다시 그려질 때 되붙입니다. 그 사이에는
   문서에서 잠깐 떨어져 있어 document.querySelector('#ctaQuote') 가 null 이 되고,
   링크가 기본값(quote.html) 그대로 남아 사양이 하나도 안 넘어갔습니다(2026-12-09 검수).
   → 노드를 한 번만 찾아 기억하고, 그 노드에 계속 href 를 씁니다. */
let ctaQuoteEl = null;
function ctaQuoteNode(){
  const live = $('#ctaQuote');
  if (live) ctaQuoteEl = live;                 // 문서에 있으면 그 노드를 쓴다
  if (!ctaQuoteEl) ctaQuoteEl = document.getElementById('ctaQuote');
  return ctaQuoteEl;                            // 잠깐 떨어져 있어도 기억한 노드에 쓴다
}
/* WebGL 폴백 안내(#stageFallback)에도 지금 고른 사양·금액과 간편 견적(quote.html) 동선을 보여 준다.
   폴백 문구는 '아래 사양으로 상담해 주세요'인데 안에 사양 요약·견적 링크가 없고 전화만 있어
   홈에서 넘어온 사양(?model=ssp&w=2000&d=2000 등)이 화면에 남지 않던 문제(2026-12-29). */
function syncFallbackLinks(sp){
  const sq = document.getElementById('sfQuote');
  if (sq) sq.href = 'quote.html?' + simQueryStr(sp);
  const el = document.getElementById('sfSpec');
  if (!el) return;
  let line = '';
  try {
    if (sp && sp.w && sp.d) line = modelName() + ' · ' + specSummary(sp) + ' · ' + fmt(estimate().total) + '원 (부가세 포함)';
  } catch (e){ line = ''; }
  if (line && el.textContent !== line) el.textContent = line;
  el.hidden = !line;
}
function syncCtaLinks(){
  const sp = simSpec();
  syncSimUrl();
  syncFallbackLinks(sp);
  const q = ctaQuoteNode();
  if (!q) return;
  q.href = 'quote.html?' + simQueryStr(sp);
}
/* 폰에서 링크 묶음이 옵션 패널로 옮겨졌다가 되돌아올 때마다 다시 맞춥니다
   (configurator-mobile.js 가 옮긴 뒤 'beo:footmoved' 를 보냅니다) */
window.addEventListener('beo:footmoved', syncCtaLinks);
document.addEventListener('click', e => {
  const a = e.target && e.target.closest ? e.target.closest('#ctaQuote') : null;
  if (a) syncCtaLinks();
}, true);

/* ---- 3D 구성 → 계약금 결제 (2026-12-14) ----------
   지금 화면에서 맞춘 사양을 그대로 주문서(checkout-beta.html)로 넘깁니다.
   · 넘기는 값: 등급 · 가로×세로×높이(mm) · 옵션 이름 · 예상 총액 · 계약금(기본 트림 50%)
   · 두 길로 함께 넘겨서 어느 하나가 막혀도 복원됩니다
       sessionStorage 'beo_checkout_from_3d'  ← 썸네일까지 (같은 탭)
       URL ?from=3d&tier=…&w=…&d=…&h=…&total=…&dep=…  ← 주소만으로도 금액 복원
   · 3D 썸네일은 지금 카메라에 보이는 화면 그대로 한 장. preserveDrawingBuffer:false
     라서 render() 직후 같은 tick 안에서 toDataURL 해야 버퍼가 살아 있습니다.
     컨텍스트 손실·캡처 실패·용량 초과 때는 썸네일 없이 그대로 진행합니다. */
const CHECKOUT_KEY = 'beo_checkout_from_3d';
const CHECKOUT_FILE = 'checkout-beta.html';
/* 계약금 = 기본 트림(옵션 추가 전) 가격의 50% — 2026-12-28 · 정액(150/200/250만) 폐지.
   정본 공식은 assets/beo-pay-math.js BEO_PAY.depositOf(base) = Math.floor(base / 2).
   옵션 추가금(시그니처 트림·시창 등)이 붙어도 계약금은 오르지 않고, 잔금에만 더해진다.
   checkout-beta.html 의 depOfBase(base) 와 1원 단위까지 같은 공식입니다. */
function depositOf(base){
  if (window.BEO_PAY && window.BEO_PAY.depositOf) return window.BEO_PAY.depositOf(base);
  return Math.floor(Math.max(0, Number(base) || 0) / 2);
}

function captureStageThumb(){
  try {
    if (!renderer || !scene || !camera || !canvas) return '';
    if (!canvas.width || !canvas.height) return '';
    renderer.render(scene, camera);            /* 같은 tick — 이 순간에만 버퍼가 남아 있다 */
    const maxW = 1000;
    const scale = Math.min(1, maxW / canvas.width);
    const out = document.createElement('canvas');
    out.width = Math.max(1, Math.round(canvas.width * scale));
    out.height = Math.max(1, Math.round(canvas.height * scale));
    const g = out.getContext('2d');
    if (!g) return '';
    g.fillStyle = '#14171A';                   /* alpha:true 라 투명한 곳을 메웁니다 */
    g.fillRect(0, 0, out.width, out.height);
    g.drawImage(canvas, 0, 0, out.width, out.height);
    const url = out.toDataURL('image/jpeg', 0.82);
    return (url && url.length > 4000) ? url : '';
  } catch (e){ return ''; }
}

function checkoutChips(){
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat), f = pick(FLOOR, state.floor);
  const d = pick(DOORS, state.door);
  const pos = state.slatPos === 'left' ? '좌측' : (state.slatPos === 'right' ? '우측' : '후면');
  const win = pick(WINDOWS, state.window);
  const acPkg = (ROOM_ACOUSTIC && state.acoustic && state.acoustic.pkg && state.acoustic.pkg !== 'none')
    ? (typeof AC_PKG_LABEL !== 'undefined' ? (AC_PKG_LABEL[state.acoustic.pkg] || '포함') : '포함') : '';
  return [
    `아트보드 ${a.label}${state.flame ? ' · 방염' : ''}`,
    `라인타공 ${s.label} ${pos}${slatFaces() > 1 ? ' · 2면' : ''}`,
    lowCeilOn() ? '원형 직부등 1구 (' + (state.ledTemp === '6500' ? '6500K' : '4000K') + ')' : (state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등')),
    `마루 ${f.label}${state.floorvib ? ' · 방진' : ''}`,
    `문 ${d.label} · ${state.hinge === 'right' ? '우경첩' : '좌경첩'}`,
    (state.window === 'none' || !win) ? '' : `시창 ${win.isDouble ? '이중창 1,200' : win.label}`,
    projectOn() ? '천장 프로젝트창 ' + projectSizeLabel(state.project) : '',
    acPkg ? `룸튜닝 ${acPkg}` : ''
  ].filter(Boolean);
}

function checkoutData(){
  const est = estimate();
  const inn = innerDims();
  const dep = depositOf(est.base);
  return {
    v: 1, ts: Date.now(), from: '3d', sv: IS_BETA_PAGE ? 'b' : '',
    tier: state.model, tierName: modelName(),
    w: state.w, d: state.d, h: PRICE_H,
    innerW: inn.w, innerD: inn.d,
    total: est.total, deposit: dep, balance: Math.max(0, est.total - dep),
    optCount: est.items.length,
    chips: checkoutChips(),
    optSummary: specSummary(simSpec()),
    specText: currentSpec || '',
    shipLabel: est.shipLabel,
    /* 💾 결제 화면의 '3D에서 다시 보기'(?from=checkout)가 gr·w·d 만 담고 돌아와
       색상·마루·창·조명 등 구성이 초기화되던 문제 — 지금 구성의 공유 코드(?s=)와
       특주 높이를 함께 저장해 두고, 같은 등급으로 돌아올 때 configurator 가 되살립니다. */
    s: encodeShare(),
    hp: heightPreviewOn() ? CUSTOM_H_MM : 0,
    thumb: captureStageThumb()
  };
}

function goCheckout(){
  if (!DEPOSIT_CHECKOUT_ENABLED) return;
  const data = checkoutData();
  try { sessionStorage.setItem(CHECKOUT_KEY, JSON.stringify(data)); }
  catch (e){ /* 용량·보안 설정으로 저장이 막혀도 URL 로 그대로 넘어갑니다 */ }
  const q = new URLSearchParams();
  q.set('from', '3d');
  q.set('tier', data.tier);
  q.set('w', String(data.w));
  q.set('d', String(data.d));
  q.set('h', String(data.h));
  q.set('total', String(data.total));
  q.set('dep', String(data.deposit));
  window.location.href = CHECKOUT_FILE + '?' + q.toString();
}

/* 견적 박스의 결제 줄 — 금액이 바뀔 때마다 기본 트림 50% 계약금을 다시 맞춥니다 */
function syncPayZone(est){
  if (!DEPOSIT_CHECKOUT_ENABLED) return;
  const dep = $('#pzDep');
  if (!dep) return;
  const d = depositOf(est && est.base ? est.base : estimate().base);
  dep.textContent = fmt(d) + '원';
  const note = $('#payZone .pz-note');
  if (note && est && est.total){
    const bal = Math.max(0, est.total - d);
    note.textContent = `잔금 ${fmt(bal)}원은 실측·사양 확정 후 정산합니다.`;
  }
}

/* 버튼은 패널이 다시 그려져도 살아 있게 문서 단위로 받습니다 */
document.addEventListener('click', e => {
  const b = e.target && e.target.closest ? e.target.closest('[data-checkout-3d]') : null;
  if (!b) return;
  e.preventDefault();
  if (!DEPOSIT_CHECKOUT_ENABLED) return;
  gaCta('checkout_deposit', b.closest('.modal') ? 'modal' : (b.closest('.panel-foot') ? 'panel_foot' : 'panel'));
  goCheckout();
}, true);

/* ---- 색 대비 안내 ----------------------------------------------------------
   블랙·진그레이 아트보드 + 화이트 계열 라인타공, 화이트·연베이지 아트보드 + 다크 계열
   라인타공처럼 두 면의 명도가 크게 부딪히면 3D가 어색해 보입니다. 막지 않고
   패널 안 한 줄로만 알려 주고, 원하면 가장 어울리는 프리셋으로 옮겨 줍니다
   (2026-12-05 — 화면을 가리지 않게 배지 한 줄로). */
const TONE_HINT_MIN = 5.0;    // 명도 대비 5.0 이상을 '강한 대비'로 봅니다 (모던 다크 4.79 는 걸리지 않음)
let toneHintClosed = '';      // 닫은 조합은 다시 띄우지 않습니다
function relLum(hex){
  const n = parseInt(String(hex).replace('#',''), 16);
  const c = [(n>>16)&255, (n>>8)&255, n&255].map(v => {
    v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);
  });
  return 0.2126*c[0] + 0.7152*c[1] + 0.0722*c[2];
}
function toneContrast(abV, slV){
  const a = relLum(pick(ARTBOARD, abV).hex), b = relLum(pick(SLAT, slV).hex);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}
function toneStrong(abV, slV){ return toneContrast(abV, slV) >= TONE_HINT_MIN; }
function tonePreset(){
  /* 같은 아트보드로 해결되는 프리셋이 있으면 그것부터 — 없으면 분위기에 맞는 순서로 */
  const same = PRESETS.find(p => p.set.artboard === state.artboard && !toneStrong(p.set.artboard, p.set.slat));
  if (same) return same;
  const dark = (state.artboard === 'black' || state.artboard === 'gray_d');
  const order = dark ? ['dark','studio','clean'] : ['studio','clean','dark'];
  for (const id of order){
    const p = PRESETS.find(x => x.id === id);
    if (p && !toneStrong(p.set.artboard, p.set.slat)) return p;
  }
  return PRESETS[0];
}
function updateToneHint(){
  const el = $('#toneHint');
  if (!el) return;
  /* 2단 투톤은 상·하단 대비를 의도한 마감이라 기존 아트보드·라인타공 대비 안내를 띄우지 않습니다 */
  if (toneOn()){ el.hidden = true; return; }
  const key = state.artboard + '|' + state.slat;
  el.hidden = !(toneStrong(state.artboard, state.slat) && toneHintClosed !== key);
}

function updateLegend(){
  const a = pick(ARTBOARD, state.artboard), s = pick(SLAT, state.slat);
  const f = pick(FLOOR, state.floor);
  const el = $('#legend');
  if (!el) return;
  const toneLg = state.tone === 'art'
    ? `<span class="lg"><i style="background:${pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT).hex}"></i>하단 아트보드 ${pick(ARTBOARD, state.toneLow || TONE_LOW_DEFAULT).label}</span>`
    : (state.tone === 'slat' ? `<span class="lg"><i style="background:${s.hex}"></i>하단 세로결 ${s.label}${s.code ? ' ' + s.code : ''}</span>` : '');
  const lowC = lowCeilOn();
  const lampLg = (lowC || lampModeNow() === 'all') ? '' : `<span class="lg"><i style="background:${lampModeNow() === 'cob' ? '#FFC98A' : '#FFF1DC'}"></i>조명 ${lampModeNow() === 'center' ? '중앙등만' : lampMoodWord()}</span>`;
  el.innerHTML = `
    <span class="lg"><i style="background:${a.hex}"></i>${state.tone === 'off' ? '아트보드' : '상단 아트보드'} ${a.label}${state.flame ? ' · 방염' : ''}</span>
    ${state.tone === 'off' ? `<span class="lg"><i style="background:${s.hex}"></i>라인타공 ${s.label}${slatFaces() > 1 ? ' · 2면' : ''}</span>` : toneLg}
    <span class="lg"><i style="background:${f.hex}"></i>마루 ${f.label}${state.floorvib ? ' · 방진' : ''}</span>
    ${lowC ? `<span class="lg"><i style="background:${state.ledTemp === '6500' ? '#CFE2FF' : '#FFF1DC'}"></i>원형 직부등 1구</span>`
      : `<span class="lg"><i style="background:${state.light === 'rail' || state.light === 'rail_u' ? '#C9CDD1' : '#FFF1DC'}"></i>${state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등')}</span>`}
    ${lampLg}`;
}

/* ---- 사양 텍스트 (복사/전달) ---- */
function specTextValue(){
  const rows = specRows().filter(r => r.k !== '시창' || state.window !== 'none');
  const lines = [
    '[베오방음 신규 방음부스 · 3D 사양]',
    `규격: ${modelName()} ${dimText()} mm (외경 기준 · 실내 ${fmt(innerDims().w)} × ${fmt(innerDims().d)})`,
    ''
  ];
  const map = { '규격':'규격', '아트보드':'아트보드(3면)', '라인타공':'라인타공(1면)', '2단 투톤':'2단 투톤',
                '조명':'조명', '바닥':'바닥 마루', '문':'문 위치·경첩', '시창':'벽면 시창',
                '프로젝트창':'천장 프로젝트창', '룸 어쿠스틱':'룸 어쿠스틱' };
  rows.filter(r => r.k !== '규격').forEach(r => lines.push(`${map[r.k] || r.k}: ${r.v}`));
  if (acActive()) lines.push(`룸 어쿠스틱 금액: ${AC_PRICE_NOTE}`);
  const ci = consultItems();
  if (ci.length) lines.push('별도 상담: ' + ci.map(i => `${i.label} (${i.tx})`).join(' · '));
  lines.push('');
  const est = estimate();
  lines.push(`기본 정가: ${fmt(est.total)}원 (부가세 포함 · 운송 ${est.shipLabel}${est.ship ? ' +' + fmt(est.ship) : ' 무료'})`);
  lines.push(`기본 포함: ${includedNow().join(' · ')}`);
  lines.push('※ 위 금액은 기본 정가 그대로이며, 현장 조건(사다리차·바닥 방진·특수 치수)만 상담으로 확정합니다.');
  lines.push(`문의 ${PHONE}`);
  /* 사양 복사에도 지금 화면 링크를 함께 — 카톡·문자에 붙여넣으면 같은 3D 화면이 열립니다 (2026-12-18) */
  try { lines.push(`[공유 링크] ${shareUrl()}`); } catch (e){}
  return lines.join('\n');
}
let currentSpec = '';
function updateSpecText(){
  currentSpec = specTextValue();
  const ta = $('#specText');
  if (ta) ta.value = currentSpec;
}

/* ---- CTA ---- */
/* 슬림 필 토스트 자리 (2026-12-30) — 폰(≤900px)에서는 3D 스테이지 **하단, 시점 도크 바로 위**.
   · 예전에는 스테이지 상단(+14px)이라 천장 조명(중앙등·COB 2구)을 정통으로 덮고, 긴 문구는
     우측 '전체화면' 버튼 글자까지 가렸습니다 (2026-12-30).
   · 도크(.stage-dock) 위 8px 에 앉히고, 어떤 경우에도 스테이지 상단 안전 띠(전체화면 버튼
     아래선) 위로는 올라가지 않게 계산합니다 — 천장 조명·전체화면 버튼 가림 0.
   · 옵션 카드·버튼·하단 바는 스테이지 밖이라 겹침 0. 인앱 브라우저 주소창·툴바가 달라도
     스테이지 기준 자리라 항상 같은 곳에 보입니다. */
const TOAST_STAGE_MQ = (typeof window.matchMedia === 'function') ? window.matchMedia('(max-width: 900px)') : null;
function placeToast(t){
  if (!t) return;
  t.style.top = ''; t.style.bottom = '';
  if (t.classList.contains('multi') || !TOAST_STAGE_MQ || !TOAST_STAGE_MQ.matches) return;
  const st = document.getElementById('stage');
  if (!st) return;
  const r = st.getBoundingClientRect();
  /* 3D 접힘(미니 바)처럼 스테이지가 좁으면 CSS 의 하단 자리로 */
  if (r.height < 140 || r.width < 40) return;
  const h = t.offsetHeight || 34;
  const dock = st.querySelector('.stage-dock');
  const dockTop = dock ? dock.getBoundingClientRect().top : (r.bottom - 58);
  const fs = document.getElementById('fsToggle');
  const fsR = (fs && fs.getClientRects().length) ? fs.getBoundingClientRect() : null;
  const topSafe = Math.max(r.top + 8, fsR ? fsR.bottom + 8 : r.top + 8);
  let top = Math.round(dockTop - 8 - h);
  if (top < topSafe) top = Math.round(Math.min(r.bottom - h - 8, topSafe));
  if (top < r.top + 4) top = Math.round(r.top + 4);
  /* 2026-12-31 — 폰은 문서 전체가 window 스크롤이라 03 옵션 카드를 보려고 내리면 스테이지와
     도크가 화면 위로 사라집니다. 그때 도크 기준 top 은 음수(실측 -252px)가 돼 토스트가 통째로
     화면 밖에 떴습니다. 스테이지 안에 자리를 잡을 수 없으면(도크·안전띠가 뷰포트 밖) 하단 고정 바
     (.panel-foot) 바로 위 뷰포트 하단에 고정합니다. */
  const vh = window.innerHeight || document.documentElement.clientHeight || 0;
  if (!vh || top < 8 || top + h > vh - 8){
    const foot = document.querySelector('.panel-foot');
    const footR = (foot && foot.getClientRects().length) ? foot.getBoundingClientRect() : null;
    const footH = footR ? Math.max(0, Math.round(vh - footR.top)) : 0;
    t.style.top = 'auto';
    t.style.bottom = Math.round(footH + 12) + 'px';
    return;
  }
  t.style.bottom = 'auto';
  t.style.top = top + 'px';
}
function showToast(msg, ms, kind){
  const t = $('#toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.toggle('multi', false);            // 일반 토스트는 한 줄 필 모양 (공유 요약 토스트는 showShareToast)
  t.classList.toggle('warn', kind === 'warn');
  t.classList.add('on');
  placeToast(t);
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => t.classList.remove('on'), ms || 1800);
}
/* 앞 동작의 토스트를 바로 거듭니다 — 추천 버튼을 누르는 순간 "설치 불가 · 추천 외경 …"
   같은 이전 안내가 새 규격으로 바뀌는 동안 남아 있으면 지금 규격과 어긋나 보입니다 (#4063-1). */
function hideToast(){
  const t = $('#toast');
  if (t) t.classList.remove('on');
  clearTimeout(showToast._t);
}
async function copySpec(){
  const text = currentSpec || specTextValue();
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (err){
    const ta = $('#specText');
    if (ta){
      /* 접혀 있는 '사양 텍스트' 를 먼저 펼쳐 놓아야 select() 가 동작합니다 */
      const more = $('#specMore');
      if (more) more.open = true;
      ta.value = text; ta.select(); ta.setSelectionRange(0, text.length);
    }
    try { return document.execCommand('copy'); } catch (e){ return false; }
  }
}

/* ---- 견적 접수 (Supabase relocation_submit · 이전설치 폼과 같은 테이블) ----
   상담 폼의 규약을 그대로 지킨다: brand="[신규부스]" · from_region="신규설치" · to_region=설치 주소.
   시뮬레이터 사양은 memo 맨 앞 [SIM_SPEC] 한 줄과 사람이 읽는 사양 줄로 함께 저장된다. */
const SB = {
  url: 'https://jbqilpvxdzizumjvzgvm.supabase.co',
  key: 'sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce'
};
let leadBusy = false;
/* 이용약관 버전 — terms.html 시행일. 약관을 개정하면 이 값만 바꾼다. */
const TERMS_VERSION = '2026-12-10';
/* ---- 봇·중복 접수 방지 (2026-12-10) ----
   · 허니팟: 화면에 없는 칸(#leadHp)이 채워졌으면 사람이 아니다 — 요청을 보내지 않는다
   · 초고속 제출: 페이지를 연 뒤 2초 안에 제출되면 봇으로 본다
   · 같은 번호 30초 재접수 제한: 같은 기기에서 30초 안에 또 접수되면 막는다
   정상 이용자는 어느 것에도 걸리지 않는다(칸이 보이지 않고, 입력에 2초 이상 걸린다). */
const LEAD_T0 = Date.now();
const LEAD_MIN_MS = 2000;
const LEAD_GAP_MS = 30000;
const LEAD_KEY = 'beo-lead-last';
function leadBlocked(phone){
  const hpEl = $('#leadHp');
  if (hpEl && hpEl.value) return 'hp';
  if (Date.now() - LEAD_T0 < LEAD_MIN_MS) return 'fast';
  try {
    const last = JSON.parse(localStorage.getItem(LEAD_KEY) || 'null');
    const digits = phone.replace(/[^0-9]/g, '');
    if (last && last.d === digits && Date.now() - last.t < LEAD_GAP_MS) return 'dup';
  } catch (e){}
  return '';
}
function leadMark(phone){
  try { localStorage.setItem(LEAD_KEY, JSON.stringify({ d: phone.replace(/[^0-9]/g, ''), t: Date.now() })); } catch (e){}
}
function consentLine(agreeAt){
  return '[동의] ' + JSON.stringify({ agree_at: agreeAt, terms_version: TERMS_VERSION });
}
function sbRpc(name, body){
  return fetch(SB.url + '/' + ['rest', 'v1', 'rpc', name].join('/'), {
    method: 'POST',
    headers: { 'apikey': SB.key, 'Authorization': 'Bearer ' + SB.key, 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
    cache: 'no-store'
  }).then(res => res.text().then(t => {
    let d = null;
    try { d = t ? JSON.parse(t) : null; } catch (e){}
    if (!res.ok) throw new Error((d && (d.message || d.error)) || ('요청 실패 (' + res.status + ')'));
    return d;
  }));
}
function absoluteBlueprint(sp){
  try { return new URL(blueprintHref(sp), location.href).href; }
  catch (e){ return 'https://beosoundproof.com/' + blueprintHref(sp); }
}
function leadMemoText(extra, agreeAt){
  const spec = simSpec();
  const lines = ['[SIM_SPEC]' + JSON.stringify(spec)];
  lines.push('규격: ' + modelName() + ' ' + dimText() + ' mm');
  /* 관리자 승인 패널이 읽는 항목 — 창문·추가 옵션·방염·바닥 방진을 괄호 줄로 함께 보냅니다 */
  const winSpec = pick(WINDOWS, state.window);
  lines.push('[창문] ' + (state.window === 'none' ? '없음'
    : (winSpec.isDouble ? '이중창 1,200×800' : (state.window === 'casement' ? '캐스먼트창 600×600' : `시창 ${winSpec.label}`))
      + ' · ' + WALL_LABEL[winPosShown()]));
  const extraOpts = [];
  if (projectOn()) extraOpts.push('프로젝트창 ' + projectSizeLabel(state.project) + ' 포함');
  if (slatFaces() > 1) extraOpts.push(`라인타공 추가 1면 (${WALL_LABEL[state.slat2]})`);
  if (state.light === 'rail_u') extraOpts.push('레일등 ㄷ자');
  lines.push('[추가 옵션] ' + (extraOpts.join(' · ') || '없음'));
  if (state.flame) lines.push('[방염 자재] 방염 아트보드 (＋' + fmt(OPT_PRICE.flame) + '원)');
  if (state.floorvib && state.model === 'db') lines.push('[바닥 방진·고출력] ＋' + fmt(floorvibAmount({ w: state.w, d: state.d })) + '원');
  lines.push('[운송] ' + (SHIP.find(s => s.v === state.ship) || SHIP[0]).label);
  const est = estimate();
  lines.push('[기본 정가] ' + fmt(est.total) + '원 (부가세 포함 · 부스 ' + fmt(est.base) + ' + 옵션 ' + fmt(est.optSum) + ' + 운송 ' + fmt(est.ship) + ')');
  if (est.split.ceilingSplit){
    lines.push('[천장 분할] 짧은 변 ' + fmt(est.split.shortSide) + 'mm — 2,400mm 초과로 원장 이어붙임 (+'
      + est.split.splitPct + '%, +' + fmt(est.split.splitFee) + '원 포함 · 할증 전 부스 ' + fmt(est.split.beforeSplitTotal) + '원)');
  }
  specRows().filter(r => r.k !== '규격' && r.k !== '시창' && r.k !== '프로젝트창').forEach(r => lines.push(r.k + ': ' + r.v));
  const ci = consultItems();
  if (ci.length) lines.push('[별도 상담] ' + ci.map(i => `${i.label} — ${i.tx}`).join(' · '));
  if (heightPreviewOn()) lines.push('[높이] 외경 높이 ' + fmt(CUSTOM_H_MM) + 'mm');
  if (lab.on && labPicked) lines.push('[악기 배치] ' + labPreset().name);
  const payEl = $('#leadPay');
  if (payEl) lines.push('[결제·증빙] ' + (payEl.value || '미정/없음'));
  readSlots().forEach((sp, i) => { if (sp) lines.push('[저장 조합 ' + (i + 1) + '안] ' + specSummary(sp)); });
  lines.push('[시뮬레이터] ' + selfHref(spec));
  lines.push('[설계도] ' + absoluteBlueprint(spec));
  const text = lines.join('\n') + (extra ? '\n\n' + extra : '');
  /* 동의 기록 — 체크한 시각(UTC ISO)과 약관 버전을 메모 끝 [동의] 한 줄로 남긴다.
     2000자 상한에 걸려도 이 줄은 잘리지 않게 먼저 자리를 비워 둔다. */
  const agreeLine = consentLine(agreeAt || new Date().toISOString());
  const budget = 2000 - agreeLine.length - 1;
  const body = text.length > budget ? text.slice(0, Math.max(0, budget - 1)) + '…' : text;
  return (body ? body + '\n' : '') + agreeLine;
}
function winPosShown(){ return winWallOf(); }
function leadMsg(text, kind){
  const el = $('#leadMsg');
  if (!el) return;
  el.textContent = text || '';
  el.className = 'lead-msg ' + (kind || '');
}
async function submitLead(e){
  e.preventDefault();
  if (leadBusy) return;
  const name = ($('#leadName').value || '').trim();
  const phone = ($('#leadPhone').value || '').trim();
  const addr = ($('#leadAddr').value || '').trim();
  const payEl = $('#leadPay');
  const pay = payEl ? payEl.value : '';
  const note = ($('#leadMemo').value || '').trim();
  const agree = $('#leadAgree').checked;
  if (!name){ leadMsg('성함을 입력해 주세요.', 'err'); $('#leadName').focus(); return; }
  if (phone.replace(/[^0-9]/g, '').length < 8){ leadMsg('연락처를 정확히 입력해 주세요.', 'err'); $('#leadPhone').focus(); return; }
  if (!agree){ leadMsg('개인정보 수집·이용 및 이용약관 동의에 체크해 주세요.', 'err'); $('#leadAgree').focus(); return; }
  const block = leadBlocked(phone);
  if (block){
    leadMsg(block === 'dup'
      ? '방금 같은 연락처로 접수된 내용이 있습니다. 30초 뒤에 다시 시도하시거나 010-3001-5906 으로 전화 주세요.'
      : '접수를 마무리하지 못했습니다. 잠시 뒤 다시 시도하시거나 010-3001-5906 으로 전화 주세요.', 'err');
    return;
  }
  const btn = $('#leadSend');
  leadBusy = true;
  btn.disabled = true;
  btn.textContent = '접수 중…';
  leadMsg('접수 내용을 저장하는 중…', 'ok');
  const spec = simSpec();
  const agreeAt = new Date().toISOString();
  /* 2026-12-07 교차검수(1507b84) 규약 — admin.html 은 brand 에서 '[신규부스]'를 뗀 나머지를 등급으로 읽고,
     서버는 booth_type 을 '싱글'·'더블'만 그대로 저장합니다. 그래서 등급을 brand 뒤에 붙이고 booth_type 도 맞춥니다. */
  const gradeName = spec.model === 'db' ? '더블' : (spec.model === 'ssp' ? '슈퍼싱글 플러스' : '슈퍼싱글');
  /* 2026-12-09 — 슈퍼싱글 플러스도 서버 규약상 '싱글' 로 저장합니다(등급은 brand 에 붙습니다).
     예전에는 ss 만 '싱글' 이라 플러스 접수가 '기타' 로 떨어졌습니다. */
  const boothType = spec.model === 'db' ? '더블' : '싱글';
  try {
    const res = await sbRpc('relocation_submit', { p: {
      customer_name: name,
      customer_phone: phone,
      booth_type: boothType,
      brand: '[신규부스] ' + gradeName,
      width_mm: spec.w,
      depth_mm: spec.d,
      height_mm: '',
      from_region: '신규설치',
      from_floor: '',
      from_elevator: '',
      to_region: addr.slice(0, 60),
      to_floor: '',
      to_elevator: pay === '카드결제' ? '카드결제' : '',
      desired_date: '',
      date_flexible: true,
      photos: [],
      memo: leadMemoText(note, agreeAt),
      agree_at: agreeAt,
      terms_version: TERMS_VERSION
    } });
    if (!res || !res.ok) throw new Error((res && res.error) || '접수에 실패했습니다.');
    const no = String(res.id || '').slice(0, 8).toUpperCase();
    $('#leadDoneNo').textContent = no ? '접수번호 ' + no : '';
    $('#leadForm').hidden = true;
    $('#leadDone').hidden = false;
    leadMsg('', '');
    showToast('견적 신청이 접수되었습니다');
    leadMark(phone);
    gaCta('lead_submit', 'modal', { result: 'success', tier: spec.model, w: spec.w, d: spec.d });
  } catch (err){
    leadMsg(err.message || '접수에 실패했습니다. 잠시 후 다시 시도해 주세요.', 'err');
    gaCta('lead_submit', 'modal', { result: 'error' });
  } finally {
    leadBusy = false;
    btn.disabled = false;
    btn.textContent = '이 사양으로 견적 신청';
  }
}

function initActions(){
  /* 3D 배경 테마 필(뷰포트) — 패널 안 배경 선택과 **같은 [data-lab-bg]** 를 쓰지만,
     패널 클릭 핸들러는 .panel 안에서만 돌기 때문에 뷰포트 필은 여기서 따로 받습니다.
     bgApply() 가 모든 [data-lab-bg] 의 aria-pressed 를 다시 맞추므로 양방향 동기화됩니다. */
  const bgSwitch = document.getElementById('bgSwitch');
  if (bgSwitch) bgSwitch.addEventListener('click', e => {
    const b = e.target.closest('[data-lab-bg]');
    if (!b) return;
    const kind = b.dataset.labBg;
    if (kind === lab.bg) return;
    bgApply(kind);
    gaView('background', kind);
  });

  let lastFocus = null;
  const closeModal = () => {
    $('#specModal').classList.remove('on');
    document.body.style.overflow = '';
    /* 닫으면 누르기 전 자리(하단 CTA)로 초점을 돌려 둡니다 */
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus({ preventScroll: true }); } catch (e) {} }
  };
  const open = async () => {
    const ok = await copySpec();
    if ($('#leadDone')) $('#leadDone').hidden = true;
    if ($('#leadForm')) $('#leadForm').hidden = false;
    const more = $('#specMore');
    if (more) more.open = !ok;          // 복사가 막힌 브라우저만 사양 텍스트를 펼쳐 둡니다
    updateSpecText();
    syncSpecSummary();
    lastFocus = document.activeElement;
    $('#specModal').classList.add('on');
    document.body.style.overflow = 'hidden';
    /* 모바일은 자동 포커스가 키보드를 올려 폼을 가리므로 PC·iPad에서만 */
    if (!window.matchMedia('(max-width:900px)').matches && $('#leadName')) $('#leadName').focus({ preventScroll: true });
    if (!ok) showToast('사양은 상담 신청서에 그대로 함께 저장됩니다');
  };
  /* 2026-12-28 견적 상담 동선 — 중간 스텝은 '다음 단계'로 이동, 마지막 04 견적에서만 상담 신청 창.
     '상담만 먼저'(작은 링크)는 어느 스텝에서든 바로 상담 신청 창을 엽니다. */
  $('#ctaMain').addEventListener('click', () => {
    if (activePillar < 4){
      const from = activePillar, to = activePillar + 1;
      setPillar(to);
      gaView('pillar', to);
      gaCta('step_next', 'panel_foot', { from, to });
      return;
    }
    gaCta('spec_modal', 'panel_foot');
    open();
  });
  const ctaConsultFirst = $('#ctaConsultFirst');
  if (ctaConsultFirst) ctaConsultFirst.addEventListener('click', () => { gaCta('spec_modal', 'panel_foot_consult_first'); open(); });
  const leadForm = $('#leadForm');
  if (leadForm) leadForm.addEventListener('submit', submitLead);
  const slotSave = $('#slotSave');
  if (slotSave) slotSave.addEventListener('click', () => {
    const a = readSlots();
    let i = a.findIndex(x => !x);
    if (i < 0) i = a.length < 3 ? a.length : -1;
    if (i < 0){ showToast('1~3안이 모두 차 있습니다. 덮어쓸 칸의 [덮어쓰기]를 눌러 주세요.'); return; }
    while (a.length <= i) a.push(null);
    a[i] = Object.assign({ savedAt: Date.now() }, simSpec());
    writeSlots(a);
    renderSlots();
    showToast(`${i + 1}안에 지금 조합을 저장했습니다`);
  });
  $('#modalClose').addEventListener('click', closeModal);
  $('#specModal').addEventListener('click', (e) => {
    if (e.target === $('#specModal')) closeModal();
  });
  $('#copyAgain').addEventListener('click', async () => {
    const ok = await copySpec();
    showToast(ok ? '사양을 복사했습니다' : '복사가 되지 않으면 사양을 직접 선택해 주세요');
  });
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('#specModal').classList.contains('on')) closeModal();
  });

  /* 18회차 — 견적 카드 이미지: 만들기(#ctaCard) → 미리보기(#cardModal) → 저장/공유 */
  const ctaCard = $('#ctaCard');
  if (ctaCard) ctaCard.addEventListener('click', openQuoteCard);
  const cardModal = $('#cardModal');
  if (cardModal){
    cardModal.addEventListener('click', (e) => { if (e.target === cardModal) closeQuoteCard(); });
    const cardClose = $('#cardClose'); if (cardClose) cardClose.addEventListener('click', closeQuoteCard);
    const cardSave = $('#cardSaveBtn'); if (cardSave) cardSave.addEventListener('click', saveQuoteCard);
    const cardShare = $('#cardShareBtn'); if (cardShare) cardShare.addEventListener('click', shareQuoteCard);
    addEventListener('keydown', (e) => { if (e.key === 'Escape' && cardModal.classList.contains('on')) closeQuoteCard(); });
  }

  document.querySelectorAll('#modeSwitch button').forEach(b => {
    b.addEventListener('click', () => { setView(b.dataset.mode === 'photo' ? 'photo' : 'exterior', true); gaView('mode', b.dataset.mode); });
  });
  document.querySelectorAll('#subViews button').forEach(b => {
    b.addEventListener('click', () => { setView(b.dataset.view); gaView('view', b.dataset.view); });
  });
  document.querySelectorAll('#quickViews button[data-qv]').forEach(b => {
    b.addEventListener('click', () => { applyQuickView(b.dataset.qv); gaView('quick_view', b.dataset.qv); });
  });
  $('#resetView').addEventListener('click', () => { setView(state.view, true); gaView('view_reset', state.view); });
  const dt = $('#doorToggle');
  if (dt) dt.addEventListener('click', () => {
    state.open = !state.open;
    syncUI();
    invalidate();   // 문 여닫이 애니메이션은 프레임 루프가 이어서 그립니다
    gaView('door_toggle', state.open ? 'open' : 'closed');
  });
  $('#hsToggle').addEventListener('click', (e) => {
    const b = e.currentTarget;
    const on = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    hotspots.forEach(h => { if (!on) h.el.classList.remove('on'); });
    hotspotOn = on;
    invalidate();
  });
  /* 3D 치수 가이드 토글 (2026-12-19 정식 반영) — 기본 OFF, 켜면 외경 치수선·문 열림 스윙을 그립니다 */
  const dmg = $('#dimToggle');
  if (dmg) dmg.addEventListener('click', () => {
    dimGuide.on = !dimGuide.on;
    dmg.setAttribute('aria-pressed', dimGuide.on ? 'true' : 'false');
    syncDimGuide();
    invalidate(2);
    shareUrlSoon();          // 치수 가이드 ON/OFF 도 공유 항목입니다 (2026-12-23 15회차)
    syncShareSummary();      // 공유 요약의 '치수 ON/OFF' 도 바로 따라갑니다 (2026-12-25 16회차)
    gaEvent('dim_guide_toggle', { on: dimGuide.on });
  });

  /* ⛶ 전체화면 토글 */
  const fsBtn = $('#fsToggle');
  if (fsBtn) fsBtn.addEventListener('click', () => { fsOn ? exitFullscreenView() : enterFullscreenView(); });
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && fsOn && !$('#specModal').classList.contains('on')) exitFullscreenView();
  });
  ['fullscreenchange', 'webkitfullscreenchange'].forEach(ev => document.addEventListener(ev, () => {
    // 브라우저 자체 ESC/전체화면 해제까지 CSS 전체화면 상태와 맞춥니다
    if (fsOn && !nativeFullscreenOn()){ fsOn = false; applyFsState(); nudgeStageResize(); }
  }));
  initStageTools();
}

/* ============================ 3D 도구 팝오버 (2026-12-27 A안 미니멀) ============================
   기본 노출은 시점 5개 한 줄 + [도구] 버튼 하나. 배경 전환 · 배치 · 문 열기 · 부위 안내 · 치수 ·
   시점 초기화 · 3D 접기 · 마감 범례는 이 팝오버(#stageTools) 안에 접어 두었습니다.
   버튼 ID·핸들러·동작은 그대로이고, 여기서는 열고 닫는 것만 맡습니다. */
function initStageTools(){
  const btn = $('#toolsToggle'), pop = $('#stageTools'), closeBtn = $('#toolsClose');
  if (!btn || !pop) return;
  const isOpen = () => !pop.hasAttribute('hidden');
  const setOpen = (on) => {
    if (on) pop.removeAttribute('hidden'); else pop.setAttribute('hidden', '');
    btn.setAttribute('aria-expanded', on ? 'true' : 'false');
    btn.classList.toggle('on', !!on);
  };
  btn.addEventListener('click', () => setOpen(!isOpen()));
  if (closeBtn) closeBtn.addEventListener('click', () => { setOpen(false); btn.focus({ preventScroll: true }); });
  /* 팝오버 안의 도구를 누르면 결과가 보이게 닫아 줍니다 */
  pop.addEventListener('click', (e) => {
    if (e.target.closest('.st-close')) return;
    if (e.target.closest('.mini, .bg-switch button')) window.setTimeout(() => setOpen(false), 80);
  });
  /* 바깥을 누르면 닫기 — 캡처 단계에서 먼저 닫아 캔버스 드래그와 싸우지 않습니다 */
  document.addEventListener('pointerdown', (e) => {
    if (!isOpen()) return;
    if (e.target.closest && e.target.closest('#stageTools, #toolsToggle')) return;
    setOpen(false);
  }, true);
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isOpen()){ setOpen(false); btn.focus({ preventScroll: true }); }
  });
  /* 전체화면·3D 접기·미니 바로 상태가 바뀌면 팝오버도 닫아 둡니다 */
  document.addEventListener('click', (e) => {
    const t = e.target && e.target.closest ? e.target.closest('#fsToggle, #stageCollapse, #stageMini') : null;
    if (t) setOpen(false);
  });
}

/* ============================ ⛶ 전체화면 (iOS 사파리 포함) ============================ */
let fsOn = false;
function nativeFullscreenOn(){
  return !!(document.fullscreenElement || document.webkitFullscreenElement || document.msFullscreenElement);
}
/* ---- 전체화면 위에서 '3D 접기' (2026-12-13) ----
   전체화면은 .stage 가 z-index 9999 로 화면을 전부 덮는 고정 레이어입니다(position:fixed).
   그 위에서 그대로 접으면 미니 바(inset:0)가 화면 전체를 덮고 옵션 패널은 스크롤도 되지
   않아 '까맣게' 멈춘 화면이 됩니다. → 접기 전에 전체화면을 먼저 닫고, 브라우저 전체화면
   해제가 끝난 뒤에 접습니다. (fullscreenchange 이벤트가 늦거나 오지 않는 브라우저가 있어
   상태를 짧은 간격으로 확인하고, 3초 안에 풀리지 않으면 접지 않습니다 — 검은 화면보다 낫습니다) */
let collapseAfterFs = 0;
let collapseSeq = 0;       // 접기 요청마다 증가 — 늦게 도착한 이전 요청의 타이머·이벤트를 무시
let collapsePoll = 0;
document.addEventListener('click', (e) => {
  const btn = e.target && e.target.closest ? e.target.closest('#stageCollapse') : null;
  if (!btn || !fsOn) return;                 // 전체화면일 때만 가로챕니다
  e.preventDefault();
  e.stopPropagation();                       // configurator-mobile.js 의 접기 처리를 잠시 보류
  if (collapseAfterFs) return;
  collapseAfterFs = 1;
  const seq = ++collapseSeq;
  const t0 = Date.now();
  const alive = () => collapseAfterFs && seq === collapseSeq;
  const collapse = () => {
    if (seq !== collapseSeq) return;
    if (!document.body.classList.contains('is-stage-mini')) btn.click();   // 이번엔 그대로 접힙니다
  };
  const stop = () => {
    if (collapsePoll){ clearTimeout(collapsePoll); collapsePoll = 0; }
    document.removeEventListener('fullscreenchange', tryNow);
    document.removeEventListener('webkitfullscreenchange', tryNow);
  };
  /* 접기 요청을 반드시 초기화합니다 — 상태가 0 으로 돌아가지 않으면
     펴기 → 다시 전체화면 → 접기 2회차가 `if (collapseAfterFs) return` 에 걸립니다 */
  const finish = () => { collapseAfterFs = 0; stop(); };
  const tryNow = () => {
    if (!alive()) return;
    if (nativeFullscreenOn()){
      if (Date.now() - t0 < 3000) collapsePoll = setTimeout(tryNow, 50);
      else finish();                         // 3초 안에 풀리지 않으면 접지 않음(검은 화면보다 안전)
      return;
    }
    finish();
    requestAnimationFrame(collapse);         // 전체화면이 풀린 레이아웃을 한 프레임 그린 뒤
  };
  document.addEventListener('fullscreenchange', tryNow);
  document.addEventListener('webkitfullscreenchange', tryNow);
  exitFullscreenView();
  if (!nativeFullscreenOn()){
    finish();                                // CSS 전체화면(iOS)은 fullscreenchange 가 오지 않습니다
    requestAnimationFrame(collapse);         // — 여기서 정리해야 2회차에도 접힙니다
  } else collapsePoll = setTimeout(tryNow, 30);
}, true);

/* 다른 경로로 접혀도(키보드·프로그램) 전체화면이 남아 검은 화면이 되지 않게 */
addEventListener('beo:stagemini', (e) => {
  if (e && e.detail && e.detail.on && (fsOn || nativeFullscreenOn())) exitFullscreenView();
});

function applyFsState(){
  stageEl.classList.toggle('fs', fsOn);
  document.body.classList.toggle('fs-lock', fsOn);
  document.documentElement.classList.toggle('fs-lock', fsOn);
  const btn = $('#fsToggle');
  if (btn){
    btn.setAttribute('aria-pressed', fsOn ? 'true' : 'false');
    btn.setAttribute('aria-label', fsOn ? '전체화면 닫기' : '전체화면으로 보기');
    const tx = btn.querySelector('.fs-tx');
    if (tx) tx.textContent = fsOn ? '닫기' : '전체화면';
  }
}
function nudgeStageResize(){
  // 전체화면 진입·종료 직후 캔버스·카메라 비율을 맞춥니다.
  // 브라우저 전체화면 전환이 몇 백 ms 걸리는 기기가 있어, 크기가 같아질 때까지
  // 1.2초 동안 짧은 간격으로 확인합니다 (같은 크기는 applyStageSize 가 걸러 냅니다).
  requestAnimationFrame(onResize);
  const t0 = performance.now();
  const tick = () => {
    onResize();
    if (performance.now() - t0 < 1200) setTimeout(tick, 120);
  };
  setTimeout(tick, 80);
}
function enterFullscreenView(){
  if (fsOn) return;
  fsOn = true;
  applyFsState();
  // PC·안드로이드는 브라우저 전체화면도 시도하고, 실패하거나 미지원(iOS 사파리)이면 CSS 전체화면으로 동작합니다
  try {
    const el = stageEl;
    if (el.requestFullscreen){
      const p = el.requestFullscreen({ navigationUI: 'hide' });
      if (p && p.catch) p.catch(() => {});
    } else if (el.webkitRequestFullscreen){
      el.webkitRequestFullscreen();
    } else if (el.msRequestFullscreen){
      el.msRequestFullscreen();
    }
  } catch (err){ /* 미지원 기기 — CSS 전체화면으로 계속 */ }
  nudgeStageResize();
}
function exitFullscreenView(){
  if (!fsOn) return;
  fsOn = false;
  applyFsState();
  try {
    if (document.fullscreenElement && document.exitFullscreen){
      const p = document.exitFullscreen();
      if (p && p.catch) p.catch(() => {});
    } else if (document.webkitFullscreenElement && document.webkitExitFullscreen){
      document.webkitExitFullscreen();
    } else if (document.msFullscreenElement && document.msExitFullscreen){
      document.msExitFullscreen();
    }
  } catch (err){ /* noop */ }
  nudgeStageResize();
}

/* ============================ [4] 3D ============================ */
/*  실제 신규 시공 사진(clinic-interior-cob / clinic-interior-slat /
    clinic-exterior / project-window-main)의 색감·질감·조명을 오마주한 씬. */
const H = 2.0;        // 내부 높이(m)
const T = 0.11;       // 외벽 판 한 겹 두께(m) — 등급별 층은 wallLayers() 가 정한다. 값은 화면에 표기하지 않음
const SKIN = 0.12;    // 천장 구조층
const WALL_TOP = H + SKIN;
/* ---- 낮은 층고 미리보기의 월드 좌표 기준 (2026-12-27) ----------------------------
   ?h=1750 이면 booth 를 scale.y = 1750/2280 로 세로 압축합니다.
   벽·천장·등기구는 booth 자식이라 같이 줄어들지만, 카메라·핫스팟·실내 조명처럼
   월드 좌표로 직접 놓는 값은 여기 헬퍼로 같은 배율을 곱해야 천장 공중 부양이 없습니다. */
function hpY(y){ return y * heightPreviewScale(); }
function ceilWorldY(){ return (H - 0.02) * heightPreviewScale(); }
function inTallWorld(){ return H * heightPreviewScale(); }
/* ---- 낮은 층고 미리보기 (2026-12-27 · 고객 옵션 선택 연동) --------------------
   ?h=1750 처럼 표준 2,280mm가 아닌 높이(mm)를 주면 3D 셸을 세로로 비율 축소해
   벽·천장·문이 함께 낮아져 보이게 합니다. **시각 미리보기 전용**입니다 —
   재단 치수(벽판 분할·아트보드 발주표)와 가격(PRICE_H 2,280)에는 반영하지 않습니다.
   ?s= 공유 코드 뒤에 &h= 로 따로 붙여 씁니다(공유 코드 형식은 그대로). */
let CUSTOM_H_MM = 0;
function heightPreviewOn(){ return CUSTOM_H_MM > 0; }
function heightPreviewScale(){ return heightPreviewOn() ? CUSTOM_H_MM / 2280 : 1; }
/* 2026-12-27(치명 CS 방지) — 저층 특주 미리보기 H ≤ 1,850mm 에서는
   천장에 바로 붙는 COB 매립등 2구가 눈높이에 가까워 눈부심·열감이 생깁니다.
   → 조명은 원형 직부등 1구로 자동 고정(COB 선택지 잠금), 3D 천장에서도 보조등 기구를 숨깁니다.
   일반 높이(H > 1,850mm)는 기존 그대로. */
const LOW_CEIL_MM = 1850;
/* options.html·option-select.js 의 LOW_CEIL_NOTE 와 같은 문구(정본) */
const LOW_CEIL_MSG = '저층 공간(외고 1,850㎜ 이하)은 눈부심·머리 위 열감 방지를 위해 원형 직부등 1구로 쾌적하게 시공됩니다.';
function lowCeilOn(){ return heightPreviewOn() && CUSTOM_H_MM <= LOW_CEIL_MM; }
function applyLowCeilRule(){
  if (!lowCeilOn()) return false;
  let changed = false;
  /* 저층 공간 — 조명 상태를 원형 직부등 1구(slim1)로 정규화한다 (options.html sel.li='slim1' 정본과 동일).
     화면 칩·안내문·사양요약·[SIM_SPEC]·시뮬레이터/도면 링크·admin 배지가 모두 이 값 하나를 본다. */
  if (state.light !== 'slim1'){ state.light = 'slim1'; changed = true; }
  if (state.lampMode !== 'center'){ state.lampMode = 'center'; changed = true; }
  return changed;
}
/* 3D 천장 보조등(COB 2구 · 레일등) 기구 숨김 — 중앙등(parts.led) 1구만 보이게 */
function applyLowCeilFx(){
  if (!lowCeilOn()) return;
  if (parts.lightGroup) parts.lightGroup.visible = false;
}
/* 표준 외고 — 등급별 적층 기준(OUTER_H_MM: 슈퍼싱글·플러스 2,195 · 더블 2,207.5 · 더블+바닥 방진 2,217.5).
   계약 코드(option-select normalizeContract)는 높이를 정수로 반올림해 2,208 · 2,218 로도 넘긴다 —
   ±1mm 허용 오차로 같은 표준 외고인지 가른다. 2026-12-31 — 더블 표준 2,208 이 '특주 2,210mm' 로
   오탐되던 버그(applyHeightParam 이 2,280 만 기준으로 삼던 문제) 수정. */
const STD_OUTER_H_ALLOW = { ss: [2195], ssp: [2195], db: [2207.5, 2217.5] };
function isStdOuterHeight(mm){
  const v = Number(mm);
  if (!isFinite(v)) return false;
  const stds = STD_OUTER_H_ALLOW[state.model] || STD_OUTER_H_ALLOW.ss;
  return stds.some(s => Math.abs(v - s) <= 1);
}
function standardOuterHeightMm(model = state.model, floorvib = state.floorvib){
  const base = OUTER_H_MM[model] != null ? OUTER_H_MM[model] : OUTER_H_MM.ss;
  return base + ((model === 'db' && floorvib) ? FLOORVIB_H_ADD_MM : 0);
}
function applyHeightParam(){
  let mm = 0, rawH = 0;
  try {
    rawH = Number(new URLSearchParams(location.search).get('h'));
    if (rawH >= 1200 && rawH <= 3000) mm = Math.round(rawH / 10) * 10; else rawH = 0;
  } catch (e){}
  /* 결제 화면에서 돌아오면 특주 높이(?h= 없이 저장값)도 함께 되살린다 */
  if (!mm){ const cs = checkoutBackSaved(); if (cs && cs.hp >= 1200 && cs.hp <= 3000){ rawH = Number(cs.hp); mm = Math.round(rawH / 10) * 10; } }
  /* 표준 외고(2,195 / 2,207.5→2,208 / 2,217.5→2,218)는 ?h= 로 받아도 특주 미리보기로 잡지 않는다 */
  CUSTOM_H_MM = (mm && Math.abs(mm - 2280) >= 10 && !(rawH && isStdOuterHeight(rawH))) ? mm : 0;
  const chip = document.getElementById('hPreviewChip');
  if (chip){
    if (heightPreviewOn()){
      chip.hidden = false;
      chip.textContent = '높이 ' + fmt(CUSTOM_H_MM) + 'mm 미리보기';
    } else {
      chip.hidden = true; chip.textContent = '';
    }
  }
  try { window.__beoHeightPreview = { on: heightPreviewOn(), mm: CUSTOM_H_MM, scale: heightPreviewScale(), lowCeil: lowCeilOn() }; } catch (e){}
  applyLowCeilRule();
  return CUSTOM_H_MM;
}
/* 외피 하단 = 바닥 슬라브 바닥면(지면 접지선). 외벽 판·모서리 트림이 모두 여기까지 내려옵니다. */
const EXT_BASE_Y = -0.12;
/* 외부 하단 걸레받이 띠 높이 — 띠의 아래면은 항상 EXT_BASE_Y 에 붙습니다(2026-12-12 정렬 정정) */
const EXT_SKIRT_H = 0.078;
const Y_AXIS = new THREE.Vector3(0, 1, 0);
const isSmall = () => matchMedia('(max-width:900px)').matches;
/* 터치 기기 판정 — 아이폰·아이패드·터치 노트북은 픽셀비 상한을 1.5로 낮춰
   프레임 비용을 줄인다(아이패드 820×1180·dsf2: 3.87M → 2.18M 픽셀).
   마우스 데스크톱은 기존 상한 2.5 그대로. */
const isTouchDevice = () => (navigator.maxTouchPoints || 0) > 0
  || matchMedia('(pointer: coarse)').matches
  || innerWidth < 1100;
const pixelRatioCap = () => isTouchDevice() ? 1.5 : 2.5;
/* 정지 화면 전용 픽셀비 상한 (2027-01-02) — 손을 뗀 정지 프레임은 터치 기기도 DPR 3까지 그립니다.
   드래그·이동 중에는 위 pixelRatioCap()(터치 1.5배) × moveScale 그대로라 이동 부하는 늘지 않습니다.
   3.0M 픽셀 예산(cap)은 그대로 둬 아이패드(820×1180)는 sqrt(3e6/967k)=1.76 로 계속 보호됩니다. */
const pixelRatioStaticCap = () => isTouchDevice() ? 3 : 2.5;

/* ---- 터치 기기 첫 진입 조작 힌트 (2026-12-22 3D 모바일 UX) ----
   좁은 화면(≤900px)에서는 하단 도구 글씨가 숨어 있어 "돌려 볼 수 있다"는 것을
   알려 주지 못했습니다. 첫 3D 프레임이 뜨면 한 번만 띄우고, 첫 손가락 조작·9초
   뒤에 스스로 사라집니다. 순수 opacity 전환이라 프레임 루프에 부하가 없습니다. */
const touchHintEl = $('#touchHint');
let touchHintTimer = 0, touchHintDone = false;
function armTouchHint(){
  if (!touchHintEl || touchHintDone) return;
  if (!(isTouchDevice() || isSmall())) return;
  if (isStageMini() || state.view === 'photo' || state.view === 'photo-out') return;
  touchHintEl.classList.add('on');
  clearTimeout(touchHintTimer);
  touchHintTimer = setTimeout(dismissTouchHint, 9000);
}
function dismissTouchHint(){
  if (!touchHintEl || touchHintDone) return;
  clearTimeout(touchHintTimer); touchHintTimer = 0;
  touchHintEl.classList.remove('on');
  touchHintDone = true;
}

/* 광량 밸런스 — 이 값만 만지면 톤이 바뀝니다 */
const TUNE = {
  exposure: 1.08,
  env: 0.45,
  hemi: 0.38,
  key: 2.6,
  rim: 0.22,
  fill: 0.18,
  cob: 1.30,
  led: 2.4,
  rail: 3.2,
  interiorFill: 1.15,
  groundShadow: 0.12
};

let renderer, scene, camera, pmrem, envRT;
let ctxRestoring = false;   /* GPU 컨텍스트를 되찾는 중 — 실제 복구·첫 그림이 확인되면 로딩 문구를 내립니다 */
let ctxLost = false;        /* 실제 WebGL 컨텍스트가 끊긴 상태 — three render() 는 손실 중 throw 없이 조용히 return */
let ctxRebuilt = false;     /* contextrestored 뒤 restoreGLResources() 재구성까지 끝났는지 */
let booth = null, parts = {};
let hotspots = [];
let hotspotOn = true;

const stageEl = $('#stage');
const canvas = $('#scene');

/* ---------------- 절차적 텍스처 ---------------- */
const texCache = new Map();
let maxAniso = 4;
let reflRT = null;      /* 바닥 반사 텍스처(미러 월드) — 스튜디오 바닥에만 씁니다 */

function rng(seed){
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hexToRgb(hex){
  const h = hex.replace('#','');
  return [parseInt(h.slice(0,2),16), parseInt(h.slice(2,4),16), parseInt(h.slice(4,6),16)];
}
function shade(hex, amt){
  const [r,g,b] = hexToRgb(hex);
  const f = v => Math.max(0, Math.min(255, Math.round(amt >= 0 ? v + (255-v)*amt : v*(1+amt))));
  return `rgb(${f(r)},${f(g)},${f(b)})`;
}
function cv2d(w, h){
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}
function makeTex(cv, { rep = [1,1], srgb = true, aniso = true } = {}){
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(rep[0], rep[1]);
  if (aniso) t.anisotropy = maxAniso;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.needsUpdate = true;
  return t;
}

/* 높이(그레이스케일) 캔버스 → 노멀맵.
   범프만으로는 광원이 움직여도 결이 죽어 있어, 실제 자재처럼 빛의 방향에 따라
   펠트 파일·원목 결이 살아나도록 RGB 노멀맵을 만들어 PBR 재질에 물립니다. */
function normalFromHeight(cv, strength = 2.6, size = 512){
  const S = size;
  const c0 = cv2d(S, S);
  const g0 = c0.getContext('2d', { willReadFrequently: true });
  g0.imageSmoothingQuality = 'high';
  g0.drawImage(cv, 0, 0, S, S);
  const src = g0.getImageData(0, 0, S, S).data;
  const out = cv2d(S, S);
  const octx = out.getContext('2d');
  const img = octx.createImageData(S, S);
  const d = img.data;
  /* 휘도는 픽셀당 한 번만 계산해 둡니다 (2026-12-07 3회차 모바일 초기 로딩).
     기존에는 픽셀마다 이웃 4픽셀의 휘도를 나머지 연산·함수 호출로 다시 구해
     512² 한 장에 80ms 안팎이 들었습니다. 아래 표를 그대로 참조하면 결과 픽셀은
     이전과 완전히 같고 계산만 줄어듭니다(교체 전후 캔버스 픽셀 해시 동일 검증). */
  const L = new Float64Array(S * S);
  for (let i = 0, p = 0; i < L.length; i++, p += 4){
    L[i] = (src[p] * 0.299 + src[p+1] * 0.587 + src[p+2] * 0.114) / 255;
  }
  for (let y = 0; y < S; y++){
    const y0 = y * S;
    const yU = (y === S - 1 ? 0 : y + 1) * S;   // 아래로 넘어가면 윗줄에서 (타일)
    const yD = (y === 0 ? S - 1 : y - 1) * S;
    for (let x = 0; x < S; x++){
      const xR = x === S - 1 ? 0 : x + 1;
      const xL = x === 0 ? S - 1 : x - 1;
      const dx = (L[y0 + xR] - L[y0 + xL]) * strength;
      const dy = (L[yU + x] - L[yD + x]) * strength;
      let nx = -dx, ny = -dy, nz = 1;
      /* Math.hypot은 오버플로 처리 때문에 픽셀마다 느립니다. 여기 값은 항상 작아서
         √(x²+y²+z²)로 바꿔도 결과가 같습니다(45개 입력 픽셀 해시 동일 검증). */
      const l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
      nx /= l; ny /= l; nz /= l;
      const i = (y0 + x) * 4;
      d[i] = (nx * 0.5 + 0.5) * 255;
      d[i+1] = (ny * 0.5 + 0.5) * 255;
      d[i+2] = (nz * 0.5 + 0.5) * 255;
      d[i+3] = 255;
    }
  }
  octx.putImageData(img, 0, 0);
  return out;
}

/* 마루 재질 한 벌 — 색·결이 같으면 그대로 다시 씁니다. repeat 은 규격마다 달라지므로
   매번 다시 맞춥니다(텍스처 객체는 그대로 두고 uniform 만 바뀝니다). */
/* ---- 바닥 단면(마루 두께 방향) — 2027-01-01 -----------------------------------
   종전: 단색 종이상자(#E6E1D6). 내부 시점 좌하단에 드러나는 바닥 단면이 밋밋했습니다.
   실제 강화마루 바닥 구조를 단면 띠로 그립니다 — 마루 표면 10㎜ · 합판 40㎜ · 방진 고무 14㎜ · 하부 골조 56㎜ (전체 120㎜). */
let _floorEdgeTex = null;
function floorEdgeTex(){
  if (_floorEdgeTex) return _floorEdgeTex;
  const W = 128, Hc = 256;
  const c = cv2d(W, Hc), g = c.getContext('2d');
  const bands = [
    [0.000, 0.085, '#A98D69'],   /* 마루 표면 절단면 10㎜ */
    [0.085, 0.420, '#D9C7A6'],   /* 합판 40㎜ */
    [0.420, 0.535, '#43464A'],   /* 방진 고무 14㎜ */
    [0.535, 1.000, '#C9BCA2']    /* 하부 골조 56㎜ */
  ];
  bands.forEach(([a, b, col]) => {
    g.fillStyle = col; g.fillRect(0, Math.floor(a * Hc), W, Math.ceil((b - a) * Hc) + 1);
  });
  /* 합판 결 · 목재 미세 결 (가로 방향) */
  g.globalAlpha = 0.16;
  for (let i = 0; i < 26; i++){
    const y = 0.09 * Hc + ((i * 37) % 100) / 100 * 0.32 * Hc;
    g.fillStyle = i % 3 ? '#8E7A5A' : '#F2E6CE';
    g.fillRect(0, y, W, 1);
  }
  g.globalAlpha = 1;
  /* 띠 사이 마감선 */
  [0.085, 0.42, 0.535].forEach(a => { g.fillStyle = 'rgba(60,48,34,.35)'; g.fillRect(0, Math.round(a * Hc) - 1, W, 1); });
  /* 맨 위 마루 엣지 — 1㎜ 밝은 선 */
  g.fillStyle = 'rgba(255,248,236,.55)'; g.fillRect(0, 0, W, 2);
  _floorEdgeTex = makeTex(c, { rep: [1, 1] });
  _floorEdgeTex.userData._keep = true;
  return _floorEdgeTex;
}
function floorEdgeMat(){
  return sharedMat('floorEdge', () => stdMat({ color: 0xFFFFFF, map: floorEdgeTex(), roughness: 0.82, metalness: 0.02, envMapIntensity: 0.35 }));
}
function floorMatSet(hex, grain, rep){
  const pair = perfCache('floor|' + hex + '|' + grain, () => {
    const fset = woodSet(hex, grain, 5, 7);
    const fMap = fset.map.clone(); fMap.userData._clone = true; fMap.needsUpdate = true;
    const fBump = fset.bump.clone(); fBump.userData._clone = true; fBump.needsUpdate = true;
    const fRough = fset.rough.clone(); fRough.userData._clone = true; fRough.needsUpdate = true;
    const fNrm = fset.nrm.clone(); fNrm.userData._clone = true; fNrm.needsUpdate = true;
    /* 마루 결은 방 깊이 방향으로 흘러야 합니다(실사 사진과 같게) — 사각 텍스처를 90° 돌립니다 */
    [fMap, fBump, fRough, fNrm].forEach(t => { t.center.set(0.5, 0.5); t.rotation = Math.PI / 2; });
    const mat = markKeep(new THREE.MeshPhysicalMaterial({
      color: 0xffffff, map: fMap,
      normalMap: fNrm, normalScale: new THREE.Vector2(0.88, 0.88),
      bumpMap: fBump, bumpScale: 0.0018,
      roughnessMap: fRough, roughness: 0.97,
      metalness: 0.02, envMapIntensity: 0.68,
      clearcoat: 0.34, clearcoatRoughness: 0.36
    }));
    const edge = floorEdgeMat();
    return { mat: mat, edge: edge, tex: [fMap, fBump, fRough, fNrm] };
  });
  if (rep){
    const t0 = pair.tex;
    t0[0].repeat.set(rep[0], rep[1]);
    t0[1].repeat.copy(t0[0].repeat);
    t0[2].repeat.copy(t0[0].repeat);
    t0[3].repeat.copy(t0[0].repeat);
  }
  return pair;
}

/* 마루 · 원목 — map + roughness + bump (1024²) */
function woodSet(base, grain, seed, planks = 8){
  /* 2단계 실사 — 넓은 판재·결·기공·판 이음 베벨 (모듈에서 1회 생성 후 캐시) */
  const pbrWood = BEO_PBR.tex('wood', { base, grain, seed, planks }, THREE, maxAniso);
  if (pbrWood) return pbrWood;
  const key = `wood:${base}:${grain}:${seed}:${planks}`;
  if (texCache.has(key)) return texCache.get(key);
  const S = 1024, rowH = S / planks;
  const cA = cv2d(S,S), a = cA.getContext('2d');
  const cB = cv2d(S,S), b = cB.getContext('2d');
  const cR = cv2d(S,S), ro = cR.getContext('2d');
  const rand = rng(seed);
  const [gr,gg,gb] = hexToRgb(grain);
  a.fillStyle = base; a.fillRect(0,0,S,S);
  b.fillStyle = '#808080'; b.fillRect(0,0,S,S);
  ro.fillStyle = '#6c6c6c'; ro.fillRect(0,0,S,S);

  for (let i = 0; i < planks; i++){
    const y = i * rowH;
    const tone = (rand()*2 - 1) * 0.10;
    a.fillStyle = shade(base, tone); a.fillRect(0, y, S, rowH);
    ro.fillStyle = shade('#6c6c6c', tone * 0.8 + (rand()*2-1) * 0.05); ro.fillRect(0, y, S, rowH);

    for (let k = 0; k < 130; k++){
      const gy = y + rand() * rowH;
      const dark = rand() < 0.66;
      const al = 0.03 + rand() * 0.13;
      a.strokeStyle = dark ? `rgba(${gr},${gg},${gb},${al.toFixed(3)})` : `rgba(255,247,233,${(al*0.8).toFixed(3)})`;
      a.lineWidth = 0.4 + rand() * 2.0;
      b.strokeStyle = dark ? `rgba(30,30,30,${(al*2.4).toFixed(3)})` : `rgba(220,220,220,${(al*1.5).toFixed(3)})`;
      b.lineWidth = a.lineWidth;
      let x = -30, yy = gy;
      a.beginPath(); b.beginPath();
      a.moveTo(x, yy); b.moveTo(x, yy);
      while (x < S + 30){
        x += 40 + rand() * 120;
        yy = gy + Math.sin(x * 0.011 + k * 0.7) * (1.0 + rand() * 2.6) + (rand()-0.5) * 1.8;
        a.lineTo(x, yy); b.lineTo(x, yy);
      }
      a.stroke(); b.stroke();
    }
    if (rand() < 0.55){
      const kx = rand() * S, ky = y + rowH * (0.25 + rand() * 0.5);
      for (let q = 0; q < 3; q++){
        a.strokeStyle = `rgba(${gr},${gg},${gb},0.055)`;
        a.lineWidth = 1.5;
        a.beginPath(); a.ellipse(kx, ky, 5 + q * 7, 2.4 + q * 3, 0, 0, Math.PI * 2); a.stroke();
      }
    }
    /* 나뭇결 기공 — 원목 표면의 미세한 구멍. 결 방향으로 짧게 긋습니다. */
    for (let k = 0; k < 520; k++){
      const px2 = rand() * S, py2 = y + rand() * rowH;
      const ln = 1.2 + rand() * 4.2;
      a.fillStyle = `rgba(${gr},${gg},${gb},${(0.05 + rand() * 0.12).toFixed(3)})`;
      a.fillRect(px2, py2, ln, 0.7 + rand() * 0.8);
      b.fillStyle = `rgba(24,24,24,${(0.10 + rand() * 0.22).toFixed(3)})`;
      b.fillRect(px2, py2, ln, 0.9);
    }
    a.fillStyle = 'rgba(46,32,20,0.30)'; a.fillRect(0, y + rowH - 2, S, 2);
    a.fillStyle = 'rgba(255,255,255,0.055)'; a.fillRect(0, y + rowH - 3.6, S, 1.2);
    b.fillStyle = 'rgba(20,20,20,0.9)'; b.fillRect(0, y + rowH - 2, S, 2);
    ro.fillStyle = 'rgba(40,40,40,0.55)'; ro.fillRect(0, y + rowH - 2, S, 2);
    const jx = 70 + rand() * 880;
    a.fillStyle = 'rgba(46,32,20,0.28)'; a.fillRect(jx, y, 2, rowH);
    b.fillStyle = 'rgba(20,20,20,0.7)'; b.fillRect(jx, y, 2, rowH);
  }
  const set = {
    map: makeTex(cA), bump: makeTex(cB, {srgb:false}), rough: makeTex(cR, {srgb:false}),
    nrm: makeTex(normalFromHeight(cB, 2.1), {srgb:false})
  };
  texCache.set(key, set);
  return set;
}

/* 아트보드 — 멜란지 흡음 펠트 (회색조 질감 × 색상, 1024²) */
function fabricSet(strong){
  /* 2단계 실사 — 직조 결 + 노멀·러프니스 (모듈에서 1회 생성 후 캐시) */
  const pbrFab = BEO_PBR.tex('fabric', { strong: !!strong }, THREE, maxAniso);
  if (pbrFab) return pbrFab;
  const key = strong ? 'fabric:strong' : 'fabric';
  if (texCache.has(key)) return texCache.get(key);
  const S = 1024;
  const cA = cv2d(S,S), a = cA.getContext('2d');
  const cB = cv2d(S,S), b = cB.getContext('2d');
  const cR = cv2d(S,S), ro = cR.getContext('2d');
  const rand = rng(13);
  a.fillStyle = '#ffffff'; a.fillRect(0,0,S,S);
  b.fillStyle = '#808080'; b.fillRect(0,0,S,S);
  ro.fillStyle = '#f2f2f2'; ro.fillRect(0,0,S,S);

  // 멜란지 구름 얼룩 — 눌린 펠트 특유의 미세한 얼룩 (큰 얼룩은 자재 사진에 없습니다)
  for (let i = 0; i < 190; i++){
    const x = rand()*S, y = rand()*S, r = 14 + rand()*46;
    const dark = rand() < 0.52;
    const g = a.createRadialGradient(x, y, 0, x, y, r);
    const al = 0.008 + rand()*0.016;
    g.addColorStop(0, dark ? `rgba(0,0,0,${al.toFixed(3)})` : `rgba(255,255,255,${(al*1.3).toFixed(3)})`);
    g.addColorStop(1, 'rgba(0,0,0,0)');
    a.fillStyle = g;
    a.beginPath(); a.arc(x, y, r, 0, Math.PI*2); a.fill();
    const gb = b.createRadialGradient(x, y, 0, x, y, r);
    gb.addColorStop(0, dark ? `rgba(60,60,60,${(al*1.5).toFixed(3)})` : `rgba(200,200,200,${(al*1.2).toFixed(3)})`);
    gb.addColorStop(1, 'rgba(0,0,0,0)');
    b.fillStyle = gb;
    b.beginPath(); b.arc(x, y, r, 0, Math.PI*2); b.fill();
  }
  // 섬유 가닥 (멜란지 실) — 눌린 펠트의 잔털
  for (let i = 0; i < 26000; i++){
    const x = rand()*S, y = rand()*S;
    const len = 1.4 + rand()*6.5, ang = rand()*Math.PI;
    const dark = rand() < 0.55;
    const al = 0.028 + rand()*0.085;
    a.strokeStyle = dark ? `rgba(0,0,0,${al.toFixed(3)})` : `rgba(255,255,255,${(al*0.85).toFixed(3)})`;
    a.lineWidth = 0.45 + rand()*0.85;
    a.beginPath(); a.moveTo(x, y); a.lineTo(x + Math.cos(ang)*len, y + Math.sin(ang)*len); a.stroke();
    b.strokeStyle = dark ? `rgba(40,40,40,${(al*1.6).toFixed(3)})` : `rgba(215,215,215,${(al*1.4).toFixed(3)})`;
    b.lineWidth = a.lineWidth;
    b.beginPath(); b.moveTo(x, y); b.lineTo(x + Math.cos(ang)*len, y + Math.sin(ang)*len); b.stroke();
  }
  // 니들펀치 자국 — 아트보드 특유의 바늘 구멍 결
  for (let i = 0; i < 2600; i++){
    const x = rand()*S, y = rand()*S, rr = 0.7 + rand()*1.5;
    a.fillStyle = `rgba(0,0,0,${(0.02 + rand()*0.05).toFixed(3)})`;
    a.beginPath(); a.arc(x, y, rr, 0, Math.PI*2); a.fill();
    a.fillStyle = `rgba(255,255,255,${(0.008 + rand()*0.016).toFixed(3)})`;
    a.beginPath(); a.arc(x + rr*0.9, y + rr*0.9, rr*0.7, 0, Math.PI*2); a.fill();
    b.fillStyle = `rgba(30,30,30,${(0.10 + rand()*0.25).toFixed(3)})`;
    b.beginPath(); b.arc(x, y, rr, 0, Math.PI*2); b.fill();
  }
  /* 판 이음은 텍스처에 넣지 않습니다.
     600 모듈 판 이음은 벽·천장 모두 addArtboardSeams() 가 실제 치수대로 세웁니다.
     (예전엔 0.9m 타일 경계에 이음선이 그려져 규격과 무관한 0.9m 줄눈이 생겼습니다 — 2026-11-29) */
  if (strong){
    /* 화이트 아트보드 강조: 펠트 눌림 얼룩을 한 단계 진하게 */
    for (let i = 0; i < 90; i++){
      const x = rand()*S, y = rand()*S, r = 22 + rand()*70;
      const g2 = a.createRadialGradient(x, y, 0, x, y, r);
      const al = 0.012 + rand()*0.02;
      g2.addColorStop(0, `rgba(120,112,96,${al.toFixed(3)})`);
      g2.addColorStop(1, 'rgba(120,112,96,0)');
      a.fillStyle = g2;
      a.beginPath(); a.arc(x, y, r, 0, Math.PI*2); a.fill();
    }
  }
  // 상단 음영
  const grd = a.createLinearGradient(0, 0, 0, 52);
  grd.addColorStop(0, 'rgba(0,0,0,0.09)');
  grd.addColorStop(1, 'rgba(0,0,0,0)');
  a.fillStyle = grd; a.fillRect(0, 0, S-6, 52);

  const set = {
    map: makeTex(cA), bump: makeTex(cB, {srgb:false}), rough: makeTex(cR, {srgb:false}),
    nrm: makeTex(normalFromHeight(cB, 3.4), {srgb:false})
  };
  texCache.set(key, set);
  return set;
}

/* 외부 백색 알판 — 0.6m 판 이음 + 무광 오렌지필 (1024²) */
function skinSet(){
  /* 실사 PBR 시안 — 오렌지필 노멀·러프니스 세트 */
  const pbr = BEO_PBR.tex('skin', {}, THREE, maxAniso);
  if (pbr) return pbr;
  const key = 'skin';
  if (texCache.has(key)) return texCache.get(key);
  const S = 1024;
  const cA = cv2d(S,S), a = cA.getContext('2d');
  const cB = cv2d(S,S), b = cB.getContext('2d');
  const rand = rng(11);
  a.fillStyle = '#ffffff'; a.fillRect(0,0,S,S);
  b.fillStyle = '#808080'; b.fillRect(0,0,S,S);
  for (let i = 0; i < 9000; i++){
    const x = rand() * S, y = rand() * S, rr = 1 + rand() * 2.6;
    a.fillStyle = `rgba(0,0,0,${(rand() * 0.022).toFixed(3)})`;
    a.beginPath(); a.arc(x, y, rr, 0, Math.PI * 2); a.fill();
    b.fillStyle = `rgba(${rand() < 0.5 ? 40 : 220},${rand() < 0.5 ? 40 : 220},${rand() < 0.5 ? 40 : 220},0.05)`;
    b.beginPath(); b.arc(x, y, rr, 0, Math.PI * 2); b.fill();
  }
  // 판 이음 (오른쪽 = 0.6m)
  a.fillStyle = 'rgba(0,0,0,0.20)'; a.fillRect(S-5, 0, 5, S);
  a.fillStyle = 'rgba(255,255,255,0.85)'; a.fillRect(S-8, 0, 3, S);
  b.fillStyle = 'rgba(30,30,30,0.85)'; b.fillRect(S-4, 0, 4, S);
  const set = { map: makeTex(cA), bump: makeTex(cB, {srgb:false}) };
  texCache.set(key, set);
  return set;
}

/* 천장 안쪽 마감 — 외벽 알판과 같은 무광 화이트 오렌지필이지만 **판 이음선 없음**.
   판 이음은 buildCeilingFace의 600 모듈 줄눈(3D 메시)으로만 그립니다.
   (예전엔 skinSet을 그대로 써서 1.2m 타일 경계가 천장 정가운데에 걸려
    가짜 세로줄이 생겼습니다 — 2026-11-29) */
function ceilSkinSet(){
  const key = 'ceilskin';
  if (texCache.has(key)) return texCache.get(key);
  const S = 1024;
  const cA = cv2d(S,S), a = cA.getContext('2d');
  const rand = rng(11);
  a.fillStyle = '#ffffff'; a.fillRect(0,0,S,S);
  for (let i = 0; i < 9000; i++){
    const x = rand() * S, y = rand() * S, rr = 1 + rand() * 2.6;
    a.fillStyle = `rgba(0,0,0,${(rand() * 0.022).toFixed(3)})`;
    a.beginPath(); a.arc(x, y, rr, 0, Math.PI * 2); a.fill();
  }
  const set = { map: makeTex(cA) };
  texCache.set(key, set);
  return set;
}

/* 라인타공 세로 결 */
function slatSet(base, grain){
  /* 실사 PBR 시안 — 512×2048 결 + 노멀·러프니스 (모듈에서 1회 생성 후 캐시) */
  const pbr = BEO_PBR.tex('slat', { base, grain }, THREE, maxAniso);
  if (pbr) return pbr;
  const key = `slat:${base}:${grain}`;
  if (texCache.has(key)) return texCache.get(key);
  const W = 256, Hh = 1024;
  const cA = cv2d(W, Hh), a = cA.getContext('2d');
  const cB = cv2d(W, Hh), b = cB.getContext('2d');
  const rand = rng(7);
  const [gr,gg,gb] = hexToRgb(grain);
  a.fillStyle = base; a.fillRect(0,0,W,Hh);
  b.fillStyle = '#808080'; b.fillRect(0,0,W,Hh);
  for (let i = 0; i < 220; i++){
    const x = rand() * W;
    const al = 0.02 + rand() * 0.10;
    a.strokeStyle = `rgba(${gr},${gg},${gb},${al.toFixed(3)})`;
    a.lineWidth = 0.4 + rand() * 1.7;
    b.strokeStyle = `rgba(30,30,30,${(al*1.8).toFixed(3)})`;
    b.lineWidth = a.lineWidth;
    let y = -20, xx = x;
    a.beginPath(); b.beginPath();
    a.moveTo(xx, y); b.moveTo(xx, y);
    while (y < Hh + 20){
      y += 50 + rand() * 120;
      xx = x + Math.sin(y * 0.01 + i) * (0.6 + rand() * 1.4) + (rand()-0.5) * 1.2;
      a.lineTo(xx, y); b.lineTo(xx, y);
    }
    a.stroke(); b.stroke();
  }
  /* 라인타공 결의 기공 — 세로 결을 따라 아주 짧은 검은 점을 섮어
     가까이서 볼 때 목재 살이 매끈한 플라스틱처럼 보이지 않게 합니다. */
  for (let i = 0; i < 1800; i++){
    const x = rand() * W, y = rand() * Hh;
    const ln = 0.8 + rand() * 3.2;
    a.fillStyle = `rgba(${gr},${gg},${gb},${(0.06 + rand() * 0.16).toFixed(3)})`;
    a.fillRect(x, y, 0.8 + rand() * 0.9, ln);
    b.fillStyle = `rgba(24,24,24,${(0.12 + rand() * 0.26).toFixed(3)})`;
    b.fillRect(x, y, 1, ln);
  }
  /* 결을 따라 흐르는 은은한 광택 띠 — 반투명 우레탄 마감의 반사 결 */
  for (let i = 0; i < 26; i++){
    const x = rand() * W;
    const g2 = a.createLinearGradient(x - 3, 0, x + 3, 0);
    g2.addColorStop(0, 'rgba(255,255,255,0)');
    g2.addColorStop(0.5, `rgba(255,252,244,${(0.03 + rand() * 0.05).toFixed(3)})`);
    g2.addColorStop(1, 'rgba(255,255,255,0)');
    a.fillStyle = g2;
    a.fillRect(x - 3, 0, 6, Hh);
  }

  const set = {
    map: makeTex(cA), bump: makeTex(cB, {srgb:false}),
    nrm: makeTex(normalFromHeight(cB, 2.4), {srgb:false})
  };
  texCache.set(key, set);
  return set;
}

/* ---- 세로결 라인타공 2단 하단 패널 — 홈 3㎜ · 피치 32㎜ 비율 절차적 텍스처 ----
   실제 라인타공의 단면(목재 홈 사이로 흑색 흡음 펠트)을 그대로 그립니다.
   1타일 = 128㎜(피치 4칸) × 256㎜ · 256×512px (2px/㎜) — 벽마다 repeat 만 바꿔 재사용합니다.
   평면 1장에 텍스처 1장이라 드로우콜·지오메트리가 거의 늘지 않습니다 (기존 인스턴스 15~40개 대체). */
function linePerfSet(hex, grain, side){
  const key = `lineperf:${hex}:${grain}:${side ? 1 : 0}`;
  if (texCache.has(key)) return texCache.get(key);
  const W = 256, Hh = 512;
  const PITCH = 64, GROOVE = 6;        // 32mm·3mm × 2px/mm
  const cA = cv2d(W, Hh), a = cA.getContext('2d');
  const cB = cv2d(W, Hh), b = cB.getContext('2d');
  const rand = rng(23);
  const [gr, gg, gb] = hexToRgb(grain);
  a.fillStyle = hex; a.fillRect(0, 0, W, Hh);
  b.fillStyle = '#c8c8c8'; b.fillRect(0, 0, W, Hh);

  /* 목재 살 — 세로 결(줄기의 미세한 흔들림 + 기공) */
  for (let i = 0; i < 190; i++){
    const x = rand() * W;
    const al = 0.035 + rand() * 0.13;
    a.strokeStyle = `rgba(${gr},${gg},${gb},${al.toFixed(3)})`;
    a.lineWidth = 0.45 + rand() * 1.7;
    b.strokeStyle = `rgba(40,40,40,${(al * 1.5).toFixed(3)})`;
    b.lineWidth = a.lineWidth;
    let y = -20, xx = x;
    a.beginPath(); b.beginPath(); a.moveTo(xx, y); b.moveTo(xx, y);
    while (y < Hh + 20){
      y += 46 + rand() * 110;
      xx = x + Math.sin(y * 0.011 + i) * (0.5 + rand() * 1.2) + (rand() - 0.5) * 1.0;
      a.lineTo(xx, y); b.lineTo(xx, y);
    }
    a.stroke(); b.stroke();
  }
  /* 진한 결무늬 몇 가닥 — 멀리서도 목재로 읽히게 */
  for (let i = 0; i < 26; i++){
    const x = rand() * W;
    a.strokeStyle = `rgba(${gr},${gg},${gb},${(0.10 + rand() * 0.12).toFixed(3)})`;
    a.lineWidth = 1.2 + rand() * 2.2;
    let y = -20, xx = x;
    a.beginPath(); a.moveTo(xx, y);
    while (y < Hh + 20){ y += 60 + rand() * 130; xx = x + Math.sin(y * 0.008 + i) * (1.2 + rand() * 1.8); a.lineTo(xx, y); }
    a.stroke();
  }
  for (let i = 0; i < 1600; i++){
    const x = rand() * W, y = rand() * Hh, ln = 0.8 + rand() * 3.0;
    a.fillStyle = `rgba(${gr},${gg},${gb},${(0.06 + rand() * 0.16).toFixed(3)})`;
    a.fillRect(x, y, 0.8 + rand() * 0.9, ln);
    b.fillStyle = `rgba(50,50,50,${(0.12 + rand() * 0.22).toFixed(3)})`;
    b.fillRect(x, y, 1, ln);
  }
  /* 전체에 따뜻한 우레탄 glaze 한 겹 — 밝은 베이지 아트보드와 확실히 갈리는 목재 톤 */
  a.fillStyle = 'rgba(132,84,36,0.055)'; a.fillRect(0, 0, W, Hh);
  /* 칸(목재 살)마다 명도를 1~3% 씩 다르게 — 같은 결이 반복되는 티를 지우고,
     가는면 가운데는 볼록하게, 홈 쪽 모서리는 틀어지게(가로 그라데이션) 입체감을 줍니다 */
  for (let k = -1; k <= 4; k++){
    const sx = k * PITCH;
    const dk = ((k * 37) % 5 - 2) / 100;
    a.fillStyle = dk >= 0 ? `rgba(255,250,240,${dk.toFixed(3)})` : `rgba(30,24,16,${(-dk).toFixed(3)})`;
    a.fillRect(sx + GROOVE, 0, PITCH - GROOVE, Hh);
    const gv = a.createLinearGradient(sx + GROOVE, 0, sx + PITCH, 0);
    gv.addColorStop(0, 'rgba(40,24,8,0.22)');
    gv.addColorStop(0.14, 'rgba(255,244,224,0.11)');
    gv.addColorStop(0.42, 'rgba(255,255,255,0)');
    gv.addColorStop(0.86, 'rgba(50,30,10,0.06)');
    gv.addColorStop(1, 'rgba(24,14,4,0.26)');
    a.fillStyle = gv; a.fillRect(sx + GROOVE, 0, PITCH - GROOVE, Hh);
    /* 같은 볼록 단면을 범프에도 — 양 턱은 낮고 가운데는 높게 */
    const bv = b.createLinearGradient(sx + GROOVE, 0, sx + PITCH, 0);
    bv.addColorStop(0, 'rgba(30,30,30,0.55)');
    bv.addColorStop(0.30, 'rgba(228,228,228,0.55)');
    bv.addColorStop(0.70, 'rgba(214,214,214,0.35)');
    bv.addColorStop(1, 'rgba(30,30,30,0.60)');
    b.fillStyle = bv; b.fillRect(sx + GROOVE, 0, PITCH - GROOVE, Hh);
    /* 홈 — 흑색 흡음 펠트 바닥 + 좌측 그늘 + 우측 모서리 하이라이트 (문지는 파인 홈) */
    /* 왼쪽 살의 끝면이 지는 그늘 */
    const shL = a.createLinearGradient(sx - 5, 0, sx, 0);
    shL.addColorStop(0, 'rgba(20,16,10,0)'); shL.addColorStop(1, 'rgba(20,16,10,0.34)');
    a.fillStyle = shL; a.fillRect(sx - 5, 0, 5, Hh);
    /* 홈 바닥(흑색 흡음 펠트) */
    a.fillStyle = '#14130F'; a.fillRect(sx, 0, GROOVE, Hh);
    const grd = a.createLinearGradient(sx, 0, sx + GROOVE, 0);
    grd.addColorStop(0, 'rgba(0,0,0,0.55)'); grd.addColorStop(0.55, 'rgba(46,42,34,0.30)'); grd.addColorStop(1, 'rgba(0,0,0,0.25)');
    a.fillStyle = grd; a.fillRect(sx, 0, GROOVE, Hh);
    /* 홈 오른쪽 턱에 걸리는 빛 */
    const hiR = a.createLinearGradient(sx + GROOVE, 0, sx + GROOVE + 3, 0);
    hiR.addColorStop(0, 'rgba(255,249,236,0.26)'); hiR.addColorStop(1, 'rgba(255,249,236,0)');
    a.fillStyle = hiR; a.fillRect(sx + GROOVE, 0, 3, Hh);
    /* 범프 — 홈은 깊고(검정) 살은 높다(밝음), 양쪽 턱은 경사 */
    const bsh = b.createLinearGradient(sx - 3, 0, sx, 0);
    bsh.addColorStop(0, 'rgba(200,200,200,0)'); bsh.addColorStop(1, 'rgba(0,0,0,0.80)');
    b.fillStyle = bsh; b.fillRect(sx - 3, 0, 3, Hh);
    b.fillStyle = '#101010'; b.fillRect(sx, 0, GROOVE, Hh);
    const bhi = b.createLinearGradient(sx + GROOVE, 0, sx + GROOVE + 3, 0);
    bhi.addColorStop(0, 'rgba(60,60,60,0.75)'); bhi.addColorStop(1, 'rgba(200,200,200,0)');
    b.fillStyle = bhi; b.fillRect(sx + GROOVE, 0, 3, Hh);
  }
  const rx = 1 / (PITCH * 4 / 2000), ry = 1 / (Hh / 2000);   // 1타일 = 128㎜ × 256㎜
  const set = {
    map: makeTex(cA, { rep: [rx, ry] }),
    bump: makeTex(cB, { rep: [rx, ry], srgb: false }),
    nrm: makeTex(normalFromHeight(cB, 3.0), { rep: [rx, ry], srgb: false })
  };
  texCache.set(key, set);
  return set;
}
/* 세로결 라인타공 재질 — 공유 캐시(색·결·면 구분만 다름) */
function linePerfMaterial(hex, grain, side){
  const sd = side || THREE.FrontSide;
  return sharedMat(`lineperf:${hex}:${grain}:${sd}`, () => {
    const set = linePerfSet(hex, grain, sd === THREE.DoubleSide);
    return new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      map: set.map,
      normalMap: set.nrm, normalScale: new THREE.Vector2(1.10, 1.10),
      bumpMap: set.bump, bumpScale: 0.0020,
      roughness: 0.48, metalness: 0.02,
      envMapIntensity: 0.55,
      clearcoat: 0.30, clearcoatRoughness: 0.42,
      side: sd
    });
  });
}

/* LED 확산판 — 중심이 밝고 가장자리로 부드럽게 떨어지는 발광 */
function diffuserTexture(){
  const key = 'diffuser';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(256,256), g = c.getContext('2d');
  g.fillStyle = '#8a8a8a'; g.fillRect(0,0,256,256);
  const grad = g.createRadialGradient(128,128,4,128,128,126);
  grad.addColorStop(0, '#ffffff');
  grad.addColorStop(0.55, '#f2f2f2');
  grad.addColorStop(0.86, '#c9c9c9');
  grad.addColorStop(1, '#9a9a9a');
  g.fillStyle = grad; g.fillRect(0,0,256,256);
  const t = makeTex(c);
  texCache.set(key, t);
  return t;
}

/* 빛 번짐 (가산) */
function glowTexture(){
  const key = 'glow';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(256,256), g = c.getContext('2d');
  const grad = g.createRadialGradient(128,128,0,128,128,128);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.12, 'rgba(255,250,240,0.82)');
  grad.addColorStop(0.34, 'rgba(255,244,226,0.34)');
  grad.addColorStop(0.66, 'rgba(255,240,218,0.10)');
  grad.addColorStop(1, 'rgba(255,236,210,0)');
  g.fillStyle = grad; g.fillRect(0,0,256,256);
  const t = makeTex(c);
  texCache.set(key, t);
  return t;
}

/* 지운 함수 (2026-12-30): 레일등 빛 기둥(beamTexture)과 벽면 그레이즈 평면(grazeTexture)은
   가짜 사각 패치·하현 콘 잔상의 원인이라 걷어 냈습니다 — 빛은 스포트라이트·발광으로만 냅니다. */

/* 방 안쪽 모서리 음영용 가로 그라디언트 (왼쪽이 진하고 오른쪽으로 사라짐) */
function cornerShadeTex(flip){
  const key = flip ? 'corners:r' : 'corners:l';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(64, 8), g = c.getContext('2d');
  const grad = flip ? g.createLinearGradient(64, 0, 0, 0) : g.createLinearGradient(0, 0, 64, 0);
  grad.addColorStop(0, 'rgba(12,12,10,0.55)');
  grad.addColorStop(0.35, 'rgba(12,12,10,0.20)');
  grad.addColorStop(0.7, 'rgba(12,12,10,0.05)');
  grad.addColorStop(1, 'rgba(12,12,10,0)');
  g.fillStyle = grad; g.fillRect(0, 0, 64, 8);
  const t = makeTex(c, { srgb: false });
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  texCache.set(key, t);
  return t;
}
/* 마루 바닥 주변부 어둡힘 — 벽과 만나는 둘레를 살짝 죽여 방이 땅에 붙어 보이게 합니다 */
function floorAoTexture(){
  const key = 'floorao';
  if (texCache.has(key)) return texCache.get(key);
  const S = 256;
  const c = cv2d(S, S), g = c.getContext('2d');
  g.clearRect(0, 0, S, S);
  const edge = 46;
  const band = (x, y, w, h, x0, y0, x1, y1) => {
    const gr = g.createLinearGradient(x0, y0, x1, y1);
    gr.addColorStop(0, 'rgba(8,9,8,0.40)');
    gr.addColorStop(0.45, 'rgba(8,9,8,0.13)');
    gr.addColorStop(1, 'rgba(8,9,8,0)');
    g.fillStyle = gr;
    g.fillRect(x, y, w, h);
  };
  band(0, 0, edge, S, 0, 0, edge, 0);
  band(S - edge, 0, edge, S, S, 0, S - edge, 0);
  band(0, 0, S, edge, 0, 0, 0, edge);
  band(0, S - edge, S, edge, 0, S, 0, S - edge);
  const t = makeTex(c, { srgb: false });
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  texCache.set(key, t);
  return t;
}
/* 벽 모서리 음영 — 벽 안쪽 면에 양쪽 끝에서 안으로 사라지는 띠를 대어
   모서리가 똑같이 밝아 납작해 보이는 것을 막습니다. */
function addCornerAO(g, width, zFront){
  const h = WALL_TOP + 0.10, w = 0.14;
  [-1, 1].forEach(s => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ map: cornerShadeTex(s > 0), transparent: true, depthWrite: false })
    );
    m.position.set(s * (width/2 - w/2), (WALL_TOP - 0.12)/2 + 0.02, zFront);
    m.renderOrder = 2;
    g.add(m);
  });
}

/* 접지 그림자 */
function contactTexture(){
  const key = 'contact';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(512,512), g = c.getContext('2d');
  const grad = g.createRadialGradient(256,256,10,256,256,252);
  grad.addColorStop(0, 'rgba(6,8,10,0.80)');
  grad.addColorStop(0.34, 'rgba(6,8,10,0.46)');
  grad.addColorStop(0.62, 'rgba(6,8,10,0.16)');
  grad.addColorStop(1, 'rgba(6,8,10,0)');
  g.fillStyle = grad; g.fillRect(0,0,512,512);
  const t = makeTex(c);
  texCache.set(key, t);
  return t;
}

/* 스튜디오 바닥 반사광 */
function floorGlowTexture(){
  const key = 'floorglow';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(512,512), g = c.getContext('2d');
  const grad = g.createRadialGradient(256,256,6,256,256,250);
  grad.addColorStop(0, 'rgba(214,224,230,0.30)');
  grad.addColorStop(0.42, 'rgba(190,202,210,0.12)');
  grad.addColorStop(1, 'rgba(150,164,174,0)');
  g.fillStyle = grad; g.fillRect(0,0,512,512);
  const t = makeTex(c);
  texCache.set(key, t);
  return t;
}

/* 바닥 걸레받이 접지 음영 */
function baseShadowTexture(){
  const key = 'baseshadow';
  if (texCache.has(key)) return texCache.get(key);
  const c = cv2d(16,128), g = c.getContext('2d');
  const grad = g.createLinearGradient(0,128,0,0);
  grad.addColorStop(0, 'rgba(10,12,14,0.46)');
  grad.addColorStop(0.42, 'rgba(10,12,14,0.15)');
  grad.addColorStop(1, 'rgba(10,12,14,0)');
  g.fillStyle = grad; g.fillRect(0,0,16,128);
  const t = makeTex(c);
  texCache.set(key, t);
  return t;
}

/* ---- 아트보드 판 이음 (밸 V홈) ----
   실사 사진(clinic-interior-cob · interior-academy-clean)의 이음매를 그대로 옮깁니다:
   한쪽은 빛을 받은 밝은 모따기 면, 가운데는 어두운 심, 반대쪽은 옅게 번지는 음영.
   판 색(연베이지·진베이지·연그레이·진그레이·화이트·블랙)이 달라도 경계가 남도록
   어두운 심과 밝은 면을 함께 그립니다. */
const SEAM_BAND = 0.022;    // 이음 대 전체 폭(m) — 심 약 2.5∼3㎜ · 빛 약 1.5㎜ · 음영 약 6㎜
const AB_MOD = 0.6;         // 아트보드 원판 가로 모듈(m) — 도면 600 분할과 같은 값
function seamBandTexture(alongV){
  const key = alongV ? 'seamband:v' : 'seamband:h';
  if (texCache.has(key)) return texCache.get(key);
  const W = alongV ? 4 : 64, Hh = alongV ? 64 : 4;
  const c = cv2d(W, Hh), g = c.getContext('2d');
  const grad = alongV ? g.createLinearGradient(0, 0, 0, Hh) : g.createLinearGradient(0, 0, W, 0);
  grad.addColorStop(0.000, 'rgba(0,0,0,0)');
  grad.addColorStop(0.100, 'rgba(0,0,0,0.10)');
  grad.addColorStop(0.300, 'rgba(0,0,0,0.22)');
  grad.addColorStop(0.400, 'rgba(0,0,0,0.34)');
  grad.addColorStop(0.440, 'rgba(255,255,255,0.10)');
  grad.addColorStop(0.480, 'rgba(0,0,0,0.60)');
  grad.addColorStop(0.580, 'rgba(0,0,0,0.60)');
  grad.addColorStop(0.640, 'rgba(0,0,0,0.28)');
  grad.addColorStop(0.820, 'rgba(0,0,0,0.10)');
  grad.addColorStop(1.000, 'rgba(0,0,0,0)');
  g.fillStyle = grad; g.fillRect(0, 0, W, Hh);
  const t = makeTex(c, { srgb: true });
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  texCache.set(key, t);
  return t;
}
function seamBandMat(alongV){
  return new THREE.MeshBasicMaterial({
    map: seamBandTexture(alongV), transparent: true, depthWrite: false, opacity: 0.95
  });
}
/* 벽 아트보드 판 이음 — 실제 자재 규격(600 모듈 + 자투리 1개)대로 세우고,
   100㎜ 미만으로 남는 끝 조각은 안쪽 판에 합칩니다(도면 발주 규칙과 동일).
   문·시창 개구부에 걸리는 이음은 세우지 않고, 창 위·아래는 따로 긋습니다. */
function addArtboardSeams(parent, width, openings, opts){
  const o = opts || {};
  const y0 = (o.y0 != null) ? o.y0 : -0.12, y1 = (o.y1 != null) ? o.y1 : WALL_TOP;
  const z = (o.z != null) ? o.z : wallDesc('back').zIn + 0.0016;
  const fromLeft = (o.fromLeft !== false);
  const list = openings || [];
  const mat = seamBandMat(false);
  for (let a = AB_MOD; a < width - 0.1 + 1e-9; a += AB_MOD){
    const x = fromLeft ? (-width/2 + a) : (width/2 - a);
    let segs = [[y0, y1]];
    list.forEach(op => {
      if (x < op.x0 - 0.045 || x > op.x0 + op.w + 0.045) return;
      if (op.y0 < 0.05){ segs = []; return; }     // 바닥까지 트인 문 개구부 — 이음 없음
      const next = [];
      segs.forEach(([b0, b1]) => {
        if (b1 <= op.y0 || b0 >= op.y0 + op.h){ next.push([b0, b1]); return; }
        if (b0 < op.y0) next.push([b0, op.y0]);
        if (b1 > op.y0 + op.h) next.push([op.y0 + op.h, b1]);
      });
      segs = next;
    });
    segs.forEach(([b0, b1]) => {
      const len = b1 - b0;
      if (len < 0.05) return;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(SEAM_BAND, len), mat);
      m.position.set(x, (b0 + b1)/2, z);
      m.renderOrder = 3;
      parent.add(m);
    });
  }
}

/* ---- 시창 X 위치 — 600 모듈 아트보드 이음선 정렬 (2026-12-07) ----
   addArtboardSeams() 가 세우는 판 이음은 k * 0.6m, 좌벽·후면은 왼쪽 끝부터(fromLeft),
   우벽만 오른쪽 끝부터입니다. 창의 좌·우 테두리를 그 이음선에 얹는 후보 중
   창 중심이 벽 중앙(0)에 가장 가까운 것을 고르고, 양옆에 벽이 남지 않는
   (WIN_EDGE_MIN 미만) 후보는 버립니다. 600 배수가 아닌 창(800)은 한쪽 테두리만
   이음선에 맞고, 맞출 수 없는 좁은 벽에서는 중앙으로 돌아갑니다. */
const WIN_EDGE_MIN = 0.14;   // 시창 양옆 최소 벽 여유(m) — 시창에 벽을 박지 않는다(110~150㎜)
function windowX0For(winWall, width, winW){
  const fromLeft = (winWall !== 'right');
  const lim = width/2 - WIN_EDGE_MIN;
  let best = null, bestD = Infinity;
  const tryX = x0 => {
    if (x0 < -lim - 1e-9 || x0 + winW > lim + 1e-9) return;
    const d = Math.abs(x0 + winW/2);
    if (d < bestD - 1e-9){ bestD = d; best = x0; }
  };
  for (let a = AB_MOD; a < width - 0.1 + 1e-9; a += AB_MOD){
    const x = fromLeft ? (-width/2 + a) : (width/2 - a);
    tryX(x);             // 창 왼쪽 테두리를 이음선에
    tryX(x - winW);      // 창 오른쪽 테두리를 이음선에
  }
  return (best == null) ? -winW/2 : best;
}

/* ---- 스튜디오 환경맵 (PMREM) ---- */
function buildStudioEnv(){
  const s = new THREE.Scene();
  const shellGeo = new THREE.BoxGeometry(1,1,1);
  shellGeo.deleteAttribute('uv');
  const shell = new THREE.Mesh(shellGeo, new THREE.MeshStandardMaterial({
    color: 0x6a7278, roughness: 1, metalness: 0, side: THREE.BackSide
  }));
  shell.scale.set(20, 10, 20);
  s.add(shell);

  const panel = (w, h, d, x, y, z, color, power) => {
    const g = new THREE.BoxGeometry(1,1,1);
    g.deleteAttribute('uv');
    const m = new THREE.MeshStandardMaterial({
      color: 0x000000, emissive: color, emissiveIntensity: power, roughness: 1, metalness: 0
    });
    const mesh = new THREE.Mesh(g, m);
    mesh.scale.set(w,h,d);
    mesh.position.set(x,y,z);
    s.add(mesh);
  };
  // 천장 대형 소프트박스 (부드러운 상단 하이라이트)
  panel(9.0, 0.3, 7.0, 0, 4.55, 0, 0xffffff, 2.6);
  // 좌측 대형 스트립 (차가운 키)
  panel(0.3, 5.6, 8.6, -9.2, 1.6, 0.4, 0xeef4ff, 1.7);
  // 우측 스트립 (따뜻한 필)
  panel(0.3, 4.4, 9.2, 9.2, 1.3, 0.8, 0xfff1da, 1.25);
  // 뒤쪽 림 패널
  panel(7.0, 3.4, 0.3, 0, 2.4, -9.2, 0xdfeaf3, 0.7);
  // 앞쪽 낮은 반사 (바닥 바운스)
  panel(8.0, 0.3, 6.0, 0.6, -4.7, 1.0, 0x9aa2a8, 0.30);
  return s;
}

/* ---- 스튜디오 환경맵(PMREM) + 바닥 반사 타깃 — 처음과 컨텍스트 복구 때 같이 씁니다 ---- */
function buildStudioEnvironment(){
  if (!renderer || !scene) return;
  try {
    if (reflRT){ reflRT.dispose(); reflRT = null; }
    reflRT = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: true, stencilBuffer: false, samples: 0 });
    reflRT.texture.minFilter = THREE.LinearFilter;
    reflRT.texture.magFilter = THREE.LinearFilter;
    reflRT.texture.generateMipmaps = false;
  } catch (_) { reflRT = null; }
  try {
    if (pmrem){ pmrem.dispose(); pmrem = null; }
    if (envRT){ envRT.dispose(); envRT = null; }
    pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    const envScene = buildStudioEnv();
    envRT = pmrem.fromScene(envScene, 0.035);
    scene.environment = envRT.texture;
    /* 실사 PBR 시안 — 절차적 Studio HDRI(중립 주광)로 교체. 실패하면 위에서 구운 환경맵을
       그대로 씁니다(구 configurator.js 와 같은 폴백 경로). */
    if (window.BEO_PBR){
      const pbrEnv = window.BEO_PBR.installEnv({ THREE, renderer, pmrem, scene, oldRT: envRT });
      if (pbrEnv) envRT = pbrEnv;      /* 컨텍스트 복구 뒤에도 유효한 환경맵을 가리키게 */
    }
    envScene.traverse(o => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
    });
  } catch (_) { /* 환경맵을 못 구우면 직접 조명만으로 계속 그립니다 */ }
}

/* 컨텍스트가 끊긴 '그 순간' 이전 컨텍스트의 GPU 자원을 정리합니다 (2026-12-31 P3-⑤).
   복구된 컨텍스트에서 이전 객체를 dispose() 하면 three 의 옛 dispose 리스너가 죽은 컨텍스트의
   버퍼·텍스처·VAO·셰이더를 지우려 들어
     `WebGL: INVALID_OPERATION: delete: object does not belong to this context`
     `WebGL: INVALID_OPERATION: deleteVertexArray: object does not belong to this context`
   경고를 1회 복구에 200건 넘게 쏟았습니다(2026-12-31 감사 P3-⑤).
   컨텍스트가 끊긴 동안의 GL 호출은 사양상 no-op(경고 0)이라, 이 시점에 미리 dispose 해
   리스너를 떼어 두면 복구된 컨텍스트에서는 새로 만든 객체만 다룹니다(세대 분리). */
function releaseOldContextGL(){
  if (!renderer || !scene) return;
  const gl = renderer.getContext ? renderer.getContext() : null;
  if (!gl || typeof gl.isContextLost !== 'function' || !gl.isContextLost()) return;
  /* 이전 컨텍스트의 환경맵·반사 타깃 — 다시 구울 것이므로 버립니다 */
  try { if (reflRT){ reflRT.dispose(); reflRT = null; } } catch (_) {}
  try { if (pmrem){ pmrem.dispose(); pmrem = null; } } catch (_) {}
  try { if (envRT){ envRT.dispose(); envRT = null; } } catch (_) {}
  try { scene.environment = null; } catch (_) {}
  /* 부스·악기 리그·치수 가이드·방 경계 — rebuild 가 다시 dispose 하려는 객체를 미리 정리 */
  try { disposeBooth(); } catch (_) {}
  try { if (dimGuide.group){ disposeDimGuideGroup(dimGuide.group); dimGuide.group = null; } } catch (_) {}
  try { if (lab.group || lab.gauge || lab.guide) labClear(); } catch (_) {}
  try { if (roomCheck.group){ scene.remove(roomCheck.group); disposeGroupMeshes(roomCheck.group); roomCheck.group = null; } } catch (_) {}
  /* PBR 모듈 캐시(재질·텍스처·접촉 그림자 메시)도 끊긴 동안 버립니다 */
  try { if (window.BEO_PBR && window.BEO_PBR.resetGL) window.BEO_PBR.resetGL(scene); } catch (_) {}
  /* 씬에 남은 옛 텍스처 — 새 컨텍스트에서는 three 가 다시 올리므로 옛 리스너만 떼어 냅니다 */
  try {
    collectSceneTextures().forEach(t => {
      if (!t || t.isRenderTargetTexture) return;
      if (t.userData && t.userData._keep) return;
      try { t.dispose(); } catch (_) {}
    });
  } catch (_) {}
}

/* 컨텍스트 복구 (2026-12-31) — 컨텍스트를 잃으면 GPU 자원이 통째로 사라집니다. three 는
   텍스처·셰이더를 다시 올려 주지만, PMREM 환경맵과 반사 타깃은 다시 구워 주지 않아
   복구 후 화면이 어둑하게 죽었습니다(실내 벽·천장이 칠흑으로 — 2026-12-31 PR #502 QA).
   환경맵을 다시 굽고 부스를 재구성합니다. 구 configurator.js(c91~ff6e498 이전) 가 갖고 있던
   복구 경로를 configurator-beta.js 로 옮겨 왔습니다. */
function restoreGLResources(){
  if (!renderer || !scene) return;
  /* 아직 컨텍스트가 살아나지 않았으면 아무것도 다시 짓지 않습니다 */
  const glNow = renderer.getContext ? renderer.getContext() : null;
  if (glNow && typeof glNow.isContextLost === 'function' && glNow.isContextLost()) return;
  shadowDirty = true;
  const before = collectSceneTextures();
  buildStudioEnvironment();
  /* PBR 모듈이 캐시한 재질·텍스처와 접촉 그림자 메시도 함께 버립니다 — 캐시된 재질을
     그대로 쓰면 복구 뒤 검게 남을 수 있습니다(아래 _sharedMats 를 비우는 것과 같은 원칙). */
  try { if (window.BEO_PBR && window.BEO_PBR.resetGL) window.BEO_PBR.resetGL(scene); } catch (_) {}
  /* 절차 텍스처 캐시를 비우고 부스를 새로 만듭니다 — 복구 뒤에는 이미 올린 것으로 기록된
     텍스처를 다시 올리지 않아, 같은 그림이라도 새 텍스처 객체로 만들어야 살아납니다. */
  try { texCache.clear(); } catch (_) {}
  try { Object.keys(_sharedMats).forEach(k => { delete _sharedMats[k]; }); } catch (_) {}
  try { _perfCache.clear(); } catch (_) {}
  try { _abTexSets.clear(); } catch (_) {}
  try { rebuild(); } catch (_) {}
  /* rebuild 가 건드리지 않는 배경·바닥처럼 처음 한 번만 만든 객체의 텍스처는 Source 를 새로 */
  refreshSceneTextures();
  releaseUnusedTextures(before);
  invalidate(3);
}

/* 씬이 쓰는 Texture 를 모읍니다 */
function collectSceneTextures(){
  const set = new Set();
  if (!scene) return set;
  scene.traverse(o => {
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    mats.forEach(m => {
      if (!m) return;
      Object.keys(m).forEach(k => { const v = m[k]; if (v && v.isTexture) set.add(v); });
      if (m.uniforms) Object.keys(m.uniforms).forEach(k => {
        const v = m.uniforms[k] && m.uniforms[k].value;
        if (v && v.isTexture) set.add(v);
      });
    });
  });
  return set;
}

/* 복구 전에 쓰던 텍스처 중 지금 씬 어느 재질도 쓰지 않고, 그 원본(source)조차 안 쓰는 것만
   GPU 에서 놓아 줍니다 — 원본을 공유하는 텍스처를 함부로 dispose 하면 살아 있는 벽까지
   검게 되므로 source 까지 확인합니다. */
function releaseUnusedTextures(before){
  if (!scene || !before || !before.size) return;
  const now = collectSceneTextures();
  const liveSources = new Set();
  now.forEach(t => { if (t.source) liveSources.add(t.source); });
  before.forEach(t => {
    if (now.has(t)) return;
    if (t.source && liveSources.has(t.source)) return;
    try { t.dispose(); } catch (_) {}
  });
}

/* 컨텍스트 복구 후 텍스처 다시 올리기 — 텍스처 객체와 그림은 그대로 두고 같은 그림으로
   Source 만 새로 갈아 끼웁니다(원본을 clone() 해 쓰는 텍스처들이 GPU 텍스처 하나를 공유하던
   구조는 그대로 유지). */
function refreshSceneTextures(){
  if (!scene) return;
  const srcMap = new Map();
  const freshSource = (src) => {
    if (!src) return src;
    if (!srcMap.has(src)) srcMap.set(src, new THREE.Source(src.data));
    return srcMap.get(src);
  };
  const seenMat = new Set();
  const fix = (tex) => {
    if (!tex || !tex.isTexture || tex.isRenderTargetTexture) return tex;
    if (!tex.image || !tex.source) return tex;
    tex.source = freshSource(tex.source);
    tex.needsUpdate = true;
    return tex;
  };
  scene.traverse(o => {
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    mats.forEach(m => {
      if (!m || seenMat.has(m)) return;
      seenMat.add(m);
      Object.keys(m).forEach(k => { const v = m[k]; if (v && v.isTexture) m[k] = fix(v); });
      if (m.uniforms) Object.keys(m.uniforms).forEach(k => {
        const v = m.uniforms[k] && m.uniforms[k].value;
        if (v && v.isTexture) m.uniforms[k].value = fix(v);
      });
      m.needsUpdate = true;
    });
  });
}

/* ---- 씬 초기화 ---- */
function initScene(){
  renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: false
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, pixelRatioCap()));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = TUNE.exposure;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  /* 그림자맵은 매 프레임 다시 그리지 않습니다 — 구조·조명·벽 가시성·문 여닫이가
     바뀔 때만 shadowMap.needsUpdate 로 한 번 계산합니다. */
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  /* GPU 컨텍스트 회수 대응 (2026-12-10 — 태블릿 제보 "3D 외관 로딩이 끊긴다").
     아이패드 사파리는 다른 앱을 다녀오거나 메모리가 부족하면 WebGL 컨텍스트를 회수합니다.
     그대로 두면 캔버스가 빈 채로 남아 3D 가 '끊긴' 것처럼 보입니다.
     · 잃는 순간엔 기본 동작을 막고(그래야 복구됩니다) 로딩 문구를 다시 올립니다
     · 돌아오면 다음 프레임을 예약해 그림을 다시 그리고 문구를 내립니다 */
  let ctxLostT = 0;             /* 복구를 기다리는 타이머 — 끝내 안 돌아오면 로딩 화면에 갇히지 않게 */
  canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    ctxLost = true;
    ctxRestoring = true;
    ctxRebuilt = false;
    /* 2026-12-31 — 이전 컨텍스트 세대의 GPU 자원은 끊긴 지금 정리합니다(복구 후 dispose 경고 0건) */
    try { releaseOldContextGL(); } catch (_) {}
    const l = $('#stageLoad');
    if (l){ l.classList.remove('off'); l.classList.remove('failed'); }
    stageMsg('3D 화면을 다시 그리고 있습니다');
    clearTimeout(ctxLostT);
    ctxLostT = setTimeout(() => {
      /* 2026-12-31 — 손실 중 three render() 가 조용히 return 하는 것을 '복구됨'으로 오판해
         10ms 만에 안내를 닫던 버그. 실제 contextrestored·isContextLost()===false 로만 닫습니다. */
      if (!ctxRestoring || !ctxLost) return;
      ctxRestoring = false;
      /* 예전에는 여기서 stageLoad 를 'off' 로 꺼 버려 실패 문구가 화면에 보이지 않았습니다.
         복구되지 않았으면 로딩 화면을 그대로 두고(스피너만 멈춤) 실패 안내를 보여 줍니다. */
      const ld = $('#stageLoad');
      if (ld) ld.classList.add('failed');
      stageMsg('3D 화면을 되찾지 못했습니다 — 새로 고침하면 이어집니다. 옵션과 견적은 그대로 쓸 수 있습니다');
    }, 12000);
  });
  canvas.addEventListener('webglcontextrestored', () => {
    clearTimeout(ctxLostT);
    ctxLost = false;
    ctxRestoring = true;      /* 실제 복구 이벤트 — 재구성·첫 그림이 확인될 때까지 안내를 유지합니다 */
    ctxRebuilt = false;
    const l = $('#stageLoad');
    if (l){ l.classList.remove('off'); l.classList.remove('failed'); }
    stageMsg('3D 화면을 다시 그리고 있습니다');
    sizeReady = false;
    shadowDirty = true;
    /* 복구 직후 같은 틱에서는 렌더러가 아직 새 GL 상태를 다 세우기 전입니다. 한 박자 뒤에
       환경맵을 다시 굽고 부스를 재구성해야 텍스처가 새 컨텍스트에 정상으로 올라갑니다.
       (2026-12-31 PR #502 — 구 configurator.js 가 갖고 있던 복구 경로를 되살렸습니다) */
    setTimeout(() => {
      try { restoreGLResources(); } catch (err) { console.warn('[3D] 컨텍스트 복구 중 오류:', err && (err.message || err)); }
      /* 복구의 어느 단계가 실패해도 다음 프레임은 반드시 예약합니다 — 안 그러면
         '다시 그리고 있습니다' 문구가 영원히 남습니다 (2026-12-14 안정화) */
      try { onResize(); } catch (err) { console.warn('[3D] 복구 후 크기 조정 실패:', err && (err.message || err)); }
      finally { ctxRebuilt = true; invalidate(3); }
    }, 300);
  });
  /* 다른 앱·다른 탭에 다녀오면 프레임을 한 번 다시 그립니다 (아이패드에서 멈춰 보이던 증상) */
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) invalidate(2);
  });
  maxAniso = isTouchDevice() ? Math.min(4, renderer.capabilities.getMaxAnisotropy()) : renderer.capabilities.getMaxAnisotropy();

  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(38, 1, 0.05, 100);

  /* 바닥 반사(미러 월드)용 렌더 타깃 + 스튜디오 환경맵(PMREM) — 처음과 컨텍스트 복구 때 같이 씁니다 */
  buildStudioEnvironment();

  const hemi = new THREE.HemisphereLight(0xf2f6f8, 0x8F877C, TUNE.hemi);
  scene.add(hemi);
  parts.hemi = hemi;

  const key = new THREE.DirectionalLight(0xfff8ee, TUNE.key);
  key.position.set(3.0, 5.6, 3.2);
  key.castShadow = true;
  key.shadow.mapSize.set(isTouchDevice() ? 1024 : 2048, isTouchDevice() ? 1024 : 2048);
  key.shadow.camera.near = 0.5;
  key.shadow.camera.far = 26;
  key.shadow.camera.left = -7.0;
  key.shadow.camera.right = 7.0;
  key.shadow.camera.top = 7.0;
  key.shadow.camera.bottom = -2.2;
  key.shadow.bias = -0.0005;
  key.shadow.normalBias = 0.02;
  key.shadow.radius = 3;
  scene.add(key);
  parts.keyLight = key;

  // 정면 소프트 필 (알판이 흰색으로 읽히도록)
  const front = new THREE.DirectionalLight(0xfffaf2, 0.55);
  front.position.set(1.2, 2.0, 9.0);
  scene.add(front);
  parts.frontDir = front;

  /* 큰 소프트박스 하나를 부스 위-앞에 — 방향광만 쓰면 평평한 면이 한 색으로 죽어
     "CAD 렌더"처럼 보입니다. 가까운 점광원은 거리에 따라 밝기가 떨어져
     알판·천장·몰딩에 실제 촬영 같은 그라데이션을 만듭니다. */
  const soft = new THREE.PointLight(0xfff6ec, 26, 0, 2);
  soft.position.set(2.6, 4.8, 3.6);
  scene.add(soft);
  parts.softLight = soft;

  const fill = new THREE.PointLight(0xFFF5E9, TUNE.interiorFill, 9, 2);
  fill.position.set(0, 1.05, 0);
  scene.add(fill);
  parts.fillLight = fill;

  /* 내 방 스탠드 전구 — 처음부터 한 개, 내 방일 때만 밝힘 (조명 개수 고정 → 재컴파일 0회) */
  const roomBulb = new THREE.PointLight(0xFFC98A, 0, 6.5, 2);
  roomBulb.position.set(Math.sin(0.66) * 8.4, -0.132 + 1.60, -Math.cos(0.66) * 8.4);
  scene.add(roomBulb);
  parts.roomBulb = roomBulb;

  // 천장을 고르게 씻어 주는 약한 상향광 (사진의 은은한 천장 톤)
  const wash = new THREE.DirectionalLight(0xFFF7EF, 0.34);
  wash.position.set(0.4, -2.4, 0.6);
  wash.target.position.set(0, 2.2, -0.2);
  scene.add(wash);
  scene.add(wash.target);
  parts.ceilWash = wash;

  buildStudioGround();
}

/* 스튜디오 바닥 — 컨택트 섀도우 · 바운스 · 실제 그림자 받이 */
function buildStudioGround(){
  const g = new THREE.Group();
  const shadowCatcher = new THREE.Mesh(
    new THREE.PlaneGeometry(26, 26),
    new THREE.ShadowMaterial({ color: 0x05080a, opacity: TUNE.groundShadow })
  );
  shadowCatcher.rotation.x = -Math.PI / 2;
  shadowCatcher.position.y = -0.128;
  shadowCatcher.receiveShadow = true;
  g.add(shadowCatcher);

  const bounce = new THREE.Mesh(
    new THREE.CircleGeometry(4.5, 56),
    new THREE.MeshBasicMaterial({ map: floorGlowTexture(), transparent: true, depthWrite: false, opacity: 0.55 })
  );
  bounce.rotation.x = -Math.PI / 2;
  bounce.position.y = -0.1275;
  bounce.renderOrder = -3;
  g.add(bounce);

  const contact = new THREE.Mesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ map: contactTexture(), transparent: true, depthWrite: false, opacity: 0.72 })
  );
  contact.rotation.x = -Math.PI / 2;
  contact.position.y = -0.1272;
  contact.renderOrder = -2;
  g.add(contact);

  scene.add(g);
  parts.ground = g;
  parts.groundContact = contact;
  parts.groundBounce = bounce;
  parts.shadowCatcher = shadowCatcher;
}

/* ============================================================================
   [BG] 부스 밖 배경 테마 — 어두운 스튜디오 / 화이트 쇼룸 / 내 방(원룸)
   2026-12-04 통합. 게임처럼 배경 분위기만 바꿉니다.
   · 텍스처는 최소(바닥 그라데이션 한 장 · 내 방 마루 한 장)로 두고 나머지는 색·조명·단순 도형
   · 안 고른 테마의 메시는 만들지 않습니다(처음 고를 때 한 번만 생성)
   ============================================================================ */
const BG_THEMES = [
  { v:'showroom', name:'화이트 쇼룸',     short:'쇼룸' },
  { v:'studio',   name:'어두운 스튜디오', short:'스튜디오' },
  { v:'room',     name:'내 방(원룸)',      short:'내 방' }
];
const BG_DEFAULT = 'showroom';   /* 첫 화면 — 2026-12-12 */
const BG_FLOOR_Y = -0.132;
/* 내 방 스탠드 전구 자리 — 조명은 씬에 한 개만 두고 밝기만 바꿉니다 */
const ROOM_LAMP = { ang: 0.66, r: 8.4, y: BG_FLOOR_Y + 1.60, power: 6.0 };

/* 배경 캐시를 통째로 버립니다 — 컨텍스트 복구·디버그용. 화면 전환에는 쓰지 않습니다. */
function bgReset(){
  const cache = lab.bgCache || {};
  Object.keys(cache).forEach(k => {
    const g = cache[k];
    if (!g) return;
    if (g.parent) g.parent.remove(g);
    labDisposeTree(g);
    delete cache[k];
  });
  parts.cyclorama = null;
  parts.sweep = null;
  lab.bgGroup = null;
}

/* ============================================================================
   [STUDIO] 스튜디오 사이클로라마 (2026-12-09 · 포르쉐·현대차 컨피규레이터 톤)
   배경은 소품 없이 **바닥이 벽으로 이어지는 한 장의 곡면**만 남기고,
   색은 조명이 아니라 셰이더로 그렸습니다(부스만 조명을 받아 배경보다 밝게 떠 보입니다).
   · 라운드 코브(2m) + 15m 벽 — 어느 각도에서 돌려도 이음·모서리가 없습니다
   · 부스 아래 라이트 풀 + 뒤쪽 소프트 글로우 + 바닥 광택(반사) — "무대에 세워진" 느낌
   · 큰 면의 그라데이션 밴딩을 막으려고 아주 약한 디더·그레인(64px 1장)을 섞습니다
   · 그리기 1장 + 반사 1장(절반 해상도, 한 프레임 걸러) — 무거운 후처리는 쓰지 않습니다
   ============================================================================ */
const CYCLO = {
  R: 15,          // 벽 반지름(m) — 가장 큰 규격에서도 카메라가 벽 안쪽에 있습니다
  cove: 2.0,      // 바닥→벽 라운드 곡면 높이
  top: 15,        // 벽 높이 — '위' 시점도 벽 안쪽에서 내려다보도록 충분히 높게
  floor: '#2A3237',
  pool: '#525F67',
  coveC: '#2F383D',
  wall: '#1A2126',
  wallTop: '#101619',
  glow: '#8C9BA6'
};
/* 바닥 미세 결 — 큰 면이 \"그라데이션 판\"처럼 보이지 않게 아주 옅은 그레인만 깔아 둡니다.
   64px 한 장을 크게 반복하므로 텍스처 메모리는 사실상 0 입니다. */
function studioGrainTexture(){
  const key = 'studioGrain';
  if (texCache.has(key)) return texCache.get(key);
  const N = 64;
  const c = cv2d(N, N), g = c.getContext('2d');
  const img = g.createImageData(N, N);
  let seed = 20261209;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  for (let i = 0; i < N * N; i++){
    const v = 128 + (rnd() - 0.5) * 120;
    img.data[i*4] = img.data[i*4+1] = img.data[i*4+2] = v;
    img.data[i*4+3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = makeTex(c, { srgb: false, aniso: false });
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  texCache.set(key, t);
  return t;
}
function buildStudioCyclorama(parent){
  const { R, cove, top } = CYCLO;
  const y0 = BG_FLOOR_Y;
  /* 프로필은 **벽 꼭대기 → 안쪽** 순서. 라떼(회전체)의 앞면이 실내 쪽을 향합니다. */
  const pts = [new THREE.Vector2(R, y0 + top)];
  const STEPS = 12;
  for (let i = 0; i <= STEPS; i++){
    const a = (i / STEPS) * Math.PI / 2;
    pts.push(new THREE.Vector2((R - cove) + cove * Math.sin(a), y0 + cove - cove * Math.cos(a)));
  }
  pts.push(new THREE.Vector2(R - cove * 0.45, y0));
  pts.push(new THREE.Vector2(0, y0));
  const geo = new THREE.LatheGeometry(pts, 96);
  const mat = new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    uniforms: {
      uFloor: { value: new THREE.Color(CYCLO.floor) },
      uPool: { value: new THREE.Color(CYCLO.pool) },
      uCoveCol: { value: new THREE.Color(CYCLO.coveC) },
      uWall: { value: new THREE.Color(CYCLO.wall) },
      uTop: { value: new THREE.Color(CYCLO.wallTop) },
      uGlow: { value: new THREE.Color(CYCLO.glow) },
      uGrain: { value: studioGrainTexture() },
      uY0: { value: y0 },
      uCove: { value: cove },
      uPoolC: { value: new THREE.Vector2(0, 0) },
      uBack: { value: new THREE.Vector2(0, -1) },
      uRefl: { value: null },
      uRes: { value: new THREE.Vector2(1, 1) },
      uReflK: { value: 0.0 },
      uReflFall: { value: 1.1 }
    },
    vertexShader: `
      varying vec3 vW;
      void main(){
        vW = (modelMatrix * vec4(position, 1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uFloor, uPool, uCoveCol, uWall, uTop, uGlow;
      uniform sampler2D uGrain;
      uniform float uY0, uCove;
      uniform vec2 uPoolC, uBack;
      uniform sampler2D uRefl;
      uniform vec2 uRes;
      uniform float uReflK, uReflFall;
      varying vec3 vW;
      void main(){
        float h = vW.y - uY0;
        float r = length(vW.xz - uPoolC);
        /* 바닥 — 부스 바로 아래는 조명이 떨어지고, 바깥으로 갈수록 조용히 사라집니다 */
        float core = pow(1.0 - smoothstep(0.0, 3.4, r), 2.2);
        float spill = pow(1.0 - smoothstep(0.0, 13.0, r), 1.5);
        vec3 floorCol = mix(uFloor, uPool, clamp(core * 0.95 + spill * 0.45, 0.0, 1.0));
        /* 벽 — 코브에서 위로 갈수록 어두워지는 스튜디오 톤 */
        vec3 wallCol = mix(uCoveCol, uWall, smoothstep(uCove, uCove + 2.4, h));
        wallCol = mix(wallCol, uTop, smoothstep(uCove + 2.2, uCove + 6.8, h));
        vec3 col = mix(floorCol, wallCol, smoothstep(uCove - 0.45, uCove + 0.45, h));
        /* 부스 뒤 소프트 글로우 — 카메라 반대쪽(항상 부스 뒤)에 큰 소프트박스가 벽을 씻는 정도.
           네온·아이돌 조명처럼 보이지 않게 아주 넓고 옅게만 깝니다. */
        vec2 dir = normalize(vW.xz - uPoolC + vec2(1e-4));
        float lobe = pow(clamp(dot(dir, uBack), 0.0, 1.0), 2.6);
        float band = exp(-pow((h - (uCove + 0.55)) / 2.6, 2.0));
        col += uGlow * lobe * band * 0.085;
        /* 바닥 미세 결 (월드 좌표 기준 — 카메라가 돌아도 결이 따라 돌지 않습니다) */
        float g = texture2D(uGrain, vW.xz * 0.16).r;
        float onFloor = 1.0 - smoothstep(uCove - 0.35, uCove + 0.15, h);
        col *= mix(1.0, 0.90 + g * 0.22, onFloor * 0.55);
        /* 그라데이션 밴딩 방지용 디더 */
        float d = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
        col += (d - 0.5) * 0.008;
        gl_FragColor = vec4(max(col, 0.0), 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        /* 광택 바닥 반사 — 바닥에서만, 부스 가까운 곳만. 톤매핑 뒤(화면 기준 색)에 섞습니다 */
        float onFl = 1.0 - smoothstep(uCove - 0.6, uCove + 0.05, h);
        if (uReflK > 0.001 && onFl > 0.001){
          float near = exp(-max(0.0, r - 0.9) / max(0.15, uReflFall));
          float k = uReflK * onFl * near;
          if (k > 0.002){
            vec2 suv = gl_FragCoord.xy / uRes;
            /* 검은 바닥에 비치는 상 — 원본의 3분의 1 정도 밝기로 깔아 "젖은 바닥" 광택 */
            vec3 rf = texture2D(uRefl, suv).rgb * 0.55;
            gl_FragColor.rgb = mix(gl_FragColor.rgb, rf, clamp(k, 0.0, 0.9));
          }
        }
      }`
  });
  const cyc = new THREE.Mesh(geo, mat);
  cyc.name = 'cyclorama';
  cyc.renderOrder = -10;
  cyc.frustumCulled = false;
  parent.add(cyc);
  parts.cyclorama = cyc;
  parts.cycloReflK = 0.20;
}

/* ============================================================================
   [STUDIO] 포토 스튜디오 스윕 — 부스 뒤에만 서는 부드러운 배경판
   실물 촬영에서 쓰는 \"픽스드 스튜디오 + 뒤 배경지\"와 같은 구성입니다.
   · 카메라 반대쪽(항상 부스 뒤) 5.2m 에만 서고, 카메라가 돌면 같이 돌아 항상 등 뒤
   · 아래는 바닥과 만나고 위는 어둠 속으로 사라져(알파 페이드) 절단선이 없습니다
   · 아래에서 올라오는 빛만 남겨 바닥 풀과 한 덩어리로 잇습니다 — 배경이 부스를 잡아먹지 않습니다
   ============================================================================ */
const SWEEP = { r: 5.2, h: 9.0, arc: Math.PI * 1.12 };
function buildStudioSweep(parent){
  const geo = new THREE.CylinderGeometry(SWEEP.r, SWEEP.r, SWEEP.h, 64, 1, true,
    Math.PI - SWEEP.arc / 2, SWEEP.arc);
  geo.translate(0, SWEEP.h / 2, 0);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.BackSide,
    uniforms: {
      uLow: { value: new THREE.Color('#333D43') },
      uMid: { value: new THREE.Color('#1B2227') },
      uHigh: { value: new THREE.Color('#080B0E') },
      uGlow: { value: new THREE.Color('#9FB0BA') },
      uArc: { value: SWEEP.arc / 2 }
    },
    vertexShader: `
      varying vec3 vL;
      void main(){
        vL = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uLow, uMid, uHigh, uGlow;
      uniform float uArc;
      varying vec3 vL;
      void main(){
        /* 바닥에서 올라오는 빛 — 아래가 가장 밝고 위로 조용히 사라집니다.
           띠를 따로 두지 않아 바닥 라이트 풀과 한 덩어리로 이어져 훨씬 자연스럽습니다 */
        float v = clamp(vL.y / 3.4, 0.0, 1.0);
        vec3 col = mix(uLow, uMid, pow(v, 0.55));
        col = mix(col, uHigh, smoothstep(0.25, 1.0, v));
        /* 좌우로도 가운데가 가장 밝게 — 큰 소프트박스가 벽을 씻는 정도만 */
        float sideSoft = exp(-pow(vL.x / 4.6, 2.0));
        col += uGlow * sideSoft * exp(-pow(vL.y / 2.2, 2.0)) * 0.05;
        /* 아크 양 끝·위·아래로 사라지게 */
        float ang = atan(vL.x, -vL.z);
        float side = 1.0 - smoothstep(uArc * 0.60, uArc * 0.96, abs(ang));
        float top = 1.0 - smoothstep(4.6, 6.6, vL.y);
        float bot = smoothstep(0.0, 0.55, vL.y);
        float a = side * top * bot;
        if (a <= 0.002) discard;
        gl_FragColor = vec4(col, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const m = new THREE.Mesh(geo, mat);
  m.name = 'studioSweep';
  m.renderOrder = -8;
  parent.add(m);
  parts.sweep = m;
}

/* ============================================================================
   [BG] 쇼룸 · 내 방 공용 — 바닥이 벽으로 이어지는 한 장의 곡면
   스튜디오 사이클로라마와 같은 라떼 프로필을 쓰고, 색과 셰이더만 바꿔 갈아 끼웁니다.
   · 쇼룸: 코브 1.3m 의 여유 있는 갤러리 곡면
   · 내 방: 코브 2cm 의 또각한 방 모서리 (걸레받이는 셰이더로 그립니다)
   ============================================================================ */
function cycloLatheGeometry(R, cove, top, steps){
  const y0 = BG_FLOOR_Y;
  const n = steps || 12;
  const pts = [new THREE.Vector2(R, y0 + top)];
  for (let i = 0; i <= n; i++){
    const a = (i / n) * Math.PI / 2;
    pts.push(new THREE.Vector2((R - cove) + cove * Math.sin(a), y0 + cove - cove * Math.cos(a)));
  }
  pts.push(new THREE.Vector2(R - cove * 0.45, y0));
  pts.push(new THREE.Vector2(0, y0));
  return new THREE.LatheGeometry(pts, 96);
}

/* 셰이더 공통 꼬리 — 톤매핑·색공간 뒤에 바닥 반사를 화면 기준으로 얹습니다 */
const BG_REFL_TAIL = `
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  float onFl = 1.0 - smoothstep(uCove - 0.5, uCove + 0.06, h);
  if (uReflK > 0.001 && onFl > 0.001){
    float near = exp(-max(0.0, r - 0.9) / max(0.15, uReflFall));
    float k = uReflK * onFl * near;
    if (k > 0.002){
      vec2 suv = gl_FragCoord.xy / uRes;
      vec3 rf = texture2D(uRefl, suv).rgb * uReflTint;
      gl_FragColor.rgb = mix(gl_FragColor.rgb, rf, clamp(k, 0.0, 0.85));
    }
  }`;

/* 셰이더 공통 머리 — 큰 면의 밴딩을 막는 아주 옅은 디더 */
const BG_DITHER = `
  float dd = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
  col += (dd - 0.5) * 0.006;`;

/* ---- 쇼룸 팔레트 — 밝은 스톤 바닥 + 화이트 갤러리 벽 ---- */
const SHOW = {
  R: 15, cove: 1.30, top: 15,
  floor: '#716A5D', pool: '#938B7C', coveC: '#DCD5C7',
  wall: '#F1EDE4', wallTop: '#C9C2B4', glow: '#FFFCF2', joint: '#514C42'
};

/* ============================================================================
   [SHOWROOM] 갤러리형 화이트 쇼룸 (2026-12-10)
   단순 도형 대신 **건축된 갤러리**로:
   · 1.2m 스톤 대판 바닥(판마다 미세한 톤 차 + 1cm 이음선) + 부드러운 광택 반사
   · 1.8m 모듈 수직 이음이 있는 화이트 벽면, 코브에서 위로 아주 조금씩 차가워지는 톤
   · 부스 뒤 큰 소프트 라이트가 벽을 씻는 정도만 — 부스가 배경에 묻히지 않게
   ============================================================================ */
function buildShowroomCyclorama(parent){
  const { R, cove, top } = SHOW;
  const y0 = BG_FLOOR_Y;
  const geo = cycloLatheGeometry(R, cove, top, 14);
  const mat = new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    uniforms: {
      uFloor: { value: new THREE.Color(SHOW.floor) },
      uPool: { value: new THREE.Color(SHOW.pool) },
      uCoveCol: { value: new THREE.Color(SHOW.coveC) },
      uWall: { value: new THREE.Color(SHOW.wall) },
      uTop: { value: new THREE.Color(SHOW.wallTop) },
      uGlow: { value: new THREE.Color(SHOW.glow) },
      uJoint: { value: new THREE.Color(SHOW.joint) },
      uGrain: { value: studioGrainTexture() },
      uY0: { value: y0 },
      uCove: { value: cove },
      uPoolC: { value: new THREE.Vector2(0, 0) },
      uBack: { value: new THREE.Vector2(0, -1) },
      uRefl: { value: null },
      uRes: { value: new THREE.Vector2(1, 1) },
      uReflK: { value: 0.0 },
      uReflFall: { value: 0.62 },
      uReflTint: { value: 0.36 }
    },
    vertexShader: `
      varying vec3 vW;
      void main(){
        vW = (modelMatrix * vec4(position, 1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uFloor, uPool, uCoveCol, uWall, uTop, uGlow, uJoint;
      uniform sampler2D uGrain;
      uniform float uY0, uCove, uReflK, uReflFall, uReflTint;
      uniform vec2 uPoolC, uBack, uRes;
      uniform sampler2D uRefl;
      varying vec3 vW;
      float bgh(vec2 p){
        p = fract(p * vec2(233.34, 851.73));
        p += dot(p, p + 23.45);
        return fract(p.x * p.y);
      }
      void main(){
        float h = vW.y - uY0;
        vec2 p = vW.xz;
        float r = length(p - uPoolC);

        /* 바닥 — 1.2m 스톤 대판. 판마다 톤이 아주 조금 다르고 이음선은 1cm 남짓 */
        vec2 G = p / 1.2;
        vec2 cell = floor(G);
        vec2 f = fract(G);
        vec2 e = min(f, 1.0 - f);
        float joint = smoothstep(0.0, 0.011, min(e.x, e.y));
        vec3 stone = uFloor * (0.968 + (bgh(cell) - 0.5) * 0.05);
        stone = mix(uJoint, stone, joint);

        /* 갤러리 조명 — 부스 발치가 가장 밝고 바깥으로 조용히 사라집니다 */
        float core = pow(1.0 - smoothstep(0.0, 3.4, r), 2.0);
        float spill = pow(1.0 - smoothstep(0.0, 13.0, r), 1.5);
        stone = mix(stone, uPool, clamp(core * 0.30 + spill * 0.15, 0.0, 1.0));
        /* 대판 스톤의 큰 얼룩 — 아주 옅은 저주파 변화로 '판'이 아니라 '돌'로 */
        stone *= 0.955 + bgh(floor(p * 0.42)) * 0.075;

        /* 벽 — 코브에서 위로 아주 조금씩 차가워지는 화이트 */
        vec3 wallCol = mix(uCoveCol, uWall, smoothstep(uCove, uCove + 1.1, h));
        /* 눈높이 위로 천장 쪽이 조금씩 가라앉습니다 — 관람 동선의 벽처럼 보이게 */
        wallCol = mix(wallCol, uTop, smoothstep(uCove + 1.5, uCove + 4.6, h));
        /* 건축 벽면 — 1.8m 모듈 수직 이음 (월드 각도 기준, 카메라가 돌아도 결이 따라 돌지 않음) */
        float s = atan(vW.x, -vW.z) * 15.0;
        float dSeam = abs(fract(s / 1.8 + 0.5) - 0.5) * 1.8;
        wallCol *= mix(0.962, 1.0, smoothstep(0.0, 0.016, dSeam));

        /* 바닥과 벽이 만나는 코브 — 벽 발치에만 부드러운 접지 그늘 (마루·바닥은 h=0) */
        wallCol *= mix(0.86, 1.0, smoothstep(uCove, uCove + 1.30, h));
        vec3 col = mix(stone, wallCol, smoothstep(uCove - 0.45, uCove + 0.25, h));

        /* 부스 뒤 큰 소프트 라이트 — 갤러리 천장 조명이 벽을 씻는 정도만 */
        vec2 dir = normalize(p - uPoolC + vec2(1e-4));
        float lobe = pow(clamp(dot(dir, uBack), 0.0, 1.0), 1.35);
        float band = exp(-pow((h - (uCove + 1.9)) / 2.6, 2.0));
        col += uGlow * lobe * band * 0.090;

        /* 큰 면의 밴딩 방지 — 아주 옅은 그레인 */
        float g = texture2D(uGrain, p * 0.21).r;
        float onFloor = 1.0 - smoothstep(uCove - 0.3, uCove + 0.1, h);
        col *= mix(1.0, 0.965 + g * 0.07, onFloor);
        ${BG_DITHER}
        gl_FragColor = vec4(max(col, 0.0), 1.0);
        ${BG_REFL_TAIL}
      }`
  });
  const cyc = new THREE.Mesh(geo, mat);
  cyc.name = 'cyclorama';
  cyc.renderOrder = -10;
  cyc.frustumCulled = false;
  parent.add(cyc);
  parts.cyclorama = cyc;
  parts.cycloReflK = 0.10;
}

/* ---- 내 방 팔레트 — 따뜻한 원목 마루 + 크림 벽 ---- */
const ROOM = {
  R: 12, cove: 0.02, top: 14,
  plankA: '#9A6C40', plankB: '#6C4B2C', joint: '#3D2A1B',
  wall: '#E3D9C8', coveC: '#DDD2BF', wallTop: '#BEB29C', base: '#F2ECE0',
  warm: '#FFD9A3', sun: '#FFE6BC',
  winAng: -0.55, winR: 11.85, sunX: -4.9, sunZ: -7.9
};

/* ============================================================================
   [ROOM] 내 방(원룸) — 부스를 실제 방에 세운 듯한 배경 (2026-12-10)
   · 폭 180mm · 길이 1.5m 엇갈림 원목 마루(결·판 이음·판마다 다른 톤) + 약한 광택
   · 하단 90mm 걸레받이 띠와 벽지 미세 결이 있는 크림 벽
   · 창가 방향에서 들어오는 따뜻한 햇살 — 벽 번짐 + 마루 위 사각 패치
   · 소품은 창·수납장·스탠드·러그·액자 다섯 가지로만 (과하지 않게)
   ============================================================================ */
function buildRoomCyclorama(parent){
  const { R, cove, top } = ROOM;
  const y0 = BG_FLOOR_Y;
  const geo = cycloLatheGeometry(R, cove, top, 4);
  const mat = new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    uniforms: {
      uPlankA: { value: new THREE.Color(ROOM.plankA) },
      uPlankB: { value: new THREE.Color(ROOM.plankB) },
      uJoint: { value: new THREE.Color(ROOM.joint) },
      uWall: { value: new THREE.Color(ROOM.wall) },
      uCoveCol: { value: new THREE.Color(ROOM.coveC) },
      uTop: { value: new THREE.Color(ROOM.wallTop) },
      uBase: { value: new THREE.Color(ROOM.base) },
      uWarm: { value: new THREE.Color(ROOM.warm) },
      uSun: { value: new THREE.Color(ROOM.sun) },
      uGrain: { value: studioGrainTexture() },
      uY0: { value: y0 },
      uCove: { value: cove },
      uPoolC: { value: new THREE.Vector2(0, 0) },
      uSunC: { value: new THREE.Vector2(ROOM.sunX, ROOM.sunZ) },
      uWinAng: { value: ROOM.winAng },
      uBack: { value: new THREE.Vector2(0, -1) },
      uRefl: { value: null },
      uRes: { value: new THREE.Vector2(1, 1) },
      uReflK: { value: 0.0 },
      uReflFall: { value: 0.9 },
      uReflTint: { value: 0.5 }
    },
    vertexShader: `
      varying vec3 vW;
      void main(){
        vW = (modelMatrix * vec4(position, 1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform vec3 uPlankA, uPlankB, uJoint, uWall, uCoveCol, uTop, uBase, uWarm, uSun;
      uniform sampler2D uGrain;
      uniform float uY0, uCove, uWinAng, uReflK, uReflFall, uReflTint;
      uniform vec2 uPoolC, uSunC, uBack, uRes;
      uniform sampler2D uRefl;
      varying vec3 vW;
      float bgh(vec2 p){
        p = fract(p * vec2(233.34, 851.73));
        p += dot(p, p + 23.45);
        return fract(p.x * p.y);
      }
      void main(){
        float h = vW.y - uY0;
        vec2 p = vW.xz;
        float r = length(p - uPoolC);

        /* 마루 — 폭 180mm · 길이 1.5m 엇갈림. 판마다 색이 조금씩 다르고 결은 x축으로 흐릅니다 */
        float rowF = p.y / 0.18;
        float row = floor(rowF);
        float fy = fract(rowF);
        float shift = bgh(vec2(row, 7.3)) * 1.5;
        float colF = (p.x + shift) / 1.5;
        float ci = floor(colF);
        float fx = fract(colF);
        float dSide = min(fy, 1.0 - fy) * 0.18;
        float dEnd = min(fx, 1.0 - fx) * 1.5;
        float dmin = min(dSide, dEnd);
        /* 이음선은 4mm 폭. 멀어질수록 fwidth 로 넓혀 모아레(점선)가 생기지 않게 */
        float aa = max(0.003, fwidth(dmin) * 0.8);
        float edge = smoothstep(0.0, aa, dmin);
        float tone = bgh(vec2(row, ci));
        vec3 wood = mix(uPlankB, uPlankA, 0.30 + tone * 0.42);
        float grain = texture2D(uGrain, vec2(p.x * 0.55 + tone * 3.0, p.y * 11.0)).r;
        wood *= 0.90 + grain * 0.20;
        wood = mix(mix(wood, uJoint, 0.48), wood, edge);

        /* 창가 햇살 — 마루 위 따뜻한 사각 패치 */
        vec2 sp = p - uSunC;
        float sun = exp(-pow(sp.x / 1.15, 2.0)) * exp(-pow(sp.y / 0.95, 2.0));
        wood += uSun * sun * 0.40;
        /* 부스 발치 — 닿는 자리가 살짝 밝게 (접지는 그림자 판이 맡습니다) */
        float core = pow(1.0 - smoothstep(0.0, 3.2, r), 2.0);
        wood += uWarm * core * 0.055;

        /* 벽 — 크림 톤. 위로 갈수록 천장 그늘 쪽으로 가라앉습니다 */
        float ang = atan(vW.x, -vW.z);
        float s = ang * 12.0;
        vec3 wallCol = mix(uCoveCol, uWall, smoothstep(0.3, 2.4, h));
        wallCol = mix(wallCol, uTop, smoothstep(2.3, 6.5, h));
        wallCol *= 0.975 + texture2D(uGrain, vec2(s * 0.8, h * 2.6)).r * 0.05;
        /* 창 너머 빛이 벽에 부드럽게 퍼지는 자리 */
        float da = ang - uWinAng;
        da = atan(sin(da), cos(da));
        float win = smoothstep(0.44, 0.10, abs(da))
                  * smoothstep(0.55, 1.05, h)
                  * (1.0 - smoothstep(2.30, 2.95, h));
        wallCol += uWarm * win * 0.15;
        /* 걸레받이 — 하단 90mm 띠 + 윗선의 얇은 그늘 (벽에만) */
        wallCol = mix(wallCol, uBase, 1.0 - smoothstep(0.086, 0.092, h));
        wallCol *= 1.0 - (smoothstep(0.092, 0.099, h) * (1.0 - smoothstep(0.099, 0.128, h))) * 0.12;
        /* 벽 발치 접지 그늘 — 벽에만, 마루는 그대로 */
        wallCol *= mix(0.90, 1.0, smoothstep(uCove, uCove + 0.22, h));

        /* 마루 ↔ 벽 — 방 모서리에서 또각 끊깁니다 (바닥은 h=0 이므로 경계는 코브 높이) */
        vec3 col = mix(wood, wallCol, smoothstep(uCove - 0.004, uCove + 0.03, h));
        ${BG_DITHER}
        gl_FragColor = vec4(max(col, 0.0), 1.0);
        ${BG_REFL_TAIL}
      }`
  });
  const cyc = new THREE.Mesh(geo, mat);
  cyc.name = 'cyclorama';
  cyc.renderOrder = -10;
  cyc.frustumCulled = false;
  parent.add(cyc);
  parts.cyclorama = cyc;
  parts.cycloReflK = 0.10;
}

/* 창 너머 — 흐린 겨울 오후의 하늘. 아주 옅은 결만 넣어 단색 판처럼 보이지 않게 */
function roomSkyTexture(){
  const c = cv2d(96, 128), g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 0, 128);
  grad.addColorStop(0, '#C6D9E8');
  grad.addColorStop(0.52, '#E4ECEE');
  grad.addColorStop(1, '#F8EBD2');
  g.fillStyle = grad; g.fillRect(0, 0, 96, 128);
  g.globalAlpha = 0.10; g.fillStyle = '#FFFFFF';
  for (let i = 0; i < 4; i++) g.fillRect(0, 34 + i * 22, 96, 5);
  return makeTex(c, { aniso: false });
}
function roomHaloTexture(){
  const c = cv2d(128, 128), g = c.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 62);
  grad.addColorStop(0, 'rgba(255,226,176,0.50)');
  grad.addColorStop(0.48, 'rgba(255,214,152,0.17)');
  grad.addColorStop(1, 'rgba(255,200,130,0)');
  g.fillStyle = grad; g.fillRect(0, 0, 128, 128);
  return makeTex(c, { aniso: false });
}
/* 러그 — 짜임 원단. 가장자리로 갈수록 알파가 빠져 바닥에 자연스럽게 얹힙니다 */
function roomRugTexture(){
  const S = 256, c = cv2d(S, S), g = c.getContext('2d');
  g.clearRect(0, 0, S, S);
  const id = g.createImageData(S, S);
  let seed = 7712;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  for (let y = 0; y < S; y++){
    for (let x = 0; x < S; x++){
      const dx = (x - S/2) / (S/2), dy = (y - S/2) / (S/2);
      const d = Math.sqrt(dx*dx + dy*dy);
      const a = Math.max(0, Math.min(1, (1.0 - d) / 0.035));
      const weave = ((x + y) % 4 < 2 ? 1 : 0) * 0.06 + (rnd() - 0.5) * 0.05;
      const band = Math.max(0, 1 - Math.abs(d - 0.86) / 0.045) * 0.06;
      const i = (y * S + x) * 4;
      id.data[i]     = Math.min(255, 152 * (1 + weave) + band * 210);
      id.data[i + 1] = Math.min(255, 126 * (1 + weave) + band * 195);
      id.data[i + 2] = Math.min(255, 100 * (1 + weave) + band * 170);
      id.data[i + 3] = Math.round(255 * a);
    }
  }
  g.putImageData(id, 0, 0);
  return makeTex(c);
}
/* 액자 속 그림 — 따뜻한 추상 한 장 (사진 대신 톤만) */
function roomArtTexture(){
  const W = 96, H = 128, c = cv2d(W, H), g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, '#E6DCCB');
  grad.addColorStop(0.6, '#CBB79A');
  grad.addColorStop(1, '#9C7F5E');
  g.fillStyle = grad; g.fillRect(0, 0, W, H);
  g.globalAlpha = 0.42; g.fillStyle = '#F6F0E4';
  g.beginPath(); g.arc(W * 0.62, H * 0.40, 22, 0, Math.PI * 2); g.fill();
  g.globalAlpha = 0.35; g.fillStyle = '#7A6247';
  g.beginPath(); g.moveTo(0, H); g.lineTo(W * 0.42, H * 0.52); g.lineTo(W, H); g.closePath(); g.fill();
  return makeTex(c);
}

/* ============================================================================
   [ROOM] 내 방 소품 — 창문 · 낮은 수납장 · 스탠드 · 러그 · 액자
   모두 방 중심을 향해 세우고, 부스와 겹치지 않는 반경 7m 밖에만 둡니다.
   ============================================================================ */
function buildRoomProps(parent){
  const ang = ROOM.winAng;
  const ox = Math.sin(ang), oz = -Math.cos(ang);           // 방 중심 → 창가 벽 방향
  const cx = ox * ROOM.winR, cz = oz * ROOM.winR;
  const timber = stdMat({ color: 0xA8825A, roughness: 0.72, metalness: 0.02, envMapIntensity: 0.25 });
  const timberDark = stdMat({ color: 0x8A6742, roughness: 0.78, metalness: 0.02, envMapIntensity: 0.2 });
  const trim = stdMat({ color: 0xF4EEE2, roughness: 0.6, metalness: 0.02, envMapIntensity: 0.45 });

  /* ---- 창문 ---- */
  const win = new THREE.Group();
  win.position.set(cx, BG_FLOOR_Y, cz);
  win.rotation.y = -ang;                                    // 로컬 +z 가 방 안쪽을 향하게
  const WW = 1.95, WH = 1.32, sill = 0.98, cy = sill + WH / 2;
  /* 창틀 안쪽 어두운 홈 — 창이 벽에 파인 깊이를 만듭니다 */
  win.add(new THREE.Mesh(new THREE.BoxGeometry(WW + 0.06, WH + 0.06, 0.14),
    stdMat({ color: 0x554738, roughness: 0.95 })).translateY(cy).translateZ(-0.08));
  /* 창 너머 하늘 */
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(WW - 0.02, WH - 0.02),
    new THREE.MeshBasicMaterial({ map: roomSkyTexture(), toneMapped: false }));
  sky.position.set(0, cy, 0.002);
  win.add(sky);
  /* 창틀 네 짝 + 가운데 창살(십자) */
  [[0, WH / 2 + 0.03, WW + 0.12, 0.07], [0, -WH / 2 - 0.03, WW + 0.12, 0.07]].forEach(([x, dy, w, h]) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.10), trim);
    b.position.set(x, cy + dy, 0.04); win.add(b);
  });
  [[-WW / 2 - 0.03], [WW / 2 + 0.03]].forEach(([dx]) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.07, WH + 0.13, 0.10), trim);
    b.position.set(dx, cy, 0.04); win.add(b);
  });
  const mv = new THREE.Mesh(new THREE.BoxGeometry(0.045, WH, 0.06), trim);
  mv.position.set(0, cy, 0.03); win.add(mv);
  const mh = new THREE.Mesh(new THREE.BoxGeometry(WW, 0.045, 0.06), trim);
  mh.position.set(0, cy, 0.03); win.add(mh);
  /* 창대(밖으로 나온 선반) */
  const sillBoard = new THREE.Mesh(new THREE.BoxGeometry(WW + 0.24, 0.05, 0.22), trim);
  sillBoard.position.set(0, sill - 0.005, 0.09); win.add(sillBoard);
  /* 창문에서 번지는 따뜻한 빛 */
  const halo = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 3.2),
    new THREE.MeshBasicMaterial({
      map: roomHaloTexture(), transparent: true, depthWrite: false,
      blending: THREE.AdditiveBlending, opacity: 0.34, toneMapped: false
    }));
  halo.position.set(0, cy + 0.1, -0.02);
  halo.renderOrder = -9;
  win.add(halo);
  parent.add(win);

  /* ---- 창 아래 낮은 수납장 ---- */
  const cab = new THREE.Group();
  cab.position.set(ox * (ROOM.winR - 0.24), BG_FLOOR_Y, oz * (ROOM.winR - 0.24));
  cab.rotation.y = -ang;
  const cabW = 1.62, cabH = 0.52, cabD = 0.40;
  const body = new THREE.Mesh(new THREE.BoxGeometry(cabW, cabH, cabD), timber);
  body.position.set(0, cabH / 2, 0); cab.add(body);
  const top = new THREE.Mesh(new THREE.BoxGeometry(cabW + 0.06, 0.04, cabD + 0.04), timberDark);
  top.position.set(0, cabH + 0.02, 0); cab.add(top);
  /* 문 두 짝 */
  [[-cabW / 4], [cabW / 4]].forEach(([dx]) => {
    const d = new THREE.Mesh(new THREE.PlaneGeometry(cabW / 2 - 0.03, cabH - 0.06),
      stdMat({ color: 0xB08A60, roughness: 0.66 }));
    d.position.set(dx, cabH / 2, cabD / 2 + 0.002); cab.add(d);
  });
  const gap = new THREE.Mesh(new THREE.PlaneGeometry(0.012, cabH - 0.06),
    stdMat({ color: 0x5E4832, roughness: 1 }));
  gap.position.set(0, cabH / 2, cabD / 2 + 0.003); cab.add(gap);
  parent.add(cab);

  /* ---- 바닥 스탠드 (부스 뒤 오른쪽) — 전구 빛이 벽에 은은하게 ---- */
  const lampAng = ROOM_LAMP.ang, lampR = ROOM_LAMP.r;
  const lx = Math.sin(lampAng) * lampR, lz = -Math.cos(lampAng) * lampR;
  const lamp = new THREE.Group();
  lamp.position.set(lx, BG_FLOOR_Y, lz);
  const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.19, 0.035, 24), timberDark);
  foot.position.y = 0.018; lamp.add(foot);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 1.46, 12), timberDark);
  pole.position.y = 0.75; lamp.add(pole);
  const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.20, 0.26, 24, 1, true),
    new THREE.MeshStandardMaterial({
      color: 0xF6E7CB, roughness: 0.9, metalness: 0,
      emissive: new THREE.Color(0xFFCE92), emissiveIntensity: 0.55,
      side: THREE.DoubleSide
    }));
  shade.position.y = 1.62; lamp.add(shade);
  /* 전구는 새로 만들지 않습니다 — 조명 개수가 바뀌면 씬 전체 셰이더가 재컴파일됩니다.
     씬에 처음부터 있는 parts.roomBulb 을 스탠드 자리로 옮기고 밝기만 테마별로 바꿉니다. */
  if (parts.roomBulb) parts.roomBulb.position.set(lx, ROOM_LAMP.y, lz);
  parent.add(lamp);

  /* ---- 러그 — 부스 앞을 부드럽게 받쳐 주는 자리 ---- */
  const rug = new THREE.Mesh(
    new THREE.CircleGeometry(1.0, 64),
    /* 러그는 조명을 세게 받으면 빛나는 판처럼 보입니다 — 무광 원단은 조명 영향 없이
       텍스처 색 그대로 두는 편이 사진처럼 보입니다 (2026-12-10) */
    new THREE.MeshBasicMaterial({
      map: roomRugTexture(), color: 0xB4A28A, transparent: true, opacity: 0.95,
      depthWrite: false, side: THREE.DoubleSide
    })
  );
  rug.rotation.x = -Math.PI / 2;
  rug.scale.set(0.92, 0.66, 1);
  rug.position.set(1.35, BG_FLOOR_Y + 0.004, 2.05);
  rug.renderOrder = -6;
  parent.add(rug);

  /* ---- 액자 — 창가 오른쪽 벽에 한 점 ---- */
  const artAng = 0.20;
  const art = new THREE.Group();
  art.position.set(Math.sin(artAng) * (ROOM.R - 0.10), BG_FLOOR_Y, -Math.cos(artAng) * (ROOM.R - 0.10));
  art.rotation.y = -artAng;
  const afr = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.94, 0.035), timberDark);
  afr.position.set(0, 1.78, 0); art.add(afr);
  const print = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 0.82),
    new THREE.MeshStandardMaterial({ map: roomArtTexture(), roughness: 0.85, metalness: 0 }));
  print.position.set(0, 1.78, 0.019); art.add(print);
  parent.add(art);
}

/* 배경 그룹 만들기 — 지금 보이는 배경과 상관없이 만들 수 있게 parts 참조를 잠깐 비웁니다. */
function bgBuildGroup(kind){
  const g = new THREE.Group();
  g.name = 'bg-' + kind;
  const prevCyc = parts.cyclorama, prevSweep = parts.sweep, prevK = parts.cycloReflK;
  parts.cyclorama = null; parts.sweep = null;
  /* 스튜디오는 사이클로라마 한 장으로 그립니다 — 원통 껍질·평면 바닥·라이트 풀을 따로 두지 않습니다 */
  if (kind === 'studio'){
    buildStudioCyclorama(g);
    buildStudioSweep(g);
  } else if (kind === 'showroom'){
    buildShowroomCyclorama(g);
  } else {
    /* 내 방(원룸) — 마루·벽은 사이클로라마 한 장, 창·수납장·스탠드·러그·액자는 실제 메시로 */
    buildRoomCyclorama(g);
    buildRoomProps(g);
  }
  g.userData.cyc = parts.cyclorama;
  g.userData.sweep = parts.sweep;
  g.userData.reflK = parts.cycloReflK;
  parts.cyclorama = prevCyc; parts.sweep = prevSweep; parts.cycloReflK = prevK;
  g.visible = false;
  scene.add(g);
  return g;
}
function bgGet(kind){
  const cache = lab.bgCache || (lab.bgCache = {});
  if (!cache[kind]) cache[kind] = bgBuildGroup(kind);
  return cache[kind];
}
/* 배경 전환 — 캐시된 그룹의 visible 만 바꿉니다(커스텀 셰이더 재컴파일 0회).
   캐시에 없으면(첫 진입 배경·예열 전 클릭) 그 자리에서 한 번만 만들어 캐시합니다.
   예전에는 `cache[kind] || null` 이라, 첫 화면 배경(쇼룸)과 예열 전에 누른 배경이
   통째로 비어 있었습니다(2026-12-12). */
function bgActivate(kind){
  const cache = lab.bgCache || (lab.bgCache = {});
  let g = cache[kind] || null;
  if (!g){
    /* 만드는 데 실패해도 전환 자체는 막지 않습니다 — 배경만 비고 부스·조작은 그대로 */
    try { g = bgGet(kind); } catch (err) { g = null; }
  }
  Object.keys(cache).forEach(k => { const c = cache[k]; if (c) c.visible = (c === g); });
  lab.bgGroup = g;
  parts.cyclorama = g ? (g.userData.cyc || null) : null;
  parts.sweep = g ? (g.userData.sweep || null) : null;
  if (g && g.userData.reflK) parts.cycloReflK = g.userData.reflK;
  /* 실사 PBR 시안 — 쇼룸 배경을 중립 쿨그레이 스톤으로 (메시 재생성 없이 유니폼 색만) */
  if (g && window.BEO_PBR) window.BEO_PBR.tintBackground(g, kind);
}

/* 테마별 조명 — 배경 톤에 맞춰 **부스에 닿는 빛**도 함께 바꿉니다.
   · 쇼룸: 밝은 방에 세운 부스처럼 상단·정면을 조금 더 채워 회색으로 죽지 않게
   · 내 방: 따뜻한 조명 아래 놓인 부스 — 키를 낮추고 필을 줄여 실내 사진처럼
   · bulb: 내 방 스탠드 전구 세기 — 조명 개수를 바꾸지 않고 밝기만 바꿉니다 */
const BG_LIGHT = {
  studio:   { hemi: 0.38, sky: 0xf2f6f8, ground: 0x8F877C, key: 2.60, keyCol: 0xfff8ee, front: 0.55, frontCol: 0xfffaf2, soft: 26, softCol: 0xfff6ec, wash: 0.34, shadow: 0.12, bulb: 0 },
  showroom: { hemi: 0.50, sky: 0xffffff, ground: 0xD6CEBE, key: 2.20, keyCol: 0xfffbf2, front: 0.74, frontCol: 0xfffdf8, soft: 20, softCol: 0xfff8ee, wash: 0.30, shadow: 0.19, bulb: 0 },
  room:     { hemi: 0.30, sky: 0xFFEFD8, ground: 0x6B5540, key: 2.05, keyCol: 0xFFF1DA, front: 0.44, frontCol: 0xFFF4E4, soft: 18, softCol: 0xFFE9C9, wash: 0.24, shadow: 0.16, bulb: ROOM_LAMP.power }
};
function bgTuneLights(kind){
  const L = BG_LIGHT[kind] || BG_LIGHT[BG_DEFAULT];
  if (parts.hemi){ parts.hemi.intensity = L.hemi; parts.hemi.color.setHex(L.sky); parts.hemi.groundColor.setHex(L.ground); }
  if (parts.keyLight){ parts.keyLight.intensity = L.key; parts.keyLight.color.setHex(L.keyCol); }
  if (parts.frontDir){ parts.frontDir.intensity = L.front; parts.frontDir.color.setHex(L.frontCol); }
  if (parts.softLight){ parts.softLight.intensity = L.soft; parts.softLight.color.setHex(L.softCol); }
  if (parts.ceilWash) parts.ceilWash.intensity = L.wash;
  if (parts.shadowCatcher) parts.shadowCatcher.material.opacity = L.shadow;
  if (parts.roomBulb) parts.roomBulb.intensity = L.bulb || 0;
  /* 스튜디오 바닥 반사광은 스튜디오 전용 — 다른 테마는 각자 바닥을 셰이더로 그립니다 */
  if (parts.groundBounce) parts.groundBounce.visible = (kind === 'studio');
  /* 실사 PBR 시안 — 중립 주광 톤 (조명 개수는 그대로, 색·세기·노출만) */
  if (window.BEO_PBR) window.BEO_PBR.tuneLights({ renderer, parts, kind });
}

/* 테마 적용 — CSS 분위기(스테이지 그라데이션) + 3D 배경을 함께 바꿉니다 */
function bgApply(kind){
  const v = BG_THEMES.some(t => t.v === kind) ? kind : BG_DEFAULT;
  lab.bg = v;
  const stage = $('#stage');
  if (stage){
    stage.classList.remove('theme-studio', 'theme-showroom', 'theme-room');
    stage.classList.add('theme-' + v);
  }
  document.querySelectorAll('[data-lab-bg]').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.labBg === v ? 'true' : 'false');
  });
  if (!scene) return;
  bgActivate(v);
  bgTuneLights(v);
  /* 배경이 바뀌면 카메라가 배경 벽 밖으로 나가 있지 않은지 다시 확인 (내부 시점 제외) */
  if (state.view !== 'interior') cam.r = camTarget.r = clampR(cam.r);
  invalidate(2);
  shareUrlSoon();          // 배경 테마도 공유 항목입니다
}

/* 다른 배경을 미리 만들어 두고 셰이더까지 예열 — 첫 클릭이 곷 멈추지 않게.
   메시·텍스처 생성은 어느 기기나 미리, 셰이더 컴파일은 병렬 컴파일 확장이 있는 기기만. */
let bgWarmDone = false;
async function bgPrewarm(){
  if (bgWarmDone || !scene || !renderer || !camera) return;
  const others = BG_THEMES.map(t => t.v).filter(k => k !== lab.bg);
  const made = [];
  others.forEach(k => { try { const g = bgGet(k); if (g) made.push(g); } catch (_) {} });
  if (!made.length) return;
  let parallel = false;
  try { parallel = !!(renderer.extensions && renderer.extensions.has && renderer.extensions.has('KHR_parallel_shader_compile')); } catch (_) {}
  if (!parallel || !renderer.compileAsync){ bgWarmDone = true; return; }
  made.forEach(g => { g.visible = true; g.position.y = -400; });
  try { await renderer.compileAsync(scene, camera); } catch (_) {}
  /* 예열 중에 사용자가 배경을 바꿨다면 그 배경은 내리지 않습니다 */
  made.forEach(g => { g.visible = (g === lab.bgGroup); g.position.y = 0; });
  bgWarmDone = true;
  invalidate(1);
}

/* ---- 재질 ---- */
const _sharedMats = Object.create(null);
function sharedMat(key, factory){
  let m = _sharedMats[key];
  if (!m){
    m = factory();
    /* 2026-12-27 — _key 를 남겨 두고 02 스타일 변경 때 restyleMaterialsInPlace() 가
       이 키만 보고 현재 상태의 공유 재질로 참조만 맞바꿉니다(지오메트리·텍스처 재업로드 0). */
    m.userData = Object.assign({}, m.userData, { _keep: true, _key: key });
    _sharedMats[key] = m;
  }
  return m;
}
function stdMat(opts){ return new THREE.MeshStandardMaterial(Object.assign({ roughness: 0.9, metalness: 0 }, opts)); }

/* 아트보드 텍스처 한 벌 — 펠트 맵·범프·거칠기·노멀은 무채색(색은 material.color 가 곱합니다)이라
   반복(repeat)과 밝기(strong)가 같은 재질끼리 **텍스처 객체를 그대로 나눠 씁니다**.
   예전에는 색·역할마다 clone() 해 새 GPU 텍스처 4장을 올렸습니다(첫 클릭 멈춤·메모리).
   키는 strong|rx|ry — 02 스타일에서 색을 바꿔도 새 텍스처 업로드가 0장입니다. */
const _abTexSets = new Map();
function artboardTexSet(strong, rx, ry){
  const k = (strong ? 1 : 0) + '|' + rx.toFixed(4) + '|' + ry.toFixed(4);
  let s = _abTexSets.get(k);
  if (s) return s;
  const set = fabricSet(strong);
  const map = set.map.clone(); map.userData._clone = true; map.needsUpdate = true;
  const bump = set.bump.clone(); bump.userData._clone = true; bump.needsUpdate = true;
  const rgh = set.rough.clone(); rgh.userData._clone = true; rgh.needsUpdate = true;
  map.repeat.set(rx, ry); bump.repeat.copy(map.repeat); rgh.repeat.copy(map.repeat);
  /* 2단계 실사 — 직조 결 노멀 (펠트 범프보다 결 방향이 살아 있습니다) */
  let nrm = null;
  if (set.nrm){
    nrm = set.nrm.clone(); nrm.userData._clone = true; nrm.needsUpdate = true;
    nrm.repeat.copy(map.repeat);
  }
  s = { map, bump, rgh, nrm };
  _abTexSets.set(k, s);
  return s;
}
/* 2027-01-02 — 천장(role 'ceil') 환경광 계수.
   벽과 같은 아트보드 재질이어도 천장은 아래를 향한 법선 + 실내 중앙 상부 점광원(fill)에 가까워
   반사 환경광(PMREM)이 벽보다 훨씬 세게 들어와 색이 날아갔다(연베이지·연그레이 천장이 흰색으로).
   환경광은 PMREM 최대 흐림 단계를 샘플링해 법선 방향과 무관하게 거의 등방으로 더해지므로,
   천장 재질의 envMapIntensity 만 낮춰 벽과 같은 체감 밝기·색온도로 맞춥니다.
   0.52 → 0.16 실측 캘리브레이션: 6색 모두 실내 기준 천장/벽 평균 밝기 차 ±6% 이내, R−B 동일. */
const CEIL_ENV_INTENSITY = 0.16;
function artboardMaterial(hex, rough, opts){
  /* 밝은 아트보드(화이트·연그레이·연베이지)와 중간 톤(진베이지·진그레이)은 멝란지 섬유 질감이 날아가
     희게만 뜨므로 이음선·펠트 눌림이 강화된 텍스처를 쓰고 범프·반사를 조금 올립니다.
     (2026-12-28 — 진그레이·진베이지가 추가되며 기준을 lum>0.34 로 낮춰 두 색도 질감이 살게)
     role: inner(기본 벽·문) · toneTop(투톤 상단) · toneLow(투톤 하단 아트보드) · ceil(천장) */
  const rx = (opts && opts.rx) || 1 / 0.9;
  const ry = (opts && opts.ry) || 1 / 1.9;
  const side = (opts && opts.side) || THREE.FrontSide;
  const role = (opts && opts.role) || 'inner';
  const key = `ab:${role}:${hex}:${rough}:${rx.toFixed(4)}:${ry.toFixed(4)}:${side}`;
  return sharedMat(key, () => {
    const n = parseInt(String(hex).replace('#',''), 16);
    const lum = ((n >> 16 & 255) * 0.299 + (n >> 8 & 255) * 0.587 + (n & 255) * 0.114) / 255;
    const strong = lum > 0.34;
    const ts = artboardTexSet(strong, rx, ry);
    return stdMat({
      color: new THREE.Color(hex), map: ts.map,
      bumpMap: ts.bump, bumpScale: strong ? 0.0060 : 0.0036,
      normalMap: ts.nrm, normalScale: ts.nrm ? new THREE.Vector2(strong ? 0.72 : 0.60, strong ? 0.72 : 0.60) : undefined,
      roughnessMap: ts.rgh, roughness: Math.min(1, strong ? rough - 0.06 : rough),
      metalness: 0.0, envMapIntensity: role === 'ceil' ? CEIL_ENV_INTENSITY : (strong ? 0.52 : 0.38), side
    });
  });
}
function skinMaterial(){
  return sharedMat('skin', () => {
    const set = skinSet();
    const map = set.map.clone(); map.userData._clone = true; map.needsUpdate = true;
    const bump = set.bump.clone(); bump.userData._clone = true; bump.needsUpdate = true;
    map.repeat.set(1/0.6, 1/WALL_TOP); bump.repeat.copy(map.repeat);
    /* 실사 PBR 시안 — 오렌지필 노멀·러프니스 (같은 반복 크기) */
    let nrm = null, rgh = null;
    if (set.nrm){ nrm = set.nrm.clone(); nrm.userData._clone = true; nrm.needsUpdate = true; nrm.repeat.copy(map.repeat); }
    if (set.rough){ rgh = set.rough.clone(); rgh.userData._clone = true; rgh.needsUpdate = true; rgh.repeat.copy(map.repeat); }
    return stdMat({
      color: BEO_PBR.enabled ? 0xF3F2ED : 0xECE7DC, map,
      bumpMap: bump, bumpScale: 0.0011,
      normalMap: nrm, normalScale: nrm ? new THREE.Vector2(0.35, 0.35) : undefined,
      roughnessMap: rgh,
      roughness: rgh ? 1.0 : 0.55, metalness: 0.04, envMapIntensity: 0.8
    });
  });
}
/* 천장 바깥 윗면(지붕 상판) — 매끈한 단색 일체형 마감 (2026-12-26).
   외벽 알판(skinMaterial)과 같은 백색 무광 오렌지필이되, 알판 텍스처에 박힌 0.6m 판 이음은 쓰지 않습니다.
   PBR 이 켜져 있으면 오렌지필 세트(skinSet)에 이음이 없으므로 그대로 빌려 쓰고,
   PBR 이 꺼진 기기(pbr=0)에서는 판 이음 없는 ceilSkinSet 얼룩만 입힙니다. */
function roofMat(){
  return sharedMat('roof', () => {
    if (BEO_PBR.enabled) return skinMaterial();
    const map = ceilSkinSet().map.clone();
    map.userData._clone = true; map.needsUpdate = true;
    map.repeat.set(1/0.6, 1/WALL_TOP);
    return stdMat({ color: 0xECE7DC, map, roughness: 0.55, metalness: 0.04, envMapIntensity: 0.8 });
  });
}
/* 천장 안쪽 마감 — 벽 아트보드와 **같은 색·같은 펠트 재질**로 통일합니다.
   (예전엔 연베이지 한 색으로 고정돼 블랙·화이트 조합에서 천장만 베이지로 떴습니다 — 2026-11-29)
   2026-11-30 정정에 따라,
   색만 같은 다른 재질(별도 텍스처·범프·거칠기 없음)이던 것을 벽과 **완전히 같은 재질**로 바꿉니다.
   다르게 두는 것은 텍스처 반복 크기(천장 1.2m 모듈)뿐입니다. */
function ceilMaterial(){
  const ab = pick(ARTBOARD, state.artboard);
  /* 2026-12-22 — 내부에서 아래→위로 올려다볼 때 천장 아랫면이 반드시 보이게 양면 렌더링 */
  return artboardMaterial(ab.hex, ab.rough, { rx: 1/1.2, ry: 1/1.2, side: THREE.DoubleSide, role: 'ceil' });
}
function coreMaterial(){ return sharedMat('core', () => stdMat({ color: 0xEDEAE2, roughness: 0.88 })); }
function glassMaterial(){
  /* 2단계 실사 — Physical 유리(굴절률·클리어코트·환경 반사) */
  const g = BEO_PBR.glassMaterial(THREE);
  if (g) return g;
  return sharedMat('glass', () => new THREE.MeshPhysicalMaterial({
    color: 0xBFCFD2, metalness: 0.0, roughness: 0.04,
    transparent: true, opacity: 0.30,
    side: THREE.DoubleSide, envMapIntensity: 1.6,
    clearcoat: 1, clearcoatRoughness: 0.05, depthWrite: false
  }));
}
function metalMat(){
  /* 2단계 실사 — 브러시드 메탈(결 방향 미세선) */
  const m = BEO_PBR.metalMaterial(THREE, false);
  if (m) return m;
  return sharedMat('metal', () => new THREE.MeshStandardMaterial({ color: 0xC2C6CA, metalness: 0.95, roughness: 0.24, envMapIntensity: 1.15 }));
}
function darkMetalMat(){
  const dm = BEO_PBR.metalMaterial(THREE, true);
  if (dm) return dm;
  return sharedMat('darkMetal', () => new THREE.MeshStandardMaterial({ color: 0x33363A, metalness: 0.85, roughness: 0.34, envMapIntensity: 1.0 }));
}
/* 몰딩 재질 — 아트보드 색에 따라 블랙·화이트·메이플 중 자동 선택 */
function trimsMat(){
  const m = moldingPick();
  return sharedMat(`trim:${m.v}`, () => stdMat({ color: m.hex, roughness: m.rough, metalness: 0.02, envMapIntensity: 0.28 }));
}
/* 몰딩 이음 실밥 — 몰딩이 벽·천장과 만나는 자리의 1~2㎜ 그림자 선.
   실사 사진(interior-lab·interior-academy)에서는 이 자리가 검은 띠가 아니라
   아주 얇은 음영 한 줄로만 보입니다. 몰딩 색을 어둡게 내린 톤만 씁니다. */
function jointLineMat(){
  const m = moldingPick();
  return sharedMat(`joint:${m.v}`, () => {
    const base = new THREE.Color(m.hex);
    const hsl = {}; base.getHSL(hsl);
    const c = new THREE.Color().setHSL(hsl.h, Math.max(0, hsl.s * 0.7), Math.max(0.02, hsl.l * 0.40));
    return stdMat({ color: c, roughness: 0.96, metalness: 0 });
  });
}
/* 외부 마감 재질 — 조합(아트보드 색)과 무관하게 항상 백색.
   외관은 백색 알판 + 백색 몰딩 단일 사양이므로 내부 몰딩과 분리해 고정합니다. */
const EXT_TRIM = MOLDING.find(x => x.v === 'white') || { hex:'#F3EFE6', rough:0.5 };
function extTrimMat(){
  return sharedMat('extTrim', () => stdMat({ color: EXT_TRIM.hex, roughness: EXT_TRIM.rough, metalness: 0.03, envMapIntensity: 0.35 }));
}

/* ---- 벽 ---- */
function wallDesc(name){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const s = wallStack(name);
  const tL = wallStack('left').tTot, tR = wallStack('right').tTot;
  const horiz = (name === 'front' || name === 'back');
  const base = { rotY: 0, pos: [0, 0, 0], width: horiz ? W + tL + tR : D, innerW: horiz ? W : D };
  Object.assign(base, s);
  switch (name){
    case 'front': return Object.assign(base, { rotY: Math.PI,    pos: [0, 0, D/2 + s.zIn] });
    case 'back':  return Object.assign(base, { rotY: 0,          pos: [0, 0, -D/2 - s.zIn] });
    case 'left':  return Object.assign(base, { rotY: Math.PI/2,  pos: [-W/2 - s.zIn, 0, 0] });
    case 'right': return Object.assign(base, { rotY: -Math.PI/2, pos: [W/2 + s.zIn, 0, 0] });
  }
  return base;
}
/* 부스 전체 발자국 — 벽 두께가 등급마다 달라 마루·상판·치수선이 이 값을 씁니다 */
function boothFootprint(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const tL = wallStack('left').tTot, tR = wallStack('right').tTot;
  const tF = wallStack('front').tTot, tB = wallStack('back').tTot;
  return {
    W, D, tL, tR, tF, tB,
    x0: -W/2 - tL, x1: W/2 + tR, z0: -D/2 - tB, z1: D/2 + tF,
    w: W + tL + tR, d: D + tB + tF,
    cx: (tR - tL)/2, cz: (tF - tB)/2
  };
}
/* 벽체 층 재질 — 위(단면)에서 봤을 때 층이 구분되도록 안팎 판 톤을 나눕니다.
   BoxGeometry 면 순서(+x·-x·+y·-y·+z·-z)에서 위(+y)만 단면 색을 따로 입힙니다. */
function layerMaterials(kind){
  const sideHex = kind === 'outer' ? 0xD9D2BE : (kind === 'inner' ? 0xF0ECE2 : 0xEDEAE2);
  const topHex  = kind === 'outer' ? 0xB39663 : (kind === 'inner' ? 0xF1E8D6 : 0xEDEAE2);
  const side = sharedMat(`layerArrSide:${kind}`, () => stdMat({ color: sideHex, roughness: 0.9 }));
  const top = sharedMat(`layerArrTop:${kind}`, () => stdMat({ color: topHex, roughness: 0.97 }));
  return [side, side, top, side, side, side];
}
function layerMaterial(kind){
  if (kind === 'outer') return sharedMat('layer:outer', () => stdMat({ color: 0xD8D0BE, roughness: 0.93 }));
  if (kind === 'inner') return sharedMat('layer:inner', () => stdMat({ color: 0xF0ECE2, roughness: 0.88 }));
  return coreMaterial();
}
function gapMaterial(){ return sharedMat('gap', () => stdMat({ color: 0x2B2A26, roughness: 1 })); }
function wallPoint(name, lx, ly, lz){
  const d = wallDesc(name);
  return new THREE.Vector3(lx, ly, lz).applyAxisAngle(Y_AXIS, d.rotY)
    .add(new THREE.Vector3(d.pos[0], d.pos[1], d.pos[2]));
}
function wallInward(name){
  const d = wallDesc(name);
  return new THREE.Vector3(0,0,1).applyAxisAngle(Y_AXIS, d.rotY);
}

/* ---- 2단 투톤 안쪽 면 (2026-12-26) ----
   무몰딩 600×1,000 두 장을 세로로 맞대는 면 — 1.0m 아래(하단)와 위(상단)를
   개구부(문·시창)를 파낸 두 장의 판으로 나눠 그립니다. 시창은 y=1.08m 이상이라
   상단 판에만 걸리고, 문은 양쪽 판에 걸려 각각 문 너비만큼 비워집니다. */
function toneSeamMat(){
  return sharedMat('toneSeam', () => new THREE.MeshBasicMaterial({
    color: 0x171512, transparent: true, opacity: 0.55, depthWrite: false
  }));
}
function addToneInnerFace(g, width, openings, zIn, tone, fromLeft, splitY){
  if (!tone) return null;
  const topAb = pick(ARTBOARD, state.artboard);
  const side = tone.side || THREE.FrontSide;
  /* splitY — 02 투톤 반반(1,000/1,000) · 03 시그니처 800/1,200 (2026-12-30 정본). 변형별 split 함수가 넘겨준다 */
  const yS = splitY || TONE_SPLIT_Y;
  const Y0 = -0.12;
  const topOpt = { role: 'toneTop' };
  const lowOpt = { role: 'toneLow' };
  if (side === THREE.DoubleSide){ topOpt.side = side; lowOpt.side = side; }
  const upperMat = artboardMaterial(topAb.hex, topAb.rough, topOpt);
  const lowerMat = tone.mode === 'art'
    ? artboardMaterial(tone.lowHex, tone.lowRough, lowOpt)
    : linePerfMaterial(tone.slatHex, tone.slatGrain, side);
  const bands = [
    { y0: yS, y1: WALL_TOP, mat: upperMat },
    { y0: Y0, y1: yS, mat: lowerMat }
  ];
  bands.forEach(b => {
    const sh = new THREE.Shape();
    sh.moveTo(-width/2, b.y0); sh.lineTo(width/2, b.y0); sh.lineTo(width/2, b.y1); sh.lineTo(-width/2, b.y1); sh.closePath();
    (openings || []).forEach(o => {
      const oy0 = Math.max(o.y0, b.y0), oy1 = Math.min(o.y0 + o.h, b.y1);
      const ox0 = Math.max(o.x0, -width/2), ox1 = Math.min(o.x0 + o.w, width/2);
      if (oy1 - oy0 < 0.004 || ox1 - ox0 < 0.004) return;
      const p = new THREE.Path();
      p.moveTo(ox0, oy0); p.lineTo(ox0, oy1); p.lineTo(ox1, oy1); p.lineTo(ox1, oy0);
      p.closePath();
      sh.holes.push(p);
    });
    const m = new THREE.Mesh(new THREE.ShapeGeometry(sh, 10), b.mat);
    m.position.z = zIn + 0.0012;
    m.receiveShadow = true;
    g.add(m);
    /* 하단 면은 02 스타일에서 아트보드(투톤) ↔ 세로결 라인타공으로 재질만 바뀝니다 */
    if (b === bands[1]){ g.userData.toneLower = m; g.userData.toneSide = side; }
  });
  /* 허리 이음 — 몰딩 없이 2㎜ 그림자 홈만. 문처럼 경계선을 가로지르는 개구부는
     그 구간을 비워 따로 긋습니다. */
  let segs = [[-width/2, width/2]];
  (openings || []).forEach(o => {
    if (o.y0 > yS + 0.002 || o.y0 + o.h < yS - 0.002) return;
    const next = [];
    segs.forEach(([a0, a1]) => {
      if (a1 <= o.x0 || a0 >= o.x0 + o.w){ next.push([a0, a1]); return; }
      if (a0 < o.x0) next.push([a0, o.x0]);
      if (a1 > o.x0 + o.w) next.push([o.x0 + o.w, a1]);
    });
    segs = next;
  });
  segs.forEach(([a0, a1]) => {
    const sw = a1 - a0 - 0.004;
    if (sw < 0.02) return;
    const seam = new THREE.Mesh(new THREE.PlaneGeometry(sw, 0.0042), toneSeamMat());
    seam.position.set((a0 + a1) / 2, yS, zIn + 0.0017);
    seam.renderOrder = 3;
    g.add(seam);
  });
  /* 600 모듈 판 이음 — 상·하단 두 장에 같은 세로선이 이어집니다 */
  addArtboardSeams(g, width, openings, { fromLeft: fromLeft !== false, z: zIn + 0.0016, y0: Y0, y1: WALL_TOP });
  addCornerAO(g, width, zIn + 0.0021);
  return g;
}

/* 개구부가 있는 판재: 셀 분할 + 연속 UV 마감재 */
function buildWallGroup(name, openings, opts){
  const d = wallDesc(name);
  const g = new THREE.Group();
  g.rotation.y = d.rotY;
  g.position.set(d.pos[0], d.pos[1], d.pos[2]);
  g.name = 'wall:' + name;
  g.userData.wall = name;
  g.userData.tIn = d.tIn;
  g.userData.tTot = d.tTot;

  const w = d.width;
  const Y0 = -0.12;
  const zIn = d.zIn;
  const xs = [-w/2, w/2], ys = [Y0, WALL_TOP];
  openings.forEach(o => { xs.push(o.x0, o.x0 + o.w); ys.push(o.y0, o.y0 + o.h); });
  const ux = [...new Set(xs)].sort((a,b) => a-b);
  const uy = [...new Set(ys)].sort((a,b) => a-b);
  const cells = [];
  for (let i = 0; i < ux.length - 1; i++){
    for (let j = 0; j < uy.length - 1; j++){
      const cx0 = ux[i], cx1 = ux[i+1], cy0 = uy[j], cy1 = uy[j+1];
      const cw = cx1 - cx0, ch = cy1 - cy0;
      if (cw < 0.004 || ch < 0.004) continue;
      const inside = openings.some(o => cx0 >= o.x0 - 1e-4 && cx1 <= o.x0 + o.w + 1e-4 && cy0 >= o.y0 - 1e-4 && cy1 <= o.y0 + o.h + 1e-4);
      if (inside) continue;
      cells.push({ x: (cx0 + cx1)/2, y: (cy0 + cy1)/2, w: cw, h: ch });
    }
  }

  /* 단면 층 — 안쪽 면에서 바깥으로 한 겹씩 따로 세웁니다.
     위 시점에서 외벽·(더블)공기층·내벽이 각각 다른 면으로 읽히게 하는 부분입니다. */
  const layerZ = [];
  let cursor = zIn;
  d.layers.forEach(L => { layerZ.push({ t: L.t, k: L.k, zc: cursor - L.t/2 }); cursor -= L.t; });

  layerZ.forEach(L => {
    if (L.k === 'air'){
      /* 공기층 — 안쪽 판과 바깥 판 사이 30㎜ 빈 틈. 위에서 보면 어두운 홈으로 남습니다.
         문·시창 개구부 자리는 비우고(같은 셀 분할), 앞·뒤 벽의 코너는 판재가 이어지는
         자리라 단단한 블록으로 메웁니다. 옆벽 쪽은 앞·뒤 벽과 같은 평면에서 부딪치지 않도록
         2㎜ 덜어 냅니다. */
      const runW = (name === 'front' || name === 'back') ? d.innerW : d.width - 0.004;
      const lim0 = -runW/2, lim1 = runW/2;
      cells.forEach(c => {
        const x0 = Math.max(lim0, c.x - c.w/2), x1 = Math.min(lim1, c.x + c.w/2);
        const cw = x1 - x0;
        if (cw < 0.004) return;
        const slot = new THREE.Mesh(new THREE.BoxGeometry(cw, c.h, L.t - 0.002), gapMaterial());
        slot.position.set((x0 + x1)/2, c.y, L.zc);
        slot.receiveShadow = true;
        g.add(slot);
      });
      const cornerW = (w - runW) / 2;
      if (cornerW > 0.004){
        const cornerMat = layerMaterial('outer');
        [-1, 1].forEach(sd => {
          const fill = new THREE.Mesh(new THREE.BoxGeometry(cornerW, WALL_TOP - Y0, L.t), cornerMat);
          fill.position.set(sd * (runW/2 + cornerW/2), (WALL_TOP + Y0)/2, L.zc);
          fill.castShadow = true; fill.receiveShadow = true;
          g.add(fill);
        });
      }
      return;
    }
    const mat = layerMaterials(L.k);
    cells.forEach(c => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(c.w, c.h, L.t), mat);
      m.position.set(c.x, c.y, L.zc);
      m.castShadow = true; m.receiveShadow = true;
      g.add(m);
    });
    /* 맞붙은 두 겹(플러스 정면) — 단면 위에 10㎜ 이음선을 그어 두 판으로 읽히게 */
    if (d.layers.length === 2 && L.k === 'outer'){
      const seam = new THREE.Mesh(new THREE.BoxGeometry(w - 0.004, 0.0010, 0.010), gapMaterial());
      seam.position.set(0, WALL_TOP + 0.0005, L.zc + L.t/2);
      g.add(seam);
    }
  });

  const shape = new THREE.Shape();
  shape.moveTo(-w/2, Y0); shape.lineTo(w/2, Y0); shape.lineTo(w/2, WALL_TOP); shape.lineTo(-w/2, WALL_TOP); shape.closePath();
  openings.forEach(o => {
    const p = new THREE.Path();
    p.moveTo(o.x0, o.y0); p.lineTo(o.x0, o.y0 + o.h); p.lineTo(o.x0 + o.w, o.y0 + o.h); p.lineTo(o.x0 + o.w, o.y0);
    p.closePath();
    shape.holes.push(p);
  });
  const faceGeo = new THREE.ShapeGeometry(shape, 10);
  const noInner = !!(opts && opts.noInner);
  /* 안쪽 마감 변형은 아래(외벽·외부 트림 뒤)에서 한 벌로 만듭니다 — 2026-12-27 */

  const outerShape = new THREE.Shape();
  outerShape.moveTo(-w/2, Y0); outerShape.lineTo(w/2, Y0); outerShape.lineTo(w/2, WALL_TOP); outerShape.lineTo(-w/2, WALL_TOP); outerShape.closePath();
  openings.forEach(o => {
    const p = new THREE.Path();
    const ox0 = -(o.x0 + o.w), ox1 = -o.x0;
    p.moveTo(ox0, o.y0); p.lineTo(ox0, o.y0 + o.h); p.lineTo(ox1, o.y0 + o.h); p.lineTo(ox1, o.y0);
    p.closePath();
    outerShape.holes.push(p);
  });
  const outer = new THREE.Mesh(new THREE.ShapeGeometry(outerShape, 10), skinMaterial());
  outer.rotation.y = Math.PI;
  outer.position.z = d.zOut - 0.0012;
  outer.receiveShadow = true;
  g.add(outer);
  g.userData.outer = outer;
  const outerTrims = new THREE.Group();
  g.add(outerTrims);
  addOuterTrims(outerTrims, w, openings, d.zOut - 0.011);
  g.userData.outerTrims = outerTrims;
  if (!noInner){
    /* ---- 안쪽 마감 변형을 미리 만들어 두고 보이기만 바꿉니다 (2026-12-27 · 12-28 개정) ----
       2026-12-28 정본 3트림:
         · 01 스탠다드 — 포인트 1면 풀 라인타공 + 나머지 3면 통 아트보드 (vOff)
         · 02 투톤     — 포인트 1면 풀 라인타공 등 그대로 + 나머지 3면 상·하 투톤(하단 800 / 상단 1,200) (vToneArt)
         · 03 시그니처 — 포인트 1면 풀 라인타공 등 그대로 + 나머지 3면 하단 세로결 800 + 상단 아트보드 (vToneSlat)
       라인타공 면(vSlat)은 세 트림 모두 항상 보이고, 변형 그룹 visible 만 토글합니다.
       색·결 변경은 restyleMaterialsInPlace() 가 공유 재질 참조만 맞바꿉니다. */
    const slatFace = !!(opts && opts.slatWall);
    let vOff = null, vSlat = null, vToneArt = null, vToneSlat = null;
    if (slatFace){
      vSlat = new THREE.Group(); vSlat.name = 'innerSlat';
      vSlat.userData.tIn = d.tIn;
      const sp = pick(SLAT, state.slat);
      buildSlatWall(vSlat, d.innerW, sp.hex, sp.grain);
      g.add(vSlat);
    } else {
      vOff = new THREE.Group(); vOff.name = 'innerOff';
      const inner = new THREE.Mesh(faceGeo, artboardMaterial(opts.innerHex, opts.innerRough));
      inner.position.z = zIn + 0.0012;
      inner.receiveShadow = true;
      vOff.add(inner);
      g.userData.inner = inner;
      /* 600 모듈 판 이음 — 문 면(front) 쪽 모서리부터 600 본판, 자투리는 반대쪽 끝.
         도면 발주표와 같은 원리이고 규격(1500·1800·2000·2200·2400)마다 갈라집니다. */
      addArtboardSeams(vOff, d.innerW, openings, { fromLeft: name !== 'right', z: zIn + 0.0016 });
      addCornerAO(vOff, d.innerW, zIn + 0.0021);
      addSkirting(vOff, d.innerW, openings, zIn);
      addCeilReveal(vOff, d.innerW, zIn);
      if (!(opts && opts.live) && window.BEO_PBR) window.BEO_PBR.dressWall({
        THREE, group: vOff, width: d.innerW, z: zIn + 0.0028, top: WALL_TOP, openings
      });
      g.add(vOff);
      /* 02 투톤 — 상·하 반반 50:50 (표준 벽체 1,000/1,000 · 2026-12-30 정본) */
      vToneArt = new THREE.Group(); vToneArt.name = 'innerToneArt';
      addToneInnerFace(vToneArt, d.innerW, openings, zIn, { mode: 'art', lowHex: toneLowAb().hex, lowRough: toneLowAb().rough, side: null }, name !== 'right', artSplitWorldY());
      addSkirting(vToneArt, d.innerW, openings, zIn);
      addCeilReveal(vToneArt, d.innerW, zIn);
      if (!(opts && opts.live) && window.BEO_PBR) window.BEO_PBR.dressWall({
        THREE, group: vToneArt, width: d.innerW, z: zIn + 0.0028, top: WALL_TOP, openings
      });
      g.add(vToneArt);
      /* 03 시그니처 — 상단 아트보드 1,200 + 하단 세로결 라인타공 800 */
      vToneSlat = new THREE.Group(); vToneSlat.name = 'innerToneSlat';
      const ts = toneSlatObj();
      addToneInnerFace(vToneSlat, d.innerW, openings, zIn, { mode: 'slat', slatHex: ts.hex, slatGrain: ts.grain, side: null }, name !== 'right', slatSplitWorldY());
      addSkirting(vToneSlat, d.innerW, openings, zIn);
      addCeilReveal(vToneSlat, d.innerW, zIn);
      if (!(opts && opts.live) && window.BEO_PBR) window.BEO_PBR.dressWall({
        THREE, group: vToneSlat, width: d.innerW, z: zIn + 0.0028, top: WALL_TOP, openings
      });
      g.add(vToneSlat);
    }
    g.userData.variants = { off: vOff, slat: vSlat, toneArt: vToneArt, toneSlat: vToneSlat };
    g.userData.slatWall = slatFace;
    applyWallTone(g);
  }
  return g;
}

/* 벽·안쪽 문 그룹의 마감 변형 보이기 — 현재 state.tone 에 맞춥니다.
   라인타공 면(포인트 1면)은 세 트림 모두 풀 라인타공 그대로 보입니다(2026-12-28). */
function applyWallTone(g){
  const v = g && g.userData && g.userData.variants;
  if (!v) return false;
  if (v.slat){ v.slat.visible = true; return true; }
  const t = state.tone || 'off';
  if (v.off) v.off.visible = t === 'off';
  if (v.toneArt) v.toneArt.visible = t === 'art';
  if (v.toneSlat) v.toneSlat.visible = t === 'slat';
  return true;
}

/* 공유 재질 키(sharedMat key) → 지금 스타일 상태의 재질. 스타일과 무관한 키는 null. */
function styleMatForKey(key){
  if (!key) return null;
  if (key.indexOf('ab:') === 0){
    /* ab:<role>:<hex>:<rough>:<rx>:<ry>:<side> */
    const p = key.split(':');
    const role = p[1], side = +p[6];
    if (role === 'ceil') return ceilMaterial();
    const ab = pick(ARTBOARD, state.artboard);
    const o = { role };
    if (side === THREE.DoubleSide) o.side = side;
    if (role === 'toneTop') return artboardMaterial(ab.hex, ab.rough, o);
    if (role === 'toneLow'){ const lo = toneLowAb(); return artboardMaterial(lo.hex, lo.rough, o); }
    return artboardMaterial(ab.hex, ab.rough, o);
  }
  if (key.indexOf('trim:') === 0) return trimsMat();
  if (key.indexOf('joint:') === 0) return jointLineMat();
  if (key.indexOf('slatWood:') === 0){ const s = pick(SLAT, state.slat); return slatWoodMaterial(s.hex, s.grain); }
  if (key.indexOf('lineperf:') === 0){
    const s = toneSlatObj();
    const side = +key.split(':')[3];
    return linePerfMaterial(s.hex, s.grain, side === THREE.DoubleSide ? THREE.DoubleSide : undefined);
  }
  return null;
}
/* 02 스타일 색·결 변경 — booth 안의 공유 재질 참조만 현재 상태로 맞바꿉니다(지오메트리 0). */
function restyleMaterialsInPlace(){
  if (!booth) return 0;
  const memo = new Map();
  const resolve = (m) => {
    const k = m && m.userData && m.userData._key;
    if (!k) return m;
    if (memo.has(m)) return memo.get(m);
    const nm = styleMatForKey(k) || m;
    memo.set(m, nm);
    return nm;
  };
  let n = 0;
  booth.traverse(o => {
    if (!o.isMesh || !o.material) return;
    if (Array.isArray(o.material)){
      let ch = false;
      const arr = o.material.map(m => { const nm = resolve(m); if (nm !== m) ch = true; return nm; });
      if (ch){ o.material = arr; n++; }
    } else {
      const nm = resolve(o.material);
      if (nm !== o.material){ o.material = nm; n++; }
    }
  });
  return n;
}
/* 02 스타일 전용 빠른 경로 — 구조(벽 변형) 토글 + 재질·마루 in-place 교체. 실패하면 false → 호출부가 rebuild 로 넘김. */
function restyleInPlace(){
  if (!booth || !parts.walls) return false;
  let ok = true;
  ['front', 'back', 'left', 'right'].forEach(k => { if (!applyWallTone(parts.walls[k])) ok = false; });
  if (parts.innerDoor) applyWallTone(parts.innerDoor);
  if (!ok) return false;
  parts.slatGroups = ['front', 'back', 'left', 'right'].map(k => parts.walls[k]).filter(g => g && g.userData.slatWall);
  restyleMaterialsInPlace();
  /* 마루 — 같은 마루면 공유 재질 그대로(참조 비교), 바꾸면 캐시된 재질로 교체 */
  if (parts.floor){
    const f = pick(FLOOR, state.floor);
    const fp = boothFootprint();
    const pair = floorMatSet(f.hex, f.grain, [fp.d / 1.15, fp.w / 1.15]);
    const want = [pair.edge, pair.edge, pair.mat, pair.edge, pair.edge, pair.edge];
    const cur = parts.floor.material;
    if (!Array.isArray(cur) || cur[2] !== pair.mat) parts.floor.material = want;
  }
  invalidate(2);
  return true;
}

/* 걸레받이 — 하단 몰딩. 조합의 몰딩 색(trimsMat)으로 사방 벽에 똑같이 들어갑니다.
   2026-11-30 실사 대조: 현장 사진의 걸레받이는 마루 위 20㎜ 안팎의 얇은 나무 띠입니다.
   (예전 75㎜ 높이 + 20㎜ 돌출 + 검정 홈 + 밝은 립은 사진과 전혀 달라 하단이 어색했습니다) */
function addSkirting(g, width, openings, zBase){
  const h = 0.021, dpt = 0.009;
  const z0 = (zBase == null) ? wallDesc('back').zIn : zBase;
  const mat = trimsMat();
  const segs = [];
  const doors = (openings || []).filter(o => o.y0 < 0.01);
  if (!doors.length){
    segs.push([-width/2, width/2]);
  } else {
    let cursor = -width/2;
    doors.sort((a,b) => a.x0 - b.x0).forEach(o => {
      if (o.x0 > cursor) segs.push([cursor, o.x0]);
      cursor = Math.max(cursor, o.x0 + o.w);
    });
    if (cursor < width/2) segs.push([cursor, width/2]);
  }
  segs.forEach(([x0, x1]) => {
    const sw = x1 - x0;
    if (sw < 0.01) return;
    const cx = (x0 + x1)/2;
    const m = new THREE.Mesh(new THREE.BoxGeometry(sw, h, dpt), mat);
    m.position.set(cx, h/2 - 0.0012, z0 + dpt/2);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
    // 상단 이음선 — 벽과 걸레받이가 만나는 자리의 1.6㎜ 음영
    const seam = new THREE.Mesh(new THREE.BoxGeometry(sw, 0.0016, 0.0012), jointLineMat());
    seam.position.set(cx, h + 0.0002, z0 + dpt + 0.0006);
    g.add(seam);
  });
}

/* 상단(천장) 몰딩 — 사방 벽 상단에 같은 단면으로 들어갑니다.
   2026-11-30 실사 대조: 현장 사진은 벽 상단을 따라 도는 **얇은 나무 띠 한 줄**(높이 20㎜ 안팎)이고,
   천장과 만나는 자리에는 검은 홈이 아니라 1~2㎜ 음영만 있습니다.
   (예전 52㎜ 몰딩 + 12㎜ 검정 홈 + 밝은 립은 후면·측면 상단을 두꺼운 액자처럼 만들고,
    립의 반사가 흰 빛 번짐으로 번졌습니다) */
function addCeilReveal(g, width, zBase){
  const z0 = (zBase == null) ? wallDesc('back').zIn : zBase;
  const mat = trimsMat();
  const h = 0.022, dpt = 0.010;
  /* 위·아래 면은 천장·벽에 붙어 실사에서는 그림자만 지는 면입니다.
     같은 재질로 두면 스칠 때 흰 선으로 번져(빛 번짐) 상·하단이 유난히 밝았습니다. */
  const edge = jointLineMat();
  const trim = new THREE.Mesh(
    new THREE.BoxGeometry(width, h, dpt),
    [mat, mat, edge, edge, mat, mat]
  );
  trim.position.set(0, H - h/2 - 0.0012, z0 + dpt/2);
  trim.castShadow = true; trim.receiveShadow = true;
  g.add(trim);
  // 천장 쪽 이음선 (1.8㎜)
  const top = new THREE.Mesh(new THREE.BoxGeometry(width, 0.0018, 0.0012), jointLineMat());
  top.position.set(0, H - 0.0023, z0 + dpt + 0.0006);
  g.add(top);
  // 벽 쪽 이음선 — 몰딩 아래로 지는 얇은 그림자
  const foot = new THREE.Mesh(new THREE.BoxGeometry(width, 0.0016, 0.0012), jointLineMat());
  foot.position.set(0, H - h - 0.0019, z0 + dpt + 0.0006);
  g.add(foot);
}


/* 외부 마감 — 하단 걸레받이 · 상단 밴드 · 모서리 트림 · 창 주변 세로 몰딩
   몰딩은 창이 있을 때만 창 좌우에 서고, 창이 없으면 알판끼리 바로 맞대어 마감합니다. */
function addOuterTrims(g, width, openings, zBase){
  const mat = extTrimMat();
  const zOut = (zBase == null) ? -T/2 - 0.011 : zBase;
  const doors = (openings || []).filter(o => o.y0 < 0.01);
  const wins  = (openings || []).filter(o => o.y0 >= 0.01);
  const segs = [];
  if (!doors.length){
    segs.push([-width/2 + 0.03, width/2 - 0.03]);
  } else {
    let cursor = -width/2 + 0.03;
    doors.sort((a,b) => a.x0 - b.x0).forEach(o => {
      if (o.x0 - 0.06 > cursor) segs.push([cursor, o.x0 - 0.06]);
      cursor = Math.max(cursor, o.x0 + o.w + 0.06);
    });
    if (cursor < width/2 - 0.03) segs.push([cursor, width/2 - 0.03]);
  }
  /* 하단 걸레받이 — 띠의 아래면을 부스 실제 하단(EXT_BASE_Y)에 딱 맞춥니다.
     예전에는 y 0~0.078 에 떠 있어 모서리 수직 트림이 띠 아래로 12cm 삐져나온 것처럼 보였습니다
     (2026-12-12). */
  segs.forEach(([x0, x1]) => {
    const sw = x1 - x0;
    if (sw < 0.02) return;
    const m = new THREE.Mesh(new THREE.BoxGeometry(sw, EXT_SKIRT_H, 0.014), mat);
    m.position.set((x0+x1)/2, EXT_BASE_Y + EXT_SKIRT_H/2, zOut);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });
  // 상단 밴드
  const top = new THREE.Mesh(new THREE.BoxGeometry(width - 0.02, 0.052, 0.012), mat);
  top.position.set(0, WALL_TOP - 0.04, zOut + 0.001);
  top.castShadow = true; top.receiveShadow = true;
  g.add(top);
  // 모서리 수직 트림
  [-1, 1].forEach(sd => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.05, WALL_TOP + 0.12, 0.012), mat);
    m.position.set(sd * (width/2 - 0.028), WALL_TOP/2 - 0.06, zOut + 0.002);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });
  // 창 주변 세로 몰딩 — 창이 있는 벽에만, 창틀 바깥에 세로로 세웁니다
  const mh = WALL_TOP - 0.16;
  wins.forEach(o => {
    [o.x0 - 0.055, o.x0 + o.w + 0.055].forEach(x => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.05, mh, 0.013), mat);
      m.position.set(x, 0.08 + mh/2, zOut - 0.001);
      m.castShadow = true; m.receiveShadow = true;
      g.add(m);
    });
  });
}
/* 구멍 뚫린 판(문짝 등) */
function holePanel(w, h, t, holes, mat){
  const grp = new THREE.Group();
  const xs = [-w/2, w/2], ys = [-h/2, h/2];
  holes.forEach(o => { xs.push(o.x0, o.x0 + o.w); ys.push(o.y0, o.y0 + o.h); });
  const ux = [...new Set(xs)].sort((a,b) => a-b);
  const uy = [...new Set(ys)].sort((a,b) => a-b);
  for (let i = 0; i < ux.length - 1; i++){
    for (let j = 0; j < uy.length - 1; j++){
      const cx0 = ux[i], cx1 = ux[i+1], cy0 = uy[j], cy1 = uy[j+1];
      const cw = cx1 - cx0, ch = cy1 - cy0;
      if (cw < 0.003 || ch < 0.003) continue;
      const inside = holes.some(o => cx0 >= o.x0 - 1e-4 && cx1 <= o.x0 + o.w + 1e-4 && cy0 >= o.y0 - 1e-4 && cy1 <= o.y0 + o.h + 1e-4);
      if (inside) continue;
      const m = new THREE.Mesh(new THREE.BoxGeometry(cw + 0.0016, ch + 0.0016, t), mat);
      m.position.set((cx0 + cx1)/2, (cy0 + cy1)/2, 0);
      m.castShadow = true; m.receiveShadow = true;
      grp.add(m);
    }
  }
  return grp;
}

/* 창 */
function addWindow(parent, o, opts = {}){
  const g = new THREE.Group();
  g.name = 'window';
  const isDouble = !!opts.double;
  const fw = isDouble ? 0.042 : 0.03;
  const wallT = opts.tot || T;
  const zc = (opts.zc != null) ? opts.zc : 0;
  const depth = isDouble ? (wallT + 0.09) : (wallT + 0.016);
  const frameMat = extTrimMat();
  const gasket = stdMat({ color: 0x1B1D1F, roughness: 0.85 });
  const cx = o.x0 + o.w/2, cy = o.y0 + o.h/2;
  const bars = [
    [fw, o.h + fw*2, cx - o.w/2 - fw/2, cy],
    [fw, o.h + fw*2, cx + o.w/2 + fw/2, cy],
    [o.w, fw, cx, o.y0 - fw/2],
    [o.w, fw, cx, o.y0 + o.h + fw/2]
  ];
  bars.forEach(([bw, bh, bx, by]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, depth), frameMat);
    m.position.set(bx, by, zc);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });
  if (isDouble){
    // 이중창: 미닫이 중간 수직 샷시바 + 안팎 이중 유리
    const mid = new THREE.Mesh(new THREE.BoxGeometry(0.036, o.h, depth - 0.018), frameMat);
    mid.position.set(cx, cy, zc);
    mid.castShadow = true; mid.receiveShadow = true;
    g.add(mid);
    [-0.028, 0.028].forEach(gz => {
      const gl = new THREE.Mesh(new THREE.PlaneGeometry(o.w - 0.01, o.h - 0.01), glassMaterial());
      gl.position.set(cx, cy, zc + gz);
      gl.renderOrder = 4;
      g.add(gl);
    });
  } else {
    // 창틀 안쪽 베벨 (반사)
    [1, -1].forEach(s => {
      const bev = new THREE.Mesh(new THREE.BoxGeometry(o.w + 0.02, 0.008, 0.012), stdMat({ color: 0xE8E3D8, roughness: 0.6 }));
      bev.position.set(cx, cy + s * (o.h/2 - 0.004), zc + s * 0.004);
      g.add(bev);
    });
    /* 기밀 가스켓 — 개구부를 막는 판이 아니라 창틀 안쪽을 도는 얇은 링입니다.
       (예전에는 이 자리에 창 전체를 덮는 판이 있어서 시창 안쪽이 보이지 않았습니다) */
    const gk = 0.014, gz = zc - 0.024, gd = 0.02;
    [[o.w + 0.01, gk, cx, o.y0 - gk/2 + 0.004],
     [o.w + 0.01, gk, cx, o.y0 + o.h + gk/2 - 0.004],
     [gk, o.h - 0.02, cx - o.w/2 - gk/2 + 0.004, cy],
     [gk, o.h - 0.02, cx + o.w/2 + gk/2 - 0.004, cy]].forEach(([gw, gh, gx, gy]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(gw, gh, gd), gasket);
      m.position.set(gx, gy, gz);
      g.add(m);
    });
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(o.w - 0.006, o.h - 0.006), glassMaterial());
    glass.position.set(cx, cy, zc);
    glass.renderOrder = 4;
    g.add(glass);
  }
  if (opts.project){
    const hinge = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, o.w * 0.86, 16), metalMat());
    hinge.rotation.z = Math.PI/2;
    hinge.position.set(cx, o.y0 + o.h - 0.03, zc + 0.03);
    g.add(hinge);
    const knob = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.016, 0.016), metalMat());
    knob.position.set(cx, o.y0 + 0.05, zc + 0.032);
    g.add(knob);
  }
  /* 2단계 실사 — 유리 끝면 틴트 · 이중창 알루미늄 스페이서 · 개구부 둘레 그늘
     (규격 드래그 중에는 건너뛰고 손을 뗀 재조립에서 붙입니다) */
  if (!opts.live && window.BEO_PBR) window.BEO_PBR.dressWindow({
    THREE, group: g, cx, cy, zc, w: o.w, h: o.h, double: isDouble,
    zInner: zc - wallT / 2 + 0.0025      /* 벽 안쪽 아트보드 면 바로 앞 */
  });
  parent.add(g);
  return g;
}

/* 2구 콘센트 / 스위치 */
function addPlate(parent, x, y, kind){
  const g = new THREE.Group();
  const w = 0.086;
  const h = kind === 'outlet' ? 0.155 : 0.09;
  const plate = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.009), stdMat({ color: 0xF7F4EE, roughness: 0.42, metalness: 0.03 }));
  plate.position.set(x, y, 0.012);
  plate.castShadow = true; plate.receiveShadow = true;
  g.add(plate);
  if (kind === 'outlet'){
    [-0.036, 0.036].forEach(dy => {
      const s = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.038, 0.007), stdMat({ color: 0x2A2C2E, roughness: 0.85 }));
      s.position.set(x, y + dy, 0.0175);
      g.add(s);
      const s2 = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.007, 0.004), stdMat({ color: 0xD8D3C6 }));
      s2.position.set(x, y + dy, 0.0195);
      g.add(s2);
    });
  } else {
    const tog = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.05, 0.008), stdMat({ color: 0xF1EEE6, roughness: 0.4 }));
    tog.position.set(x, y, 0.018);
    g.add(tog);
  }
  parent.add(g);
}

/* ---- 라인타공 벽 ---- */
function addBaseShadow(parent, width, zFront){
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(width - 0.02, 0.2),
    new THREE.MeshBasicMaterial({ map: baseShadowTexture(), transparent: true, depthWrite: false, opacity: 0.9 })
  );
  m.position.set(0, 0.1, zFront);
  m.renderOrder = 1;
  parent.add(m);
}

/* 라인타공 우레탄 마감 목재 재질 — 색·결 조합으로 공유 캐시(02 스타일 색 교체 때 참조만 바꿈) */
function slatWoodMaterial(hex, grain){
  return sharedMat('slatWood:' + hex + ':' + (grain ? 1 : 0), () => {
    const set = slatSet(hex, grain);
    return new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      map: set.map,
      normalMap: set.nrm, normalScale: new THREE.Vector2(0.85, 0.85),
      bumpMap: set.bump, bumpScale: 0.0014,
      roughnessMap: set.rough || null,
      roughness: set.rough ? 1.0 : (hex === '#EBE7DE' ? 0.40 : 0.48),
      metalness: 0.02,
      envMapIntensity: 0.55,
      clearcoat: 0.34, clearcoatRoughness: 0.38
    });
  });
}
function buildSlatWall(g, width, hex, grain){
  const inner = new THREE.Group();
  const T2 = (g.userData && g.userData.tIn != null) ? g.userData.tIn/2 : T/2;
  /* 라인타공 사이로 보이는 바탕 — 순검정 판이 아니라 실제 흑색 흡음 펠트입니다.
     순검정으로 두면 틈이 종이처럼 납작해 보입니다. */
  const plateMat = sharedMat('slatFelt:' + width.toFixed(2), () => {
    const felt = fabricSet();
    const feltMap = felt.map.clone(); feltMap.userData._clone = true; feltMap.needsUpdate = true;
    feltMap.repeat.set((width-0.006)/0.9, WALL_TOP/1.9);
    const feltNrm = felt.nrm.clone(); feltNrm.userData._clone = true; feltNrm.needsUpdate = true;
    feltNrm.repeat.copy(feltMap.repeat);
    return new THREE.MeshPhysicalMaterial({
      color: 0x171614, map: feltMap, normalMap: feltNrm,
      normalScale: new THREE.Vector2(0.7, 0.7),
      roughness: 0.98, metalness: 0, envMapIntensity: 0.20,
      sheen: 0.45, sheenRoughness: 0.95, sheenColor: new THREE.Color(0xC9C1B2)
    });
  });
  const plate = new THREE.Mesh(
    new THREE.PlaneGeometry(width - 0.006, WALL_TOP),
    plateMat
  );
  plate.position.set(0, WALL_TOP / 2, T2 + 0.004);
  plate.receiveShadow = true;
  inner.add(plate);

  const slatW = 0.036, gap = 0.004, step = slatW + gap;   // 600 모듈당 15골 — 실제 라인타공 피치(40㎜)
  const usable = width - 0.05;
  const count = Math.max(2, Math.floor(usable / step));
  const total = count * step - gap;
  const x0 = -total/2 + slatW/2;
  /* 우레탄 마감 목재 — 결을 따라 가는 노멀맵 + 얇은 클리어코트로
     스치는 빛에서만 결이 반짝이게 합니다. */
  const mat = slatWoodMaterial(hex, grain);
  const y0 = 0.024, y1 = WALL_TOP - 0.03;   // 실사처럼 걸레받이 위에서 바로 라인타공이 시작 (예전엔 72㎜ 아래에 검정 펠트가 드러났습니다)
  const geo = new THREE.BoxGeometry(slatW, y1 - y0, 0.020);
  const inst = new THREE.InstancedMesh(geo, mat, count);
  inst.castShadow = true;
  inst.receiveShadow = true;
  const m4 = new THREE.Matrix4();
  const col = new THREE.Color();
  for (let i = 0; i < count; i++){
    m4.makeTranslation(x0 + i * step, (y0 + y1)/2, T2 + 0.013 + ((i * 37) % 7 - 3) * 0.00012);
    inst.setMatrixAt(i, m4);
    /* 같은 결을 15번 복제한 띠처럼 보이지 않게 라인타공마다 명도를 2%씩 흘립니다 */
    const k = 0.965 + (((i * 53) % 11) / 11) * 0.07;
    col.setRGB(k, k * 0.998, k * 0.993);
    inst.setColorAt(i, col);
  }
  inst.instanceMatrix.needsUpdate = true;
  if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
  inner.add(inst);

  // 라인타공 양 끝 마감재 (사진의 흰 엣지 트림)
  [-1, 1].forEach(s => {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.026, y1 - y0, 0.034), trimsMat());
    post.position.set(s * (total/2 + gap + 0.011), (y0 + y1)/2, T2 + 0.017);
    post.castShadow = true; post.receiveShadow = true;
    inner.add(post);
  });
  // 라인타공 상단 마감 · 걸레받이 — 사방 벽과 같은 단면의 상·하단 몰딩을 라인타공 면 앞에 세웁니다
  // (예전엔 라인타공 벽 상단 마감이 천장 위(y=WALL_TOP)에 있어 내부에서 상단 몰딩이 아예 보이지 않았습니다 — 2026-11-29)
  addCeilReveal(g, width - 0.006, T2 + 0.029);
  addSkirting(g, width - 0.006, [], T2 + 0.029);

  g.add(inner);
  g.userData.slatInst = inst;
  addBaseShadow(inner, width, T2 + 0.032);
  return inner;
}

/* ---- 조명 무드(색온도) 연출 — 4000K 아늑한 밤 · 6500K 환한 낮 (2026-12-30) ----
   state.ledTemp 하나가 기구 발광·빛 웅덩이·스포트·실내 확산광·천장 워시까지 모두 같은 방향으로
   끌고 갑니다. 4000K = 따뜻한 앰버 + 은은히 낮춘 광량 / 6500K = 시원한 주광 + 한 단계 밝은 광량.
   · 색온도를 바꿀 때는 applyLedTemp() 가 이 값으로 재질 색만 제자리에서 갈아 끼우고 0.32초 페이드합니다
     (지오메트리 재생성·rebuild 0 · 카메라 이동 0). */
/* 2027-01-01 — 4000K 주백색이 피치·주황(#FFD293 · #FFE1B8 · #FFCB92)으로 너무 따뜻해
   화이트·연그레이 벽이 연베이지로 변색되던 문제. 실물 4000K LED 의 자연스러운 주백색(약한 따뜻함만 남기고)
   + 환경광·헤미스피어·바운스 세기를 함께 올려 화이트는 화이트·연그레이는 연그레이로 보이게 보정.
   (6500K 주광색은 그대로) */
const TEMP_FX = {
  '4000': {
    fixture: 0xFFF0D8, led: 0xFFF6E6, glow: 0xFFF0DC, spot: 0xFFF0D8,
    fill: 0xFFF2E0, wash: 0xFFF4E4, hemiCol: 0xFFF4E6, keyCol: 0xFFF5E8, softCol: 0xFFF2E2,
    fillK: 0.95, hemiK: 0.88, keyK: 0.90, softK: 0.88, washK: 0.30, ledEm: 1.20
  },
  '6500': {
    fixture: 0xC9DEFF, led: 0xE3F0FF, glow: 0xD3E5FF, spot: 0xC9DEFF,
    fill: 0xC0D9FF, wash: 0xD6E6FF, hemiCol: 0xE4F0FF, keyCol: 0xF0F6FF, softCol: 0xE3EFFF,
    fillK: 1.26, hemiK: 1.07, keyK: 1.00, softK: 1.03, washK: 0.46, ledEm: 1.55
  }
};
function tempFx(){ return TEMP_FX[state.ledTemp] || TEMP_FX['4000']; }
function lightColor(){
  return tempFx().fixture;
}
function lightGlowColor(){
  return tempFx().glow;
}

/* ---- COB 매립등 (실제 다운라이트 구조) ----
   2027-01-02 — 3인치 슬림 다운라이트 비율로 축소: 천장 타공 Ø75(반지름 0.0375) · 트림 외경 Ø90 ·
   반사갑 개구 Ø60 · COB 발광면 Ø35. 천장 타공(ceilingFaceGeometry)과 베젤이 같은 반지름을 씁니다. */
const COB_HOLE_R = 0.0375;
function buildCobDownlight(colorTemp){
  const g = new THREE.Group();
  const col = colorTemp;

  // 매립 슬리브 — 천장 위로 올라가는 원통
  const sleeve = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0312, 0.0312, 0.075, 40, 1, true),
    new THREE.MeshStandardMaterial({
      color: 0x1E1D1A, roughness: 0.62, metalness: 0.35,
      side: THREE.BackSide, envMapIntensity: 0.5
    })
  );
  sleeve.position.y = 0.038;
  g.add(sleeve);

  // 리플렉터 (새틴 알루미늄 원뿔대) — 빛을 받아 안쪽이 밝게 보입니다
  const refl = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0195, 0.0300, 0.044, 40, 1, true),
    new THREE.MeshStandardMaterial({
      color: 0x8A8378, metalness: 0.45, roughness: 0.38,
      side: THREE.DoubleSide, envMapIntensity: 0.9,
      emissive: col, emissiveIntensity: 0.18
    })
  );
  refl.position.y = 0.026;
  g.add(refl);

  // 리플렉터 안쪽 은은한 빛 (켜진 등처럼 보이도록)
  const throat = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0198, 0.0295, 0.042, 36, 1, true),
    new THREE.MeshBasicMaterial({
      color: lightGlowColor(), transparent: true, opacity: 0.05,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide
    })
  );
  throat.position.y = 0.026;
  throat.renderOrder = 3;
  g.add(throat);

  // COB 발광면
  const lens = new THREE.Mesh(
    new THREE.CircleGeometry(0.0175, 36),
    new THREE.MeshStandardMaterial({
      color: 0x14140F, emissive: col, emissiveIntensity: 2.4,
      roughness: 0.45, metalness: 0
    })
  );
  lens.rotation.x = Math.PI / 2;
  lens.position.y = 0.046;
  g.add(lens);

  // 개구부에서 새어 나오는 빛 (비스듬한 각도에서도 켜진 게 보이게)
  const aperture = new THREE.Mesh(
    new THREE.CircleGeometry(0.0285, 40),
    new THREE.MeshBasicMaterial({
      map: glowTexture(), color: lightGlowColor(), transparent: true,
      depthWrite: false, opacity: 0.07
    })
  );
  aperture.rotation.x = Math.PI / 2;
  aperture.position.y = 0.0072;
  aperture.renderOrder = 3;
  g.add(aperture);

  // 베젤 링 — 천장 타공(반지름 COB_HOLE_R)을 6.3㎜ 덮으며 안쪽으로 7.5㎜ 보입니다
  const bezel = new THREE.Mesh(
    new THREE.RingGeometry(0.0300, COB_HOLE_R + 0.0077, 64),
    stdMat({ color: 0xF1EDE4, roughness: 0.5, metalness: 0.03, envMapIntensity: 0.8 })
  );
  bezel.rotation.x = Math.PI / 2;
  bezel.position.y = 0.0008;
  g.add(bezel);

  // 링 안쪽 얇은 홈
  const groove = new THREE.Mesh(
    new THREE.RingGeometry(0.0288, 0.0300, 64),
    stdMat({ color: 0xBDB6A8, roughness: 0.8 })
  );
  groove.rotation.x = Math.PI / 2;
  groove.position.y = 0.0006;
  g.add(groove);

  // 천장 빛 번짐
  const halo = new THREE.Mesh(
    new THREE.PlaneGeometry(0.42, 0.42),
    new THREE.MeshBasicMaterial({
      map: glowTexture(), color: lightGlowColor(), transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.022
    })
  );
  halo.rotation.x = Math.PI / 2;
  halo.position.y = -0.0018;
  halo.renderOrder = 3;
  g.add(halo);

  // 렌즈 자체 발광 번짐 (정면에서 봤을 때 빛무리)
  const spark = new THREE.Mesh(
    new THREE.PlaneGeometry(0.07, 0.07),
    new THREE.MeshBasicMaterial({
      map: glowTexture(), color: lightGlowColor(), transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.03
    })
  );
  spark.rotation.x = Math.PI / 2;
  spark.position.y = 0.0735;
  spark.renderOrder = 3;
  g.add(spark);

  return g;
}

function ledTempPick(){ return pick(LEDTEMP, state.ledTemp); }

/* ---- 중앙 원형 LED등 — 내경 4.0㎡ 미만 (사진의 플러시 원형 조명) ---- */
function buildRoundLed(){
  const g = new THREE.Group();
  const R = 0.185;
  // 외곽 아크릴 링 베젤
  const bezel = new THREE.Mesh(
    new THREE.CylinderGeometry(R, R, 0.028, 56, 1, false),
    stdMat({ color: 0xF4F0E7, roughness: 0.42, metalness: 0.02, envMapIntensity: 0.9 })
  );
  bezel.position.y = 0.014;
  g.add(bezel);
  const lip = new THREE.Mesh(
    new THREE.TorusGeometry(R - 0.004, 0.008, 12, 56),
    stdMat({ color: 0xFAF7F0, roughness: 0.35, metalness: 0.03 })
  );
  lip.rotation.x = Math.PI / 2;
  lip.position.y = 0.001;
  g.add(lip);
  // 확산판
  const diff = new THREE.Mesh(
    new THREE.CircleGeometry(R - 0.026, 56),
    new THREE.MeshStandardMaterial({
      color: 0xFFFDF8, emissive: ledTempPick().hex,
      emissiveIntensity: tempFx().ledEm,
      emissiveMap: diffuserTexture(), roughness: 0.62, metalness: 0
    })
  );
  diff.rotation.x = Math.PI / 2;
  diff.position.y = -0.0015;
  g.add(diff);
  // 빛 번짐
  const halo = new THREE.Mesh(
    new THREE.PlaneGeometry(1.05, 1.05),
    new THREE.MeshBasicMaterial({
      map: glowTexture(), color: ledTempPick().hex, transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false,
      opacity: state.ledTemp === '6500' ? 0.055 : 0.045
    })
  );
  halo.rotation.x = Math.PI / 2;
  halo.position.y = -0.004;
  halo.renderOrder = 3;
  g.add(halo);
  g.userData.diff = diff;
  g.userData.halo = halo;
  return g;
}

/* ---- 고와트 정사각 520×520 · 50W 면조명 (실내 4.0㎡ 이상) — 천장 밀착 슬림 판넬 ----
   2027-01-02 — 640×640 은 천장 폭(내경 2m 안팎)에 너무 컸습니다 → 520×520 으로 축소.
   중앙 600 모듈 판(±307.5 이음선) 안에 47.5㎜ 여유를 두고 정중앙에 앉아 줄눈과 겹치지 않습니다.
   테두리는 네 개 박스 대신 한 장의 라운드 링(Extrude)으로 — 검정·베이지 천장 어디서나
   슬림한 다크 띠 하나로 떨어지고, 확산판은 테두리 안쪽으로 12㎜ 파고들어 들어가
   발광면 경계의 계단현상·이중 선 없이 매끄럽게 마감됩니다. */
function roundedRectPath(p, w, h, r){
  const rr = Math.max(0.001, Math.min(r, w/2, h/2)), x = -w/2, y = -h/2;
  p.moveTo(x + rr, y);
  p.lineTo(x + w - rr, y); p.absarc(x + w - rr, y + rr, rr, -Math.PI/2, 0, false);
  p.lineTo(x + w, y + h - rr); p.absarc(x + w - rr, y + h - rr, rr, 0, Math.PI/2, false);
  p.lineTo(x + rr, y + h); p.absarc(x + rr, y + h - rr, rr, Math.PI/2, Math.PI, false);
  p.lineTo(x, y + rr); p.absarc(x + rr, y + rr, rr, Math.PI, Math.PI*1.5, false);
  return p;
}
function buildPanelLed(plan){
  const g = new THREE.Group();
  const sx = plan.w;                                  // 가로(X) 520 ㎜
  const sz = plan.d;                                  // 세로(Z) 520 ㎜ — 정사각 단일 규격
  const edge = 0.014;                                 // 슬림 테두리 폭(14㎜)
  const rOut = 0.030, rIn = 0.020;                    // 모서리 라운드
  const frameMat = stdMat({ color: 0x2A2D30, roughness: 0.44, metalness: 0.55, envMapIntensity: 0.75 });
  /* 천장면 기준 −1.2 ㎜(비드) ~ +9.2 ㎜(천장 속) — 실제 매립 판넬처럼 9 ㎜만 아래로 내려옵니다. */
  const ring = roundedRectPath(new THREE.Shape(), sx, sz, rOut);
  ring.holes.push(roundedRectPath(new THREE.Path(), sx - edge*2, sz - edge*2, rIn));
  const frameGeo = new THREE.ExtrudeGeometry(ring, { depth: 0.008, bevelEnabled: true, bevelThickness: 0.0012, bevelSize: 0.0012, bevelSegments: 2, curveSegments: 10 });
  const frame = new THREE.Mesh(frameGeo, frameMat);
  frame.rotation.x = Math.PI / 2;
  frame.position.y = 0;
  g.add(frame);
  /* 확산판 — 테두리 안쪽, 천장면 1.5 ㎜ 아래. 테두리 밑으로 12 ㎜ 파고들어 발광면 끝을 숨깁니다. */
  const dW = Math.max(0.05, sx - edge*2 + 0.024), dH = Math.max(0.05, sz - edge*2 + 0.024);
  const diffGeo = new THREE.ShapeGeometry(roundedRectPath(new THREE.Shape(), dW, dH, rIn + 0.006), 10);
  {
    /* ShapeGeometry 의 UV 는 로컬 좌표(m) — 0~1 텍스처(확산 그라데이션)에 맞게 다시 매핑 */
    const pos = diffGeo.attributes.position, uv = diffGeo.attributes.uv;
    for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i) / dW + 0.5, pos.getY(i) / dH + 0.5);
    uv.needsUpdate = true;
  }
  const diff = new THREE.Mesh(
    diffGeo,
    new THREE.MeshStandardMaterial({
      color: 0xFFFDF8, emissive: ledTempPick().hex,
      emissiveIntensity: tempFx().ledEm * 0.90,
      emissiveMap: diffuserTexture(), roughness: 0.58, metalness: 0
    })
  );
  diff.rotation.x = Math.PI / 2;
  diff.position.y = -0.0015;
  g.add(diff);
  /* 빛 번짐 — 판넬 모양을 따라 넓게 */
  const halo = new THREE.Mesh(
    new THREE.PlaneGeometry(sx * 1.55, sz * 1.45),
    new THREE.MeshBasicMaterial({
      map: glowTexture(), color: ledTempPick().hex, transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false,
      opacity: state.ledTemp === '6500' ? 0.055 : 0.045
    })
  );
  halo.rotation.x = Math.PI / 2;
  halo.position.y = -0.004;
  halo.renderOrder = 3;
  g.add(halo);
  g.userData.diff = diff;
  g.userData.halo = halo;
  g.userData.plan = plan;
  return g;
}

/* 천장 정중앙 등 — 실내 면적 4.0㎡ 로 원형/사각이 갈린다 (도면·발주표와 같은 기준) */
function attachCentralLed(){
  const plan = centralLightPlan();
  const led = plan.type === 'round' ? buildRoundLed() : buildPanelLed(plan);
  led.userData.plan = plan;
  /* 프로젝트창이 켜지면 창과 겹치지 않게 LED 를 뒤(-z)로 비켜 세운다 (2026-12-21) */
  const lo = centralLedOffset();
  led.position.set(lo.x, H, lo.z);
  booth.add(led);
  parts.led = led;
  parts.cenPlan = plan;
  return led;
}

/* ---- 조명 배치 계획 (천장 홀 · 실제 조명이 같은 좌표를 씁니다) ---- */
function lightLayout(slatName){
  const w = wallDesc(slatName).innerW;
  /* 저층 공간(외고 ≤ 1,850mm · slim1) — 상부 매립등(COB 2구)을 시공하지 않으므로
     천장 매립 홀(cobHoles)도, COB 기구·스포트도 만들지 않는다. 천장 중앙 원형 직부등 1구는
     attachCentralLed() 가 그립니다. (2026-12-30 — 저층인데 COB 구멍이 뚫려 보이던 것)
     이전에는 lightLayout 기본(COB) 경로로 떨어져 구멍 2개가 천장 판에 그대로 뚫렸고,
     applyLowCeilFx 는 기구만 숨겨 구멍이 하늘처럼 비쳐 보였습니다. */
  if (lowCeilOn() || state.light === 'slim1'){
    const g = new THREE.Group();
    g.name = 'lights-slim';
    return { mode:'slim', group:g, cobHoles: [], cobs: [], n: 0, w };
  }
  if (state.light === 'rail_u'){
    /* ㄷ자 — 라인타공 면과 무관하게 부스 좌표로 3면에 깐다 (문은 항상 정면) */
    const g = new THREE.Group();
    g.name = 'lights-u';
    return { mode:'rail_u', group:g, railU: railUPlan(), cobHoles: [], cobs: [], w };
  }
  const group = new THREE.Group();
  const d = wallDesc(slatName);
  group.position.set(d.pos[0], 0, d.pos[2]).addScaledVector(wallInward(slatName), d.zIn);
  group.rotation.y = d.rotY;
  group.updateMatrixWorld(true);
  if (state.light === 'rail'){
    /* 레일 길이는 도면(blueprint)과 같은 값 — 내부 길이로 1m/1.5m/2m 자동, 내부보다 길면 축소 */
    const railLen = railLenMM() / 1000;
    return { mode:'rail', group, w, railLen, zRail: 0.46, cobHoles: [], cobs: [] };
  }
  const n = 2;                       /* COB 매립등 2구 — 도면(COB 2구)과 같게 */
  const spread = w / 3;              /* 내부 3등분 1/3·2/3 → 중심에서 ±w/6 (도면 타공점과 같은 자리) */
  const zCob = 0.20;                 /* 아트보드 면에서 200 ㎜ = 부스 바깥 맨 끝 310 ㎜ (도면과 동일) */
  const cobs = [];
  for (let i = 0; i < n; i++){
    const t = n === 1 ? 0 : (i / (n - 1) - 0.5) * spread;
    cobs.push({ x: t, z: zCob, world: group.localToWorld(new THREE.Vector3(t, 0, zCob)) });
  }
  // world 좌표 → 천장 홀 (booth 로컬 = 월드)
  const cobHoles = cobs.map(c => ({ x: c.world.x, z: c.world.z }));
  return { mode:'cob', group, w, cobs, cobHoles, n, spread, zCob };
}

/* ---- 조명 설치 ---- */
/* 2026-12-30 — 레일등 헤드에서 벽까지 이어지던 가산 빛 기둥(addBeamCone)은 걷어 냈습니다.
   둘레 방향 감쇠가 없어 칼날 같은 콘 가장자리가 생겼고, 빛 기둥이 사각 잔상처럼 보였습니다. */
/* 트랙 헤드 한 개 — 기존 레일등 헤드와 같은 모양 (어댑터·몸통·반사경·렌즈·후광) */
function buildRailHead(warm, trackMat){
  const head = new THREE.Group();
  const ad = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.045, 0.026), trackMat);
  ad.position.y = 0.028; head.add(ad);
  const body = new THREE.Mesh(
    new THREE.CylinderGeometry(0.036, 0.043, 0.10, 28),
    new THREE.MeshStandardMaterial({ color: 0x24272A, metalness: 0.78, roughness: 0.32, envMapIntensity: 1.1 })
  );
  body.castShadow = true; head.add(body);
  const cone = new THREE.Mesh(
    new THREE.CylinderGeometry(0.020, 0.037, 0.055, 28, 1, true),
    new THREE.MeshStandardMaterial({ color: 0x3A3A36, metalness: 0.95, roughness: 0.18, side: THREE.DoubleSide })
  );
  cone.position.y = -0.024; head.add(cone);
  const lens = new THREE.Mesh(
    new THREE.CircleGeometry(0.019, 24),
    new THREE.MeshStandardMaterial({ color: 0x0A0A0A, emissive: warm, emissiveIntensity: 2.6, roughness: 0.4 })
  );
  lens.rotation.x = -Math.PI / 2; lens.position.y = -0.049; head.add(lens);
  const halo = new THREE.Mesh(
    new THREE.PlaneGeometry(0.3, 0.3),
    new THREE.MeshBasicMaterial({ map: glowTexture(), color: lightGlowColor(), transparent: true,
                                  blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.20 })
  );
  halo.rotation.x = -Math.PI / 2; halo.position.y = -0.052; halo.renderOrder = 3; head.add(halo);
  return head;
}
/* ---- 스포트라이트 고정 풀 (2026-12-18) ----
   레일등 ↔ COB 매립등을 바꿀 때마다 스포트를 지웠다 새로 만들면 씬의 스포트 개수가
   달라지고, Three.js 는 조명 개수를 셰이더 프로그램 키에 넣기 때문에 모든 재질의
   프로그램을 다시 링크합니다(실측: 레일등 클릭 1회에 프로그램 3~6개 재생성).
   개수를 기기 예산(터치 5 · PC 10)으로 고정해 두고 위치·세기만 갈아 끼우면
   조명을 바꿔도 재링크가 0회입니다. 예전 pruneBoothSpots 와 같은 개수·같은 균등 간격입니다. */
let spotPool = null;
let spotWanted = [];
let _lightVariants = Object.create(null);
function spotBudget(){ return isTouchDevice() ? 5 : 10; }
function ensureSpotPool(){
  if (spotPool) return spotPool;
  spotPool = [];
  for (let i = 0; i < spotBudget(); i++){
    const sp = new THREE.SpotLight(0xFFFFFF, 0, 5, 0.9, 0.9, 2);
    sp.name = 'boothSpot' + i;
    sp.userData._poolSpot = true;
    sp.castShadow = false;
    sp.position.set(0, H, 0);
    sp.target.userData._poolSpot = true;
    sp.target.position.set(0, 1.2, 0);
    scene.add(sp.target);
    scene.add(sp);
    spotPool.push(sp);
  }
  return spotPool;
}
/* 조명 기구를 만들면서 '여기에 스포트가 필요하다'만 모아 둡니다 */
function wantSpot(wp, tp, color, intensity, distance, angle, penumbra, decay){
  spotWanted.push({ wp: wp.clone(), tp: tp.clone(), color, intensity, distance, angle, penumbra, decay });
}
/* 모인 요청을 풀에 배분 — 요청이 예산보다 많으면 고르게 솎아 냅니다 */
function applySpotPool(){
  const pool = ensureSpotPool();
  const want = spotWanted;
  spotWanted = [];
  let pick = want;
  if (want.length > pool.length){
    pick = [];
    const step = want.length / pool.length;
    for (let i = 0; i < pool.length; i++) pick.push(want[Math.min(want.length - 1, Math.round(i * step))]);
  }
  pool.forEach((sp, i) => {
    const w = pick[i];
    if (!w){
      sp.intensity = 0;
      sp.position.set(0, H, 0);
      sp.target.position.set(0, 1.2, 0);
      return;
    }
    if (w.color != null) sp.color.set(w.color);
    sp.intensity = w.intensity;
    sp.distance = w.distance;
    sp.angle = w.angle;
    sp.penumbra = w.penumbra;
    sp.decay = w.decay;
    sp.position.copy(w.wp);
    sp.target.position.copy(w.tp);
    sp.target.updateMatrixWorld();
  });
  window.__cfgSpotsPruned = Math.max(0, want.length - pick.length);
  window.__cfgSpots = pick.length;
}
function pruneBoothSpots(){ applySpotPool(); }
/* ============================================================================
   [조명 옵션 전환 — 부스 전체를 다시 짓지 않습니다] 2026-12-18 — 레일등 클릭 시 딜레이
   레일등 ↔ COB 매립등은 천장 판의 매립등 구멍과 조명 기구만 다릅니다. 그런데 지금까지는
   rebuild() 로 벽·바닥·천장·악기 리그를 통째로 다시 만들어, 클릭마다 지오메트리 200여 개를
   GPU 에 다시 올리고 카메라를 520ms 트윈으로 돌렸습니다(그 사이 화면이 멈춘 듯 보임).
   여기서는 ① 천장 판 1장의 지오메트리 ② 조명 기구 그룹 ③ 중앙등 ④ 스포트 배분만
   갈아 끼웁니다 — 구조는 그대로 두므로 지오메트리 재업로드도, 카메라 트윈도 없습니다.
   ============================================================================ */
function lightModeKey(){ return state.light === 'rail_u' ? 'rail_u' : (state.light === 'rail' ? 'rail' : (state.light === 'slim1' ? 'slim1' : 'cob4000')); }
function registerLightVariant(mode, group, anchor, holes){
  _lightVariants[mode] = { group, anchor, spots: spotWanted.slice(), holes: (holes || []) };
  return _lightVariants[mode];
}
/* 모드별 조명 기구 — 없는 것만 만듭니다(있으면 그대로 재사용, 셰이더·지오메트리 재생성 없음) */
function lightVariant(mode){
  const hit = _lightVariants[mode];
  if (hit && hit.group && hit.group.parent === booth) return hit;
  const keepLight = state.light, keepAnchor = parts.lightAnchor, keepWanted = spotWanted;
  state.light = mode;
  spotWanted = [];
  const plan = lightLayout(state.slatPos || 'back');
  const group = buildLights(plan);
  const entry = registerLightVariant(mode, group, parts.lightAnchor, plan.cobHoles);
  spotWanted = keepWanted;
  state.light = keepLight;
  parts.lightAnchor = keepAnchor;
  return entry;
}
/* 조명 옵션 전환 — 천장 판 구멍 + 기구 표시 + 스포트 배분만 (구조 재생성 없음) */
function swapLightOnly(){
  if (!booth || !parts.ceiling || !parts.ceilFace){ rebuild({ noShadow: true }); return; }
  const mode = lightModeKey();
  const v = lightVariant(mode);
  Object.keys(_lightVariants).forEach(m => {
    const g = _lightVariants[m].group;
    if (g && g.parent === booth) g.visible = (m === mode);
  });
  parts.lightGroup = v.group;
  parts.lightAnchor = v.anchor;
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const projHole = projectOn() ? projectWindowRect(W, D, state.project) : null;
  parts.ceilFace.geometry.dispose();
  parts.ceilFace.geometry = ceilingFaceGeometry(W, D, projHole, v.holes);
  parts.lightSpots = v.spots.slice();
  spotWanted = v.spots.slice();
  applySpotPool();
  collectLampFx();
  applyLampMode();
  if (parts.hsLight && (parts.lightAnchor || lowCeilOn())){
    if (lowCeilOn()){
      const lo = centralLedOffset();
      parts.hsLight.pos.set(lo.x, H * heightPreviewScale() - 0.06, lo.z);
    } else {
      parts.hsLight.pos.copy(parts.lightAnchor);
    }
    const lb = parts.hsLight.el.querySelector('span');
    if (lb) lb.textContent = lowCeilOn() ? '원형 직부등 1구' : (state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등'));
  }
  syncCenNote();
  /* 2026-12-30 — 조명 기구만 갈아 끼울 때는 카메라를 건드리지 않습니다.
     예전엔 fitCamera(true) 로 프리셋 거리로 순간이동해서, 옵션을 누를 때마다
     보던 화면이 튀고 이어서 조명 포커스가 확 당겨 '오버 줌인'처럼 보였습니다. */
  shadowDirty = true;
  invalidate(2);
}
/* 유휴 시간에 나머지 조명 모드를 미리 만들고 셰이더까지 컴파일해 둡니다 — 첫 클릭도 0ms 대기 */
let lightWarmTimer = 0;
function scheduleLightWarmup(){
  clearTimeout(lightWarmTimer);
  /* 저층(slim1)은 조명 모드가 하나뿐 — 미리 만들 다른 모드가 없습니다.
     임베드(케어센터 3D)에서는 첫 화면이 뜬 뒤 예열이 곧바로 메인 스레드를 붙잡아
     로딩 완료(ready) 처리를 늦추지 않게 여유 있게 미룹니다 (2026-12-30). */
  if (lowCeilOn()) return;
  const delay = isEmbedView() ? 6000 : 1500;
  lightWarmTimer = setTimeout(() => {
    if (document.hidden) return;
    try { warmLightModes(); } catch (e) {}
  }, delay);
}
function isEmbedView(){ try { return !!window.__BEO_EMBED; } catch (e){ return false; } }
function warmLightModes(){
  if (!booth || !scene || !renderer || !renderer.compile) return;
  if (lowCeilOn()) return;
  const cur = lightModeKey();
  let built = false;
  ['cob4000', 'rail', 'rail_u'].forEach(m => {
    if (m === cur) return;
    if (m === 'rail_u' && !railUAllowed()) return;
    const hit = _lightVariants[m];
    if (hit && hit.group && hit.group.parent === booth) return;
    const v = lightVariant(m);
    if (v && v.group){ v.group.visible = false; built = true; }
  });
  if (!built) return;
  /* 현재 모드로 되돌린 뒤 장면 전체 재질을 미리 컴파일 */
  const curV = _lightVariants[cur];
  if (curV){ parts.lightGroup = curV.group; parts.lightAnchor = curV.anchor; curV.group.visible = true; }
  spotWanted = curV ? curV.spots.slice() : [];
  applySpotPool();
  try { renderer.compile(scene, camera); } catch (e) {}
  /* 2026-12-22 — 예열이 현재 조명 그룹을 다시 켜므로, 시점별 가시성(컷어웨이 천장·등기구 숨김)을
     다시 맞춰 둡니다 */
  try { applyViewState(); } catch (e) {}
  /* 2026-12-26 — 예열이 스포트를 기본값으로 되돌리므로 2구 스위치 연출 상태를 다시 압혀 둡니다 */
  try { applyLampMode(); } catch (e) {}
  window.__cfgLightWarm = true;
}

/* ============================================================================
   [창호·문 옵션 — 바뀐 벽만 다시 세웁니다] 2026-12-19
   창호 종류/위치와 문 위치·경첩은 벽 한 면(창호는 최대 두 면)만 바뀌는데,
   2026-12-18 조명 전환까지도 rebuild() 로 부스 전체(지오메트리 170~200개)를
   dispose → 재생성했습니다. 여기서는 바뀐 벽 그룹만 갈아 끼워 그 비용을 없앱니다.
   · swapLightOnly 와 같은 원칙: 구조 그대로, 셰이더·지오메트리 재사용, 카메라 트윈 없음.
   · 베타에서 룸 어쿠스틱이 켜져 있으면 배치(디퓨저·코너 트랩)가 창호·문 위치에
     의존하므로 이 경우엔 기존 rebuild() 로 넘깁니다.
   ============================================================================ */
function disposeWallGroup(g){
  if (!g) return;
  if (g.parent) g.parent.remove(g);
  g.traverse(o => {
    if (o.geometry && !o.geometry.userData._keep) o.geometry.dispose();
    if (o.material){
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach(m => { if (!(m.userData && m.userData._keep)) m.dispose(); });
    }
  });
}
function currentWindowOpening(){
  const wSpec = pick(WINDOWS, state.window);
  const winWall = winWallOf();
  const D = innerDims().d / 1000;
  const winAvail = Math.max(0.4, (wallDesc(winWall).innerW || D) - 0.36);
  const winW = (wSpec && wSpec.w > 0) ? Math.min(wSpec.w, winAvail) : 0;
  const winOpen = winW > 0 ? { x0: windowX0For(winWall, wallDesc(winWall).innerW || D, winW), y0: 1.08, w: winW, h: wSpec.h } : null;
  return { winWall, winOpen, wSpec };
}
function refreshHotspotsAfterSwap(winWall, winOpen){
  hotspots.forEach(h => h.el.remove());
  hotspots = [];
  parts.hsLight = null;
  booth.updateMatrixWorld(true);
  buildHotspots(parts.walls, state.slatPos || 'back', 'front', ['left', 'right'], winWall, winOpen);
  applyViewState();
  shadowDirty = true;
  fitCamera(false);      // 2026-12-29 — 창호·문 옵션 변경: 순간이동 대신 필요할 때만 짧게 미끄러지게
  invalidate(2);
}
/* 바뀐 벽 한 면을 새로 만들고 booth 안의 같은 이름 그룹과 맞바꿉니다 */
function rebuildWallInPlace(name, winWall, winOpen, withDoor){
  const walls = parts.walls;
  if (!walls || !booth) return false;
  const doorName = 'front';
  const slatNames = [state.slatPos || 'back'].concat(state.slat2 ? [state.slat2] : []);
  const toneOpt = toneFaceOpts();
  /* 2026-12-28 — 포인트 1면 라인타공은 세 트림(스탠다드·투톤·시그니처) 모두 항상 풀 라인타공 */
  const isSlat = slatNames.indexOf(name) >= 0;
  const isDblDoorWall = (name === doorName) && dblFace(doorName);
  const openings = [];
  if (name === doorName) openings.push({ x0: doorX0Of(), y0: 0, w: doorWidthM(), h: H });
  if (winOpen && name === winWall) openings.push(winOpen);
  const wOpts = { noInner: isDblDoorWall, slatWall: isSlat,
    innerHex: pick(ARTBOARD, state.artboard).hex,
    innerRough: pick(ARTBOARD, state.artboard).rough };
  const g = buildWallGroup(name, openings, wOpts);
  if (withDoor) buildDoor(g, openings[0], state.slatPos || 'back');
  let wg = null;
  if (winOpen && name === winWall){
    const wSpec = pick(WINDOWS, state.window);
    wg = addWindow(g, winOpen, { double: !!wSpec.isDouble, tot: wallDesc(name).tTot, zc: (wallDesc(name).zIn + wallDesc(name).zOut) / 2 });
  }
  const old = walls[name];
  if (old && old.parent === booth) disposeWallGroup(old);
  booth.add(g);
  walls[name] = g;
  if (isSlat){
    parts.slatGroups = (parts.slatGroups || []).filter(x => x !== old);
    parts.slatGroups.push(g);
  }
  if (name === doorName){ parts.doorWall = g; parts.doorWallName = doorName; }
  if (winOpen && name === winWall) parts.windowGroup = wg;
  return true;
}
/* 창호(시창) 옵션 — 바뀐 벽(이전 시창 벽 + 새 시창 벽)만 교체 */
function swapWindowOnly(oldWinWall){
  if (!booth || !parts.walls) return false;
  if (typeof acActive === 'function' && acActive()) return false;   /* 베타: 어쿠스틱 배치가 창호에 의존 */
  const cw = currentWindowOpening();
  const newWin = state.window !== 'none' && cw.winOpen ? cw.winWall : '';
  const affected = [];
  if (oldWinWall) affected.push(oldWinWall);
  if (newWin && affected.indexOf(newWin) < 0) affected.push(newWin);
  parts.windowGroup = null;
  affected.forEach(name => { if (!rebuildWallInPlace(name, newWin, newWin ? cw.winOpen : null, false)) return; });
  refreshHotspotsAfterSwap(cw.winWall, cw.winOpen);
  return true;
}
/* 문 위치·경첩 옵션 — 정면(문) 벽 한 면만 교체 (+ 2중 벽 등급의 안쪽 문) */
function swapDoorOnly(){
  if (!booth || !parts.walls || !parts.walls.front) return false;
  if (typeof acActive === 'function' && acActive()) return false;   /* 베타: 코너 트랩이 문 위치에 의존 */
  const doorOpen = { x0: doorX0Of(), y0: 0, w: doorWidthM(), h: H };
  if (!rebuildWallInPlace('front', '', null, true)) return false;
  if (dblFace('front')){
    const fd = wallDesc('front');
    const ig = new THREE.Group();
    ig.rotation.y = fd.rotY;
    ig.position.set(fd.pos[0], fd.pos[1], fd.pos[2]);
    ig.name = 'innerDoorWall';
    const ipv = buildInnerDoor(ig, doorOpen);
    if (parts.innerDoor) disposeWallGroup(parts.innerDoor);
    booth.add(ig);
    parts.innerDoor = ig;
    parts.innerDoorPivot = ipv;
  }
  /* 스위치 판 — rebuild() 와 같은 자리 (2중 벽은 안쪽 문 벽면) */
  const swX = state.door === 'right' ? doorOpen.x0 + doorOpen.w + 0.13 : doorOpen.x0 - 0.13;
  addPlate(parts.innerDoor || parts.walls.front, swX, 1.14, 'switch');
  const cw = currentWindowOpening();
  refreshHotspotsAfterSwap(cw.winWall, cw.winOpen);
  return true;
}



function buildLights(plan){
  spotWanted = [];
  const w = plan.w;
  const group = plan.group;
  booth.add(group);
  booth.updateMatrixWorld(true);
  parts.lightGroup = group;

  /* 저층 — 천장 중앙 원형 직부등 1구만. COB 매립등·빛 웅덩이·스포트는 만들지 않습니다. */
  if (plan.mode === 'slim'){
    if (!parts.led) attachCentralLed();
    const lo = centralLedOffset();
    parts.lightAnchor = new THREE.Vector3(lo.x, H - 0.06, lo.z);
    return group;
  }

  const warm = lightColor();
  const tempK = 4000;

  if (plan.mode === 'rail_u'){
    /* --- 레일등 ㄷ자 : 3줄 트랙 + ㄱ자 코너 2 + 스팟 헤드 + 중앙등(규격에 따라 원형/사각) --- */
    const U = plan.railU;
    const trackMat = new THREE.MeshStandardMaterial({ color: 0x2A2D30, metalness: 0.72, roughness: 0.36, envMapIntensity: 1.0 });
    /* 2027-01-01 — 트랙 상단을 천장 마감면(y=H)에 밀착시킴. 종전에는 H-0.028(상단 H-0.0125)라
       천장과 트랙 사이에 12.5㎜ 틈이 생겨 둥둥 떠 보였다. */
    const yTrack = H - 0.0155;

    U.runs.forEach(r => {
      const alongX = Math.abs(r.z1 - r.z0) < 1e-6;
      const bar = new THREE.Mesh(
        alongX ? new THREE.BoxGeometry(r.len, 0.031, 0.034) : new THREE.BoxGeometry(0.034, 0.031, r.len),
        trackMat
      );
      bar.position.set((r.x0 + r.x1)/2, yTrack, (r.z0 + r.z1)/2);
      bar.castShadow = true; bar.receiveShadow = true;
      group.add(bar);
      const groove = new THREE.Mesh(
        alongX ? new THREE.BoxGeometry(r.len - 0.01, 0.008, 0.014) : new THREE.BoxGeometry(0.014, 0.008, r.len - 0.01),
        stdMat({ color: 0x0E1012, roughness: 0.8 })
      );
      groove.position.set(bar.position.x, H - 0.035, bar.position.z);
      group.add(groove);
      /* 천장 스템 2개 (트랙이 천장에 밀착되면서 바 속에 숨는다) */
      [-1, 1].forEach(s => {
        const px = alongX ? bar.position.x + s*r.len*0.32 : r.x0;
        const pz = alongX ? r.z0 : bar.position.z + s*r.len*0.32;
        const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.03, 12), trackMat);
        stem.position.set(px, H - 0.008, pz);
        group.add(stem);
        const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.006, 20), stdMat({ color: 0xE9E4DA, roughness: 0.5 }));
        cap.position.set(px, H - 0.001, pz);
        group.add(cap);
      });
      /* 스팟 헤드 — 각 변 500mm당 1개 */
      for (let i = 0; i < r.heads; i++){
        const t = r.heads === 1 ? 0.5 : (i + 0.5)/r.heads;
        const px = r.x0 + (r.x1 - r.x0)*t, pz = r.z0 + (r.z1 - r.z0)*t;
        const head = buildRailHead(warm, trackMat);
        head.position.set(px, H - 0.0495, pz);      /* 트랙 밀착(12.5㎜ 위로)에 맞춰 헤드도 같이 올림 */
        head.rotation.x = 0.34 * (-r.az);      // 벽 쪽으로 기울임
        head.rotation.z = 0.34 * (r.ax);
        group.add(head);

        const wp = new THREE.Vector3(px, H - 0.075, pz);
        /* 2026-12-30 — 벽을 정통으로 치면 흰 핫스팟(클리핑)이 생깁니다. 조준을 방 안쪽으로
           돌려 벽은 은은한 번짐만, 바닥·사람·악기는 그대로 밝게 받게 합니다. */
        const tp = new THREE.Vector3(px - r.ax*0.18, 1.0, pz - r.az*0.18);
        wantSpot(wp, tp, warm, TUNE.rail * 0.85, 4.8, 0.95, 1.0, 2);
      }
    });

    /* ㄱ자 코너 커넥터 — 두 레일이 만나는 모서리(옆면 양 끝)에만 */
    const rb = U.runs.find(r => r.k === 'back') || U.runs[1];
    (U.corners || []).forEach(c => {
      const L = 0.06, t = 0.034;
      const sz = (c.z <= -U.D/2 + 0.01) ? 1 : -1;                    // 뒤 코너 → +z, 앞 코너 → -z
      const hR = U.runs.find(r => Math.abs((r.z0 + r.z1)/2 - c.z) < 0.003);
      const sx = hR ? (Math.abs(c.x - hR.x0) < 0.003
                        ? (hR.x1 >= hR.x0 ? 1 : -1)
                        : (hR.x1 >= hR.x0 ? -1 : 1)) : 1;
      const a = new THREE.Mesh(new THREE.BoxGeometry(t, 0.031, L), trackMat);
      a.position.set(c.x, yTrack, c.z + sz*(L/2 - t/2));
      group.add(a);
      const b = new THREE.Mesh(new THREE.BoxGeometry(L, 0.031, t), trackMat);
      b.position.set(c.x + sx*(L/2 - t/2), yTrack, c.z);
      group.add(b);
      const j = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.033, 0.052),
        stdMat({ color: 0x1E2124, roughness: 0.5, metalness: 0.65 }));
      j.position.set(c.x, yTrack, c.z);
      group.add(j);
    });

    parts.lightAnchor = new THREE.Vector3((rb ? (rb.x0 + rb.x1)/2 : 0), H - 0.09, (rb ? rb.z0 : -U.D/2 + U.INSET));
    if (!parts.led) attachCentralLed();
    return group;
  }

  if (plan.mode === 'rail'){
    /* --- 슬림 트랙 + 회전형 원통 헤드 --- */
    const railLen = plan.railLen;
    const zRail = plan.zRail;
    const trackMat = new THREE.MeshStandardMaterial({ color: 0x2A2D30, metalness: 0.72, roughness: 0.36, envMapIntensity: 1.0 });
    /* 2027-01-01 — 트랙 상단을 천장 마감면(y=H)에 밀착시켜 띄어 보임 제거 (레일등 ㄷ자와 같은 기준) */
    const yRail = H - 0.0155;
    const bar = new THREE.Mesh(new THREE.BoxGeometry(railLen, 0.031, 0.034), trackMat);
    bar.position.set(0, yRail, zRail);
    bar.castShadow = true; bar.receiveShadow = true;
    group.add(bar);
    // 트랙 상단 홈
    const groove = new THREE.Mesh(new THREE.BoxGeometry(railLen - 0.01, 0.008, 0.014), stdMat({ color: 0x0E1012, roughness: 0.8 }));
    groove.position.set(0, H - 0.035, zRail);
    group.add(groove);
    // 천장 연결 스템 2개 (트랙이 천장에 밀착되면서 바 속에 숨는다)
    [-1, 1].forEach(s => {
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.03, 12), trackMat);
      stem.position.set(s * railLen * 0.32, H - 0.008, zRail);
      group.add(stem);
      const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.006, 20), stdMat({ color: 0xE9E4DA, roughness: 0.5 }));
      cap.position.set(s * railLen * 0.32, H - 0.001, zRail);
      group.add(cap);
    });

    /* 레일등 헤드: 레일 500mm 당 1개 — 1m 2개 · 1.5m 3개 · 2m 4개
       (도면 스팟 헤드 개수와 같게) */
    const nHead = railHeadCount(Math.round(railLen * 1000));
    for (let i = 0; i < nHead; i++){
      const x = ((i + 0.5) / nHead - 0.5) * (railLen - 0.14);
      const head = new THREE.Group();
      head.position.set(x, H - 0.0495, zRail);
      head.rotation.x = 0.34;   // 헤드를 타공판 벽 쪽으로 기울입니다
      // 어댑터
      const ad = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.045, 0.026), trackMat);
      ad.position.y = 0.028;
      head.add(ad);
      // 몸체
      const body = new THREE.Mesh(
        new THREE.CylinderGeometry(0.036, 0.043, 0.10, 28),
        new THREE.MeshStandardMaterial({ color: 0x24272A, metalness: 0.78, roughness: 0.32, envMapIntensity: 1.1 })
      );
      body.castShadow = true;
      head.add(body);
      // 반사경
      const cone = new THREE.Mesh(
        new THREE.CylinderGeometry(0.020, 0.037, 0.055, 28, 1, true),
        new THREE.MeshStandardMaterial({ color: 0x3A3A36, metalness: 0.95, roughness: 0.18, side: THREE.DoubleSide })
      );
      cone.position.y = -0.024;
      head.add(cone);
      // 렌즈
      const lens = new THREE.Mesh(
        new THREE.CircleGeometry(0.019, 24),
        new THREE.MeshStandardMaterial({ color: 0x0A0A0A, emissive: warm, emissiveIntensity: 2.6, roughness: 0.4 })
      );
      lens.rotation.x = -Math.PI / 2;
      lens.position.y = -0.049;
      head.add(lens);
      const halo = new THREE.Mesh(
        new THREE.PlaneGeometry(0.3, 0.3),
        new THREE.MeshBasicMaterial({ map: glowTexture(), color: lightGlowColor(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.20 })
      );
      halo.rotation.x = -Math.PI / 2;
      halo.position.y = -0.052;
      halo.renderOrder = 3;
      head.add(halo);
      group.add(head);

      const wp = group.localToWorld(new THREE.Vector3(x, H - 0.075, zRail));
      /* 2026-12-30 — 예전 target(z=0.05)은 벽면 바로 앞이라 스포트가 벽을 정통으로 때려
         흰 동그란 핫스팟이 번쩍였습니다. 조준을 방 안쪽으로 돌려(target z = zRail + 0.16)
         벽에는 콘 가장자리의 은은한 번짐만 앉고 바닥·사람은 그대로 밝게 받습니다. */
      const tp = group.localToWorld(new THREE.Vector3(x, 1.0, zRail + 0.16));
      wantSpot(wp, tp, warm, TUNE.rail * 0.85, 5.2, 0.95, 1.0, 2);

      /* 2026-12-30 — 벽면 가짜 빛 패치(0.8×1.8 사각 평면 graze)와 칼날 가장자리 빛 기둥(콘)은
         걷어 냈습니다. 스포트라이트 실제 빛 웅덩이·발광 헤일로(원형 그라디언트)만 남겨
         사각 잔상·하현 콘 없이 부드럽게 빛납니다. */
      /* 레일등은 그림자 없이 (실내에서 아티팩트가 커집니다) */
    }
    parts.lightAnchor = group.localToWorld(new THREE.Vector3(0, H - 0.09, zRail));
    // 중앙등도 함께 (내경 4.0㎡ 미만 원형 · 이상 사각 판넬)
    if (!parts.led) attachCentralLed();
    return group;
  }

  /* --- COB 매립등 + 중앙등(규격에 따라 원형/사각) --- */
  const n = plan.n, spread = plan.spread, zCob = plan.zCob;

  for (let i = 0; i < n; i++){
    const t = n === 1 ? 0 : (i / (n - 1) - 0.5) * spread;
    const fx = buildCobDownlight(warm);
    fx.position.set(t, H, zCob);
    group.add(fx);

    const wp = group.localToWorld(new THREE.Vector3(t, H - 0.08, zCob));
    const tp = group.localToWorld(new THREE.Vector3(t, 1.16, 0.05));
    wantSpot(wp, tp, warm, TUNE.cob, 5.0, 1.02, 1.0, 2);
    /* 매립등 그림자맵은 끕니다 — 천장 바로 아래에서 벽 상단 몰딩의 10㎜ 윗면을 스치며
       아크니(점선 같은 밝은 얼룩)가 후면·측면 상단에 번졌습니다. 실사 사진의 실내는
       매립등 하나로 인한 진한 그림자가 없어, 그림자 없이 간접광 톤으로 둡니다.
       (2026-11-30 — 내부 후면·측면 상단 빛 번짐) */

    /* 2026-12-30 — 벽면 가산 그레이즈 평면(0.72×1.30 사각 패치)도 걷어 냈습니다.
       스포트라이트 풀과 발광 헤일로만으로 빛납니다(사각 잔상 0). */
    // 바닥 웅덩이
    const pool = new THREE.Mesh(
      new THREE.PlaneGeometry(0.85, 0.85),
      new THREE.MeshBasicMaterial({
        map: glowTexture(), color: lightGlowColor(), transparent: true,
        blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.018
      })
    );
    pool.rotation.x = -Math.PI / 2;
    pool.position.set(t, 0.004, zCob + 0.22);
    pool.renderOrder = 2;
    group.add(pool);
  }

  if (!parts.led) attachCentralLed();

  parts.lightAnchor = group.localToWorld(new THREE.Vector3(0, H - 0.06, zCob));
  parts.lightTemp = tempK;
  return group;
}

/* ============================================================================
   [규격 실시간 반영] — 2026-12-16
   부스 사이즈가 2,000에서 4,000으로 커질 때 바로 커지지 않고 딜레이가 생기던 문제
   규격이 바뀔 때마다 악기·캐릭터 리그(labBuild)·카메라 520ms 트윈·그림자까지 전부 다시
   만들던 것을, 규격만 바뀌는 동안(sizeLive)은 벽·바닥·천장·조명·핫스팟만 다시 세우고
   악기 리그는 뒤벽 따라 옮기기만 하도록 나눕니다. 손을 뗀 뒤 140ms 조용해지면 한 번만
   정밀 조립(labBuild·정밀 치수·그림자)을 합니다. (configurator.html 과 같은 방식)
   ============================================================================ */
let sizeLive = false;
let sizeSettleTimer = 0;
let sizeGestureUntil = 0;
let sizeEaseRaf = 0;
function sizeGesture(){ return performance.now() < sizeGestureUntil; }
function markSizeGesture(ms){ sizeGestureUntil = Math.max(sizeGestureUntil, performance.now() + (ms || 260)); }

/* ---- 부스 생성 ---- */
function disposeBooth(){
  if (!booth) return;
  scene.remove(booth);
  booth.traverse(o => {
    if (o.geometry && !o.geometry.userData._keep) o.geometry.dispose();
    if (o.material){
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach(m => {
        if (m.userData && m.userData._keep) return;
        ['map','bumpMap','roughnessMap','emissiveMap'].forEach(k => {
          if (m[k] && m[k].userData && m[k].userData._clone) m[k].dispose();
        });
        m.dispose();
      });
    }
  });
  // 이전 스포트라이트의 target 정리
  (parts.spots || []).forEach(sp => { if (sp.target && sp.target.parent) sp.target.parent.remove(sp.target); });
  parts.spots = [];
  _lightVariants = Object.create(null);      // 기구는 booth 와 함께 사라집니다
  clearTimeout(lightWarmTimer);
}

/* ============================ [4-B] 룸 어쿠스틱 3D ============================
   코너 베이스트랩(삼각 흡음 기둥) · 뒷벽 원목 디퓨저 · 천장 클라우드.
   모두 acLayout() 이 계산한 위치를 그대로 써서, 화면 안내문과 3D가 같은 자리를 말합니다. */
function acTrapMaterial(){
  const ab = pick(ARTBOARD, state.artboard);
  const n = parseInt(String(ab.hex).replace('#',''), 16);
  const lum = ((n >> 16 & 255) * 0.299 + (n >> 8 & 255) * 0.587 + (n & 255) * 0.114) / 255;
  const tone = lum < 0.34 ? 'd' : (lum > 0.72 ? 's' : 'm');
  return sharedMat(`acTrap:${tone}`, () => {
    /* 벽 색과 같은 계열의 웜그레이 펠트 — 어떤 아트보드 색에서도 제품 윤곽이 읽힙니다.
       (블랙·진그레이 벽에서는 한 단계 밝게, 베이지·화이트 벽에서는 한 단계 어둡게) */
    const c = new THREE.Color(lum < 0.34 ? 0xB7B0A2 : 0xC9C2B3);
    const strong = lum > 0.72;
    const set = fabricSet(strong);
    const map = set.map.clone(); map.userData._clone = true; map.needsUpdate = true;
    const bump = set.bump.clone(); bump.userData._clone = true; bump.needsUpdate = true;
    const rgh = set.rough.clone(); rgh.userData._clone = true; rgh.needsUpdate = true;
    [map, bump, rgh].forEach(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; });
    map.repeat.set(1/0.55, 1/0.85); bump.repeat.copy(map.repeat); rgh.repeat.copy(map.repeat);
    return stdMat({
      color: c, map, bumpMap: bump, bumpScale: 0.0030, roughnessMap: rgh,
      roughness: 0.97, metalness: 0, envMapIntensity: 0.26
    });
  });
}
function acWoodMaterial(){
  return sharedMat('acWood', () => {
    const set = woodSet('#AE8153', '#7C5630', 23, 3);
    const map = set.map.clone(); map.userData._clone = true; map.needsUpdate = true;
    const bump = set.bump.clone(); bump.userData._clone = true; bump.needsUpdate = true;
    const rgh = set.rough.clone(); rgh.userData._clone = true; rgh.needsUpdate = true;
    [map, bump, rgh].forEach(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; });
    map.repeat.set(1/0.5, 1/0.45); bump.repeat.copy(map.repeat); rgh.repeat.copy(map.repeat);
    return stdMat({
      color: 0xffffff, map, bumpMap: bump, bumpScale: 0.0016, roughnessMap: rgh,
      roughness: 0.58, metalness: 0.02, envMapIntensity: 0.55
    });
  });
}
function acCloudMaterial(){
  return sharedMat('acCloud', () => {
    const set = fabricSet(false);
    const map = set.map.clone(); map.userData._clone = true; map.needsUpdate = true;
    const bump = set.bump.clone(); bump.userData._clone = true; bump.needsUpdate = true;
    [map, bump].forEach(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; });
    map.repeat.set(1/0.7, 1/0.7); bump.repeat.copy(map.repeat);
    /* 천장 바로 아래에 매달린 판이라 위에서 볼 때 윗면이 새까맣게 죽지 않게 아주 옅은 자체광 */
    return stdMat({ color: 0xB3AA9B, map, bumpMap: bump, bumpScale: 0.0026, roughness: 0.98, envMapIntensity: 0.32,
                    emissive: new THREE.Color(0x2A2620), emissiveIntensity: 0.55 });
  });
}
/* 모서리에 세우는 삼각 기둥 — (0,0) 모서리에서 +x 로 lx, +z 로 lz, 높이 h */
function acPrismGeo(lx, lz, h){
  const shape = new THREE.Shape();
  shape.moveTo(0, 0); shape.lineTo(lx, 0); shape.lineTo(0, -lz); shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false, curveSegments: 1 });
  geo.rotateX(-Math.PI / 2);
  geo.computeVertexNormals();
  return geo;
}
function buildAcousticGroup(){
  if (!acActive()) return null;
  const L = acLayout();
  const g = new THREE.Group();
  g.name = 'acoustic';
  const trapMat = acTrapMaterial();

  /* 코너 베이스트랩 — 위·아래 8mm 목재 캡 + 세로 원단 이음선으로 가구처럼 보이게 */
  const abObj = pick(ARTBOARD, state.artboard);
  const seamMat = sharedMat(`acSeam:${abObj.hex}`, () => {
    const base = new THREE.Color(abObj.hex);
    const seamCol = base.clone().multiplyScalar(0.86);
    return stdMat({ color: seamCol, roughness: 0.99, metalness: 0 });
  });
  L.traps.forEach(t => {
    const geo = acPrismGeo(t.lx, t.lz, t.h);
    const m = new THREE.Mesh(geo, trapMat);
    const dx = t.x < 0 ? 1 : -1, dz = t.z < 0 ? 1 : -1;
    const px = t.x + dx * 0.004, pz = t.z + dz * 0.004;
    m.position.set(px, t.y, pz);
    m.rotation.y = t.rot;
    m.castShadow = true; m.receiveShadow = true;
    /* 어느 모서리 것인지 — 컷어웨이(내부 코너 시점)에서 카메라와 같은 모서리는
       벽이 걷힌 자리에 공중으로 떠 보이므로 그 모서리만 숨길 때 씁니다. */
    m.userData.acCorner = t.corner;
    g.add(m);
    /* 대각면 가운데 세로 이음선 한 줄 — 원단이 이어 붙은 제품으로 읽히게 */
    const lx0 = t.lx, lz0 = t.lz;
    const len0 = Math.hypot(lx0, lz0);
    const nx0 = lz0 / len0, nz0 = lx0 / len0;
    const seam = new THREE.Mesh(new THREE.BoxGeometry(0.008, t.h - 0.028, 0.003), seamMat);
    seam.position.set(lx0 * 0.5 + nx0 * 0.0025, t.y + t.h / 2, lz0 * 0.5 + nz0 * 0.0025);
    seam.rotation.y = Math.atan2(-lz0, -lx0);
    seam.castShadow = false; seam.receiveShadow = true;
    const seamWrap = new THREE.Group();
    seamWrap.position.set(px, 0, pz);
    seamWrap.rotation.y = t.rot;
    seamWrap.userData.acCorner = t.corner;
    seamWrap.add(seam);
    g.add(seamWrap);
  });

  /* 뒷벽 원목 디퓨저 — 세로로 다른 깊이의 목재 배튼 */
  if (L.diff){
    const d = L.diff;
    const wood = acWoodMaterial();
    const plateMat = sharedMat('acPlate', () => stdMat({ color: 0x2A241C, roughness: 0.92 }));
    const railMat = sharedMat('acRail', () => stdMat({ color: 0x6E4C2A, roughness: 0.9, metalness: 0 }));
    const grp = new THREE.Group();
    grp.name = 'acoustic-diffuser';
    const topY = d.cy + d.totalH / 2;
    const DEPTHS = [0.030, 0.058, 0.022, 0.050, 0.038, 0.064, 0.026, 0.054, 0.044, 0.018];
    for (let r = 0; r < d.rows; r++){
      const cy = topY - d.panelH / 2 - r * (d.panelH + d.gap);
      for (let c = 0; c < d.cols; c++){
        const cx = d.cx - d.totalW / 2 + d.panelW / 2 + c * (d.panelW + d.gap);
        const p = new THREE.Group();
        const plate = new THREE.Mesh(new THREE.BoxGeometry(d.panelW + 0.018, d.panelH + 0.018, 0.018), plateMat);
        plate.position.set(0, 0, 0.009);
        plate.castShadow = true; plate.receiveShadow = true;
        p.add(plate);
        const n = Math.max(8, Math.round(d.panelW / 0.032));
        const bw = d.panelW / n;
        const bh = d.panelH - 0.016;
        for (let i = 0; i < n; i++){
          const bd = DEPTHS[i % DEPTHS.length];
          const b = new THREE.Mesh(new THREE.BoxGeometry(Math.max(0.010, bw - 0.005), bh, bd), wood);
          b.position.set(-d.panelW/2 + bw * (i + 0.5), 0, 0.020 + bd / 2);
          b.castShadow = true; b.receiveShadow = true;
          p.add(b);
        }
        /* 상·하 프레임 목재 띠 — 패널 네변이 한 번에 묶여 보이게 */
        [[0, bh/2 + 0.004], [0, -bh/2 - 0.004]].forEach(([fx, fy]) => {
          const rail = new THREE.Mesh(new THREE.BoxGeometry(d.panelW, 0.014, 0.050), railMat);
          rail.position.set(fx, fy, 0.020 + 0.025);
          rail.castShadow = true; rail.receiveShadow = true;
          p.add(rail);
        });
        p.position.set(cx, cy, d.z);
        grp.add(p);
      }
    }
    g.add(grp);
    /* 나중에 악기·가구를 바꿨을 때 높이만 다시 맞출 수 있게 기준값을 남깁니다 */
    grp.userData.acDiff = { totalH: d.totalH, base: d.cy - d.totalH / 2 };
  }

  /* 천장 클라우드 — 천장 중앙에서 살짝 띄운 사각 흡음 패널 */
  if (L.cloud){
    const c = L.cloud;
    const grp = new THREE.Group();
    grp.name = 'acoustic-cloud';
    grp.position.set(c.x || 0, 0, c.z || 0);
    const body = new THREE.Mesh(new THREE.BoxGeometry(c.w, c.t, c.d), acCloudMaterial());
    body.position.y = c.y + c.t / 2;
    /* 클라우드가 천장 등기구의 그림자를 방 전체에 드리우지 않도록 그림자만 끕니다
       (천장 아래 매달린 판이라 직접광을 가리는 각도가 생깁니다). */
    body.castShadow = false; body.receiveShadow = true;
    grp.add(body);
    const frameMat = sharedMat('acFrame', () => stdMat({ color: 0x2B2E31, roughness: 0.55, metalness: 0.25, envMapIntensity: 0.6 }));
    [[c.w, 0.018, 0.018, 0, -(c.d/2 - 0.009)], [c.w, 0.018, 0.018, 0, c.d/2 - 0.009],
     [0.018, 0.018, c.d - 0.018, -(c.w/2 - 0.009), 0], [0.018, 0.018, c.d - 0.018, c.w/2 - 0.009, 0]
    ].forEach(([bw, bh, bd, bx, bz]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), frameMat);
      m.position.set(bx, c.y + c.t / 2, bz);
      m.castShadow = false;
      grp.add(m);
    });
    const metal = metalMat();
    const len = Math.max(0.06, H - (c.y + c.t));
    [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(([sx, sz]) => {
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.005, len, 8), metal);
      rod.position.set(sx * (c.w/2 - 0.09), c.y + c.t + len/2, sz * (c.d/2 - 0.09));
      grp.add(rod);
    });
    g.add(grp);
  }
  return g;
}

function rebuild(opts){
  const ropt = opts || {};
  if (!scene) return;
  noteInteract();    /* 2027-01-02 — 옵션 변경도 유휴 모션을 깨워 4초 타이머를 되감습니다 */
  /* 규격만 바뀐 프레임(드래그 중) — 악기·캐릭터 리그와 카메라 트윈은 건드리지 않습니다 */
  const live = sizeLive;
  disposeBooth();
  /* 이전 치수 가이드는 disposeBooth 가 booth 자식째 걷어 가지만, 캔버스 라벨 텍스처는
     정식 disposeBooth 가 일부러 건드리지 않으므로(공유 클론 보호) 여기서 확실히 폐기합니다. */
  if (dimGuide.group){ disposeDimGuideGroup(dimGuide.group); dimGuide.group = null; }
  hotspots.forEach(h => h.el.remove());
  hotspots = [];
  parts = Object.assign({}, parts);
  delete parts.doorWall; delete parts.ceiling; delete parts.ceilFrame; delete parts.cap;
  delete parts.lightGroup; delete parts.lightAnchor; delete parts.led; delete parts.projectAnchor; delete parts.projectGroup; delete parts.windowGroup;
  delete parts.lampFx; delete parts.lightSpots;
  /* 이번 rebuild 에서 다시 채울 참조들 — 벽을 세우기 전에 비워 둡니다 */
  parts.windowGroup = null;
  parts.slatGroups = [];
  delete parts.acoustic;

  booth = new THREE.Group();
  booth.name = 'booth';
  /* 낮은 층고 — 자식을 세우기 **전에** 배율을 잡아야 localToWorld(라이트 앵커·등 위치)도 함께 줄어듭니다 */
  if (heightPreviewOn()) booth.scale.y = heightPreviewScale();

  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const doorName = 'front';
  const slatName = state.slatPos || 'back';
  const slatNames = [slatName].concat(state.slat2 ? [state.slat2] : []);
  const winWall = winWallOf();
  const perp = ['left','right'];

  const doorX0 = doorX0Of(), doorW = doorWidthM();
  const doorOpen = { x0: doorX0, y0: 0, w: doorW, h: H };
  const wSpec = pick(WINDOWS, state.window);
  /* 2단 투톤 마감(베타 시안) — 켜져 있으면 4면 모두 상·하단 두 장으로 쪼개고
     기본 1면 라인타공 벽은 만들지 않습니다. */
  const toneOpt = toneFaceOpts();
  const toneOnNow = !!toneOpt;
  /* 시창 폭은 그 벽의 안쪽 폭에 맞춰 줄입니다 (후면은 가로, 옆벽은 세로 기준) */
  const winAvail = Math.max(0.4, (wallDesc(winWall).innerW || D) - 0.36);
  const winW = (wSpec && wSpec.w > 0) ? Math.min(wSpec.w, winAvail) : 0;
  /* 시창은 벽 중앙이 아니라 600 모듈 아트보드 이음선(k * 0.6m)에 맞춥니다 */
  const winOpen = winW > 0 ? { x0: windowX0For(winWall, wallDesc(winWall).innerW || D, winW), y0: 1.08, w: winW, h: wSpec.h } : null;

  const walls = {};
  ['front','back','left','right'].forEach(name => {
    const openings = [];
    if (name === doorName) openings.push(doorOpen);
    if (winOpen && name === winWall) openings.push(winOpen);
    /* 2026-12-28 — 포인트 1면 라인타공은 세 트림 모두 항상 풀 라인타공(변형 그룹 vSlat 이 그 역할) */
    const isSlat = slatNames.indexOf(name) >= 0;
    /* 문 면이 2중인 등급(플러스·댁 블)은 안쪽 층을 별도 그룹(buildInnerDoor)이 그리므로
       바깥 벽은 안쪽 마감·몰딩을 생략해 겹치지 않게 합니다. */
    const isDblDoorWall = (name === doorName) && dblFace(doorName);
    const wOpts = { innerHex: pick(ARTBOARD, state.artboard).hex,
      innerRough: pick(ARTBOARD, state.artboard).rough, live,
      noInner: isDblDoorWall, slatWall: isSlat };
    const g = buildWallGroup(name, openings, wOpts);
    booth.add(g);
    walls[name] = g;
    if (isSlat) parts.slatGroups.push(g);
    if (winOpen && openings.some(o => o === winOpen)){
      const wg = addWindow(g, winOpen, { double: !!wSpec.isDouble, tot: wallDesc(name).tTot, zc: (wallDesc(name).zIn + wallDesc(name).zOut)/2, live });
      if (wg) parts.windowGroup = wg;
    }
  });

  const doorWall = walls[doorName];
  buildDoor(doorWall, doorOpen, slatName);
  parts.doorWall = doorWall;

  /* 2중 벽 등급(플러스·댁 블) — 같은 개구부 안쪽 면에 2번째 시스템 방음도어.
     바깥 벽 그룹과 분리해 두어, 내부 컷어웨이로 바깥 벽을 걷어 낸 뒤에도
     안쪽 벽면·안쪽 문이 그 자리에 그대로 남습니다. */
  parts.innerDoor = null;
  parts.innerDoorPivot = null;
  if (dblFace('front')){
    const fd = wallDesc(doorName);
    const ig = new THREE.Group();
    ig.rotation.y = fd.rotY;
    ig.position.set(fd.pos[0], fd.pos[1], fd.pos[2]);
    ig.name = 'innerDoorWall';
    booth.add(ig);
    const ipv = buildInnerDoor(ig, doorOpen);
    parts.innerDoor = ig;
    parts.innerDoorPivot = ipv;
  }

  // 바닥 (강화마루) — 색·결이 같으면 재질을 다시 만들지 않습니다(텍스처 clone·GPU 업로드 반복 제거)
  const floorHex = pick(FLOOR, state.floor).hex;
  const floorGrain = pick(FLOOR, state.floor).grain;
  const fp = boothFootprint();
  const rep = [fp.d/1.15, fp.w/1.15];
  const fpair = floorMatSet(floorHex, floorGrain, rep);
  const floorMat = fpair.mat;
  const edgeMat = fpair.edge;
  const floor = new THREE.Mesh(new THREE.BoxGeometry(fp.w - 0.06, 0.12, fp.d - 0.06), [edgeMat, edgeMat, floorMat, edgeMat, edgeMat, edgeMat]);
  floor.position.set(fp.cx, -0.06, fp.cz);
  floor.receiveShadow = true; floor.castShadow = true;
  booth.add(floor);
  parts.floor = floor;
  /* 마루 둘레 접지 음영 — 벽과 만나는 네 변을 살짝 죽입니다 */
  const floorAo = new THREE.Mesh(
    new THREE.PlaneGeometry(fp.w - 0.07, fp.d - 0.07),
    new THREE.MeshBasicMaterial({ map: floorAoTexture(), transparent: true, depthWrite: false, opacity: 0.9 })
  );
  floorAo.rotation.x = -Math.PI / 2;
  floorAo.position.set(fp.cx, 0.0016, fp.cz);
  floorAo.renderOrder = 1;
  booth.add(floorAo);

  /* 바닥 방진·고출력(더블 전용) — 바닥 둘레에 진동 절연 띠를 둘러 화면에서도 구분됩니다 */
  if (state.floorvib && state.model === 'db'){
    const rub = stdMat({ color: 0x22262A, roughness: 0.96, metalness: 0.04 });
    const th = 0.055, h = 0.05, y = 0.055;
    const w0 = fp.w - 0.10, d0 = fp.d - 0.10;
    [[w0, th, 0, -d0 / 2], [w0, th, 0, d0 / 2]].forEach(([ww, dd, x, z]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(ww, h, dd), rub);
      m.position.set(fp.cx + x, y, fp.cz + z);
      m.receiveShadow = true;
      booth.add(m);
    });
    [[th, d0, -w0 / 2, 0], [th, d0, w0 / 2, 0]].forEach(([ww, dd, x, z]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(ww, h, dd), rub);
      m.position.set(fp.cx + x, y, fp.cz + z);
      m.receiveShadow = true;
      booth.add(m);
    });
  }

  // 스튜디오 접지 — 부스 발자국 모양으로 (원형이면 네 귀퉁이가 떠 보입니다)
  if (parts.groundContact){
    parts.groundContact.scale.set(W * 1.55 + 1.0, D * 1.55 + 1.0, 1);
    parts.groundBounce.scale.setScalar(Math.max(1, Math.max(W, D) * 0.9));
  }
  /* 실사 PBR 시안 — 발자국에 붙는 접촉 그림자 (텍스처 1장·메시 1개, 크기만 갱신) */
  if (window.BEO_PBR) window.BEO_PBR.placeShadows({ THREE, parts, fp, lab, live });

  // 천장
  const ceilGroup = new THREE.Group();
  booth.add(ceilGroup);
  parts.ceiling = ceilGroup;

  const cf = new THREE.Group();
  const cfMat = trimsMat();
  const cfBars = [];
  cfBars.push([W, 0.03, 0.03, 0, -(D/2 - 0.015)]);
  cfBars.push([W, 0.03, 0.03, 0, D/2 - 0.015]);
  cfBars.push([0.03, 0.03, D - 0.06, -(W/2 - 0.015), 0]);
  cfBars.push([0.03, 0.03, D - 0.06, W/2 - 0.015, 0]);
  cfBars.forEach(([bw, bh, bd, bx, bz]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), cfMat);
    m.position.set(bx, H - 0.014, bz);
    cf.add(m);
  });
  booth.add(cf);
  parts.ceilFrame = cf;

  const projHole = projectOn() ? projectWindowRect(W, D, state.project) : null;
  const plan = lightLayout(slatName);
  buildCeilingFace(ceilGroup, W, D, projHole, plan.cobHoles);
  const projGroup = new THREE.Group();
  projGroup.name = 'projectWindow';
  booth.add(projGroup);
  parts.projectGroup = projGroup;
  if (projHole) addProjectWindow(projGroup, projHole);

  parts.cap = null;
  /* 지붕 상판 — 외부에서 보는 면은 내부 천장색이 아니라 백색 알판입니다.
     프로젝트창이 있는 조합은 상판을 빼는 대신, 창 자리를 비운 상판을 덮어
     위에서 봐도 지붕이 열려 보이지 않게 합니다. */
  {
    const capGroup = new THREE.Group();
    capGroup.name = 'roof';
    const capShape = new THREE.Shape();
    capShape.moveTo(fp.x0, -fp.z1); capShape.lineTo(fp.x1, -fp.z1);
    capShape.lineTo(fp.x1, -fp.z0); capShape.lineTo(fp.x0, -fp.z0);
    capShape.closePath();
    if (projHole){
      /* ShapeGeometry 는 local y 가 world -z 로 갑니다 */
      const yy0 = -projHole.z0 - projHole.d, yy1 = -projHole.z0;
      const hole = new THREE.Path();
      hole.moveTo(projHole.x0, yy0); hole.lineTo(projHole.x0, yy1);
      hole.lineTo(projHole.x0 + projHole.w, yy1); hole.lineTo(projHole.x0 + projHole.w, yy0);
      hole.closePath();
      capShape.holes.push(hole);
    }
    const cap = new THREE.Mesh(new THREE.ShapeGeometry(capShape, 8), roofMat());
    cap.rotation.x = -Math.PI / 2;
    cap.position.y = WALL_TOP + 0.004;
    cap.castShadow = true; cap.receiveShadow = false;
    capGroup.add(cap);
    /* 2026-12-26 — 천장 바깥 윗면은 매끈한 단색 일체형 마감.
       지붕 상판에 긋던 천장판 분할 홈(도면 A-102)은 걷어 냅니다. 프로젝트창 개구부는 그대로 뚫려 있습니다. */
    /* 상판 테두리 — 벽 상단과 상판 사이 틈을 가리고 외부 마감을 이어 줍니다 */
    const rimMat = skinMaterial();
    const rimH = 0.022, rimT = 0.012;
    const rimY = WALL_TOP + 0.004 - rimH/2;
    [[fp.w, rimT, (fp.x0 + fp.x1)/2, fp.z1 - rimT/2],
     [fp.w, rimT, (fp.x0 + fp.x1)/2, fp.z0 + rimT/2]].forEach(([w, t, cx, cz]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, rimH, t), rimMat);
      m.position.set(cx, rimY, cz);
      m.castShadow = true; m.receiveShadow = false;
      capGroup.add(m);
    });
    [[fp.x0 + rimT/2, fp.d], [fp.x1 - rimT/2, fp.d]].forEach(([cx, d]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(rimT, rimH, d), rimMat);
      m.position.set(cx, rimY, (fp.z0 + fp.z1)/2);
      m.castShadow = true; m.receiveShadow = false;
      capGroup.add(m);
    });
    booth.add(capGroup);
    parts.cap = capGroup;
  }

  // 조명
  if (parts.fillLight) parts.fillLight.color.set(ledTempPick().light);
  /* 천장 상향광은 조명 색을 86% 흰색으로 빼서 씨 — 무드 색을 그대로 쓰면
     아래를 향한 천장 면만 주황·파랑으로 물들어 벽과 색이 갈라집니다 (2026-11-30) */
  if (parts.ceilWash){
    const wc = new THREE.Color(tempFx().wash).lerp(new THREE.Color(0xFFFFFF), 0.86);
    parts.ceilWash.color.copy(wc);
    parts.ceilWash.intensity = tempFx().washK * centralLightPlan().gain;
  }
  const lv = registerLightVariant(lightModeKey(), buildLights(plan), parts.lightAnchor, plan.cobHoles);
  parts.lightSpots = (lv && lv.spots ? lv.spots.slice() : spotWanted.slice());
  pruneBoothSpots();
  collectLampFx();
  applyLampMode();
  scheduleLightWarmup();

  // 콘센트 · 스위치
  if (walls[slatName]){
    const sw = wallDesc(slatName).innerW;
    addPlate(walls[slatName], Math.min(sw/2 - 0.3, sw * 0.2), 0.34, 'outlet');
  }
  const swX = state.door === 'right' ? doorX0 + doorW + 0.13 : doorX0 - 0.13;
  addPlate(parts.innerDoor || doorWall, swX, 1.14, 'switch');

  // 에어컨 라인 매설 표시
  if (state.ac){
    const aw = perp[0];
    const aw2 = walls[aw];
    const sw = wallDesc(aw).innerW;
    const plate = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.13, 0.011), stdMat({ color: 0xF4F1E9, roughness: 0.5 }));
    plate.position.set(sw * 0.3, 1.88, wallDesc(aw).zIn + 0.0085);
    aw2.add(plate);
    const groove = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.12, 0.004), stdMat({ color: 0xD9D3C6, roughness: 0.9 }));
    groove.position.set(sw * 0.3, 1.985, wallDesc(aw).zIn + 0.0065);
    aw2.add(groove);
  }

  /* 룸 어쿠스틱(B&B) — 용도·패키지를 고르면 부스 안에 실시간 장착 */
  parts.acoustic = acActive() ? buildAcousticGroup() : null;
  if (parts.acoustic) booth.add(parts.acoustic);

  parts.walls = walls;
  booth.updateMatrixWorld(true);
  /* 규격 드래그 중(live)에는 라벨·치수선 DOM/지오메트리를 매 프레임 다시 만들지 않고,
     손을 뗀 settleSize 의 전체 rebuild 에서 한 번만 다시 세웁니다 (2026-12-19). */
  if (!live){
    buildHotspots(walls, slatName, doorName, perp, winWall, winOpen);
    buildDimensions(W, D);
    syncDimGuide();          // 치수 가이드 토글 — 규격·문·경첩이 바뀌면 같이 다시 그립니다 (2026-12-19)
  }
  applyViewState();
  syncCenNote();          // 규격이 바뀌면 중앙등 소제목도 같이 (원형 ↔ 사각 4.0㎡)
  if (heightPreviewOn()) booth.scale.y = heightPreviewScale();
  scene.add(booth);
  /* 규격만 바뀐 프레임은 카메라가 520ms 트윈으로 뒤따라가면 부스가 늦게 커지는 것처럼 보입니다 */
  fitCamera(!!live);
  /* 악기·캐릭터 리그는 규격·악기·캐릭터가 그대로면 다시 세우지 않습니다 (2026-12-16).
     색·조명만 바꾼 클릭에서도 리그를 통째로 다시 만들면 그 시간이 그대로 버려집니다(실측 8ms). */
  if (lab.on){
    if (live && labRefitSize()){ /* 규격만 반영 */ }
    else if (lab.group && lab._builtSig === labBuildSig()){ /* 리그 그대로 */ }
    else labBuild();
  } else if (!live && (lab.group || lab._builtSig !== labBuildSig())){
    labBuild();
  }
  /* 낮은 층고 미리보기에서는 악기·캐릭터가 낮아진 천장 밖으로 나오지 않게 숨깁니다 */
  if (heightPreviewOn() && lab.group) lab.group.visible = false;
  buildRoomBoundary();
  roomRenderCard();
  if (state.view === 'photo') renderPhotoStage();
  /* 색만 바뀐 옵션은 그림자를 다시 그릴 이유가 없습니다 — 그림자맵 한 번은
     장면 전체를 한 번 더 그리는 비용입니다(2026-12-16). */
  if (!ropt.noShadow) shadowDirty = true;   // 구조가 바뀌었으니 그림자맵을 한 번 다시 계산
  invalidate(2);
}

/* ---- 시스템도어 프레임·문짝 치수 정본 (2027-01-01) ----------------------------
   · 문틀(좌우 기둥 45mm · 상부 가로대)은 개구부(o.w×o.h) **안쪽**에 세웁니다.
     종전에는 문틀을 개구부 밖 벽면 위에 얹어, 옆벽에 딱 붙는 구석 문(좌/우 구석)에서는
     구석 쪽 문틀이 옆벽 속에 파묻혀 사라지고 그 자리에 검은 기밀 스트립이 세로 틈으로 드러났습니다.
     문틀을 개구부 안으로 들이면 좌우 문틀 폭·노출이 같아지고 문짝 틈은 4mm로 좁아집니다.
   · 유리는 문짝 정중앙, 손잡이 백플레이트 중심은 자유단 58mm 안쪽 — 유리창 검은 프레임과
     40mm 안팎 떨어져 겹치지 않습니다(종전에는 유리가 손잡이 쪽으로 20mm 치우쳐 손잡이 몸체가
     검은 창틀에 겹쳐 보였습니다).
   · 저층(외고 ≤1,850mm)은 실제 시공(문위틀 생략 · 문 600×1,598 · 벽체 1,600)처럼 트랜섬·인방을
     얹지 않고 문짝이 천장까지 올라갑니다. 표준 높이(>1,850mm)는 기존 문 높이·인방 구조 그대로입니다. */
const DOOR_JAMB = 0.045;
const DOOR_GAP = 0.004;
const DOOR_HANDLE_EDGE = 0.058;   // 자유단 → 손잡이 백플레이트 중심
const DOOR_LEVER_LEN = 0.105;
const DOOR_GLASS_W = 0.26;
const DOOR_GLASS_H = 1.30;
function doorGeom(o){
  const lowC = lowCeilOn();
  const jamb = DOOR_JAMB, gap = DOOR_GAP;
  const headH = lowC ? 0.02 : DOOR_JAMB;      // 상부 가로대 — 저층은 얇게(문위틀 생략)
  const transH = lowC ? 0 : 0.15;             // 트랜섬 — 저층은 없음
  const leafW = o.w - 2*jamb - 2*gap;
  const leafTop = o.h - headH - transH - gap;
  const leafH = leafTop - 0.008;
  return { lowC, jamb, headH, transH, gap, leafW, leafH, leafTop };
}
function doorWhiteMat(){
  return sharedMat('doorWhite', () => stdMat({ color: 0xF8F5EE, roughness: 0.42, metalness: 0.02, envMapIntensity: 0.75 }));
}
/* ---- 문 위 아트보드 마감 — 주변 벽 아트보드와 같은 재질·같은 판면 ----
   2027-01-02 — 문 개구부는 천장까지 뚫려 있어 문짝·트랜섬 위 ~ 천장 사이가 그대로 드러납니다.
   이 자리를 벽과 **같은 아트보드 재질**(state.artboard · 벽과 같은 텍스처 반복 1/0.9 · 1/1.9)로,
   벽 안쪽 면과 같은 평면(zIn + 0.0012)에 세워 문 위 → 벽 → 천장이 한 색으로 이어집니다.
   기하는 벽면과 같은 로컬 좌표(m)의 ShapeGeometry — UV 가 벽면과 같은 좌표계라 펠트 결도 이어집니다.
   (종전 문틀과 같은 백색 마감이던 시기는 문 위만 하얗게 떠 벽과 끊겼습니다)
   저층(문위틀 생략)은 마감판 없이 문짝이 천장까지 올라갑니다. */
function addDoorHeadFinish(g, o, zOuter, doubleSide){
  const DG = doorGeom(o);
  if (DG.lowC) return null;
  const ab = pick(ARTBOARD, state.artboard);
  const yTop = o.h;
  const yBot = DG.leafTop + 0.003;               // 문짝 윗선 위 3mm 기밀 틈
  if (yTop - yBot < 0.004) return null;
  const x0 = o.x0, x1 = o.x0 + o.w;
  const sh = new THREE.Shape();
  sh.moveTo(x0, yBot); sh.lineTo(x1, yBot); sh.lineTo(x1, yTop); sh.lineTo(x0, yTop); sh.closePath();
  const mat = artboardMaterial(ab.hex, ab.rough, doubleSide ? { side: THREE.DoubleSide } : undefined);
  const panel = new THREE.Mesh(new THREE.ShapeGeometry(sh, 2), mat);
  const zf = (zOuter == null) ? (wallDesc('front').zIn + 0.0012) : zOuter;
  panel.position.z = zf;
  panel.receiveShadow = true;
  g.add(panel);
  return panel;
}

/* ---- 안쪽 문 (2번째 시스템 방음도어) ----
   슈퍼싱글 플러스(문 면 2중) · 더블(4면 2중)은 같은 개구부에 문이 2짝입니다.

   ★ blueprint A-101 평면도 그대로 (2026-11-30 도면과 대조해 정정):
     · 두 짝은 **같은 문틀의 같은 경첩 쪽 기둥**에 달립니다. 안쪽 문은 그 기둥을 축으로
       **부스 안쪽으로 90° 밀어 열려** 가까운 옆 내벽에 나란히 붙습니다.
       (도면도 바깥 문과 안쪽 문의 경첩 점을 같은 기둥에 찍고, 안쪽 문짝 선만 안쪽으로 90° 뻗습니다)
     · 그래서 "바깥에서 우경첩이면 안쪽은 좌경첩"은 **문 안쪽에서 볼 때의 표기**입니다.
       물리적으로 반대 기둥에 다는 것이 아니라, 안에서 보면 좌우가 뒤집혀 보이는 것입니다.
       (예전 코드는 물리적으로 반대 기둥에 달아 문짝이 방 한가운데로 떠 있었습니다 — 2026-11-30 정정)
     · 손잡이는 두 짝 모두 경첩 반대쪽(자유단) — 안쪽에서 열 때 잡는 면이 바깥 손잡이와 같은 쪽입니다.
   안쪽 벽면(2중 벽 안쪽 면)에 문틀·문짝·유리·손잡이·경첩을 그대로 세우고, 문 위는 벽과 같은 아트보드로 마감합니다. */
function buildInnerDoor(g, o){
  const ab = pick(ARTBOARD, state.artboard);
  const gasket = stdMat({ color: 0x141618, roughness: 0.9 });
  const white = doorWhiteMat();
  const fd = wallDesc('front');
  const tIn = fd.tIn, zFace = fd.zIn;
  const zGasket = zFace - 0.006;    // 안쪽 벽면 바로 앞
  const DG = doorGeom(o);
  const jamb = DG.jamb, transH = DG.transH;
  const hingeRightOuter = state.hinge === 'right';
  const dir = hingeRightOuter ? 1 : -1;          // 바깥 문과 **같은 기둥** (문 밖에서 볼 때 같은 쪽)
  const pivotX = hingeRightOuter ? (o.x0 + jamb + DG.gap) : (o.x0 + o.w - jamb - DG.gap);
  const zLeaf = zFace - 0.025;      // 문짝 중심 — 내벽 판 두께 안에서 안쪽 면 쪽으로
  const OPEN_IN = Math.PI / 2;      // 안으로 90° (도면과 동일)

  /* 2중 벽 안쪽 층 마감 — 바깥 벽을 컷어웨이로 걷어 낸 뒤에도 안쪽 벽면이 그 자리에 남도록,
     문 면의 안쪽 아트보드 면·판 이음·상·하단 몰딩을 이 그룹이 그립니다.
     (바깥 벽 그룹은 noInner 로 만들어 중복되지 않게 했습니다) */
  const Y0 = -0.12, fw = fd.width;
  /* 2026-12-27 — 02 스타일 전환을 in-place 로: 통 아트보드(off) · 투톤(tone) 두 변형을 미리 만들고
     applyWallTone(ig) 이 보이기·재질 참조만 바꿉니다(벽 변형과 같은 규칙). */
  const vOff = new THREE.Group(); vOff.name = 'innerDoorOff';
  const vTone = new THREE.Group(); vTone.name = 'innerDoorTone';
  {
    const shape = new THREE.Shape();
    shape.moveTo(-fw/2, Y0); shape.lineTo(fw/2, Y0); shape.lineTo(fw/2, WALL_TOP); shape.lineTo(-fw/2, WALL_TOP); shape.closePath();
    const hole = new THREE.Path();
    hole.moveTo(o.x0, o.y0); hole.lineTo(o.x0, o.y0 + o.h); hole.lineTo(o.x0 + o.w, o.y0 + o.h); hole.lineTo(o.x0 + o.w, o.y0);
    hole.closePath();
    shape.holes.push(hole);
    const faceMat = artboardMaterial(ab.hex, ab.rough, { side: THREE.DoubleSide });
    const face = new THREE.Mesh(new THREE.ShapeGeometry(shape, 10), faceMat);
    face.position.z = zFace + 0.0012;
    face.receiveShadow = true;
    vOff.add(face);
    addArtboardSeams(vOff, fd.innerW, [o], { fromLeft: true, z: zFace + 0.0016 });
    addSkirting(vOff, fd.innerW, [o], zFace);
    addCeilReveal(vOff, fd.innerW, zFace);
  }
  {
    /* 02 투톤 — 상·하 반반 50:50 (표준 벽체 1,000/1,000 · 2026-12-30 정본) */
    addToneInnerFace(vTone, fd.innerW, [o], zFace, { mode: 'art', lowHex: toneLowAb().hex, lowRough: toneLowAb().rough, side: THREE.DoubleSide }, true, artSplitWorldY());
    addSkirting(vTone, fd.innerW, [o], zFace);
    addCeilReveal(vTone, fd.innerW, zFace);
  }
  const vToneSlat = new THREE.Group(); vToneSlat.name = 'innerDoorToneSlat';
  {
    /* 03 시그니처 — 상단 아트보드 1,200 + 하단 세로결 800 */
    const ts = toneSlatObj();
    addToneInnerFace(vToneSlat, fd.innerW, [o], zFace, { mode: 'slat', slatHex: ts.hex, slatGrain: ts.grain, side: THREE.DoubleSide }, true, slatSplitWorldY());
    addSkirting(vToneSlat, fd.innerW, [o], zFace);
    addCeilReveal(vToneSlat, fd.innerW, zFace);
  }
  g.add(vOff); g.add(vTone); g.add(vToneSlat);
  g.userData.variants = { off: vOff, slat: null, toneArt: vTone, toneSlat: vToneSlat };
  applyWallTone(g);

  // 문틀 — 개구부 안쪽에 세우는 안쪽 문틀(좌·우 기둥 + 상부 가로대). 문 위는 마감판이 덮습니다
  [[o.x0 + jamb/2, o.h/2, jamb, o.h + 0.02],
   [o.x0 + o.w - jamb/2, o.h/2, jamb, o.h + 0.02],
   [o.x0 + o.w/2, o.h - DG.headH/2, o.w - jamb*2, DG.headH]].forEach(([x, y, w, h]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, tIn), white);
    m.position.set(x, y, 0);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });
  // 기밀 스트립 (안쪽 면) — 문짝 뒤쪽 자유단·경첩단·윗선에 넣어 4mm 틈으로만 검은 가스켓 선이 보입니다
  const sealMat = stdMat({ color: 0x33373B, roughness: 0.86 });
  [[pivotX + dir*0.014, o.h/2, 0.027, o.h], [pivotX + dir*(DG.leafW - 0.014), o.h/2, 0.027, o.h], [o.x0 + o.w/2, DG.leafTop + 0.008, DG.leafW + 0.01, 0.022]].forEach(([x,y,w,h]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.022), sealMat);
    m.position.set(x, y, zLeaf - 0.004);
    g.add(m);
  });
  // 문짝 아래 틈 — 짙은 가스켓으로 막아 바깥 흰 판이 비쳐 보이지 않게 합니다
  {
    const mb = new THREE.Mesh(new THREE.BoxGeometry(DG.leafW + 0.01, 0.024, 0.022), gasket);
    mb.position.set(o.x0 + o.w/2, 0.008, zLeaf - 0.004);
    g.add(mb);
  }
  // 상부 트랜섬 (바깥 문과 같은 자리·같은 사양) — 저층(문위틀 생략)은 없음
  if (transH > 0){
    const trans = new THREE.Mesh(new THREE.BoxGeometry(o.w - 2*jamb - 0.004, transH, 0.05), white);
    trans.position.set(o.x0 + o.w/2, o.h - DG.headH - transH/2, zLeaf);
    trans.castShadow = true; trans.receiveShadow = true;
    g.add(trans);
  }

  // 문짝
  const leafW = DG.leafW, leafH = DG.leafH;
  const pivot = new THREE.Group();
  pivot.position.set(pivotX, 0.008, zLeaf);
  g.add(pivot);

  const glassW = DOOR_GLASS_W, glassH = DOOR_GLASS_H;
  const holeCx = 0;
  const holeCy = -leafH/2 + 0.34 + glassH/2;
  const holes = [{ x0: holeCx - glassW/2, y0: holeCy - glassH/2, w: glassW, h: glassH }];
  const leaf = holePanel(leafW, leafH, 0.046, holes, white);
  leaf.position.set(dir * leafW/2, leafH/2, 0);
  leaf.traverse(o => { if (o.isMesh){ o.castShadow = false; o.receiveShadow = false; } });
  pivot.add(leaf);

  // 유리창틀 · 유리
  const gFrameTop = new THREE.Mesh(new THREE.BoxGeometry(glassW + 0.028, 0.016, 0.052), gasket);
  gFrameTop.position.set(holeCx, holeCy + glassH/2 + 0.005, 0);
  leaf.add(gFrameTop);
  const gFrameBot = gFrameTop.clone();
  gFrameBot.position.set(holeCx, holeCy - glassH/2 - 0.005, 0);
  leaf.add(gFrameBot);
  const gFrameL = new THREE.Mesh(new THREE.BoxGeometry(0.016, glassH + 0.026, 0.052), gasket);
  gFrameL.position.set(holeCx - glassW/2 - 0.005, holeCy, 0);
  leaf.add(gFrameL);
  const gFrameR = gFrameL.clone();
  gFrameR.position.set(holeCx + glassW/2 + 0.005, holeCy, 0);
  leaf.add(gFrameR);
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(glassW - 0.002, glassH - 0.002), glassMaterial());
  glass.position.set(holeCx, holeCy, 0.004);
  glass.renderOrder = 4;
  glass.userData.doorGlass = true;
  leaf.add(glass);
  const glass2 = glass.clone();
  glass2.rotation.y = Math.PI;
  glass2.position.z = -0.004;
  glass2.userData.doorGlass = true;
  leaf.add(glass2);

  // 손잡이 (안쪽에서 잡는 면 = 2중 벽 안쪽 면) — 자유단 58mm 안쪽, 유리창 프레임과 분리
  const handle = new THREE.Group();
  const hx = dir * (leafW - DOOR_HANDLE_EDGE);
  const plate = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.20, 0.007), metalMat());
  plate.position.set(hx, 1.02, 0.028);
  plate.castShadow = true;
  handle.add(plate);
  const lever = new THREE.Mesh(new THREE.BoxGeometry(DOOR_LEVER_LEN, 0.019, 0.021), metalMat());
  lever.position.set(dir * (leafW - DOOR_HANDLE_EDGE - DOOR_LEVER_LEN/2), 1.045, 0.043);
  lever.castShadow = true;
  handle.add(lever);
  const plate2 = plate.clone(); plate2.position.z = -0.028;
  handle.add(plate2);
  const lever2 = lever.clone(); lever2.position.z = -0.043;
  handle.add(lever2);
  pivot.add(handle);

  // 경첩 (문틀 쪽 고정 경첩 + 문짝 경첩) — 안쪽 면 쪽으로 붙어 보이게
  [0.3, 1.0, 1.68].forEach(y => {
    const h = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.105, 0.024), metalMat());
    h.position.set(dir * 0.004, y, 0.024);
    h.castShadow = true;
    pivot.add(h);
  });

  /* 열림 방향 — 경첩은 바깥 문과 같은 기둥이지만 회전은 반대(안쪽). 정확히 90°. */
  pivot.userData.dir = -dir;
  pivot.userData.openAngle = OPEN_IN;
  pivot.rotation.y = state.open ? -dir * OPEN_IN : 0;
  g.userData.innerDoorPivot = pivot;

  // 문 위 아트보드 마감 (2중 벽 안쪽 면 기준 — 안쪽 문 면과 같은 양면 재질)
  addDoorHeadFinish(g, o, zFace + 0.0012, true);
  return pivot;
}

/* ---- 문 (바깥으로 열림 · 바깥 기준 좌/우경첩) ---- */
function buildDoor(g, o, slatName){
  const gasket = stdMat({ color: 0x141618, roughness: 0.9 });
  const white = doorWhiteMat();
  const DG = doorGeom(o);
  const jamb = DG.jamb, transH = DG.transH;
  const hingeRight = state.hinge === 'right';
  const dir = hingeRight ? 1 : -1;
  const pivotX = hingeRight ? (o.x0 + jamb + DG.gap) : (o.x0 + o.w - jamb - DG.gap);
  /* 바깥 문은 **바깥 판** 자리에 섭니다 — 싱글은 그 한 겹, 플러스·더블은 공기층·내벽 바깥의
     외벽 판 안쪽. 벽 그룹 로컬 z 는 안쪽 면이 +tIn/2, 바깥 면이 zOut 입니다. */
  const wd = wallDesc((g.userData && g.userData.wall) || 'front');
  const outerL = wd.layers[wd.layers.length - 1];
  const frameDepth = outerL.t + 0.016;
  const panelZ = wd.zOut + outerL.t/2;
  const doorZ = panelZ - 0.019;      // 문짝 중심 — 2중 벽 등급에서 안쪽 문짝과 겹치지 않게 바깥 면 쪽으로

  // 문틀 — 개구부 안쪽에 세우는 시스템도어 프레임 (좌·우 기둥 + 상부 가로대, 2027-01-01)
  [[o.x0 + jamb/2, (o.h)/2, jamb, o.h + 0.02],
   [o.x0 + o.w - jamb/2, (o.h)/2, jamb, o.h + 0.02],
   [o.x0 + o.w/2, o.h - DG.headH/2, o.w - jamb*2, DG.headH]].forEach(([x, y, w, h]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, frameDepth), white);
    m.position.set(x, y, panelZ);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });
  // 바깥쪽 아키트레이브 (넓은 몰딩 — 외부 마감은 항상 백색)
  const archMat = extTrimMat();
  const arch = 0.062;
  /* 세로 두 짝의 아래끝은 하단 걸레받이 윗면에 받쳐 서게 합니다(2026-12-12 하단 정렬 정정). */
  const archTop = (o.h)/2 + (o.h + arch)/2;               // 기존 상단 = o.h + 0.031
  const archBot = EXT_BASE_Y + EXT_SKIRT_H;               // 걸레받이 윗면 = -0.042
  const archVH = archTop - archBot;
  const archVCY = (archTop + archBot)/2;
  [[o.x0 - arch/2 - 0.004, archVCY, arch, archVH],
   [o.x0 + o.w + arch/2 + 0.004, archVCY, arch, archVH],
   [o.x0 + o.w/2, o.h - 0.004 + arch/2, o.w + arch*2 + 0.008, arch]].forEach(([x, y, w, h]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.022), archMat);
    m.position.set(x, y, wd.zOut - 0.011);
    m.castShadow = true; m.receiveShadow = true;
    g.add(m);
  });

  /* 기밀 스트립 — 2026-12-27: 종전에는 스트립 앞면이 문틈에 1mm 실처럼 떠 문짝 모서리와
     z-파이팅(검은 점·세로 줄)을 만들고, 안쪽 면은 문짝 뒤면과 같은 평면이었습니다.
     스트립을 문짝 뒤쪽으로 20mm 넣고 폭을 넓혀 틈새를 한 줄로 깔끔하게 채웁니다. */
  const sealMat = stdMat({ color: 0x33373B, roughness: 0.86 });
  [[pivotX + dir*0.014, o.h/2, 0.027, o.h], [pivotX + dir*(DG.leafW - 0.014), o.h/2, 0.027, o.h], [o.x0 + o.w/2, DG.leafTop + 0.008, DG.leafW + 0.01, 0.022]].forEach(([x,y,w,h]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.022), sealMat);
    m.position.set(x, y, doorZ + 0.004);
    g.add(m);
  });
  // 문짝 아래 틈 — 짙은 가스켓으로 막아 바깥 흰 판이 비쳐 보이지 않게 합니다
  {
    const mb = new THREE.Mesh(new THREE.BoxGeometry(DG.leafW + 0.01, 0.024, 0.022), gasket);
    mb.position.set(o.x0 + o.w/2, 0.008, doorZ + 0.004);
    g.add(mb);
  }

  // 상부 트랜섬 — 저층(문위틀 생략)은 없음
  if (transH > 0){
    const trans = new THREE.Mesh(new THREE.BoxGeometry(o.w - 2*jamb - 0.004, transH, 0.05), white);
    trans.position.set(o.x0 + o.w/2, o.h - DG.headH - transH/2, doorZ);
    trans.castShadow = true; trans.receiveShadow = true;
    g.add(trans);
    const tGasket = new THREE.Mesh(new THREE.BoxGeometry(o.w - 2*jamb - 0.004, 0.01, 0.03), gasket);
    tGasket.position.set(o.x0 + o.w/2, o.h - DG.headH - transH + 0.002, doorZ);
    g.add(tGasket);
  }

  // 문짝 (front 벽은 rotY=π 이므로 바깥 기준 우측=-X(o.x0), 좌측=+X(o.x0+o.w))
  const leafW = DG.leafW, leafH = DG.leafH;
  const pivot = new THREE.Group();
  pivot.position.set(pivotX, 0.008, doorZ);
  g.add(pivot);

  const glassW = DOOR_GLASS_W, glassH = DOOR_GLASS_H;
  const holeCx = 0;
  const holeCy = -leafH/2 + 0.34 + glassH/2;
  const holes = [{ x0: holeCx - glassW/2, y0: holeCy - glassH/2, w: glassW, h: glassH }];
  const leaf = holePanel(leafW, leafH, 0.046, holes, white);
  leaf.position.set(dir * leafW/2, leafH/2, 0);
  // 얇은 판재는 자기 그림자 아크네(점선)가 생기므로 문짝 자체는 그림자를 던지지 않습니다
  leaf.traverse(o => { if (o.isMesh){ o.castShadow = false; o.receiveShadow = false; } });
  pivot.add(leaf);

  // 유리창틀 & 유리 — 구멍(holeCx, holeCy)과 정확히 같은 leaf 좌표계에 배치
  const gFrameTop = new THREE.Mesh(new THREE.BoxGeometry(glassW + 0.028, 0.016, 0.052), gasket);
  gFrameTop.position.set(holeCx, holeCy + glassH/2 + 0.005, 0);
  leaf.add(gFrameTop);
  const gFrameBot = gFrameTop.clone();
  gFrameBot.position.set(holeCx, holeCy - glassH/2 - 0.005, 0);
  leaf.add(gFrameBot);
  const gFrameL = new THREE.Mesh(new THREE.BoxGeometry(0.016, glassH + 0.026, 0.052), gasket);
  gFrameL.position.set(holeCx - glassW/2 - 0.005, holeCy, 0);
  leaf.add(gFrameL);
  const gFrameR = gFrameL.clone();
  gFrameR.position.set(holeCx + glassW/2 + 0.005, holeCy, 0);
  leaf.add(gFrameR);

  const glass = new THREE.Mesh(new THREE.PlaneGeometry(glassW - 0.002, glassH - 0.002), glassMaterial());
  glass.position.set(holeCx, holeCy, 0.004);
  glass.renderOrder = 4;
  glass.userData.doorGlass = true;
  leaf.add(glass);
  const glass2 = glass.clone();
  glass2.rotation.y = Math.PI;
  glass2.position.z = -0.004;
  glass2.userData.doorGlass = true;
  leaf.add(glass2);

  // 손잡이 — 사진의 긴 백플레이트 레버 · 자유단 58mm 안쪽, 유리창 검은 프레임과 분리
  const handle = new THREE.Group();
  const hx = dir * (leafW - DOOR_HANDLE_EDGE);
  const plate = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.20, 0.007), metalMat());
  plate.position.set(hx, 1.02, 0.028);
  plate.castShadow = true;
  handle.add(plate);
  const lever = new THREE.Mesh(new THREE.BoxGeometry(DOOR_LEVER_LEN, 0.019, 0.021), metalMat());
  lever.position.set(dir * (leafW - DOOR_HANDLE_EDGE - DOOR_LEVER_LEN/2), 1.045, 0.043);
  lever.castShadow = true;
  handle.add(lever);
  const plate2 = plate.clone(); plate2.position.z = -0.028;
  handle.add(plate2);
  const lever2 = lever.clone(); lever2.position.z = -0.043;
  handle.add(lever2);
  pivot.add(handle);

  // 경첩
  [0.3, 1.0, 1.68].forEach(y => {
    const h = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.105, 0.024), metalMat());
    h.position.set(dir * 0.004, y, -0.022);
    h.castShadow = true;
    pivot.add(h);
  });

  pivot.userData.dir = dir;
  pivot.userData.openAngle = DOOR_OPEN;
  pivot.rotation.y = state.open ? dir * DOOR_OPEN : 0;
  g.userData.doorPivot = pivot;
  parts.doorPivot = pivot;

  /* 문 위 마감 — 2중 벽 등급(플러스·댁 블)은 안쪽 문 그룹이 같은 마감을 따로 세우므로
     여기서는 1중 벽(싱글)만 마감합니다. */
  if (!dblFace('front')) addDoorHeadFinish(g, o);
}

/* ============================================================================
   천장판 분할 — blueprint.html A-102(천장 마블폼 45mm 2겹)와 같은 규칙 (2026-12-21)
   3D 천장을 위에서 봤을 때와 아래에서 봤을 때 분할이 같아야 합니다.
   ※ 2026-12-26 최종 기준(정식 PR #317 과 동일):
     · 폭 방향 600mm 모듈 줄(colJoints — 600, 600, … + 자투리)은 크기와 상관없이 항상 유지
     · 길이 방향 이음(구 975/1,950 마블폼 분할선)만 아래 ceilArtboardPlan(원판 2,400 기준,
       내경 2,400 이하 0줄 · 넘으면 정중앙 k등분 대칭)으로 대체
     · 바깥 윗면(지붕 상판)은 매끈한 단색 일체형 — 이음을 긋지 않습니다.
   · 외경(W×D) 기준. 결(판 길이) 방향은 라인타공 면을 따르고(auto), COB 2구가
     판(1,950)을 가르거나 판 끝 여유(41.5㎜)에 걸리면 짧은 변 방향으로 돌린다.
     정사각 천장(W=D)은 라인타공 면 방향으로 고정 — 도면 buildModel 과 같은 판정.
   · 600 폭 열 + 판 사이 15T 합판 띠(결이 2,400 초과면 30) + 마블폼 장 975×2 = 1,950 판.
     판 폭 합 + 띠 두께 합 = 외경, 자투리는 마지막 열에 둔다.
   · 값(widths · panels · sheets · joint · axis · len · span)은 도면 m.ceil 과 1:1.
   ============================================================================ */
const CEIL_SPLIT = { mod: 600, panel: 1950, sheet: 975, joint: 15, joint2: 30 };
function ceilPanelLens(L){
  const out = []; let rest = Math.round(L);
  while (rest > CEIL_SPLIT.panel + 0.5){ out.push(CEIL_SPLIT.panel); rest -= CEIL_SPLIT.panel; }
  out.push(rest); return out;
}
function ceilSheetLens(L){
  const out = []; let rest = Math.round(L);
  while (rest > CEIL_SPLIT.sheet + 0.5){ out.push(CEIL_SPLIT.sheet); rest -= CEIL_SPLIT.sheet; }
  out.push(rest); return out;
}
function ceilSplitPlan(){
  const Wm = Math.round(state.w), Dm = Math.round(state.d);        /* 외경 mm */
  const face = (state.slatPos === 'left' || state.slatPos === 'right') ? state.slatPos : 'back';
  const faceAxis = (face === 'back') ? 'x' : 'y';                  /* 라인타공 면 방향 */
  const ends = face === 'back' ? ['left', 'right'] : ['back', 'front'];
  const fin0 = Math.round(wallStack(ends[0]).tTot * 1000);
  const fin1 = Math.round(wallStack(ends[1]).tTot * 1000);
  const lineOuter = face === 'back' ? Wm : Dm;
  const lineLen = Math.max(300, lineOuter - fin0 - fin1);
  const cobPos = [Math.round(lineLen / 3), Math.round(lineLen * 2 / 3)];
  const holeClear = 55 / 2 + 12 + 2;                              /* 도면 기본 타공 Ø55 + 여유 14 */
  const h1 = fin0 + cobPos[0], h2 = fin0 + cobPos[1];
  const pIdx = v => Math.floor((v + 0.5) / CEIL_SPLIT.panel);
  const pGap = v => { const k = pIdx(v) * CEIL_SPLIT.panel; return Math.min(v - k, k + CEIL_SPLIT.panel - v); };
  const onePanel = pIdx(h1) === pIdx(h2) && pGap(h1) >= holeClear && pGap(h2) >= holeClear;
  const shortAxis = (Math.min(Wm, Dm) === Wm) ? 'x' : 'y';
  const axis = (Wm === Dm) ? faceAxis : (onePanel ? faceAxis : shortAxis);
  const len = axis === 'x' ? Wm : Dm;
  const span = axis === 'x' ? Dm : Wm;
  const twoPly = len > 2400.5;
  const joint = twoPly ? CEIL_SPLIT.joint2 : CEIL_SPLIT.joint;
  const n = Math.floor(span / CEIL_SPLIT.mod), rest = span - n * CEIL_SPLIT.mod;
  const restW = rest - joint * n;
  const widths = [];
  if (n === 0) widths.push(span);
  else if (restW >= 30){ for (let i = 0; i < n; i++) widths.push(CEIL_SPLIT.mod); widths.push(restW); }
  else {
    const merged = CEIL_SPLIT.mod + rest - joint * (n - 1);
    if (merged <= CEIL_SPLIT.mod + 0.5){ for (let i = 0; i < n - 1; i++) widths.push(CEIL_SPLIT.mod); widths.push(merged); }
    else {
      const nn = Math.max(1, Math.ceil((span + joint) / (CEIL_SPLIT.mod + joint) - 1e-9));
      const room = span - joint * (nn - 1);
      let acc = 0;
      for (let i = 0; i < nn; i++){
        const w = (i === nn - 1) ? Math.round(room - acc) : Math.round((room / nn) / 5) * 5;
        widths.push(w); acc += w;
      }
    }
  }
  const panels = ceilPanelLens(len);
  const sheets = ceilSheetLens(len);
  const colJoints = [];         /* 폭 열 사이 합판 띠 — span 좌표(mm, 외곽 0 기준) [a,b] */
  { let p = 0; widths.forEach((w, i) => { p += w; if (i < widths.length - 1){ colJoints.push({ a: p, b: p + joint }); p += joint; } }); }
  const lenLines = [];          /* 길이 방향 이음 — 975 장 이음(가는 홈) · 1,950 판 이음(굵은 홈) */
  { let u = 0; sheets.forEach((s, i) => {
      if (i < sheets.length - 1){ u += s;
        lenLines.push({ at: u, panel: Math.abs(u / CEIL_SPLIT.panel - Math.round(u / CEIL_SPLIT.panel)) < 0.002 }); } }); }
  return { Wm, Dm, axis, len, span, joint, twoPly, widths, panels, sheets, colJoints, lenLines, face };
}
/* 천장 분할 홈 한 줄의 폭·재질 — 도면의 가는 장 이음(975)과 굵은 판 이음(1,950)을 구분 */
const CEIL_SEAM_W = { col: 0.022, panel: 0.027, sheet: 0.011 };
function ceilSeamMat(alongX, kind){
  const key = 'ceilseam:' + (alongX ? 1 : 0) + ':' + kind;
  const op = kind === 'sheet' ? 0.5 : (kind === 'panel' ? 1 : 0.95);
  return sharedMat(key, () => new THREE.MeshBasicMaterial({
    map: seamBandTexture(alongX), transparent: true, depthWrite: false, opacity: op
  }));
}
/* ---- 천장 안쪽 마감면 600 모듈 줄 — 내경 기준 · 가운데 대칭 (2027-01-01) ------------
   · 실내에서 올려다보는 천장 아트보드는 내경 마감면입니다. 줄눈을 외경(도면) 좌표에 두면 벽 두께만큼
     밀려 600 모듈이 안 떨어지고, 줄눈이 레일등 트랙과 사각 중앙등 사이를 어색하게 가로질렀습니다.
   · 내경 한가운데 600 판 한 장을 중심으로 양쪽으로 600 판 + 15㎜ 합판 띠가 600 모듈로 붙습니다.
       첫 줄눈(띠 가운데) ±307.5㎜ → 520×520 중앙등(±260) 바깥으로 47.5㎜ 여유를 두고 정중앙 대칭
       다음 줄눈 ±922.5㎜ → 뒤벽 460㎜ 레일등 트랙(z=-935㎜) 아래에 나란히
   · 남는 자투리는 양 끝에 같은 폭으로 남습니다 (600 판 폭은 그대로).
   · 이음 방향(axis)은 도면 ceilSplitPlan 과 같은 축을 씁니다. */
const CEIL_MOD_MM = 600, CEIL_JOINT_MM = 15;
function ceilInnerColJoints(spanM){
  const half = spanM / 2 + 0.0005;          /* m — 마감면 한가운데에서 가장자리까지 */
  const out = [];
  for (let k = 1; k < 40; k++){
    const c = ((k - 1) * (CEIL_MOD_MM + CEIL_JOINT_MM) + CEIL_MOD_MM / 2 + CEIL_JOINT_MM / 2) / 1000;
    if (c >= half) break;
    out.push(c); out.push(-c);
  }
  return out;
}
/* 분할 홈 구간 — bounds(로컬 m) 안으로 자르고 프로젝트창 개구부에 걸리는 구간은 비운다 */
function ceilingSplitSegments(bounds, projHole){
  const plan = ceilSplitPlan();
  const alongX = plan.axis === 'x';
  const iw = innerDims().w / 1000, idp = innerDims().d / 1000;
  const out = [];
  const push = (kind, along, at, from, to) => {
    const lo = along ? bounds.x0 : bounds.z0;
    const hi = along ? bounds.x1 : bounds.z1;
    const pa = along ? bounds.z0 : bounds.x0, pb = along ? bounds.z1 : bounds.x1;
    if (at < pa - 0.005 || at > pb + 0.005) return;   /* 줄이 마감면 밖으로 나가면 그리지 않음 */
    const a = Math.max(from, lo), b = Math.min(to, hi);
    if (b - a < 0.06) return;
    const holeHit = projHole && (along
      ? (at > projHole.z0 - 0.012 && at < projHole.z0 + projHole.d + 0.012)
      : (at > projHole.x0 - 0.012 && at < projHole.x0 + projHole.w + 0.012));
    if (!holeHit){ out.push({ kind, along, at, from: a, to: b }); return; }
    const h0 = along ? projHole.x0 : projHole.z0;
    const h1 = along ? projHole.x0 + projHole.w : projHole.z0 + projHole.d;
    if (a < h0 - 0.01) out.push({ kind, along, at, from: a, to: Math.min(b, h0) });
    if (b > h1 + 0.01) out.push({ kind, along, at, from: Math.max(a, h1), to: b });
  };
  /* 1) 600 모듈 줄 — 내경 마감면 기준 가운데 대칭 (2027-01-01) */
  ceilInnerColJoints(alongX ? idp : iw).forEach(c => {
    if (alongX) push('col', true, c, -iw, iw);
    else        push('col', false, c, -idp, idp);
  });
  /* 2) 길이 방향 이음 — 2026-12-26부터 구 975 장 · 1,950 판 마블폼 분할선 대신
        안쪽 아트보드 원판 2,400mm 기준: 내경이 2,400 이하 0줄 · 넘으면 정중앙 k등분 대칭.
        (600 모듈 줄은 위 1) 그대로, 이음은 내경 가운데를 축으로 좌우 대칭으로 놓습니다) */
  const innerSeams = ceilArtboardSeams(innerDims().w / 1000, innerDims().d / 1000, projHole);
  innerSeams.forEach(s => push('panel', s.along, s.at, s.from, s.to));
  return out;
}
function addCeilingSplitLines(parent, bounds, projHole, y, up){
  const segs = ceilingSplitSegments(bounds, projHole);
  segs.forEach(s => {
    const len = s.to - s.from;
    const wBand = CEIL_SEAM_W[s.kind];
    const geo = s.along ? new THREE.PlaneGeometry(len, wBand) : new THREE.PlaneGeometry(wBand, len);
    const m = new THREE.Mesh(geo, ceilSeamMat(s.along, s.kind));
    m.rotation.x = up ? -Math.PI / 2 : Math.PI / 2;
    m.position.set(s.along ? (s.from + s.to) / 2 : s.at, y, s.along ? s.at : (s.from + s.to) / 2);
    m.renderOrder = 3;
    parent.add(m);
  });
  return segs.length;
}

/* ============================================================================
   천장 안쪽 아트보드 길이 방향 이음 — 아트보드 원판 2,400mm 기준 (2026-12-26)
   ----------------------------------------------------------------------------
   · 폭 방향 600mm 모듈 줄(colJoints)은 크기와 상관없이 항상 유지 — 여기서 다루지 않습니다.
   · 길이 방향 이음(구 975 장 · 1,950 판 마블폼 분할선)만 내경(안쪽 마감면) 기준으로:
       - 내경 2,400mm 이하 → 0줄 (한 장 통판)
       - 2,400mm 초과 → 같은 길이 k 등분, 정중앙 대칭 (2,560 → 1,280 + 1,280 · 4,000 → 2,000 + 2,000)
   · 이음 위치는 내경 가운데를 축으로 잡습니다(외경 격자 좌표가 아님).
   ============================================================================ */
const CEIL_ART_STOCK = 2.4;      /* 아트보드 원판 최대 길이 2,400mm (m) */
function ceilArtboardParts(L){
  if (!(L > CEIL_ART_STOCK + 0.0005)) return [L];
  const k = Math.ceil(L / CEIL_ART_STOCK - 1e-9);
  const each = L / k;
  return Array.from({ length: k }, () => each);
}
function ceilArtboardPlan(W, D){
  const wParts = ceilArtboardParts(W), dParts = ceilArtboardParts(D);
  const xSeams = [];              /* x = 일정 — z 방향으로 긋는 이음 */
  for (let i = 1, x = -W/2; i < wParts.length; i++){ x += wParts[i-1]; xSeams.push(x); }
  const zSeams = [];              /* z = 일정 — x 방향으로 긋는 이음 */
  for (let i = 1, z = -D/2; i < dParts.length; i++){ z += dParts[i-1]; zSeams.push(z); }
  return { W, D, wParts, dParts, xSeams, zSeams };
}
function ceilArtboardSeams(W, D, projHole){
  const plan = ceilArtboardPlan(W, D);
  const out = [];
  const lo = 0.01;                          /* 마감면 가장자리에서 1cm 안쪽까지 */
  const cut = (along, at, a0, a1) => {
    /* along = true → x 방향으로 긋는 이음(z = at) · false → z 방향 이음(x = at) */
    const hit = projHole && (along
      ? (at > projHole.z0 - 0.012 && at < projHole.z0 + projHole.d + 0.012)
      : (at > projHole.x0 - 0.012 && at < projHole.x0 + projHole.w + 0.012));
    if (!hit){ out.push({ along, at, from: a0, to: a1 }); return; }
    const h0 = along ? projHole.x0 : projHole.z0;
    const h1 = along ? projHole.x0 + projHole.w : projHole.z0 + projHole.d;
    if (a0 < h0 - 0.01) out.push({ along, at, from: a0, to: Math.min(a1, h0) });
    if (a1 > h1 + 0.01) out.push({ along, at, from: Math.max(a0, h1), to: a1 });
  };
  plan.zSeams.forEach(z => cut(true, z, -W/2 + lo, W/2 - lo));
  plan.xSeams.forEach(x => cut(false, x, -D/2 + lo, D/2 - lo));
  return out;
}
function addCeilArtboardSeams(parent, W, D, projHole, y, up){
  const segs = ceilArtboardSeams(W, D, projHole);
  segs.forEach(s => {
    const len = s.to - s.from;
    const wBand = CEIL_SEAM_W.panel;
    const geo = s.along ? new THREE.PlaneGeometry(len, wBand) : new THREE.PlaneGeometry(wBand, len);
    const m = new THREE.Mesh(geo, ceilSeamMat(s.along, 'panel'));
    m.rotation.x = up ? -Math.PI / 2 : Math.PI / 2;
    m.position.set(s.along ? (s.from + s.to) / 2 : s.at, y, s.along ? s.at : (s.from + s.to) / 2);
    m.renderOrder = 3;
    parent.add(m);
  });
  return segs.length;
}

/* ---- 천장 (COB 매립홀 · 프로젝트창 개구부를 실제로 뚫습니다) ---- */
/* 천장 안쪽 판 지오메트리 — 매립등 구멍(COB)과 프로젝트창 개구부만 다릅니다.
   조명 옵션 전환(swapLightOnly)에서 이 지오메트리만 갈아 끼웁니다. */
function ceilingFaceGeometry(W, D, projHole, cobHoles){
  const shape = new THREE.Shape();
  shape.moveTo(-W/2, -D/2);
  shape.lineTo( W/2, -D/2);
  shape.lineTo( W/2,  D/2);
  shape.lineTo(-W/2,  D/2);
  shape.closePath();
  if (projHole){
    const p = new THREE.Path();
    p.moveTo(projHole.x0, projHole.z0);
    p.lineTo(projHole.x0, projHole.z0 + projHole.d);
    p.lineTo(projHole.x0 + projHole.w, projHole.z0 + projHole.d);
    p.lineTo(projHole.x0 + projHole.w, projHole.z0);
    p.closePath();
    shape.holes.push(p);
  }
  (cobHoles || []).forEach(c => {
    const p = new THREE.Path();
    p.absarc(c.x, c.z, COB_HOLE_R, 0, Math.PI * 2, true);
    shape.holes.push(p);
  });
  return new THREE.ShapeGeometry(shape, 20);
}

function buildCeilingFace(parent, W, D, projHole, cobHoles){
  const geo = ceilingFaceGeometry(W, D, projHole, cobHoles);
  const face = new THREE.Mesh(geo, ceilMaterial());
  face.rotation.x = Math.PI / 2;   // shape의 y → world z, 법선은 아래
  face.position.y = H;
  face.receiveShadow = true;
  face.castShadow = true;          // 실내로 외부광이 새지 않게
  parent.add(face);
  parts.ceilFace = face;           // 조명 전환 때 이 판의 구멍만 다시 뚫습니다

  // 천장 구조층(상부) — 위에서 볼 때만 보입니다 (프로젝트창 자리는 뚫어 둡니다 — 위 시점에서 창이 보이게)
  const topShape = new THREE.Shape();
  topShape.moveTo(-W/2, -D/2);
  topShape.lineTo( W/2, -D/2);
  topShape.lineTo( W/2,  D/2);
  topShape.lineTo(-W/2,  D/2);
  topShape.closePath();
  if (projHole){
    /* rotation.x = -π/2 이라 shape 의 y 가 world -z 로 갑니다 (지붕 상판과 같은 규칙) */
    const hy0 = -projHole.z0 - projHole.d, hy1 = -projHole.z0;
    const hp = new THREE.Path();
    hp.moveTo(projHole.x0, hy0); hp.lineTo(projHole.x0, hy1);
    hp.lineTo(projHole.x0 + projHole.w, hy1); hp.lineTo(projHole.x0 + projHole.w, hy0);
    hp.closePath();
    topShape.holes.push(hp);
  }
  const topGeo = new THREE.ShapeGeometry(topShape, 8);
  const topFace = new THREE.Mesh(topGeo, ceilMaterial());
  topFace.rotation.x = -Math.PI / 2;
  topFace.position.y = H + SKIN;
  topFace.receiveShadow = true;
  topFace.castShadow = true;
  parent.add(topFace);

  // 천장 슬래브 테두리
  const band = new THREE.Mesh(new THREE.BoxGeometry(W, SKIN, 0.012), skinMaterial());
  [-1, 1].forEach(sd => {
    const b = band.clone();
    b.position.set(0, H + SKIN/2, sd * (D/2 - 0.006));
    parent.add(b);
    const b2 = new THREE.Mesh(new THREE.BoxGeometry(0.012, SKIN, D), skinMaterial());
    b2.position.set(sd * (W/2 - 0.006), H + SKIN/2, 0);
    parent.add(b2);
  });
  band.geometry.dispose();

  /* 천장 안쪽 분할 홈 — 실내 천장면(y=H, 아래를 봄)에만 긋는다 (2026-12-26 · 정식 PR #317 과 동일)
     · 600 폭 열 사이 합판 띠(600 모듈 줄)는 크기와 상관없이 항상 유지
     · 길이 방향 이음은 안쪽 아트보드 원판 2,400mm 기준 — 내경 2,400 이하 0줄 · 넘으면 정중앙 대칭
     · 위에서 내려다보는 윗면(y=H+SKIN)은 매끈한 단색 일체형 — 이음을 긋지 않는다
     · 프로젝트창 개구부 자리는 홈을 끊는다 */
  const csBounds = { x0: -W/2 + 0.01, x1: W/2 - 0.01, z0: -D/2 + 0.01, z1: D/2 - 0.01 };
  addCeilingSplitLines(parent, csBounds, projHole, H - 0.0008, false);
}

/* ---- 프로젝트창(천장 개폐창) 자리 — 실사 기준 재배치 (2026-12-21) ----------
   실사 사진(project-window-*.jpg): 천장 시스템 에어컨 바로 아래로 창이 오게, 창은 벽 구석이
   아니라 **천장 중앙선(x=0) · 문 쪽(+z) 벽에서 띄운 자리**에 반듯하게 앉습니다.
   · 앞(문 쪽) 벽 안쪽 면에서 PROJ_GAP(30cm) 이상 띄운다 — 벽에 붙은 개구부처럼 보이지 않게
   · 가운데 LED(원형 반지름 185 · 사각 반지름 320)와 겹치면 LED 를 뒤(-z)로 비켜 세운다
   · 규격이 좁으면 벽 이격을 조금 줄이고, 그래도 모자라면 창을 조금씩 줄인다
   ------------------------------------------------------------------------------------ */
const PROJ_SIZE = 0.6;       /* 표준 프로젝트창 한 변(m) — 도면 600×600 */
const PROJ_GAP = 0.30;       /* 문 쪽 벽 안쪽 면 ~ 창 앞선 기본 이격(m) */
const PROJ_GAP_MIN = 0.22;   /* 좁은 규격에서 줄일 수 있는 최소 이격(m) */
const PROJ_CLEAR = 0.06;     /* 가운데 LED 외곽 ~ 창 테두리 최소 간격(m) */
function projectWindowRect(W, D, v){
  const lp = centralLightPlan();
  const ledR = lp.type === 'round' ? 0.185 : Math.max(lp.w, lp.d) / 2;
  let gap = PROJ_GAP;
  /* 프로젝트창 규격 — 1,200×600(in) · 600×600(in600). 천장 폭이 좁으면 줄여서 앉힌다 */
  const isSmall = v === 'in600';
  let w = Math.round(Math.min(isSmall ? PROJ_SIZE : 1.2, W - 0.16) * 100) / 100;
  let d = Math.round(Math.min(PROJ_SIZE, D - 0.30) * 100) / 100;
  if (d < 0.42) d = Math.max(0.30, Math.round((D - 0.30) * 100) / 100);
  let ledZ = 0;
  for (let k = 0; k < 40; k++){
    const z1 = D/2 - gap, z0 = z1 - d;
    const maxLedZ = z0 - PROJ_CLEAR - ledR;          /* LED 중심이 이보다 앞이면 창과 겹침 */
    const minLedZ = -D/2 + ledR + 0.05;              /* 뒤 벽 안쪽 면 여유 */
    ledZ = Math.max(minLedZ, Math.min(0, maxLedZ));
    if (ledZ <= maxLedZ + 1e-6 && z0 >= -D/2 + 0.05) break;
    if (gap > PROJ_GAP_MIN + 1e-6){ gap = Math.max(PROJ_GAP_MIN, Math.round((gap - 0.04) * 100) / 100); continue; }
    if (d > 0.42){ d = Math.round((d - 0.02) * 100) / 100; continue; }
    if (w > 0.42){ w = Math.round((w - 0.04) * 100) / 100; continue; }
    break;
  }
  const z1 = D/2 - gap;
  const z0 = Math.round((z1 - d) * 1000) / 1000;
  return { x0: Math.round((-w / 2) * 1000) / 1000, z0, w: w, d: d,
           cx: 0, cz: Math.round((z0 + d / 2) * 1000) / 1000,
           gap: Math.round(gap * 100) / 100, ledZ: Math.round(ledZ * 1000) / 1000 };
}
/* 가운데 LED 자리 — 프로젝트창이 켜지면 창과 안 겹치게 뒤로 비켜 섭니다 */
function centralLedOffset(){
  if (!projectOn()) return { x: 0, z: 0 };
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const h = projectWindowRect(W, D, state.project);
  return { x: 0, z: h.ledZ || 0 };
}

/* 프로젝트창 유리 — 실사처럼 환한 바깥 빛이 비치는 틴트 유리 (조명에 하얗게 날아가지 않게 무광 처리) */
function projGlassTex(){
  const c = cv2d(128, 128), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 100, 128);
  gr.addColorStop(0, '#D4E4EA'); gr.addColorStop(0.45, '#A5BFCB'); gr.addColorStop(0.56, '#8BA9B7'); gr.addColorStop(1, '#B6CED8');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  g.strokeStyle = 'rgba(255,255,255,0.34)'; g.lineWidth = 7;
  g.beginPath(); g.moveTo(16, 120); g.lineTo(92, 16); g.stroke();
  g.strokeStyle = 'rgba(255,255,255,0.18)'; g.lineWidth = 4;
  g.beginPath(); g.moveTo(44, 126); g.lineTo(118, 22); g.stroke();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.userData._keep = true;
  return t;
}
/* 프로젝트창 재질 — 흰색 시스템 창틀 · 창짝 · 고무 씰 · 밝은 유리 (모두 공유 캐시) */
function projWinMat(key, opts){ return sharedMat('projwin:' + key, () => new THREE.MeshStandardMaterial(opts)); }
function addProjectWindow(parent, h){
  const g = new THREE.Group();
  g.name = 'projectWindow';
  const hw = h.w, hd = h.d;
  const cx = h.x0 + hw / 2, cz = h.z0 + hd / 2;
  const fw = 0.05;                                   /* 흰색 창틀 테두리 폭 50㎜ */
  const frameMat = projWinMat('frame', { color: 0xFBFAF6, roughness: 0.44, metalness: 0.02, envMapIntensity: 0.8 });
  const sashMat  = projWinMat('sash',  { color: 0xEAE7DF, roughness: 0.40, metalness: 0.03, envMapIntensity: 0.9 });
  const sealMat  = projWinMat('seal',  { color: 0x1C1F22, roughness: 0.92, metalness: 0 });
  const glassMat = sharedMat('projwin:glass', () => new THREE.MeshBasicMaterial({
    map: projGlassTex(), toneMapped: false, side: THREE.DoubleSide
  }));

  /* 1) 바깥 흰색 창틀 — 천장 개구부(hw×hd) 둘레 안쪽을 채우는 4짝 (천장 안쪽 면보다 8㎜ 내려온 앞턱) */
  const fDepth = SKIN + 0.012, fy = H - 0.008 + fDepth / 2;
  [[hw, fw, cx, h.z0 + fw / 2], [hw, fw, cx, h.z0 + hd - fw / 2]].forEach(([bw, bd, bx, bz]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, fDepth, bd), frameMat);
    m.position.set(bx, fy, bz); m.receiveShadow = true; g.add(m);
  });
  [[fw, h.x0 + fw / 2], [fw, h.x0 + hw - fw / 2]].forEach(([bw, bx]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, fDepth, Math.max(0.02, hd - fw * 2)), frameMat);
    m.position.set(bx, fy, cz); m.receiveShadow = true; g.add(m);
  });
  /* 2) 창틀 안쪽 검은 고무 씰 한 줄 — 창짝이 닿는 자리 (실사 창호의 얇은 검은 홈) */
  const inW = hw - fw * 2, inD = hd - fw * 2;
  const sealB = 0.006, sealY = H + 0.004;
  [[inW - 0.004, sealB, cx, h.z0 + fw + 0.002], [inW - 0.004, sealB, cx, h.z0 + hd - fw - 0.002]].forEach(([bw, bd, bx, bz]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, 0.008, bd), sealMat);
    m.position.set(bx, sealY, bz); g.add(m);
  });
  [[sealB, h.x0 + fw + 0.002], [sealB, h.x0 + hw - fw - 0.002]].forEach(([bw, bx]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, 0.008, Math.max(0.02, inD - 0.004)), sealMat);
    m.position.set(bx, sealY, cz); g.add(m);
  });
  /* 3) 안쪽 창짝(사시) — 흰 테두리 42㎜ + 유리, 천장 안쪽 면에서 살짝 들어가 앉는다 */
  const soW = inW - 0.004, soD = inD - 0.004, sw = 0.042, sd = 0.028, sy = H + 0.026;
  [[soW, sw, cx, cz - soD / 2 + sw / 2], [soW, sw, cx, cz + soD / 2 - sw / 2]].forEach(([bw, bd, bx, bz]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, sd, bd), sashMat);
    m.position.set(bx, sy, bz); m.receiveShadow = true; g.add(m);
  });
  [[sw, cx - soW / 2 + sw / 2], [sw, cx + soW / 2 - sw / 2]].forEach(([bw, bx]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, sd, Math.max(0.02, soD - sw * 2)), sashMat);
    m.position.set(bx, sy, cz); m.receiveShadow = true; g.add(m);
  });
  /* 4) 유리 — 실사처럼 환한 바깥 빛이 비치는 창 (천장 안쪽에서 올려다봐도, 위에서 내려다봐도 보임) */
  const glW = soW - sw * 2, glD = soD - sw * 2;
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(Math.max(0.05, glW), Math.max(0.05, glD)), glassMat);
  glass.rotation.x = Math.PI / 2;
  glass.position.set(cx, sy - 0.002, cz);
  glass.renderOrder = 1;
  g.add(glass);
  /* 5) 손잡이 — 문 쪽(앞) 창짝 가운데에 흰색 레버 (실사: ㄱ자 손잡이) */
  const hz = cz + soD / 2 - sw / 2, hy = sy - sd / 2 - 0.010;
  const handleMat = projWinMat('handle', { color: 0xDAD7CE, roughness: 0.38, metalness: 0.05, envMapIntensity: 0.9 });
  const hBase = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.018, 0.034), handleMat);
  hBase.position.set(cx, hy + 0.006, hz); g.add(hBase);
  const hLever = new THREE.Mesh(new THREE.BoxGeometry(0.015, 0.014, 0.10), handleMat);
  hLever.position.set(cx + 0.018, hy - 0.006, hz - 0.05); g.add(hLever);
  /* 6) 경첩 2개 — 뒤쪽(가운데 LED 쪽) 창짝·창틀 사이 (창을 아래로 열 때 도는 축) */
  const hingeMat = projWinMat('hinge', { color: 0x565C63, roughness: 0.42, metalness: 0.75, envMapIntensity: 1.0 });
  [-1, 1].forEach(sd2 => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.014, 0.024), hingeMat);
    m.position.set(cx + sd2 * soW * 0.3, sy + 0.006, h.z0 + fw + 0.012);
    g.add(m);
  });
  parent.add(g);
  parts.projectAnchor = new THREE.Vector3(cx, hpY(H + 0.03), cz);
  return g;
}

/* ---- 치수선 ---- */
let dimGroup = null;
function spriteLabel(text){
  const c = cv2d(384, 96);
  const g = c.getContext('2d');
  g.clearRect(0, 0, 384, 96);
  g.font = '600 46px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = 'rgba(246,243,236,0.92)';
  g.fillText(text, 192, 50);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: false });
  const s = new THREE.Sprite(m);
  s.scale.set(0.78, 0.195, 1);
  s.renderOrder = 5;
  return s;
}
function buildDimensions(W, D){
  const g = new THREE.Group();
  const mat = new THREE.LineBasicMaterial({ color: 0xE9E4D8, transparent: true, opacity: 0.55 });
  const y = 0.012;
  const off = 0.34;
  const fp = boothFootprint();
  const zf = fp.z1 + off;
  const xl = fp.x0 - off;
  const p = (x, z) => new THREE.Vector3(x, y, z);
  const seg = (a, b) => {
    const geo = new THREE.BufferGeometry().setFromPoints([a, b]);
    g.add(new THREE.Line(geo, mat));
  };
  seg(p(fp.x0, zf), p(fp.x1, zf));
  seg(p(fp.x0, zf - 0.07), p(fp.x0, zf + 0.03));
  seg(p(fp.x1, zf - 0.07), p(fp.x1, zf + 0.03));
  const l1 = spriteLabel(fmt(state.w) + ' mm');
  l1.position.set((fp.x0 + fp.x1)/2, y + 0.02, zf + 0.15);
  g.add(l1);
  seg(p(xl, fp.z0), p(xl, fp.z1));
  seg(p(xl - 0.07, fp.z0), p(xl + 0.03, fp.z0));
  seg(p(xl - 0.07, fp.z1), p(xl + 0.03, fp.z1));
  const l2 = spriteLabel(fmt(state.d) + ' mm');
  l2.position.set(xl - 0.17, y + 0.02, (fp.z0 + fp.z1)/2);
  g.add(l2);
  booth.add(g);
  dimGroup = g;
}

/* ---- 3D 치수 가이드 (2026-12-19 정식·베타 공통 — 13회차 구현을 정식에 반영) ----
   스테이지 도구의 `치수` 토글(기본 OFF) — 켜면 부스 바깥에 외경 가로·깊이·높이 치수선
   (눈금·화살촉·라벨)과 정면 문 열림 스윙(경첩 축 · 반경 820mm · 실제 열림 각도)을 그려
   출입 동선을 한눈에 보여 줍니다.
   · 규격·문 위치·경첩이 바뀌면 rebuild() 마다 다시 그려 즉시 따라갑니다.
   · booth 의 자식으로 붙여 disposeBooth() 에서 같이 정리되고, 토글로 끄면 그 자리에서 폐기합니다.
   · 내부 시점에서는 벽에 가려 의미가 없어 그리지 않고, '위' 시점의 기존 치수선과
     겹치지 않게 기존 dimGroup 을 숨깁니다.
   · 높이 라벨은 **등급별 실제 부스 외고(적층 기준)** — 슈퍼싱글·플러스 2,195mm ·
     더블 2,207.5mm · 더블+바닥 방진·고출력(10T 고무칩) 2,217.5mm. (boothOuterHeightMm())
     2026-12-26 확정 `안 A` — 정식 configurator.js PR #313 과 같은 값.
   · 2,280mm 는 **알판 높이(높이 마감) 기준**입니다 — 가정집 층고는 보통 2,300mm 이며
     2,280mm 는 가정집 층고 기본값이 아닙니다. 단가 기준 높이 PRICE_H(2,280)·도면 층고
     기본값(blueprint.html 2,280)은 판매가·도면 산출용 상수이고 부스 외고가 아닙니다.
     (가격·도면 계산 상수는 이 정정에서 그대로 둡니다 — 화면 라벨만 실제 외고로 표기)
   · 3D 셸 높이: 내부 높이 H = 2.0m(내경), 천장 구조층 SKIN = 0.12m, 외피 하단
     EXT_BASE_Y = −0.12m → 화면용 셸은 2.12 − (−0.12) = 2.24m 근사치입니다.
     치수선은 셸의 외피 하단(EXT_BASE_Y)에서 지붕 상단(WALL_TOP)까지 그리고, 라벨은 등급별
     실제 외고로 표기합니다. 계획서에 적혔던 2,180mm 는 어느 코드에도 없는 오기입니다
     (내경 2,000 + 천장 180 이 아님). */
const dimGuide = { on: false, group: null };
/* 등급별 실제 부스 외고(mm, 적층 기준) — 슈퍼싱글·플러스 2,195 · 더블 2,207.5.
   더블+바닥 방진·고출력은 10T 고무칩을 더해 2,217.5mm. 단가 기준 높이 PRICE_H(2,280mm =
   알판 높이 기준)와는 다른 값이며, 판매가에는 높이를 넣지 않습니다. */
const OUTER_H_MM = { ss: 2195, ssp: 2195, db: 2207.5 };
const FLOORVIB_H_ADD_MM = 10;    /* 더블 바닥 방진·고출력 — 10T 고무칩 */
function boothOuterHeightMm(model = state.model, floorvib = state.floorvib){
  if (heightPreviewOn()) return CUSTOM_H_MM;
  return standardOuterHeightMm(model, floorvib);
}
function disposeDimGuideGroup(g){
  g.traverse(o => {
    if (o.geometry) o.geometry.dispose();
    if (o.material){
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach(m => {
        if (m.map && m.map.userData && m.map.userData._clone) m.map.dispose();
        m.dispose();
      });
    }
  });
}
function dimGuideMat(color, op){ return new THREE.LineBasicMaterial({ color, transparent: true, opacity: op }); }
/* 치수 가이드 전용 라벨 — 어두운 알약 배경(흰 벽·바닥 위에서도 읽히게) + 깊이 판정 켜기.
   기존 spriteLabel(위 시점 치수선)은 그대로 둡니다. */
function guideLabel(text, scale = 1){
  const c = cv2d(384, 96);
  const g = c.getContext('2d');
  g.clearRect(0, 0, 384, 96);
  /* 2026-12-22 — 긴 라벨("문 여닫이 90° · 830mm" 등)이 캔버스 밖으로 잘리지 않게 글자 폭에 맞춰 줄입니다 */
  let fs = 44;
  const FN = () => `600 ${fs}px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif`;
  g.font = FN();
  let tw = g.measureText(text).width;
  while (tw > 336 && fs > 24){ fs -= 2; g.font = FN(); tw = g.measureText(text).width; }
  g.textAlign = 'center'; g.textBaseline = 'middle';
  const w = Math.min(372, Math.ceil(tw) + 40), r = 22, h = 66, x = 192 - w / 2, yy = 15;
  g.fillStyle = 'rgba(24,22,20,0.66)';
  g.beginPath();
  g.moveTo(x + r, yy); g.arcTo(x + w, yy, x + w, yy + h, r); g.arcTo(x + w, yy + h, x, yy + h, r);
  g.arcTo(x, yy + h, x, yy, r); g.arcTo(x, yy, x + w, yy, r); g.closePath();
  g.fill();
  g.fillStyle = 'rgba(248,245,238,0.97)';
  g.fillText(text, 192, 50);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  /* _clone 표기 — disposeDimGuideGroup(그리고 베타의 disposeBooth) 이 캔버스 라벨 텍스처까지 치웁니다 */
  t.userData._clone = true;
  const m = new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: true });
  const s = new THREE.Sprite(m);
  s.scale.set(0.78 * scale, 0.195 * scale, 1);
  s.renderOrder = 5;
  return s;
}
/* (u,v) 평면 한 변 + 양 끝 화살촉(선 안쪽 25° 두 획) + 끝·중앙 눈금.
   pt(u, v) 가 평면 좌표를 3D 로 옮깁니다 — 바닥(xz)·세운 선(xy) 모두 같은 도우미로. */
function dimGuideSegment(g, mat, a, b, pt, tick){
  const seg = (p, q) => g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([pt(p.u, p.v), pt(q.u, q.v)]), mat));
  seg(a, b);
  const du = b.u - a.u, dv = b.v - a.v, L = Math.hypot(du, dv) || 1;
  const ux = du / L, uy = dv / L;      /* 선 방향 */
  const nx = -uy, ny = ux;             /* 눈금·화살촉이 뻗는 법선 */
  [a, b].forEach(p => seg({ u: p.u - nx * tick, v: p.v - ny * tick }, { u: p.u + nx * tick, v: p.v + ny * tick }));
  seg({ u: (a.u + b.u) / 2 - nx * tick * 0.7, v: (a.v + b.v) / 2 - ny * tick * 0.7 },
      { u: (a.u + b.u) / 2 + nx * tick * 0.7, v: (a.v + b.v) / 2 + ny * tick * 0.7 });
  const ah = tick * 1.8, rot = 0.44;   /* 화살촉 길이 · 25° */
  [a, b].forEach((p, i) => {
    const sg = i === 0 ? 1 : -1;       /* 선 안쪽을 향한 화살촉 */
    const bx = sg * ux, by = sg * uy;
    [1, -1].forEach(s => {
      const qx = (bx * Math.cos(rot) + nx * s * Math.sin(rot)) * ah;
      const qy = (by * Math.cos(rot) + ny * s * Math.sin(rot)) * ah;
      seg({ u: p.u, v: p.v }, { u: p.u + qx, v: p.v + qy });
    });
  });
}
function buildDimGuide(){
  const fp = boothFootprint();
  const g = new THREE.Group();
  g.name = 'dimGuide';
  const y = 0.014;                     /* 바닥 치수선 높이 — 접지 음영 위 */
  const ly = 0.10;                     /* 라벨 높이 — 스프라이트 아래꼬리가 바닥에 파묻히지 않게 */
  const off = 0.34;                    /* 부스 외곽에서 물리는 간격 (기존 치수선과 같은 값) */
  const tick = 0.07;
  /* 밝은 흰색 벽 실루엣과 겹쳐도 읽히게 — 치수선은 진한 골드앰버, 문 열림 스윙은 밝은 앰버 */
  const mat = dimGuideMat(0xC9962F, 0.95);

  /* 외경 가로(W) — 정면 앞 바닥 */
  {
    const zf = fp.z1 + off;
    dimGuideSegment(g, mat, { u: fp.x0, v: zf }, { u: fp.x1, v: zf }, (u, v) => new THREE.Vector3(u, y, v), tick);
    const l1 = guideLabel(`가로 ${fmt(state.w)}mm`, 0.86);
    /* 가운데 대신 왼쪽 3분의 1 — 컷어웨이·문 시점의 하단 도구 줄과 겹치지 않게 */
    l1.position.set(fp.x0 + (fp.x1 - fp.x0) * 0.26, ly, zf + 0.18);
    g.add(l1);
  }
  /* 외경 깊이(D) — 왼쪽·오른쪽 옆 바닥 두 줄 — 시점(외관↔컷어웨이)이 바뀌어도 한 줄은 항상 카메라 쪽 */
  [fp.x0 - off, fp.x1 + off].forEach(xl => {
    const outside = xl < 0 ? -1 : 1;
    dimGuideSegment(g, mat, { u: fp.z0, v: xl }, { u: fp.z1, v: xl }, (u, v) => new THREE.Vector3(v, y, u), tick);
    const l2 = guideLabel(`깊이 ${fmt(state.d)}mm`, 0.86);
    l2.position.set(xl + outside * 0.20, ly, (fp.z0 + fp.z1) / 2);
    g.add(l2);
  });
  /* 외경 높이(H) — 오른쪽 앞 모서리 대각선 바깥, 서 있는 선 */
  {
    const xh = fp.x1 + 0.52, zh = fp.z1 + 0.52;
    dimGuideSegment(g, mat, { u: EXT_BASE_Y, v: 0 }, { u: WALL_TOP, v: 0 }, (u, v) => new THREE.Vector3(xh + v, u, zh), tick);
    /* 높이 라벨 — 2,280mm(알판 높이 기준)가 아니라 지금 고른 등급·방진 옵션의 실제 부스 외고 */
    const l3 = guideLabel(`높이 ${fmt(boothOuterHeightMm())}mm`, 0.86);
    l3.position.set(xh + 0.02, (EXT_BASE_Y + WALL_TOP) / 2 + 0.10, zh + 0.12);
    g.add(l3);
  }
  /* 문 열림 스윙 — 정면 문은 항상 정면 벽(front), 문 위치(state.door)·경첩(state.hinge)을 따라갑니다.
     front 벽은 rotY=π 이므로 로컬 x 부호가 월드 x 와 반대입니다(문짝 회전과 같은 기준). */
  {
    const R = 0.82;                    /* 문짝 스윙 반경 820mm */
    const ang = DOOR_OPEN;             /* 실제 열림 각도(≈110°, 바깥으로) */
    const x0 = doorX0Of();
    const hingeRight = state.hinge === 'right';
    const hx = -(x0 + (hingeRight ? (DOOR_JAMB + DOOR_GAP) : doorWidthM() - DOOR_JAMB - DOOR_GAP));   /* 경첩 축 월드 x */
    const hz = fp.z1;                  /* 정면 벽 바깥면 */
    const yz = EXT_BASE_Y + 0.006;
    const dirC = hingeRight ? -1 : 1;  /* 닫힌 문짝 방향(경첩 → 자유단) */
    const pAt = a => new THREE.Vector3(hx + Math.cos(a) * R * dirC, yz, hz + Math.sin(a) * R);
    const N = 22;
    /* 부채꼴 채움 — 바닥에 은은하게 */
    const fanPos = [];
    for (let i = 0; i < N; i++){
      const p1 = pAt(ang * i / N), p2 = pAt(ang * (i + 1) / N);
      fanPos.push(hx, yz, hz, p1.x, p1.y, p1.z, p2.x, p2.y, p2.z);
    }
    const fanGeo = new THREE.BufferGeometry();
    fanGeo.setAttribute('position', new THREE.Float32BufferAttribute(fanPos, 3));
    const fan = new THREE.Mesh(fanGeo, new THREE.MeshBasicMaterial({
      color: 0xE2B85C, transparent: true, opacity: 0.12, side: THREE.DoubleSide, depthWrite: false
    }));
    fan.renderOrder = 2;
    g.add(fan);
    /* 부채꼴 호 + 닫힌 문짝 선 + 활짝 열린 문짝 선 */
    const arcPts = [];
    for (let i = 0; i <= N; i++) arcPts.push(pAt(ang * i / N));
    g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(arcPts), dimGuideMat(0xE2B85C, 0.95)));
    const rayMat = dimGuideMat(0xE2B85C, 0.8);
    [0, ang].forEach(a => {
      const p = pAt(a);
      g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(hx, yz, hz), p]), rayMat));
    });
    /* 경첩 축 점 */
    const dot = new THREE.Mesh(new THREE.CircleGeometry(0.035, 16), new THREE.MeshBasicMaterial({
      color: 0xE2B85C, transparent: true, opacity: 0.95, side: THREE.DoubleSide, depthWrite: false
    }));
    dot.rotation.x = -Math.PI / 2;
    dot.position.set(hx, yz + 0.002, hz);
    g.add(dot);
    /* 라벨 — 스윙 중간 각도 바깥쪽 */
    const la = ang / 2;
    const l4 = guideLabel('문 여닫이 820mm', 0.8);
    l4.position.set(hx + Math.cos(la) * (R + 0.34) * dirC, yz + 0.02, hz + Math.sin(la) * (R + 0.34));
    g.add(l4);
  }
  /* 안쪽 문짝 여닫이 90° 부채꼴 (플러스·더블) — 배치 판정과 같은 반경·같은 자리.
     2026-12-22: 치수 가이드 한 번으로 문 여닫이 반경이 한눈에 보이게. */
  {
    const inn = innerDims();
    const fan = labDoorFanFor(inn.w / 1000, inn.d / 1000);
    if (fan){
      const yz2 = 0.016, N2 = 20;
      const pAt = t => new THREE.Vector3(fan.x + fan.sx * fan.r * Math.cos(t), yz2, fan.z - fan.r * Math.sin(t));
      const fp2 = [];
      for (let i = 0; i < N2; i++){
        const a1 = pAt(Math.PI / 2 * i / N2), a2 = pAt(Math.PI / 2 * (i + 1) / N2);
        fp2.push(fan.x, yz2, fan.z, a1.x, a1.y, a1.z, a2.x, a2.y, a2.z);
      }
      const fg2 = new THREE.BufferGeometry();
      fg2.setAttribute('position', new THREE.Float32BufferAttribute(fp2, 3));
      const fm2 = new THREE.Mesh(fg2, new THREE.MeshBasicMaterial({
        color: 0xE2B85C, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false
      }));
      fm2.renderOrder = 2;
      g.add(fm2);
      const arc2 = [];
      for (let i = 0; i <= N2; i++) arc2.push(pAt(Math.PI / 2 * i / N2));
      g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(arc2), dimGuideMat(0xE2B85C, 0.95)));
      const rm2 = dimGuideMat(0xE2B85C, 0.8);
      [0, Math.PI / 2].forEach(t => {
        const p = pAt(t);
        g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(fan.x, yz2, fan.z), p]), rm2));
      });
      const dot2 = new THREE.Mesh(new THREE.CircleGeometry(0.035, 16), new THREE.MeshBasicMaterial({
        color: 0xE2B85C, transparent: true, opacity: 0.95, side: THREE.DoubleSide, depthWrite: false
      }));
      dot2.rotation.x = -Math.PI / 2;
      dot2.position.set(fan.x, yz2 + 0.002, fan.z);
      g.add(dot2);
      const l5 = guideLabel(`안쪽 문 ${Math.round(fan.r * 1000)}mm`, 0.62);
      l5.position.set(fan.x + fan.sx * fan.r * 0.58 * Math.cos(Math.PI / 4), yz2 + 0.04, fan.z - fan.r * 0.58 * Math.sin(Math.PI / 4));
      g.add(l5);
    }
  }
  /* 내벽 최소 이격 50mm — 벽 안쪽 면에서 50mm 들어온 점선.
     악기를 놓으면 이 선 안으로 장비가 들어가면 '주의'가 나는 기준선입니다. */
  {
    const inn = innerDims();
    const IW = inn.w / 1000, ID = inn.d / 1000;
    const C = LAB_MIN_CLEAR_MM / 1000;
    const pts = [
      new THREE.Vector3(-IW/2 + C, 0.012, -ID/2 + C), new THREE.Vector3(IW/2 - C, 0.012, -ID/2 + C),
      new THREE.Vector3(IW/2 - C, 0.012, ID/2 - C), new THREE.Vector3(-IW/2 + C, 0.012, ID/2 - C),
      new THREE.Vector3(-IW/2 + C, 0.012, -ID/2 + C)
    ];
    const cl = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineDashedMaterial({ color: 0xC9962F, dashSize: 0.085, gapSize: 0.055, transparent: true, opacity: 0.62 }));
    cl.computeLineDistances();
    cl.renderOrder = 3;
    g.add(cl);
    const l6 = guideLabel(`최소 이격 ${LAB_MIN_CLEAR_MM}mm`, 0.62);
    l6.position.set(-IW/2 + C + 0.34, 0.07, ID/2 - C - 0.30);   /* 앞왼쪽 바닥 — 문 스윙·가로 치수 라벨과 겹치지 않게 */
    g.add(l6);
  }
  return g;
}
function applyDimGuideVisibility(){
  if (!dimGuide.on) return;
  if (state.view === 'interior'){
    if (dimGuide.group) dimGuide.group.visible = false;
    return;
  }
  /* 내부 시점 동안 규격을 바꿔 그룹이 걷혔으면, 나올 때 다시 세운다.
     규격 드래그 중(sizeLive)에는 만들지 않는다 — 손을 뗀 settle rebuild 에서 한 번만 (2026-12-19). */
  if (!dimGuide.group && booth && scene){
    if (sizeLive) return;
    dimGuide.group = buildDimGuide();
    booth.add(dimGuide.group);
  }
  if (dimGuide.group) dimGuide.group.visible = true;
}
function syncDimGuide(){
  if (dimGuide.group){
    if (booth) booth.remove(dimGuide.group);
    disposeDimGuideGroup(dimGuide.group);
    dimGuide.group = null;
  }
  if (!dimGuide.on || !booth || !scene) return;
  if (state.view === 'interior') return;   /* 내부 시점에서는 벽에 가려 그리지 않는다 */
  dimGuide.group = buildDimGuide();
  booth.add(dimGuide.group);
  applyDimGuideVisibility();
}

/* ---- 규격 자동 프레이밍 (2026-12-19 정식·베타 공통 — 13회차 구현을 정식에 반영) ----
   규격을 키우거나 등급을 더블로 바꿔 부스가 커졌을 때 화면 밖으로 잘리지 않게
   카메라 거리를 부스 크기에 맞춰 물립니다.
   · 부스 외경 박스 8귀퉁이를 목표 카메라 자세로 투영해 화면(FOV·화면비)에 다 들어오는지 실측 —
     다 들어오면 아무것도 하지 않으므로 기본 구도는 한 픽셀도 바뀌지 않습니다.
   · 작아졌을 때 당기지 않고, 필요할 때만 필요한 만큼 물립니다.
   · 배경 벽 안쪽 한도(clampR 상한)까지 물러도 부족하면 화각(FOV)을 넓혀 마저 맞춥니다.
   · 빠른 시점·배치 시점은 각자의 구도를 유지하고, 내부 시점은 부스 안이라 제외합니다. */
function boothAutoFit(r0, t){
  if (!camera || !isFinite(r0) || r0 <= 0) return { r: r0 };
  const fp = boothFootprint();
  const corners = [];
  [fp.cx - fp.w / 2, fp.cx + fp.w / 2].forEach(x => {
    [EXT_BASE_Y, WALL_TOP].forEach(yy => {
      [fp.cz - fp.d / 2, fp.cz + fp.d / 2].forEach(zz => corners.push(new THREE.Vector3(x, yy, zz)));
    });
  });
  const sp = Math.sin(t.phi);
  const cpos = new THREE.Vector3(
    t.tx + Math.sin(t.theta) * sp * r0,
    t.ty + Math.cos(t.phi) * r0,
    t.tz + Math.cos(t.theta) * sp * r0
  );
  const fwd = new THREE.Vector3(t.tx - cpos.x, t.ty - cpos.y, t.tz - cpos.z);
  if (fwd.lengthSq() < 1e-6) return { r: r0 };
  fwd.normalize();
  const tanV = Math.tan(Math.max(1, (t.fov || camera.fov || 38)) * Math.PI / 360);
  const tanH = tanV * Math.max(0.2, camera.aspect);
  const upW = new THREE.Vector3(0, 1, 0);
  const right = new THREE.Vector3().crossVectors(fwd, upW);
  if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
  right.normalize();
  const upv = new THREE.Vector3().crossVectors(right, fwd).normalize();
  const tmp = new THREE.Vector3();
  let f = 1;
  for (let i = 0; i < corners.length; i++){
    tmp.copy(corners[i]).sub(cpos);
    const z = tmp.dot(fwd);
    if (z <= 0.05){ f = 99; break; }        /* 귀퉁이가 카메라 뒤 — 물러나야 한다 */
    f = Math.max(f,
      Math.abs(tmp.dot(right)) / (z * tanH),
      Math.abs(tmp.dot(upv)) / (z * tanV));
  }
  /* 2026-12-28 — 기본(전체화면 포함)에서 부스 귀퉁이가 화면 가장자리에 닿거나 잘리지 않게
     최소 6% 여유를 두고 맞춘다(f 는 반화각 대비 비율 — 0.94 이하면 여유 있음). */
  const need = f / 0.94;
  if (need <= 1.0) return { r: r0 };
  const rNeed = Math.min(r0 * need * 1.04, r0 + 14);
  const vBase = viewSettings(state.view);
  const rMax = maxOrbitR(vBase);
  if (rNeed <= rMax) return { r: rNeed };
  /* 벽 때문에 더 물러날 수 없으면 화각을 넓혀 맞춘다 — tan(fov/2) 은 필요 여유에 비례 */
  const rUse = Math.max(r0, rMax);
  const fovNeed = 2 * Math.atan(Math.tan(Math.max(1, (t.fov || 38)) * Math.PI / 360) * need * r0 / rUse) * 180 / Math.PI;
  return { r: rUse, fov: Math.min(78, fovNeed) };
}

/* ---- 부위 안내 ---- */
function addHotspot(pos, label, scope = 'all', needInner = false){
  const el = document.createElement('div');
  el.className = 'hs';
  el.innerHTML = `<i></i><span>${label}</span>`;
  $('#hsLayer').appendChild(el);
  const entry = { el, pos, scope, needInner, label };
  hotspots.push(entry);
  return entry;
}
function buildHotspots(walls, slatName, doorName, perp, winWall, winOpen){
  const slat = walls[slatName];
  if (slat){
    /* 라벨은 벽 위쪽 가장자리로 — 내부 시점에서 캐릭터 얼굴을 가리지 않게 (2026-12-04)
       2026-12-30 IMG_0821 — 천장 중앙등·레일등 라벨과 나란히 붙어 시선이 분산되던 것 → 라인타공 벽의 왼쪽 위 모서리로
       치우쳐(가로 -40% · 높이 1.80m) 천장 조명 라벨과 분리한다.
       2027-01-02 — 가로 -48% · 높이 1.96m(천장선 가까이)로 더 밀어, 내부 시점에서 칩이 캐릭터 머리를 덮지 않게. */
    const sw = wallDesc(slatName).innerW || 1.4;
    addHotspot(wallPoint(slatName, -sw * 0.48, hpY(1.96), wallDesc(slatName).zIn).addScaledVector(wallInward(slatName), 0.05), slatFaces() > 1 ? '라인타공 1면' : '1면 라인타공', 'in');
  }
  if (state.slat2 && walls[state.slat2]){
    const sw2 = wallDesc(state.slat2).innerW || 1.4;
    addHotspot(wallPoint(state.slat2, -sw2 * 0.30, hpY(1.92), wallDesc(state.slat2).zIn).addScaledVector(wallInward(state.slat2), 0.05), '라인타공 추가 1면', 'in');
  }
  if (state.floorvib){
    addHotspot(new THREE.Vector3(0, hpY(0.10), 0), '바닥 방진', 'in');
  }
  if (parts.lightAnchor || lowCeilOn()){
    if (lowCeilOn()){
      /* 저층 공간 — 숨은 보조등(COB·레일등) 자리가 아니라 천장 중앙의 원형 직부등 1구에 라벨을 붙인다 (#4449) */
      const lo = centralLedOffset();
      parts.hsLight = addHotspot(new THREE.Vector3(lo.x, H * heightPreviewScale() - 0.06, lo.z), '원형 직부등 1구', 'in');
    } else {
      parts.hsLight = addHotspot(parts.lightAnchor.clone(), state.light === 'rail' ? '레일등' : (state.light === 'rail_u' ? '레일등 ㄷ자' : 'COB 매립등'), 'in');
      /* 2027-01-01 — 레일등 라벨이 내부 시점에서 캐릭터 머리 위에 겹치던 문제: 라벨을 트랙 중심이 아니라
         트랙 길이의 1/3 지점으로 비켜 세웁니다(라벨만 이동 · 기구는 그대로). */
      if (state.light === 'rail'){
        const d = (railLenMM() / 1000) * 0.34;
        if (state.slatPos === 'left' || state.slatPos === 'right') parts.hsLight.pos.z += d;
        else parts.hsLight.pos.x += d;
      } else if (state.light === 'rail_u') parts.hsLight.pos.x += 0.55;
    }
  }
  const dw = walls[doorName];
  if (dw){
    addHotspot(wallPoint(doorName, doorX0Of() + doorWidthM()/2, hpY(1.25), wallDesc(doorName).zIn).addScaledVector(wallInward(doorName), 0.06), '시스템도어', 'out');
  }
  /* 2중 벽 등급 — 안쪽 문은 내부 시점에서만 안내 */
  if (dblFace('front')){
    addHotspot(wallPoint(doorName, doorX0Of() + doorWidthM()/2, hpY(1.52), wallDesc(doorName).zIn).addScaledVector(wallInward(doorName), 0.10), '안쪽 방음도어', 'in', true);
  }
  if (state.window !== 'none'){
    const wSpec = pick(WINDOWS, state.window);
    const wLabel = wSpec.isDouble ? '이중창 1,200×800' : (state.window === 'casement' ? '여닫이창 600×600 (캐스먼트)' : `시창 ${wSpec.label}`);
    const wall = winWall || perp[0];
    /* 안내 라벨도 벽 중앙이 아니라 실제 시창 중심 위에 앉힙니다 */
    const wx = winOpen ? (winOpen.x0 + winOpen.w/2) : 0;
    addHotspot(wallPoint(wall, wx, hpY(1.52), wallDesc(wall).zIn).addScaledVector(wallInward(wall), 0.05), wLabel);
  }
  if (projectOn() && parts.projectAnchor) addHotspot(parts.projectAnchor.clone(), '프로젝트창', 'in');
  if (state.ac){
    const sw = wallDesc(perp[0]).innerW;
    addHotspot(wallPoint(perp[0], sw * 0.3, hpY(1.9), wallDesc(perp[0]).zIn).addScaledVector(wallInward(perp[0]), 0.05), '에어컨 라인 매설', 'in');
  }
}

/* ---- 시점 ---- */
const cam = { theta: 0.62, phi: 1.14, r: 6, ty: 0.9, fov: 38, tx: 0, tz: 0 };
const camTarget = { ...cam };
/* 시점 프리셋이 정한 '기본 화각'. 내부에서 축소하면 이 값에서 광각으로 넓어지고,
   다시 확대하면 이 값으로 돌아옵니다. */
let camFovBase = cam.fov;
let camAnim = 0;                 // 트윈 시작 시각 (0 = 이동 없음)
let camDur = 900;                // 이번 트윈 길이(ms)
let camEase = 'inout';           // 'inout'(옵션 포커스) · 'out'(시점 전환 — 빠르게 출발해 부드럽게 정착)
const camFrom = { ...cam };      // 트윈 시작 카메라
/* 시점 전환 전용 상태 (2026-12-29) — '깜빡임 0 · 딜레이 0' 개편
   · lightMix : 0 = 바깥 시점 조명, 1 = 내부·컷어웨이 조명. 전환 트윈 동안 0↔1 로 이어 녹여 팝(번쩍)을 없앱니다
   · lightAnim: 지금 보간 중인 조명 블렌드 {from,to}
   · viewTween: 열린 시점(컷어웨이·내부) → 닫힌 시점(외관·문·위)으로 갈 때, 카메라가 도착하는 순간에
                벽·외벽을 닫기 위한 표시(전환 첫 프레임에 벽이 튀어 바뀌던 '깜빡'의 원인 제거) */
let lightMix = 0;
let lightAnim = null;
let viewTween = null;
let ceilWashOn = true;           // 카메라가 천장 아래일 때만 천장 워시등을 켬 — visible 토글 대신 세기로 끔(셰이더 재링크 0)
let dragging = false;
let quickView = '';          // 지금 적용된 빠른 시점 (front·corner·slat·ceiling)
let autoFocus = true;        // 옵션을 고를 때 그 부위로 살짝 시선을 옮길지 (?nofocus=1 로 끔)

/* ---- 카메라 이동 (2026-12-09 · 포르쉐·현대차 컨피규레이터 톤) ----
   옵션이나 컬러를 누를 때 카메라가 그 부위로 스르륵 움직이고, 뚝 끊기지 않게 합니다.
   · 보간은 easeInOutCubic — 출발·도착이 부드럽고 중간이 빠른, 차량 컨피규레이터가 쓰는 곡선
   · 회전(theta)은 **최단 방향**으로 돕니다. 350° 도는 대신 10°로 가까운 쪽을 갑니다
   · 이동량이 크면 조금 더 오래(최대 1.35s), 작으면 짧게(0.62s) — 같은 속도로 보이도록 */
function camShortest(from, to){
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return from + d;
}
function easeInOutCubic(t){
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}
function easeOutCubic(t){ return 1 - Math.pow(1 - t, 3); }
/* 시점 전환 트윈 길이 — 탭하자마자 반응하고(빠른 출발) 0.3~0.42초 안에 정착합니다.
   (기존엔 이동량에 따라 0.62~1.35초라 '딜레이'로 느껴졌습니다) */
function viewTweenDur(){
  const span = Math.abs(camTarget.theta - cam.theta)
             + Math.abs(camTarget.phi - cam.phi) * 1.6
             + Math.abs(Math.log(Math.max(0.2, camTarget.r) / Math.max(0.2, cam.r))) * 1.5
             + Math.abs(camTarget.ty - cam.ty) * 0.5;
  return Math.max(280, Math.min(430, 280 + span * 120));
}
function startCamTween(dur, ease){
  camFrom.theta = cam.theta; camFrom.phi = cam.phi; camFrom.r = cam.r;
  camFrom.ty = cam.ty; camFrom.tx = cam.tx; camFrom.tz = cam.tz; camFrom.fov = cam.fov;
  camEase = ease || 'inout';
  camTarget.theta = camShortest(cam.theta, camTarget.theta);
  const span = Math.abs(camTarget.theta - cam.theta)
             + Math.abs(camTarget.phi - cam.phi) * 1.6
             + Math.abs(Math.log(Math.max(0.2, camTarget.r) / Math.max(0.2, cam.r))) * 1.5
             + Math.abs(camTarget.ty - cam.ty) * 0.5;
  camDur = dur || Math.max(620, Math.min(1350, 560 + span * 320));
  camAnim = performance.now();
  invalidate(2);
}
/* 회전 관성 — 손을 떼면 잠깐 더 돌다가 부드럽게 멈춥니다 (마우스·터치 공통).
   각도(rad/ms)를 지수 감쇠로 줄이고, 프레임률과 무관하게 같은 궤적으로 수렴합니다. */
const orbitVel = { th: 0, ph: 0 };
let orbitInertia = false;
/* 이번 프레임에 반영할 드래그 회전량 — pointermove 마다 더해 두고 frame() 에서 한 번에 씁니다 */
const dragAcc = { th: 0, ph: 0 };
function orbitKick(){
  const vmax = 0.0021, vmaxPh = 0.0016;
  orbitVel.th = Math.max(-vmax, Math.min(vmax, orbitVel.th));
  orbitVel.ph = Math.max(-vmaxPh, Math.min(vmaxPh, orbitVel.ph));
  if (Math.hypot(orbitVel.th, orbitVel.ph) < 0.00012){ orbitInertia = false; return; }
  orbitInertia = true;
  invalidate(2);
}
function orbitStop(){
  orbitInertia = false;
  orbitVel.th = 0; orbitVel.ph = 0;
}
/* 카메라가 손으로 움직이는 중인가(드래그·관성) — 이 동안에는 반사를 다시 그리지 않고
   그림자 갱신도 줄입니다. 회전 중에는 그림자·바닥 반사의 '내용'이 카메라와 무관해
   다시 그릴 이유가 거의 없습니다 (아이패드 드래그 렉 — 2026-12-13).
   시점 전환 트윈(camAnim)은 화면이 통째로 바뀌는 연출이라 여기에 넣지 않습니다. */
function cameraMoving(){ return dragging || orbitInertia; }
/* 사용자가 지금 3D 를 만지고 있는 중인지 — 예열(유휴) 작업을 멈추는 기준 (2026-12-21) */
function userBusy(){ return dragging || orbitInertia || !!camAnim || sizeLive || !!sizeSettleTimer || sizeGesture(); }

/* ---- 용도·악기 전환 트랜지션 (2026-12-13 #2547 / #2548) ----
   용도를 고르면 3D 부스가 좌우로 부드럽게 교체되면서 궤도로 돌아갑니다.
   용도(보컬·피아노·미디·드럼)를 누르면 그 용도의 어쿠스틱 구성이 **옆에서 미끄러져 들어오고**
   새 구성이 자리를 잡는 동안 카메라가 살짝 궤도를 그리며 돌아옵니다.
   · 새 에셋 없음 — 이미 만들어진 `parts.acoustic` / `lab.group` 그룹을 그대로 움직입니다
     (재질은 `sharedMat` 캐시 공유라 opacity·color 를 건드리면 다른 부품까지 바뀝니다 → 위치·스케일만)
   · 0.36초 easeOutCubic · 프레임률과 무관하게 같은 시간에 끝납니다
   · `prefers-reduced-motion` 사용자는 애니메이션 없이 바로 적용 */
const SWAP_MS = 360;
const swapFx = { t0: 0, dir: 1, grp: null, base: null, baseS: 1, amp: 0, slide: 0.22, swing: 0 };
function swapReduced(){
  try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }
  catch (_) { return false; }
}
/* 그룹을 좌우에서 밀어 넣고 카메라 궤도 스윙을 겁니다. dir=+1 이면 오른쪽에서 들어옵니다. */
function swapKick(grp, dir, amp, slide){
  if (!grp || swapReduced()){ return; }
  /* 앞 전환이 아직 도는 중이면 먼저 그 그룹을 제자리로 되돌립니다 — 두 번 연달아 눌러도
     밀린 자리가 기준이 되어 장비가 옆으로 남는 일이 없게 */
  if (swapFx.grp && swapFx.base){
    if (swapFx.grp === grp){
      /* 같은 그룹이 아직 날아오는 중 — 기준 자리는 그대로 두고 연출만 다시 시작 */
      swapFx.dir = dir >= 0 ? 1 : -1;
      swapFx.slide = slide == null ? 0.22 : slide;
      swapFx.amp = amp == null ? 0.075 : amp;
      swapFx.t0 = performance.now();
      invalidate(2);
      return;
    }
    swapFx.grp.position.copy(swapFx.base);
    swapFx.grp.scale.setScalar(swapFx.baseS);
  }
  swapFx.grp = grp;
  swapFx.base = grp.position.clone();
  swapFx.baseS = grp.scale.x || 1;
  swapFx.dir = dir >= 0 ? 1 : -1;
  swapFx.slide = slide == null ? 0.22 : slide;
  swapFx.amp = amp == null ? 0.075 : amp;
  swapFx.swing = 0;
  swapFx.t0 = performance.now();
  invalidate(2);
}
/* 클릭한 카드의 순서 차이로 어느 쪽에서 들어올지 정합니다 (오른쪽 카드 → 오른쪽에서) */
function swapDirOf(list, from, to){
  const a = list.indexOf(from), b = list.indexOf(to);
  if (a < 0 || b < 0 || a === b) return 1;
  return b > a ? 1 : -1;
}
/* 프레임마다 한 번 — 끝나면 스스로 정리하고 false 를 돌려줍니다 */
function stepSwapFx(nowT){
  if (!swapFx.t0) return false;
  const u = Math.min(1, (nowT - swapFx.t0) / SWAP_MS);
  const e = 1 - Math.pow(1 - u, 3);                 // easeOutCubic — 들어올 때 빠르고 앉을 때 부드럽게
  if (swapFx.grp && swapFx.base){
    const off = swapFx.dir * swapFx.slide * (1 - e);
    swapFx.grp.position.set(swapFx.base.x + off, swapFx.base.y, swapFx.base.z);
    swapFx.grp.scale.setScalar(swapFx.baseS * (0.965 + 0.035 * e));
  }
  /* 궤도 스윙 — 0 → 최대 → 0 으로 돌아오므로 시점 각도는 원래대로 남습니다 */
  swapFx.swing = Math.sin(u * Math.PI) * swapFx.amp * swapFx.dir;
  if (u >= 1){
    if (swapFx.grp && swapFx.base){
      swapFx.grp.position.copy(swapFx.base);
      swapFx.grp.scale.setScalar(swapFx.baseS);
    }
    swapFx.t0 = 0; swapFx.grp = null; swapFx.base = null; swapFx.amp = 0; swapFx.swing = 0;
    return true;                                    // 마지막 자리도 한 프레임 그립니다
  }
  return true;
}

/* ---- 옵션 오토포커스 (2026-12-09) ----
   옵션이나 컬러를 누를 때 카메라가 그 부위로 스르륵 움직입니다.
   옵션을 고르면 관련 부위 쪽으로 **살짝만** 시선을 옮깁니다. 뚝 끊기지 않고
   같은 easeInOutCubic 으로 1초 동안 미끄러지며, 회전은 지금 보는 방향과
   26° 이상 차이날 때만 (이미 그 면을 보고 있으면 흔들지 않습니다). */
const WALL_AZ = { front: 0, right: Math.PI / 2, back: Math.PI, left: -Math.PI / 2 };
/* 등기구 폭 — 화면에 '전체'가 들어오도록 카메라 거리를 잡는 기준 (m) */
function lightFixtureSpan(){
  if (state.light === 'rail') return railLenMM() / 1000;
  if (state.light === 'rail_u'){
    const W = innerDims().w / 1000, D = innerDims().d / 1000;
    return Math.max(W, D) * 0.94;
  }
  return wallDesc(state.slatPos || 'back').innerW;
}
/* ★ 2026-12-17 — 레일등도 위에서 보는 게 아니고 아래에서 레일등 전체가 딱 나오게.
   예전 조명 포커스는 phi 를 낮춰 카메라를 **천장 위로** 올렸습니다(내부 시점 카메라 y=2.41m).
   그러면 천장 상판·지붕이 등기구를 덮어 '지붕을 위에서 보는' 화면이 됩니다.
   지금은 등기구 **반대편 낮은 자리**(y≈0.575H)로 내려가 아래에서 위로 올려다보고,
   등기구 폭이 화면 가로에 다 들어오는 거리를 화면비로 계산합니다.
   컷어웨이·내부는 앞벽이 걷히므로 필요하면 벽 너머까지 물러섭니다 — 벽에 가리지 않습니다. */
function lightLookUpPose(anchor, span, centered){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const a = anchor ? anchor.clone() : new THREE.Vector3(0, inTallWorld() - 0.10 * heightPreviewScale(), 0);
  const clampM = (v, lim) => Math.max(-lim, Math.min(lim, v));
  const tx = clampM(centered ? 0 : a.x, Math.max(0, W / 2 - 0.05));
  const tz = clampM(centered ? 0 : a.z, Math.max(0, D / 2 - 0.05));
  const ty = Math.max(0.45 * heightPreviewScale(), Math.min(inTallWorld() - 0.06 * heightPreviewScale(), a.y));
  /* 등기구가 걸린 쪽의 '반대' 수평 방향에서 등기구를 마주 봅니다 */
  let ux = -tx, uz = -tz;
  const hl = Math.hypot(ux, uz);
  if (hl < 0.06){ ux = 0; uz = 1; } else { ux /= hl; uz /= hl; }
  /* 2026-12-22 — 밑에서 위로 보여 줍니다. 위에 천장을 보여 주지 않습니다.
     예전엔 반대쪽 벽 0.5m 밖까지 물러섰습니다(tw + 0.50) — 카메라가 부스 밖으로 튕겨 나가
     '밖에서 천장을 보는' 화면이 됐습니다. 이제 카메라는 항상 부스 안(내벽 안쪽)에 머뭅니다.
     벽 안에서 올려다보고, 등기구 폭이 안 들어오면 거리를 늘리지 않고 화각을 넓혀 맞춥니다. */
  const M = 0.24;                          /* 내벽에서 띄우는 여유 */
  const availX = ux > 1e-4 ? (W / 2 - M - tx) / ux : (ux < -1e-4 ? (-W / 2 + M - tx) / ux : 99);
  const availZ = uz > 1e-4 ? (D / 2 - M - tz) / uz : (uz < -1e-4 ? (-D / 2 + M - tz) / uz : 99);
  const d = Math.max(0.28, Math.min(availX, availZ, 2.6));
  const py = Math.max(0.72 * heightPreviewScale(), Math.min(1.22 * heightPreviewScale(), inTallWorld() * 0.58));
  const px = tx + ux * d, pz = tz + uz * d;
  const dx = px - tx, dy = py - ty, dz = pz - tz;
  const r = Math.max(0.42, Math.hypot(dx, dy, dz));
  /* 등기구 전체가 화면 가로에 들어오는 화각 — 기본값보다 좁으면 기본을 유지, 필요하면 최대 86° 까지 */
  const aspect = camera ? Math.max(0.45, camera.aspect) : 1.6;
  const base = isSmall() ? 74 : 58;
  const halfHneed = Math.atan(((span || 1.6) / 2 + 0.24) / Math.max(0.35, d));
  const fovNeed = 2 * Math.atan(Math.min(1.30, halfHneed) / aspect) * 180 / Math.PI;
  const fov = Math.round(Math.max(base, Math.min(86, fovNeed)));
  return { theta: Math.atan2(dx, dz), phi: Math.acos(Math.max(-1, Math.min(1, dy / r))),
           r, ty, tx, tz, fov };
}
/* 마루 — 바닥 가운데를 위에서 비스듬히 내려다보는 구도.
   예전엔 phi 를 올려(카메라를 내려) 바닥을 옆에서 스치듯 봤습니다. */
function floorLookPose(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const ty = 0.08;
  /* 세로로 긴 화면(폰)은 같은 구도로는 바닥이 잘리므로 되물러섭니다 (천장 위로는 안 감) */
  const af = (camera && camera.aspect < 1) ? Math.min(1.35, Math.pow(1 / camera.aspect, 0.6)) : 1;
  const r = Math.max(1.25, Math.min(2.30, 1.10 * Math.max(W, D))) * af;
  const py = Math.min(1.25, H * 0.62) * heightPreviewScale();
  const phi = Math.acos(Math.max(0.12, Math.min(1, (py - ty) / r)));
  return { theta: 0, phi, r, ty, tx: 0, tz: 0, fov: isSmall() ? 72 : 58 };
}
function camApplyPose(p, dur){
  if (!p) return false;
  const t = camTarget;
  t.theta = p.theta; t.phi = p.phi; t.r = p.r;
  t.ty = p.ty; t.tx = p.tx || 0; t.tz = p.tz || 0;
  if (p.fov){ camFovBase = p.fov; t.fov = p.fov; }
  startCamTween(dur || 1000);
  return true;
}
function cameraFocus(kind, wallName){
  if (!autoFocus || !camera) return;
  if (state.view === 'photo' || state.view === 'photo-out') return;
  if (lab.edit) return;                       // 배치 중에는 카메라를 건드리지 않습니다
  /* '위'(평면) 시점은 도면 확인용이라 카메라를 옮기지 않습니다 — 등기구도 위에서 그대로 보입니다 */
  if (state.view === 'top') return;
  /* 2026-12-29 — '옵션 변화 바로바로 전환'
     · 색·마감(아트보드·마루)만 바꿀 때는 이미 그 면이 보이는 시점(컷어웨이·내부)에서 카메라를
       건드리지 않습니다(예전엔 누를 때마다 카메라가 1초 트윈으로 돌아 흔들렸고, 반복 클릭 시 6%씩
       계속 당겨졌습니다). 바뀐 부위는 flashOption 이 은은하게 한 번 표시합니다.
     · 바깥 시점(외관·문)에서 안쪽 마감을 바꿀 때만 컷어웨이로 '부드럽게' 안내합니다
       — 예전처럼 setView('cut', true) 로 순간이동(시점 튐)하지 않습니다. */
  if (kind === 'artboard' || kind === 'floor'){
    if (state.view === 'exterior' || state.view === 'door'){
      setView('cut');
      return;                                 // 컷어웨이 구도로 미끄러지며 안쪽 마감이 드러납니다
    }
    if (state.view === 'cut' || state.view === 'interior') return;  // 보이는 시점 — 카메라 그대로
  }
  /* 2026-12-30 — 조명·프로젝트창 옵션은 카메라를 움직이지 않습니다.
     예전엔 누를 때마다 setView('interior') + lightLookUpPose 로 부스 안 천장을 0.5초 만에
     확 당겨 보여 줘 "오버 줌인" 이 됐습니다. 지금 보던 거리·각도·시선 그대로 두고
     바뀐 등기구만 flashOption 이 은은하게 한 번 표시합니다. */
  if (kind === 'light' || kind === 'project') return;
  if (kind === 'floor'){
    return camApplyPose(floorLookPose(), 520);
  }
  if (kind === 'artboard'){
    return cameraFocus('wall', 'back');
  }
  const inside = state.view === 'interior' || state.view === 'cut';
  const t = camTarget;
  /* 조명 앙각에서 돌아올 때는 그 시점의 기본 화각으로 되돌립니다 */
  const vf = viewSettings(state.view).fov;
  if (Math.abs(t.fov - vf) > 0.5){ camFovBase = vf; t.fov = vf; }
  let changed = false;
  if (kind === 'wall' && wallName){
    const az = WALL_AZ[wallName];
    if (az != null){
      /* ★ 2026-12-16 정정 —
         컷어웨이·내부 시점은 **카메라가 있는 쪽 벽을 걷어 냅니다**(labCutVisibility).
         그래서 예전처럼 그 벽이 있는 '같은 쪽'으로 카메라를 돌리면, 정작 보여 줘야 할
         그 벽이 화면에서 사라졌습니다(시창 옵션을 누르니 창호가 아닌 반대 벽만 보이던 원인).
         벽을 보여 주는 각도는 **반대편에서 바라보는 각도**입니다. */
      const aim = inside ? camShortest(az, az + Math.PI) : az;
      const delta = camShortest(cam.theta, aim) - cam.theta;
      /* 그 벽이 지금 걷혀 있는 상태(카메라가 그 쪽에 있음)면 반드시 반대편까지 돌립니다.
         이미 보이는 벽이면 78%만 부드럽게 — 과하게 돌지 않게. */
      let k = 0.78;
      if (inside && camera){
        const cut = (wallName === 'left' && camera.position.x <= 0.10) ||
                    (wallName === 'right' && camera.position.x >= -0.10) ||
                    (wallName === 'back' && camera.position.z <= -0.10);
        if (cut) k = 1.0;
      }
      if (Math.abs(delta) > 0.06){
        t.theta = cam.theta + delta * k;
        changed = true;
      }
      /* 그 면을 조금 더 가까이 — 한 번에 6%만, 그리고 그 시점의 기준 거리의 86% 아래로는
         당기지 않습니다. 같은 자리에서 창호 종류·위치를 여러 번 누르면 누를 때마다 6%씩
         줄어들어(6.5m → 0.95m) 결국 벽이 화면을 다 덮거나 아무것도 안 보이던 문제(2026-12-17). */
      const baseR = (quickView ? quickViewSettings(quickView) : viewSettings(state.view)).r;
      const floorR = baseR * 0.86;
      const near = (cam.r <= floorR) ? cam.r : Math.max(floorR, cam.r * 0.94);
      if (near > 0.9 && Math.abs(near - t.r) > 1e-3){ t.r = near; changed = true; }
    }
  }
  if (changed) startCamTween(520);
}

/* ============================================================================
   옵션 강조 (2026-12-16) — 강조는 바로바로, 과하지 않게, 최소한은 보이게.
   · 바뀐 부위의 메쉬를 **같은 지오메트리로 한 겹 더 얹어** 가산(애디티브)으로 0.52초
     0 → 0.20 → 0 으로 흘립니다. 재질을 직접 건드리면 같은 재질을 쓰는 다른 부위까지
     같이 빛나므로(공유 재질), 오버레이 한 겹만 띄웠다 지웁니다.
   · 지오메트리는 복사하지 않고 참조만 하므로 메모리도 거의 들지 않습니다.
   ============================================================================ */
let optPulse = null;
function flashPart(target, opts){
  const o = opts || {};
  const targets = (Array.isArray(target) ? target : [target]).filter(t => t && typeof t.updateMatrixWorld === 'function');
  if (!targets.length || !scene || !renderer) return false;
  clearFlash();
  const ms = o.ms || 520;
  const peak = (o.peak == null) ? 0.20 : o.peak;
  const color = (o.color == null) ? 0xFFD9A0 : o.color;
  const mat = new THREE.MeshBasicMaterial({
    color: color, transparent: true, opacity: 0,
    depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    toneMapped: false
  });
  const g = new THREE.Group();
  g.name = 'opt-flash';
  let n = 0;
  const addMesh = obj => {
    if (!obj.isMesh || !obj.geometry || obj.userData._noFlash) return;
    /* 2026-12-30 — 투명 발광 평면(헤일로·글로우)은 반사 사본을 만들지 않습니다(사각 잔상 방지) */
    if (obj.material && obj.material.transparent) return;
    /* 화면에 실제로 보이는 메쉬만 — 컷어웨이로 걷힌 벽을 강조해도 아무것도 안 보입니다 */
    let p = obj, visible = true;
    while (p){ if (p.visible === false){ visible = false; break; } p = p.parent; }
    if (!visible) return;
    const m = new THREE.Mesh(obj.geometry, mat);
    m.matrixAutoUpdate = false;
    m.matrix.copy(obj.matrixWorld);
    m.renderOrder = 12;
    m.frustumCulled = false;
    m.userData._noFlash = true;
    g.add(m); n++;
  };
  targets.forEach(t => { t.updateMatrixWorld(true); t.traverse(addMesh); });
  if (!n){ mat.dispose(); return false; }
  scene.add(g);
  optPulse = { group: g, mat: mat, t0: performance.now(), ms: ms, peak: peak };
  /* 한 프레임만 예약하고, 그 뒤로는 stepFlash 가 시간을 보며 이어 그립니다.
     (프레임을 미리 30장 예약하면 저사양·소프트웨어 렌더에서 그 30장을 다 그리느라 멈춥니다) */
  invalidate(1);
  return true;
}
function stepFlash(nowT){
  if (!optPulse) return;
  const u = (nowT - optPulse.t0) / optPulse.ms;
  if (u >= 1){ clearFlash(); return; }
  const k = Math.sin(Math.PI * Math.min(1, Math.max(0, u)));
  optPulse.mat.opacity = optPulse.peak * k;
  /* ★ invalidate() 를 프레임 안에서 부르면 rAF 체인이 하나 더 생겨(이중 예약) 프레임이
     끝없이 늘어납니다. 여기서는 큐만 채워, frameBody 끝의 예약 한 줄로 이어 가게 합니다. */
  frameQueue = Math.max(frameQueue, 1);
}
function clearFlash(){
  if (!optPulse) return;
  const g = optPulse.group;
  if (g.parent) g.parent.remove(g);
  while (g.children.length) g.remove(g.children[0]);
  optPulse.mat.dispose();
  optPulse = null;
}
/* 옵션 이름 → 강조할 3D 부위. 부위가 없으면 조용히 넘어갑니다(오류 없음). */
function flashOption(kind){
  if (!parts) return;
  const walls = parts.walls || null;
  const winWall = state.winPos || 'left';
  /* 넓은 면(벽)은 아주 옅게, 작은 부품은 조금 더 — 가산 합성이라 면적이 크면 금방 하얗게 뜹니다. */
  if (kind === 'window'){
    if (parts.windowGroup) return flashPart(parts.windowGroup, { peak: 0.20 });
    if (walls && walls[winWall]) return flashPart(walls[winWall], { peak: 0.05 });
    return;
  }
  if (kind === 'slat'){
    if (parts.slatGroups && parts.slatGroups.length) return flashPart(parts.slatGroups[0], { peak: 0.06 });
    if (walls && walls[state.slatPos || 'back']) return flashPart(walls[state.slatPos || 'back'], { peak: 0.06 });
    return;
  }
  if (kind === 'artboard'){
    if (walls) return flashPart(['front','back','left','right'].map(k => walls[k]).filter(Boolean), { peak: 0.05 });
    return flashPart(parts.doorWall || null, { peak: 0.05 });
  }
  if (kind === 'floor'){ if (parts.floor) flashPart(parts.floor, { peak: 0.10 }); return; }
  if (kind === 'light'){ if (parts.lightGroup) flashPart(parts.lightGroup, { color: 0xFFE6B8, peak: 0.22 }); return; }
  if (kind === 'ceiling'){ if (parts.projectGroup) return flashPart(parts.projectGroup, { peak: 0.16 }); return flashPart(parts.ceiling, { peak: 0.05 }); }
  if (kind === 'acoustic'){ if (parts.acoustic) return flashPart(parts.acoustic, { peak: 0.10 }); return; }
  if (kind === 'character'){ if (lab && lab.group) return flashPart(lab.group, { peak: 0.12 }); return; }
}

/* 재질 한 벌을 키로 재사용 — 두 파일이 같은 규칙(userData._keep)을 씁니다. */
const _perfCache = new Map();
function perfCache(key, factory){
  if (_perfCache.has(key)) return _perfCache.get(key);
  const v = factory();
  _perfCache.set(key, v);
  return v;
}
function markKeep(m){
  if (m) m.userData = Object.assign({}, m.userData, { _keep: true });
  return m;
}

/* ============================================================================
   자재 텍스처 미리 만들기 (2026-12-16)
   아트보드 펠트·라인타공·마루 텍스처는 그 색을 **처음** 고를 때 캔버스에 그리고
   노멀맵까지 뽑습니다(캔버스 readback 포함 — 저사양·소프트웨어 렌더에서 크게 멈춤).
   그래서 첫 클릭만 느렸습니다. 첫 프레임이 나온 뒤 유휴 시간에 한 장씩 미리 만들어
   두면 어떤 옵션을 처음 눌러도 같은 속도로 바뀝니다. (주소에 ?warm=0 이면 끔)
   ============================================================================ */
let warmStarted = false;
function warmOptionTextures(){
  if (warmStarted) return;
  warmStarted = true;
  try {
    if (/[?&]warm=0/.test(location.search)) return;
    const c = (navigator.connection || {});
    if (c.saveData) return;                       /* 데이터 절약 모드에서는 만들지 않습니다 */
  } catch (e) {}
  const jobs = [];
  /* 2026-12-27 — 아트보드 텍스처는 strong|repeat 단위로 공유(_abTexSets)라 색마다 복제하지 않습니다.
     역할별 재질(키)만 미리 만들어 두면 첫 클릭부터 shareMat 적중 → 텍스처 업로드 0장 */
  ARTBOARD.forEach(a => jobs.push(() => {
    artboardMaterial(a.hex, a.rough);
    artboardMaterial(a.hex, a.rough, { role: 'toneTop' });
    artboardMaterial(a.hex, a.rough, { role: 'toneLow' });
  }));
  jobs.push(() => { ceilMaterial(); });
  TONE_SLAT.forEach(v => { const s = SLAT.find(x => x.v === v); if (s) jobs.push(() => { linePerfSet(s.hex, s.grain, false); linePerfSet(s.hex, s.grain, true); }); });
  SLAT.forEach(s => jobs.push(() => { slatSet(s.hex, s.grain); }));
  FLOOR.forEach(f => jobs.push(() => { woodSet(f.hex, f.grain, 5, 7); }));
  jobs.push(() => { ceilSkinSet(); });
  jobs.push(() => { floorAoTexture(); });
  const next = () => {
    if (!jobs.length) return;
    /* 드래그·시점 이동·규격 조작 중에는 예열을 멈춥니다 — 첫 드래그가 텍스처 생성에 막혀
       '살짝씩 딜레이'가 생기던 것을 없앴습니다 (2026-12-21) */
    if (document.hidden || userBusy()){ setTimeout(next, 600); return; }
    const job = jobs.shift();
    try { job(); } catch (e) {}
    if (!jobs.length) return;
    if (isEmbedView()){ setTimeout(next, 320); return; }
    if (typeof requestIdleCallback === 'function') requestIdleCallback(next, { timeout: 2500 });
    else setTimeout(next, 260);
  };
  /* 임베드(케어센터 3D)는 첫 화면 페이드인이 끝난 뒤로 예열을 미룹니다 — 로딩 직후
     다른 색·소재 텍스처를 만들며 메인 스레드를 붙잡지 않게 (2026-12-30).
     임베드 예열 간격은 setTimeout 으로 띄워 한 번에 이어 돌지 않고 끊어서 처리합니다. */
  const embed = isEmbedView();
  setTimeout(() => {
    if (typeof requestIdleCallback === 'function') requestIdleCallback(next, { timeout: embed ? 4000 : 2500 });
    else setTimeout(next, embed ? 420 : 260);
  }, embed ? 4200 : 1200);
}
/* ---- 시점별 셰이더 프로그램 예열 (2026-12-29) ----
   처음 외관·문·위·컷어웨이·내부를 열 때는 그 시점에서만 보이는 재질(도어 유리·외벽 알판·치수선 등)의
   셰이더가 처음 컴파일돼 첫 전환에서 한 번 툭 튈 수 있었습니다(실측: 문 +5 · 위 +6 프로그램).
   첫 프레임 뒤 유휴 시간에 다섯 시점을 한 태스크 안에서 렌더해 두고 한 번에 원래 시점으로 되돌립니다
   — 브라우저가 그리기 전에 끝나므로 화면은 그대로, 어느 시점을 눌러도 첫 전환부터 바로 열립니다. */
let viewWarmDone = false;
function warmViewPrograms(){
  if (viewWarmDone || !renderer || !scene || !camera || !booth) return;
  if (typeof renderer.render !== 'function') return;
  viewWarmDone = true;
  const homeView = state.view;
  const homeCam = { ...cam };
  const homeTarget = { ...camTarget };
  const wasAnim = camAnim;
  const info = window.__cfgViewWarmInfo = { before: renderer.info.programs.length, steps: [], err: null };
  try {
    ['exterior', 'door', 'top', 'cut', 'interior'].forEach(name => {
      if (name === homeView) return;
      setView(name, true);
      /* 카메라 위치·화각을 그 시점으로 먼저 옮기고(가시성 판정이 camera.position 기준) 한 프레임 렌더 */
      updateCameraState();
      camera.fov = cam.fov; camera.updateProjectionMatrix();
      applyViewState();
      renderer.shadowMap.needsUpdate = true;     // 그림자(depth) 프로그램도 함께 예열
      renderer.render(scene, camera);
      /* 바닥 반사 패스는 톤매핑 없는 별도 셰이더를 쒬니다 — 그 시점에서 보이는 재질의 반사용 프로그램도 함께 예열 */
      try { renderReflection(); } catch (_) {}
      info.steps.push(name + ':' + renderer.info.programs.length);
    });
    /* 02 스타일 트림 변형(02 투톤·03 시그니처)은 숨은 그룹이라 첫 선택 때만 셰이더·텍스처를 새로 올립니다
       — 여기서 한 번 보여 줘 렌더해 두면 첫 탭부터 바로 바뀝니다 */
    const homeTone = state.tone;
    ['art', 'slat'].forEach(t => {
      if (t === homeTone) return;
      state.tone = t;
      restyleInPlace();
      renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
      try { renderReflection(); } catch (_) {}
      info.steps.push('tone:' + t + ':' + renderer.info.programs.length);
    });
    state.tone = homeTone;
    restyleInPlace();
  } catch (e){ info.err = String(e && e.stack || e); }
  /* 원래 시점·카메라로 복원 — 이 태스크 안에서 끝나므로 화면에는 원래 시점만 그려집니다 */
  try {
    setView(homeView, true);
    Object.assign(cam, homeCam);
    Object.assign(camTarget, homeTarget);
    camAnim = wasAnim;
    updateCameraState();
    camera.fov = cam.fov; camera.updateProjectionMatrix();
    applyViewState();
    shadowDirty = true;
    invalidate(2);
  } catch (e){}
  window.__cfgViewWarm = true;
}
function scheduleViewWarm(tries){
  /* 임베드(케어센터 3D)는 시점 5종 예열 렌더가 첫 화면 표시·로딩 완료 처리와 겹치지 않게 뒤로 미룹니다 (2026-12-30). */
  setTimeout(() => {
    if (viewWarmDone) return;
    if (document.hidden || userBusy()){ if ((tries || 0) < 8) scheduleViewWarm((tries || 0) + 1); return; }
    try { warmViewPrograms(); } catch (e){}
  }, (isEmbedView() && !tries) ? 5000 : 1100);
}
function aspectFactor(){
  const a = camera.aspect;
  /* 세로로 아주 긴 스테이지(아이패드 세로 820 — 480×1120)에서는 1/a 가 2.3 까지 커져
     부스가 화면 위쪽에 작게 떠 보였습니다. 폰 세로(0.59)까지는 그대로 두고 그 위만 1.72 로 묶습니다. */
  return a >= 1 ? 1 : Math.min(1.72, Math.pow(1/a, 0.86));
}
function slatWallOfDoor(){ return 'back'; }
function doorCenterX(){ return -(doorX0Of() + doorWidthM()/2); }
function interiorSetup(){
  /* 문 쪽에 서서 타공판 벽을 바라보는 구도 — 타공판이 옆벽이면 그 벽을 향해 돕니다. */
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const hs = heightPreviewScale();
  const ty = 1.31 * hs;          // 눈높이 아래를 살짝 내려다보는 타깃
  const phi = 1.472;
  const slat = state.slatPos || 'back';
  if (slat === 'back'){
    const tz = -(D/2 - 0.06);    // 라인타공 벽면 살짝 앞
    const camZ = D/2 - 0.26;     // 문 쪽에 선 카메라
    const r = Math.max(0.6, (camZ - tz) / Math.sin(phi));
    return { theta: 0.0, phi, r, ty, tx: 0, tz, fov: isSmall() ? 78 : 70 };
  }
  const side = slat === 'left' ? -1 : 1;
  const tx = side * (W/2 - 0.12);                  // 타공판 벽면 가운데를 조준
  const dx = -side * (0.72 * (W/2) + (W/2 - 0.12)); // 반대쪽 뒤 코너에 서서
  const dz = -(D/2 - 0.35);
  const dy = 0.46;
  const r = Math.hypot(dx, dz, dy);
  return { theta: Math.atan2(dx, dz), phi: Math.acos(dy / r), r, ty: 1.14 * hs, tx, tz: 0, fov: isSmall() ? 84 : 76 };
}
/* 시점 중심에서 방 안을 벗어나지 않는 최대 반경 */
function maxInsideR(theta, phi, tx, ty, tz){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const hs = heightPreviewScale();
  const dir = new THREE.Vector3(
    Math.sin(theta) * Math.sin(phi),
    Math.cos(phi),
    Math.cos(theta) * Math.sin(phi)
  );
  const lo = { x: -W/2 + 0.13, y: 0.24 * hs, z: -D/2 + 0.13 };
  const hi = { x: W/2 - 0.13, y: inTallWorld() - 0.15 * hs, z: D/2 - 0.13 };
  const t0 = { x: tx, y: ty, z: tz };
  let tmax = Infinity;
  ['x','y','z'].forEach(ax => {
    const dv = dir[ax];
    if (Math.abs(dv) < 1e-5) return;
    const tv = dv > 0 ? (hi[ax] - t0[ax]) / dv : (lo[ax] - t0[ax]) / dv;
    if (tv > 0) tmax = Math.min(tmax, tv);
  });
  return isFinite(tmax) ? Math.max(0.35, tmax - 0.05) : 2.4;
}
function viewSettings(name){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const hs = heightPreviewScale();   // 낮은 층고 미리보기 — 시점 목표 높이도 부스 비율만큼 낮춥니다
  const S = Math.hypot(W, D) * 0.94;
  /* 전체화면에서도 부스 전체가 잘림 없이 기본 — 세로 폰은 0.80(부스가 화면을 적당히 채우고 줌아웃 여유도 남김),
     가로 PC 전체화면은 0.86. 그래도 귀퉁이가 가장자리 6% 안에 들도록 boothAutoFit 이 마저 맞춘다.
     (기존 0.74 는 폰 전체화면에서 귀퉁이가 잘리고, 줌아웃 여유도 0이었다 — 2026-12-28) */
  const fsFocus = (fsOn && camera) ? (camera.aspect >= 1.45 ? 0.86 : (camera.aspect < 1 ? 0.80 : 0.9)) : 1;
  const base = (S * 2.7 + 1.4) * aspectFactor() * (isSmall() ? 0.93 : 1) * fsFocus;
  const dx = doorCenterX();
  switch (name){
    case 'cut':      return labCutView(W, D);
    case 'interior': return labInteriorView(W, D);
    /* 문 뷰 — 하단 칩 바(도크)가 부스 아래를 가리지 않게 목표를 살짝 낮춰 부스를 화면 위로 올리고,
       거리를 조금 더 잡아 위·아래 여유를 확보합니다 (2026-12-27) */
    case 'door':     return { theta: 0.0, phi: 1.445, r: base * 0.97, ty: 0.66 * hs, tx: dx, tz: 0, fov: 30 };
    case 'top':      return { theta: 0.45, phi: 0.20, r: base * 0.98, ty: 0.35 * hs, tx: 0, tz: 0, fov: 36 };
    default:         return { theta: 0.62, phi: 1.13, r: base * 1.0, ty: 0.92 * hs, tx: 0, tz: 0, fov: 38 };
  }
}
/* ---- 빠른 시점 프리셋: 클릭 한 번으로 정면 외관 · 내부 코너 · 라인타공 면 · 천장 조명 ---- */
function quickViewSettings(id){
  if (!camera) return null;
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const topY = H + SKIN;              // 천장 구조층까지 포함한 전체 높이
  switch (id){
    case 'front': {
      /* 문이 있는 정면을 정통으로, 살짝 위에서 내려다보는 외관 컷 */
      const fov = 34;
      const half = fov * Math.PI / 360;
      const ty = topY * 0.5;
      const rv = Math.max((topY - ty + 0.34) / Math.tan(half), (ty + 0.28) / Math.tan(half));
      const rh = (W / 2 + 0.30) / (Math.tan(half) * camera.aspect);
      return { view: 'exterior', theta: 0, phi: 1.53, r: Math.max(rv, rh) * 1.30,
               ty, tx: 0, tz: 0, fov };
    }
    case 'doorin': {
      /* 부스 안 뒤 코너에서 문 쪽을 바라보는 컷 — 안쪽 방음도어(플러스·댁 블)·
         문 위 아트보드 마감·문 면 상·하단 몰딩을 한 화면에 보여줍니다. */
      const tx = doorCenterX() * 0.55, ty = 1.04, tz = D/2 - 0.04;
      const cx = (doorCenterX() > 0 ? -1 : 1) * (W/2 - 0.30);
      const cy = H * 0.60, cz = -(D/2 - 0.30);
      const dx = cx - tx, dy = cy - ty, dz = cz - tz;
      const r = Math.hypot(dx, dy, dz);
      return { view: 'interior', theta: Math.atan2(dx, dz), phi: Math.acos(dy / r), r,
               ty, tx, tz, fov: isSmall() ? 70 : 62 };
    }
    case 'corner': {
      /* 문 쪽 코너 바깥에서 두 벽을 걷어 내고 방 안을 통째로 들여다보는 구도.
         라인타공 벽이 가려지지 않도록 타공판 반대쪽 코너에서 봅니다. */
      const side = (state.slatPos === 'left') ? 1 : -1;
      const cx = side * (W / 2 + Math.max(1.05, W * 0.50));
      const cy = H * 0.81;
      const cz = D / 2 + Math.max(1.25, D * 0.55);
      const tx = 0, ty = H * 0.5, tz = 0;
      const dx = cx - tx, dy = cy - ty, dz = cz - tz;
      const r = Math.hypot(dx, dy, dz);
      /* 세로로 긴 화면에서는 같은 거리에서 화각을 넓혀 좌우가 잘리지 않게 합니다 */
      const af = camera.aspect < 1 ? Math.pow(1 / camera.aspect, 0.5) : 1;
      const fov = Math.min(86, Math.max(40, 52 * af));
      return { view: 'interior', theta: Math.atan2(dx, dz), phi: Math.acos(dy / r), r, ty, tx, tz, fov };
    }
    case 'slat': {
      /* 1면 라인타공 벽을 마주 보는 기존 내부 구도 그대로 */
      return Object.assign({ view: 'interior' }, interiorSetup());
    }
    case 'acoustic': {
      /* 룸 어쿠스틱 — 앞벽을 걷은 3/4 컷에서 부스 안을 비스듬히 담아
         코너 베이스트랩·뒷벽 디퓨저·천장 클라우드가 한 화면에 보이게 합니다. */
      const S = Math.hypot(W, D) * 0.94;
      const r = (S * 2.7 + 1.4) * aspectFactor() * (isSmall() ? 0.86 : 0.92);
      return { view: 'cut', theta: -0.52, phi: 1.33, r, ty: 1.06, tx: 0, tz: -0.08,
               fov: isSmall() ? 44 : 36 };
    }
    case 'ceiling': {
      /* 등기구가 있는 천장을 아래에서 올려다보는 컷 — 천장 선과 등기구가 화면 위쪽에 모입니다 */
      const a = parts.lightAnchor;
      const tx = a ? a.x : 0, tz = a ? a.z : 0, ty = H - 0.40;
      const cx = tx * 0.35, cy = H * 0.78, cz = D / 2 - Math.max(0.25, D * 0.12);
      const dx = cx - tx, dy = cy - ty, dz = cz - tz;
      const r = Math.hypot(dx, dy, dz);
      return { view: 'interior', theta: Math.atan2(dx, dz), phi: Math.acos(dy / r), r, ty, tx, tz,
               fov: isSmall() ? 86 : 78 };
    }
  }
  return null;
}
function syncQuickViews(){
  const qv = $('#quickViews');
  if (!qv) return;
  qv.style.display = (state.view === 'photo' || state.view === 'photo-out') ? 'none' : 'flex';
  qv.querySelectorAll('button[data-qv]').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.qv === quickView ? 'true' : 'false');
  });
}
function applyQuickView(id, immediate = false){
  const v = quickViewSettings(id);
  if (!v) return;
  setView(v.view);            // 모드·벽 가시성·조명은 기존 로직으로 맞추고 카메라만 프리셋으로 옮깁니다
  quickView = id;
  camTarget.theta = v.theta; camTarget.phi = v.phi; camTarget.r = v.r;
  camTarget.ty = v.ty; camTarget.tx = v.tx || 0; camTarget.tz = v.tz || 0;
  camFovBase = v.fov; camTarget.fov = v.fov;
  if (immediate){ Object.assign(cam, camTarget); camAnim = 0; settleViewTransition(); }
  else startCamTween(460, 'out');
  syncQuickViews();
  _fitSig = fitSigNow();
}
/* ---- 실사 보기: 실제 시공 사진(interior-academy.jpg) 기반 실시간 컬러 체인저 ---- */
const photoCache = { ready: false, loading: false, w: 1500, h: 1125, orig: null, cov: null };
function photoHexToRgb(hex){
  const n = parseInt(String(hex || '#D8C6A6').replace('#',''), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
const photoWinImgs = {};
/* 클린 화이트 전용 타공판 오버레이 — 실제 화이트 라인타공 시공 사진(clean-white.jpg)의
   홈줄 단면을 측량해 4배 슈퍼샘플링으로 다시 합성한 에셋 (AI 생성 아님) */
const WHITE_SLATS = {
  'slat_nocob': 'assets/slat-nocob-white.webp?v=5',
  'side_left':  'assets/side-slat-white-left.webp?v=5',
  'side_right': 'assets/side-slat-white-right.webp?v=5'
};
/* 화이트 타공판은 에셋 자체가 실사 화이트 도장면이므로, 선택한 도장 색만 곱해 톤을 맞춘다 */
const WHITE_SLAT_REF = [240, 239, 234];   // 화이트(#F0EFEA) 기준값 — 밝은 쪽을 1.0으로 두어 하이라이트가 날아가지 않게
/* 실사 모드 중앙등 색온도 — 사진 전체가 그 조명으로 비치는 톤으로 보정하고,
   천장 등기구(확산판)는 조명 자체의 색으로 바꿔 준다 */
const PHOTO_LED = {
  '4000': { mul: [1.028, 1.004, 0.938], fix: [255, 248, 231] },   // 주백색 — 따뜻한 아이보리
  '6500': { mul: [0.893, 0.980, 1.145], fix: [228, 242, 255] }    // 주광색 — 시원한 쿨화이트
};
/* 실사 화면에서 표면이 갖는 밝기는 renderPhotoStage 의 픽셀 루프가 직접 계산하고,
   몰딩 띠(drawPhotoBands)는 화면에 이미 그려진 이웃 표면 밝기를 기준으로 삼습니다. */
function preloadPhotoWins(){
  const map = {
    '600x800': 'assets/win-600.png?v=9',
    '800x800': 'assets/win-800.png?v=8',
    '1200x800': 'assets/win-1200.png?v=8',
    'double1200': 'assets/win-double.png?v=9',
    'rail_ceiling': 'assets/ceiling-rail.png?v=9',
    'slat_nocob': 'assets/slat-nocob.png?v=4',
    'side_left': 'assets/side-slat-left.webp?v=1',
    'side_right': 'assets/side-slat-right.webp?v=1',
    'back_art': 'assets/back-artboard.png?v=2',
    'back_600x800': 'assets/win-600x800-back.png?v=4',
    'back_800x800': 'assets/win-800x800-back.png?v=4',
    'back_1200x800': 'assets/win-1200x800-back.png?v=4',
    'back_double1200': 'assets/win-double-back.png?v=5',
    'ceiling_clean': 'assets/ceiling-clean.webp?v=1',
    'side_light_left': 'assets/side-light-left.webp?v=1',
    'side_light_right': 'assets/side-light-right.webp?v=1',
    'side_rail_left': 'assets/side-rail-left.webp?v=2',
    'side_rail_right': 'assets/side-rail-right.webp?v=2',
    'glow_back_rail': 'assets/wallglow-back-rail.png?v=2'
  };
  const dataTargets = {
    'slat_nocob': 'nocobOrig',
    'side_left': 'sideLeftOrig',
    'side_right': 'sideRightOrig',
    'back_art': 'backArtOrig',
    'ceiling_clean': 'ceilCleanOrig'
  };
  Object.keys(map).forEach(k => {
    const im = new Image();
    im.crossOrigin = 'anonymous';
    im.onload = () => {
      if (dataTargets[k] && im.naturalWidth){
        const c = document.createElement('canvas');
        c.width = photoCache.w; c.height = photoCache.h;
        const cx = c.getContext('2d', { willReadFrequently: true });
        cx.drawImage(im, 0, 0, photoCache.w, photoCache.h);
        photoCache[dataTargets[k]] = cx.getImageData(0, 0, photoCache.w, photoCache.h).data;
      }
      schedulePhotoRender();
    };
    im.src = map[k];
    photoWinImgs[k] = im;
  });
  /* 클린 화이트용 타공판은 오버레이 이미지 교체만으로 쓰기 위해 따로 읽어 둡니다 */
  Object.keys(WHITE_SLATS).forEach(k => {
    const im = new Image();
    im.crossOrigin = 'anonymous';
    im.onload = () => schedulePhotoRender();
    im.src = WHITE_SLATS[k];
    photoWinImgs['white_' + k] = im;
  });
}
function initPhotoCache(cb){
  if (photoCache.ready) return cb();
  if (photoCache.loading) return;
  photoCache.loading = true;
  preloadPhotoWins();
  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.onload = () => {
    const W = photoCache.w, H = photoCache.h;
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, W, H);
    photoCache.orig = ctx.getImageData(0, 0, W, H).data;

    /* 영역별 커버리지를 따로 뽑아 경계를 흐리게(페더링) — 픽셀 계단 없이 색이 얹힙니다 */
    const REGIONS = {
      /* 영역 경계는 사진의 실제 접합선을 실측한 값입니다 (1500×1125 기준).
         후면 벽은 x 564~962 · 위 405 · 아래 740 — 예전 값(396/750)은 실제 접합선보다
         9px씩 안쪽이라, 벽 위·아래 9px이 천장색·타공판색으로 칠해져 띠처럼 떠 보였습니다.
         좌·우 모서리는 사진의 이음 홈(564→572 / 962)을 경계로 잡고, 바닥선도 실측 기울기대로
         다시 그었습니다 — 예전 바닥 오른쪽 끝(1451,1125)은 실제 바닥선보다 19px 위라
         오른벽 아래에 마루색 띠가 남았습니다. */
      art:   [[[0,0],[1,0],[0.641333,0.3600],[0.376000,0.3600]],
              [[0,0],[0.376000,0.3600],[0.381333,0.657778],[0.100000,1],[0,1]]],   // 천장 + 좌벽
      back:  [[[0.376000,0.3600],[0.641333,0.3600],[0.641333,0.657778],[0.381333,0.657778]]],  // 정면 뒷벽
      floor: [[[0.376000,0.657778],[0.641333,0.657778],[0.950667,1],[0.100000,1]]],           // 강화마루
      right: [[[1,0],[0.641333,0.3600],[0.641333,0.657778],[0.950667,1],[1,1]]]            // 우벽
    };
    const EXCL = [
      [[0.4520,0.1129],[0.5880,0.1129],[0.5660,0.2222],[0.4747,0.2222]],  // 중앙 LED등
      [[0.5340,0.6089],[0.5447,0.6089],[0.5447,0.6338],[0.5340,0.6338]]   // 뒷벽 콘센트
    ];
    /* 상단 몰딩 띠 — 천장과 만나는 모서리를 따라 도는 나무 띠입니다.
       interior-academy-clean.jpg(1500×1125) 실측: 띠의 따뜻한 색(R-B) 구간을 세로줄마다 재면
       옆벽 대각 띠는 앞(160px) 세로 30px → 모서리(540px) 15px, 뒷벽 가로 띠는 10px입니다.
       띠의 중심선은 옆벽 구간에서 y = 0.892x - 104.4(좌) · y = -0.806x + 1165(우)로 곧게
       떨어지는 실측 직선이라, 표도 그 직선 위에 두고 좌·우 모서리(566 · 962)에 꼭짓점을
       하나씩 넣었습니다 — 예전 표는 모서리보다 26px 앞(540 · 960)에서 먼저 꺾여, 그 사이를
       비스듬한 계단으로 메우느라 모서리에 노치가 생겼습니다. */
    const TOP_BAND = [
      [80, -33, 16], [160, 38, 16], [240, 110, 15], [320, 181, 13.5], [400, 252, 11.5],
      [480, 324, 9.5], [540, 377, 7.5], [566, 399, 5],
      [620, 400, 5], [720, 399.5, 5], [840, 399.5, 5], [900, 398.5, 5],
      [940, 397.5, 6], [962, 395, 6],
      [1020, 343, 15], [1080, 295, 16], [1140, 246, 16.5], [1200, 198, 16.5],
      [1260, 149, 16], [1320, 101, 15], [1380, 53, 14], [1450, -4, 13]
    ];
    /* 하단 걸레받이 띠 — 바닥과 벽이 만나는 접합선(경계)을 따라 도는 얇은 나무 띠입니다.
       실측: 후면 띠는 접합선 아래 740~748px, 앞쪽으로 가면 2~3px로 얇아집니다. */
    const SKIRT_BAND = [
      [140, 1125, 2.5], [300, 987, 3], [450, 848, 3.5], [564, 744, 4.5],
      [760, 744, 4.5], [962, 744, 4.5], [1150, 891, 3.5], [1300, 1009, 3], [1460, 1127, 2.5]
    ];
    /* 표를 세로줄(x) 단위의 위·아래 경계로 펼칩니다. 위는 3px 넉넉히 덮고 아래는 1px만 —
       아래로 더 내려가면 타공판의 세로줄이 띠 끝에 비칩니다. 가장자리는 1px만 부드럽게.
       표의 x 범위 밖은 '띠 없음'으로 두어, 부분 띠(좌·우벽 대각선)가 반대쪽까지 늘어나지 않게 합니다. */
    const bandSpans = (table) => {
      const top = new Float32Array(W).fill(1e9), bot = new Float32Array(W).fill(-1e9);
      const x0 = table[0][0], x1 = table[table.length - 1][0];
      let k = 0;
      for (let x = 0; x < W; x++){
        while (k < table.length - 2 && x > table[k + 1][0]) k++;
        const a = table[k], b = table[k + 1];
        const t = Math.max(0, Math.min(1, (x - a[0]) / Math.max(1, b[0] - a[0])));
        const c = a[1] + (b[1] - a[1]) * t;
        const h = a[2] + (b[2] - a[2]) * t;
        /* 띠 경계는 실측값 그대로 — 위아래 1px만 넉넉해 가장자리 계단을 막습니다 */
        if (x >= x0 && x <= x1){ top[x] = c - h - 1; bot[x] = c + h + 1; }
      }
      return { top, bot };
    };
    const buildBandCov = (spans) => {
      const raw = document.createElement('canvas'); raw.width = W; raw.height = H;
      const rx = raw.getContext('2d', { willReadFrequently: true });
      rx.fillStyle = '#fff';
      for (let x = 0; x < W; x++){
        const t = Math.max(0, spans.top[x]), b = Math.min(H, spans.bot[x]);
        if (b > t) rx.fillRect(x, t, 1, b - t);
      }
      const bl = document.createElement('canvas'); bl.width = W; bl.height = H;
      const bx = bl.getContext('2d', { willReadFrequently: true });
      bx.filter = 'blur(0.7px)';
      bx.drawImage(raw, 0, 0);
      const d = bx.getImageData(0, 0, W, H).data;
      const cov = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) cov[i] = d[i * 4];
      return { cov, top: spans.top, bot: spans.bot };
    };
    const trace = (x, pts) => {
      x.beginPath();
      pts.forEach(([px, py], i) => i ? x.lineTo(px * W, py * H) : x.moveTo(px * W, py * H));
      x.closePath();
    };
    const buildCov = (polys, excl = true, blur = 1) => {
      const raw = document.createElement('canvas'); raw.width = W; raw.height = H;
      const rx = raw.getContext('2d', { willReadFrequently: true });
      rx.fillStyle = '#fff';
      polys.forEach(pts => { trace(rx, pts); rx.fill(); });
      if (excl){
        rx.fillStyle = '#000';
        EXCL.forEach(pts => { trace(rx, pts); rx.fill(); });
      }
      const bl = document.createElement('canvas'); bl.width = W; bl.height = H;
      const bx = bl.getContext('2d', { willReadFrequently: true });
      bx.filter = `blur(${blur}px)`;
      bx.drawImage(raw, 0, 0);
      const d = bx.getImageData(0, 0, W, H).data;
      const cov = new Uint8Array(W * H);
      for (let i = 0; i < W * H; i++) cov[i] = d[i * 4];
      return cov;
    };
    photoCache.bandTop = buildBandCov(bandSpans(TOP_BAND));
    photoCache.bandSkirt = buildBandCov(bandSpans(SKIRT_BAND));
    photoCache.cov = {
      art: buildCov(REGIONS.art),
      back: buildCov(REGIONS.back),
      backFull: buildCov(REGIONS.back, false),
      floor: buildCov(REGIONS.floor),
      right: buildCov(REGIONS.right)
    };
    /* 중앙등(천장 확산판) 마스크 — 천장 영역의 밝은 픽셀만 부드럽게 */
    const lm = new Uint8Array(W * H);
    const limY = Math.floor(H * 0.34);
    for (let y = 0; y < limY; y++){
      for (let x = 0; x < W; x++){
        const i = y * W + x, p = i * 4;
        const l = (0.299 * photoCache.orig[p] + 0.587 * photoCache.orig[p + 1] + 0.114 * photoCache.orig[p + 2]) / 255;
        const k = Math.min(1, Math.max(0, (l - 0.80) / 0.16));
        lm[i] = Math.round(k * 255);
      }
    }
    photoCache.ledMask = lm;
    /* COB 매립등 2구 — 사진에서 실측한 위치(656,387 · 867,386), 알갱이 지름 ≈ 19×6px.
       아트보드가 블랙·진그레이면 이 발광부가 도장색에 덮혀 조명알이 통째로 사라집니다.
       발광부만 따로 마스크로 뽑아 두고 픽셀 루프에서 사진 밝기대로 되돌립니다. */
    const COB_LAMPS = [[656.5, 387.0], [867.0, 386.0]];
    const cm = new Float32Array(W * H);
    COB_LAMPS.forEach(([cx, cy]) => {
      for (let dy = -6; dy <= 6; dy++){
        for (let dx = -15; dx <= 15; dx++){
          const x = Math.round(cx + dx), y = Math.round(cy + dy);
          if (x < 0 || x >= W || y < 0 || y >= H) continue;
          const i = y * W + x, p = i * 4;
          const l = (0.299 * photoCache.orig[p] + 0.587 * photoCache.orig[p + 1] + 0.114 * photoCache.orig[p + 2]) / 255;
          const k = Math.min(1, Math.max(0, (l - 0.55) / 0.30));
          if (k > cm[i]) cm[i] = k;
        }
      }
    });
    photoCache.cobMask = cm;
    photoCache.ready = true;
    photoCache.loading = false;
    cb();
  };
  img.src = 'assets/interior-academy-clean.jpg?v=5';
}
/* 상·하단 몰딩 띠(후면·좌우벽 천장 모서리 / 바닥 걸레받이) — 사진에 찍힌 나무 띠 자리에
   선택된 몰딩 색을 다시 입힙니다. 측벽 타공판·조명·시창 오버레이가 띠 위를 덮기 때문에
   픽셀 루프가 아니라 모든 오버레이를 그린 뒤 마지막에 한 번 더 얹습니다.
   띠의 밝기는 원본 사진이 아니라 **화면에 이미 그려진 바로 옆 표면의 밝기**에서 출발합니다:
   이웃 표면 밝기 ÷ 그 표면의 반사율 = 이 자리의 조명, 여기에 몰딩 색의 반사율과 사진 속
   띠의 명암비(±10%)만 곱합니다. 그래서 화이트 벽에서는 띠가 벽과 같이 밝고, 블랙 벽에서는
   같이 어두워 — 어떤 색에서도 띠만 다른 색으로 떠 보이지 않습니다. */
function drawPhotoBands(ctx, W, H){
  const top = photoCache.bandTop, skirt = photoCache.bandSkirt;
  if (!top || !skirt || !photoCache.orig) return;
  const img = ctx.getImageData(0, 0, W, H).data;   // 오버레이까지 끝난 화면
  const src = photoCache.orig;
  const mRgb = photoHexToRgb(moldingPick().hex);
  const lumOf = (c) => Math.max(1, 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]);
  /* 화이트 아트보드·화이트 타공판은 화면 기준색(246·240)으로 그려져 hex보다 밝게 앉습니다 */
  const aRef = state.artboard === 'white' ? 246 : lumOf(photoHexToRgb(pick(ARTBOARD, state.artboard).hex));
  const whiteSlatNow = state.slat === 'white' || state.slat === 'whitewash';
  const sRef = whiteSlatNow ? 236 : lumOf(photoHexToRgb(pick(SLAT, state.slat).hex));
  /* 중앙 LED 색온도는 벽·천장과 같은 방식으로 띠에도 걸어 줍니다 — 주광색에서 벽은 차갑게
     뜨는데 몰딩만 크림색으로 남으면 그게 바로 '다른 색 띠'가 됩니다. */
  const led = PHOTO_LED[state.ledTemp] || PHOTO_LED['4000'];
  const emit = (x, y, g, a) => {
    const p = (y * W + x) * 4;
    const lw = 0.28 + 0.72 * Math.min(1, g * (mRgb[0] + mRgb[1] + mRgb[2]) / 765);
    img[p]     = img[p]     * (1 - a) + Math.min(255, mRgb[0] * g * (1 + (led.mul[0] - 1) * lw)) * a;
    img[p + 1] = img[p + 1] * (1 - a) + Math.min(255, mRgb[1] * g * (1 + (led.mul[1] - 1) * lw)) * a;
    img[p + 2] = img[p + 2] * (1 - a) + Math.min(255, mRgb[2] * g * (1 + (led.mul[2] - 1) * lw)) * a;
  };
  const paintBand = (band, albedo) => {
    const t0s = new Int32Array(W), b0s = new Int32Array(W), refs = new Float32Array(W);
    /* 1단계: 세로줄별 '바로 옆 표면'의 화면 밝기 — 띠 위 4~18px 구간의 중앙값.
       띠 바로 위만 보면 조명알·빛번짐 같은 작은 발광점이 그대로 섞이므로,
       폭을 넓히고 중앙값을 써서 '그 자리의 조명'만 읽습니다. */
    const colVals = [];
    for (let x = 0; x < W; x++){
      t0s[x] = Math.max(0, Math.round(band.top[x]));
      b0s[x] = Math.min(H - 1, Math.round(band.bot[x]));
      const t0 = t0s[x], b0 = b0s[x];
      if (b0 <= t0) continue;
      /* 화면(오버레이까지 끝난 상태)에서 '바로 옆 표면'을 읽습니다 */
      const neigh = (buf) => {
        colVals.length = 0;
        for (let dy = 4; dy <= 18; dy++){
          const yy = t0 - dy;
          if (yy < 0) continue;
          const p = (yy * W + x) * 4;
          colVals.push(0.299 * buf[p] + 0.587 * buf[p + 1] + 0.114 * buf[p + 2]);
        }
        if (!colVals.length){
          for (let dy = 4; dy <= 12; dy++){
            const yy = b0 + dy;
            if (yy >= H) continue;
            const p = (yy * W + x) * 4;
            colVals.push(0.299 * buf[p] + 0.587 * buf[p + 1] + 0.114 * buf[p + 2]);
          }
        }
        if (!colVals.length) return 0;
        colVals.sort((a, b) => a - b);
        return colVals[Math.floor(colVals.length * 0.6)];
      };
      refs[x] = neigh(img);
    }
    /* 2단계: 이웃 열의 중앙값으로 조명 배율을 구합니다 — 타공판 세로줄 같은 잡색이
       띠에 그대로 세로줄로 옮겨가지 않도록, 조명은 주변 폭에서 천천히 변하는 값만 씁니다.
       80백분위만 쓰면 조명알·LED 같은 작은 발광점이 띠 바로 위에 있을 때 그 값이 그대로
       들어와 띠만 네모나게 밝아지므로, 중앙값의 1.45배를 상한으로 잠깁니다. */
    const ks = new Float32Array(W);
    const win = [];
    for (let x = 0; x < W; x++){
      win.length = 0;
      for (let dx = -10; dx <= 10; dx++){
        const xx = x + dx;
        if (xx < 0 || xx >= W || !refs[xx]) continue;
        win.push(refs[xx]);
      }
      if (!win.length) continue;
      win.sort((a, b) => a - b);
      /* 타공판처럼 세로줄이 있는 벽은 평균이 골을 따라 내려가므로, 조명은 위쪽 20% 값을 씁니다 */
      const p80 = win[Math.min(win.length - 1, Math.floor(win.length * 0.8))];
      const med = win[Math.floor(win.length * 0.5)];
      const ord = Math.min(p80, med * 1.45);
      const alb = typeof albedo === 'function' ? albedo(x) : albedo;
      let k = ord / Math.max(1, alb);
      if (k < 0.15) k = 0.15; else if (k > 1.9) k = 1.9;
      ks[x] = k;
    }
    /* 3단계: 띠 안쪽을 몰딩 색으로 — 띠는 도장면이지만, 사진 속 띠의 세로 단면(윗면 하이라이트·
       밑 그늘·모서리 맞땀)을 한 행씩 그대로 읽어 세로줄 평균 대비 비율로 옮깁니다.
       가로 방향으로만 조금 풀어 주어 결·잡음은 지우고, 세로 경계는 1px 그대로 둡니다 —
       양방향으로 풀면 띠 가장자리가 번져 에어브러시로 칠한 때처럼 보입니다. */
    const prof = [];
    const rowLum = (x, y) => {
      let s = 0, c = 0;
      for (let dx = -3; dx <= 3; dx++){
        const xx = x + dx; if (xx < 0 || xx >= W) continue;
        const p = (y * W + xx) * 4;
        s += 0.299 * src[p] + 0.587 * src[p + 1] + 0.114 * src[p + 2]; c++;
      }
      return s / Math.max(1, c);
    };
    /* 띠 안쪽의 상대밝기를 먼저 한 장에 담고(0~1×120), 가로로만 2칸 풀어 줍니다 —
       세로 경계(몰딩 윗면·밑 그늘)는 1px 그대로 두고, 모서리처럼 앞 세로줄과
       단면이 바뀌는 자리의 세로 이음매만 부드럽게 이어 줍니다. */
    const sh = new Uint8Array(W * H);
    for (let x = 0; x < W; x++){
      const t0 = t0s[x], b0 = b0s[x], k = ks[x];
      if (b0 <= t0 || !k) continue;
      const n = b0 - t0 + 1;
      prof.length = 0;
      let sum = 0;
      for (let y = t0; y <= b0; y++){
        const v = rowLum(x, y);
        prof.push(v); sum += v;
      }
      const meanL = Math.max(10, sum / n);
      for (let j = 0; j < n; j++){
        let shape = Math.pow(prof[j] / meanL, 0.9);
        if (shape < 0.62) shape = 0.62; else if (shape > 1.22) shape = 1.22;
        sh[(t0 + j) * W + x] = Math.round(shape * 120);
      }
    }
    for (let x = 0; x < W; x++){
      const t0 = t0s[x], b0 = b0s[x], k = ks[x];
      if (b0 <= t0 || !k) continue;
      for (let y = t0; y <= b0; y++){
        const i = y * W + x;
        const covA = band.cov[i];
        if (!covA) continue;
        let acc = 0, cnt = 0;
        for (let dx = -2; dx <= 2; dx++){
          const xx = x + dx;
          if (xx < 0 || xx >= W) continue;
          if (dx && !band.cov[i + dx]) continue;   // 띠 밖 천장·벽 색은 섞지 않음
          const v = sh[i + dx];
          if (!v) continue;
          acc += v; cnt++;
        }
        if (!cnt) continue;
        emit(x, y, k * (acc / cnt) / 120, covA / 255);
      }
    }
  };
  /* 상단 띠의 이웃은 천장(아트보드), 걸레받이의 이웃은 벽 — 후면 구간은 타공판 반사율 */
  paintBand(top, aRef);
  paintBand(skirt, (x) => (x > 564 && x < 962 ? sRef : aRef));
  ctx.putImageData(new ImageData(img, W, H), 0, 0);
}
function drawPhotoCeilingLight(ctx, W, H){
  /* 천장 조명: 후면 타공판이면 사진 원본의 COB 2구를 그대로 쓰고,
     옆벽 타공판이면 후면 COB를 지운 천장 패치 위에 그 벽 천장용 조명을 얹습니다 */
  const pos = state.slatPos || 'back';
  const rail = state.light === 'rail';
  if (pos === 'back'){
    if (!rail) return;                       // COB 2구는 원본 사진에 이미 있습니다
    const bar = photoWinImgs.rail_ceiling;
    if (bar && bar.complete && bar.naturalWidth) ctx.drawImage(bar, 0, 0, W, H);
    const g = photoWinImgs.glow_back_rail;
    if (g && g.complete && g.naturalWidth){
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = 0.62;
      ctx.drawImage(g, 0, 0, W, H);
      ctx.restore();
    }
    return;
  }
  const im = photoWinImgs[`side_${rail ? 'rail' : 'light'}_${pos}`];
  if (im && im.complete && im.naturalWidth) ctx.drawImage(im, 0, 0, W, H);
}
const photoWinTint = {};
/* 창틀(몰딩) 색 자동 매칭 — 사진 속 창틀은 거의 같은 밝은 회백색이라 그 색만 골라 몰딩 색으로 입힙니다 */
function tintedWindowImage(im, winVal, pos){
  const mold = moldingPick();
  if (mold.v === 'white') return im;
  const key = `${winVal}|${pos}|${mold.v}`;
  if (photoWinTint[key]) return photoWinTint[key];
  try {
    const c = document.createElement('canvas');
    c.width = im.naturalWidth; c.height = im.naturalHeight;
    const cx = c.getContext('2d', { willReadFrequently: true });
    cx.drawImage(im, 0, 0);
    const id = cx.getImageData(0, 0, c.width, c.height);
    const d = id.data;
    const t = photoHexToRgb(mold.hex);
    for (let p = 0; p < d.length; p += 4){
      if (d[p+3] < 40) continue;
      const r = d[p], g = d[p+1], b = d[p+2];
      /* 창틀 톤(밝고 무채색에 가까운 픽셀)만 골라 몰딩 색을 곱합니다 */
      if (r > 205 && g > 200 && b > 190 && Math.abs(r - g) < 16 && Math.abs(g - b) < 16){
        const lum = (0.299*r + 0.587*g + 0.114*b) / 246;
        d[p]   = Math.min(255, t[0] * lum);
        d[p+1] = Math.min(255, t[1] * lum);
        d[p+2] = Math.min(255, t[2] * lum);
      }
    }
    cx.putImageData(id, 0, 0);
    photoWinTint[key] = c;
    return c;
  } catch (e){ return im; }
}
function drawPhotoWindow(ctx, W, H, winVal){
  if (!winVal || winVal === 'none') return;
  /* 시창 위치: 좌측은 오른쪽 벽용 원본을 좌우 반대로, 후면은 후면 벽용으로 미리 만든 이미지를 썺니다 */
  const pos = state.winPos || 'left';
  const im = photoWinImgs[pos === 'back' ? `back_${winVal}` : winVal];
  if (!im || !im.complete || !im.naturalWidth) return;
  const src = tintedWindowImage(im, winVal, pos);
  ctx.save();
  if (winVal === 'double1200') ctx.filter = 'drop-shadow(-4px 4px 6px rgba(0,0,0,0.28))';
  else ctx.filter = 'drop-shadow(-2px 2px 3px rgba(0,0,0,0.14))';
  if (pos === 'left'){
    ctx.translate(W, 0);
    ctx.scale(-1, 1);
  }
  ctx.drawImage(src, 0, 0, W, H);
  ctx.restore();
}
/* 에셋이 여러 장 동시에 로드될 때 매번 150만 픽셀을 다시 그리지 않도록 프레임당 1회로 합칩니다 */
let photoRenderQueued = false;
function schedulePhotoRender(){
  if (photoRenderQueued) return;
  photoRenderQueued = true;
  requestAnimationFrame(() => {
    photoRenderQueued = false;
    if (state.view === 'photo') renderPhotoStage();
  });
}
function renderPhotoStage(){
  const cvs = $('#photoStage');
  if (!cvs) return;
  initPhotoCache(() => {
    const W = photoCache.w, H = photoCache.h;
    if (cvs.width !== W || cvs.height !== H){ cvs.width = W; cvs.height = H; }
    const ctx = cvs.getContext('2d');
    const out = ctx.createImageData(W, H);
    const dst = out.data;
    const src = photoCache.orig;
    /* 클린 화이트(화이트·화이트워시 타공판)일 때는 우드색을 뺀 화이트 리컬러링 오버레이로 교체 */
    const slatPos = state.slatPos || 'back';
    const whiteSlat = state.slat === 'white' || state.slat === 'whitewash';
    const slatKey = (k) => whiteSlat && photoWinImgs['white_' + k] && photoWinImgs['white_' + k].complete ? photoWinImgs['white_' + k] : photoWinImgs[k];
    const srcNocob = slatKey('slat_nocob'), srcSideL = slatKey('side_left'), srcSideR = slatKey('side_right');
    const toData = (im) => {
      if (!im || !im.complete || !im.naturalWidth) return null;
      const c = document.createElement('canvas');
      c.width = photoCache.w; c.height = photoCache.h;
      const cx = c.getContext('2d', { willReadFrequently: true });
      cx.drawImage(im, 0, 0, photoCache.w, photoCache.h);
      return cx.getImageData(0, 0, photoCache.w, photoCache.h).data;
    };
    /* nocob 패치: 레일등일 때는 원본 COB 지우기 + 타공판 다시 얹기,
       매립등 + 클린 화이트일 때는 후면 타공판을 화이트로만 다시 얹는다 */
    const noIndirectLight = (state.light === 'rail');
    const nocob = (noIndirectLight || whiteSlat) ? toData(srcNocob) : null;
    const sideL = (slatPos === 'left') ? toData(srcSideL) : null;
    const sideR = (slatPos === 'right') ? toData(srcSideR) : null;
    const backArt = (slatPos !== 'back' && photoCache.backArtOrig) ? photoCache.backArtOrig : null;
    /* 후면 COB 2구를 쓰지 않는 조합에서는 천장에서 그 구멍·빛혼적을 지운 패치를 먼저 씌웁니다 */
    const ceilClean = ((slatPos !== 'back' || noIndirectLight) && photoCache.ceilCleanOrig) ? photoCache.ceilCleanOrig : null;
    const cA = photoCache.cov.art, cB = (backArt ? photoCache.cov.backFull : photoCache.cov.back), cF = photoCache.cov.floor, cR = photoCache.cov.right;

    const aRgb = photoHexToRgb(pick(ARTBOARD, state.artboard).hex);
    const aRgbL = Math.max(1, 0.299 * aRgb[0] + 0.587 * aRgb[1] + 0.114 * aRgb[2]);
    const isWhiteArt = state.artboard === 'white';
    const sRgb = photoHexToRgb(pick(SLAT, state.slat).hex);
    const fRgb = photoHexToRgb(pick(FLOOR, state.floor).hex);
    const isPine = state.floor === 'pine';
    const ledT = PHOTO_LED[state.ledTemp] || PHOTO_LED['4000'];
    const ledMask = photoCache.ledMask;
    /* COB 매립등은 레일등·측면 타공판 조합에서 천장 패치로 지워지므로 그때는 쓰지 않습니다 */
    const cobM = (slatPos === 'back' && !noIndirectLight) ? photoCache.cobMask : null;
    const n = W * H;

    for (let i = 0, p = 0; i < n; i++, p += 4){
      const wA = cA[i], wB = cB[i], wF = cF[i], wR = cR[i];
      if (!(wA | wB | wF | wR)){
        dst[p] = src[p]; dst[p+1] = src[p+1]; dst[p+2] = src[p+2]; dst[p+3] = 255;
        continue;
      }
      const sr = src[p], sg = src[p+1], sb = src[p+2];
      let tr = 0, tg = 0, tb = 0, tw = 0;
      let wArt = 0, wSlat = 0, wFloor = 0;

      /* 천장 + 좌벽 (아트보드 / 라인타공 오버레이가 있으면 그 픽셀은 라인타공) */
      if (wA){
        let r = sr, g = sg, b = sb, k = 0;
        if (sideL){ const a = sideL[p+3]; if (a){ k = a / 255; r = r*(1-k) + sideL[p]*k; g = g*(1-k) + sideL[p+1]*k; b = b*(1-k) + sideL[p+2]*k; } }
        if (ceilClean){ const a = ceilClean[p+3]; if (a){ const kc = a / 255; r = r*(1-kc) + ceilClean[p]*kc; g = g*(1-kc) + ceilClean[p+1]*kc; b = b*(1-kc) + ceilClean[p+2]*kc; } }
        wArt += wA * (1-k); wSlat += wA * k;
        tr += wA*r; tg += wA*g; tb += wA*b; tw += wA;
      }
      /* 우벽 */
      if (wR){
        let r = sr, g = sg, b = sb, k = 0;
        if (sideR){ const a = sideR[p+3]; if (a){ k = a / 255; r = r*(1-k) + sideR[p]*k; g = g*(1-k) + sideR[p+1]*k; b = b*(1-k) + sideR[p+2]*k; } }
        wArt += wR * (1-k); wSlat += wR * k;
        tr += wR*r; tg += wR*g; tb += wR*b; tw += wR;
      }
      /* 정면 뒷벽 (기본 라인타공 / 아트보드 오버레이 / 레일등용 COB 제거 패치) */
      if (wB){
        let r = sr, g = sg, b = sb, kA = 0;
        if (backArt){
          const a = backArt[p+3];
          if (a){ kA = a / 255; r = r*(1-kA) + backArt[p]*kA; g = g*(1-kA) + backArt[p+1]*kA; b = b*(1-kA) + backArt[p+2]*kA; }
        } else if (nocob){
          const a = nocob[p+3];
          if (a){ const k = a / 255; r = r*(1-k) + nocob[p]*k; g = g*(1-k) + nocob[p+1]*k; b = b*(1-k) + nocob[p+2]*k; }
        }
        wArt += wB * kA; wSlat += wB * (1-kA);
        tr += wB*r; tg += wB*g; tb += wB*b; tw += wB;
      }
      /* 바닥 */
      if (wF){
        wFloor += wF;
        tr += wF*sr; tg += wF*sg; tb += wF*sb; tw += wF;
      }

      if (tw > 0){ tr /= tw; tg /= tw; tb /= tw; }
      wArt /= 255; wSlat /= 255; wFloor /= 255;
      const nw = wArt + wSlat + wFloor || 1;
      wArt /= nw; wSlat /= nw; wFloor /= nw;

      const lum = (0.299 * tr + 0.587 * tg + 0.114 * tb) / 255;
      let orr = 0, og = 0, ob = 0;

      if (wArt > 0.002){
        if (isWhiteArt){
          /* 화이트 아트보드: 255로 날아가면 몰딩·모서리 경계가 도드라지고 펠트 질감이 사라집니다.
             밝은 쪽을 부드럽게 눌러(하이라이트 롤오프) 최대 246 부근에서 멈추고,
             이음선·그늘은 눈에 보일 만큼만 남깁니다. */
          const tt = Math.min(1, Math.max(0, lum / 0.80));
          const t = 1 - Math.pow(1 - tt, 1.8);
          const wb = 0.72 + 0.30 * t;
          orr += wArt * 246 * wb; og += wArt * 243 * wb; ob += wArt * 233 * wb;
        } else {
          /* 아트보드: 기본 사진 밝기(~0.68)를 기준으로 목표 색상 입히기 (질감·조명 보존).
             블랙·진그레이처럼 어두운 색은 곱셈만 하면 최대 1.42배에서 잘려, 천장의 조명 웅덩이와
             양쪽 벽에 떨어지는 빛·이음선 음영이 모두 같은 어둡기로 뭉개집니다.
             어두운 색일수록 상대 조도를 감마로 펴서(밝은 곳은 더 밝게, 어두운 곳은 더 어둡게)
             사진에 실제로 찍힌 조명과 그림자가 도장면 위에서도 살아나게 합니다. */
          const dark = Math.min(1, Math.max(0, (110 - aRgbL) / 70));   // 0: 밝은 색 ~ 1: 블랙
          const gain = Math.min(1.42 + 1.15 * dark,
                                Math.pow(Math.max(0.001, lum) / 0.68, 1 + 0.9 * dark));
          orr += wArt * aRgb[0] * gain; og += wArt * aRgb[1] * gain; ob += wArt * aRgb[2] * gain;
        }
      }
      if (wSlat > 0.002){
        /* 화이트·화이트워시: 실사 화이트 타공판 원본을 그대로 쓰고 도장 색만 곱한다 */
        if (whiteSlat){
          /* 화이트 타공판 실사 자산이 덮은 면은 그대로 쓰고 도장 색만 곱합니다.
             자산 밖(벽 옆면·윗면 등 사진에 갈색 나무로 찍힌 자리)은 색을 살리지 않고
             같은 도장 색으로 다시 칠합니다 — 안 그러면 흰 타공판에 갈색 테두리가 남습니다. */
          const mx = Math.max(tr, tg, tb), mn = Math.min(tr, tg, tb);
          const sat = mx > 6 ? (mx - mn) / mx : 0;
          if (sat > 0.12){
            const gn = Math.min(1.40, lum / 0.55);
            orr += wSlat * sRgb[0] * gn;
            og  += wSlat * sRgb[1] * gn;
            ob  += wSlat * sRgb[2] * gn;
          } else {
            orr += wSlat * tr * (sRgb[0] / WHITE_SLAT_REF[0]);
            og  += wSlat * tg * (sRgb[1] / WHITE_SLAT_REF[1]);
            ob  += wSlat * tb * (sRgb[2] / WHITE_SLAT_REF[2]);
          }
        } else if (lum < 0.15){
          /* 라인타공: 아주 어두운 틈새(lum < 0.15)만 남기고 나무 살·모서리면은 톤 변경
             (예전 0.28은 벽의 옆면·윗면까지 사진의 갈색을 그대로 남겨 흰색 타공판에
              갈색 테두리가 생겼습니다) */
          orr += wSlat * tr; og += wSlat * tg; ob += wSlat * tb;
        } else {
          const gain = Math.min(1.45, lum / 0.52);
          orr += wSlat * (tr * 0.22 + sRgb[0] * gain * 0.78);
          og  += wSlat * (tg * 0.22 + sRgb[1] * gain * 0.78);
          ob  += wSlat * (tb * 0.22 + sRgb[2] * gain * 0.78);
        }
      }
      if (wFloor > 0.002){
        if (!isPine){
          orr += wFloor * tr; og += wFloor * tg; ob += wFloor * tb;
        } else {
          const gain = Math.min(1.45, lum / 0.55);
          orr += wFloor * (tr * 0.18 + fRgb[0] * gain * 0.82);
          og  += wFloor * (tg * 0.18 + fRgb[1] * gain * 0.82);
          ob  += wFloor * (tb * 0.18 + fRgb[2] * gain * 0.82);
        }
      }
      /* 상·하단 몰딩 띠는 모든 오버레이를 그린 뒤 drawPhotoBands 에서 한 번에 입힙니다 */
      /* 중앙 LED 색온도 — 실내 전체가 그 조명으로 비치는 톤 (밝은 면일수록 영향이 큼) */
      if (ledT){
        const lw = 0.28 + 0.72 * lum;
        orr *= 1 + (ledT.mul[0] - 1) * lw;
        og  *= 1 + (ledT.mul[1] - 1) * lw;
        ob  *= 1 + (ledT.mul[2] - 1) * lw;
        if (ledMask){
          const mk = ledMask[i];
          if (mk){
            const k = (mk / 255) * 0.62;
            orr = orr * (1 - k) + ledT.fix[0] * k;
            og  = og  * (1 - k) + ledT.fix[1] * k;
            ob  = ob  * (1 - k) + ledT.fix[2] * k;
          }
        }
      }
      /* COB 조명알 — 발광면이라 표면 도장색과 무관하게 항상 켜져 있습니다.
         마스크는 사진의 발광부만 1.0 으로 잡고 가장자리는 부드럽게 잠깁니다. */
      if (cobM){
        const m = cobM[i];
        if (m > 0.004 && ledT){
          orr = orr * (1 - m) + ledT.fix[0] * m;
          og  = og  * (1 - m) + ledT.fix[1] * m;
          ob  = ob  * (1 - m) + ledT.fix[2] * m;
        }
      }
      dst[p]   = orr > 255 ? 255 : orr;
      dst[p+1] = og > 255 ? 255 : og;
      dst[p+2] = ob > 255 ? 255 : ob;
      dst[p+3] = 255;
    }
    ctx.putImageData(out, 0, 0);
    drawPhotoCeilingLight(ctx, W, H);
    drawPhotoWindow(ctx, W, H, state.window);
    drawPhotoBands(ctx, W, H);
  });
}

/* 실사 외부: 촬영본은 문이 왼쪽 구석, 경첩도 왼쪽에 찍힌 좌경첩 사진입니다.
   문 위치는 사진 전체를 좌우 반전해 맞추고, 경첩은 문짝만 따로 반전한 사진
   (exterior-clean-hg.jpg)으로 맞춥니다.
   - 문 좌측 + 좌경첩 = 원본 그대로
   - 문 좌측 + 우경첩 = 문짝만 반전한 사진
   - 문 우측 + 우경첩 = 원본을 좌우 반전
   - 문 우측 + 좌경첩 = 문짝만 반전한 사진을 좌우 반전 */
const PHOTO_OUT_SRC = 'assets/exterior-clean.jpg?v=20261124b';
const PHOTO_OUT_SRC_HG = 'assets/exterior-clean-hg.jpg?v=20261124b';
/* 실사 외부 우측 벽에 원근에 맞춰 미리 합성해 둔 시창 오버레이 — 사진과 같은 1448×1086 */
const PHOTO_OUT_WIN = {
  '600x800':  'assets/exterior-win-600.png?v=20261124b',
  '800x800':  'assets/exterior-win-800.png?v=20261124b',
  '1200x800': 'assets/exterior-win-1200.png?v=20261124b',
  'double1200':'assets/exterior-win-double.png?v=20261124b'
};
let photoOutHgPreload = null;
function preloadPhotoOutHg(){
  if (!PHOTO_MODE_ENABLED) return;   // 3D 단독 모드에서는 실사 외부 사진을 미리 받지 않습니다
  if (!photoOutHgPreload) photoOutHgPreload = new Image();
  if (!photoOutHgPreload.src) photoOutHgPreload.src = PHOTO_OUT_SRC_HG;
}
function syncPhotoOutHinge(){
  /* 3D 단독 모드 — 실사 화면을 쓰지 않으므로 외부 사진 src 를 붙이지 않습니다 (고객용 configurator.js 와 동일) */
  if (!PHOTO_MODE_ENABLED) return;
  const po = $('#photoOutStage');
  if (!po) return;
  po.style.transformOrigin = 'center center';
  /* 문이 오른쪽 구석이면 사진 전체를 좌우 반전(가운데는 경첩 방향으로 보정) */
  const doorFlip = state.door === 'right' || (state.door === 'center' && state.hinge === 'right');
  /* 사진 속 경첩이 화면 어느 쪽을 향할지 = 경첩 방향과 전체 반전이 엇갈릴 때 문짝 사진을 바꿔 쓴다 */
  const useHg = (state.hinge === 'right') !== doorFlip;
  const src = useHg ? PHOTO_OUT_SRC_HG : PHOTO_OUT_SRC;
  if (po.getAttribute('src') !== src) po.setAttribute('src', src);
  po.style.transform = doorFlip ? 'scaleX(-1)' : 'none';
  /* 시창 — 사진에 보이는 측면 벽에만 합성합니다.
     문이 좌측 구석이면 우측 벽이 보이고, 사진이 반전되면(문 우측 구석) 좌측 벽이 보입니다. */
  const pw = $('#photoOutWin');
  if (pw){
    const visibleWall = doorFlip ? 'left' : 'right';
    const want = state.window !== 'none' && PHOTO_OUT_WIN[state.window] && state.view === 'photo-out';
    const on = !!want && (state.winPos || 'left') === visibleWall;
    pw.style.transformOrigin = 'center center';
    pw.style.transform = doorFlip ? 'scaleX(-1)' : 'none';
    if (on){
      const wsrc = PHOTO_OUT_WIN[state.window];
      if (pw.getAttribute('src') !== wsrc) pw.setAttribute('src', wsrc);
      pw.hidden = false; pw.style.display = 'block';
    } else {
      pw.hidden = true; pw.style.display = 'none';
    }
  }
}
function setView(name, force = false){
  noteInteract();    /* 2027-01-02 — 시점 변경도 유휴 모션을 깨워 4초 타이머를 되감습니다 */
  /* 3D 단독 모드 — 실사 뷰 요청(토글·저장값·링크)은 조용히 3D 외관으로 돌린다 */
  if (!PHOTO_MODE_ENABLED && (name === 'photo' || name === 'photo-out')) name = 'exterior';
  const prevView = state.view;
  state.view = name;
  quickView = '';
  syncQuickViews();
  const isPhotoIn = name === 'photo';
  const isPhotoOut = name === 'photo-out';
  const isAnyPhoto = isPhotoIn || isPhotoOut;
  const activeMode = isAnyPhoto ? 'photo' : '3d';
  document.querySelectorAll('#modeSwitch button').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === activeMode ? 'true' : 'false'));
  document.querySelectorAll('#subViews button').forEach(b => {
    b.style.display = b.dataset.group === activeMode ? '' : 'none';
    b.setAttribute('aria-pressed', b.dataset.view === name ? 'true' : 'false');
  });
  const ps = $('#photoStage');
  const po = $('#photoOutStage');
  /* 실사 모드에서는 3D 캔버스를 완전히 가려 전체화면(contain) 여백으로 3D가 비치지 않게 합니다 */
  const stageEl = $('#stage');
  if (stageEl) stageEl.classList.toggle('photo-mode', isAnyPhoto);
  if (ps) { ps.hidden = !isPhotoIn; ps.style.display = isPhotoIn ? 'block' : 'none'; }
  if (po) { po.hidden = !isPhotoOut; po.style.display = isPhotoOut ? 'block' : 'none'; }
  if (isPhotoOut){ preloadPhotoOutHg(); syncPhotoOutHinge(); }
  syncPhotoOutHinge();
  const hs = $('#hsLayer');
  if (hs) hs.style.display = isAnyPhoto ? 'none' : '';
  ['doorToggle', 'hsToggle', 'resetView', 'dimToggle'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = isAnyPhoto ? 'none' : '';
  });
  const vw = document.querySelector('.views-wrap');
  /* 자리 계산은 CSS 가 맡습니다 (PC 58px · 모바일 8px). 실사 모드만 살짝 내립니다. */
  if (vw){
    if (isAnyPhoto) vw.style.bottom = '16px';
    else vw.style.removeProperty('bottom');
  }
  const hint = document.querySelector('.stage-foot .hint');
  if (hint) hint.style.display = isAnyPhoto ? 'none' : '';
  if (isPhotoIn){
    renderPhotoStage();
    return;
  }
  if (isPhotoOut) return;
  const v = viewSettings(name);
  camTarget.theta = v.theta; camTarget.phi = v.phi; camTarget.r = v.r;
  camTarget.ty = v.ty; camFovBase = v.fov; camTarget.fov = v.fov; camTarget.tx = v.tx || 0; camTarget.tz = v.tz || 0;
  /* 2026-12-28 — 시점 버튼(컷어웨이·위 등)으로 바꿀 때도 부스가 화면 밖으로 잘리지 않게 자동 맞춤.
     (기존에는 fitCamera 만 boothAutoFit 을 해서, 시점을 직접 바꾸면 좁은 화면에서 양옆이 잘렸다) */
  if (name !== 'interior' && camera){
    camTarget.r = clampR(v.r);
    const fit = boothAutoFit(camTarget.r, camTarget);
    if (fit.r > camTarget.r){
      camTarget.r = fit.r;
      if (fit.fov && fit.fov > camTarget.fov){ camFovBase = fit.fov; camTarget.fov = fit.fov; }
    }
  }
  const openNow = (name === 'cut' || name === 'interior');
  const openPrev = (prevView === 'cut' || prevView === 'interior');
  if (force || !camera){
    Object.assign(cam, camTarget);
    camAnim = 0;
    applyViewState();                 // lightMix·viewTween 도 여기서 정리됩니다
  } else {
    /* 2026-12-29 — 시점 전환 '깜빡 0 · 딜레이 0'
       · 짧은 easeOut 트윈(0.28~0.43초) — 탭 즉시 출발하고 부드럽게 정착
       · 열린 시점(컷어웨이·내부) 클리핑은 즉시, 닫힌 시점(외관·문·위)은 카메라가 도착할 때 닫아
         전환 첫 프레임에 벽이 통째로 튀어 바뀌던 현상을 없앱니다
       · 조명(안/밖)은 트윈 동안 0↔1 블렌드로 이어 번쩍임 없이 */
    const fromLight = lightMix;
    const toLight = openNow ? 1 : 0;
    startCamTween(viewTweenDur(), 'out');
    if (openNow || !openPrev){
      viewTween = null;
      applyViewState();
    } else {
      /* 열린 시점 → 닫힌 시점: 지금의 클리핑·조명을 도착까지 그대로 유지 */
      viewTween = { to: name };
    }
    if (fromLight !== toLight){
      lightAnim = { from: fromLight, to: toLight };
      lightMix = fromLight;
      applyViewLighting();
    } else {
      lightAnim = null;
    }
  }
  /* 벽 가시성·조명이 바뀌었으니 그림자도 다시 계산 */
  shadowDirty = true;
  invalidate(2);
  _fitSig = fitSigNow();   /* 이 시점·화면비 기준 카메라 자리는 바로잡았음 — 이후 옵션 클릭 rebuild 는 카메라를 건드리지 않습니다 */
  shareUrlSoon();          // 시점도 공유 항목입니다
}
/* 시점 전환 트윈이 도중에 끊길 때(드래그·핀치 시작) — 열린 클리핑·조명 블렌드를 목표 시점 기준으로 마무리 */
function settleViewTransition(){
  if (viewTween){ viewTween = null; applyViewState(); shadowDirty = true; }
  else if (lightAnim){
    lightAnim = null;
    lightMix = (state.view === 'interior' || state.view === 'cut') ? 1 : 0;
    applyViewLighting();
  }
}
/* 도어 유리 농도 — 바깥 시점에서는 반사를 줄이고 투명하게 */
function setDoorGlassClear(on){
  const op = on ? 0.13 : 0.30;
  const env = on ? 0.70 : 1.60;
  const walk = g => {
    if (!g) return;
    g.traverse(o => {
      if (!o.userData || !o.userData.doorGlass || !o.material) return;
      o.material.opacity = op;
      o.material.envMapIntensity = env;
    });
  };
  walk(parts.doorWall);
  walk(parts.innerDoor);
}
/* 2026-12-30 — fitCamera 는 '부스 규격·등급·시점·화면비·빠른시점·배치모드'가 바뀔 때만
   카메라를 다시 맞춥니다. 색·조명·창호 같은 옵션 클릭으로 rebuild() 가 돌 때마다
   프리셋 거리로 스냅되던(옵션 누르면 화면이 튀고 이어서 확 당겨지던) 문제 제거. */
let _fitSig = '';
function fitSigNow(){
  return [state.w, state.d, state.model, state.view, quickView || '', lab.edit ? 1 : 0,
          camera ? (camera.aspect || 1).toFixed(3) : '1'].join('|');
}
function fitCamera(immediate){
  if (!camera) return;
  const sig = fitSigNow();
  if (sig === _fitSig) return;            /* 규격·시점·화면비 그대로 — 사용자가 잡은 카메라 자리 보존 */
  _fitSig = sig;
  const qv = quickView ? quickViewSettings(quickView) : null;
  const v = qv || (lab.edit ? labPlaceViewSpec() : viewSettings(state.view));
  /* 세로로 긴 화면에서 r 이 커져도 배경 벽 안쪽으로만 — '내부' 시점은 문 밖 프리셋 거리 유지 */
  let vr = (state.view === 'interior') ? v.r : clampR(v.r);
  camTarget.r = vr;
  camTarget.ty = v.ty;
  camTarget.tx = v.tx || 0;
  camTarget.tz = v.tz || 0;
  camFovBase = v.fov;
  camTarget.fov = v.fov;
  if (qv){
    /* 규격이 바뀌어도 빠른 시점의 구도는 그대로 유지 */
    camTarget.theta = v.theta;
    camTarget.phi = v.phi;
  } else {
    camTarget.theta = cam.theta;
    camTarget.phi = cam.phi;
  }
  /* 규격 키우기·등급 변경으로 부스가 커졌을 때 화면 밖으로 잘리지 않게 — 필요할 때만 물러납니다
     (2026-12-19 정식 반영). 다 들어오면 아무것도 하지 않으므로 기본 구도는 그대로입니다. */
  if (!qv && state.view !== 'interior'){
    const fit = boothAutoFit(vr, camTarget);
    if (fit.r > vr){
      vr = fit.r;
      camTarget.r = vr;
      if (fit.fov && fit.fov > camTarget.fov){ camFovBase = fit.fov; camTarget.fov = fit.fov; }
    }
  }
  if (immediate){
    cam.r = vr; cam.ty = v.ty; cam.tx = camTarget.tx; cam.tz = camTarget.tz; cam.fov = camTarget.fov;
    if (qv){ cam.theta = v.theta; cam.phi = v.phi; }
    camAnim = 0;
    settleViewTransition();     // 전환 트윈이 끊겨도 열린 클리핑·조명이 목표 시점으로 마감되게
  } else {
    /* 규격이 바뀌면 거리·높이만 살짝 — 각도는 그대로 두고 짧게 미끄러집니다.
       2026-12-29 — 바뀔 게 없으면 트윈도 시작하지 않습니다(문·창호 옵션 클릭마다 0.5초짜리
       빈 트윈이 돌아 '딜레이'처럼 느껴지던 것 제거) */
    const same = Math.abs(camTarget.r - cam.r) < 0.004 && Math.abs(camTarget.ty - cam.ty) < 0.004
      && Math.abs(camTarget.fov - cam.fov) < 0.05 && Math.abs(camTarget.tx - cam.tx) < 0.004
      && Math.abs(camTarget.tz - cam.tz) < 0.004
      && Math.abs(camShortest(cam.theta, camTarget.theta) - cam.theta) < 0.004
      && Math.abs(camTarget.phi - cam.phi) < 0.004;
    if (same){
      cam.r = camTarget.r; cam.ty = camTarget.ty; cam.tx = camTarget.tx; cam.tz = camTarget.tz; cam.fov = camTarget.fov;
    } else {
      startCamTween(520);
    }
  }
  invalidate(2);
}
function updateCameraState(){
  /* NaN·무한대 방어 — 핀치·드래그 중 값이 깨지면 빈 화면이 되어 "부스가 사라진" 것처럼 보입니다 */
  if (!isFinite(cam.theta) || !isFinite(cam.phi) || !isFinite(cam.r) || !isFinite(cam.ty) || !isFinite(cam.tx) || !isFinite(cam.tz)){
    const v = viewSettings(state.view);
    cam.theta = v.theta; cam.phi = v.phi; cam.r = clampR(v.r);
    cam.ty = v.ty; cam.tx = v.tx || 0; cam.tz = v.tz || 0; cam.fov = v.fov;
    camTarget.theta = cam.theta; camTarget.phi = cam.phi; camTarget.r = cam.r;
    camTarget.ty = cam.ty; camTarget.tx = cam.tx; camTarget.tz = cam.tz; camTarget.fov = cam.fov;
    orbitStop();
  }
  const inside = state.view === 'interior';
  const insideLike = inside || state.view === 'cut';
  const phiMin = inside ? 0.40 : 0.08;   /* 2026-12-21 — 내부 상하 회전 여유 확대 (위 0.55→0.40) */
  /* ★ 2026-12-17 — 예전 상한(내부 1.70 · 컷 1.52)은 '카메라가 목표보다 아래에서 올려다보는'
     앙각을 막아 레일등 포커스가 지붕 위에서 내려다보게 만들었습니다.
     상한을 각도가 아니라 **바닥 높이(0.30m)** 로 잡으면, 아래에서 얼마든지 올려다보면서도
     카메라가 바닥 밑으로 내려가 바닥 단면을 보는 일은 없습니다.
     거리(r)·목표높이(ty)가 트윈 중이면 도착값 기준으로 상한을 열어 두어 끊김이 없게 합니다. */
  const gy = camAnim ? camTarget.ty : cam.ty;
  const gr = camAnim ? camTarget.r : cam.r;
  const floorGuard = Math.acos(Math.max(-1, Math.min(1, (0.30 * heightPreviewScale() - gy) / Math.max(0.20, gr))));
  /* 2026-12-30 — 내부 시점은 거리(r)를 크게(부스 밖까지) 빼는 줌아웃을 허용하게 되면서,
     max(1.80, floorGuard) 로는 먼 거리에서 phi 1.80 이 바닥(0.30m) 밑으로 내려갔습니다.
     내부는 언제나 바닥 고도로 제한합니다. */
  const phiMax = inside ? Math.min(Math.PI - 0.02, floorGuard)
    : (insideLike ? Math.max(1.52, floorGuard) : 1.52);
  cam.phi = Math.max(phiMin, Math.min(phiMax, cam.phi));
  const v = cam;
  const sp = Math.sin(v.phi);
  /* 용도 전환 스윙은 cam.theta 를 건드리지 않고 이 프레임의 각도에만 더합니다 */
  const sw = swapFx.swing || 0;
  camera.position.set(
    v.tx + Math.sin(v.theta + sw) * sp * v.r,
    v.ty + Math.cos(v.phi) * v.r,
    v.tz + Math.cos(v.theta + sw) * sp * v.r
  );
  camera.lookAt(v.tx, v.ty, v.tz);
  let settling = false;
  if (Math.abs(camera.fov - cam.fov) > 0.01){
    const kf = 1 - Math.exp(-tickDt / 95);
    camera.fov += (cam.fov - camera.fov) * kf;
    if (Math.abs(camera.fov - cam.fov) < 0.1) camera.fov = cam.fov;
    camera.updateProjectionMatrix();
    settling = true;
  }
  return settling;
}
function applyViewState(){
  if (!parts.doorWall) return;
  /* 조명 fade 전환 중에 시점이 바뀌면 중간값을 붙잡지 않고 목표값으로 마감합니다 */
  if (lampFade){ applyLampSnap(lampFade.to); lampFade = null; }
  /* 시점이 바뀌면 벽 보이기를 여기서 다시 깔아 놓으므로 벽 판정 캐시를 무효화합니다 */
  _wallSig = '';
  const interior = state.view === 'interior';
  const top = state.view === 'top';
  const cut = state.view === 'cut';
  /* 최종 시점이 적용된 순간 — 전환 중이던 블렌드 표시를 모두 정리하고 조명을 최종값으로 확정 */
  viewTween = null;
  lightAnim = null;
  lightMix = (interior || cut) ? 1 : 0;
  /* 위 시점에서도 천장을 그대로 보여 줍니다 — 천장판 분할(도면 A-102)을 위에서 확인 (2026-12-21)
     2026-12-22 — 컷어웨이에서도 내부 천장·천장 프레임·프로젝트창·조명(COB/레일등)·
     중앙등을 다시 보여 줍니다(#168에서 걷어 두었던 표시 복구). 앞·옆벽만 걷는 컷어웨이 구조는
     그대로이고, 카메라가 천장 위로 올라가 내려다보는 각도(#3588: 천장 윗면이 내부를 덮던 증상)의
     가시성은 아래 labCutVisibility() 가 내부 시점과 같은 카메라 높이(H−0.02) 기준으로 판정합니다. */
  if (parts.ceiling) parts.ceiling.visible = true;
  if (parts.cap) parts.cap.visible = !top && !interior && !cut;
  if (parts.ceilFrame) parts.ceilFrame.visible = top || cut;
  if (parts.projectGroup) parts.projectGroup.visible = true;
  if (dimGroup) dimGroup.visible = top && !dimGuide.on;   // 치수 가이드가 켜졌으면 겹치지 않게 기존 위 시점 치수선은 숨김
  applyDimGuideVisibility();
  if (parts.lightGroup) parts.lightGroup.visible = true;
  if (parts.led) parts.led.visible = true;
  if (!interior && parts.walls){
    Object.keys(parts.walls).forEach(k => {
      const g = parts.walls[k];
      if (!g) return;
      g.visible = true;
      if (g.userData.outer) g.userData.outer.visible = true;
      if (g.userData.outerTrims) g.userData.outerTrims.visible = true;
    });
    if (parts.innerDoor) parts.innerDoor.visible = true;   // 바깥 보기에서는 바깥 벽에 가려집니다
  }
  if (interior) updateInteriorVisibility();
  if (state.view === 'cut') labCutVisibility();
  if (lab.group) lab.group.visible = labViewShowable();   /* 설치 불가는 반투명 경고로 보여 줍니다 */
  /* 바깥에서 볼 때(외관·문)는 도어 유리를 더 투명하게 —
     유리 너머로 내부 악기·캐릭터가 비쳐 보이게 합니다 (2026-12-04). */
  setDoorGlassClear(state.view === 'exterior' || state.view === 'door');
  /* 장면 광량(안·밖)은 applyViewLighting() 한 곳에서 — lightMix 로 전환 중에도 이어 녹입니다 */
  applyViewLighting();
  applyLowCeilFx();          /* 저층 특주 — 천장 보조등(COB 2구) 숨김, 중앙등 1구만 */
}

/* ---- 조명 2구 스위치 연출 — 실제 양은 같지 않아도 스위치처럼 따로 켜지도록 변경 ----
   · all    : 전체 ON — 중앙등 1구 + COB 2구(벽면 20cm 이격) 둘 다
   · center : 중앙등만 — COB 스위치 OFF (COB 발광·빛 웅덩이·스포트 OFF, 중앙등은 그대로)
   · cob    : COB 무드만 — 중앙등 스위치 OFF, COB 2구를 3000K 무드로 (방 전체를 어둡게 덮지 않고
              두 구에서 떨어지는 시원·따뜻한 빛 웅덩이가 살아 있게)
   광원 개수는 그대로 두고(스포트 풀) 세기·색만 바꿔 셰이더 재링크가 없습니다. */
const LAMP_MOOD_COLOR = 0xFFC98A;
/* 2027-01-01 — 꺼진 중앙등 확산판(우유빛 아크릴 면판)의 OFF 상태 색·반사·거칠기.
   종전 OFF 색 0x56534F(암밤색)은 천장에 검은 구멍으로 보였습니다. 실제 꺼진 매립등처럼
   매트 우유빛 화이트로 두고 환경 반사만 낮춥니다. */
const LED_OFF_COLOR = 0xEAE8E3, LED_OFF_ENV = 0.34, LED_OFF_ROUGH = 0.74;
/* ---- 조명 fade in/out (2026-12-27) ------------------------------------------
   조명 2구 스위치를 누를 때 0↔1 점멸 대신 0.32초 ease-in-out 으로 값만 바꿉니다.
   · 구조·재질 재생성 0 · 광원 개수 고정(스포트 풀) 그대로 → 셰이더 재링크 없음.
   · 전환이 끝나면 lampFade = null 로 rAF 체인이 스스로 멈춥니다(유휴 GPU 부하 0).
   · 전환 중 재클릭 시 지금 보이는 중간값을 그대로 from 으로 잡고 새 목표로 이어서 보간합니다. */
const LAMP_FADE_MS = 320;
let lampFade = null;

/* 지금 화면에 보이는 조명 관련 수치를 모두 읽어 스냅샷으로 */
function captureLampVisual(){
  const snap = { mats: [], glows: [], glMat: [], spots: [], lights: [] };
  const fx = parts.lampFx;
  const seenM = new Set(), seenG = new Set();
  [fx && fx.group, fx && fx.led].forEach(side => {
    if (!side) return;
    side.mats.forEach(m => {
      if (seenM.has(m)) return;
      seenM.add(m);
      snap.mats.push({ m, i: m.emissiveIntensity, c: m.emissive.getHex() });
    });
    side.glows.forEach(o => {
      const mm = o.material;
      snap.glows.push({ o, on: !!o.visible, op: mm ? mm.opacity : 0 });
      if (mm && mm.color && !seenG.has(mm)){
        seenG.add(mm);
        snap.glMat.push({ m: mm, o: mm.opacity, c: mm.color.getHex() });
      }
    });
  });
  (spotPool || []).forEach(sp => snap.spots.push({ sp, i: sp.intensity, c: sp.color.getHex() }));
  [parts.fillLight, parts.keyLight, parts.softLight, parts.hemi, parts.ceilWash].forEach(l => {
    if (l) snap.lights.push({ l, i: l.intensity, c: l.color.getHex() });
  });
  return snap;
}
const _lampCA = new THREE.Color(), _lampCB = new THREE.Color();
function _lampLerpHex(obj, a, b, e){
  _lampCA.setHex(a); _lampCB.setHex(b);
  obj.copy(_lampCA.lerp(_lampCB, e));
}
function applyLampSnap(snap){
  if (!snap) return;
  snap.mats.forEach(x => { x.m.emissiveIntensity = x.i; x.m.emissive.setHex(x.c); });
  snap.glows.forEach(x => { x.o.visible = x.on; if (x.o.material) x.o.material.opacity = x.op; });
  snap.glMat.forEach(x => { x.m.opacity = x.o; x.m.color.setHex(x.c); });
  snap.spots.forEach(x => { x.sp.intensity = x.i; x.sp.color.setHex(x.c); });
  snap.lights.forEach(x => { x.l.intensity = x.i; x.l.color.setHex(x.c); });
}
function applyLampBlend(from, to, e){
  if (!from || !to) return;
  for (let i = 0; i < to.mats.length; i++){
    const a = from.mats[i], b = to.mats[i];
    if (!a || a.m !== b.m) continue;
    b.m.emissiveIntensity = a.i + (b.i - a.i) * e;
    _lampLerpHex(b.m.emissive, a.c, b.c, e);
  }
  for (let i = 0; i < to.glows.length; i++){
    const a = from.glows[i], b = to.glows[i];
    if (!a || a.o !== b.o) continue;
    b.o.visible = a.on || b.on;     /* 꺼질 때는 opacity 가 0 이 된 뒤 마지막 스냅에서 숨김 */
    if (b.o.material) b.o.material.opacity = a.op + (b.op - a.op) * e;
  }
  for (let i = 0; i < to.glMat.length; i++){
    const a = from.glMat[i], b = to.glMat[i];
    if (!a || a.m !== b.m) continue;
    b.m.opacity = a.o + (b.o - a.o) * e;
    _lampLerpHex(b.m.color, a.c, b.c, e);
  }
  for (let i = 0; i < to.spots.length; i++){
    const a = from.spots[i], b = to.spots[i];
    if (!a || a.sp !== b.sp) continue;
    b.sp.intensity = a.i + (b.i - a.i) * e;
    _lampLerpHex(b.sp.color, a.c, b.c, e);
  }
  for (let i = 0; i < to.lights.length; i++){
    const a = from.lights[i], b = to.lights[i];
    if (!a || a.l !== b.l) continue;
    b.l.intensity = a.i + (b.i - a.i) * e;
    _lampLerpHex(b.l.color, a.c, b.c, e);
  }
}
/* 화면이 그려질 때(frameBody) 한 번 부름 — 전환 중이면 이번 프레임 값을 보간. 계속 그릴지(true) 반환 */
let lampFadeTimer = 0;
function finishLampFade(){
  if (!lampFade) return;
  applyLampSnap(lampFade.to);
  lampFade = null;
  clearTimeout(lampFadeTimer); lampFadeTimer = 0;
  shadowDirty = true;
  invalidate(2);
}
function stepLampFade(nowT){
  if (!lampFade) return false;
  const u = Math.min(1, (nowT - lampFade.t0) / lampFade.dur);
  if (u >= 1){
    applyLampSnap(lampFade.to);
    lampFade = null;
    clearTimeout(lampFadeTimer); lampFadeTimer = 0;
    shadowDirty = true;
    return false;
  }
  const e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
  applyLampBlend(lampFade.from, lampFade.to, e);
  return true;
}
function applyLampMode(opts){
  if (!scene) return;
  const animate = !!(opts && opts.animate) && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const fx = parts.lampFx || (collectLampFx(), parts.lampFx);
  const from = animate ? captureLampVisual() : null;
  const lm = lampModeNow();
  const cobOn = lm !== 'center';        // 보조등 스위치 — COB 2구(또는 레일등)
  const cenOn = lm !== 'cob';           // 중앙등 스위치
  const mood = lm === 'cob';
  /* 2027-01-01 — 레일등만은 앰버 무드가 아니라 '트랙 스팟만 켜진 방' — 헤드 렌즈는 주광색 그대로 밝게,
     스팟도 풀세기로 켜서 실제 배광·바운스가 살아나게 합니다(종전 0.58배 + 앰버 → 지하실처럼 깜깜). */
  const railMood = mood && lampIsRail();
  const dress = (side, on, warm) => {
    if (!side) return;
    side.mats.forEach(m => {
      const base = m.userData._emBase != null ? m.userData._emBase : m.emissiveIntensity;
      const col = m.userData._emCol != null ? m.userData._emCol : m.emissive.getHex();
      m.emissiveIntensity = on ? (warm ? base * 0.88 : base) : 0;
      m.emissive.setHex(on && warm ? LAMP_MOOD_COLOR : col);
    });
    side.glows.forEach(o => {
      o.visible = on;
      const mm = o.material;
      if (!mm) return;
      /* 2026-12-30 — 가산 발광판(헤일로·그레이즈·바닥 웅덩이·빔·개구부 글로우)을 껐다 켤 때
         visible 만 토글하면 fade 중 내내 밝게 남았다가 마지막에 뚝 사라지는 잔상이 났습니다.
         재질 opacity 도 함께 0 ↔ 원래 세기 로 보간해 빛과 같이 사라지고 같이 켜집니다. */
      const baseOp = mm.userData._glowBase != null ? mm.userData._glowBase : (mm.userData._glowBase = mm.opacity);
      mm.opacity = on ? baseOp : 0;
      if (mm.color){
        const col0 = o.userData._glowCol != null ? o.userData._glowCol : (o.userData._glowCol = mm.color.getHex());
        mm.color.setHex(on && warm ? LAMP_MOOD_COLOR : col0);
      }
    });
  };
  dress(fx && fx.group, cobOn, mood && !railMood);
  dress(fx && fx.led, cenOn, false);

  /* 스포트라이트 — 2구 스위치와 같은 상태 (중앙등은 스포트 없이 확산광이 밝힘) */
  const base = parts.lightSpots || [];
  if (lm === 'center'){
    spotWanted = [];
  } else if (railMood){
    /* 레일등만 — 헤드 렌즈 발광은 그대로, 스팟도 풀세기·현재 색온도 그대로 켜서 배광이 살아 있게 */
    spotWanted = base.map(s => Object.assign({}, s, { intensity: s.intensity }));
  } else if (mood){
    const k = state.light === 'cob4000' ? 0.86 : 0.58;
    spotWanted = base.map(s => Object.assign({}, s, { color: LAMP_MOOD_COLOR, intensity: s.intensity * k }));
  } else {
    spotWanted = base.slice();
  }
  applySpotPool();
  applyViewLighting();
  /* 2026-12-30 — 중앙등이 꺼지는 장면(레일등만·COB 무드만)에서 확산판은 emissiveIntensity 0 이 돼도
     흰색 재질 + 환경 반사 때문에 "꺼진 네모 판"처럼 밝게 남았습니다(사각 잔상).
     2027-01-01 — OFF 확산판을 검은 구멍(0x56534F) 대신 매트 우유빛 화이트 아크릴 면판으로. */
  const ledDiff = parts.led && parts.led.userData && parts.led.userData.diff;
  if (ledDiff && ledDiff.material){
    const dm = ledDiff.material;
    if (dm.userData._ledOnCol == null) dm.userData._ledOnCol = dm.color.getHex();
    if (dm.userData._ledOnEnv == null) dm.userData._ledOnEnv = dm.envMapIntensity == null ? 1 : dm.envMapIntensity;
    if (dm.userData._ledOnRough == null) dm.userData._ledOnRough = dm.roughness;
    dm.color.setHex(cenOn ? dm.userData._ledOnCol : LED_OFF_COLOR);
    dm.envMapIntensity = cenOn ? dm.userData._ledOnEnv : LED_OFF_ENV;
    dm.roughness = cenOn ? dm.userData._ledOnRough : LED_OFF_ROUGH;
    const ledHalo = parts.led.userData && parts.led.userData.halo;
    if (ledHalo && !cenOn) ledHalo.visible = false;
  }
  shadowDirty = true;
  if (animate){
    const to = captureLampVisual();
    lampFade = { t0: performance.now(), dur: LAMP_FADE_MS, from, to };
    applyLampBlend(from, to, 0);
    /* 2026-12-30 — rAF 페이드가 어떤 이유로 끝나지 않아도(백그라운드 탭 등) 목표 상태로 반드시
       마감되도록 타이머 폴백을 같이 걸어 둠 — '한 단계 뒤처진 조명' 방지 */
    clearTimeout(lampFadeTimer);
    lampFadeTimer = setTimeout(() => { if (lampFade) finishLampFade(); }, LAMP_FADE_MS + 90);
  } else {
    lampFade = null;
    clearTimeout(lampFadeTimer); lampFadeTimer = 0;
  }
  applyLowCeilFx();
  invalidate(2);
  /* QA 훅 — 조명 스위치·스포트·발광 상태를 읽기 전용으로 (window.__cfgSpots 와 같은 용도) */
  window.__cfgLampState = () => ({
    mode: lampModeNow(), view: state.view,
    spots: (spotPool || []).map(sp => Math.round(sp.intensity * 100) / 100),
    lights: glowLights(parts.lightGroup), led: glowLights(parts.led),
    fill: parts.fillLight ? Math.round(parts.fillLight.intensity * 100) / 100 : null,
    hemi: parts.hemi ? Math.round(parts.hemi.intensity * 100) / 100 : null,
    fading: !!lampFade, fadeDur: lampFade ? lampFade.dur : 0
  });
  function glowLights(root){
    const out = { mats: [], glows: [] };
    if (root && root.traverse) root.traverse(o => {
      if (!o.isMesh || !o.material) return;
      const m = o.material;
      if (m.blending === THREE.AdditiveBlending && m.transparent){ if (!out.glows.includes(o)) out.glows.push(o); return; }
      if (m.emissive && m.userData._emBase != null && !out.mats.includes(m)) out.mats.push(m);
    });
    return {
      emOn: out.mats.filter(m => m.emissiveIntensity > 0).length + '/' + out.mats.length,
      glOn: out.glows.filter(o => o.visible).length + '/' + out.glows.length
    };
  }
}

/* 조명 기구의 발광 재질·가산 발광판을 한 번만 모아 둔다 (2구 스위치 토글이 재질을 찾지 않게) */
function collectLampFx(){
  const grab = (root) => {
    const mats = [], glows = [], seen = new Set();
    if (root && root.traverse) root.traverse(o => {
      if (!o.isMesh || !o.material) return;
      const m = o.material;
      /* 2026-12-30 — transparent 글로우는 blending 종류를 가리지 않고 모두 수집합니다.
         COB 개구부(aperture)처럼 NormalBlending 인 발광판이 빠져 껐는데도 남아 있는 잔상이 있었습니다. */
      if (m.transparent){
        if (m.userData._glowBase == null) m.userData._glowBase = m.opacity;
        o.userData._noFlash = true;      /* 가산 강조 사본(flashPart)이 글로우 평면을 복사하지 않게 */
        if (!glows.includes(o)) glows.push(o);
        return;
      }
      /* 2026-12-30 — 기본 emissiveIntensity(=1)만으로는 발전 재질인지 가려내지 못합니다
         (MeshStandardMaterial 은 emissive 가 검정(0x000000)이어도 emissiveIntensity 기본값이 1).
         emissive 색이 있는 재질만 발전 재질로 모읍니다 — 레일 트랙·바디·베젤까지 발전으로 물드는 것 방지. */
      if (m.emissive && !seen.has(m)){
        const lampish = (m.userData._emBase != null) || (m.emissiveIntensity > 0 && m.emissive.getHex() !== 0);
        if (lampish){
          seen.add(m);
          if (m.userData._emBase == null){ m.userData._emBase = m.emissiveIntensity; m.userData._emCol = m.emissive.getHex(); }
          mats.push(m);
        }
      }
    });
    return { mats, glows };
  };
  parts.lampFx = { group: grab(parts.lightGroup), led: grab(parts.led) };
  return parts.lampFx;
}

/* ---- 색온도(조명 무드) 전환 — 재질 색만 제자리에서 갈아 끼우고 0.32초 페이드 (2026-12-30) ----
   예전엔 4000↔6500 을 누를 때 rebuild() 로 부스를 통째로 다시 지어 카메라가 프리셋으로 튕겼고,
   바뀌는 색도 약해 체감이 안 났습니다. 이제 기구 발광·빛 웅덩이·스포트·실내 확산광·천장 워시의
   색과 세기만 TEMP_FX 값으로 갈아 끼웁니다 (지오·셰이더 재생성 0 · 카메라 이동 0). */
function tintLampRoot(root, emHex, glowHex){
  if (!root || !root.traverse) return;
  const seen = new Set();
  root.traverse(o => {
    if (!o.isMesh || !o.material || seen.has(o.material)) return;
    const m = o.material;
    seen.add(m);
    if (m.transparent){
      if (m.color) m.color.setHex(glowHex);
      o.userData._glowCol = glowHex;
      m.userData._glowCol = glowHex;
      return;
    }
    if (m.emissive){
      const col0 = m.userData._emCol != null ? m.userData._emCol : m.emissive.getHex();
      if (col0 !== 0 && (m.emissiveIntensity > 0 || (m.userData._emBase != null && m.userData._emBase > 0))){
        m.emissive.setHex(emHex);
        m.userData._emCol = emHex;
        if (m.userData._emBase == null) m.userData._emBase = m.emissiveIntensity;
      }
    }
  });
}
function applyLedTemp(animate){
  if (!scene) return;
  const tf = tempFx();
  if (!parts.lampFx) collectLampFx();
  const from = animate ? captureLampVisual() : null;
  /* 아직 안 보이는 캐시 변형(레일등·ㄷ자 등)도 같이 물들여 둬서 나중에 바꿔도 색이 어긋나지 않게 */
  Object.keys(_lightVariants).forEach(mode => {
    const v = _lightVariants[mode];
    if (!v) return;
    if (v.group) tintLampRoot(v.group, tf.fixture, tf.glow);
    if (v.spots) v.spots = v.spots.map(s => Object.assign({}, s, { color: tf.spot }));
  });
  if (parts.lightGroup) tintLampRoot(parts.lightGroup, tf.fixture, tf.glow);
  if (parts.led){
    tintLampRoot(parts.led, tf.led, tf.led);
    const diff = parts.led.userData && parts.led.userData.diff;
    if (diff && diff.material){
      const isPanel = parts.led.userData.plan && parts.led.userData.plan.type === 'square';
      diff.material.emissive.setHex(tf.led);
      diff.material.emissiveIntensity = tf.ledEm * (isPanel ? 0.90 : 1);
      diff.material.userData._emCol = tf.led;
      diff.material.userData._emBase = diff.material.emissiveIntensity;
    }
  }
  parts.lightSpots = (parts.lightSpots || []).map(s => Object.assign({}, s, { color: tf.spot }));
  applyLampMode();          /* 현재 2구 스위치(전체 ON/중앙등만/COB 무드만)로 발광·스포트·확산광 재적용 */
  if (animate && from){
    const to = captureLampVisual();
    lampFade = { t0: performance.now(), dur: LAMP_FADE_MS, from, to };
    applyLampBlend(from, to, 0);
    invalidate(2);
  }
  window.__cfgLedTemp = state.ledTemp;
}

/* 시점·조명 스위치에 따라 장면 광량을 한 곳에서 계산 (applyViewState · applyLampMode·전환 블렌드 공용)
   lightMix 0 = 바깥 시점(외관·문·위) · 1 = 안 시점(컷어웨이·내부). 시점 전환 트윈 동안 0↔1 로 이어 녹아
   조명이 탁 바뀌며 번쩍이던 현상을 없앱니다. */
const _vlColA = new THREE.Color(), _vlColB = new THREE.Color(), _vlWhite = new THREE.Color(0xFFFFFF);
function applyViewLighting(){
  if (!parts) return;
  const k = Math.max(0, Math.min(1, lightMix));
  const insideLike = k >= 0.5;
  const lm = lampModeNow();
  const mood = insideLike && lm === 'cob';
  /* 2027-01-01 — 레일등만(레일등·ㄷ자)은 '앰버 무드'가 아니라 '트랙 스팟만 켜진 방'입니다.
     종전엔 COB 무드와 같은 0.22배 확산광 · 3000K 앰버로 덮어 지하실처럼 깜깜했습니다 →
     레일등만일 때는 주광색 그대로의 반사광·확산광을 남깁니다(스팟 자체는 applyLampMode 가 풀세기로 켭니다). */
  const railMood = mood && lampIsRail();
  const tf = tempFx();                                   /* 4000K 아늑한 밤 · 6500K 환한 낮 */
  const mixN = (a, b) => a + (b - a) * k;      /* a = 바깥 값 · b = 안 값 */
  /* 바깥(스튜디오) 색 ↔ 안쪽 조명 무드 색을 lightMix 로 이어 녹입니다 */
  const mixC = (outHex, inHex) => _vlColA.setHex(outHex).lerp(_vlColB.setHex(inHex), k);
  /* 2026-12-30 — 레일등(천장 트랙 스팟)은 매립등보다 안쪽 확산광이 약해 어둡게 읽혔습니다.
     레일등·레일등 ㄷ자일 때는 실내 확산광·환경광을 1.46배로 올려 밝고 따뜻하게 맞춥니다. */
  const railBoost = mixN(1, (state.light === 'rail' || state.light === 'rail_u') ? 1.46 : 1);
  if (parts.fillLight){
    /* 고와트 사각등(실내 4.0㎡ 이상)은 같은 세기로 두면 큰 방이 어둡게 보여 gain 만큼 올립니다 */
    const cGain = mixN(1, centralLightPlan().gain);
    /* 중앙등이 꺼진 COB 무드에서는 확산광을 0.22 배로 — COB 두 구의 빛 웅덩이가 살아 있게.
       레일등만(railMood)은 0.62 배 — 트랙 스팟이 닿지 않는 천장·모서리에도 바운스가 남습니다. */
    const fillK = mood ? (railMood ? 0.62 : 0.22) : 1;
    parts.fillLight.intensity = mixN(TUNE.interiorFill * 0.16, TUNE.interiorFill * tf.fillK) * cGain * fillK * railBoost;
    /* 실사는 조명이 천장 가까이 있어 벽 상단이 밝고 바닥 쪽이 살짝 가라앉습니다.
       점광원을 1.05m(허리 높이)에 두면 역제곱 감쇠로 벽 상단만 어두운 띠가 졌습니다. */
    parts.fillLight.position.set(0, hpY(mixN(1.05, 1.62)), 0);
    parts.fillLight.color.copy(mixC(0xFFF5E9, railMood ? tf.fill : (mood ? LAMP_MOOD_COLOR : tf.fill)));
  }
  if (parts.keyLight){
    parts.keyLight.intensity = mixN(TUNE.key, TUNE.key * 0.55 * tf.keyK * (mood ? (railMood ? 0.88 : 0.55) : 1));
    parts.keyLight.color.copy(mixC(0xFFF8EE, tf.keyCol));
  }
  if (parts.softLight){
    parts.softLight.intensity = mixN(26, 6 * tf.softK * (mood ? (railMood ? 0.88 : 0.60) : 1));
    parts.softLight.color.copy(mixC(0xFFF6EC, tf.softCol));
  }
  if (parts.hemi){
    parts.hemi.intensity = mixN(TUNE.hemi, TUNE.hemi * 0.7 * tf.hemiK * (mood ? (railMood ? 0.88 : 0.62) : 1)) * railBoost;
    parts.hemi.color.copy(mixC(0xF2F6F8, tf.hemiCol));
  }
  if (parts.ceilWash){
    /* 바깥에서는 중립 화이트 — 안에서는 무드 색을 86% 흰색으로 빼서 천장만 주황·파랑으로 물들지 않게 */
    _vlColA.setHex(0xFFF7EF);
    _vlColB.setHex(mood && !railMood ? LAMP_MOOD_COLOR : tf.wash).lerp(_vlWhite, mood && !railMood ? 0 : 0.86);
    parts.ceilWash.color.copy(_vlColA.lerp(_vlColB, k));
    /* 중앙등이 꺼지는 COB 무드(안 시점)에서만 줄여 이어 녹입니다 */
    const cenK = (lm === 'cob') ? (1 - (railMood ? 0.30 : 0.70) * k) : 1;
    parts.ceilWash.intensity = mixN(0.31, tf.washK) * centralLightPlan().gain * cenK * (ceilWashOn ? 1 : 0);
  }
}


/* ---- 내부 보기: 카메라와 방 중심 사이를 가로막는 벽만 숨김 (360° 컷어웨이) ---- */
const _camW = new THREE.Vector3();
let _wallSig = '';      /* 벽 판정 캐시 — 카메라가 사실상 그대로면 다시 계산하지 않습니다 */
function wallSig(){
  /* 서명에 실제 카메라 좌표까지 넣습니다 — 첫 프레임 전에는 좌표가 아직 이전 값이라
     각도만으로는 판정이 한 번 어긋난 채로 굳습니다. */
  const p = camera ? camera.position : { x: 0, y: 0, z: 0 };
  return [cam.theta.toFixed(3), cam.phi.toFixed(3), cam.r.toFixed(2), cam.ty.toFixed(2), cam.tx.toFixed(2),
          p.x.toFixed(2), p.y.toFixed(2), p.z.toFixed(2)].join(',');
}
function updateInteriorVisibility(){
  const walls = parts.walls;
  if (!walls) return;
  const sig = 'in|' + wallSig();
  if (sig === _wallSig) return;
  _wallSig = sig;
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  ['front','back','left','right'].forEach(name => {
    const g = walls[name];
    if (!g) return;
    // 방 안쪽 면 기준 — 카메라가 그 벽의 실내면을 벗어나면(= 벽을 사이에 두고 바깥에 있으면) 숨김
    const inward = wallInward(name);
    const inner = wallPoint(name, 0, 0, wallDesc(name).zIn);
    const d = inward.dot(_camW.copy(camera.position).sub(inner));
    const on = d > 0.14;   // 실내면에 닿기 전에 미리 걷어 벽 속을 들여다보는 프레임이 없도록
    if (g.visible !== on) visChanged = true;
    g.visible = on;
    // 안쪽 시점에서는 바깥쪽 흰 알판·외부 몰딩을 벗겨 단면처럼 보이게 합니다
    if (g.userData.outer) g.userData.outer.visible = false;
    if (g.userData.outerTrims) g.userData.outerTrims.visible = false;
  });
  // 카메라가 천장 위로 올라가면 천장도 숨김
  // 2026-12-22 — 종전 기준(H-0.22)은 내부 카메라가 규격 변경 후 1.8m 로 올라가면 천장을 걷어
  // 조명이 허공에 뜨고 라벨 핀이 허공을 가리켰습니다. 천장 판 높이(H)를 넘을 때만 걷습니다.
  /* 2026-12-27 — 낮은 층고(?h=1750) 미리보기에서는 천장 판이 실제로 낮아진 월드 높이 기준,
     천장이 걷히면 천장등(중앙등·COB·레일등·천장판)도 같이 걷어 공중에 뜬 조명이 없게 합니다. */
  const ceilY = ceilWorldY();
  const ceilOn = camera.position.y < ceilY;
  if (parts.ceiling){
    if (parts.ceiling.visible !== ceilOn) visChanged = true;
    parts.ceiling.visible = ceilOn;
  }
  if (parts.projectGroup) parts.projectGroup.visible = ceilOn;
  if (parts.ceilFrame) parts.ceilFrame.visible = ceilOn;
  if (parts.lightGroup) parts.lightGroup.visible = ceilOn;
  if (parts.led) parts.led.visible = ceilOn;
  /* 2026-12-29 — ceilWash(방향광)는 visible 를 꺼 버리면 Three.js 셰이더의 방향광 개수(NUM_DIR_LIGHTS)
     가 달라져 모든 재질의 프로그램을 다시 링크합니다(시점 전환 '딜레이·튀는 한 프레임'의 원인).
     조명은 항상 켜 둔 채 세기로만 끕니다(applyViewLighting) — 재컴파일 0. */
  if (parts.ceilWash){
    parts.ceilWash.visible = true;
    if (ceilWashOn !== ceilOn){ ceilWashOn = ceilOn; applyViewLighting(); }
  }
  applyLowCeilFx();
  /* 2중 벽 안쪽 층(안쪽 문)은 바깥 벽과 같은 규칙 — 카메라가 문 면 안쪽에 있을 때만 보입니다.
     바깥 컷어웨이에서는 바깥 벽과 함께 걷혀 문짝만 공중에 뜼지 않습니다. */
  if (parts.innerDoor){
    const inward = wallInward('front');
    const innerP = wallPoint('front', 0, 0, wallDesc('front').zIn);
    const dd = inward.dot(_camW.copy(camera.position).sub(innerP));
    parts.innerDoor.visible = dd > 0.14;
  }
  updateAcousticVisibility();
}
/* 룸 어쿠스틱 — 벽이 걷힌 모서리의 베이스트랩은 공중에 떠 보이므로 그 모서리만 숨깁니다.
   (내부·컷어웨이 두 시점에서 모두 씁니다) */
function updateAcousticVisibility(){
  if (!parts.acoustic) return;
  const walls = parts.walls || {};
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const cx = camera ? camera.position.x : 0, cy2 = camera ? camera.position.y : 1, cz = camera ? camera.position.z : 0;
  const inside = Math.abs(cx) < W/2 - 0.02 && Math.abs(cz) < D/2 - 0.02 && cy2 > 0.02 && cy2 < inTallWorld();
  parts.acoustic.traverse(o => {
    const k = o.userData && o.userData.acCorner;
    if (!k) return;
    const w1 = walls[k[0] === 'f' ? 'front' : 'back'];
    const w2 = walls[k[1] === 'l' ? 'left' : 'right'];
    o.visible = inside || !!((w1 && w1.visible) || (w2 && w2.visible));
  });
}
/* ---- 입력 ---- */
function initControls(){
  const pointers = new Map();
  let lastDist = 0;

  stageEl.addEventListener('pointerdown', (e) => {
    noteInteract();
    dismissTouchHint();
    if (e.target.closest('.views, .stage-dock, .stage-tools, .stage-foot, .lab-place, a, button')) return;
    if (e.pointerType === 'mouse') pointers.clear();
    try { stageEl.setPointerCapture(e.pointerId); } catch (_) {}
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    dragging = true;
    dragAcc.th = 0; dragAcc.ph = 0;   // 새 제스처 — 지난 드래그의 남은 회전량은 버립니다
    camAnim = 0;
    settleViewTransition();            // 전환 트윈을 손으로 끊으면 클리핑·조명을 목표 시점으로 마무리
    orbitStop();
    if (quickView){ quickView = ''; syncQuickViews(); }
    /* 배치 모드 — 한 손가락 드래그는 카메라 대신 장비를 옮깁니다 */
    if (lab.edit && pointers.size === 1) labDragStart(e);
  });
  stageEl.addEventListener('pointermove', (e) => {
    if (!pointers.has(e.pointerId)) return;
    const prev = pointers.get(e.pointerId);
    const dx = e.clientX - prev.x, dy = e.clientY - prev.y;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (lab.drag){ labDragMove(e); return; }
    if (lab.edit && pointers.size === 1) return;   // 배치 중에는 시점이 돌지 않게
    if (pointers.size === 1){
      /* 이벤트마다 카메라를 돌리지 않고, 쌓아 두었다가 프레임당 한 번만 반영합니다.
         아이패드는 pointermove 가 초당 120회까지 올라오는데 프레임은 그보다 적어,
         이벤트마다 각도·관성을 계산하면 같은 회전을 여러 번 나눠 계산하게 됩니다
         (아이패드 드래그 렉 — 2026-12-13). */
      /* 내부 시점은 카메라가 방 안 가까이 있어 같은 손 이동에도 덜 돌아 '뻑뻑'했습니다 — 감도 1.22배 (2026-12-21) */
      const kRot = state.view === 'interior' ? 1.22 : 1;
      dragAcc.th += -dx * 0.0075 * kRot;
      dragAcc.ph += -dy * 0.0065 * kRot;
    } else if (pointers.size === 2){
      const [a, b] = [...pointers.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      if (lastDist){
        applyZoomGesture(lastDist / dist);
      }
      lastDist = dist;
      orbitVel.th = orbitVel.ph = 0;   // 두 손가락은 관성 없음(핀치 중 각도가 튀지 않게)
    }
    invalidate();   // demand 렌더 — 드래그하는 동안만 프레임
  });
  const end = (e) => {
    const wasDragging = pointers.size > 0;
    if (e && e.pointerId !== undefined) pointers.delete(e.pointerId);
    if (lab.drag) lab.drag = null;
    if (pointers.size < 2) lastDist = 0;
    if (pointers.size === 0){
      dragging = false;
      /* 손을 떼는 순간 아직 반영하지 않은 회전량이 있으면 버리지 않고 마저 돌립니다 */
      if (dragAcc.th || dragAcc.ph){
        cam.theta += dragAcc.th; cam.phi += dragAcc.ph;
        dragAcc.th = 0; dragAcc.ph = 0;
        invalidate(1);
      }
      /* 손을 뗀 순간의 속도로 관성 — 너무 느리면(거의 멈춰 있으면) 그냥 끝냅니다 */
      if (wasDragging && !lab.edit && !camAnim) orbitKick();
    }
  };
  const resetPointers = () => {
    pointers.clear();
    lastDist = 0;
    dragging = false;
    dragAcc.th = 0; dragAcc.ph = 0;
    orbitStop();
    if (lab.drag) lab.drag = null;
  };
  stageEl.addEventListener('pointerup', end);
  stageEl.addEventListener('pointercancel', end);
  stageEl.addEventListener('lostpointercapture', end);
  stageEl.addEventListener('pointerleave', (e) => { if (e.buttons === 0) end(e); });
  addEventListener('pointerup', end);
  addEventListener('pointercancel', end);
  addEventListener('blur', resetPointers);
  document.addEventListener('visibilitychange', () => { if (document.hidden) resetPointers(); });

  stageEl.addEventListener('wheel', (e) => {
    noteInteract();
    dismissTouchHint();
    e.preventDefault();
    /* 한 번의 휠을 4프레임에 나눠 적용 — 딸깍딸깍 튀지 않고 스르륵 다가갑니다 */
    smoothZoom(Math.exp(e.deltaY * 0.0011));
  }, { passive: false });

  /* 2027-01-02 — 유휴 모션 깨우기: 어느 곳이든 만지고·굴리고·키를 눌러도 4초 타이머가 되감깁니다 */
  ['pointerdown', 'pointermove', 'touchstart', 'wheel', 'keydown'].forEach(t =>
    addEventListener(t, noteInteract, { capture: true, passive: true }));

  addEventListener('resize', onResize);
  if (window.ResizeObserver) new ResizeObserver(onResize).observe(stageEl);
  addEventListener('load', onResize);
  /* 웹폰트가 늦게 붙어 레이아웃이 한 번 더 흔들리는 기기(아이패드 사파리) 대비 */
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => onResize());
}
/* 배경 벽 반경 — 배경마다 부스가 갇혀 있는 원통의 크기가 다릅니다 (벽 밖으로 나가면 부스가 가려집니다) */
function bgWallRadius(){
  if (lab.bg === 'room') return ROOM.R;
  if (lab.bg === 'showroom') return SHOW.R;
  return CYCLO.R;
}
function maxOrbitR(v){
  /* 줌아웃 최대 거리 — 배경 벽 안쪽(벽 반지름 − 1.1m)까지, 기본 시점의 최소 1.6배까지 물러날 수 있게.
     2026-12-28 — 기존 max(v.r·1.12, wall−3.2) 는 세로 화면에서 줌아웃 여유가 0이었다. */
  const wall = bgWallRadius();
  return Math.min(Math.max(v.r * 1.6, wall - 1.1), wall - 1.1);
}
function clampR(r){
  if (state.view === 'interior'){
    const lim = maxInsideR(cam.theta, cam.phi, cam.tx, cam.ty, cam.tz);
    return Math.max(0.34, Math.min(lim * 1.75, r));
  }
  const v = viewSettings(state.view);
  return Math.max(v.r * 0.45, Math.min(maxOrbitR(v), r));
}

/* ---- 내부 광각 줌 (2026-12-09) ----
   부스 내부에서 스와이프 축소가 잘 안 되던 문제 — 축소하는 만큼 광각이 되게, 너무 왜곡(어안)되지 않게,
   부드럽게 터치가 먹게.
   · 카메라는 벽을 뚫지 않습니다 — 물러날 여유가 있으면 먼저 물러나고, 다 물러났으면 화각을 넓힙니다.
   · 화각은 1.35배당 한 스텝으로, 넣을수록 둔해지며 상한(95~104°)에 부드럽게 붙습니다(어안 방지).
   · 확대할 때는 반대로 넓힌 화각을 먼저 되돌리고, 기본 화각이 되면 카메라를 당깁니다. */
/* ---- 내부 시점 줌 — 거리(r)로 자유롭게 당기고 밀기 (2026-12-30) ----
   내부를 눌렀을 때 축소가 안 되고 한곳에서 뱅뱅 도는 문제 — 바깥으로 쭉쭉 축소되게.
   예전엔 FOV 를 98° 까지 넓히면서 카메라를 오히려 안으로 당기다가, 화각 상한에 닿으면
   그 뒤로 핀치·휠이 아무것도 못 해 '한곳에서 뱅뱅 도는' 막힘이 생겼습니다.
   이제는 다른 시점과 같은 거리 줌으로 — 부스 밖 배경 벽 안쪽(maxOrbitR)까지 쭉 물러나고,
   지나온 벽은 updateInteriorVisibility 가 자동으로 걷어 내며 360° 둘러볼 수 있습니다.
   줌아웃 때는 카메라 높이를 그대로 유지(레벨 트랙)해 천장이 툭 걷히지 않고 부드럽게 멀어집니다. */
function interiorZoomRange(){
  const v = viewSettings('interior');
  /* 배경 벽 안쪽 한도까지 충분히 — 단 부스가 너무 작아지지 않게 최대 약 8.5m */
  return { rHome: v.r, rMax: Math.min(maxOrbitR(v), Math.max(v.r * 3.2, 8.5)) };
}
function applyZoomGesture(k){
  if (!(k > 0) || !isFinite(k)) return;
  camAnim = 0;
  settleViewTransition();
  if (quickView){ quickView = ''; syncQuickViews(); }
  if (state.view === 'interior'){
    const zr = interiorZoomRange();
    const r0 = cam.r;
    const r2 = Math.max(0.34, Math.min(zr.rMax, r0 * k));
    if (k > 1 && r2 > r0 + 1e-5){
      /* 줌아웃 — 지금 카메라 높이를 유지한 채 뒤로 (천장·조명 가시성 팝 0) */
      const yNow = cam.ty + Math.cos(cam.phi) * r0;
      const c = Math.max(-0.98, Math.min(0.98, (yNow - cam.ty) / Math.max(0.2, r2)));
      cam.phi = camTarget.phi = Math.acos(c);
    }
    cam.r = camTarget.r = r2;
    cam.fov = camTarget.fov = camFovBase;
    invalidate();
    return;
  }
  /* 그 밖의 시점 — 기존처럼 카메라 거리로 확대·축소 */
  cam.r = camTarget.r = clampR(cam.r * k);
  invalidate();
}
/* 휠 줌을 몇 프레임에 나눠 적용 — 한 번에 확 당기지 않고 스르륵 (2026-12-09) */
function smoothZoom(k){
  if (!(k > 0) || !isFinite(k)) return;
  const steps = 4;
  const kk = Math.pow(k, 1 / steps);
  let i = 0;
  const run = () => {
    applyZoomGesture(kk);
    if (++i < steps) requestAnimationFrame(run);
  };
  run();
}
/* ---- 3D 접기·펴기 전환 동안의 리사이즈 폭주 차단 (2026-12-13) ----
   폰(<768)에서 접기는 .stage 의 flex-basis 0.34s 전환으로 높이가 매 프레임 바뀝니다.
   그때마다 ResizeObserver 가 onResize 를 불러 renderer.setSize 로 그리기 버퍼를 다시
   만들었습니다 — 실측 접기 한 번에 setSize 28회(그리기 버퍼 28회 재할당). 폰 GPU 에서는
   이 재할당이 그대로 프레임 드랍이 됩니다. 전환 중에는 미루고, 끝난 뒤 한 번만 맞춥니다. */
const STAGE_TWEEN_MS = 380;
let stageTweenUntil = 0;
let stageDeferTimer = 0;
let stageTweenTimer = 0;
function stageSizing(){ return performance.now() < stageTweenUntil; }
function isStageMini(){ return document.body.classList.contains('is-stage-mini'); }
function deferStageResize(){
  clearTimeout(stageDeferTimer);
  stageDeferTimer = setTimeout(onResize, Math.max(60, stageTweenUntil - performance.now() + 40));
}
addEventListener('beo:stagemini', (e) => {
  stageTweenUntil = performance.now() + STAGE_TWEEN_MS;
  stageEl.classList.add('stage-tween');
  clearTimeout(stageTweenTimer);
  stageTweenTimer = setTimeout(() => stageEl.classList.remove('stage-tween'), STAGE_TWEEN_MS);
  /* 펼 때는 전환 시작에 최종 크기로 버퍼를 한 번만 잡습니다 — 전환 내내 다시 만들지 않고,
     CSS(object-fit:cover)가 장면을 잘라 키우며 드러냅니다. */
  if (e && e.detail && !e.detail.on) applyStageTargetSize();
  deferStageResize();
});

/* 같은 크기·같은 픽셀비로 다시 잡는 호출은 건너뜁니다.
   전체화면 진입·종료 때 nudgeStageResize·ResizeObserver·resize 이벤트가 겹쳐
   같은 setSize 가 6~8번 반복되면 그만큼 그리기 버퍼를 다시 만듭니다. */
let applyW = 0, applyH = 0, applyPr = 0;
function setRendererSize(w, h, pr){
  renderer.setPixelRatio(pr);
  renderer.setSize(w, h, false);
  applyW = w; applyH = h; applyPr = pr;
}

let resizeRaf = 0;
let resizeMiss = 0;
function onResize(){
  if (resizeRaf) return;
  resizeRaf = requestAnimationFrame(() => {
    resizeRaf = 0;
    /* 리사이즈·화면 회전 중 예외가 나도 페이지와 옵션 패널은 계속 돌아가게 (2026-12-14 안정화) */
    try { if (stageSizing()){ deferStageResize(); return; } }   // 접기·펴기 전환 중 — 끝에 한 번만
    catch (err){ console.warn('[3D] 펼침 전환 중 크기 조정을 건너뜁니다:', err && (err.message || err)); return; }
    const w = stageEl.clientWidth, h = stageEl.clientHeight;
    if (!w || !h || !renderer){   /* 아직 레이아웃 전이면 잠시 뒤 다시 — (아이패드 사파이 첫 레이아웃 지연) */
      if (resizeMiss++ < 40) setTimeout(onResize, 120);
      return;
    }
    resizeMiss = 0;
    try { applyStageSize(w, h); }
    catch (err){
      console.warn('[3D] 화면 크기를 맞추지 못했습니다:', err && (err.message || err));
      sizeReady = false;          /* 다음 기회에 다시 맞춥니다 — 캔버스가 굳은 채로 남지 않게 */
    }
  });
}
/* 스테이지 상자 크기(w×h)에 맞춰 그리기 버퍼·카메라 비율을 잡습니다.
   onResize 는 이 함수를 부르고, 3D 를 펼 때는 전환 시작에 최종 크기로 미리 한 번 부릅니다. */
function applyStageSize(w, h){
  if (!w || !h || !renderer) return;
  // 레티나 대응 — 정지 화면은 터치 기기도 DPR 3(정지 상한), 이동 중에는 1.5배·예산 3.0M 그대로 (2027-01-02)
  const touch = isTouchDevice();
  const dpr = Math.min(window.devicePixelRatio || 1, cameraMoving() ? pixelRatioCap() : pixelRatioStaticCap());
  const cap = (isSmall() || touch) ? 3.0e6 : 5.6e6;
  const pr = Math.min(dpr, Math.sqrt(cap / (w * h)));
  const wantPr = Math.max(0.75, Math.max(1, pr) * renderScale);
  /* 1px 차이는 같은 크기로 봅니다 — 전체화면 100dvh 가 844↔843 으로 흔들려
     같은 그리기 버퍼를 두 번 만들던 것을 막습니다 */
  if (sizeReady && Math.abs(w - applyW) <= 1 && Math.abs(h - applyH) <= 1
      && Math.abs(wantPr - applyPr) < 0.001) return;
  setRendererSize(w, h, wantPr);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  sizeReflRT();
  fitCamera(true);
  sizeReady = true;
  stageW = w; stageH = h;          // 매 프레임 레이아웃을 다시 읽지 않도록 캐시 (핫스팟 라벨)
  invalidate(2);
}
/* 3D 를 펼 때, 전환이 시작되기 전에 최종 높이로 그리기 버퍼를 한 번만 잡습니다.
   (전환 0.34s 동안 버퍼를 다시 만들지 않고 CSS 가 캔버스를 키우며 장면이 드러납니다) */
function applyStageTargetSize(){
  const app = stageEl.parentElement;
  const ratio = matchMedia('(max-width:900px) and (max-height:720px)').matches ? 0.38 : 0.4;
  const w = stageEl.clientWidth;
  const h = app ? Math.round(app.clientHeight * ratio) : stageEl.clientHeight;
  applyStageSize(w, h);
}

/* ---- 루프 (demand 렌더) ----
   상시 requestAnimationFrame 루프 대신 화면이 바뀔 때만 프레임을 예약합니다.
   카메라 이동·문 여닫이·캐릭터 자세 전환만 스스로 다음 프레임을 이어 예약합니다.
   고객용 configurator.js(8b6d58e·2d14fcf)와 같은 방식. */
const tmpV = new THREE.Vector3();
const tmpHeadTop = new THREE.Vector3();   /* 2027-01-02 — 머리 화면 반지름 계산용(정수리 높이) */
let firstFrame = true;
/* 렌더러가 스테이지의 실제 크기로 한 번이라도 맞춰졌는지 —
   초기 레이아웃 직후 onResize 가 0×0 을 읽고 지나가면 캔버스가 기본 300×150 인 채로
   CSS 상자에 늘어나 3D 가 납작하게 보입니다(2026-12-10 태블릿 제보). 그 상태로는
   포스터를 걷지 않고, 프레임마다 다시 맞춰 봅니다. */
let sizeReady = false;
let stageW = 0, stageH = 0;      /* 마지막으로 잡은 스테이지 상자 크기 */
const bootAt = (typeof performance !== 'undefined' && performance.now) ? performance.now() : 0;
let lastTick = performance.now();
let tickDt = 16;
let frameRaf = 0;        // 예약된 프레임 (0 = 대기 없음)
let frameQueue = 0;      // 남은 렌더 횟수 — 1회성 갱신이 늦게 반영되는 경우까지 덮습니다
let shadowDirty = true;  // 다음 렌더에서 그림자맵을 다시 계산할지
let visChanged = false;
let labAnimUntil = 0;    // 이 시각까지는 캐릭터 자세를 이어서 그립니다
let labAnimWas = false;  // 지난 프레임이 자세 전환 중이었는지 (전환 종료 프레임에 그림자 한 번)
let wasMovingFrame = false;   // 지난 프레임이 이동 중이었는지 — 멈춘 순간을 한 번 잡기 위해
/* 정지 화질 복구 — 손을 떼자마자 버퍼를 다시 만들면 그 순간이 끊겨서,
   잠시 조용하면 한 번만 최고 해상도로 돌려놓습니다.
   2027-01-02 — 420ms → 200ms: 손을 뗀 뒤 흐릿한 화면이 남는 체감 지연을 줄입니다. */
let qualityTimer = 0;
function scheduleQualityRestore(){
  if (qualityTimer) return;
  qualityTimer = setTimeout(() => {
    qualityTimer = 0;
    if (cameraMoving() || camAnim || stageSizing()) return;
    applyRenderScale();
  }, 200);
}

/* ---------- 적응형 해상도 (터치 기기) ----------
   기기·발열 상태에 따라 렌더 예산이 다르다. 움직이는 동안 프레임 시간이 20ms 를 넘으면
   그리기 해상도를 낮추고(최저 0.70배), 여유가 생기면 되돌립니다. 멈추면 다시 최상 해상도로
   한 장 그려 화질을 지킵니다 (2026-12-07).

   2026-12-13 아이패드 렉 — 두 가지를 바꿨습니다.
   ① 예전에는 멈출 때마다 배율이 1 로 되돌아가, 드래그를 시작할 때마다 최고 해상도로
      한 장(가장 무거운 프레임) 그린 뒤 다시 낮췄습니다. 이제 기기가 한 번 느리다고
      판정한 배율(moveScale)을 세션에 남겨, 다음 드래그는 당장 그 배율로 시작합니다.
   ② 배율 적용(setPixelRatio + setSize)은 그리기 버퍼를 새로 만드는 일이라, 드래그 도중에
      하면 그 프레임이 통째로 끊깁니다. 이동 중에는 '학습'만 하고, 버퍼 교체는
      이동이 시작될 때와 멈춘 뒤 화질 복구 때 두 번만 합니다.
   정지 화면은 한 장만 그리므로 항상 최고 화질로 돌려놓습니다. */
let renderScale = 1;        // 지금 그리기 버퍼에 적용된 배율 (반사·해상도 판정에 쓸 값)
let moveScale = isTouchDevice() ? 0.85 : 1;   // 이동 중 배율 기억값 — 터치 기기는 첫 드래그부터 0.85(≈DPR 1.28)로 시작해 GPU 픽셀 부하를 줄입니다 (2026-12-19)
/* 이동 중 배율 하한 — 내부 시점은 방 안이 화면을 꽉 채워 픽셀 부하가 커 더 낮춥니다 (2026-12-21) */
function moveScaleFloor(){ return state.view === 'interior' ? 0.56 : 0.70; }
function moveScaleStart(){ return state.view === 'interior' ? (isTouchDevice() ? 0.78 : 1) : (isTouchDevice() ? 0.85 : 1); }
let scaleAcc = 0, scaleN = 0;
/* 이동/정지에 맞는 배율을 버퍼에 적용합니다. 배율이 그대로면 버퍼를 다시 만들지 않습니다. */
function applyRenderScale(){
  const w = stageEl.clientWidth, h = stageEl.clientHeight;
  if (!w || !h || !renderer) return;
  const movingNow = cameraMoving();
  /* 정지 복구(k=1)는 정지 전용 상한(터치 DPR 3) — 이동 중에는 기존 1.5배 상한 × moveScale 그대로 (2027-01-02) */
  const dpr = Math.min(window.devicePixelRatio || 1, movingNow ? pixelRatioCap() : pixelRatioStaticCap());
  const cap = (isSmall() || isTouchDevice()) ? 3.0e6 : 5.6e6;
  const pr = Math.min(dpr, Math.sqrt(cap / (w * h)));
  const k = movingNow ? Math.max(moveScaleFloor(), Math.min(moveScale, moveScaleStart())) : 1;
  if (Math.abs(k - renderScale) < 0.001 && sizeReady) return;   // 같은 배율 — 버퍼 재할당 생략
  renderScale = k;
  setRendererSize(w, h, Math.max(0.75, Math.max(1, pr) * k));
  invalidate(2);
}
function adaptResolution(dtMs){
  /* 2026-12-21 — 터치 기기뿐 아니라 PC(저사양 노트북)도 같은 규칙으로 배율을 학습합니다 */
  if (stageSizing()) { scaleAcc = 0; scaleN = 0; return; }   // 접기·펴기 전환 프레임으로 화질을 깎지 않습니다
  if (/noadapt/.test(location.search)) return;
  /* 정지 프레임(한 장)은 화질 판단에 쓰지 않습니다 — 의미 있는 건 움직일 때의 프레임 시간 */
  if (!cameraMoving()) { scaleAcc = 0; scaleN = 0; return; }
  scaleAcc += dtMs; scaleN++;
  if (scaleAcc < 900) return;
  const avg = scaleAcc / scaleN;
  scaleAcc = 0; scaleN = 0;
  const floor = moveScaleFloor();
  const step = state.view === 'interior' ? 0.16 : 0.14;
  if (avg > 20 && moveScale > floor + 1e-3) moveScale = Math.max(floor, moveScale - step);
  else if (avg < 13 && moveScale < 1) moveScale = Math.min(1, moveScale + 0.08);
  /* 배율은 다음 이동 시작(또는 화질 복구) 때 적용 — 드래그 도중 버퍼 재할당 금지 */
}

/* 화면을 다시 그려야 할 때 한 번 부릅니다. frames 를 2로 주면 레이아웃·텍스처가
   한 박자 늦게 반영되는 경우까지 덮습니다. */
function invalidate(frames = 1){
  frameQueue = Math.max(frameQueue, frames);
  if (!frameRaf) frameRaf = requestAnimationFrame(frame);
}
/* 캐릭터 자세·위치가 바뀌면 잠깐만 프레임을 이어 그립니다(서기↔앉기 보간). */
function labPoke(ms = 1300){
  labAnimUntil = Math.max(labAnimUntil, performance.now() + ms);
  shadowDirty = true;      /* 자세 전환 — 그림자맵을 새 자세로 한 번 맞춥니다 (2027-01-02) */
  invalidate(1);
}
/* ---- 살아 있는 연주 모션 (2026-12-09) ----
   모든 연주 모형이 실제로 연주하는 것처럼 자연스럽게 — 악기·사람이 화면에 보이는
   동안은 labTick 을 계속 돌려 미세한 상체 리듬·손놀림이 이어지게 합니다.
   · 성능: 내부·컷어웨이 시점에서만, 스테이지가 화면 안에 있을 때만, 탭이 보일 때만 재생합니다.
   · 기기가 버벅이면(적응형 해상도가 내려가면) 모션 프레임도 30fps 로 줄입니다. */
const stageVisible = { on: true };
if (window.IntersectionObserver && stageEl){
  try {
    new IntersectionObserver(es => {
      const e = es[0];
      stageVisible.on = !!(e && e.isIntersecting);
      if (stageVisible.on) invalidate(2);
    }, { threshold: 0.01 }).observe(stageEl);
  } catch (_) {}
}
/* 2027-01-02 — 유휴 모션 자동 정지: 마지막 사용자 조작 뒤 4초가 지나면 연주 모션을 멈춰
   프레임을 0으로 내립니다(배터리·발열·저전력 스로틀링 차단). 터치·휠·키·시점/옵션 변경이
   들어오면 lastInteractAt 이 갱신되어 연주 모션이 바로 다시 살아납니다. */
const IDLE_MOTION_STOP_MS = 4000;
let lastInteractAt = (typeof performance !== 'undefined' && performance.now) ? performance.now() : 0;
function noteInteract(){ lastInteractAt = performance.now(); }
function idleMotionAwake(){ return performance.now() - lastInteractAt < IDLE_MOTION_STOP_MS; }
function labLiveMotion(){
  if (isStageMini()) return false;          // 접힌 3D — 연주 모션도 멈춥니다
  if (!lab.on || !lab.char || lab.charOn === false || lab.blocked) return false;
  if (document.hidden || !stageVisible.on) return false;
  if (!lab.group || !lab.group.visible) return false;
  if (!idleMotionAwake()) return false;     // 4초 무조작 — 스스로 정지 (프레임 0)
  return state.view === 'interior' || state.view === 'cut';
}
/* 탭이 백그라운드에 있는 동안 브라우저가 rAF 예약을 취소·지연해도,
   돌아왔을 때 한 번 다시 그려 화각·그림자가 중간 상태로 남지 않게 합니다. */
document.addEventListener('visibilitychange', () => {
  if (document.hidden) return;
  frameRaf = 0;
  invalidate(2);
});
/* 문 여닫이 — 시간 기반 이징(easeInOutQuad). 프레임률이 낮은 폰에서도 같은 시간(DOOR_SWING_MS)에
   같은 궤적으로 수렴하고, 여는 도중 닫으면 그 각도에서 곧바로 되돌아섭니다. */
function stepDoor(pv, dtMs){
  const ang = pv.userData.openAngle || DOOR_OPEN;
  const target = state.open ? pv.userData.dir * ang : 0;
  const u = pv.userData;
  if (u.swingTo !== target){
    u.swingTo = target;
    u.swingFrom = pv.rotation.y;
    u.swingT = Math.abs(target - pv.rotation.y) < 1e-4 ? 1 : 0;
  }
  if (u.swingT == null) u.swingT = 1;
  if (u.swingT >= 1) return false;
  u.swingT = Math.min(1, u.swingT + dtMs / DOOR_SWING_MS);
  const t = u.swingT;
  const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  pv.rotation.y = u.swingFrom + (target - u.swingFrom) * e;
  return true;
}
/* ---- 바닥 반사 (미러 월드) ----
   부스를 바닥 아래로 뒤집어 한 번 더 그린 뒤, 바닥 셰이더가 같은 화면 좌표로 읽습니다.
   · 진짜 거울 반사와 같은 결과(카메라·바닥이 평면이므로)이면서 셰이더가 단순합니다
   · 화면의 절반 해상도라 흐릿하게 번진 \"광택 바닥\" 느낌이 나고 비용도 작습니다
   · 배경(사이클로라마·스윕)·바닥·접지 그림자는 반사에서 빼서 자기 자신이 비치지 않게 */
function sizeReflRT(){
  if (!reflRT || !renderer) return;
  const w = Math.max(2, Math.round(stageEl.clientWidth * renderScale * 0.26));
  const h = Math.max(2, Math.round(stageEl.clientHeight * renderScale * 0.26));
  if (reflRT.width !== w || reflRT.height !== h) reflRT.setSize(w, h);
}
let reflEnabled = true;      /* ?refl=0 으로 끌 수 있습니다 (성능·취향 대비 스위치) */
let reflTick = 0;
let animTick = 0;
let reflStale = true;        /* 2027-01-02 — 반사 텍스처를 다시 그려야 할 변경이 있었는지 */
let idleAnimOnly = false;    /* 2027-01-02 — 이번 프레임의 움직임이 유휴 캐릭터 미세 모션뿐인지 */
let shadowTick = 0;
let dragWas = false;
let idleMotionAcc = 0;       /* 유휴 모션(호흡·연주) 30fps 상한용 누적 시간 (2026-12-21) */
let reflDrawn = false;       /* 반사 텍스처를 한 번이라도 그렸는지 — 안 그린 RT 를 바닥에 물리면 검게 번집니다 */
function reflectionOn(){
  if (!reflEnabled || !reflRT || !parts.cyclorama) return false;
  if (state.view === 'photo' || state.view === 'photo-out') return false;
  return true;
}
/* 이 프레임에 반사를 '다시' 그릴까 — 이동 중에는 마지막 반사 텍스처를 그대로 쓰고 건너뜁니다.
   반사 한 장은 장면을 한 번 더 그리는 일(드로우콜 + 행렬 갱신 2회)이라, 회전하는 동안
   바닥 광택을 매 프레임 새로 그리는 값이 체감보다 큽니다. 손을 떼면 한 번 새로 그립니다
   (아이패드 드래그 렉 — 2026-12-13). */
function reflectionRefresh(){
  if (!reflectionOn()) return false;
  if (renderScale < 0.85) return false;      /* 기기가 버벅여 해상도를 내린 상태 — 프레임 우선 */
  if (cameraMoving()) return false;
  /* 2027-01-02 — 유휴 캐릭터 미세 모션(호흡·손놀림)만 도는 프레임은 바닥 반사를 다시 그리지 않습니다.
     마지막 반사 텍스처를 그대로 씁니다(정지 상태의 호흡 정도는 반사에 티가 나지 않음).
     카메라·시점·옵션·문·자세 전환처럼 장면이 실제로 바뀐 뒤(reflStale)에만 다시 그립니다. */
  if (idleAnimOnly && !reflStale) return false;
  return true;
}
const _reflHidden = [];
function renderReflection(){
  if (!reflectionOn()) return;
  const r = renderer;
  _reflHidden.length = 0;
  [parts.cyclorama, parts.sweep, parts.ground].forEach(o => {
    if (o && o.visible){ o.visible = false; _reflHidden.push(o); }
  });
  /* 2026-12-27 — 조명의 가산 발광판(헤일로·그레이즈·빔)은 거꾸로 뒤집힌 반사 패스에 넣지 않습니다.
     반사에 비치면서 천장·바닥에 사각형 빛 번짐·이상한 반사광으로 뜨던 것을 걷어냅니다.
     (실제 등기구의 발광면·스포트라이트는 그대로 반사됩니다) */
  if (booth) booth.traverse(o => {
    if (!o.isMesh || !o.visible || !o.material) return;
    if (o.material.blending === THREE.AdditiveBlending && o.material.transparent){
      o.visible = false; _reflHidden.push(o);
    }
  });
  /* 장면을 바닥면 아래로 뒤집습니다 (y → 2y0 - y) */
  scene.scale.y = -1;
  scene.position.y = 2 * BG_FLOOR_Y;
  scene.updateMatrixWorld(true);
  r.setRenderTarget(reflRT);
  r.clear();
  r.render(scene, camera);
  r.setRenderTarget(null);
  scene.scale.y = 1;
  scene.position.y = 0;
  scene.updateMatrixWorld(true);
  _reflHidden.forEach(o => { o.visible = true; });
  reflDrawn = true;
}

/* 프레임 한 장 — 예외가 나도 탭 전체가 멈추지 않게 감쌈 (2026-12-14 안정화).
   rAF 콜백이 예외를 던지면 다음 프레임 예약까지 못 가 3D가 조용히 멈췄습니다.
   잠깐 끊긴 것(컨텍스트 복구 등)은 몇 번 다시 시도하고, 계속 실패하면 포스터를 거둔 뒤
   안내만 남겨 옵션 패널·견적은 그대로 쓸 수 있게 합니다. */
let frameFails = 0;
function frame(nowT){
  try {
    frameBody(nowT);
    frameFails = 0;
  } catch (err){
    frameFails++;
    frameRaf = 0;
    frameQueue = 0;
    if (frameFails === 1) console.warn('[3D] 프레임을 그리지 못했습니다:', err && (err.message || err));
    if (frameFails < 3){ invalidate(1); return; }
    const l = $('#stageLoad');
    if (l) l.classList.add('off');
    stageMsg('3D 화면을 다시 열어 주세요 — 옵션과 견적은 그대로 쓸 수 있습니다');
  }
}
function frameBody(nowT){
  frameRaf = 0;
  if (!renderer || !scene || !camera){ frameQueue = 0; return; }   // WebGL 을 못 쓰는 화면
  /* 접힌 3D — 캔버스가 visibility:hidden 이라 그려도 보이지 않습니다.
     예전에는 이 상태에서도 화면 밖 3D 를 초당 60프레임 그대로 그려 GPU·배터리를 썼습니다
     (2026-12-13 실측: 접고 나서 1.6초에 374프레임). 다시 펼 때 onResize 가 한 번 그립니다. */
  if (isStageMini()){ frameQueue = 0; return; }
  const dt = Math.min(120, Math.max(1, nowT - lastTick));
  lastTick = nowT;
  tickDt = dt;
  stepFlash(nowT);          /* 옵션 강조 펄스 — 0.52초 은은하게 */
  adaptResolution(dt);
  /* 규격을 조작하는 동안은 그림자맵·바닥 반사를 매 프레임 다시 그리지 않고 손을 뗀 뒤 한 번에 */
  const sizeBusy = sizeLive || sizeGesture();   /* 규격을 만지는 중 — 그림자·반사는 손 뗀 뒤 한 번 */
  let moving = false;
  /* 조명 2구 스위치 fade in/out (2026-12-27) — 전환 중인 프레임만 여기서 값을 보간합니다.
     끝나면 stepLampFade 가 false 를 돌려주고 lampFade = null → 이 프레임이 마지막, rAF 정지. */
  if (stepLampFade(nowT)) moving = true;
  if (camAnim){
    const u = Math.min(1, (nowT - camAnim) / camDur);
    const e = (camEase === 'out') ? easeOutCubic(u) : easeInOutCubic(u);
    cam.theta = camFrom.theta + (camTarget.theta - camFrom.theta) * e;
    cam.phi   = camFrom.phi   + (camTarget.phi   - camFrom.phi)   * e;
    cam.r     = camFrom.r     + (camTarget.r     - camFrom.r)     * e;
    cam.ty    = camFrom.ty    + (camTarget.ty    - camFrom.ty)    * e;
    cam.tx    = camFrom.tx    + (camTarget.tx    - camFrom.tx)    * e;
    cam.tz    = camFrom.tz    + (camTarget.tz    - camFrom.tz)    * e;
    cam.fov   = camFrom.fov   + (camTarget.fov   - camFrom.fov)   * e;
    moving = true;
    /* 시점 전환 중 안·밖 조명 블렌드 — 프레임마다 이어 녹입니다(탁 끊기는 번쩍임 0) */
    if (lightAnim){
      lightMix = lightAnim.from + (lightAnim.to - lightAnim.from) * e;
      applyViewLighting();
    }
    if (u >= 1){
      // 느린 기기에서도 목표 시점을 정확히 맞추도록 마지막에 한 번 맞춤
      camAnim = 0;
      Object.assign(cam, { theta: camTarget.theta, phi: camTarget.phi, r: camTarget.r, ty: camTarget.ty, fov: camTarget.fov, tx: camTarget.tx, tz: camTarget.tz });
      /* 화각도 목표값으로 확정 — 남은 프레임이 없어도 중간 화각으로 끝나지 않게 */
      if (camera.fov !== cam.fov){ camera.fov = cam.fov; camera.updateProjectionMatrix(); }
      /* 열린 시점 → 닫힌 시점: 카메라가 도착한 지금 외벽·벽·조명을 최종 상태로 마감 */
      if (viewTween){ applyViewState(); shadowDirty = true; }
      else if (lightAnim){ lightAnim = null; lightMix = (state.view === 'interior' || state.view === 'cut') ? 1 : 0; applyViewLighting(); }
    }
  }
  /* 드래그 중 쌓인 회전량을 프레임당 한 번 적용 — 같은 프레임에 도착한 pointermove 를 합칩니다.
     관성 속도도 이 프레임의 회전량과 시간으로 계산해, 이벤트 간격이 들쭉날쭉해도 튀지 않습니다. */
  if (dragging && !lab.drag && (dragAcc.th || dragAcc.ph)){
    cam.theta += dragAcc.th;
    cam.phi += dragAcc.ph;
    const dtp = Math.max(6, dt);
    orbitVel.th = orbitVel.th * 0.55 + (dragAcc.th / dtp) * 0.45;
    orbitVel.ph = orbitVel.ph * 0.55 + (dragAcc.ph / dtp) * 0.45;
    dragAcc.th = 0; dragAcc.ph = 0;
    moving = true;
  }
  /* 회전 관성 — 손을 떼고도 잠깐 이어서 돌다가 멈춥니다 */
  if (orbitInertia && !dragging && !camAnim){
    const damp = Math.exp(-dt / (state.view === 'interior' ? 170 : 210));
    cam.theta += orbitVel.th * dt;
    cam.phi += orbitVel.ph * dt;
    orbitVel.th *= damp; orbitVel.ph *= damp;
    if (Math.hypot(orbitVel.th, orbitVel.ph) < 0.000012){ orbitStop(); shadowDirty = true; }
    moving = true;
  }
  if (stepSwapFx(nowT)) moving = true;      // 용도 전환 — 장비 그룹 슬라이드·궤도 스윙
  if (updateCameraState()) moving = true;   // 화각 수렴까지 프레임을 이어 그립니다
  /* 스튜디오 소프트박스는 항상 부스 뒤(카메라 반대쪽)에 — 돌려도 부스가 같은 조명으로 빛납니다 */
  if (parts.cyclorama && camera){
    const az = Math.atan2(camera.position.x, camera.position.z);
    const uni = parts.cyclorama.material.uniforms;
    if (uni.uBack) uni.uBack.value.set(-Math.sin(az), -Math.cos(az));
    if (parts.sweep) parts.sweep.rotation.y = az;
    /* 바닥 반사 텍스처·해상도 (그리기 버퍼 기준) */
    if (uni.uRefl){
      uni.uRefl.value = (reflDrawn && reflectionOn()) ? reflRT.texture : null;
      uni.uRes.value.set(renderer.domElement.width || 1, renderer.domElement.height || 1);
      uni.uReflK.value = (reflDrawn && reflectionOn()) ? (parts.cycloReflK || 0.20) : 0;
    }
  }
  if (state.view === 'interior'){
    visChanged = false;
    updateInteriorVisibility();
    /* 벽을 걷어 내면 그 벽 그림자도 같이 걷혀야 합니다.
       이동 중에는 3프레임에 한 번만 — 벽이 바뀔 때마다 1024² 그림자맵을 다시 그리면
       회전이 무거워집니다. 손을 뗄 때 한 번 맞추므로 눈에 띄지 않습니다. */
    /* 2026-12-21 — 회전 중에는 그림자맵을 다시 그리지 않습니다. 벽 가시성이 바뀌어도 손을 뗀 뒤
       (wasMovingFrame 블록) 한 번에 갱신 — 3프레임마다 그림자맵 전체를 다시 그려 프레임이 끊겼습니다 */
    if (visChanged && !cameraMoving()) shadowDirty = true;
  } else if (state.view === 'cut' && !lab.edit){
    labCutVisibility();
  }
  let doorsMoving = false;
  if (parts.doorPivot && stepDoor(parts.doorPivot, dt)) doorsMoving = true;
  if (parts.innerDoorPivot && stepDoor(parts.innerDoorPivot, dt)) doorsMoving = true;
  if (doorsMoving) shadowDirty = true;
  /* 캐릭터 — 자세가 바뀐 직후(짧은 전환)에는 항상, 화면에 보이는 동안은 연주 모션을 계속 그립니다.
     유휴에 프레임을 아끼는 원칙은 그대로 두고, 악기가 놓인 내부·컷어웨이 시점에서만 재생합니다. */
  const liveNow = labLiveMotion() && lab.char && !lab.blocked && lab.group && lab.group.visible;
  const animating = (labAnimUntil > nowT || liveNow) && lab.char && !lab.blocked && lab.group && lab.group.visible;
  /* 유휴 모션 30fps 상한 (2026-12-21) — 캐릭터 호흡·연주처럼 변화가 아주 작은 유휴 대기
     구간은 매 rAF(60fps)를 다 그리지 않고 두 프레임에 한 번(≈30fps)만 그립니다.
     드래그·카메라 이동·문·규격 조작·자세 전환 중에는 그대로 60fps 로 이어 갑니다. */
  let idleSkip = false;
  if (animating && liveNow && labAnimUntil <= nowT && !firstFrame
      && !moving && !doorsMoving && !sizeBusy && !dragging && !camAnim && !orbitInertia && !ctxRestoring){
    idleMotionAcc += dt;
    if (idleMotionAcc < 31) idleSkip = true; else idleMotionAcc = 0;
  } else idleMotionAcc = 0;
  if (animating && !idleSkip){
    /* 2027-01-02 — 이 프레임에 다른 움직임(카메라·문·규격·전환)이 없이 유휴 연주 모션만 도는지 */
    const otherMotion = moving || doorsMoving || sizeBusy || cameraMoving() || !!camAnim;
    labTick(dt, nowT);
    moving = true;
    /* 2027-01-02 — 유휴 미세 모션 중에는 그림자맵(1024² PCFSoft)을 다시 그리지 않습니다.
       그림자는 시점·옵션·문·자세 전환·드래그 종료에서만 갱신합니다.
       자세 전환(labPoke ~1.5초) 동안에는 실루엣이 함께 움직이므로 6프레임마다 한 번만 맞춥니다. */
    idleAnimOnly = !otherMotion && labAnimUntil <= nowT;
    if (!idleAnimOnly && labAnimUntil > nowT && !cameraMoving()){
      if ((animTick++ % 6) === 0) shadowDirty = true;
    }
  } else {
    idleAnimOnly = false;
  }
  /* 자세 전환이 끝난 첫 프레임 — 마지막 자세로 그림자를 한 번 맞춥니다 (2027-01-02) */
  const labAnimNow = labAnimUntil > nowT;
  if (labAnimWas && !labAnimNow) shadowDirty = true;
  labAnimWas = labAnimNow;
  /* 드래그·핀치 시작/끝 — 시작할 때 기기가 감당하는 배율로 한 번 맞추고,
     끝나면 화질 복구를 잠시 뒤로 미릅니다(연달아 돌릴 때 버퍼를 왕복시키지 않도록) */
  if (dragging !== dragWas){
    dragWas = dragging;
    if (dragging) applyRenderScale();
    else { scheduleQualityRestore(); shadowDirty = true; }   /* 2027-01-02 — 드래그 종료: 미뤄 둔 그림자를 한 번 맞춥니다 */
  }
  /* 2027-01-02 — 반사를 다시 그려야 할 변경(그림자와 같은 트리거 + 이동 중)을 표시 */
  if (shadowDirty || cameraMoving() || doorsMoving || sizeBusy || !!camAnim || (moving && !idleAnimOnly)) reflStale = true;
  if (renderer && !idleSkip){
    const wantShadow = shadowDirty && !sizeBusy;
    if (wantShadow){ renderer.shadowMap.needsUpdate = true; shadowDirty = false; }
    if (reflectionRefresh() && (reflTick++ % (sizeBusy ? 4 : 2) === 0)){
      /* 반사 패스는 뒤집힌 장면이라 그림자맵을 거기서 새로 그리면 안 됩니다 —
         지난 프레임 그림자맵을 그대로 쓰고, 본 렌더에서만 갱신합니다.
         한 프레임 걸러 한 번만 그립니다 — 움직임에는 눈에 띄지 않고 비용은 절반. */
      const keep = renderer.shadowMap.needsUpdate;
      renderer.shadowMap.needsUpdate = false;
      renderReflection();
      renderer.shadowMap.needsUpdate = keep;
      reflStale = false;
    }
    renderer.render(scene, camera);
    /* 컨텍스트를 되찾아 첫 그림이 나오면 '다시 그리고 있습니다' 를 내립니다.
       2026-12-31 — 손실 중 three render() 는 throw 없이 조용히 return 하므로 render 호출만으로
       복구를 판정할 수 없습니다. contextrestored 로 실제 복구되고 재구성까지 끝난 뒤
       gl.isContextLost() 가 false 인 프레임에서만 안내를 내립니다. */
    if (ctxRestoring && ctxRebuilt && !ctxLost){
      const gl = renderer.getContext();
      const stillLost = !!(gl && typeof gl.isContextLost === 'function' && gl.isContextLost());
      if (!stillLost){
        ctxRestoring = false;
        const l = $('#stageLoad');
        if (l) l.classList.add('off');
      }
    }
  }
  if (!idleSkip) updateHotspots(moving || !!camAnim || doorsMoving);
  if (firstFrame && renderer && !sizeReady){
    /* 크기부터 맞추고 다음 프레임에 다시. 8초가 지나도 못 맞추면(예외 등) 그냥 보여 줍니다 —
       포스터에 갇히는 것이 납작한 3D 보다 나쁩니다. */
    onResize();
    if (performance.now() - bootAt > 8000) sizeReady = true;
  }
  if (firstFrame && renderer && sizeReady){
    firstFrame = false;
    noteInteract();           /* 2027-01-02 — 첫 프레임을 유휴 4초 타이머의 기준 시각으로 */
    warmOptionTextures();     /* 첫 프레임 뒤 유휴 시간에 자재 텍스처 예열 */
    scheduleViewWarm(0);      /* 시점 5종 셰이더 예열 — 첫 전환도 히치 0 */
    armTouchHint();           /* 터치 기기 — 첫 진입 조작 힌트 한 번 (2026-12-22) */
    const l = $('#stageLoad');
    if (l) l.classList.add('off');
    /* 로딩 포스터(2026-12-08 4회차) — 첫 3D 프레임이 나온 순간부터 0.6초 크로스페이드로
       실사 컷을 거두고, 페이드가 끝나면 DOM에서 내려 디코딩 메모리까지 반환합니다. */
    const po = $('#stagePoster');
    if (po){
      po.classList.add('gone');
      const kill = () => { if (po.parentNode) po.parentNode.removeChild(po); };
      po.addEventListener('transitionend', kill, { once: true });
      setTimeout(kill, 1200);
    }
  }
  if (moving || doorsMoving || idleSkip) frameQueue = Math.max(frameQueue, 1);
  /* 손을 뗀 뒤 한 프레임 — 회전 중에 미뤄 둔 반사·그림자를 마지막 시점으로 새로 그립니다.
     이걸 빼먹으면 바닥 반사와 벽 그림자가 회전 전 상태로 남습니다. */
  if (wasMovingFrame && !moving && !doorsMoving && frameQueue === 0){
    shadowDirty = true;
    invalidate(2);
  }
  wasMovingFrame = moving || doorsMoving;
  /* 멈추면 해상도를 최상으로 복구 — 정지 화면은 화질 우선.
     손을 떼자마자 버퍼를 다시 만들면 그 순간이 끊기므로 잠시 뒤에 한 번만 바꿉니다. */
  if (!moving && !doorsMoving && renderScale < 0.999) scheduleQualityRestore();
  if (frameQueue > 0){
    frameQueue--;
    /* 이 프레임 안에서 invalidate() 가 이미 다음 프레임을 예약했으면(applyRenderScale 등)
       여기서 또 예약하지 않습니다 — rAF 체인이 둘이 되면 같은 프레임을 두 번 그려
       드래그 구간 렌더가 2배(실측 2.01회/프레임)가 됐습니다 (2026-12-21). */
    if (!frameRaf) frameRaf = requestAnimationFrame(frame);
  }
}
function tick(){ invalidate(2); }
let hsSig = '';
function updateHotspots(active){
  if (!camera) return;
  /* 스테이지 크기는 리사이즈 때 캐시해 둔 값을 씁니다 — 매 프레임 clientWidth 를 읽으면
     라벨 transform 을 쓴 직후 레이아웃을 다시 계산하게 됩니다(드래그 중 프레임 비용). */
  const w = stageW || stageEl.clientWidth, h = stageH || stageEl.clientHeight;
  const view = state.view;
  /* 캐릭터 위치·키·표시 여부 (2027-01-02 — 머리 피하기 라벨이 자리 변경을 따라가도록 반영) */
  const labKey = (lab && lab.group && lab.char)
    ? (lab.group.position.x.toFixed(2) + ',' + lab.group.position.z.toFixed(2) + ',' + lab.group.rotation.y.toFixed(2) + ',' + lab.char.scale.y.toFixed(2) + ',' + (lab.char.visible && lab.group.visible ? 1 : 0))
    : '-';
  /* 카메라·크기·시점이 그대로면 라벨 자리도 그대로 — DOM 을 건드리지 않습니다 */
  const sig = view + '|' + w + 'x' + h + '|' + (hotspotOn ? 1 : 0) + '|' +
    (parts.innerDoor && parts.innerDoor.visible ? 1 : 0) + '|' + labKey + '|' +
    cam.theta.toFixed(4) + ',' + cam.phi.toFixed(4) + ',' + cam.r.toFixed(3) + ',' +
    cam.ty.toFixed(3) + ',' + cam.tx.toFixed(3) + ',' + camera.fov.toFixed(2) + ',' + camera.aspect.toFixed(3);
  if (!active && sig === hsSig) return;
  hsSig = sig;
  const show = hotspotOn && view !== 'top' && view !== 'cut';
  /* 2027-01-02 — 라벨 자리 잡기:
     좁은 화면에서는 라벨끼리 겹칩니다 — 먼저 놓인 라벨을 기준으로 겹치는 뒤 라벨은 비켜 놓습니다.
     캐릭터 머리(두상) 화면 사각형을 첫 장애물로 시드해 '1면 라인타공' 등 라벨이 얼굴을 덮지 않게 합니다.
     기본 자리(앵커 중심)가 막히면 .flip(점을 앵커에 두고 칩이 왼쪽으로 펼쳐짐)으로 비켜 놓고,
     그래도 막히면 숨깁니다. */
  const placed = [];
  if ((view === 'interior' || view === 'cut') && lab && lab.char && lab.char.visible && lab.charOn !== false
      && lab.group && lab.group.visible && !lab.blocked){
    const headJ = lab.char.userData && lab.char.userData.j && lab.char.userData.j.head;
    const skull = lab.char.getObjectByName ? lab.char.getObjectByName('char-head') : null;  /* 두상 중심(머리 관절보다 14cm 위) */
    const headObj = skull || headJ;
    if (headObj){
      headObj.getWorldPosition(tmpV);
      /* 정수리(두상 중심 + 약 16.5cm)를 함께 투영해 화면상 머리 반지름을 구합니다 —
         뷰포트·화각·캐릭터 키에 따라 달라지는 실제 두상 크기(약 56~64px 폭)에 맞춘 충돌 박스 */
      tmpHeadTop.copy(tmpV);
      tmpHeadTop.y += 0.165 * ((lab.char.scale && lab.char.scale.y) || 1);
      tmpV.project(camera);
      tmpHeadTop.project(camera);
      if (tmpV.z <= 1){
        const hx = (tmpV.x * 0.5 + 0.5) * w, hy = (-tmpV.y * 0.5 + 0.5) * h;
        const topY = (-tmpHeadTop.y * 0.5 + 0.5) * h;
        const hpad = Math.max(24, Math.min(64, Math.round(Math.abs(hy - topY) * 1.18)));
        placed.push({ l: hx - hpad, r: hx + hpad, t: hy - hpad, b: hy + hpad });
      }
    }
  }
  const off = (hs) => { if (hs._on !== false){ hs.el.classList.remove('on'); hs._on = false; } };
  const hit = (r) => placed.some(p => !(r.r < p.l || r.l > p.r || r.b < p.t || r.t > p.b));
  hotspots.forEach(hs => {
    /* '문' 뷰에서는 문을 정면으로 가리는 '시스템도어' 라벨을 숨깁니다 (문에 이미 포커스된 뷰) */
    if (view === 'door' && hs.label === '시스템도어'){ off(hs); return; }
    const scoped = hs.scope === 'all' || (hs.scope === 'in' && view === 'interior') || (hs.scope === 'out' && view !== 'interior');
    const innerOk = !hs.needInner || !!(parts.innerDoor && parts.innerDoor.visible);
    if (!show || !scoped || !innerOk){ off(hs); return; }
    tmpV.copy(hs.pos).project(camera);
    if (tmpV.z > 1){ off(hs); return; }
    const x = (tmpV.x * 0.5 + 0.5) * w;
    const y = (-tmpV.y * 0.5 + 0.5) * h;
    if (x < -40 || x > w + 40 || y < -20 || y > h + 20){ off(hs); return; }
    /* 라벨 크기는 처음 한 번만 읽습니다 — 매 프레임 offsetWidth 를 읽으면 레이아웃 재계산 */
    if (!hs._w || hs._wAt !== w){ hs._w = hs.el.offsetWidth || 0; hs._h = hs.el.offsetHeight || 0; hs._wAt = w; }
    const bw = hs._w, bh = hs._h;
    /* 기본 배치 — 앵커 중심(점 왼쪽 · 칩 오른쪽) */
    const rN = { l: x - bw / 2 - 3, r: x + bw / 2 + 3, t: y - bh / 2 - 2, b: y + bh / 2 + 2 };
    /* 뒤집힌 배치 — 점을 앵커에 두고 칩이 왼쪽으로 펼쳐집니다(.flip row-reverse) */
    const rF = { l: x - bw - 2, r: x + 5, t: y - bh / 2 - 2, b: y + bh / 2 + 2 };
    let flip, r;
    if (!hit(rN)){ flip = false; r = rN; }
    else if (!hit(rF)){ flip = true; r = rF; }
    else { off(hs); return; }
    placed.push(r);
    let tf;
    if (flip){
      tf = 'translate3d(' + (x - bw + 3).toFixed(1) + 'px, ' + (y - bh / 2).toFixed(1) + 'px, 0)';
    } else {
      tf = 'translate3d(' + x.toFixed(1) + 'px, ' + y.toFixed(1) + 'px, 0) translate(-50%, -50%)';
    }
    if (hs._flip !== flip){ hs.el.classList.toggle('flip', flip); hs._flip = flip; }
    if (hs._tf !== tf){ hs.el.style.transform = tf; hs._tf = tf; }
    if (hs._on !== true){ hs.el.classList.add('on'); hs._on = true; }
  });
}

/* ============================================================================
   [LAB] 악기 · 캐릭터 프로토타입  — 2026-12-04
   configurator-lab.html 전용. 라이브(configurator.html)·베타(configurator-beta.html)와
   완전히 분리된 테스트 모듈입니다.
   - 악기·장비 5종 프리셋(실제 비율) + 추천 사이즈 판정
   - 베오방음 시그니처 캐릭터(버건디 · 아이보리 · 다크그레이, 스튜디오 헤드폰)
   - 서기 / 앉기 / 연주 모션
   ============================================================================ */

const LAB_PAL = {
  wine:   '#641C26',
  wineHi: '#8B2C36',
  wineDk: '#4A1219',
  ivory:  '#F4F0E7',
  cream:  '#EAE2D4',
  ink:    '#2B2A28',
  ink2:   '#3A3D42',
  skin:   '#E7C0A0',
  hair:   '#241F1C',
  brass:  '#C9A45A',
  steel:  '#A6ACB2'
};

const lab = {
  inst: 'vocal',
  h: 175,                 // cm
  motion: 'play',
  on: true,               // 내 공간 체험 — 2026-12-12 첫 화면부터 마네킹·연주 모습 ON
  charOn: true,           // 캐릭터 표시
  bg: 'showroom',         // 배경 테마 (쇼룸 · 스튜디오 · 내 방) — 2026-12-12 쇼룸 기본
  bgGroup: null,
  bgCache: null,          // 한 번 만든 배경 그룹 보관 (전환 시 visible 만 바꿈)
  group: null,            // 리그(옮기고 돌리는 단위)
  inner: null,            // 프리셋을 만든 좌표계(부스 좌표) — 리그 안에서 피벗만큼 이동
  char: null,
  anchors: null,
  mic: null,
  cur: null,              // 현재 캐릭터 위치·회전 (리그 로컬)
  pose: null,             // 현재 관절 각
  lastStatus: '',
  /* ---- 직접 배치 (2026-12-04 2차) ---- */
  pivot: null,            // 필요 공간 사각형 중심 — 부스 좌표
  pos: null,              // { x, z, rot } 리그 배치(부스 좌표, m·rad)
  home: null,             // 원래 자리 — 초기화 값
  edit: false,            // 배치 모드
  drag: null,             // 드래그 중 { offsetX, offsetZ }
  gauge: null,            // 키 자 (씬 레벨)
  guide: null,            // 문 여닫이·벽 경계 바닥 표시 (씬 레벨)
  floor: null,            // 장비 외곽·필요 공간 바닥 표시 (리그 안)
  space: null,            // 마지막 계산 결과
  blocked: false,         // 지금 규격에 안 들어가 3D에 세우지 않은 상태 (벽 관통 0건)
  dims: {}                // 악기별 사용자 입력 규격 (가로 × 깊이, mm) — 비어 있으면 프리셋 기본값
};

/* ---- 프리셋 표: 필요 공간은 실제 배치 + 의자 뒤 여유(300mm)로 계산한 값
   solid = 장비가 실제로 차지하는 외곽(부스 뒤벽 기준 mm, x는 중앙 기준)
   size  = 사용자가 고칠 수 있는 장비 자체 규격(가로 × 깊이, mm).
           피아노·미디 책상은 집집마다 실물 크기가 달라 직접 입력합니다. ---- */
const LAB_INST = [
  {
    id:'vocal', name:'보컬', sub:'마이크 · 팝필터 · 보면대',
    need:{ w:1200, d:1400 }, ideal:{ w:1450, d:1700 },
    solid:{ w:1000, d:1050, cx:-95, cz:865 },
    seatedNote:'높은 스툴에 앉은 자세'
  },
  {
    id:'digital', name:'전자피아노', sub:'88건반 · 의자',
    need:{ w:1500, d:1500 }, ideal:{ w:1800, d:1800 },
    solid:{ w:1320, d:820, cx:0, cz:425 },
    size:{ w:1320, d:380, minW:900, maxW:2200, minD:250, maxD:900 },
    seatedNote:'건반 앞 의자에 앉은 자세'
  },
  {
    id:'upright', name:'업라이트 피아노', sub:'건반 · 의자',
    need:{ w:1700, d:1700 }, ideal:{ w:1900, d:1900 },
    solid:{ w:1520, d:1300, cx:0, cz:645 },
    size:{ w:1500, d:620, minW:1000, maxW:2200, minD:450, maxD:900 },
    seatedNote:'건반 앞 의자에 앉은 자세'
  },
  {
    id:'sax', name:'색소폰', sub:'연주 공간 · 악기 스탠드',
    need:{ w:1200, d:1300 }, ideal:{ w:1450, d:1600 },
    solid:{ w:880, d:760, cx:-110, cz:475 },
    seatedNote:'높은 스툴에 앉은 자세'
  },
  {
    id:'desk', name:'미디 책상', sub:'모니터 스피커 · 모니터 · 의자',
    need:{ w:1600, d:1600 }, ideal:{ w:1900, d:1850 },
    solid:{ w:1420, d:1200, cx:0, cz:595 },
    size:{ w:1400, d:700, minW:800, maxW:2400, minD:450, maxD:1100 },
    seatedNote:'책상 앞 의자에 앉은 자세'
  },
  {
    /* 전자드럼 — 심벌 · 스네어 · 킥패드 · 탐 · 드럼 의자 (2026-12-04)
       기본 실물 규격 1,400 × 1,200 · 사용자가 가로×깊이를 직접 고칠 수 있습니다 */
    id:'drum', name:'전자드럼', sub:'심벌 · 스네어 · 킥 · 의자',
    need:{ w:1700, d:1700 }, ideal:{ w:2000, d:2000 },
    solid:{ w:1400, d:1200, cx:0, cz:610 },
    size:{ w:1400, d:1200, minW:1000, maxW:2400, minD:800, maxD:1800 },
    seatedNote:'드럼 의자에 앉아 스틱으로 연주하는 자세'
  }
];
const LAB_SITTING = new Set(['digital', 'upright', 'desk', 'drum']);

function labBaseInst(){ return LAB_INST.find(p => p.id === lab.inst) || LAB_INST[0]; }
/* 사용자가 넣은 규격(없으면 프리셋 기본값). vocal·sax 는 규격 입력이 없습니다. */
function labSizeOf(id){
  const p = LAB_INST.find(x => x.id === id) || LAB_INST[0];
  if (!p.size) return null;
  const v = lab.dims[p.id];
  return {
    w: v ? v.w : p.size.w,
    d: v ? v.d : p.size.d
  };
}
/* 규격을 바꾸면 실제로 차지하는 외곽·필요 공간·권장 규격이 같은 차이만큼 함께 움직입니다.
   (벽·의자 여유는 그대로 두고, 장비가 커진 만큼만 늘립니다) */
function labPreset(){
  const p = labBaseInst();
  if (!p.size) return p;
  const sz = labSizeOf(p.id);
  const dw = sz.w - p.size.w, dd = sz.d - p.size.d;
  if (!dw && !dd) return p;
  return Object.assign({}, p, {
    size: sz,
    /* 장비는 뒤벽에 붙어 있으므로 깊이가 늘면 외곽 중심도 그 절반만큼 앞으로 */
    solid: Object.assign({}, p.solid, { w: p.solid.w + dw, d: p.solid.d + dd, cz: p.solid.cz + dd / 2 }),
    need: { w: p.need.w + dw, d: p.need.d + dd },
    ideal: { w: p.ideal.w + dw, d: p.ideal.d + dd }
  });
}

/* ---- 재질 · 도형 헬퍼 ---- */
function labStd(hex, opts = {}){
  return new THREE.MeshStandardMaterial(Object.assign({
    color: new THREE.Color(hex), roughness: 0.88, metalness: 0
  }, opts));
}
function labMetal(hex, rough = 0.35, met = 0.9){
  return new THREE.MeshStandardMaterial({
    color: new THREE.Color(hex), roughness: rough, metalness: met, envMapIntensity: 1.1
  });
}
function labMesh(geo, mat, x = 0, y = 0, z = 0){
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
function labBox(w, h, d, mat, x, y, z){
  return labMesh(new THREE.BoxGeometry(w, h, d), mat, x, y, z);
}
function labCyl(r1, r2, h, mat, x, y, z, seg = 20){
  return labMesh(new THREE.CylinderGeometry(r1, r2, h, seg), mat, x, y, z);
}
function labRoot(geo, mat, x, y, z){
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

/* 건반 텍스처 */
function labKeysTex(){
  const c = cv2d(1024, 128), g = c.getContext('2d');
  g.fillStyle = '#FBF8F1'; g.fillRect(0, 0, 1024, 128);
  const n = 36, kw = 1024 / n;
  g.strokeStyle = '#C9C2B2'; g.lineWidth = 2;
  for (let i = 1; i < n; i++){
    g.beginPath(); g.moveTo(i * kw, 0); g.lineTo(i * kw, 128); g.stroke();
  }
  const pat = [1, 1, 0, 1, 1, 1, 0];
  g.fillStyle = '#1E1F1D';
  for (let i = 0; i < n - 1; i++){
    if (pat[i % 7]) g.fillRect(i * kw + kw * 0.60, 0, kw * 0.50, 80);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAniso;
  return t;
}
/* 모니터 화면 텍스처 — 베오방음 톤 */
function labScreenTex(){
  const c = cv2d(512, 320), g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 512, 320);
  grad.addColorStop(0, '#1B1D1F'); grad.addColorStop(1, '#0F1113');
  g.fillStyle = grad; g.fillRect(0, 0, 512, 320);
  g.strokeStyle = 'rgba(244,240,231,.10)'; g.lineWidth = 1;
  for (let i = 1; i < 8; i++){ g.beginPath(); g.moveTo(0, i * 40); g.lineTo(512, i * 40); g.stroke(); }
  g.fillStyle = '#8B2C36';
  for (let i = 0; i < 46; i++){
    const h = 12 + Math.abs(Math.sin(i * 0.7) * 90) * (0.5 + Math.random() * 0.5);
    g.fillRect(20 + i * 10.4, 250 - h, 6, h);
  }
  g.fillStyle = 'rgba(244,240,231,.82)';
  g.font = '600 22px Pretendard, system-ui, sans-serif';
  g.fillText('BEO STUDIO', 24, 46);
  g.fillStyle = 'rgba(139,44,54,.9)';
  g.fillRect(24, 62, 120, 4);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAniso;
  return t;
}
/* 가슴 로고 */
function labLogoTex(){
  const c = cv2d(256, 112), g = c.getContext('2d');
  g.clearRect(0, 0, 256, 112);
  g.fillStyle = '#F4F0E7';
  g.font = '800 62px Pretendard, system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('BEO', 128, 60);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/* 라벨 — 밝은 벽 앞에서도 읽히도록 어두운 칩 배경을 깔아 그립니다 */
function labLabel(text, w = 0.42, h = 0.105){
  const c = cv2d(512, 128), g = c.getContext('2d');
  g.clearRect(0, 0, 512, 128);
  const r = 34;
  g.fillStyle = 'rgba(28,24,24,0.78)';
  g.beginPath();
  g.moveTo(r, 16); g.lineTo(512 - r, 16);
  g.quadraticCurveTo(512 - 8, 16, 512 - 8, 16 + r);
  g.lineTo(512 - 8, 112 - r);
  g.quadraticCurveTo(512 - 8, 112, 512 - r, 112);
  g.lineTo(r, 112);
  g.quadraticCurveTo(8, 112, 8, 112 - r);
  g.lineTo(8, 16 + r);
  g.quadraticCurveTo(8, 16, r, 16);
  g.closePath();
  g.fill();
  g.font = '700 54px Pretendard, "Apple SD Gothic Neo", system-ui, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = '#F8F2E9';
  g.fillText(text, 256, 66);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: false });
  const sp = new THREE.Sprite(m);
  sp.scale.set(w, h, 1);
  sp.renderOrder = 6;
  return sp;
}

/* ============================================================================
   캐릭터 — 베오방음 마스코트형 피규어 (2026-12-04 통합)
   · 둥근 비율(큰 머리 · 동글동글한 몸 · 짧은 목)로 친근하게
   · 큰 스튜디오 헤드폰(아이보리 밴드 · 버건디 패드) · 부드러운 눈·미소·볼터치
   · 버건디 BEO 스웨트셔츠 + 다크그레이 팬츠 + 아이보리 스니커즈
   · 기존 서기/앉기/연주 모션과 같은 관절 이름(root.userData.j)을 그대로 씁니다.
   · 1.75m 기준으로 만들고 키에 맞춰 통째로 스케일합니다.
   ============================================================================ */
/* 라테 — 반지름/높이 점을 돌려 매끈한 몸통 실루엣을 만듭니다 */
function labLathe(pts, mat, seg = 40){
  const v = pts.map(([r, y]) => new THREE.Vector2(Math.max(0.0008, r), y));
  const m = new THREE.Mesh(new THREE.LatheGeometry(v, seg), mat);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
/* 타원체 — 구를 축별로 늘려 피규어 특유의 매끈한 덩어리 */
function labBlob(r, mat, x, y, z, sx = 1, sy = 1, sz = 1, seg = 24){
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.max(12, Math.round(seg * 0.66))), mat);
  m.position.set(x, y, z);
  m.scale.set(sx, sy, sz);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
/* 두피를 감싸는 구 껍질 조각 — 머리카락 캡·앞머리·뒷머리 */
function labShell(r, mat, o){
  o = o || {};
  const geo = new THREE.SphereGeometry(
    r, o.seg || 44, o.rows || 24,
    o.ps == null ? 0 : o.ps, o.pl == null ? Math.PI * 2 : o.pl,
    o.ts == null ? 0 : o.ts, o.tl == null ? Math.PI * 0.5 : o.tl
  );
  const m = new THREE.Mesh(geo, mat);
  if (o.pos) m.position.set(o.pos[0], o.pos[1], o.pos[2]);
  if (o.scale) m.scale.set(o.scale[0], o.scale[1], o.scale[2]);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

function buildCharacter(){
  /* 미니멀 디자이너 토이 피규어 v3 — beo-character-v3.js */
  return LAB_CHARACTER_ENABLED ? buildCharacterV2() : null;
}

/* ============================================================================
   악기 · 장비
   ============================================================================ */
function labMicStand(g, x, z, mouthY, aimY){
  const M = { metal: labMetal('#3A3D42', 0.38, 0.85), dark: labStd('#26292C', { roughness: 0.6 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = aimY || 0;      // 붐이 캐릭터 쪽으로 비스듬히
  g.add(grp);
  /* 트라이포드 */
  for (let i = 0; i < 3; i++){
    const leg = labBox(0.028, 0.02, 0.36, M.metal, 0, 0.02, 0);
    leg.rotation.y = (i / 3) * Math.PI * 2;
    leg.rotation.x = 0.30;
    leg.position.set(Math.sin((i / 3) * Math.PI * 2) * 0.15, 0.05, Math.cos((i / 3) * Math.PI * 2) * 0.15);
    grp.add(leg);
  }
  grp.add(labCyl(0.045, 0.055, 0.05, M.metal, 0, 0.06, 0));
  const poleH = Math.max(0.8, mouthY - 0.20);
  grp.add(labCyl(0.0125, 0.0125, poleH, M.metal, 0, 0.08 + poleH / 2, 0));
  /* 붐 + 마이크 */
  const boom = new THREE.Group();
  boom.position.set(0, 0.08 + poleH, 0);   // 붐은 캐릭터 쪽(-Z)으로 뻗습니다
  grp.add(boom);
  const arm = labCyl(0.0085, 0.0085, 0.34, M.metal, 0, 0.02, -0.17);
  arm.rotation.x = Math.PI / 2;
  boom.add(arm);
  const mic = labMesh(new THREE.CapsuleGeometry(0.019, 0.072, 6, 14), M.dark, 0, 0.02, -0.36);
  mic.rotation.x = Math.PI / 2;
  boom.add(mic);
  const grille = labMesh(new THREE.SphereGeometry(0.023, 14, 12), labMetal('#8E9298', 0.5, 0.6), 0, 0.02, -0.400);
  boom.add(grille);
  /* 팝필터 */
  const ring = labMesh(new THREE.TorusGeometry(0.062, 0.006, 8, 26), M.dark, 0, 0.02, -0.462);
  boom.add(ring);
  const mesh = new THREE.Mesh(
    new THREE.CircleGeometry(0.060, 26),
    new THREE.MeshStandardMaterial({ color: new THREE.Color('#20232A'), roughness: 0.9, transparent: true, opacity: 0.5, side: THREE.DoubleSide })
  );
  mesh.position.set(0, 0.02, -0.47);
  boom.add(mesh);
  return { grp, mouthY };
}

function buildMusicStand(g, x, z, h){
  const M = { metal: labMetal('#3A3D42', 0.4, 0.85), sheet: labStd('#3B3B38', { roughness: 0.85 }), paper: labStd('#F4F0E7', { roughness: 0.92 }) };
  const grp = new THREE.Group();
  grp.position.set(x, 0, z);
  grp.rotation.y = 0.28;
  g.add(grp);
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = labBox(0.022, 0.018, 0.26, M.metal, Math.sin(a) * 0.10, 0.04, Math.cos(a) * 0.10);
    leg.rotation.y = a; leg.rotation.x = 0.34;
    grp.add(leg);
  }
  grp.add(labCyl(0.011, 0.011, h, M.metal, 0, h / 2 + 0.04, 0));
  const desk = new THREE.Group();
  desk.position.set(0, h + 0.05, 0);
  desk.rotation.x = -0.34;
  grp.add(desk);
  desk.add(labBox(0.38, 0.26, 0.012, M.sheet, 0, 0.085, 0));
  desk.add(labBox(0.30, 0.20, 0.004, M.paper, 0, 0.095, 0.010));
  desk.add(labBox(0.38, 0.012, 0.028, M.metal, 0, -0.045, 0.010));
  return grp;
}

/* 전자피아노 88건반 — 장비 몸체는 dev 그룹에 담아 사용자가 넣은 규격만큼 늘리고 줄입니다.
   기준: 1,320 × 380 (건반·스탠드·페달 포함). 의자는 규격과 무관하게 고정 폭. */
function buildDigitalPiano(g, backZ, W){
  const M = {
    body: labStd('#2E3134', { roughness: 0.55, metalness: 0.12 }),
    bodyHi: labStd('#3A3E42', { roughness: 0.5 }),
    leg: labMetal('#4A4E53', 0.4, 0.7),
    cushion: labStd(LAB_PAL.wine, { roughness: 0.85 }),
    benchLeg: labMetal('#3A3D42', 0.42, 0.8)
  };
  const sz = labSizeOf('digital') || { w: 1320, d: 380 };
  const kx = sz.w / 1320, kz = sz.d / 380;
  const z0 = 0.025;                       // 장비 뒤끝 — 벽에서 살짝 띄운 기존 모델 기준
  const dM = sz.d / 1000;
  const grp = new THREE.Group();
  g.add(grp);
  const dev = new THREE.Group();
  dev.position.set(0, 0, backZ + z0);
  dev.scale.set(kx, 1, kz);
  grp.add(dev);
  const cz = 0.16 - z0;
  dev.add(labBox(1.32, 0.115, 0.27, M.body, 0, 0.735, cz));
  /* 상판 컨트롤 스트립 */
  dev.add(labBox(1.30, 0.012, 0.06, M.bodyHi, 0, 0.795, cz - 0.095));
  /* 건반 */
  const keys = new THREE.Mesh(
    new THREE.PlaneGeometry(1.26, 0.155),
    new THREE.MeshStandardMaterial({ map: labKeysTex(), roughness: 0.55 })
  );
  keys.rotation.x = -Math.PI / 2;
  keys.position.set(0, 0.7935, cz + 0.055);
  dev.add(keys);
  /* 스탠드 */
  [-1, 1].forEach(s => {
    dev.add(labBox(0.055, 0.70, 0.34, M.leg, s * 0.60, 0.35, cz - 0.01));
  });
  dev.add(labBox(1.16, 0.05, 0.05, M.leg, 0, 0.20, cz - 0.01));
  /* 페달 */
  dev.add(labBox(0.20, 0.035, 0.11, M.bodyHi, 0, 0.02, cz + 0.34));
  /* 의자 — 깊은 피아노면 뒤로 같이 밀립니다 */
  const bz = backZ + dM + 0.39;
  grp.add(labBox(0.46, 0.055, 0.34, M.cushion, 0, 0.435, bz));
  grp.add(labBox(0.42, 0.03, 0.30, M.benchLeg, 0, 0.40, bz));
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sZ]) => {
    grp.add(labCyl(0.019, 0.019, 0.40, M.benchLeg, sx * 0.18, 0.20, bz + sZ * 0.13));
  });
  return {
    stand: { x: Math.min(0.48, W / 2 - 0.24), z: bz + 0.22, rot: Math.PI },
    seat:  { x: 0, z: bz, rot: Math.PI, h: 0.465 },
    need:  'digital'
  };
}

/* 업라이트 피아노 — 몸체는 뒤벽에 붙은 채 가로·깊이만 늘어납니다.
   기준: 1,500 × 620 · 높이 1,210 */
function buildUpright(g, backZ, W){
  const M = {
    body: labStd('#2A2622', { roughness: 0.34, metalness: 0.06 }),
    lid:  labStd('#332E29', { roughness: 0.30 }),
    trim: labStd(LAB_PAL.ivory, { roughness: 0.6 }),
    brass: labMetal(LAB_PAL.brass, 0.3, 0.95),
    cushion: labStd(LAB_PAL.wine, { roughness: 0.85 }),
    wood: labMetal('#3A342E', 0.45, 0.5)
  };
  const sz = labSizeOf('upright') || { w: 1500, d: 620 };
  const kx = sz.w / 1500, kz = sz.d / 620;
  const dM = sz.d / 1000;
  const grp = new THREE.Group();
  g.add(grp);
  const dev = new THREE.Group();
  dev.position.set(0, 0, backZ);
  dev.scale.set(kx, 1, kz);
  grp.add(dev);
  const cz = 0.31, fz = 0.72;                 // 뒤벽 기준 로컬 z
  dev.add(labBox(1.50, 1.19, 0.62, M.body, 0, 0.605, cz));
  dev.add(labBox(1.53, 0.035, 0.645, M.lid, 0, 1.21, cz - 0.004));
  /* 상단·하단 몰딩 */
  dev.add(labBox(1.505, 0.02, 0.625, M.trim, 0, 1.155, cz));
  /* 건반 베드 */
  dev.add(labBox(1.44, 0.085, 0.205, M.body, 0, 0.700, fz));
  const keys = new THREE.Mesh(
    new THREE.PlaneGeometry(1.34, 0.17),
    new THREE.MeshStandardMaterial({ map: labKeysTex(), roughness: 0.55 })
  );
  keys.rotation.x = -Math.PI / 2;
  keys.position.set(0, 0.7442, fz + 0.025);
  dev.add(keys);
  /* 건반 덮개 · 악보대 */
  dev.add(labBox(1.44, 0.15, 0.045, M.lid, 0, 0.815, fz - 0.085));
  const sheet = labBox(0.92, 0.022, 0.30, M.wood, 0, 1.00, fz - 0.085);
  sheet.rotation.x = -0.20;
  dev.add(sheet);
  /* 다리 · 하단 레일 */
  [-1, 1].forEach(s => dev.add(labBox(0.062, 0.34, 0.062, M.body, s * 0.67, 0.17, fz - 0.12)));
  dev.add(labBox(1.40, 0.06, 0.07, M.body, 0, 0.075, fz - 0.12));
  /* 페달 3 */
  [-0.10, 0, 0.10].forEach(dx => dev.add(labBox(0.035, 0.012, 0.16, M.brass, dx, 0.145, fz - 0.06)));
  /* 의자 — 깊은 피아노면 뒤로 같이 밀립니다 */
  const bz = backZ + dM + 0.50;
  grp.add(labBox(0.44, 0.075, 0.33, M.cushion, 0, 0.425, bz));
  grp.add(labBox(0.40, 0.035, 0.30, M.wood, 0, 0.385, bz));
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sZ]) => {
    grp.add(labBox(0.032, 0.375, 0.032, M.wood, sx * 0.17, 0.19, bz + sZ * 0.125));
  });
  return {
    stand: { x: Math.min(0.56, W / 2 - 0.24), z: bz + 0.20, rot: Math.PI },
    seat:  { x: 0, z: bz, rot: Math.PI, h: 0.455 }
  };
}

/* 색소폰 — 스탠드용/연주용 공용 모델 (0.95m) */
function labSaxModel(){
  const M = {
    brass: labMetal(LAB_PAL.brass, 0.26, 0.96),
    brassDk: labMetal('#A98338', 0.3, 0.9),
    dark: labStd('#22252A', { roughness: 0.5 })
  };
  const s = new THREE.Group();
  /* 몸통관 */
  const tube = labCyl(0.024, 0.026, 0.40, M.brass, 0, 0.58, 0);
  s.add(tube);
  /* 아래 U */
  const bow = labMesh(new THREE.TorusGeometry(0.058, 0.026, 10, 20, Math.PI), M.brass, 0, 0.378, 0);
  bow.rotation.z = Math.PI;
  s.add(bow);
  /* 벨 — U 끝에서 위로 벌어지며 살짝 앞·바꿀으로 (2026-12-09 비율 정리) */
  const bellGrp = new THREE.Group();
  bellGrp.position.set(0.058, 0.395, 0);
  bellGrp.rotation.set(-0.20, 0, -0.08);
  const bell = labMesh(new THREE.CylinderGeometry(0.068, 0.030, 0.245, 24, 1, true), M.brass, 0, 0.1225, 0);
  bell.material = new THREE.MeshStandardMaterial({
    color: new THREE.Color(LAB_PAL.brass), roughness: 0.26, metalness: 0.96, side: THREE.DoubleSide, envMapIntensity: 1.2
  });
  bellGrp.add(bell);
  const bellRim = labMesh(new THREE.TorusGeometry(0.068, 0.0075, 8, 26), M.brassDk, 0, 0.245, 0);
  bellRim.rotation.x = Math.PI / 2;
  bellGrp.add(bellRim);
  s.add(bellGrp);
  /* 높이 조절 받침 */
  s.add(labBox(0.034, 0.046, 0.016, M.brassDk, 0.002, 0.62, 0.028));
  /* 탈 + 마우스피스 */
  const neck = labCyl(0.013, 0.013, 0.15, M.brassDk, -0.012, 0.83, 0.028);
  neck.rotation.x = 0.55; neck.rotation.z = 0.18;
  s.add(neck);
  const mouth = labCyl(0.014, 0.017, 0.055, M.dark, -0.028, 0.90, 0.076);
  mouth.name = 'sax-mouth';
  mouth.rotation.x = 0.55;
  s.add(mouth);
  /* 키 — 손가락이 짚는 자리 (연주 모션에서 위아래로 눌립니다) */
  for (let i = 0; i < 9; i++){
    const k = labMesh(new THREE.SphereGeometry(0.0105, 8, 6), M.brassDk, 0.022, 0.44 + i * 0.038, 0.018);
    k.scale.set(1, 1, 0.55);
    k.name = 'sax-key-' + i;
    s.add(k);
  }
  s.add(labBox(0.046, 0.055, 0.018, M.brassDk, 0.004, 0.66, -0.028));
  return s;
}

function buildSaxSet(g, backZ, W){
  const M = { metal: labMetal('#3A3D42', 0.4, 0.85) };
  const grp = new THREE.Group();
  g.add(grp);
  const sx = -Math.min(0.42, W / 2 - 0.30), sz = backZ + 0.26;
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = labBox(0.022, 0.018, 0.30, M.metal, sx + Math.sin(a) * 0.11, 0.05, sz + Math.cos(a) * 0.11);
    leg.rotation.y = a; leg.rotation.x = 0.32;
    grp.add(leg);
  }
  grp.add(labCyl(0.028, 0.034, 0.30, M.metal, sx, 0.17, sz));
  const cradle = labMesh(new THREE.TorusGeometry(0.055, 0.008, 8, 20), M.metal, sx, 0.33, sz);
  cradle.rotation.x = Math.PI / 2;
  grp.add(cradle);
  const sax = labSaxModel();
  sax.position.set(sx, 0.02, sz);
  sax.rotation.y = -0.5;
  sax.rotation.z = -0.13;
  sax.userData.isSaxOnStand = true;
  grp.add(sax);
  /* 스툴 (앉기 전용) */
  const stool = new THREE.Group();
  stool.position.set(0, 0, backZ + 0.62);
  stool.add(labCyl(0.185, 0.185, 0.06, labStd(LAB_PAL.wine, { roughness: 0.88 }), 0, 0.64, 0));
  stool.add(labCyl(0.026, 0.026, 0.62, labMetal('#3A3D42', 0.4, 0.85), 0, 0.32, 0));
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = labBox(0.02, 0.016, 0.26, labMetal('#3A3D42', 0.4, 0.85), Math.sin(a) * 0.10, 0.03, Math.cos(a) * 0.10);
    leg.rotation.y = a; leg.rotation.x = 0.26;
    stool.add(leg);
  }
  stool.visible = false;
  g.add(stool);
  return {
    stand: { x: 0.12, z: backZ + 0.62, rot: 0 },
    seat:  { x: 0.12, z: backZ + 0.62, rot: 0, h: 0.665 },
    stool
  };
}

/* 미디 책상 */
function buildDesk(g, backZ){
  const M = {
    top: labStd('#C9B393', { roughness: 0.6 }),
    leg: labStd('#2E3134', { roughness: 0.62, metalness: 0.1 }),
    gear: labStd('#2B2E32', { roughness: 0.52, metalness: 0.15 }),
    cone: labStd('#D8D2C4', { roughness: 0.8 }),
    chair: labStd(LAB_PAL.ink, { roughness: 0.9 }),
    chairSeat: labStd(LAB_PAL.wine, { roughness: 0.86 }),
    metal: labMetal('#3A3D42', 0.4, 0.85)
  };
  /* 책상은 집집마다 실물이 달라 직접 입력 — 기준 1,400 × 700 */
  const sz = labSizeOf('desk') || { w: 1400, d: 700 };
  const kx = sz.w / 1400, kz = sz.d / 700;
  const dM = sz.d / 1000;
  const grp = new THREE.Group();
  g.add(grp);
  const dev = new THREE.Group();
  dev.position.set(0, 0, backZ);
  dev.scale.set(kx, 1, kz);
  grp.add(dev);
  const dz = 0.35;
  dev.add(labBox(1.40, 0.04, 0.70, M.top, 0, 0.75, dz));
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sZ]) => {
    dev.add(labBox(0.05, 0.73, 0.05, M.leg, sx * 0.65, 0.365, dz + sZ * 0.30));
  });
  /* 모니터 스피커 2 */
  [-1, 1].forEach(s => {
    dev.add(labBox(0.17, 0.25, 0.19, M.gear, s * 0.54, 0.895, dz - 0.14));
    const c = labCyl(0.045, 0.045, 0.012, M.cone, s * 0.54, 0.845, dz - 0.045);
    c.rotation.x = Math.PI / 2;
    dev.add(c);
    const tw = labCyl(0.018, 0.018, 0.012, M.cone, s * 0.54, 0.955, dz - 0.045);
    tw.rotation.x = Math.PI / 2;
    dev.add(tw);
  });
  /* 모니터 화면 */
  const screen = labBox(0.56, 0.34, 0.028, M.gear, 0, 1.16, dz - 0.20);
  screen.rotation.x = -0.10;
  dev.add(screen);
  const face = new THREE.Mesh(
    new THREE.PlaneGeometry(0.525, 0.305),
    new THREE.MeshStandardMaterial({ map: labScreenTex(), roughness: 0.35, emissive: new THREE.Color('#141618'), emissiveIntensity: 0.5 })
  );
  face.position.set(0, 1.16, dz - 0.184);
  face.rotation.x = -0.10;
  dev.add(face);
  dev.add(labBox(0.06, 0.30, 0.045, M.gear, 0, 0.92, dz - 0.24));
  /* 미디 건반 */
  dev.add(labBox(0.46, 0.035, 0.17, M.gear, -0.30, 0.787, dz + 0.20));
  const mk = new THREE.Mesh(
    new THREE.PlaneGeometry(0.43, 0.135),
    new THREE.MeshStandardMaterial({ map: labKeysTex(), roughness: 0.55 })
  );
  mk.rotation.x = -Math.PI / 2;
  mk.position.set(-0.30, 0.8055, dz + 0.20);
  dev.add(mk);
  dev.add(labBox(0.10, 0.02, 0.14, M.gear, 0.28, 0.78, dz + 0.20));
  /* 의자 — 깊은 책상이면 뒤로 같이 밀립니다 */
  const cz = backZ + dM + 0.36;
  grp.add(labBox(0.46, 0.06, 0.44, M.chairSeat, 0, 0.45, cz));
  const back = labBox(0.42, 0.32, 0.06, M.chair, 0, 0.63, cz + 0.20);
  back.rotation.x = 0.10;
  grp.add(back);
  grp.add(labCyl(0.032, 0.032, 0.42, M.metal, 0, 0.23, cz));
  grp.add(labBox(0.42, 0.03, 0.06, M.metal, 0, 0.03, cz));
  return {
    stand: { x: 0.52, z: cz + 0.08, rot: Math.PI },
    seat:  { x: 0, z: cz, rot: Math.PI, h: 0.48 }
  };
}

/* 전자드럼 — 2026-12-04 추가.
   기준 1,400 × 1,200 (가로 × 깊이). 사용자가 규격을 고치면 랙·스탠드·의자 간격만
   늘고 패드·심벌 지름은 실제 크기 그대로 둡니다(패드가 타원으로 찌그러지지 않게). */
function buildDrumKit(g, backZ, W){
  const M = {
    pad:    labStd('#26292C', { roughness: 0.78 }),
    padTop: labStd('#3B4046', { roughness: 0.52, metalness: 0.08 }),
    head:   labStd('#D9D4C8', { roughness: 0.82 }),
    rim:    labStd('#5E656D', { roughness: 0.42, metalness: 0.45 }),
    metal:  labMetal('#3A3D42', 0.36, 0.88),
    cym:    labMetal('#B99A62', 0.30, 0.92),
    cymDk:  labMetal('#8F7746', 0.36, 0.90),
    mod:    labStd('#23262A', { roughness: 0.55, metalness: 0.12 }),
    seat:   labStd(LAB_PAL.wine, { roughness: 0.90 }),
    seatDk: labStd(LAB_PAL.ink, { roughness: 0.90 }),
    light:  new THREE.MeshStandardMaterial({ color: new THREE.Color('#2E9C86'), emissive: new THREE.Color('#2E9C86'), emissiveIntensity: 0.55, roughness: 0.4 })
  };
  const sz = labSizeOf('drum') || { w: 1400, d: 1200 };
  const sx = sz.w / 1400, szz = sz.d / 1200;
  const grp = new THREE.Group();
  g.add(grp);
  const dev = new THREE.Group();
  dev.position.set(0, 0, backZ);
  grp.add(dev);
  const X = v => v * sx, Z = v => v * szz;

  /* 연주자 쪽(–z)으로 기울인 고무 패드 (스네어·탐) */
  const pad = (r, x, y, z, tilt = -0.42, thick = 0.075) => {
    const o = new THREE.Group();
    o.position.set(X(x), y, Z(z));
    o.rotation.x = tilt;
    o.add(labCyl(r, r * 0.94, thick, M.pad, 0, 0, 0, 30));
    o.add(labCyl(r * 0.95, r * 0.95, 0.012, M.padTop, 0, thick / 2 + 0.003, 0, 30));
    const rim = labMesh(new THREE.TorusGeometry(r * 0.98, 0.011, 8, 32), M.rim, 0, thick / 2 - 0.004, 0);
    rim.rotation.x = Math.PI / 2;
    o.add(rim);
    dev.add(o);
    return o;
  };
  /* 심벌 — 얇은 원판 + 가운데 벨 */
  const cymbal = (r, x, y, z, tiltX = -0.22, tiltZ = 0) => {
    const o = new THREE.Group();
    o.position.set(X(x), y, Z(z));
    o.rotation.set(tiltX, 0, tiltZ);
    o.add(labCyl(r, r * 0.99, 0.012, M.cym, 0, 0, 0, 34));
    const bell = labMesh(new THREE.SphereGeometry(r * 0.30, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), M.cymDk, 0, 0.004, 0);
    bell.scale.y = 0.42;
    o.add(bell);
    dev.add(o);
    return o;
  };
  /* 스탠드 — 폴 + 삼발이 */
  const stand = (x, z, h, r = 0.011) => {
    const o = new THREE.Group();
    o.position.set(X(x), 0, Z(z));
    dev.add(o);
    o.add(labCyl(r, r, h, M.metal, 0, h / 2, 0, 12));
    for (let i = 0; i < 3; i++){
      const a = (i / 3) * Math.PI * 2;
      const leg = labBox(0.02, 0.016, 0.30, M.metal, Math.sin(a) * 0.10, 0.05, Math.cos(a) * 0.10);
      leg.rotation.y = a; leg.rotation.x = 0.34;
      o.add(leg);
    }
    return o;
  };

  /* ---- 킥 타워 (연주자 정면 바닥) — 몸체 + 연주자 쪽 둥근 헤드 ---- */
  const kickZ = 0.84, kickY = 0.26;
  const kick = new THREE.Group();
  dev.add(kick);
  const shell = labStd('#33262A', { roughness: 0.52, metalness: 0.10 });
  kick.add(labBox(0.38, 0.34, 0.30, shell, 0, kickY, Z(kickZ)));
  /* 드럼헤드 쪽(연주자 반대면)에 BEO 명판 — 관객 쪽에서 보이는 베이스드럼 앞면 */
  const klogo = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.105), new THREE.MeshStandardMaterial({
    map: labLogoTex(), transparent: true, roughness: 0.75, metalness: 0.05,
    depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2
  }));
  klogo.position.set(0, kickY + 0.01, Z(kickZ) + 0.1515);
  kick.add(klogo);
  const head = labMesh(new THREE.CylinderGeometry(0.155, 0.155, 0.014, 28), M.head, 0, kickY, Z(kickZ) - 0.155);
  head.rotation.x = Math.PI / 2;
  kick.add(head);
  const hrim = labMesh(new THREE.TorusGeometry(0.157, 0.012, 8, 30), M.rim, 0, kickY, Z(kickZ) - 0.158);
  kick.add(hrim);
  /* 킥 다리 2 + 페달 */
  [-1, 1].forEach(s => {
    const leg = labBox(0.03, 0.03, 0.34, M.metal, s * 0.17, 0.08, Z(kickZ) + 0.02);
    leg.rotation.x = 0.28;
    kick.add(leg);
  });
  dev.add(labBox(0.15, 0.024, 0.32, M.metal, 0, 0.012, Z(kickZ) - 0.34));
  const beater = labCyl(0.011, 0.011, 0.19, M.metal, 0, 0.11, Z(kickZ) - 0.26, 10);
  beater.rotation.x = -0.45;
  dev.add(beater);

  /* ---- 탐 2 — 킥 위에 암으로 얹음 ---- */
  [-0.16, 0.15].forEach((x, i) => {
    const arm = labCyl(0.009, 0.009, 0.30, M.metal, X(x), 0.60, Z(kickZ) - 0.02, 10);
    arm.rotation.x = 0.34;
    dev.add(arm);
    pad(i ? 0.125 : 0.135, x, 0.92 + i * 0.02, kickZ - 0.16, -0.48, 0.070);
  });

  /* ---- 스네어 (왼쪽 무릎 앞) ---- */
  stand(-0.20, 0.56, 0.50, 0.010);
  pad(0.155, -0.20, 0.60, 0.56, -0.38);

  /* ---- 하이햇 (왼쪽 끝) ---- */
  stand(-0.50, 0.60, 0.92, 0.010);
  cymbal(0.145, -0.50, 0.94, 0.60, -0.10, 0.05);
  cymbal(0.145, -0.50, 0.895, 0.60, -0.10, -0.05);

  /* ---- 크래시 · 라이드 ---- */
  stand(-0.44, 0.92, 1.24, 0.011);
  cymbal(0.175, -0.44, 1.26, 0.92, -0.26, 0.10);
  stand(0.44, 0.88, 1.10, 0.011);
  cymbal(0.195, 0.44, 1.12, 0.88, -0.20, -0.10);

  /* ---- 사운드 모듈 (오른쪽 · 화면이 연주자 쪽) ---- */
  stand(0.46, 1.00, 0.92, 0.010);
  const mod = new THREE.Group();
  mod.position.set(X(0.46), 0.99, Z(1.00));
  mod.rotation.x = 0.30;
  mod.rotation.y = Math.PI - 0.42;
  dev.add(mod);
  mod.add(labBox(0.26, 0.15, 0.055, M.mod, 0, 0, 0));
  mod.add(labBox(0.17, 0.075, 0.008, M.light, 0, 0.018, 0.031));
  [-0.075, -0.045, -0.015, 0.015, 0.045, 0.075].forEach(x => {
    mod.add(labCyl(0.008, 0.008, 0.012, M.rim, x, -0.052, 0.032, 10));
  });

  /* ---- 드럼 의자 (연주자가 벽을 등지고 앉는 자리) ---- */
  const throneZ = 0.32;
  const seatY = 0.555;
  dev.add(labCyl(0.185, 0.185, 0.075, M.seat, 0, seatY, Z(throneZ), 26));
  dev.add(labCyl(0.19, 0.19, 0.016, M.seatDk, 0, seatY - 0.046, Z(throneZ), 26));
  dev.add(labCyl(0.030, 0.030, seatY - 0.09, M.metal, 0, (seatY - 0.09) / 2 + 0.02, Z(throneZ), 14));
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = labBox(0.024, 0.018, 0.30, M.metal, Math.sin(a) * 0.11, 0.03, Z(throneZ) + Math.cos(a) * 0.11);
    leg.rotation.y = a; leg.rotation.x = 0.28;
    dev.add(leg);
  }

  return {
    stand: { x: Math.min(0.60, W / 2 - 0.24), z: backZ + Z(0.46), rot: 0 },
    seat:  { x: 0, z: backZ + Z(throneZ), rot: 0, h: seatY }
  };
}

/* 보컬 세트 */
function buildVocal(g, backZ, W, hM){
  const singerZ = backZ + 0.58;
  const singerX = -0.12;
  const mouthY = 0.877 * hM;   /* 아담한 피규어의 입 높이(1.75m 기준 1.53m) */
  labMicStand(g, singerX + 0.34, singerZ + 0.62, mouthY, 0.30);
  buildMusicStand(g, -Math.min(0.44, W / 2 - 0.28), backZ + 0.50, Math.min(1.18, 0.66 * hM));
  const stool = new THREE.Group();
  stool.position.set(singerX, 0, singerZ);
  stool.add(labCyl(0.185, 0.185, 0.06, labStd(LAB_PAL.wine, { roughness: 0.88 }), 0, 0.64, 0));
  stool.add(labCyl(0.19, 0.19, 0.02, labStd(LAB_PAL.ink, { roughness: 0.9 }), 0, 0.605, 0));
  stool.add(labCyl(0.026, 0.026, 0.62, labMetal('#3A3D42', 0.4, 0.85), 0, 0.32, 0));
  for (let i = 0; i < 3; i++){
    const a = (i / 3) * Math.PI * 2;
    const leg = labBox(0.02, 0.016, 0.26, labMetal('#3A3D42', 0.4, 0.85), Math.sin(a) * 0.10, 0.03, Math.cos(a) * 0.10);
    leg.rotation.y = a; leg.rotation.x = 0.26;
    stool.add(leg);
  }
  stool.visible = false;
  g.add(stool);
  return {
    stand: { x: singerX, z: singerZ, rot: 0 },
    seat:  { x: singerX, z: singerZ, rot: 0, h: 0.665 },
    stool
  };
}

/* ============================================================================
   배치 · 판정
   ============================================================================ */
function labDisposeTree(root){
  if (!root) return;
  root.traverse(o => {
    if (o.isMesh || o.isLine || o.isSprite || o.isPoints){
      if (o.geometry) o.geometry.dispose();
      if (o.material){
        const ms = Array.isArray(o.material) ? o.material : [o.material];
        ms.forEach(m => {
          /* 캐릭터 v2 모듈의 공용 캔버스 텍스처(_keep)는 지우지 않습니다 — 다음 리그가 그대로 씁니다 (2026-12-19). */
          if (m.map && !(m.map.userData && m.map.userData._keep)) m.map.dispose();
          m.dispose();
        });
      }
    }
  });
}

function labClear(){
  if (lab.inner) labGhostSet(false);       /* 반투명 경고 재질을 원래 재질로 돌려놓고 정리 */
  if (lab.group){ labDisposeTree(lab.group); scene.remove(lab.group); }
  [lab.gauge, lab.guide].forEach(gr => { if (gr){ labDisposeTree(gr); scene.remove(gr); } });
  lab.group = null; lab.inner = null; lab.char = null; lab.anchors = null; lab.heldSax = null;
  lab.heldSticks = null; lab._sticksFor = null;
  lab.gauge = null; lab.guide = null; lab.floor = null; lab.heightGauge = null;
  lab.clearBand = null; lab.clearLine = null;
}

/* ============================================================================
   직접 배치 (2차, 2026-12-04)
   · 리그(rig) = 프리셋 한 벌(장비 + 사람). 필요 공간 사각형 중심을 피벗으로 돌립니다.
   · 판정 = 내벽 경계 / 문 여닫이 90° 반경 / 사람이 벽에 닿는지 / 실제 남는 바닥
   ============================================================================ */
const LAB_PAD = 0.004;               // 내벽에서 최소 이격(m)
const LAB_BODY_R = 0.23;             // 사람 몸통 반경(m) — 벽·문 간섭 판정
function labDoorLeaf(){ return doorWidthM() - 2*DOOR_JAMB - 2*DOOR_GAP; } // 문짝 폭(m) — 여닫이 반경(문틀 개구부 안쪽)

function labPivotZ(){ return 0.02 + labPreset().need.d / 2000; }

/* 회전 좌표계 변환 — 리그 로컬 ↔ 부스 좌표 */
function labPt(cx, cz, lx, lz, rot){
  const s = Math.sin(rot), c = Math.cos(rot);
  return { x: cx + lx * c + lz * s, z: cz - lx * s + lz * c };
}
function labAabbFor(rect, rot){
  const s = Math.abs(Math.sin(rot)), c = Math.abs(Math.cos(rot));
  return { hw: (c * rect.w + s * rect.d) / 2, hd: (s * rect.w + c * rect.d) / 2 };
}
function labLocalSolid(){
  const p = labPreset(), s = p.solid, pz = labPivotZ();
  return { x: s.cx / 1000, z: s.cz / 1000 - pz, w: s.w / 1000, d: s.d / 1000 };
}
/* 점유 사각형 — 장비 실면적과 필요 공간(의자·연주 여유)을 합친 것.
   뒤벽 쪽에서 장비가 필요 공간보다 조금 삐져나오는 프리셋이 있어, 벽 밀착 판정은 이 사각형으로 합니다. */
function labLocalOcc(){
  const p = labPreset(), s = p.solid, pz = labPivotZ();
  const nw = p.need.w / 2000, nd = p.need.d / 2000;
  const sx = s.cx / 1000, sz = s.cz / 1000 - pz;
  const shw = s.w / 2000, shd = s.d / 2000;
  const x0 = Math.min(-nw, sx - shw), x1 = Math.max(nw, sx + shw);
  const z0 = Math.min(-nd, sz - shd), z1 = Math.max(nd, sz + shd);
  return { x: (x0 + x1) / 2, z: (z0 + z1) / 2, w: x1 - x0, d: z1 - z0 };
}
function labSolidWorld(){
  const sl = labLocalSolid();
  const c = labPt(lab.pos.x, lab.pos.z, sl.x, sl.z, lab.pos.rot);
  return { x: c.x, z: c.z, w: sl.w, d: sl.d, rot: lab.pos.rot };
}
/* 장비·필요 공간이 내벽을 넘지 않게 잡아 줍니다.
   기본은 점유 사각형(장비+필요 공간) 기준, 그게 부스보다 크면 장비 실면적 기준으로 완화합니다.
   (필요 공간은 안내용 사각형이고, 벽을 뚫으면 안 되는 것은 실제 장비이기 때문)
   안내 사각형에 맞춰 끌어오면 문짝 여닫이 반경에 걸리는 경우에도 — 실제 장비 기준으로는 문짝을
   피할 수 있으면 그 자리를 허용합니다 (2026-12-24 #3809-2). */
function labSolidInFan(pos, sl, fan){
  if (!fan) return false;
  const c = labPt(pos.x, pos.z, sl.x, sl.z, pos.rot);
  return labRectFanHit({ x: c.x, z: c.z, w: sl.w, d: sl.d, rot: pos.rot }, fan);
}
function labClampPos(pos){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const occ = labLocalOcc(), sl = labLocalSolid();
  const fitsIn = (o) => {
    const a = labAabbFor({ w: o.w, d: o.d }, pos.rot);
    return !(a.hw * 2 > W - LAB_PAD * 2 || a.hd * 2 > D - LAB_PAD * 2);
  };
  const clampIn = (o) => {
    const a = labAabbFor({ w: o.w, d: o.d }, pos.rot);
    const c = labPt(0, 0, o.x, o.z, pos.rot);          // 사각형 중심의 월드 오프셋
    const lx = Math.max(0, W / 2 - a.hw - LAB_PAD);
    const lz = Math.max(0, D / 2 - a.hd - LAB_PAD);
    const cx = Math.max(-lx, Math.min(lx, pos.x + c.x));
    const cz = Math.max(-lz, Math.min(lz, pos.z + c.z));
    let rot = pos.rot;
    while (rot > Math.PI) rot -= Math.PI * 2;
    while (rot <= -Math.PI) rot += Math.PI * 2;
    return { x: cx - c.x, z: cz - c.z, rot };
  };
  const occFits = fitsIn(occ);
  const out = clampIn(occFits ? occ : sl);
  const fan = labDoorFanFor(W, D);
  if (occFits && fan && labSolidInFan(out, sl, fan) && fitsIn(sl)){
    const alt = clampIn(sl);
    if (!labSolidInFan(alt, sl, fan)) return alt;
  }
  return out;
}

/* 문 여닫이 — 경첩에서 문짝 폭 반경으로 안쪽 90° 부채꼴.
   안쪽 문짝은 2짝 도어(플러스·더블)에만 있습니다 — 슈퍼싱글 1짝 문은 3D 에서 바깥으로 110° 열려
   실내 여닫이 공간이 없습니다 (2026-12-21 #3516: 문짝과 판정 기준을 3D 와 같게). */
function labHasInnerSwing(){ return dblFace('front'); }
function labDoorFanFor(Wm, Dm){
  if (!labHasInnerSwing()) return null;
  const dwm = doorWidthM();
  const x0 = state.door === 'left' ? (Wm / 2 - T - 0.02 - dwm)
    : (state.door === 'right' ? (-Wm / 2 + T + 0.02) : (-dwm / 2));
  const hingeLocal = state.hinge === 'right' ? (x0 + 0.015) : (x0 + dwm - 0.015);
  const hx = -hingeLocal;                       // 정면 벽은 rotY=π → 월드 x 부호 반전
  const cx = -(x0 + dwm / 2);                   // 문 개구부 중심
  return { x: hx, z: Dm / 2 - 0.02, r: labDoorLeaf(), sx: Math.sign(cx - hx) || 1 };
}
function labDoorFan(){
  const inn = innerDims();
  return labDoorFanFor(inn.w / 1000, inn.d / 1000);
}
function labInFan(px, pz, f){
  if (!f) return false;
  const dx = px - f.x, dz = pz - f.z;
  if (dz > 0.005) return false;
  if (dx * f.sx < -0.005) return false;
  return dx * dx + dz * dz <= f.r * f.r;
}
function labRectFanHit(rect, fan){
  if (!fan) return false;
  const N = 8;
  for (let i = 0; i <= N; i++){
    for (let j = 0; j <= N; j++){
      const lx = -rect.w / 2 + rect.w * i / N;
      const lz = -rect.d / 2 + rect.d * j / N;
      const p = labPt(rect.x, rect.z, lx, lz, rect.rot);
      if (labInFan(p.x, p.z, fan)) return true;
    }
  }
  return false;
}
function labPersonWorld(){
  const ch = lab.char;
  if (!ch || !lab.pos) return null;
  return labPt(lab.pos.x, lab.pos.z, ch.position.x, ch.position.z, lab.pos.rot);
}

/* 배치 기준 공간 계산 — 필요 공간 여유 · 실제 남는 바닥 · 문/사람 간섭 */
function labSpace(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const p = labPreset(), need = p.need;
  const a = labAabbFor({ w: need.w / 1000, d: need.d / 1000 }, (lab.pos && lab.pos.rot) || 0);
  const px = lab.pos ? lab.pos.x : 0, pz = lab.pos ? lab.pos.z : 0;
  const gap = {
    left: (px - a.hw) + W / 2,
    right: W / 2 - (px + a.hw),
    back: (pz - a.hd) + D / 2,
    front: D / 2 - (pz + a.hd)
  };
  const minGap = Math.min(gap.left, gap.right, gap.back, gap.front);
  const sl = labLocalSolid();
  const solidArea = sl.w * sl.d;
  const floorArea = W * D;
  const freeArea = Math.max(0, floorArea - solidArea);
  const freePct = floorArea > 0 ? Math.max(0, Math.min(99, Math.round(freeArea / floorArea * 100))) : 0;
  const fan = labDoorFan();
  const doorHit = (fan && lab.pos) ? labRectFanHit(labSolidWorld(), fan) : false;
  const pw = labPersonWorld();
  let personGap = 9;
  if (pw){
    personGap = Math.min(pw.x + W / 2, W / 2 - pw.x, pw.z + D / 2, D / 2 - pw.z) - LAB_BODY_R;
  }
  const fit = labFit();
  /* 벽 여유 = 장비 실면적에서 좌·우 내벽까지의 거리 (뒤벽에 붙이는 피아노·책상은 뒤쪽 여유를 보지 않습니다) */
  const clear = labSolidClear();
  const sideClear = Math.min(clear.left, clear.right);
  const minClear = sideClear;
  const minAny = Math.min(clear.left, clear.right, clear.back, clear.front);
  let status = 'ok';
  if (!fit.fits) status = 'blocked';
  else if (sideClear < LAB_TIGHT_MM / 1000 || personGap < 0.03) status = 'narrow';
  else if (doorHit || minAny + 1e-4 < LAB_MIN_CLEAR_MM / 1000) status = 'caution';
  else if (fit.roomy) status = 'roomy';
  /* 문짝 충돌·수 mm 벽 여유는 배치 모드가 아니어도 '주의'로 알립니다 — 배지와 경고가 어긋나지 않게 */
  const warn = [];
  if (doorHit) warn.push('door');
  if (personGap < 0.03) warn.push('person');
  return { status, gap, minGap, minClear, minAny, clear, freeArea, freePct, doorHit, personHit: false, personGap, fit, need, warn };
}

/* ---- 바닥 표시 ---- */
function labAddLoop(parent, pts, color, dashed = false, opacity = 1, y = 0.01){
  const geo = new THREE.BufferGeometry().setFromPoints(pts.map(q => new THREE.Vector3(q[0], y, q[1])));
  const mat = dashed
    ? new THREE.LineDashedMaterial({ color, dashSize: 0.075, gapSize: 0.055, transparent: true, opacity })
    : new THREE.LineBasicMaterial({ color, transparent: true, opacity });
  const line = new THREE.LineLoop(geo, mat);
  if (dashed) line.computeLineDistances();
  line.renderOrder = 3;
  parent.add(line);
  return line;
}

/* 리그 안 — 장비 외곽(실면적) + 필요 공간 사각형 */
function labDrawFloor(){
  const rig = lab.group;
  if (!rig) return;
  if (lab.floor){ labDisposeTree(lab.floor); rig.remove(lab.floor); }
  const f = new THREE.Group();
  f.name = 'lab-floor';
  rig.add(f);
  lab.floor = f;

  const sl = labLocalSolid();
  const solidFill = new THREE.Mesh(
    new THREE.PlaneGeometry(sl.w, sl.d),
    new THREE.MeshBasicMaterial({ color: 0x2E9C86, transparent: true, opacity: 0.12, depthWrite: false })
  );
  solidFill.rotation.x = -Math.PI / 2;
  solidFill.position.set(sl.x, 0.006, sl.z);
  solidFill.renderOrder = 2;
  f.add(solidFill);
  lab.solidFill = solidFill;
  const hw = sl.w / 2, hd = sl.d / 2;
  lab.solidLine = labAddLoop(f, [
    [sl.x - hw, sl.z - hd], [sl.x + hw, sl.z - hd], [sl.x + hw, sl.z + hd], [sl.x - hw, sl.z + hd]
  ], 0x2E9C86, false, 0.85, 0.009);

  const n = labPreset().need;
  const nw = n.w / 2000, nd = n.d / 2000;
  lab.needLine = labAddLoop(f, [[-nw, -nd], [nw, -nd], [nw, nd], [-nw, nd]], 0x2E9C86, true, 0.95, 0.012);
  const dotMat = new THREE.MeshBasicMaterial({ color: 0x2E9C86 });
  lab.needDots = [];
  [[-nw, -nd], [nw, -nd], [nw, nd], [-nw, nd]].forEach(([x, z]) => {
    const d = new THREE.Mesh(new THREE.CircleGeometry(0.022, 12), dotMat);
    d.rotation.x = -Math.PI / 2;
    d.position.set(x, 0.013, z);
    f.add(d);
    lab.needDots.push(d);
  });
}

/* 씬 레벨 — 내벽 경계 + 문 여닫이 반경 (배치 모드에서만 보입니다) */
function labDrawGuide(){
  if (lab.guide){ labDisposeTree(lab.guide); scene.remove(lab.guide); }
  const gr = new THREE.Group();
  gr.name = 'lab-guide';
  scene.add(gr);
  lab.guide = gr;

  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  /* 내벽 경계 — 벽 안쪽 면 그대로 (2026-12-22: 기존 30mm 띠는 최소 이격 50mm 띠로 대체) */
  labAddLoop(gr, [[-W/2 + 0.004, -D/2 + 0.004], [W/2 - 0.004, -D/2 + 0.004], [W/2 - 0.004, D/2 - 0.004], [-W/2 + 0.004, D/2 - 0.004]], 0x8C7B68, true, 0.7, 0.015);

  /* 벽 최소 이격 50mm (LAB_MIN_CLEAR_MM) — 벽에서 50mm 안쪽까지의 띠.
     장비·사람이 이 띠를 밟으면 labPaintFloor 에서 붉게 바뀝니다. */
  {
    const C = LAB_MIN_CLEAR_MM / 1000;
    const sh = new THREE.Shape();
    sh.moveTo(-W/2, -D/2); sh.lineTo(W/2, -D/2); sh.lineTo(W/2, D/2); sh.lineTo(-W/2, D/2); sh.closePath();
    const hole = new THREE.Path();
    hole.moveTo(-W/2 + C, -D/2 + C); hole.lineTo(W/2 - C, -D/2 + C);
    hole.lineTo(W/2 - C, D/2 - C); hole.lineTo(-W/2 + C, D/2 - C); hole.closePath();
    sh.holes.push(hole);
    const band = new THREE.Mesh(new THREE.ShapeGeometry(sh), new THREE.MeshBasicMaterial({
      color: 0xB08C46, transparent: true, opacity: 0.14, depthWrite: false, side: THREE.DoubleSide
    }));
    band.rotation.x = -Math.PI / 2;          /* shape(x, y) → world(x, 0, -y) */
    band.position.y = 0.011;
    band.renderOrder = 2;
    gr.add(band);
    lab.clearBand = band;
    lab.clearLine = labAddLoop(gr, [[-W/2 + C, -D/2 + C], [W/2 - C, -D/2 + C], [W/2 - C, D/2 - C], [-W/2 + C, D/2 - C]], 0xB08C46, true, 0.85, 0.017);
    const cl = guideLabel(`최소 이격 ${LAB_MIN_CLEAR_MM}mm`, 0.6);
    cl.position.set(-W/2 + C + 0.40, 0.10, D/2 - 0.14);   /* 앞벽 안쪽 — 배치 시점에서 가장 잘 보이는 자리 */
    gr.add(cl);
  }

  const fan = labDoorFan();
  if (fan){
    const seg = 26;
    const verts = [];
    const arc = [];
    for (let i = 0; i <= seg; i++){
      const t = i / seg * Math.PI / 2;
      const x = fan.x + fan.sx * fan.r * Math.cos(t);
      const z = fan.z - fan.r * Math.sin(t);
      arc.push([x, z]);
      if (i < seg){
        verts.push(fan.x, 0.008, fan.z, x, 0.008, z,
          fan.x + fan.sx * fan.r * Math.cos(t + Math.PI / (2 * seg)), 0.008, fan.z - fan.r * Math.sin(t + Math.PI / (2 * seg)));
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    const fanMesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({
      color: 0xB08C46, transparent: true, opacity: 0.26, side: THREE.DoubleSide, depthWrite: false
    }));
    fanMesh.renderOrder = 2;
    gr.add(fanMesh);
    lab.fanMesh = fanMesh;
    lab.fanArc = labAddLoop(gr, arc, 0xB08C46, false, 0.95, 0.016);
    /* 안쪽 문짝 — 경첩에서 문짝 폭 반경으로 90° 부채꼴임을 두 모서리 선으로 분명히 */
    const rayMat = new THREE.LineBasicMaterial({ color: 0xB08C46, transparent: true, opacity: 0.85 });
    [[fan.x + fan.sx * fan.r, fan.z], [fan.x, fan.z - fan.r]].forEach(([ex, ez]) => {
      const rg = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(fan.x, 0.0165, fan.z), new THREE.Vector3(ex, 0.0165, ez)]);
      gr.add(new THREE.Line(rg, rayMat));
    });
    const hinge = new THREE.Mesh(new THREE.CircleGeometry(0.028, 14), new THREE.MeshBasicMaterial({ color: 0xB08C46 }));
    hinge.rotation.x = -Math.PI / 2;
    hinge.position.set(fan.x, 0.018, fan.z);
    gr.add(hinge);
    lab.fanHinge = hinge;
    /* 문 여닫이 반경 라벨 */
    const la = Math.PI / 4;
    const fi = guideLabel(`문 여닫이 90° · ${Math.round(fan.r * 1000)}mm`, 0.58);
    fi.position.set(fan.x + fan.sx * fan.r * 0.66 * Math.cos(la), 0.11, fan.z - fan.r * 0.66 * Math.sin(la));
    gr.add(fi);
  } else {
    lab.fanMesh = null; lab.fanArc = null; lab.fanHinge = null;
  }
  gr.visible = !!lab.edit;
}

/* 판정 색을 바닥 표시에 반영 */
function labPaintFloor(sp){
  const hex = LAB_STATUS_HEX[sp.status];
  const warn = sp.doorHit || sp.personHit || sp.personGap < 0.015;
  const c = new THREE.Color(warn ? 0xA63D4E : hex);
  if (lab.solidFill) lab.solidFill.material.color.copy(c);
  if (lab.solidLine) lab.solidLine.material.color.copy(c);
  if (lab.needLine) lab.needLine.material.color.copy(c);
  if (lab.needDots) lab.needDots.forEach(d => d.material.color.copy(c));
  const fanC = new THREE.Color(sp.doorHit ? 0xA63D4E : 0xB08C46);
  if (lab.fanMesh) lab.fanMesh.material.color.copy(fanC);
  if (lab.fanArc) lab.fanArc.material.color.copy(fanC);
  if (lab.fanHinge) lab.fanHinge.material.color.copy(fanC);
  /* 벽 최소 이격 50mm 띠 — 장비가 띠 안으로 들어오면 붉게 */
  const clearHit = sp.minAny != null && sp.minAny + 1e-4 < LAB_MIN_CLEAR_MM / 1000;
  const clearC = new THREE.Color(clearHit ? 0xA63D4E : 0xB08C46);
  if (lab.clearBand){ lab.clearBand.material.color.copy(clearC); lab.clearBand.material.opacity = clearHit ? 0.28 : 0.14; }
  if (lab.clearLine) lab.clearLine.material.color.copy(clearC);
}

function labApplyPlace(){
  if (!lab.group || !lab.pos) return;
  lab.group.position.set(lab.pos.x, 0, lab.pos.z);
  lab.group.rotation.y = lab.pos.rot;
  lab.group.updateMatrixWorld(true);
  const sp = labSpace();
  lab.space = sp;
  labPaintFloor(sp);
  labUpdateCard();
  labSyncPlaceUI();
  shadowDirty = true;
  invalidate(2);
  shareUrlSoon();          // 악기 자리·회전도 공유 항목입니다
}

/* ---- 배치 UI·조작 ---------------------------------------------------------- */
/* 설치 불가면 리그(장비·사람)를 통째로 숨깁니다 — 벽을 뚫고 서는 일이 없게. */
/* 내부 악기·캐릭터를 보여 주는 시점 — 2026-12-04
   외관·문 시점에서도 숨기지 않아 도어 유리창 너머로 안이 비칩니다. */
function labViewShowable(){
  return state.view === 'cut' || state.view === 'interior' || state.view === 'top'
      || state.view === 'exterior' || state.view === 'door';
}
/* 설치 불가(blocked) — 3D 에서 악기를 통째로 숨기지 않고 붉은 반투명으로 남겨
   왜 안 들어가는지(벽을 뚫는 부분)를 눈으로 보게 합니다 (2026-12-21 #3516). */
let labGhostMats = null;
function labGhostSet(on){
  if (!lab.inner) return;
  if (!labGhostMats){
    const fill = new THREE.MeshBasicMaterial({ color: 0xA63D4E, transparent: true, opacity: 0.34, depthWrite: false });
    fill.userData._keep = true;
    labGhostMats = { fill };
  }
  lab.inner.traverse(o => {
    if (!o.isMesh) return;
    if (on){
      if (!o.userData._ghostOrig) o.userData._ghostOrig = o.material;
      o.material = labGhostMats.fill;
    } else if (o.userData._ghostOrig){
      o.material = o.userData._ghostOrig;
      delete o.userData._ghostOrig;
    }
  });
}
function labApplyBlocked(){
  const blocked = !!(lab.space && lab.space.status === 'blocked');
  const changed = blocked !== lab.blocked;
  lab.blocked = blocked;
  if (lab.group){
    lab.group.visible = labViewShowable();     /* 설치 불가여도 반투명 경고로 보여 줍니다 */
  }
  labGhostSet(blocked);
  if (lab.char) lab.char.visible = !blocked;
  if (blocked){
    if (lab.gauge) lab.gauge.visible = false;
    if (lab.floor) lab.floor.visible = false;
    if (lab.guide) lab.guide.visible = false;
  }
  const sec = document.querySelector('[data-xsec="space"]');
  if (sec) sec.classList.toggle('is-blocked', blocked);
  /* 장비가 사라지거나 다시 서면 그 그림자도 같이 걷혀야 합니다 */
  if (changed) shadowDirty = true;
  invalidate(1);
}
function labGuidelineVisibility(){
  if (lab.guide) lab.guide.visible = !!lab.edit && !lab.blocked;
  /* 바닥 필요공간 표시·키 자는 배치할 때만 — 기본 화면은 깔끔하게 */
  if (lab.floor) lab.floor.visible = !!lab.edit && !lab.blocked;
  if (lab.gauge) lab.gauge.visible = false;
  const bar = $('#labPlace');
  if (bar){ bar.hidden = !lab.edit; }
  const btn = $('#labEditToggle');
  if (btn) btn.setAttribute('aria-pressed', lab.edit ? 'true' : 'false');
  const pb = document.querySelector('[data-lab-edit]');
  if (pb) pb.setAttribute('aria-pressed', lab.edit ? 'true' : 'false');
  document.body.classList.toggle('lab-editing', !!lab.edit);
}

function labFmtGap(v){
  const mm = Math.round(v * 1000);
  return mm < 0 ? '−' + Math.abs(mm) : String(mm);
}
function labRotDeg(){ return lab.pos ? Math.round(lab.pos.rot * 180 / Math.PI) : 0; }

function labSyncPlaceUI(){
  if (!lab.pos) return;
  const rotDeg = labRotDeg();
  const dx = Math.round(lab.pos.x * 1000);
  const dz = Math.round((lab.pos.z + innerDims().d / 2000) * 1000);
  const pv = $('#labPosVal');
  if (pv){
    const xTx = Math.abs(dx) < 5 ? '가운데' : (dx > 0 ? '오른쪽 ' : '왼쪽 ') + fmt(Math.abs(dx)) + 'mm';
    pv.textContent = `${xTx} · 뒤벽에서 ${fmt(Math.max(0, dz))}mm · ${rotDeg}°`;
  }
  const rot = $('#labRot');
  if (rot && document.activeElement !== rot) rot.value = String(rotDeg);
  const rv = $('#labRotVal');
  if (rv) rv.textContent = `${rotDeg}°`;
  const btn = $('#labEditToggle');
  if (btn) btn.setAttribute('aria-pressed', lab.edit ? 'true' : 'false');
}

function labSetEdit(on){
  if (on && !lab.on){
    showToast('내 공간 체험에서 악기를 먼저 골라 주세요');
    const sec = document.querySelector('[data-xsec="space"]');
    if (sec){ xsecSet(sec, true); }
    return;
  }
  if (on && lab.blocked){
    showToast(`지금 규격에는 이 악기가 들어가지 않습니다 · 추천 외경 ${labRecText()}으로 키운 뒤 배치하세요`, 3600, 'warn');
    const sec = document.querySelector('[data-xsec="space"]');
    if (sec){ xsecSet(sec, true); }
    return;
  }
  const next = !!on;
  if (next === lab.edit){ labGuidelineVisibility(); labSyncPlaceUI(); return; }
  lab.edit = next;
  if (lab.edit){
    lab.prevView = state.view;
    setView('cut');            // 앞벽을 걷어 바닥이 보이게
    labPlaceView();            // 바닥을 내려다보는 배치 시점
  } else if (lab.prevView){
    setView(lab.prevView, true);
    lab.prevView = '';
  }
  labGuidelineVisibility();
  labViewVisibility();
  labSyncPlaceUI();
  if (lab.edit) showToast('배치 모드 — 장비를 끌어 옮기고 90°씩 돌려 보세요');
  if (!lab.edit) { /* 나갈 때는 원래 보던 시점으로 */ }
  invalidate(2);
}

/* 배치 시점 — 바닥이 비스듬히 보이는 3/4 탑뷰 (드래그가 정확해집니다) */
function labPlaceViewSpec(){
  const inn = innerDims();
  const W = inn.w / 1000, D = inn.d / 1000;
  const aspect = (camera && camera.aspect) || 1.6;
  const fov = isSmall() ? 52 : 40;
  const half = fov * Math.PI / 360;
  const needV = 4.30 / (2 * Math.tan(half));
  const needH = (Math.max(W, D) + 2.20) / (2 * Math.tan(half) * Math.max(0.55, aspect));
  const r = Math.max(needV, needH) * 1.02;
  return { theta: 0.36, phi: 0.82, r, ty: 0.80, tx: 0, tz: 0, fov };
}
function labPlaceView(){
  if (!camera) return;
  const v = labPlaceViewSpec();
  camTarget.theta = v.theta;
  camTarget.phi = v.phi;
  camTarget.r = v.r;
  camTarget.ty = v.ty;
  camTarget.tx = 0;
  camTarget.tz = 0;
  camFovBase = v.fov;
  camTarget.fov = v.fov;
  quickView = '';
  syncQuickViews();
  startCamTween(900);
  invalidate(2);
}

/* 배치 중에는 천장을 걷어 위에서 내려다봅니다 */
function labViewVisibility(){
  if (!parts) return;
  if (lab.edit){
    if (parts.ceiling) parts.ceiling.visible = false;
    if (parts.ceilFrame) parts.ceilFrame.visible = false;
    if (parts.cap) parts.cap.visible = false;
    if (parts.led) parts.led.visible = false;
    /* 조명 그룹(등기구)은 그대로 둡니다 — 숨기면 실내 조명까지 꺼져 어두워집니다 */
    if (parts.projectGroup) parts.projectGroup.visible = false;
  } else {
    applyViewState();
  }
}

function labRotate(deg){
  if (!lab.pos) return;
  lab.pos = labClampPos({ x: lab.pos.x, z: lab.pos.z, rot: lab.pos.rot + deg * Math.PI / 180 });
  labApplyPlace();
  labMeasure();
}
function labSetRot(deg){
  if (!lab.pos) return;
  lab.pos = labClampPos({ x: lab.pos.x, z: lab.pos.z, rot: deg * Math.PI / 180 });
  labApplyPlace();
  labMeasure();
}
function labNudge(dir, mm = 50){
  if (!lab.pos) return;
  const d = mm / 1000;
  const v = { left: [-d, 0], right: [d, 0], front: [0, d], back: [0, -d] }[dir];
  if (!v) return;
  lab.pos = labClampPos({ x: lab.pos.x + v[0], z: lab.pos.z + v[1], rot: lab.pos.rot });
  labApplyPlace();
  labMeasure();
}
function labResetPlace(){
  if (!lab.pos || !lab.home) return;
  lab.pos = labClampPos({ x: lab.home.x, z: lab.home.z, rot: 0 });
  labApplyPlace();
  labMeasure();
  showToast('원래 자리로 되돌렸습니다');
}

/* 드래그 — 바닥(y=0) 위 교점으로 옮깁니다 */
const _labRay = new THREE.Raycaster();
const _labNdc = new THREE.Vector2();
const _labPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const _labHit = new THREE.Vector3();
function labPointerWorld(e){
  if (!camera || !canvas) return null;
  const r = canvas.getBoundingClientRect();
  if (!r.width || !r.height) return null;
  _labNdc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  _labRay.setFromCamera(_labNdc, camera);
  return _labRay.ray.intersectPlane(_labPlane, _labHit) ? { x: _labHit.x, z: _labHit.z } : null;
}
function labDragStart(e){
  if (!lab.edit || !lab.pos) return false;
  const w = labPointerWorld(e);
  if (!w) return false;
  lab.drag = { dx: lab.pos.x - w.x, dz: lab.pos.z - w.z };
  return true;
}
function labDragMove(e){
  if (!lab.drag) return;
  const w = labPointerWorld(e);
  if (!w) return;
  const next = labClampPos({ x: w.x + lab.drag.dx, z: w.z + lab.drag.dz, rot: lab.pos.rot });
  if (Math.abs(next.x - lab.pos.x) > 0.0005 || Math.abs(next.z - lab.pos.z) > 0.0005){
    lab.pos = next;
    lab.group.position.set(next.x, 0, next.z);
    lab.group.updateMatrixWorld(true);
    labRefreshSoon();
  }
}
function labRefreshSoon(){
  if (lab._raf) return;
  lab._raf = requestAnimationFrame(() => {
    lab._raf = 0;
    const sp = labSpace();
    lab.space = sp;
    labPaintFloor(sp);
    labMeasure();
    labUpdateCard();
    labSyncPlaceUI();
    shadowDirty = true;
    invalidate(1);
  });
}

/* 리그를 다시 세워야 하는 조건 — 규격(내경)이나 표시 여부가 그대로면 그대로 둡니다 */
function labBuildSig(){ return innerDims().w + 'x' + innerDims().d + '|' + (lab.on ? 1 : 0); }
function labBuild(){
  if (!scene) return;
  /* 처음 들어온 화면에서는 악기·사람·바닥 표시를 만들지 않습니다(지연 생성).
     내 공간 체험에서 악기를 처음 고를 때 한 번만 만듭니다. */
  if (!lab.on){
    labClear();
    labClearMeasure();
    lab._builtSig = labBuildSig();
    syncDiffuserY();      /* 악기를 끄면 디퓨저도 제 높이로 돌아갑니다 */
    syncSplitAlert();     /* 악기 배치를 끄면 분할 안내 줄의 배지도 숨김 */
    return;
  }
  const prevInst = lab._inst;
  const prevPos = lab.pos ? { x: lab.pos.x, z: lab.pos.z, rot: lab.pos.rot } : null;
  labClear();
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const backZ = -D / 2;
  const g = new THREE.Group();
  g.name = 'lab-set';
  scene.add(g);
  lab.group = g;

  /* 프리셋은 부스 좌표(뒤벽 기준)로 만들고, 피벗만큼 되돌려 리그 로컬로 옮깁니다 */
  const inner = new THREE.Group();
  inner.name = 'lab-inner';
  g.add(inner);
  lab.inner = inner;

  const id = lab.inst;
  let anchors;
  if (id === 'vocal') anchors = buildVocal(inner, backZ, W, lab.h / 100);
  else if (id === 'digital') anchors = buildDigitalPiano(inner, backZ, W);
  else if (id === 'upright') anchors = buildUpright(inner, backZ, W);
  else if (id === 'sax') anchors = buildSaxSet(inner, backZ, W);
  else if (id === 'drum') anchors = buildDrumKit(inner, backZ, W);
  else anchors = buildDesk(inner, backZ);
  lab.anchors = anchors;
  lab.stools = anchors.stool ? [anchors.stool] : [];

  lab.pivot = { x: 0, z: backZ + labPivotZ() };
  inner.position.set(-lab.pivot.x, 0, -lab.pivot.z);

  /* 캐릭터 — 리그에 바로 넣고 위치는 리그 로컬 좌표로 잡습니다(회전은 리그가 담당).
     2026-12-21 — 새 피규어 완성 전까지 캐릭터는 만들지 않습니다(악기·가구만). */
  const ch = (LAB_CHARACTER_ENABLED && lab.charOn) ? buildCharacter() : null;
  if (ch){
    ch.scale.setScalar(lab.h / 175);
    g.add(ch);
  }
  lab.char = ch;
  lab.mic = null;

  /* 배치 위치 — 악기를 바꾸면 원래 자리, 옵션만 바꾸면 쓰던 자리 유지.
     기본 자리는 뒤벽에서 LAB_HOME_STANDOFF(50mm) 띄웁니다 — '뒤 4mm' 밀착 표기와 수 mm 여유를 없앱니다. */
  const sameInst = prevInst === id;
  const homePos = { x: 0, z: lab.pivot.z + LAB_HOME_STANDOFF, rot: 0 };
  /* 새 악기를 고를 때·규격·문 방향이 바뀔 때 지금 자리가 문짝 여닫이 반경에 걸리면 문짝을 피하는 자리로
     바로 놓는다 (2026-12-24 #3809-2: 여유가 충분한데 자리 때문에 '문짝 닿음'이 뜨고 규격 키우기만 권하던 문제). */
  const fanHome = labDoorFanFor(innerDims().w / 1000, innerDims().d / 1000);
  let homeClamped = labClampPos(homePos);
  if (fanHome && labSolidInFan(homeClamped, labLocalSolid(), fanHome)){
    const bpHome = labBestPlaceAt(state.w, state.d);
    if (bpHome && !labSolidInFan(bpHome, labLocalSolid(), fanHome)) homeClamped = labClampPos({ x: bpHome.x, z: bpHome.z, rot: 0 });
  }
  let pos = sameInst && prevPos ? labClampPos(prevPos) : homeClamped;
  if (sameInst && prevPos && fanHome && labSolidInFan(pos, labLocalSolid(), fanHome)){
    const bpCur = labBestPlaceAt(state.w, state.d);
    if (bpCur && !labSolidInFan(bpCur, labLocalSolid(), fanHome)) pos = labClampPos({ x: bpCur.x, z: bpCur.z, rot: 0 });
  }
  lab.pos = pos;
  lab.home = homeClamped;
  lab._inst = id;

  /* 바닥 표시(리그) · 문 안내(씬) · 키 자(씬) */
  labDrawFloor();
  labDrawGuide();
  lab.gauge = new THREE.Group();
  lab.gauge.name = 'lab-height';
  scene.add(lab.gauge);
  lab.heightGauge = lab.gauge;

  lab.cur = null;
  lab.pose = null;
  labPlace(true);
  labMeasure();
  labApplyPlace();
  labGuidelineVisibility();
  labSyncMotionButtons();
  labPoke(1500);            // 캐릭터가 새 자리·자세로 잠깐 움직입니다
  lab._backZ = backZ;       // 이 리그를 세운 뒤벽 위치 — 규격만 바뀔 때 이 차이만큼만 옮깁니다
  lab._builtSig = labBuildSig();
  syncDiffuserY();          /* 미디 책상·피아노가 뒤벽을 쓰면 원목 디퓨저가 그 위로 */
  syncSplitAlert();         /* 악기를 바꾸면 분할 안내 줄의 판정 배지도 바로 */
  invalidate(2);
}

/* 규격만 바뀐 프레임 — 악기·캐릭터 리그를 다시 만들지 않고 뒤벽이 움직인 만큼만 옮깁니다.
   악기·의자·사람 자리는 모두 뒤벽(backZ = -D/2) 기준이므로, 뒤벽이 움직인 거리만큼 리그
   배치를 통째로 옮기면 장면이 정확히 같습니다. 필요 공간 사각형·문 안내선만 새 규격으로
   다시 그리고, 자리 한계·설치 판정을 다시 잡습니다. 리그가 없으면 false → 정밀 조립. */
function labRefitSize(){
  if (!lab.group || !lab.pos || lab._backZ == null) return false;
  const backZ = -innerDims().d / 1000;
  const dz = backZ - lab._backZ;
  if (dz){
    lab.pos.z += dz;
    if (lab.home) lab.home.z += dz;
    lab._backZ = backZ;
  }
  labDrawFloor();
  labDrawGuide();
  lab.pos = labClampPos(lab.pos);
  lab.group.position.set(lab.pos.x, 0, lab.pos.z);
  lab.group.rotation.y = lab.pos.rot;
  lab.group.updateMatrixWorld(true);
  const sp = labSpace();
  lab.space = sp;
  labPaintFloor(sp);
  labApplyBlocked();
  labMeasure();
  labGuidelineVisibility();
  return true;
}

/* 캐릭터 위치·자세 (리그 로컬 좌표) */
function labPlace(snap = false){
  const ch = lab.char;
  if (!ch){ lab.cur = null; lab.target = null; return; }
  const p = labPreset();
  const seated = lab.motion === 'sit' || (lab.motion === 'play' && LAB_SITTING.has(p.id));
  const a = seated ? (lab.anchors.seat) : lab.anchors.stand;
  const pv = lab.pivot || { x: 0, z: 0 };
  const lx = a.x - pv.x, lz = a.z - pv.z;
  if (!lab.cur) lab.cur = { x: lx, z: lz, rot: a.rot, seat: seated ? 1 : 0 };
  lab.target = { x: lx, z: lz, rot: a.rot, seated: seated ? 1 : 0, seatH: a.h || 0.46 };
  if (snap){
    ch.position.set(lx, 0, lz);
    ch.rotation.y = a.rot;
    lab.cur = { x: lx, z: lz, rot: a.rot, seat: seated ? 1 : 0 };
  }
  /* 스툴 표시 */
  if (lab.stools) lab.stools.forEach(st => { st.visible = seated && lab.motion === 'sit'; });
}

/* 필요 공간·장비 외곽 판정 — 회전한 상태의 실제 AABB 로 내경과 비교합니다.
   벽을 뚫으면 안 되는 것은 실제 장비(실면적)이므로, 설치 불가 판정은 실면적 기준입니다.
   (필요 공간은 의자·연주 여유까지 본 안내용 사각형 — 모자라면 '딱 맞음(좁은)'으로 경고)
   fits=false 면 3D에 장비·사람을 세우지 않고 '설치 불가' 로 안내합니다 (벽 관통 0건). */
function labFit(){
  const inner = innerDims();
  const W = inner.w, D = inner.d, p = labPreset();
  const need = p.need, ideal = p.ideal;
  const rot = (lab.pos && lab.pos.rot) || 0;
  const aNeed = labAabbFor({ w: need.w / 1000, d: need.d / 1000 }, rot);
  const aSolid = labAabbFor({ w: p.solid.w / 1000, d: p.solid.d / 1000 }, rot);
  const fitsNeed = W >= aNeed.hw * 2000 - 0.5 && D >= aNeed.hd * 2000 - 0.5;
  const fitsSolid = W >= aSolid.hw * 2000 - 0.5 && D >= aSolid.hd * 2000 - 0.5;
  const fits = fitsSolid;
  const roomy = W >= ideal.w && D >= ideal.d;
  /* 회전 0°/90° 중 가장 잘 들어가는 쪽의 부족분 — "회전해도 ○○mm 부족" 안내용 */
  let best = null;
  [0, Math.PI / 2].forEach(r => {
    const a = labAabbFor({ w: p.solid.w / 1000, d: p.solid.d / 1000 }, r);
    const sw = Math.max(0, Math.round(a.hw * 2000 - W));
    const sd = Math.max(0, Math.round(a.hd * 2000 - D));
    const tot = sw + sd;
    if (!best || tot < best.tot) best = { rot: r, shortW: sw, shortD: sd, tot };
  });
  return {
    need, ideal, fits, fitsNeed, fitsSolid, roomy, inner,
    status: roomy ? 'roomy' : (fits ? 'ok' : 'blocked'),
    shortW: Math.max(0, need.w - W),
    shortD: Math.max(0, need.d - D),
    best
  };
}
/* 장비 실면적에서 내벽까지 거리(m, 배치된 자리 기준) */
function labSolidClear(){
  const W = innerDims().w / 1000, D = innerDims().d / 1000;
  const sl = labLocalSolid();
  const pos = lab.pos || { x: 0, z: 0, rot: 0 };
  const c = labPt(pos.x, pos.z, sl.x, sl.z, pos.rot);
  const a = labAabbFor({ w: sl.w, d: sl.d }, pos.rot);
  return {
    left: (c.x - a.hw) + W / 2,
    right: W / 2 - (c.x + a.hw),
    back: (c.z - a.hd) + D / 2,
    front: D / 2 - (c.z + a.hd)
  };
}
/* 추천 목표 외경 — 지금 규격보다 작아지지 않게. 부족한 축만 키웁니다 (2026-12-04) */
function labKeepOuter(base){
  return { w: Math.max(base.w, state.w), d: Math.max(base.d, state.d) };
}
function labGrows(target){
  return target.w > state.w || target.d > state.d;
}
/* ---- 놓을 수 있는 규격·자리 탐색 (2026-12-21 #3516) ----------------------------
   · 추천 외경은 "놓을 수 있는 자리가 있는 규격"만 고릅니다:
     벽 여유 ≥ LAB_MIN_CLEAR_MM(50mm) · 좌우 여유 ≥ LAB_TIGHT_MM(150mm) · 안쪽 문짝 충돌 없음.
   · 판정·후보 계산은 회전 0° 기준이며, 결과 자리는 labSettlePlace 가 실제 배치에 적용합니다. */
function labPlaceSig(){
  const sz = labSizeOf(lab.inst);
  return [lab.inst || '', sz ? (sz.w + 'x' + sz.d) : '', state.model, state.door, state.hinge, labHasInnerSwing() ? 1 : 0].join('|');
}
/* 후보 외경에서 악기를 놓을 수 있는 가장 여유 있는 자리 — 없으면 null */
function labBestPlaceAt(wOuter, dOuter){
  const sig = 'P|' + wOuter + 'x' + dOuter + '|' + labPlaceSig();
  const memo = lab._memo || (lab._memo = {});
  if (Object.prototype.hasOwnProperty.call(memo, sig)) return memo[sig];
  if (Object.keys(memo).length > 800){ for (const k in memo) delete memo[k]; }
  const inner = innerFor(wOuter, dOuter);
  const Wi = inner.w / 1000, Di = inner.d / 1000;
  const o = labLocalOcc(), sl = labLocalSolid();
  const fan = labDoorFanFor(Wi, Di);
  const minC = LAB_MIN_CLEAR_MM / 1000;
  const sideC = LAB_TIGHT_MM / 1000;
  const N = 12;
  const search = (box) => {
    const halfX = Wi / 2 - LAB_PAD - box.w / 2;
    const halfZ = Di / 2 - LAB_PAD - box.d / 2;
    if (halfX < 0 || halfZ < 0) return null;
    const xlo = -halfX - box.x, xhi = halfX - box.x;
    const zlo = -halfZ - box.z, zhi = halfZ - box.z;
    let best = null;
    for (let i = 0; i <= N; i++){
      const px = xlo + (xhi - xlo) * i / N;
      for (let j = 0; j <= N; j++){
        const pz = zlo + (zhi - zlo) * j / N;
        const sx = px + sl.x, sz = pz + sl.z;
        const cl = {
          left: (sx - sl.w / 2) + Wi / 2,
          right: Wi / 2 - (sx + sl.w / 2),
          back: (sz - sl.d / 2) + Di / 2,
          front: Di / 2 - (sz + sl.d / 2)
        };
        const minc = Math.min(cl.left, cl.right, cl.back, cl.front);
        if (minc + 1e-4 < minC) continue;
        if (Math.min(cl.left, cl.right) + 1e-4 < sideC) continue;
        if (fan && labRectFanHit({ x: sx, z: sz, w: sl.w, d: sl.d, rot: 0 }, fan)) continue;
        const sideMin = Math.min(cl.left, cl.right);
        /* 1순위 벽 여유 최소값, 같으면 좌우가 더 고른(가운데에 가까운) 자리 */
        if (!best || minc > best.score + 1e-9
            || (Math.abs(minc - best.score) <= 1e-9 && sideMin > best.side + 1e-9)){
          best = { x: px, z: pz, rot: 0, score: minc, side: sideMin };
        }
      }
    }
    return best;
  };
  /* 1순위: 안내용 필요 공간 사각형까지 벽 안에 들어오는 자리.
     2순위: 안내 사각형은 벽 안에 들어갈 수 있는데 문짝 여닫이 반경·여유 조건 때문에 자리가 없을 때만 —
            실제 장비(실면적)가 벽 여유(50mm · 좌우 150mm)와 문짝 여유를 지키는 자리를 찾는다 (2026-12-24 #3809-2). */
  const occBoxFits = Wi / 2 - LAB_PAD - o.w / 2 >= 0 && Di / 2 - LAB_PAD - o.d / 2 >= 0;
  let best = search(o);
  if (best) best.relaxed = false;
  else if (fan && occBoxFits){
    best = search(sl);
    if (best) best.relaxed = true;
  }
  memo[sig] = best;
  return best;
}
/* minW×minD 이상(100mm 단위)에서 가장 저렴한 "놓을 수 있는" 외경 */
function labSearchOuter(minW, minD){
  const m = modelMin();
  const bw = Math.max(m.w, Math.ceil((minW || m.w) / 100) * 100);
  const bd = Math.max(m.d, Math.ceil((minD || m.d) / 100) * 100);
  const list = [];
  for (let w = bw; w <= MAX_DIM; w += 100)
    for (let d = bd; d <= MAX_DIM; d += 100)
      list.push({ w, d, price: estimateTotalAt(w, d) });
  list.sort((a, b) => (a.price - b.price) || (a.w * a.d - b.w * b.d));
  for (let i = 0; i < list.length; i++){
    const c = list[i];
    if (labBestPlaceAt(c.w, c.d)) return { w: c.w, d: c.d };
  }
  return null;
}
function labEnsurePlaceable(outer){
  const sig = 'E|' + outer.w + 'x' + outer.d + '|' + labPlaceSig();
  const memo = lab._memo || (lab._memo = {});
  if (Object.prototype.hasOwnProperty.call(memo, sig)) return memo[sig];
  let out = outer;
  if (!labBestPlaceAt(outer.w, outer.d)){
    const r = labSearchOuter(outer.w, outer.d);
    if (r) out = r;
  }
  memo[sig] = out;
  return out;
}
function labRecText(){
  const r = labRecOuter();
  return `${fmt(r.w)} × ${fmt(r.d)}`;
}
/* 규격 이징·정밀 조립이 끝난 뒤에 한 번 — 목표 규격에 도달했고 규격 조작이 멈추면 실행 */
function labAfterSize(tgtW, tgtD, fn){
  const t0 = performance.now();
  const tick = () => {
    if (state.w === tgtW && state.d === tgtD && !sizeEaseRaf && !sizeLive){
      syncUI(); rebuild();          /* 이징 마지막 프레임이 정밀 조립을 건너뛴 경우까지 규격·3D·금액을 목표값으로 */
      fn(); return;
    }
    /* 3초 안에 목표 규격에 닿지 못했으면 다른 조작이 끼어든 것 — 그 조작을 덮지 않게 그냥 끝냅니다 */
    if (performance.now() - t0 > 3000){ if (state.w === tgtW && state.d === tgtD) fn(); return; }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
/* 규격을 바꾼 뒤 악기를 가장 여유 있는 자리로 — 규격·자리를 함께 적용해 '적정'을 보장 */
function labSettlePlace(wOuter, dOuter){
  if (!lab.on || !lab.pos) return false;
  const best = labBestPlaceAt(wOuter, dOuter);
  if (!best) return false;
  const cur = lab.pos;
  if (Math.abs(cur.x - best.x) < 0.005 && Math.abs(cur.z - best.z) < 0.005 && Math.abs(cur.rot) < 1e-4) return false;
  lab.pos = labClampPos({ x: best.x, z: best.z, rot: 0 });
  labApplyPlace();
  labMeasure();
  labGuidelineVisibility();
  return true;
}
/* [문짝 피해서 다시 배치] — 규격은 그대로 두고 문짝 여닫이 반경을 피하는 자리로 옮깁니다 (#3809-2) */
function labSettleDoorFit(){
  if (!lab.on) return;
  const best = labBestPlaceAt(state.w, state.d);
  if (!best){ labUpdateCard(); showToast('지금 규격에서는 문짝을 피할 자리가 없습니다'); return; }
  lab.pos = labClampPos({ x: best.x, z: best.z, rot: 0 });
  labApplyPlace();
  labMeasure();
  labGuidelineVisibility();
  labUpdateCard();
  showToast(`문짝을 피해 다시 배치했습니다 · 외경 ${fmt(state.w)} × ${fmt(state.d)}`);
}
/* 추천 외경 — 장비가 벽에서 150mm 이상 떨어지고 의자·연주 여유(필요 공간)까지 남고,
   안쪽 문이 있는 등급이면 문짝 여유까지 두는 자리가 있는 규격 */
function labRecOuter(){
  const sig = 'R|' + labPlaceSig() + '|' + state.w + 'x' + state.d;
  const memo = lab._memo || (lab._memo = {});
  if (Object.prototype.hasOwnProperty.call(memo, sig)) return memo[sig];
  const p = labPreset();
  const needInner = {
    w: Math.max(p.need.w + 80, p.solid.w + LAB_TIGHT_MM * 2),
    d: Math.max(p.need.d + 80, p.solid.d + LAB_TIGHT_MM * 2)
  };
  /* 지금보다 작게 키우는 일은 없게 — 놓을 수 있는 규격만 */
  const out = labEnsurePlaceable(labKeepOuter(labOuterFor(needInner)));
  memo[sig] = out;
  return out;
}

/* ============================ 천장 원장(2,400mm) 추천 가드 ============================
   2026-12-09 — 3000×2500으로 키우면 분할 천장 때문에 비용이 많이 추가된다.
   10cm 늘리는 걸 추천하면서 비용이 크게 늘면 상술처럼 느껴질 수 있다.
   · 추천 외경의 짧은 변이 2,400mm를 넘으면 = 천장 원장을 이어 붙이는 구간
   · 같은 장비를 담으면서 원장 한 장 안에 들어오는 '가성비 안(짧은 변 2,400)'을 함께 계산해
     두 안의 예상 금액·차액·장비 판정을 나란히 보여 준다
   · 할증 요율·계산식은 ps-pricing.js 그대로 — 여기서는 보여 주는 문구와 배치만 다룬다. */
const LAB_PLAN_LABEL = { roomy:'여유', ok:'적정', caution:'주의', tight:'빠듯', blocked:'불가' };

/* 어떤 외경에서 장비가 들어가는지 — 지금 배치와 무관하게 내경만으로 판정합니다.
   (여유: 의자·연주 여유까지 / 적정: 실면적·필요 공간 가능 / 빠듯: 벽 여유 150mm 미만 / 불가) */
function labStatusFor(outer){
  const p = labPreset();
  const inner = innerFor(outer.w, outer.d);
  const rectSolid = { w: p.solid.w / 1000, d: p.solid.d / 1000 };
  const rectNeed = { w: p.need.w / 1000, d: p.need.d / 1000 };
  const a0 = labAabbFor(rectSolid, 0), a90 = labAabbFor(rectSolid, Math.PI / 2);
  const fits = a => inner.w >= a.hw * 2000 - 0.5 && inner.d >= a.hd * 2000 - 0.5;
  if (!fits(a0) && !fits(a90)) return 'blocked';
  const n0 = labAabbFor(rectNeed, 0), n90 = labAabbFor(rectNeed, Math.PI / 2);
  const needFits = (inner.w >= n0.hw * 2000 - 0.5 && inner.d >= n0.hd * 2000 - 0.5)
    || (inner.w >= n90.hw * 2000 - 0.5 && inner.d >= n90.hd * 2000 - 0.5);
  /* 벽 여유 — 실면적이 가장 적게 차지하는 회전 기준 */
  const a = (a0.hw * a0.hd <= a90.hw * a90.hd) ? a0 : a90;
  const sideClear = Math.min(inner.w - a.hw * 2000, inner.d - a.hd * 2000) / 2;
  if (!needFits || sideClear < LAB_TIGHT_MM) return 'tight';
  if (!labBestPlaceAt(outer.w, outer.d)) return 'caution';
  if (inner.w >= p.ideal.w && inner.d >= p.ideal.d) return 'roomy';
  return 'ok';
}

/* 짧은 변만 2,400mm로 맞춘 외경 — 어느 축을 줄일지는 짧은 변 쪽 */
function labValueOuter(outer){
  const LIM = PSP.SPLIT_LIMIT;
  let w = outer.w, d = outer.d;
  if (Math.min(w, d) <= LIM) return { w, d };
  if (w <= d) w = LIM; else d = LIM;
  return fitDims(w, d);
}

/* 추천 가드 — 두 안(가성비·넉넉)의 규격·판정·예상 금액·차액과 기본 추천을 돌려줍니다.
   추천 외경의 짧은 변이 2,400mm 이하면 null (가드가 필요 없는 구간). */
function labSplitGuard(outer){
  if (!outer) return null;
  if (Math.min(outer.w, outer.d) <= PSP.SPLIT_LIMIT) return null;
  const ample = fitDims(outer.w, outer.d);
  const value = labValueOuter(ample);
  if (value.w === ample.w && value.d === ample.d) return null;
  const vStatus = labStatusFor(value);
  const aStatus = labStatusFor(ample);
  const vTotal = estimateTotalAt(value.w, value.d);
  const aTotal = estimateTotalAt(ample.w, ample.d);
  return {
    value, ample, vStatus, aStatus, vTotal, aTotal,
    diff: Math.max(0, aTotal - vTotal),
    /* 분할 없는 안으로 장비가 들어가면 그쪽이 기본 추천, 아니면 넉넉한 안 */
    pick: (vStatus === 'roomy' || vStatus === 'ok') ? 'value' : 'ample',
    isCurrent: (o) => o.w === state.w && o.d === state.d
  };
}
function labRecommend(){
  const p = labPreset();
  const tW = Math.round((wallStack('left').tTot + wallStack('right').tTot) * 1000);
  const tD = Math.round((wallStack('front').tTot + wallStack('back').tTot) * 1000);
  const up = v => Math.ceil((v + 50) / 100) * 100;
  /* 필요 공간은 내경 기준 — 벽 두께를 더해 외경으로 올려 잡습니다 */
  let w = Math.max(MIN_SIDE_MM, up(p.need.w + tW));
  let d = Math.max(MIN_SIDE_MM, up(p.need.d + tD));
  if (Math.max(w, d) < MIN_LONG_MM){
    if (w >= d) d = MIN_LONG_MM; else w = MIN_LONG_MM;
  }
  return { w, d };
}

/* 내경 필요값 → 그 값을 담는 외경 (100mm 올림) — 최소 제작 규격(한 변 1,500 · 긴 변 1,800) 보장 */
function labOuterFor(inner){
  const tW = (wallStack('left').tTot + wallStack('right').tTot) * 1000;
  const tD = (wallStack('front').tTot + wallStack('back').tTot) * 1000;
  const up = v => Math.ceil((v + 50) / 100) * 100;
  let w = Math.max(MIN_SIDE_MM, up(inner.w + tW));
  let d = Math.max(MIN_SIDE_MM, up(inner.d + tD));
  if (Math.max(w, d) < MIN_LONG_MM){
    if (w >= d) d = MIN_LONG_MM; else w = MIN_LONG_MM;
  }
  return { w, d };
}

/* 받침에 맞는 조사 — '미디 책상은' · '전자피아노는' 처럼 카드 문구가 어색하지 않게 */
function josa(word, withBatchim, noBatchim){
  const s = String(word || '').trim();
  const code = s ? s.charCodeAt(s.length - 1) : 0;
  if (code < 0xAC00 || code > 0xD7A3) return noBatchim;
  return (code - 0xAC00) % 28 ? withBatchim : noBatchim;
}

const LAB_STATUS_LABEL = { roomy: '여유', ok: '적정', caution: '주의', narrow: '딱 맞음(좁음)', tight: '좁음', blocked: '설치 불가 (공간 부족)' };
/* 접이식 섹션 머리·HUD 처럼 좁은 자리에 쓰는 짧은 표기 */
const LAB_STATUS_SHORT = { roomy: '여유', ok: '적정', caution: '주의', narrow: '딱 맞음', tight: '좁음', blocked: '설치 불가' };
const LAB_STATUS_HEX = { roomy: 0x2E9C86, ok: 0xC2A15A, caution: 0xBF6F2E, narrow: 0xC2762E, tight: 0xA63D4E, blocked: 0x7E1F2B };
/* 이보다 벽에 가까우면 '딱 맞음(좁음)' — 150mm */
const LAB_TIGHT_MM = 150;
/* 벽 여유가 이보다 좁으면(수 mm 수준) '적정' 대신 '주의' — 2026-12-21 #3516 */
const LAB_MIN_CLEAR_MM = 50;
/* 기본 배치 — 뒤벽에서 50mm 띄워 밀착(4mm) 표기·수 mm 여유를 없앱니다 */
const LAB_HOME_STANDOFF = 0.05;

/* 바닥 필요 공간 표시 + 키 표시선 */
/* 키 자 — 부스 왼쪽 벽에 세로 눈금 + 머리 높이 수평 점선 (사람을 가리지 않게) */
function labClearMeasure(){
  if (!lab.gauge) return;
  const g = lab.gauge;
  while (g.children.length){
    const c = g.children.pop();
    if (c.geometry) c.geometry.dispose();
    if (c.material){ if (c.material.map) c.material.map.dispose(); c.material.dispose(); }
  }
  if (lab.strut) { lab.strut.visible = false; }
}
function labMeasure(){
  if (!lab.gauge) return;
  const g = lab.gauge;
  while (g.children.length){
    const c = g.children.pop();
    if (c.geometry) c.geometry.dispose();
    if (c.material){ if (c.material.map) c.material.map.dispose(); c.material.dispose(); }
  }
  if (lab.blocked) return;   // 설치 불가 — 사람이 없으니 키 자도 그리지 않습니다
  const D = innerDims().d / 1000, W = innerDims().w / 1000;
  const hM = lab.h / 100;
  const pw = labPersonWorld();
  const cx = pw ? pw.x : 0;
  const cz = pw ? pw.z : 0;
  const gx = -W / 2 + 0.045;
  const gz = Math.max(-D / 2 + 0.16, Math.min(D / 2 - 0.16, cz));
  const hMat = new THREE.LineDashedMaterial({ color: 0x641C26, dashSize: 0.05, gapSize: 0.035, transparent: true, opacity: 0.9 });
  const hGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(gx, 0.004, gz), new THREE.Vector3(gx, hM, gz)
  ]);
  const hLine = new THREE.Line(hGeo, hMat);
  hLine.computeLineDistances();
  g.add(hLine);
  /* 20cm 눈금 */
  const tickMat = new THREE.LineBasicMaterial({ color: 0x641C26, transparent: true, opacity: 0.55 });
  for (let cm = 20; cm < lab.h; cm += 20){
    const yy = cm / 100;
    const len = (cm % 50 === 0) ? 0.055 : 0.03;
    const tGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(gx, yy, gz), new THREE.Vector3(gx + len, yy, gz)
    ]);
    g.add(new THREE.Line(tGeo, tickMat));
  }
  /* 머리 높이 수평 점선 */
  const headMat = new THREE.LineDashedMaterial({ color: 0x641C26, dashSize: 0.045, gapSize: 0.035, transparent: true, opacity: 0.55 });
  const headGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(gx, hM, gz), new THREE.Vector3(Math.max(gx + 0.2, cx - 0.14), hM, gz)
  ]);
  const headLine = new THREE.Line(headGeo, headMat);
  headLine.computeLineDistances();
  g.add(headLine);
  const hl = labLabel(`${lab.h} cm`, 0.40, 0.10);
  hl.position.set(gx + 0.20, hM + 0.09, gz);
  g.add(hl);
  invalidate(1);
  shareUrlSoon();          // 키·악기 규격도 공유 항목입니다
}

/* ============================================================================
   모션
   ============================================================================ */
/* 손 위치를 악기 접점(건반·마이크 붐·색소폰 키)에 맞춰 역기구학으로 푼 값입니다.
   악기 좌표나 좌석 높이(labPlace)를 바꾸면 이 값도 다시 맞춰야 합니다. */
const LAB_ARM_LIFT = {
  vocal:  { shR:[-0.717,  0.676, -1.765], shL:[ 0.234, -0.100, -1.291] },
  digital:{ shR:[-0.622,  0.122, -1.530], shL:[-0.622, -0.058, -1.536] },
  upright:{ shR:[-0.444,  0.139, -1.659], shL:[-0.444, -0.066, -1.665] },
  sax:    { shR:[-0.56, -0.12, -1.60], shL:[-0.72, -0.28, -2.08] },
  desk:   { shR:[-0.858,  0.431, -1.024], shL:[-0.623,  0.538, -1.164] },
  /* 전자드럼 — 의자에 앉아 양손을 패드 위로 내리고 팔꿈치를 살짝 굽힘 */
  drum:   { shR:[-0.940,  0.300, -0.920], shL:[-0.940, -0.300, -0.920] }
};
/* 어깨 안쪽 돌림(로컬 Y축) — 색소폰처럼 두 손을 몸 앞 가운데로 모을 때만 씁니다.
   2026-12-09 색소폰 자세 보정. 다른 악기는 0 입니다. */
const LAB_ARM_YAW = {
  sax: { shL: 0.80, shR: -0.60 }
};

/* 매 프레임 새 객체를 만들지 않고 하나를 돌려 씁니다 (2026-12-19 — 캐릭터 GC 끊김 방지) */
const _labGoal = { spine:0, headX:0, headY:0, headZ:0, shLx:0, shLz:0, shLy:0, elLx:0,
  shRx:0, shRz:0, shRy:0, elRx:0, hipL:0, hipR:0, kneeL:0, kneeR:0, bodyZ:0, bodyY:0, handLx:0, handRx:0 };
function labGoal(t){
  const p = labPreset();
  const id = p.id;
  const seated = lab.motion === 'sit' || (lab.motion === 'play' && LAB_SITTING.has(id));
  const play = lab.motion === 'play';
  const br = Math.sin(t * 1.5) * 0.012;
  const goal = _labGoal;
  goal.spine = 0.02 + br * 0.5;
  goal.headX = 0.02; goal.headY = Math.sin(t * 0.5) * 0.10; goal.headZ = 0;
  goal.shLx = -0.06; goal.shLz = -0.075; goal.shLy = 0; goal.elLx = -0.16;
  goal.shRx = -0.06; goal.shRz = 0.075; goal.shRy = 0; goal.elRx = -0.16;
  goal.hipL = -0.03; goal.hipR = -0.03; goal.kneeL = 0.05; goal.kneeR = 0.05;
  goal.bodyZ = 0; goal.bodyY = 0; goal.handLx = 0; goal.handRx = 0;
  if (seated){
    goal.spine = 0.10;
    goal.hipL = goal.hipR = -1.48;
    goal.kneeL = goal.kneeR = 1.52;
    goal.shLz = -0.10; goal.shRz = 0.10;
    goal.elLx = -0.30; goal.elRx = -0.30;
  }
  if (play){
    const A = LAB_ARM_LIFT[id] || LAB_ARM_LIFT.digital;
    const sway = Math.sin(t * 2.1);
    const breath = Math.sin(t * 1.35);         /* 호흡 */
    const groove = Math.sin(t * 1.05);         /* 무게 중심이 좌우로 */
    goal.spine = (id === 'vocal' ? 0.05 : 0.14) + sway * 0.012;
    goal.headX = (id === 'vocal' ? -0.06 : 0.10) + Math.sin(t * 2.4) * 0.02;
    goal.headY = (id === 'vocal' ? 0.14 : 0) + sway * 0.05;
    goal.bodyZ = groove * 0.022;               /* 상체가 곡에 맞춰 미세하게 흔들립니다 */
    goal.headZ = -groove * 0.030;
    goal.bodyY = breath * 0.004;
    goal.shLx = A.shL[0]; goal.shLz = A.shL[1]; goal.elLx = A.shL[2];
    goal.shRx = A.shR[0]; goal.shRz = A.shR[1]; goal.elRx = A.shR[2];
    const yaw = LAB_ARM_YAW[id];
    if (yaw){ goal.shLy = yaw.shL || 0; goal.shRy = yaw.shR || 0; }
    if (LAB_SITTING.has(id)){
      /* 건반을 누르는 정도의 아주 작은 손가락·손목 떨림만 (팔이 허공에서 흔들리지 않게) */
      goal.shLx += Math.sin(t * 5.1) * 0.012;
      goal.shRx += Math.sin(t * 5.6 + 1.1) * 0.012;
      goal.elLx += Math.sin(t * 5.1 + 0.5) * 0.020;
      goal.elRx += Math.sin(t * 5.6 + 1.7) * 0.020;
    }
    if (id === 'digital' || id === 'upright'){
      /* 피아노 — 두 손이 번갈아 건반을 누릅니다 (한 번 누르고 천천히 풀리는 곡선) */
      const pL = Math.pow(Math.max(0, Math.sin(t * 4.2)), 2);
      const pR = Math.pow(Math.max(0, Math.sin(t * 4.2 + 2.3)), 2);
      goal.shLx -= pL * 0.045; goal.elLx -= pL * 0.055; goal.handLx = pL * 0.55;
      goal.shRx -= pR * 0.045; goal.elRx -= pR * 0.055; goal.handRx = pR * 0.55;
      goal.headX += Math.sin(t * 2.1) * 0.030;   /* 건반을 보며 고개를 살짝 */
      goal.headY += Math.sin(t * 0.62) * 0.045;
    }
    if (id === 'sax'){
      /* 색소폰 — 관을 문 채 상체로 리듬을 타고, 손가락이 키를 눌러 줌니다 */
      goal.shLx += Math.sin(t * 3.4) * 0.020;
      goal.shRx += Math.sin(t * 3.1 + 0.8) * 0.020;
      goal.headX = 0.10 + Math.sin(t * 2.2) * 0.034;
      goal.headY = 0.06 + Math.sin(t * 0.58) * 0.090;
      goal.bodyZ = groove * 0.046;
      goal.spine = 0.13 + breath * 0.018;
    }
    if (id === 'sax'){
      goal.hipL = seated ? -1.42 : -0.10;
      goal.hipR = seated ? -1.42 : 0.02;
    }
    if (id === 'drum'){
      /* 스틱을 쥐고 번갈아 내려치는 동작 — 좌우가 반대 위상 */
      goal.shLx += Math.sin(t * 4.4) * 0.085;
      goal.shRx += Math.sin(t * 4.4 + Math.PI) * 0.085;
      goal.elLx += Math.sin(t * 4.4 + 0.4) * 0.120;
      goal.elRx += Math.sin(t * 4.4 + Math.PI + 0.4) * 0.120;
      goal.spine = 0.16 + Math.sin(t * 2.2) * 0.010;
      goal.headX = 0.14;
      goal.headY = Math.sin(t * 1.1) * 0.06;
      goal.bodyZ = Math.sin(t * 2.2) * 0.012;
    }
    if (id === 'desk'){
      /* 미디 책상 — 건반·노브를 만지는 작은 손놀림 */
      goal.shLx += Math.sin(t * 3.6) * 0.020;
      goal.shRx += Math.sin(t * 3.1 + 1.4) * 0.018;
      goal.elLx += Math.sin(t * 7.2) * 0.012;
      goal.headX += Math.sin(t * 1.4) * 0.020;
    }
  }
  return goal;
}

function labTick(dt, nowT){
  if (!lab.char || !lab.cur) return false;
  dt = Math.min(50, Math.max(1, dt));   // 프레임이 크게 튀어도 자세가 툭 끊기지 않게 (2026-12-19)
  if (lab.blocked || !lab.group || !lab.group.visible) return false;
  const t = nowT / 1000;
  const ch = lab.char;
  const s = lab.h / 175;
  const p = labPreset();
  const target = lab.target || { x: 0, z: 0, rot: 0, seated: lab.motion === 'sit' ? 1 : 0, seatH: 0.46 };

  /* 위치·회전 보간 */
  const kp = 1 - Math.exp(-dt / 150);
  lab.cur.x += (target.x - lab.cur.x) * kp;
  lab.cur.z += (target.z - lab.cur.z) * kp;
  let dr = target.rot - lab.cur.rot;
  while (dr > Math.PI) dr -= Math.PI * 2;
  while (dr < -Math.PI) dr += Math.PI * 2;
  lab.cur.rot += dr * kp;
  lab.cur.seat += (target.seated - lab.cur.seat) * kp;
  ch.position.set(lab.cur.x, 0, lab.cur.z);
  ch.rotation.y = lab.cur.rot;

  /* 자세 보간 (서기 ↔ 앉기) */
  const goal = labGoal(t);
  const J = ch.userData.j;
  const k = 1 - Math.exp(-dt / 110);
  const lerp = (cur, to) => cur + (to - cur) * k;

  /* 앉기 비율 */
  const seatK = lab.cur.seat;
  const seatH = target.seatH || 0.46;
  const bodyY = (1 - seatK) * 0.95 + seatK * ((seatH + 0.100) / s) + (goal.bodyY || 0);
  J.body.position.y += (bodyY - J.body.position.y) * k;
  J.body.rotation.x = lerp(J.body.rotation.x, goal.spine);
  J.body.rotation.z = lerp(J.body.rotation.z, goal.bodyZ || 0);
  J.head.rotation.x = lerp(J.head.rotation.x, goal.headX);
  J.head.rotation.y = lerp(J.head.rotation.y, goal.headY);
  J.head.rotation.z = lerp(J.head.rotation.z, goal.headZ || 0);

  /* 다리 — 앉으면 허벅지 각을 키에 맞춰 계산해 발이 바닥/발판에 닿게 */
  const legL = 0.46 * s, legS = 0.44 * s;
  let thighAng, kneeAng;
  if (seatH > 0.60){
    thighAng = -1.46; kneeAng = 1.30;         // 높은 스툴 — 다리를 늘어뜨림
  } else {
    const hipY = seatH + 0.094;
    const cosA = Math.max(-0.55, Math.min(0.75, (hipY - (0.045 + legS)) / legL));
    thighAng = -Math.acos(cosA) - 0.02;
    kneeAng = -thighAng;                       // 정강이를 수직으로
  }
  const applyLeg = (hip, kn, side) => {
    hip.rotation.x = lerp(hip.rotation.x, (1 - seatK) * goal.hipL + seatK * thighAng);
    kn.rotation.x = lerp(kn.rotation.x, (1 - seatK) * goal.kneeL + seatK * kneeAng);
    hip.rotation.z = lerp(hip.rotation.z, side * (0.02 + seatK * 0.05));
  };
  applyLeg(J.hipL, J.knL, -1);
  applyLeg(J.hipR, J.knR, 1);

  const applyArm = (sh, el, gx, gz, ex, gy) => {
    sh.rotation.x = lerp(sh.rotation.x, gx);
    sh.rotation.z = lerp(sh.rotation.z, gz);
    sh.rotation.y = lerp(sh.rotation.y, gy || 0);
    el.rotation.x = lerp(el.rotation.x, ex);
  };
  applyArm(J.shL, J.elL, goal.shLx, goal.shLz, goal.elLx, goal.shLy);
  applyArm(J.shR, J.elR, goal.shRx, goal.shRz, goal.elRx, goal.shRy);
  /* 손목 — 건반을 누를 때 손이 살짝 꺾입니다 */
  J.handL.rotation.x = lerp(J.handL.rotation.x, goal.handLx || 0);
  J.handR.rotation.x = lerp(J.handR.rotation.x, goal.handRx || 0);

  /* 전자드럼 — 스틱을 쥔 연주 자세 (손은 팔꿈치 그룹 기준 위치).
     스틱 방향은 팔 각도에 끌려 돌지 않게 캐릭터 기준으로 잡습니다. */
  if (p.id === 'drum' && lab.char !== lab._sticksFor){
    lab._sticksFor = lab.char;
    const wood = labStd('#DCCBA6', { roughness: 0.68 });
    const tipM = labStd('#B9A47E', { roughness: 0.75 });
    lab.heldSticks = [['elL', -1], ['elR', 1]].map(([k, side]) => {
      const st = new THREE.Group();
      st.position.set(0, -0.278, 0.012);
      st.add(labCyl(0.0062, 0.0074, 0.40, wood, 0, 0.145, 0, 10));
      st.add(labCyl(0.0074, 0.0070, 0.048, tipM, 0, 0.362, 0, 10));
      st.userData.side = side;
      J[k].add(st);
      return st;
    });
  }
  if (p.id === 'drum' && lab.heldSticks){
    const playing = lab.motion === 'play';
    const Q = lab._stickQ || (lab._stickQ = {
      c: new THREE.Quaternion(), e: new THREE.Quaternion(), l: new THREE.Quaternion(),
      eu: new THREE.Euler()
    });
    ch.getWorldQuaternion(Q.c);
    lab.heldSticks.forEach(st => {
      st.visible = playing;
      if (!playing) return;
      /* 캐릭터 기준 앞(+Z)으로 뻗으며 살짝 내려오는 스틱 */
      Q.l.setFromEuler(Q.eu.set(1.98, 0, st.userData.side * 0.14));
      st.parent.getWorldQuaternion(Q.e).invert();
      st.quaternion.copy(Q.e).multiply(Q.c).multiply(Q.l);
    });
  }

  /* 색소폰 — 연주할 때만 캐릭터가 들고 있게 */
  if (p.id === 'sax'){
    if (!lab.heldSax){
      lab.heldSax = labSaxModel();
      /* 마우스피스가 입에 닿는 위치 — 몸 기준 좌표.
         2026-12-09 색소폰 자세 보정 — 악기를 몸 앞으로 내리고,
         왼손은 위쪽 관·오른손은 아래쪽 관을 잡도록 팔 자세(LAB_ARM_LIFT.sax)와 함께 다시 맞췄습니다. */
      lab.heldSax.position.set(0.022, -0.22, 0.437);
      lab.heldSax.rotation.set(-0.497, -1.087, -0.126);
      lab.heldSax.scale.setScalar(0.92);
      lab.char.userData.j.body.add(lab.heldSax);
    }
    const playing = lab.motion === 'play';
    lab.heldSax.visible = playing;
    if (playing){
      /* 연주 중 — 관이 호흡에 맞춰 아주 살짝 뜨고, 손가락이 키를 차례로 눌러 줍니다 */
      const sax = lab.heldSax;
      if (!sax.userData.base){ sax.userData.base = { z: sax.rotation.z, y: sax.position.y }; }
      const b = sax.userData.base;
      sax.rotation.z = b.z + Math.sin(t * 1.15) * 0.016;
      sax.position.y = b.y + Math.sin(t * 1.15 + 0.5) * 0.0035;
      if (!sax.userData.keys){
        sax.userData.keys = [];
        sax.traverse(o => {
          if (o.name && o.name.indexOf('sax-key-') === 0){
            sax.userData.keys.push({ o, x: o.position.x, i: +o.name.slice(8) });
          }
        });
      }
      const keys = sax.userData.keys;
      for (let i = 0; i < keys.length; i++){
        const kk = keys[i];
        const press = Math.max(0, Math.sin(t * 6.4 + kk.i * 0.7));
        kk.o.position.x = kk.x - press * 0.0045;
      }
    }
    if (lab._saxStandOn !== !playing){
      lab._saxStandOn = !playing;
      lab.group.traverse(o => {
        if (o.userData && o.userData.isSaxOnStand) o.visible = !playing;
      });
    }
  }

  /* 표정 · 깜빡임 · 문 열림 리액션 (토이 피규어 v3) */
  updateCharacterV2(ch, t, {
    open: !!state.open,
    playing: lab.motion === 'play',
    stand: lab.motion !== 'play' && lab.motion !== 'sit',
    dt
  });
}

/* ============================================================================
   컷어웨이(앞벽 제거) 시점 — 내부 캐릭터·악기가 한 화면에 들어오게
   ============================================================================ */
function labCutView(W, D){
  const topY = H + 0.12;
  /* 넓은 화각(40°) — 부스 안이 답답해 보이지 않게 */
  const fov = 40;
  const half = fov * Math.PI / 360;
  const aspect = camera ? camera.aspect : 1.6;
  /* 위아래·좌우 여백을 넉넉히 두고, 넓은 PC 화면에서는 조금 더 물러나 부스 옆 배경까지 보이게.
     모바일은 화면이 좁아 여백을 줄여 부스가 작아 보이지 않게 합니다. */
  const padV = isSmall() ? 0.36 : 0.70;
  const padH = isSmall() ? 0.50 : 1.05;
  const needV = (topY + padV) / (2 * Math.tan(half));
  /* 2026-12-28 — 세로로 긴 폰 전체화면(aspect≈0.46)에서도 좌우가 잘리지 않게 실제 화면비로 거리 계산
     (기존 max(0.6, aspect) 는 좁은 화면을 0.6 으로 보고 거리를 짧게 잡아 양옆이 잘렸다). */
  const needH = (Math.max(W, D) + padH) / (2 * Math.tan(half) * Math.max(0.34, aspect));
  const r = Math.max(needV, needH) * (isSmall() ? 1.00 : 1.12);
  /* 살짝 비스듬한 3/4 컷 — 벽 두께와 안쪽 마감이 함께 보입니다 */
  return { theta: -0.62, phi: 1.42, r, ty: 1.00, tx: 0, tz: 0, fov };
}
/* 실내 시점 — 문 밖으로 조금 물러나 부스 안을 통째로 봅니다.
   좁은 부스에서 벽 안쪽 코너에 붙이면 화각만 넓어져 캐릭터 얼굴을 '1면 라인타공' 칩이 가렸습니다.
   카메라를 문 개구부 바깥으로 빼고 화각을 좁혀 얼굴·악기·벽이 한 화면에 편하게 들어오게 합니다. */
function labInteriorView(W, D){
  const pw = labPersonWorld();
  const hs = heightPreviewScale();
  const tx = pw ? pw.x * 0.55 : 0;
  const tz = pw ? Math.max(-D / 2 + 0.24, Math.min(D / 2 - 0.24, pw.z * 0.55)) : 0;
  const ty = 1.02 * hs;
  const camX = pw ? pw.x * 0.24 : 0;
  const camZ = D / 2 + Math.max(0.80, Math.min(1.35, 0.80 + D * 0.30));
  /* 낮은 층고 미리보기 — 카메라 눈높이도 낮아진 천장 아래로 (천장 위에서 내려다보면 등기구가 공중에 떠 보임) */
  const camY = Math.min(1.60, H - 0.22) * hs;
  const dx = camX - tx, dy = camY - ty, dz = camZ - tz;
  const r = Math.hypot(dx, dy, dz);
  const theta = Math.atan2(dx, dz);
  const phi = Math.acos(Math.max(-1, Math.min(1, dy / r)));
  return { theta, phi, r, ty, tx, tz, fov: isSmall() ? 64 : 52 };
}
function labCutVisibility(){
  const walls = parts.walls;
  const sig = 'cut|' + wallSig();
  if (sig === _wallSig) return;
  _wallSig = sig;
  if (walls){
    /* 앞벽은 항상 걷고, 옆벽은 카메라가 있는 쪽을 걷습니다 — 어떤 화면비에서도 부스 안이 보이게 */
    const cx = camera ? camera.position.x : 0;
    const cz = camera ? camera.position.z : 0;
    /* 2026-12-19 — 카메라가 부스 뒤 정면(cz < -0.10, |cx| <= 0.10)에 오면
       back 은 카메라 쪽이라 걷히고, left/right 도 cx 부호 조건에 걸려 모두 걷혀
       남는 벽이 하나도 없어 빈 배경만 보였습니다 (실측: cut 시점 theta 180°).
       뒤에서는 먼 벽인 front 안쪽 면을 남기고, 2중 벽 등급은 innerDoor 그룹을 씁니다. */
    const behind = cz < -0.10;
    const keep = {
      front: behind,
      back: !behind && cz > -0.10,
      left: cx > 0.10,
      right: cx < -0.10
    };
    ['front', 'back', 'left', 'right'].forEach(k => {
      const g = walls[k];
      if (!g) return;
      g.visible = !!keep[k];
      if (g.userData.outer) g.userData.outer.visible = false;
      if (g.userData.outerTrims) g.userData.outerTrims.visible = false;
    });
  }
  /* 뒤에서 볼 때 보이는 앞벽은 2중 벽 등급에서 안쪽 면·안쪽 문이 innerDoor 그룹에 있습니다 */
  if (parts.innerDoor) parts.innerDoor.visible = !!(walls && walls.front && walls.front.visible);
  /* 2026-12-22 — 컷어웨이에서도 내부 천장·천장 프레임·프로젝트창·조명 기구(COB/레일등)·
     중앙등을 다시 보여 줍니다(앞·옆벽만 걷는 컷어웨이 구조는 그대로, 스포트 풀은 별도라 빛도 그대로).
     단, 카메라가 천장 판 높이(H) 위로 올라가 내려다보면(#3588: 천장 윗면이 내부를 덮던 증상) 천장
     윗면이 내부를 가리므로, 내부 시점 updateInteriorVisibility() 와 같은 기준(카메라 y < H−0.02)일
     때만 보여 줍니다. 카메라가 다시 내려오면 천장 아랫면·등기구가 그대로 되살아납니다. */
  const ceilOn = camera ? camera.position.y < ceilWorldY() : true;
  if (parts.ceiling) parts.ceiling.visible = ceilOn;
  if (parts.ceilFrame) parts.ceilFrame.visible = ceilOn;
  if (parts.projectGroup) parts.projectGroup.visible = ceilOn;
  if (parts.lightGroup) parts.lightGroup.visible = ceilOn;
  if (parts.led) parts.led.visible = ceilOn;
  /* 2026-12-29 — 방향광은 visible 를 끄지 않고 세기로만(셰이더 재링크 0). updateInteriorVisibility 와 같은 규칙 */
  if (parts.ceilWash){
    parts.ceilWash.visible = true;
    if (ceilWashOn !== ceilOn){ ceilWashOn = ceilOn; applyViewLighting(); }
  }
  if (parts.cap) parts.cap.visible = false;
  applyLowCeilFx();
  updateAcousticVisibility();
}

/* ============================================================================
   패널 UI
   ============================================================================ */
/* 용도 버튼 아이콘 — 선만 쓰는 작은 아이콘(3D·필터 없이) */
function labInstIcon(id){
  const s = {
    vocal: '<path d="M12 3v9a3 3 0 0 0 6 0V4"/><path d="M9 18h9"/><path d="M13.5 12v6"/>',
    digital: '<rect x="3" y="8" width="18" height="6" rx="1.5"/><path d="M6 8v6M10 8v6M14 8v6M18 8v6"/><path d="M7 18h10"/>',
    upright: '<rect x="3" y="4" width="18" height="11" rx="1.5"/><path d="M3 15h18"/><path d="M7 15v5M17 15v5"/><path d="M9 11h6"/>',
    sax: '<path d="M16 3h3l-1 4"/><path d="M17 6c2 4 1 8-2 10s-6 1-6-2 2-4 4-4"/><path d="M9 14c0 3 1 5 3 5 3 0 4-2 4-4"/>',
    desk: '<rect x="3" y="6" width="18" height="9" rx="1.5"/><path d="M8 15v4M16 15v4"/><path d="M3 19h18"/>',
    drum: '<ellipse cx="12" cy="8.4" rx="6.4" ry="2.6"/><path d="M5.6 8.4v5.2c0 1.4 2.9 2.6 6.4 2.6s6.4-1.2 6.4-2.6V8.4"/><path d="M7.4 3.9l2.1 3.5M16.6 3.9l-2.1 3.5"/>'
  }[id] || '';
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${s}</svg>`;
}


/* 용도 버튼 아이콘 */
function acIcon(v){
  const p = {
    vocal:'<path d="M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0"/><path d="M12 17.5V21"/>',
    piano:'<rect x="3" y="6" width="18" height="12" rx="1.4"/><path d="M8 6v7M12 6v7M16 6v7"/><path d="M6.4 6v4.2M9.6 6v4.2M12.8 6v4.2M16 6v4.2"/>',
    midi:'<rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="14.2" r="3.2"/><circle cx="12" cy="7.4" r="1.1"/>',
    drum:'<ellipse cx="12" cy="8" rx="7" ry="2.9"/><path d="M5 8v7c0 1.6 3.1 2.9 7 2.9s7-1.3 7-2.9V8"/><path d="M7.4 4.6 9.6 8M16.6 4.6 14.4 8"/>'
  };
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p[v] || ''}</svg>`;
}

/* 접이식 섹션 머리 — PC·모바일 모두 눌러서 열고 닫습니다 */
function xsecHead(n, title, tag, valId){
  return `<div class="sec-h xsec-h" role="button" tabindex="0" aria-expanded="false">
    <span class="n">${n}</span><h2>${title}</h2>${tag ? `<span class="tag">${tag}</span>` : ''}
    <span class="sec-val" id="${valId}"></span>
    <span class="xsec-arw" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></span>
  </div>`;
}

function labSectionHTML(){
  /* 2026-12-28 공홈 승격 — 룸 어쿠스틱(04) 섹션은 베타 페이지에서만 붙인다.
     정식 configurator.html 에서는 DOM 에 아예 만들지 않는다(노출 0건). */
  const acSection = ROOM_ACOUSTIC ? `
    <section class="sec xsec ac-sec" data-xsec="ac">
      ${xsecHead('04', '룸 어쿠스틱', '베타', 'xsecAcVal')}
      <div class="xsec-b" hidden>
        <div class="xsec-in">
        <p class="ac-lead">부스 안에서 소리가 울리는 자리를 골라 잡습니다. 용도와 트림만 고르면 3D 부스에 바로 장착됩니다.</p>

        <div class="ac-step"><b>STEP 1</b><span>용도</span><i></i></div>
        <div class="ac-uses">
          ${ACOUSTIC_USES.map(u => `<button type="button" class="ac-use" data-ac-use="${u.v}" aria-pressed="false">
            ${acIcon(u.v)}<span class="tx"><b>${u.label}</b><small>${u.sub}</small></span>
          </button>`).join('')}
        </div>
        <p class="ac-applied" id="acUseApplied" aria-live="polite" hidden>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.2 4.2L19 7"/></svg>
          <span>추천 조합이 바로 적용됐어요 · 아래에서 구성을 바꿀 수 있어요</span>
        </p>
        <p class="ac-usedesc" id="acUseDesc"></p>

        <div class="ac-step"><b>STEP 2</b><span>룸 어쿠스틱 패키지</span><i></i></div>
        <div class="ac-packs">
          ${['none','value','studio','custom'].map(p => `<button type="button" class="ac-pack" data-ac-pkg="${p}" aria-pressed="false">
            <span class="rd" aria-hidden="true"></span>
            <span class="tx">
              <span class="nm"><b>${AC_PKG_LABEL[p]}</b><i>${AC_PKG_SUB[p]}</i><span class="ac-badge">추천</span>${p !== 'none' ? CONSULT_BADGE_HTML : ''}</span>
              <span class="comp" data-ac-comp="${p}"></span>
            </span>
          </button>`).join('')}
        </div>
        <div class="ac-price"><span>금액</span><b>${AC_PRICE_NOTE}</b>${CONSULT_BADGE_HTML}</div>

        <div class="ac-custom" id="acCustom" hidden>
          <div class="ac-crow">
            <div class="lb">코너 베이스트랩<small>앞·뒤 4코너 상단 · 8개는 상·하단</small></div>
            <div class="seg" role="group" aria-label="코너 베이스트랩 개수">
              ${AC_BASS_STEPS.map(n => `<button type="button" data-ac-bass="${n}" aria-pressed="false">${n}</button>`).join('')}
            </div>
          </div>
          <div class="ac-crow">
            <div class="lb">뒷벽 원목 디퓨저<small>눈높이 900~1,700mm · 책상 있으면 그 위로</small></div>
            <div class="seg" role="group" aria-label="뒷벽 디퓨저 장수">
              ${AC_DIFF_STEPS.map(n => `<button type="button" data-ac-diff="${n}" aria-pressed="false">${n}</button>`).join('')}
            </div>
          </div>
          <div class="ac-crow">
            <div class="lb">천장 클라우드<small>천장 중앙 흡음 패널</small></div>
            <div class="seg" role="group" aria-label="천장 클라우드 장수">
              ${AC_CLOUD_STEPS.map(n => `<button type="button" data-ac-cloud="${n}" aria-pressed="false">${n}</button>`).join('')}
            </div>
          </div>
        </div>

        <p class="ac-note" id="acNote"></p>
        <button type="button" class="ac-view3d" id="acView3d">3D에서 장착 상태 보기 →</button>
        </div>
      </div>
    </section>` : '';
  return `
    <section class="sec xsec xsec-space" data-xsec="space">
      ${xsecHead('03', '내 공간 체험', '악기 · 사람 · 배경', 'xsecSpaceVal')}
      <div class="xsec-b" hidden>
        <div class="xsec-in">
        <p class="lab-lead">악기를 하나 누르면 그 자리에 바로 서고, 규격이 맞는지 아래에서 확인합니다.</p>

        <div class="lab-inst" role="group" aria-label="악기·장비 선택">
          ${LAB_INST.map(p => `<button type="button" class="lab-inst-b" data-lab-inst="${p.id}" aria-pressed="false">
            ${labInstIcon(p.id)}<b>${p.name}${p.id === 'drum' ? ' ' + CONSULT_BADGE_HTML : ''}</b><small>${p.sub}</small>
          </button>`).join('')}
        </div>
        <p class="lab-pick-note" id="labPickNote">악기를 누르면 3D에 바로 배치됩니다 · 한 번 더 누르면 사라집니다</p>

        <div class="lab-size" id="labSize" hidden>
          <div class="lab-key-h"><b>장비 규격</b><span>실물 가로 × 깊이</span></div>
          <div class="lab-size-in">
            <label><span>가로</span><input type="number" id="labSizeW" inputmode="numeric" step="10" aria-label="장비 가로(mm)"><em>mm</em></label>
            <i aria-hidden="true">×</i>
            <label><span>깊이</span><input type="number" id="labSizeD" inputmode="numeric" step="10" aria-label="장비 깊이(mm)"><em>mm</em></label>
            <button type="button" class="lab-size-reset" data-lab-size-reset>기본값</button>
          </div>
          <p class="lab-size-note" id="labSizeNote">피아노·책상 실물 크기를 넣으면 3D 크기와 여유 판정이 바로 바뀝니다.</p>
        </div>

        <div class="lab-row2">
          <div class="lab-key">
            <div class="lab-key-h"><b>키</b><span id="labHVal">175 cm</span></div>
            <input type="range" class="lab-hrange" id="labH" min="150" max="195" step="1" value="175"
                   aria-label="캐릭터 키(150~195cm)" aria-valuetext="175cm">
            <div class="lab-hscale" aria-hidden="true"><span>150</span><span>175</span><span>195</span></div>
          </div>
          <div class="lab-char">
            <div class="lab-key-h"><b>캐릭터</b><span>사람 미리보기</span></div>
            <button type="button" class="lab-sw" id="labCharToggle" role="switch" aria-checked="true" aria-label="캐릭터 표시">
              <i aria-hidden="true"></i><span>켜짐</span>
            </button>
          </div>
        </div>

        <div class="lab-bg">
          <div class="lab-key-h"><b>배경</b><span>부스 밖 분위기</span></div>
          <div class="seg three lab-bgseg" role="group" aria-label="배경 테마">
            ${BG_THEMES.map(t => `<button type="button" data-lab-bg="${t.v}" aria-pressed="false">${t.short}</button>`).join('')}
          </div>
        </div>

        <div class="lab-room" id="labRoom">
          <div class="lab-room-h">
            <div class="lab-key-h"><b>내 방 크기</b><span>바닥 경계선 · 문 열림 여유</span></div>
            <button type="button" class="lab-sw" id="roomToggle" role="switch" aria-checked="false" aria-label="내 방 크기 표시">
              <i aria-hidden="true"></i><span>꺼짐</span>
            </button>
          </div>
          <div class="lab-room-body" id="roomBody" hidden>
            <div class="lab-room-pre" role="group" aria-label="방 크기 예시">
              <button type="button" data-room-preset="small" aria-pressed="false">작은방<small>2,400×3,000</small></button>
              <button type="button" data-room-preset="medium" aria-pressed="true">보통방<small>3,000×3,400</small></button>
              <button type="button" data-room-preset="large" aria-pressed="false">큰방<small>3,600×4,200</small></button>
            </div>
            <div class="lab-size-in lab-room-in">
              <label><span>가로</span><input type="number" id="roomW" inputmode="numeric" step="100" min="1500" max="8000" value="3000" aria-label="내 방 가로(mm)"><em>mm</em></label>
              <i aria-hidden="true">×</i>
              <label><span>세로</span><input type="number" id="roomD" inputmode="numeric" step="100" min="1500" max="8000" value="3400" aria-label="내 방 세로(mm)"><em>mm</em></label>
            </div>
            <div class="lab-room-res" id="roomRes" aria-live="polite"></div>
          </div>
        </div>

        <div class="lab-fit" id="labFit" aria-live="polite"></div>
        <div class="lab-grade" id="labGrade" role="status" aria-live="polite" hidden></div>
        <p class="lab-tip">위치·회전은 3D 화면 아래 <b>배치</b> 버튼에서 옮깁니다.</p>
        </div>
      </div>
    </section>

    ${acSection}
  `;
}

/* ---- 악기·용도 ↔ 부스 등급 자동 추천 (2026-12-05) --------------
   드럼처럼 진동·음량이 큰 악기를 슈퍼싱글(1중)에 넣었을 때 "불가능합니다"로 막는 대신
   더블(4면 2중) 등급을 권하고, 버튼 한 번으로 등급과 필요한 규격을 바로 맞춥니다.
   · LAB_LOUD 에 한 줄만 추가하면 같은 안내가 그 악기에도 붙습니다. */
const LAB_LOUD = {
  drum: { icon:'🥁', name:'드럼' }
};
/* 더블을 권할 때 최소 외경(한 변 mm) — 드럼이 실제로 들어가는 선 */
const LAB_GRADE_MIN_MM = 2000;
const LAB_GRADE_NAME = { ss:'슈퍼싱글', ssp:'슈퍼싱글 플러스', db:'더블' };

/* 지금 상태가 "고음량 악기 + 슈퍼싱글(·플러스)" 인지 — 맞으면 안내할 내용을 돌려줍니다 */
function labGradeAdvice(){
  if (!lab.on || !lab.inst) return null;
  const loud = LAB_LOUD[lab.inst];
  if (!loud) return null;
  if (state.model !== 'ss' && state.model !== 'ssp') return null;
  const sp = lab.space || labSpace();
  return { loud, grade: LAB_GRADE_NAME[state.model] || '슈퍼싱글', blocked: sp.status === 'blocked' };
}

/* [더블로 맞추기] 목표 규격 — 더블(4면 2중 · 벽 440mm) 기준으로 악기가 실제로 들어가고
   문짝 여닫이·의자 여유까지 남는 "추천 외경"(labRecOuter)과 같은 값입니다 (#4063-1 정본 · 베타 정합).
   예전에는 더블 표준(2,200 × 2,400)을 그대로 목표로 삼아, 드럼에 '바로 맞추기'를 누르면
   문짝이 닿는 규격(주의 · 문짝 닿음)이 적용되고 판정 카드는 다시 2,300 × 2,600 을
   추천하는 모순이 있었습니다. labRecOuter 는 지금 등급의 벽 두께로 계산하므로 더블 기준으로
   잠시 바꿔 계산합니다 (지금 규격보다 작아지지 않게 잡는 것도 그대로). */
function labDoubleTarget(){
  const prevModel = state.model;
  state.model = 'db';
  try {
    const rec = labRecOuter();
    return fitDims(rec.w, rec.d, 'db');
  } finally {
    state.model = prevModel;
  }
}

/* ---- 내 방 크기 확인 (2026-12-16 12회차) — 방 바닥 경계선 + 문 열림 여유 판정 ---- */
const ROOM_PRESETS = [
  { id: 'small',  label: '작은방', w: 2400, d: 3000 },
  { id: 'medium', label: '보통방', w: 3000, d: 3400 },
  { id: 'large',  label: '큰방',   w: 3600, d: 4200 }
];
const roomCheck = { on: false, w: 3000, d: 3400, group: null };

function roomCheckEval(){
  const out = outerDims();
  const rw = roomCheck.w, rd = roomCheck.d;
  const gapW = rw - out.w, gapD = rd - out.d;
  const doorWall = 'front';
  const doorGap = gapD;
  let status = 'ok';
  if (gapW < 0 || gapD < 0) status = 'over';
  else if (gapW < 100 || gapD < 100 || doorGap < 750) status = 'tight';
  return { status, gapW, gapD, doorGap, doorWall, out, rw, rd };
}

function disposeGroupMeshes(g){
  if (!g) return;
  g.traverse(o => {
    if (o.geometry) o.geometry.dispose();
    if (o.material){
      const arr = Array.isArray(o.material) ? o.material : [o.material];
      arr.forEach(m => m && m.dispose && m.dispose());
    }
  });
}

function buildRoomBoundary(){
  if (!scene) return;
  if (roomCheck.group){
    scene.remove(roomCheck.group);
    disposeGroupMeshes(roomCheck.group);
    roomCheck.group = null;
  }
  if (!roomCheck.on) return;

  const fp = boothFootprint();
  const ev = roomCheckEval();
  const colorHex = ev.status === 'ok' ? 0x1F8A5B : (ev.status === 'tight' ? 0xC26D18 : 0xB42318);
  const rwM = ev.rw / 1000, rdM = ev.rd / 1000;
  const y = EXT_BASE_Y + 0.004;

  const g = new THREE.Group();
  g.name = 'roomBoundary';

  /* 방 바닥 영역 (반투명) */
  const fill = new THREE.Mesh(
    new THREE.PlaneGeometry(rwM, rdM),
    new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.08, side: THREE.DoubleSide, depthWrite: false })
  );
  fill.rotation.x = -Math.PI / 2;
  fill.position.set(fp.cx, y, fp.cz);
  g.add(fill);

  /* 방 외곽 테두리 */
  const hw = rwM / 2, hd = rdM / 2;
  const pts = [
    new THREE.Vector3(fp.cx - hw, y + 0.002, fp.cz - hd),
    new THREE.Vector3(fp.cx + hw, y + 0.002, fp.cz - hd),
    new THREE.Vector3(fp.cx + hw, y + 0.002, fp.cz + hd),
    new THREE.Vector3(fp.cx - hw, y + 0.002, fp.cz + hd)
  ];
  const border = new THREE.LineLoop(
    new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineBasicMaterial({ color: colorHex, transparent: true, opacity: 0.92 })
  );
  g.add(border);

  /* 바깥 문 열림·출입 공간 반원 존 (반경 0.82m) */
  const wd = wallDesc(ev.doorWall);
  const doorCenterLocal = doorX0Of() + doorWidthM() / 2;
  const doorZone = new THREE.Mesh(
    new THREE.CircleGeometry(0.82, 24, 0, Math.PI),
    new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.14, side: THREE.DoubleSide, depthWrite: false })
  );
  doorZone.rotation.x = -Math.PI / 2;
  if (ev.doorWall === 'front'){
    doorZone.position.set(-doorCenterLocal, y + 0.003, fp.z1);
    doorZone.rotation.z = 0;
  } else if (ev.doorWall === 'left'){
    doorZone.position.set(fp.x0, y + 0.003, -doorCenterLocal);
    doorZone.rotation.z = -Math.PI / 2;
  } else {
    doorZone.position.set(fp.x1, y + 0.003, doorCenterLocal);
    doorZone.rotation.z = Math.PI / 2;
  }
  g.add(doorZone);

  scene.add(g);
  roomCheck.group = g;
  invalidate(2);
}

function roomSyncUI(){
  const sw = $('#roomToggle');
  const body = $('#roomBody');
  if (sw){
    sw.setAttribute('aria-checked', roomCheck.on ? 'true' : 'false');
    const sp = sw.querySelector('span');
    if (sp) sp.textContent = roomCheck.on ? '켜짐' : '꺼짐';
  }
  if (body) body.hidden = !roomCheck.on;
  const iw = $('#roomW'), id = $('#roomD');
  if (iw && document.activeElement !== iw) iw.value = String(roomCheck.w);
  if (id && document.activeElement !== id) id.value = String(roomCheck.d);
  document.querySelectorAll('[data-room-preset]').forEach(b => {
    const p = ROOM_PRESETS.find(x => x.id === b.dataset.roomPreset);
    b.setAttribute('aria-pressed', (p && p.w === roomCheck.w && p.d === roomCheck.d) ? 'true' : 'false');
  });
}

function roomRenderCard(){
  roomSyncUI();
  const box = $('#roomRes');
  if (!box || !roomCheck.on) return;
  const ev = roomCheckEval();
  const badgeCls = ev.status === 'ok' ? 'room-ok' : (ev.status === 'tight' ? 'room-tight' : 'room-over');
  const badgeTxt = ev.status === 'ok' ? '설치 가능' : (ev.status === 'tight' ? '여유 빠듯' : '방보다 큼');
  let desc = '';
  if (ev.status === 'over'){
    const overW = ev.gapW < 0 ? `가로 ${fmt(-ev.gapW)}mm` : '';
    const overD = ev.gapD < 0 ? `세로 ${fmt(-ev.gapD)}mm` : '';
    const partsTxt = [overW, overD].filter(Boolean).join(' · ');
    desc = `부스 외경(${fmt(ev.out.w)}×${fmt(ev.out.d)})이 방보다 <b>${partsTxt}</b> 더 커서 들어가지 않아요.`;
  } else if (ev.status === 'tight'){
    desc = ev.doorGap < 750
      ? `부스는 들어가지만 문 앞 여유가 <b>${fmt(ev.doorGap)}mm</b>로 좁아요. 문 방향이나 부스 위치를 조정해 보세요.`
      : `부스는 들어가지만 벽 이격 여유(가로 ${fmt(ev.gapW)}mm · 세로 ${fmt(ev.gapD)}mm)가 빠듯해요. 현장 실측 확인을 권해요.`;
  } else {
    desc = `좌우 합 <b>${fmt(ev.gapW)}mm</b> · 앞뒤 합 <b>${fmt(ev.gapD)}mm</b> 여유가 남아 문 열림까지 무리 없어요.`;
  }
  box.innerHTML = `<div class="lab-room-top"><span class="lab-badge ${badgeCls}">${badgeTxt}</span><b>방 ${fmt(ev.rw)}×${fmt(ev.rd)} vs 부스 ${fmt(ev.out.w)}×${fmt(ev.out.d)}</b></div><p>${desc}</p>`;
  syncInnerFitBar();
}

function roomToggle(on){
  roomCheck.on = (on === undefined) ? !roomCheck.on : !!on;
  if (roomCheck.on && state.view === 'interior') setView('cut', true);
  buildRoomBoundary();
  roomRenderCard();
  shareUrlSoon();          // 내 방 크기 ON/OFF 도 공유 항목입니다 (2026-12-23 15회차)
  if (roomCheck.on){
    const ev = roomCheckEval();
    showToast(ev.status === 'ok' ? '내 방 경계선을 바닥에 표시했습니다' : (ev.status === 'tight' ? '방 여유가 빠듯합니다 — 바닥 경계선을 확인하세요' : '부스가 방 크기보다 큽니다'));
  } else {
    syncInnerFitBar();
    invalidate(2);
  }
}

function roomSetSize(w, d){
  const nw = Math.max(1500, Math.min(8000, Math.round(w)));
  const nd = Math.max(1500, Math.min(8000, Math.round(d)));
  roomCheck.w = nw;
  roomCheck.d = nd;
  if (!roomCheck.on) roomCheck.on = true;
  buildRoomBoundary();
  roomRenderCard();
  shareUrlSoon();          // 내 방 가로×세로도 공유 항목입니다 (2026-12-23 15회차)
}

function labRenderGrade(){
  const box = $('#labGrade');
  if (!box) return;
  const adv = labGradeAdvice();
  if (!adv){
    if (!box.hidden){ box.hidden = true; box.innerHTML = ''; box.classList.remove('is-blocked'); box.dataset.sig = ''; }
    return;
  }
  const tgt = labDoubleTarget();
  const rec = labRecOuter();
  const wide = { w: Math.max(LAB_GRADE_MIN_MM, rec.w), d: Math.max(LAB_GRADE_MIN_MM, rec.d) };
  const sig = [adv.grade, adv.blocked ? 1 : 0, state.w, state.d, tgt.w, tgt.d, wide.w, wide.d].join('|');
  box.hidden = false;
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.classList.toggle('is-blocked', adv.blocked);
  box.innerHTML = `
    <div class="lg-head">
      <span class="lg-ico" aria-hidden="true">${adv.loud.icon}</span>
      <div class="lg-tx">
        <b>더블 등급을 추천드려요</b>
        <p><b>${adv.loud.name}</b>${josa(adv.loud.name, '은', '는')} 진동·음량이 커서 ${adv.grade}에서는 차음이 부족할 수 있어요. 더 나은 차음을 위해 <b>더블(4면 2중)</b> 등급을 추천드려요!</p>
      </div>
    </div>
    ${adv.blocked ? `<p class="lg-narrow">공간이 좁아 ${adv.loud.name} 배치가 어려워요 — 외경 ${fmt(wide.w)} × ${fmt(wide.d)}으로 넓히면 들어갑니다.</p>` : ''}
    <button type="button" class="lg-go" data-lab-grade="db">더블로 바로 맞추기 <span aria-hidden="true">${fmt(tgt.w)} × ${fmt(tgt.d)} →</span></button>
    ${adv.blocked ? `<button type="button" class="lg-widen" data-lab-widen="1">공간만 먼저 넓히기 <span aria-hidden="true">${fmt(wide.w)} × ${fmt(wide.d)}</span></button>` : ''}
  `;
}

/* [더블로 바로 맞추기] — 등급을 더블로 바꾸고, 더블 벽(4면 220mm)에서 악기가 실제로
   놓이는 추천 외경(labDoubleTarget)으로 함께 맞춥니다.
   등급·규격을 한 번에 확정한 뒤 전체 UI(사양 요약·금액·판정 카드)를 다시 그리고, 자리도
   가장 여유 있는 곳으로 옮긴 다음 토스트를 띄웁니다 — 토스트·상단·패널·사양 요약이
   언제나 같은 규격·금액을 가리킵니다 (#4063-1 정본 · 베타 정합: 예전에는 자리를
   옮기지 않고 60ms 뒤 토스트를 띄워, 적용 직후 '주의 · 문짝 닿음'이 남았습니다). */
function labApplyDoubleGrade(){
  if (!lab.on) return;
  hideToast();
  cancelSizeEase();                /* 앞선 조작의 이징이 남아 있으면 새 규격을 덮어쓰므로 끊습니다 */
  const prevW = state.w, prevD = state.d;
  state.model = 'db';
  const tgt = labDoubleTarget();
  state.w = tgt.w; state.d = tgt.d;
  if (!labFit().fits){
    /* 놓을 수 있는 규격을 찾지 못한 예외 — 같은 기준(추천 외경)으로 한 번 더 넓힙니다 */
    const rec = labRecOuter();
    const recFit = fitDims(rec.w, rec.d, 'db');
    state.w = recFit.w; state.d = recFit.d;
  }
  const grew = state.w !== prevW || state.d !== prevD;
  guardRailU(true);
  syncUI();
  rebuild();
  labSettlePlace(state.w, state.d);
  labUpdateCard();
  showToast(grew
    ? `더블 등급으로 맞췄습니다 · 외경 ${fmt(state.w)} × ${fmt(state.d)}`
    : '더블 등급으로 맞췄습니다');
}

/* [공간만 먼저 넓히기] — 등급은 그대로 두고 드럼이 들어가는 규격으로 넓힙니다.
   목표는 판정 카드의 "추천 외경"과 같은 값이라 두 카드의 숫자가 엇갈리지 않습니다. */
function labWidenForDrum(){
  const rec = labRecOuter();
  const fit = fitDims(Math.max(LAB_GRADE_MIN_MM, rec.w), Math.max(LAB_GRADE_MIN_MM, rec.d));
  const w = fit.w, d = fit.d;
  if (w === state.w && d === state.d){
    labUpdateCard();
    showToast('지금 규격으로도 드럼이 들어갑니다');
    return;
  }
  hideToast();
  cancelSizeEase();
  state.w = w; state.d = d;
  guardRailU(true);
  syncUI();
  rebuild();
  labSettlePlace(state.w, state.d);
  labUpdateCard();
  showToast(`외경 ${fmt(state.w)} × ${fmt(state.d)}으로 넓혔습니다`);
}

/* 두 안 카드 — 가성비(원장 안) vs 넉넉(할증 포함). 금액·차액·장비 판정을 나란히 두고
   각 카드에서 바로 적용합니다. 고객 문구이므로 공개 금지어를 쓰지 않습니다. */
function labSplitPlanHTML(g){
  const card = kind => {
    const dims = kind === 'value' ? g.value : g.ample;
    const status = kind === 'value' ? g.vStatus : g.aStatus;
    const total = kind === 'value' ? g.vTotal : g.aTotal;
    const pick = g.pick === kind;
    const cur = dims.w === state.w && dims.d === state.d;
    const tag = kind === 'value' ? '가성비 안 · 분할 없음' : '넉넉한 안 · 천장 이음 포함';
    const act = cur
      ? '<span class="lsg-current">지금 적용 중</span>'
      : `<button type="button" class="lab-rec${pick ? '' : ' ghost'}" data-lab-plan="${dims.w},${dims.d}">이 안으로 적용 <span aria-hidden="true">${fmt(dims.w)} × ${fmt(dims.d)} →</span></button>`;
    return `<div class="lsg-plan${pick ? ' is-pick' : ''}">
      <div class="lsg-top"><span class="lsg-tag">${tag}</span>${pick ? '<span class="lsg-pick">추천</span>' : ''}</div>
      <div class="lsg-mid"><b>${fmt(dims.w)} × ${fmt(dims.d)}</b><span class="lab-badge ${status}">${LAB_PLAN_LABEL[status] || ''}</span></div>
      <div class="lsg-money">${fmt(total)}원${kind === 'ample' && g.diff ? `<i>+${fmt(g.diff)}원</i>` : ''}</div>
      ${act}
    </div>`;
  };
  return `<div class="lsg-guard">
    <p class="lsg-lead">천장 원장은 2,400mm 한 장으로 깝니다. 짧은 변이 이보다 길면 원장을 이어 붙이고 이음 자리를 마감하는 공정이 더해져 금액이 크게 오릅니다. 짧은 변을 2,400mm로 맞추면 <b>${fmt(g.diff)}원</b>이 빠집니다 — 두 안을 같이 봐 주세요.</p>
    <div class="lsg-plans">${card('value')}${card('ample')}</div>
    <p class="lsg-foot">금액은 지금 고른 옵션·운송까지 포함한 예상 합계입니다. 어느 쪽을 누르든 규격·금액·3D가 바로 바뀝니다.</p>
  </div>`;
}

/* 천장 분할 안내(#splitAlert) — 17회차 (2026-12-28 · 2026-12-29 P1~P3 수정)
   · 분할 경고(is-split)일 때만 2,400mm로 맞출 규격(cut)의 악기·장비 판정 배지를 붙입니다.
     2,400mm 이내에는 배지를 만들지 않습니다(01 '배치 악기' 칩·03 공간 체험 카드와 중복 — P3).
   · cutSt 는 버튼을 누른 뒤 labSettlePlace 가 세우는 자리(회전 0°)를 기준으로 labSpace 와
     같은 키·어휘(narrow='딱 맞음' 등)로 판정합니다 — labStatusFor(0°/90° 허용 · tight='좁음')는
     labSplitGuard 추천 로직 전용으로 그대로 둡니다(P1·P2). */
let lastSplitAlertInfo = null;
function labStatusPlaced(outer){
  const p = labPreset();
  const inner = innerFor(outer.w, outer.d);
  const a0 = labAabbFor({ w: p.solid.w / 1000, d: p.solid.d / 1000 }, 0);
  if (inner.w < a0.hw * 2000 - 0.5 || inner.d < a0.hd * 2000 - 0.5) return 'blocked';
  const sideClear = Math.min(inner.w - a0.hw * 2000, inner.d - a0.hd * 2000) / 2;
  if (sideClear < LAB_TIGHT_MM) return 'narrow';
  if (!labBestPlaceAt(outer.w, outer.d)) return 'caution';
  if (inner.w >= p.ideal.w && inner.d >= p.ideal.d) return 'roomy';
  return 'ok';
}
function splitFitInfo(){
  const sp = PSP.parts(GRADE_KEY[state.model] || 'value', state.w, state.d, PRICE_H);
  const bad = PSP.splitNotice(sp), ok = PSP.splitHint(sp);
  const cut = labValueOuter({ w: sp.w, d: sp.d });
  const moved = cut.w !== sp.w || cut.d !== sp.d;
  const on = !!(lab.on && lab.inst);
  const cutSt = (on && bad && moved) ? labStatusPlaced(cut) : '';
  const save = moved ? estimateTotalAt(sp.w, sp.d) - estimateTotalAt(cut.w, cut.d) : 0;
  return { sp, bad, ok, cut, moved, on, cutSt, save,
    name: on ? labPreset().name : '', limit: PSP.SPLIT_LIMIT };
}
function splitFitBadgeHTML(info){
  if (!info.on || !info.bad || !info.moved || !info.cutSt) return '';
  const st = info.cutSt;
  const label = LAB_STATUS_SHORT[st] || LAB_STATUS_LABEL[st] || '';
  const kTxt = `${info.limit.toLocaleString('ko-KR')}mm 맞춤 시`;
  return `<span class="sa-fitbag" data-fit-kind="cut" data-fit-status="${st}">`
    + `<span class="sa-k">${kTxt}</span><b>${info.name}</b>`
    + `<span class="lab-badge ${st}">${label}</span></span>`;
}
function syncSplitAlert(){
  const splitAlert = $('#splitAlert');
  if (!splitAlert) return;
  const info = splitFitInfo();
  lastSplitAlertInfo = info;
  const badge = splitFitBadgeHTML(info);
  splitAlert.hidden = !info.bad && !info.ok;
  splitAlert.classList.toggle('is-split', !!info.bad);
  splitAlert.classList.toggle('has-fit', !!badge);
  if (info.bad){
    /* 짧은 변을 2,400mm로 내렸을 때의 절약액 — 바로 누를 수 있는 버튼으로 */
    const saveTxt = info.save > 0 ? ` · −${PSP.man(info.save)} 원` : '';
    splitAlert.innerHTML = `<span class="sa-main"><span class="sa-tx">${info.bad}</span>${badge}</span>`
      + (info.moved ? `<button type="button" class="sa-fit" data-split-fit="1">${info.limit.toLocaleString('ko-KR')}mm로 맞추기${saveTxt}</button>` : '');
  } else {
    splitAlert.textContent = info.ok || '';
  }
}

function labUpdateCard(){
  const box = $('#labFit');
  if (!box) return;
  if (!lab.on){
    lab.blocked = false;
    const sec0 = document.querySelector('[data-xsec="space"]');
    if (sec0) sec0.classList.remove('is-blocked');
    box.innerHTML = `<div class="lab-fit-h"><span class="lab-badge idle">준비</span><b>악기를 고르면 공간을 계산합니다</b></div>
      <p class="lab-fit-n">위에서 악기를 하나 누르면 그 자리에 바로 배치하고, 규격(외경) 대비 실제 내경 여유와 남는 바닥을 계산해 드립니다.</p>`;
    const v = $('#xsecSpaceVal');
    if (v) v.textContent = '악기 없음';
    const smLab = $('#smLab');
    if (smLab){ smLab.hidden = true; smLab.innerHTML = ''; }
    labRenderGrade();
    syncInnerFitBar();
    syncSplitAlert();
    return;
  }
  const sp = labSpace();
  lab.space = sp;
  const fit = sp.fit, need = sp.need, inner = fit.inner;
  const p = labPreset();
  const size = p.size || null;
  const idealBase = labOuterFor(fit.ideal);
  const idealOuter = labEnsurePlaceable(labKeepOuter(idealBase));
  const idealInner = innerFor(idealOuter.w, idealOuter.d);
  const idealGrow = labGrows(idealOuter);
  const rec = labRecOuter();
  const recGrow = labGrows(rec);
  /* 문짝 닿음만으로 '주의'가 뜬 경우 — 규격을 키우기 전에 지금 규격 안에서 문짝을 피할 자리가 있는지 본다 (#3809-2) */
  const doorCaution = sp.status === 'caution' && sp.doorHit;
  const doorFixable = doorCaution && !!labBestPlaceAt(state.w, state.d);
  /* 넓히자고 권하는 안이 천장 원장(2,400mm) 구간을 넘으면 가성비 안을 함께 계산합니다 */
  const cand = (sp.status === 'blocked' || sp.status === 'narrow' || sp.status === 'caution') ? rec
    : (sp.status === 'ok' && idealGrow ? idealOuter : null);
  const guard = (cand && labGrows(cand)) ? labSplitGuard(cand) : null;
  const guardValue = !!(guard && guard.pick === 'value');
  const target = guard ? guard.ample : rec;
  const label = LAB_STATUS_LABEL[sp.status];
  const rotDeg = labRotDeg();
  const sizeTxt = size ? `(${fmt(size.w)} × ${fmt(size.d)}mm)` : '';
  const nameJosa = (a, b) => p.name + josa(p.name, a, b);
  let msg;
  if (sp.status === 'blocked'){
    /* 회전해도 실제로 들어가지 않는 경우 — 3D에 세우지 않고 규격을 키우도록 안내 */
    const b = fit.best || { shortW: fit.shortW, shortD: fit.shortD };
    const bits = [];
    if (b.shortW) bits.push(`가로 ${fmt(b.shortW)}mm`);
    if (b.shortD) bits.push(`세로 ${fmt(b.shortD)}mm`);
    msg = `지금 내경 ${fmt(inner.w)} × ${fmt(inner.d)}에는 ${p.name}${sizeTxt}${josa(p.name, '이', '가')} 들어가지 않습니다. ${bits.length ? `회전해도 ${bits.join(' · ')} 부족합니다. ` : ''}넉넉한 연주 공간을 위해 추천 외경 ${fmt(target.w)} × ${fmt(target.d)}이 필요합니다.`;
  } else if (sp.status === 'narrow'){
    const clearTxt = `벽과 여유가 ${Math.max(0, Math.round(sp.minClear * 1000))}mm뿐입니다 — 딱 맞습니다.`;
    msg = !recGrow
      ? `들어가지만 ${clearTxt} 규격은 충분하니 악기를 가운데 쪽으로 조금 옮겨 주세요.`
      : (guardValue
          ? `들어가지만 ${clearTxt} 더 넓히면 문 여닫이·의자 공간이 남습니다. 다만 천장 원장을 넘는 규격이라 아래처럼 두 안으로 나뉩니다.`
          : `들어가지만 ${clearTxt} 문 여닫이·의자 공간까지 두려면 외경 ${fmt(target.w)} × ${fmt(target.d)}을 권합니다.`);
  } else if (sp.status === 'caution'){
    msg = sp.doorHit
      ? (fit.roomy
          ? `문 여닫이 90° 반경과 겹칩니다. 공간 여유는 충분하니 규격을 키우기보다 문 쪽에서 안쪽으로 옮기거나 문 방향(좌우·경첩)을 바꿔 보세요.`
          : `문 여닫이 90° 반경과 겹칩니다. 문 쪽에서 조금 안쪽으로 옮기거나 규격을 넓혀 주세요.`)
      : `벽 여유가 ${Math.max(0, Math.round(sp.minAny * 1000))}mm뿐입니다 — 문 여닫이·의자 공간이 빠듯합니다. 가운데 쪽으로 옮기거나 규격을 조금 넓혀 주세요.`;
  } else if (sp.personGap < 0.03){
    msg = `사람이 벽에 닿습니다. 가운데 쪽으로 조금 옮겨 주세요.`;
  } else if (sp.status === 'ok'){
    msg = !idealGrow
      ? `${nameJosa('은', '는')} 들어갑니다. 지금 규격이면 여유가 충분합니다.`
      : (guardValue
          ? `${nameJosa('은', '는')} 들어갑니다. 의자 뒤 여유를 더 두려면 외경 ${fmt(guard.ample.w)} × ${fmt(guard.ample.d)}까지 키울 수 있지만, 천장 원장을 이어 붙이는 구간이라 아래 두 안으로 비교해 드립니다.`
          : `${nameJosa('은', '는')} 들어갑니다 — 의자 뒤 여유를 넉넉히 두려면 외경 ${fmt(idealOuter.w)} × ${fmt(idealOuter.d)}(내경 ${fmt(idealInner.w)} × ${fmt(idealInner.d)})을 권합니다.`);
  } else {
    msg = `${nameJosa('은', '는')} 지금 내경에서 여유롭습니다. 의자 뒤 여유 300mm까지 계산한 값입니다.`;
  }
  /* 키우기 버튼에 "얼마 오르는지"를 먼저 적어 둡니다 (2026-12-10 — 금액이 갑자기
     튀지 않게). 지금 규격 합계와 목표 규격 합계를 같은 옵션·운송 기준으로 계산한 차액입니다. */
  const curTotal = estimateTotalAt(state.w, state.d);
  const upDiff = (w, d) => {
    const t = estimateTotalAt(w, d), diff = t - curTotal;
    return diff > 0 ? `+${fmt(diff)}원` : '';
  };
  const upText = (w, d) => {
    const diff = upDiff(w, d);
    return diff ? `${fmt(w)} × ${fmt(d)} · <em>${diff}</em> →` : `${fmt(w)} × ${fmt(d)} →`;
  };
  /* 문짝 닿음만 있고 여유가 충분한 규격에서는 규격 키우기보다 자리부터 문짝을 피한다 */
  const doorFixBtn = doorFixable
    ? `<button type="button" class="lab-rec" data-lab-doorfit="1">문짝 피해서 다시 배치 <span aria-hidden="true">${fmt(state.w)} × ${fmt(state.d)} 그대로 →</span></button>`
    : '';
  const recBtn = guard ? '' : (doorCaution && fit.roomy
    ? (recGrow ? `<button type="button" class="lab-rec ghost" data-lab-rec="1">그래도 넓히면: 외경 ${fmt(rec.w)} × ${fmt(rec.d)}으로 키우기 <span aria-hidden="true">${upDiff(rec.w, rec.d) ? `<em>${upDiff(rec.w, rec.d)}</em> →` : ''}</span></button>` : '')
    : ((sp.status === 'blocked' || sp.status === 'narrow' || sp.status === 'caution')
      ? (recGrow ? `<button type="button" class="lab-rec" data-lab-rec="1">추천 외경으로 키우고 배치하기 <span aria-hidden="true">${upText(rec.w, rec.d)}</span></button>` : '')
      : ((sp.status === 'ok' && idealGrow)
          ? `<button type="button" class="lab-rec ghost" data-lab-rec="ideal">여유 있게: 외경 ${fmt(idealOuter.w)} × ${fmt(idealOuter.d)}으로 키우기 <span aria-hidden="true">${upDiff(idealOuter.w, idealOuter.d) ? `<em>${upDiff(idealOuter.w, idealOuter.d)}</em> →` : ''}</span></button>`
          : '')));
  const planBlock = guard ? labSplitPlanHTML(guard) : '';
  const gaps = (lab.pos && sp.clear)
    ? `<div class="lab-gaps" aria-label="장비 기준 벽 여유">
        <span>앞 <b>${labFmtGap(sp.clear.front)}</b></span>
        <span>뒤 <b>${labFmtGap(sp.clear.back)}</b></span>
        <span>좌 <b>${labFmtGap(sp.clear.left)}</b></span>
        <span>우 <b>${labFmtGap(sp.clear.right)}</b></span>
        <em>mm</em>
      </div>`
    : '';
  const hv = $('#xsecSpaceVal');
  if (hv){
    const svTx = `${p.name} · ${LAB_STATUS_SHORT[sp.status] || LAB_STATUS_LABEL[sp.status]}`;
    hv.innerHTML = `<span class="sv-tx">${escHtml(svTx)}</span>` + (p.id === 'drum' ? ' ' + CONSULT_BADGE_HTML : '');
  }
  box.innerHTML = `
    <div class="lab-fit-h">
      <span class="lab-badge ${sp.status}">${label}</span>
      <b>외경 ${fmt(state.w)} × ${fmt(state.d)}</b>
      ${sp.warn && sp.warn.length ? sp.warn.map(w => `<span class="lab-warn-badge ${w === 'door' ? 'soft' : ''}">${w === 'door' ? '문짝 닿음' : '사람 닿음'}</span>`).join('') : ''}
      <span class="lab-rot-tag">${rotDeg}°</span>
    </div>
    <p class="lab-inner-n">실제 내경 <b>${fmt(inner.w)} × ${fmt(inner.d)}</b> 기준</p>
    <p class="lab-fit-n">${msg}</p>
    ${sp.status === 'blocked' ? '' : gaps}
    ${sp.status === 'blocked' ? '' : `<p class="lab-free">배치 기준 실제 남는 바닥 <b>${sp.freeArea.toFixed(2)}㎡</b> · 여유 ${sp.freePct}%</p>`}
    ${planBlock}
    ${doorFixBtn}
    ${recBtn}
  `;
  const hud = $('#labHud');
  if (hud){
    hud.innerHTML = `<b>${p.name}</b><i>필요(내경) ${fmt(need.w)} × ${fmt(need.d)}</i><span class="lab-badge ${sp.status}">${LAB_STATUS_SHORT[sp.status] || label}</span>`;
  }
  const smLab = $('#smLab');
  if (smLab){
    const stTxt = LAB_STATUS_SHORT[sp.status] || label;
    smLab.innerHTML = `<span class="sm-lab-name">${p.name}</span><span class="lab-badge ${sp.status}">${stTxt}</span>`;
    smLab.hidden = false;
  }
  lab.lastStatus = sp.status;
  labApplyBlocked();
  labRenderGrade();
  syncInnerFitBar();
  syncSplitAlert();
}

/* 01 규격 내경 안내 바로 아래 — 현재 악기 배치 + 내 방 크기 판정을 실시간 배지로 보여 주고,
   누르면 03 내 공간 체험의 해당 카드로 바로 이동합니다 (2026-12-21 14회차) */
function syncInnerFitBar(){
  syncShareSummary();      // 악기 배치·내 방 판정이 바뀔 때마다 공유 요약도 같은 시점에 (2026-12-25 16회차)
  const bar = $('#innerFitBar');
  if (!bar) return;
  const chips = [];
  if (lab.on && lab.inst && lab.space){
    const p = labPreset();
    const st = lab.space.status;
    const stTxt = LAB_STATUS_SHORT[st] || LAB_STATUS_LABEL[st] || '';
    chips.push(`<button type="button" class="ifb-chip" data-jump-space="fit" title="내 공간 체험 · 악기 판정으로 이동">
      <span class="ifb-k">배치 악기</span><b>${p.name}${p.id === 'drum' ? ' ' + CONSULT_BADGE_HTML : ''}</b><span class="lab-badge ${st}">${stTxt}</span>
    </button>`);
  }
  if (roomCheck.on){
    const ev = roomCheckEval();
    const badgeCls = ev.status === 'ok' ? 'room-ok' : (ev.status === 'tight' ? 'room-tight' : 'room-over');
    const badgeTxt = ev.status === 'ok' ? '설치 가능' : (ev.status === 'tight' ? '여유 빠듯' : '방보다 큼');
    chips.push(`<button type="button" class="ifb-chip" data-jump-space="room" title="내 공간 체험 · 내 방 크기로 이동">
      <span class="ifb-k">내 방</span><b>${fmt(ev.rw)}×${fmt(ev.rd)}</b><span class="lab-badge ${badgeCls}">${badgeTxt}</span>
    </button>`);
  }
  if (!chips.length){
    bar.hidden = true;
    bar.innerHTML = '';
    return;
  }
  bar.innerHTML = chips.join('');
  bar.hidden = false;
}

function labSyncSizeUI(){
  const box = $('#labSize');
  if (!box) return;
  const p = labBaseInst();
  if (!p.size || !lab.on){
    box.hidden = true;
    return;
  }
  box.hidden = false;
  const sz = labSizeOf(p.id);
  const iw = $('#labSizeW'), id = $('#labSizeD');
  if (iw && document.activeElement !== iw){
    iw.min = p.size.minW; iw.max = p.size.maxW; iw.value = sz.w;
  }
  if (id && document.activeElement !== id){
    id.min = p.size.minD; id.max = p.size.maxD; id.value = sz.d;
  }
  const note = $('#labSizeNote');
  if (note){
    const base = p.size;
    note.textContent = (sz.w === base.w && sz.d === base.d)
      ? `${p.name} 기본 규격 ${fmt(base.w)} × ${fmt(base.d)}mm — 실물이 다르면 직접 고치세요.`
      : `${p.name} ${fmt(sz.w)} × ${fmt(sz.d)}mm 로 계산 중 — 3D 크기·여유·설치 판정이 함께 바뀝니다.`;
  }
}
function labSetSize(w, d){
  const p = labBaseInst();
  if (!p.size) return;
  const clamp = (v, lo, hi, fallback) => {
    const n = Math.round(+v);
    if (!isFinite(n) || n <= 0) return fallback;
    return Math.max(lo, Math.min(hi, n));
  };
  const cur = labSizeOf(p.id);
  const cw = clamp(w, p.size.minW, p.size.maxW, cur.w);
  const cd = clamp(d, p.size.minD, p.size.maxD, cur.d);
  if (cw === cur.w && cd === cur.d) return;
  lab.dims[p.id] = { w: cw, d: cd };
  labSyncSizeUI();
  gaViewChanged('instrument_size', `${p.id} ${cw}x${cd}`);
  clearTimeout(lab.sizeTimer);
  lab.sizeTimer = setTimeout(() => {
    if (!lab.on) return;
    labBuild();
    labUpdateCard();
    invalidate(2);
  }, 150);
}
function labResetSize(){
  const p = labBaseInst();
  if (!p.size) return;
  delete lab.dims[p.id];
  labSyncSizeUI();
  if (lab.on){ labBuild(); labUpdateCard(); invalidate(2); }
  showToast(`${p.name} 기본 규격으로 되돌렸습니다`);
}

function labSyncMotionButtons(){
  document.querySelectorAll('[data-lab-motion]').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.labMotion === lab.motion ? 'true' : 'false');
  });
  const hr = $('#labH');
  if (hr){
    if (document.activeElement !== hr) hr.value = String(lab.h);
    hr.setAttribute('aria-valuetext', `${lab.h}cm`);
    /* 채워진 트랙 — 150~195cm 범위에서 현재 키 위치 */
    hr.style.setProperty('--hp', `${Math.round((lab.h - 150) / 45 * 100)}%`);
  }
  const edBtn = $('#labEditToggle');
  if (edBtn) edBtn.disabled = !lab.on;
  document.querySelectorAll('[data-lab-inst]').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.labInst === lab.inst ? 'true' : 'false');
  });
  const hv = $('#labHVal');
  if (hv) hv.textContent = `${lab.h} cm`;
  labSyncSizeUI();
}

function labScrollIfTight(){
  if (!lab.space) return;
  if (lab.space.status !== 'blocked' && lab.space.status !== 'narrow') return;
  const box = $('#labFit');
  if (!box) return;
  setTimeout(() => { try { box.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {} }, 90);
}
function labSetInst(id){
  if (lab.inst === id) return;
  lab.inst = id;
  if (lab.heldSax && lab.char){ lab.char.userData.j.body.remove(lab.heldSax); lab.heldSax = null; }
  labBuild();
  labSyncMotionButtons();
  labScrollIfTight();
  flashOption('character');
  if (lab.space && lab.space.status === 'blocked') showToast(`${labPreset().name} 설치 불가 · 추천 외경 ${labRecText()}`, 3600, 'warn');
  else showToast(`${labPreset().name} 배치로 바꿨습니다`);
}
function labSetMotion(m){
  lab.motion = m;
  gaView('motion', m);
  labPlace(false);
  labSyncMotionButtons();
  labRefreshSoon();
  labPoke(1500);
}
function labSetHeight(v){
  /* 2026-12-04 — 150~195cm 1cm 단위 슬라이더 */
  lab.h = Math.max(150, Math.min(195, Math.round(v)));
  gaViewChanged('height', lab.h);
  if (lab.char) lab.char.scale.setScalar(lab.h / 175);
  labMeasure();
  labSyncMotionButtons();
  if (lab.inst === 'vocal' || lab.inst === 'sax'){
    /* 마이크·악기 스탠드 높이가 키를 따라가야 하므로 다시 세웁니다 (슬라이더 연속 입력은 묶어서) */
    clearTimeout(lab.hTimer);
    lab.hTimer = setTimeout(() => { if (lab.inst === 'vocal' || lab.inst === 'sax') labBuild(); }, 160);
  } else {
    labPlace(false);
  }
  labPoke(1200);
}
function labApplyRecommend(mode){
  const fit = labFit();
  /* 여유(ideal)·적정 상태는 'ideal' 목표, 설치 불가·딱 맞음은 최소 필요 규격을 목표로 합니다.
     둘 다 지금 규격보다 작아지지 않게 잡고(부족한 축만 키움), 이미 넉넉하면 아무것도 바꾸지 않습니다. */
  const rec = (mode === 'ideal')
    ? labEnsurePlaceable(labKeepOuter(labOuterFor(fit.ideal)))
    : labRecOuter();
  if (!labGrows(rec)){
    labUpdateCard();
    showToast('지금 규격은 이미 여유가 충분합니다');
    return;
  }
  /* 등급(차음 성능)은 그대로 두고 규격만 키웁니다 — 등급과 규격은 독립(2026-12-03 확정) */
  const fitRec = fitDims(rec.w, rec.d);
  hideToast();
  state.w = fitRec.w; state.d = fitRec.d;
  syncUI();
  rebuild();
  labAfterSize(fitRec.w, fitRec.d, () => {
    labSettlePlace(state.w, state.d);
    labUpdateCard();
    showToast(`규격을 ${fmt(state.w)} × ${fmt(state.d)}으로 키웠습니다`);
  });
}

/* [두 안 중 하나로 적용] — 카드의 규격을 그대로 넣고 규격·금액·3D를 갱신합니다.
   가성비 안은 지금보다 한 축이 작을 수 있으므로(2,500→2,400) 줄이는 방향도 받습니다. */
function labApplyPlan(pair){
  if (!pair) return;
  const bits = String(pair).split(',');
  const w = Math.round(+bits[0] || 0), d = Math.round(+bits[1] || 0);
  if (!w || !d) return;
  const fit = fitDims(w, d);
  if (fit.w === state.w && fit.d === state.d){ labUpdateCard(); return; }
  hideToast();
  state.w = fit.w; state.d = fit.d;
  syncUI();
  rebuild();
  labAfterSize(fit.w, fit.d, () => {
    labSettlePlace(state.w, state.d);
    labUpdateCard();
    showToast(`외경 ${fmt(state.w)} × ${fmt(state.d)}으로 적용했습니다`);
  });
}

/* [짧은 변 2,400mm로 맞추기] — 분할 안내 줄의 버튼. 짧은 축만 내립니다. */
function labFitShortSide(){
  const value = labValueOuter({ w: state.w, d: state.d });
  labApplyPlan(`${value.w},${value.d}`);
}

/* [사이즈 − / + 스텝] — 슬라이더 옆 버튼. 10cm 한 칸, 길게 누르면 연속 증감·가속.
   슬라이더와 같은 길(state.w·d → syncUI → scheduleRebuild)로 들어갑니다. */
function stepDim(axis, dir){
  if (axis !== 'w' && axis !== 'd') return;
  const cur = axis === 'w' ? state.w : state.d;
  const lo = dimLo(axis);
  const next = Math.min(MAX_DIM, Math.max(lo, cur + dir * PSP.STEP));
  if (next === cur) return;
  if (axis === 'w') state.w = next; else state.d = next;
  guardRailU(true);
  syncUI();
  /* +/− 버튼은 pointerdown preventDefault 로 입력칸·슬라이더 포커스가 남아 있어
     syncUI 가 그 칸 갱신을 건너뛴다 — 방금 바꾼 값으로 입력칸·슬라이더를 함께 맞춘다 (2026-12-20) */
  const sl = $(axis === 'w' ? '#slW' : '#slD');
  const inp = $(axis === 'w' ? '#inW' : '#inD');
  if (sl) sl.value = state[axis];
  if (inp) inp.value = state[axis];
  scheduleRebuild();
  gaSizeChanged('step');
}
let stepHoldTimer = 0;
function stopStepHold(){
  if (stepHoldTimer){ clearTimeout(stepHoldTimer); stepHoldTimer = 0; }
}
function startStepHold(axis, dir){
  stopStepHold();
  stepDim(axis, dir);
  const t0 = Date.now();
  const tick = () => {
    const elapsed = Date.now() - t0;
    stepDim(axis, dir);
    /* 0.7초까지 천천히, 그 뒤 두 단계로 가속 */
    stepHoldTimer = setTimeout(tick, elapsed > 1500 ? 45 : elapsed > 700 ? 85 : 140);
  };
  stepHoldTimer = setTimeout(tick, 430);
}

function initLabUI(){
  const panelEl = $('#panelBody');
  const onClick = e => {
    const inst = e.target.closest('[data-lab-inst]');
    if (inst){ labSetInst(inst.dataset.labInst); return; }
    const mo = e.target.closest('[data-lab-motion]');
    if (mo){ labSetMotion(mo.dataset.labMotion); return; }
    const rec = e.target.closest('[data-lab-rec]');
    if (rec){ labApplyRecommend(rec.dataset.labRec); return; }
    const ed = e.target.closest('[data-lab-edit]');
    if (ed){ labSetEdit(!lab.edit); return; }
    const mv = e.target.closest('[data-lab-move]');
    if (mv){ labNudge(mv.dataset.labMove); return; }
    const rt = e.target.closest('[data-lab-rot]');
    if (rt){ labRotate(+rt.dataset.labRot); return; }
    const rs = e.target.closest('[data-lab-reset]');
    if (rs){ labResetPlace(); return; }
  };
  /* 패널 클릭은 initUnifiedUI 가 한 곳에서 처리합니다(중복 처리 방지) */
  void onClick;

  /* 스테이지 위 배치 바 + 배치 토글 */
  const foot = $('#stage');
  if (foot) foot.addEventListener('click', e => {
    const ed = e.target.closest('[data-lab-edit]');
    if (ed){ labSetEdit(!lab.edit); return; }
    const mv = e.target.closest('[data-lab-move]');
    if (mv){ labNudge(mv.dataset.labMove); return; }
    const rt = e.target.closest('[data-lab-rot]');
    if (rt){ labRotate(+rt.dataset.labRot); return; }
    const rs = e.target.closest('[data-lab-reset]');
    if (rs){ labResetPlace(); return; }
    const dn = e.target.closest('[data-lab-done]');
    if (dn){ labSetEdit(false); return; }
  });

  const sl = $('#labH');
  if (sl) sl.addEventListener('input', () => labSetHeight(+sl.value));
  /* 장비 규격 직접 입력 — 실물 가로·깊이(mm)를 넣으면 3D 크기·여유·설치 판정이 바로 바뀝니다 */
  const sw = $('#labSizeW'), sd = $('#labSizeD');
  if (sw) sw.addEventListener('input', () => { const cur = labSizeOf(lab.inst); if (cur) labSetSize(sw.value, cur.d); });
  if (sd) sd.addEventListener('input', () => { const cur = labSizeOf(lab.inst); if (cur) labSetSize(cur.w, sd.value); });
  [sw, sd].forEach(inp => {
    if (inp) inp.addEventListener('blur', () => labSyncSizeUI());
  });
  const rot = $('#labRot');
  if (rot) rot.addEventListener('input', () => labSetRot(+rot.value));
  addEventListener('keydown', e => {
    if (!lab.edit || !lab.pos) return;
    if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    const step = e.shiftKey ? 200 : 50;
    const map = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'front', ArrowDown: 'back' };
    if (map[e.key]){ e.preventDefault(); labNudge(map[e.key], step); }
    else if (e.key.toLowerCase() === 'r'){ e.preventDefault(); labRotate(90); }
    else if (e.key === 'Escape'){ labSetEdit(false); }
  });
  labSyncMotionButtons();
  labGuidelineVisibility();
}


/* ============================================================================
   [UNIFIED] 접이식 섹션 · 악기 온오프 · 키 칩 · 배경 · 캐릭터 · 배치 바
   ============================================================================ */
function xsecSet(sec, open, immediate){
  if (!sec) return;
  const body = sec.querySelector('.xsec-b');
  const head = sec.querySelector('.xsec-h');
  if (!body || !head) return;
  const want = !!open;
  /* 4기둥 — 접힌 '세부 커스텀 더 보기' 안의 xsec 이면, 열 때 그 기둥으로 옮겨 주고 details 도 엽니다 */
  if (want){
    const det = sec.closest ? sec.closest('details.sub-custom') : null;
    if (det && !det.open) det.open = true;
    const stp = sec.closest ? sec.closest('.step') : null;
    if (stp && +stp.dataset.step !== activePillar) setPillar(+stp.dataset.step, { keepScroll: true });
  }
  clearTimeout(sec._xsecT);
  sec.classList.toggle('open', want);
  head.setAttribute('aria-expanded', want ? 'true' : 'false');
  /* hidden 이 걸린 몸통은 먼저 높이 0 으로 두고 열어야 전이가 걸립니다 */
  if (want && body.hidden){ body.style.height = '0px'; body.hidden = false; }
  foldTo(body, want, { immediate: !!immediate });
  if (!want){
    sec._xsecT = setTimeout(() => {
      sec._xsecT = null;
      if (!sec.classList.contains('open')) body.hidden = true;
    }, FOLD_MS + 80);
  }
}
function xsecToggle(sec){
  const open = sec.classList.contains('open');
  xsecSet(sec, !open);
  if (!open && sec.dataset.xsec === 'space'){
    /* 처음 열 때 그때 3D를 만들고, 가장 먼저 보이는 보컬로 시작합니다 */
    labWake();
    if (!lab.on){
      labEnter('vocal');
      showToast('보컬 배치로 시작합니다 · 다른 악기를 눌러 바꿔 보세요');
    }
  }
}
/* 내 공간 체험을 처음 열면 배경·바닥 표시를 준비 (악기는 고를 때 생성) */
function labWake(){
  if (!lab.on) labUpdateCard();
}

function labSetOn(on){
  lab.on = !!on;
  if (!lab.on){
    lab.edit = false;
    labBuild();            // labClear 경로로 정리
    labUpdateCard();
    labGuidelineVisibility();
    labSyncMotionButtons();
  }
}
function labEnter(id){
  if (lab.on && lab.inst === id){       // 같은 악기를 한 번 더 → 끄기
    labSetOn(false);
    showToast('악기 배치를 껐습니다');
    return;
  }
  lab.inst = id;
  lab.on = true;
  if (lab.heldSax && lab.char){ lab.char.userData.j.body.remove(lab.heldSax); lab.heldSax = null; }
  labBuild();
  labSyncMotionButtons();
  labUpdateCard();
  const pName = labPreset().name;
  const blockedNow = !!(lab.space && lab.space.status === 'blocked');
  if (state.view !== 'cut' && state.view !== 'interior'){
    setView('cut', true);
    if (blockedNow) showToast(`${pName} 설치 불가 · 추천 외경 ${labRecText()}`, 3600, 'warn');
    else showToast(`${pName}를 3D 부스에 배치했습니다`);
  } else if (blockedNow){
    showToast(`${pName} 설치 불가 · 추천 외경 ${labRecText()}`, 3600, 'warn');
  } else {
    showToast(`${pName} 배치로 바꿨습니다`);
  }
}
function labSetCharOn(on){
  lab.charOn = !!on;
  const btn = $('#labCharToggle');
  if (btn){
    btn.setAttribute('aria-checked', lab.charOn ? 'true' : 'false');
    const tx = btn.querySelector('span');
    if (tx) tx.textContent = lab.charOn ? '켜짐' : '꺼짐';
  }
  if (lab.on) labBuild();
  showToast(lab.charOn ? '캐릭터를 표시합니다' : '캐릭터를 숨겼습니다');
}

function initUnifiedUI(){
  const body = $('#panelBody');
  if (!body) return;
  const onClick = e => {
    /* 접이식 섹션 머리 */
    const head = e.target.closest('.xsec-h');
    if (head){ xsecToggle(head.closest('.xsec')); return; }

    /* 내 공간 체험 — 악기 · 키 · 배경 · 캐릭터 */
    const inst = e.target.closest('[data-lab-inst]');
    if (inst){
      const prevInst = lab.inst;
      labPicked = true;   /* 고객이 악기 칩을 직접 눌렀다 — 공유 요약에 악기 이름 표시 (#4282③) */
      labEnter(inst.dataset.labInst);
      /* 용도 카드와 같은 교체 연출 — 새 악기가 옆에서 들어와 자리를 잡습니다 */
      if (lab.on && lab.group){
        swapKick(lab.group, swapDirOf(LAB_INST.map(p => p.id), prevInst, lab.inst), 0.07, 0.26);
      }
      labScrollIfTight();
      gaView('instrument', inst.dataset.labInst);
      return;
    }
    const rec = e.target.closest('[data-lab-rec]');
    if (rec){ labApplyRecommend(rec.dataset.labRec); return; }
    /* 문짝 피해서 다시 배치 — 규격 그대로 자리만 옮김 (#3809-2) */
    if (e.target.closest('[data-lab-doorfit]')){ labSettleDoorFit(); return; }
    /* 천장 원장 가드 — 두 안 중 하나로 바로 적용 */
    const plan = e.target.closest('[data-lab-plan]');
    if (plan){ labApplyPlan(plan.dataset.labPlan); return; }
    /* 분할 안내 줄 — 짧은 변 2,400mm로 맞추기 */
    if (e.target.closest('[data-split-fit]')){ labFitShortSide(); return; }
    /* 사이즈 − / + — 포인터로 누르면 여기서 잡고, 키보드(Enter·Space)는 click(detail 0)으로 */
    const stp = e.target.closest('[data-dim-step]');
    if (stp){
      if (!e.detail) stepDim(stp.dataset.dimStep, +stp.dataset.stepDir);
      return;
    }
    const hh = e.target.closest('[data-lab-h]');
    if (hh){ labSetHeight(+hh.dataset.labH); labSyncMotionButtons(); return; }
    const bg = e.target.closest('[data-lab-bg]');
    if (bg){
      const kind = bg.dataset.labBg;
      bgApply(kind);
      gaView('background', kind);
      return;
    }
    if (e.target.closest('#labCharToggle')){ const on = !lab.charOn; labSetCharOn(on); gaView('character', on ? 'on' : 'off'); return; }
    if (e.target.closest('[data-lab-size-reset]')){ labResetSize(); gaView('instrument_size', 'reset'); return; }
    if (e.target.closest('#roomToggle')){ roomToggle(); return; }
    const rPre = e.target.closest('[data-room-preset]');
    if (rPre){
      const p = ROOM_PRESETS.find(x => x.id === rPre.dataset.roomPreset);
      if (p) roomSetSize(p.w, p.d);
      return;
    }

    /* 악기 ↔ 등급 자동 추천 — 더블로 바로 맞추기 / 공간만 넓히기 */
    const grd = e.target.closest('[data-lab-grade]');
    if (grd){ labApplyDoubleGrade(); gaEvent('booth_tier_select', { tier: state.model, w: state.w, d: state.d, trigger: 'lab_grade' }); return; }
    const wid = e.target.closest('[data-lab-widen]');
    if (wid){ labWidenForDrum(); gaEvent('booth_size_change', { source: 'lab_widen', w: state.w, d: state.d, tier: state.model }); return; }

    /* 룸 어쿠스틱 */
    if (e.target.closest('#acView3d')){
      setView('cut', true);
      setTimeout(() => applyQuickView('acoustic', true), 30);
      showToast('3D 부스 안 장착 상태입니다');
      return;
    }
    const acUse = e.target.closest('[data-ac-use]');
    if (acUse){
      /* STEP 1(용도)만 눌러도 그 용도의 추천 패키지가 바로 3D에 장착됩니다
         (2026-12-04 — STEP 2를 눌러야 바뀌어 헷갈리던 문제) */
      const prevUse = state.acoustic.use;
      state.acoustic.use = acUse.dataset.acUse;
      state.acoustic.pkg = ACOUSTIC_REC[state.acoustic.use] || 'value';
      acApply();
      acShowApplied();
      if (acActive() && (state.view === 'exterior' || state.view === 'door' || state.view === 'photo' || state.view === 'photo-out')){
        applyQuickView('acoustic', true);
      }
      /* 용도 교체 연출 — 새 구성이 좌우에서 미끄러져 들어오고 카메라가 궤도로 한 번 돕니다 */
      swapKick(parts.acoustic, swapDirOf(ACOUSTIC_USES.map(u => u.v), prevUse, state.acoustic.use), 0.085, 0.22);
      return;
    }
    const acPkg = e.target.closest('[data-ac-pkg]');
    if (acPkg){
      state.acoustic.pkg = acPkg.dataset.acPkg;
      acShowApplied(false);
      acApply();
      if (acActive() && (state.view === 'exterior' || state.view === 'door' || state.view === 'photo' || state.view === 'photo-out')){
        applyQuickView('acoustic', true);
        showToast('부스 안 장착 상태로 전환했습니다');
      }
      swapKick(parts.acoustic, 1, 0.055, 0.20);
      return;
    }
    const acBass = e.target.closest('[data-ac-bass]');
    if (acBass){ state.acoustic.pkg = 'custom'; state.acoustic.bass = +acBass.dataset.acBass; acShowApplied(false); acApply(); swapKick(parts.acoustic, 1, 0.035, 0.16); return; }
    const acDiff = e.target.closest('[data-ac-diff]');
    if (acDiff){ state.acoustic.pkg = 'custom'; state.acoustic.diff = +acDiff.dataset.acDiff; acShowApplied(false); acApply(); swapKick(parts.acoustic, 1, 0.035, 0.16); return; }
    const acCloud = e.target.closest('[data-ac-cloud]');
    if (acCloud){ state.acoustic.pkg = 'custom'; state.acoustic.cloud = +acCloud.dataset.acCloud; acShowApplied(false); acApply(); swapKick(parts.acoustic, 1, 0.035, 0.16); return; }
    const jump = e.target.closest('[data-jump-space]');
    if (jump){
      const sec = document.querySelector('.xsec-space');
      const body = sec && sec.querySelector('.xsec-b');
      const targetEl = $(jump.dataset.jumpSpace === 'room' ? '#labRoom' : '#labFit');
      if (targetEl){
        const go = () => targetEl.scrollIntoView({ behavior:'smooth', block:'center' });
        if (body && body.hidden){
          xsecToggle(sec);             /* 03 내 공간 체험 자동 펼침 */
          /* 펼침 높이 전이(.3s)가 끝난 뒤 목표 카드로 — 전이 전 좌표로 스크롤하면 카드가 화면 밖에 남습니다 */
          let done = false;
          const fin = () => { if (done) return; done = true; body.removeEventListener('transitionend', onEnd); go(); };
          const onEnd = ev => { if (ev.target === body) fin(); };
          body.addEventListener('transitionend', onEnd);
          setTimeout(fin, FOLD_MS + 120);
        } else {
          requestAnimationFrame(go);
        }
      }
      return;
    }
  };
  body.addEventListener('click', onClick);
  body.addEventListener('input', e => {
    if (e.target && (e.target.id === 'roomW' || e.target.id === 'roomD')){
      const iw = $('#roomW'), id = $('#roomD');
      const w = parseInt(iw && iw.value, 10), d = parseInt(id && id.value, 10);
      if (w >= 1500 && w <= 8000 && d >= 1500 && d <= 8000) roomSetSize(w, d);
    }
  });
  body.addEventListener('change', e => {
    if (e.target && (e.target.id === 'roomW' || e.target.id === 'roomD')){
      const iw = $('#roomW'), id = $('#roomD');
      const w = parseInt(iw && iw.value, 10) || roomCheck.w;
      const d = parseInt(id && id.value, 10) || roomCheck.d;
      roomSetSize(w, d);
    }
  });
  body.addEventListener('keydown', e => {
    const head = e.target.closest('.xsec-h');
    if (head && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); xsecToggle(head.closest('.xsec')); }
  });
  /* 사이즈 − / + 를 길게 누르면 10cm씩 연속으로 움직입니다 (모바일 드래그 대체) */
  body.addEventListener('pointerdown', e => {
    const stp = e.target.closest('[data-dim-step]');
    if (!stp || stp.disabled) return;
    e.preventDefault();
    startStepHold(stp.dataset.dimStep, +stp.dataset.stepDir);
  });
  ['pointerup', 'pointercancel', 'pointerleave'].forEach(ev =>
    body.addEventListener(ev, stopStepHold));
  window.addEventListener('blur', stopStepHold);

  /* 처음 상태 — 두 섹션은 접힌 채로 */
  document.querySelectorAll('.xsec').forEach(sec => xsecSet(sec, false));
  labSyncMotionButtons();
  labUpdateCard();
  bgApply(lab.bg);
}

/* ---- 시작 ---- */
/* 로딩 화면 문구 — 실제로 하고 있는 단계만 적습니다 (2026-12-07 3회차 모바일 초기 로딩).
   무거운 단계 앞에서 한 프레임을 양보해, 기다리는 동안 화면이 멈춘 것처럼 보이지 않게 합니다. */
function stageMsg(txt){
  const el = document.getElementById('stageLoadTxt');
  if (el) el.textContent = txt;
}
function nextPaint(){
  return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(res)));
}

async function start(){
  try {
    if (!window.WebGLRenderingContext) throw new Error('no webgl');
    stageMsg('3D 엔진을 준비하고 있습니다');
    await nextPaint();          /* 문구를 먼저 띄우고 씬을 만듭니다 */
    initScene();
  } catch (err){
    console.warn('[3D] 미리보기를 열지 못했습니다:', err && (err.message || err));
    $('#stageLoad').style.display = 'none';
    /* 3D가 안 열리면 로딩 포스터도 같이 내립니다 — 폴백 사진과 겹쳐 보이지 않게 (2026-12-08 4회차) */
    const po = $('#stagePoster');
    if (po && po.parentNode) po.parentNode.removeChild(po);
    /* 폴백 사진은 3D 가 열리지 않을 때만 받는다 — HTML 에는 data-src 로 두고 여기서 붙임 */
    const fb = $('#stageFallback');
    if (fb){
      fb.classList.add('on');
      const im = fb.querySelector('img[data-src]');
      if (im && !im.getAttribute('src')) im.setAttribute('src', im.dataset.src);
    }
    /* 3D 가 없어도 옵션·견적은 그대로 쓸 수 있게 패널은 세웁니다 (2026-12-14 안정화).
       예전에는 여기서 끝나 옵션 패널이 스켈레톤 빈 채로 남아, 3D를 못 여는 기기에서는
       규격·옵션·금액을 아예 볼 수 없었습니다. */
    try {
      applyQueryParams();
      applyHeightParam();
      buildPanel();
      syncUI();
      armSimUrl();              /* 첫 화면(복원 포함) 조합을 기준으로 — 이후 조합 변경부터 주소 동기화 */
      initActions();
      initControls();
      setTimeout(syncCtaLinks, 0);
      setTimeout(syncCtaLinks, 450);
      window.addEventListener('load', syncCtaLinks);
      shareUrlSync();
      const ms = $('#modeSwitch');
      if (ms){ ms.hidden = true; ms.setAttribute('aria-hidden', 'true'); ms.style.display = 'none'; }
    } catch (e){
      console.warn('[3D] 3D 없이 화면을 세우지 못했습니다:', e && (e.message || e));
    }
    return;
  }
  applyQueryParams();
  applyHeightParam();
  autoFocus = !/[?&]nofocus/.test(location.search);
  reflEnabled = !/[?&]refl=0/.test(location.search);
  buildPanel();
  syncUI();
  /* 폰에서는 '상담 신청서' 링크가 옵션 패널로 옮겨 다니며 잠깐 문서에서 빠집니다.
     그때 syncUI 가 지나가면 사양이 빈 주소(quote.html)로 남으므로, 배치가 끝난 뒤
     한 번 더 맞춰 둡니다. */
  setTimeout(syncCtaLinks, 0);
  setTimeout(syncCtaLinks, 450);
  window.addEventListener('load', syncCtaLinks);
  initActions();
  initControls();
  initLabUI();
  initUnifiedUI();
  onResize();
  stageMsg('부스를 세우고 있습니다');
  await nextPaint();
  rebuild();
  /* 3D 단독 모드 — 캐시된 옛 HTML로 들어와도 실사/3D 토글이 보이지 않게 JS에서도 숨긴다 */
  if (!PHOTO_MODE_ENABLED){
    const ms = $('#modeSwitch');
    if (ms){ ms.hidden = true; ms.setAttribute('aria-hidden', 'true'); ms.style.display = 'none'; }
  }
  bgApply(lab.bg);
  /* 첫 화면 — 부스와 안의 연주 모습이 한눈에. 3D 영역이 납작한 폰은 내부, 아이패드·PC 는 컷어웨이 */
  const smallStage = stageEl.clientHeight < 460 && stageEl.clientWidth < 520;
  setView(smallStage ? 'interior' : 'cut', true);
  applyViewParam();                 /* view= 로 들어오면 그 뷰로 */
  /* 꾸민 상태 공유 링크(?s=…) — state 쪽은 applyQueryParams 에서 이미 넣었고,
     악기·사람·배경·시점은 3D 씬이 선 지금에야 되살릴 수 있습니다. */
  if (shareIn){
    try { applyShareLab(shareIn); }
    catch (e){ console.warn('[공유 링크] 악기 배치를 되살리지 못했습니다:', e && (e.message || e)); }
  }
  if (heightPreviewOn() && lab.group) lab.group.visible = false;
  /* 룸 어쿠스틱이 실린 링크로 들어오면 장착 상태를 바로 보여 줍니다 (꾸민 상태 링크는 그 시점을 따릅니다) */
  if (!shareIn && acActive() && !new URLSearchParams(location.search).get('view')) applyQuickView('acoustic', true);
  /* 쇼룸에서 넘어온 고객 — 무엇을 이어받았는지, 커스텀이면 어디서 규격을 맞추는지 알려 줍니다.
     (showroom '04 나만의 커스텀' → model=custom, 01~03 → model·w·d + from=showroom) */
  if (customEntry){
    const pb = $('#panelBody');
    const sl = pb ? pb.querySelector('.sliders') : null;
    if (pb && sl){
      /* 패널이 한 번 그려진 뒤 위치를 잡습니다 (스켈레톤 → 실제 옵션 교체 직후).
         offsetTop 은 offsetParent 기준이라 스크롤 컨테이너와 어긋날 수 있어,
         두 요소의 화면 좌표 차이로 계산합니다. */
      requestAnimationFrame(() => {
        const pr = pb.getBoundingClientRect(), sr = sl.getBoundingClientRect();
        pb.scrollTop += (sr.top - pr.top) - 26;
      });
    }
    showToast('나만의 커스텀 — 아래 가로·세로를 직접 맞추면 금액이 바로 바뀝니다', 3200);
  } else if (new URLSearchParams(location.search).get('from') === 'showroom'){
    showToast(`쇼룸에서 고른 ${modelName()} ${dimText()} 로 열었습니다`, 3200);
  }
  stageMsg('마감과 조명을 마무리하고 있습니다');
  await nextPaint();          /* 첫 프레임(셰이더 준비) 전에 마지막 문구를 띄웁니다 */
  tick();
  /* 첫 화면이 뜬 뒤 유휴 시간에 다른 배경을 미리 만들어 셰이더까지 예열합니다 —
     고객이 '내 방'을 눌렀을 때 그 자리에서 만들지 않게(2026-12-12). */
  const warm = () => { if (userBusy()){ setTimeout(warm, 800); return; } try { bgPrewarm(); } catch (_) {} };
  const warmStart = () => {
    if (window.requestIdleCallback) requestIdleCallback(warm, { timeout: 2500 });
    else setTimeout(warm, 1200);
  };
  /* 임베드(케어센터 3D) — 다른 배경 예열(씬 생성 + 셰이더 컴파일)이 첫 화면 표시를 가로채지 않게
     4.5초 뒤로 미룹니다 (2026-12-30). */
  if (isEmbedView()) setTimeout(warmStart, 4500); else warmStart();
  /* 첫 화면 안전망 — 아이패드 사파이 첫 레이아웃 지연으로 캔버스가 빈 채 남는 경우 대비 */
  const refit = () => { try { onResize(); invalidate(3); } catch (_) {} };
  addEventListener('load', refit);
  addEventListener('pageshow', refit);
  addEventListener('orientationchange', () => { setTimeout(refit, 260); });
  if (window.visualViewport) addEventListener('resize', refit);
  [700, 1800, 3500].forEach(ms => setTimeout(refit, ms));
  /* 첫 화면이 다 선 뒤 주소창을 지금 사양으로 맞춰 둡니다 — 주소창을 그대로 복사해도 같은 화면이 열립니다 */
  armSimUrl();                /* 첫 화면(복원·시점 포함) 조합을 기준으로 — 이후 조합 변경부터 주소 동기화 */
  shareUrlSync();
  window.__labSetInst = labSetInst;
  window.__labSetMotion = labSetMotion;
  window.__labSetHeight = labSetHeight;
  window.__labGet = () => {
    const sp = labSpace();
    return { inst: lab.inst, h: lab.h, motion: lab.motion,
      status: sp.status, need: sp.fit.need, rec: labRecommend(),
      pos: lab.pos ? { x: +lab.pos.x.toFixed(3), z: +lab.pos.z.toFixed(3), rot: +labRotDeg() } : null,
      gap: sp.gap ? { front: +sp.gap.front.toFixed(3), back: +sp.gap.back.toFixed(3), left: +sp.gap.left.toFixed(3), right: +sp.gap.right.toFixed(3) } : null,
      freePct: sp.freePct, freeArea: +sp.freeArea.toFixed(2),
      doorHit: sp.doorHit, personHit: sp.personHit,
      edit: lab.edit,
      bg: lab.bg,
      charPos: lab.char ? lab.char.position.toArray() : null,
      charWorld: labPersonWorld(),
      charRotY: lab.char ? lab.char.rotation.y : null };
  };
  /* 검수용 — 장비 실면적 AABB 와 실제 내경 (벽 관통 0건 확인) */
  window.__labSolid = () => {
    const sl = labLocalSolid();
    const pos = lab.pos || { x: 0, z: 0, rot: 0 };
    const c = labPt(pos.x, pos.z, sl.x, sl.z, pos.rot);
    const a = labAabbFor({ w: sl.w, d: sl.d }, pos.rot);
    return { x1: c.x - a.hw, x2: c.x + a.hw, z1: c.z - a.hd, z2: c.z + a.hd, visible: !!(lab.group && lab.group.visible) };
  };
  window.__labInner = () => innerDims();
  window.__labSetEdit = labSetEdit;
  window.__labRotate = labRotate;
  window.__labReset = labResetPlace;
  window.__labNudge = labNudge;
  /* 꾸민 상태 공유 — 검수·디버그용 (주소 만들기 · 코드 ↔ 값) */
  window.__share = { url: shareUrl, encode: encodeShare, decode: decodeShare, snapshot: shareSnapshot,
                     applySpec: applyShareSpec, applyLab: applyShareLab, sync: shareUrlSync,
                     summary: shareSummaryLine, syncSummary: syncShareSummary,
                     get incoming(){ return shareIn; } };
  window.__beo = { THREE, scene, camera, renderer, lab, lift: LAB_ARM_LIFT, state, rebuild, setView, cam, camTarget, invalidate,
    get lightMix(){ return lightMix; }, get viewTween(){ return viewTween; }, get viewWarmDone(){ return viewWarmDone; },
                   applyQuickView, quickViewSettings,
    simSpec, simQueryStr, blueprintHref, specSummary, leadMemoText, readSlots, consultItems,
    setDoorWidth: setDoorWidthMm, get doorWidthM(){ return doorWidthM(); }, get doorWidthMm(){ return Math.round(doorWidthM() * 1000); },
    get booth(){ return booth; }, get parts(){ return parts; },
    get reflRT(){ return reflRT; }, sizeReflRT, get camAnim(){ return camAnim; }, get camDur(){ return camDur; },
    get dimGuide(){ return dimGuide; }, get room(){ return roomCheck; }, ceilSplitPlan, ceilArtboardPlan, projectWindowRect, centralLedOffset,
    splitAlert: () => { const el = $('#splitAlert'); return el ? { hidden: el.hidden, isSplit: el.classList.contains('is-split'),
      hasFit: el.classList.contains('has-fit'), text: (el.textContent || '').replace(/\s+/g, ' ').trim(),
      badge: (() => { const b = el.querySelector('.sa-fitbag'); return b ? { kind: b.dataset.fitKind, status: b.dataset.fitStatus,
        text: (b.textContent || '').replace(/\s+/g, ' ').trim(), cls: (b.querySelector('.lab-badge') || {}).className || '',
        box: (() => { const r = b.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right) }; })() } : null; })(),
      btn: (() => { const b = el.querySelector('.sa-fit'); return b ? { text: (b.textContent || '').replace(/\s+/g, ' ').trim(),
        box: (() => { const r = b.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right) }; })() } : null; })(),
      info: lastSplitAlertInfo ? { bad: lastSplitAlertInfo.bad, ok: lastSplitAlertInfo.ok, moved: lastSplitAlertInfo.moved,
        cut: lastSplitAlertInfo.cut, cutSt: lastSplitAlertInfo.cutSt, save: lastSplitAlertInfo.save,
        on: lastSplitAlertInfo.on, name: lastSplitAlertInfo.name } : null } : null; } };
  /* 18회차 (2026-12-30) — 견적 카드 이미지 검수용 훅 */
  window.__beoCard = { data: quoteCardData, build: buildQuoteCard, open: openQuoteCard, close: closeQuoteCard,
    save: saveQuoteCard, share: shareQuoteCard, meta: () => cardMeta,
    qr: qrEncode, qrUrl: quoteCardQr,
    state: () => { const m = $('#cardModal'), p = $('#cardPreview'), s = $('#cardShareBtn'), b = $('#cardSaveBtn'), n = $('#cardNote'), btn = $('#ctaCard');
      const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) }; };
      return { open: !!(m && m.classList.contains('on')), previewW: (p && p.naturalWidth) || 0, previewH: (p && p.naturalHeight) || 0,
        previewSrc: (p && p.src) || '', shareHidden: !!(s && s.hidden), shareCls: (s && s.className) || '', saveCls: (b && b.className) || '',
        shareBox: box(s), saveBox: box(b), closeBox: box($('#cardClose')), ctaBox: box(btn), ctaText: btn ? (btn.innerText || '').trim() : '',
        modalCard: box(m && m.querySelector('.modal-card')), note: (n && n.textContent) || '', busy: cardBusy, objUrl: !!cardObjUrl,
        bodyOverflow: document.body.style.overflow }; } };
}

start().catch(err => console.warn('[3D] 시작 중 오류:', err && (err.message || err)));
