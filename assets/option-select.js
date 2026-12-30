/* 베오방음 고객 옵션 선택 — 공용 카탈로그 · 금액 계산 · 링크 규격 (2026-12-27)
   ---------------------------------------------------------------------------
   · 고객 페이지(options.html)와 관리자 페이지(option-admin.html)가 이 파일 하나만 본다.
   · 단가는 저장소에 실제로 있는 값만 쓴다.
       - 창·프로젝트창·레일등 ㄷ자·바닥 방진 : quote.html · configurator-beta.js OPT_PRICE · admin.html PS_OPTS
       - 라인타공 추가 1면·아트보드 추가금·2단 투톤·세로결 : 2026-12-27 팀 확인 기준 '단가 협의 중'
         → pending: true (고객 화면에서는 금액을 더하지 않고 "금액 협의 중"으로 안내, ref 값은 관리자 참고용)
   · 금액은 부가세 포함(고객 안내 기준)이다.
   · 링크에는 고객명·계약번호·규격·계약 금액만 담는다 — 연락처·주소는 넣지 않는다.
   · 공개 문구 금지어(두께 수치 · 자재명 · 비용 관련 표현 등)를 쓰지 않는다.
*/
(function (root) {
  'use strict';
  var VERSION = 1;

  /* ---------------- 색·마감 (3D 베타와 같은 순서·값) ----------------
     2026-12-28 대표 확정 — 실물 샘플판(비앤비 아트보드 비방염·방염 12색 중 뉴트럴 6색) 기준.
     · 배열 순서 = 공유 링크(?s=) 인덱스 정본(configurator-beta ARTBOARD 와 동일).
       새 색 진베이지(beige_d)는 기존 링크를 깨지 않도록 **맨 뒤에 추가**.
     · 화면 표시 순서는 ARTBOARD_UI(연베이지·진베이지·연그레이·진그레이·화이트·블랙).
     · 옛 저장값 호환: AB_LEGACY(구 charcoal → gray_d). */
  var ARTBOARD = [
    { v: 'beige',   label: '연베이지', hex: '#DCC8A4', sub: '기본' },
    { v: 'white',   label: '화이트',   hex: '#F2EEE5' },
    { v: 'gray_l',  label: '연그레이', hex: '#C3C0B8' },
    { v: 'gray_d',  label: '진그레이', hex: '#6E6D6B' },
    { v: 'black',   label: '블랙',     hex: '#26292C' },
    { v: 'beige_d', label: '진베이지', hex: '#B8926E' }
  ];
  var AB_LEGACY = { charcoal: 'gray_d' };
  var ARTBOARD_UI = ['beige', 'beige_d', 'gray_l', 'gray_d', 'white', 'black'].map(function (v) { return by(ARTBOARD, 'v', v); }).filter(Boolean);
  /* 라인타공 RG-LT3203 8종 — 실물 샘플판 IMG_0804 색감(001~008) 기준
     stock = 한경희마루 보유 재고(바로 출고) — 2026-12-29 09:01 IMG_0822 실측.
     · 재고 3색 : 001 내추럴 오크 · 003 화이트 · 008 다크 월넛 (stock: true)
     · 주문재 5색 : 002 미디엄 월넛 · 004 화이트워시 · 005 메이플 · 006 티크 · 007 애쉬 오크 (발주 후 제작·입고) */
  var SLAT = [
    { v: 'oak',      label: '내추럴 오크', code: '001', hex: '#CBB594', grain: '#8C6E44', stock: true },
    { v: 'walnut',   label: '미디엄 월넛', code: '002', hex: '#A08063', grain: '#5C3F27', stock: false },
    { v: 'white',    label: '화이트',      code: '003', hex: '#F0EFEA', grain: '#C6C3B8', stock: true },
    { v: 'whitewash', label: '화이트워시',  code: '004', hex: '#DDD8CC', grain: '#A7A193', stock: false },
    { v: 'maple',    label: '메이플',      code: '005', hex: '#E0CBA6', grain: '#A98B5D', stock: false },
    { v: 'teak',     label: '티크',        code: '006', hex: '#BD8B65', grain: '#7B4E30', stock: false },
    { v: 'ash',      label: '애쉬 오크',   code: '007', hex: '#B1A28C', grain: '#786A57', stock: false },
    { v: 'dark',     label: '다크 월넛',   code: '008', hex: '#514032', grain: '#281C14', stock: true }
  ];
  /* 재고 여부 — 키(v) · 코드(001) · 이름(내추럴 오크) 어느 쪽으로도 찾는다. 모르는 값은 null */
  function slatStock(x) {
    for (var i = 0; i < SLAT.length; i++) if (SLAT[i].v === x || SLAT[i].code === x || SLAT[i].label === x) return !!SLAT[i].stock;
    return null;
  }
  function slatStockLabel(x) { var s = slatStock(x); return s === null ? '' : (s ? '재고' : '주문재'); }
  /* 세로결 라인타공 시공 5종 (001·002·004·007·008) — 3D 베타 TONE_SLAT 와 같음 */
  var TONE_SLAT = ['oak', 'walnut', 'whitewash', 'ash', 'dark'];
  var FLOOR = [
    { v: 'oak',  label: '멜로우 오크', hex: '#C6A47E' },
    { v: 'pine', label: '화이트 파인', hex: '#E4DDD0' }
  ];
  var WALL3 = [
    { v: 'left',  label: '좌측' },
    { v: 'back',  label: '후면' },
    { v: 'right', label: '우측' }
  ];
  /* 🚪 문 위치 · 경첩 (2026-12-27) — admin.html doorBpOf 정본과 같은 값.
       ds = 문이 있는 면(정면·좌측·우측·후면) · da = 면 위 정렬(좌측 구석·가운데·우측 구석) · hg = 경첩(좌·우)
       · ds 가 있고 df=1 이면 계약에 확정된 잠금 사양(고객 화면에서 바꾸지 않는다).
       · ds 가 없으면(df=0) 미정 — 고객이 care-beta 안에서 3D로 보며 sel.da · sel.hg 를 고른다.
       · 3D 미리보기(configurator-beta)는 정면(가로 벽) 문만 그리므로, 정면이 아닌 벽의 문은 도면(A-101)으로 확인한다. */
  var DOOR_SIDES = ['front', 'left', 'right', 'back'];
  var DOOR_ALIGNS = ['left', 'center', 'right'];
  var DOOR_HINGES = ['left', 'right'];
  var DOOR_SIDE_LABEL = { front: '정면', left: '좌측', right: '우측', back: '후면' };
  var DOOR_ALIGN_LABEL = { left: '좌측 구석', center: '가운데', right: '우측 구석' };
  var DOOR_HINGE_LABEL = { left: '좌경첩', right: '우경첩' };
  var GRADES = {
    single: { v: 'single', label: '슈퍼싱글',        sub: '외벽 1중 · 방음도어 1짝',        sim: 'ss',  bp: 'single' },
    plus:   { v: 'plus',   label: '슈퍼싱글 플러스', sub: '문 면만 2중 · 방음도어 2짝',    sim: 'ssp', bp: 'plus' },
    double: { v: 'double', label: '더블',            sub: '4면 2중 벽체 · 방음도어 2짝',   sim: 'db',  bp: 'double' }
  };
  /* 2026-12-28 대표 확정 — 마감 구조 트림 정본 (유색 필름 없음 · 라인타공판 600×2,400×9T 기준 하단 800 / 상단 1,200 · 로스 0mm)
     · 01 스탠다드(통 아트보드) · 02 투톤(상·하 아트보드)은 기본 포함(+0원), 포인트 1면 라인타공 기본
     · 03 시그니처(하단 세로결 800 + 상단 아트보드 1,200)는 전 등급 통일 · 내경 둘레(2×(inW+inD)) 구간별
         ≤ 7,500mm +120,000원 / 초과분 2,000mm 마다 +30,000원 (7.5~9.5m +15만 · 9.5~11.5m +18만 · 11.5~13.5m +21만 · 13.5~15.5m +24만 … 4,000×4,000 대형까지 계속) */
  var FINISHES = [
    { v: 'off',  label: '01 스탠다드', title: '01 스탠다드 · 통 아트보드', sub: '통 아트보드 · 포인트 1면 라인타공 기본', priceState: 'free' },
    { v: 'art',  label: '02 투톤', title: '02 투톤 · 상·하 아트보드', sub: '상·하 아트보드 · 포인트 1면 라인타공 기본', priceState: 'free' },
    { v: 'slat', label: '03 시그니처', title: '03 시그니처 · 하단 세로결 800 + 상단 아트보드 1,200', sub: '하단 세로결 800 + 상단 아트보드 1,200', priceState: 'price' }
  ];
  var SIG_BASE_MM = 7500, SIG_BASE_PRICE = 120000, SIG_STEP_MM = 2000, SIG_STEP_PRICE = 30000;
  /* 위아래 2톤(02 투톤 · 03 시그니처) 분할 높이 — 2026-12-28 대표 확정 (실제 벽체 판재 분할 연동)
     · 표준 벽체(2,000mm): 하단 800 / 상단 1,200 (600×2,400 라인타공판 3조각 · 로스 0) — 현행 정본 유지
     · 낮은 벽체(2,000mm 미만): 벽체 PB 적층 규칙(blueprint.html stack1000 = 하단 1,000 고정 + 상단 자투리)
         고객A 님 예시구 현장 외고 1,800 → 벽체 1,600 = 하단 1,000 / 상단 600
     · 벽체 높이 = 외고(h) − 200 (바닥 골조 90 + 천장 세움띠 110), 표준 외고(2,195 이상)는 2,000 으로 캡
     · configurator-beta.js toneSplitForHeight(h) · options.html · care-beta.html 미리보기가 모두 이 값 하나를 쓴다 */
  var TONE_WALL_STD = 2000, TONE_STD_LOW = 800, TONE_STD_HIGH = 1200, TONE_LOW_FIXED = 1000, TONE_H_DROP = 200, TONE_EXT_STD = 2195;
  /* 02 투톤(상·하 아트보드) 분할 — 2026-12-30 대표 확정 "아트보드는 반반이야"
     · 상단·하단 아트보드 반반 50:50 — 표준 벽체 2,000 → 1,000 / 1,000
     · 저층/높이 변경 시에도 항상 반반: 벽체 높이(inWallH = 외고 − 200 · 표준은 2,000 캡) ÷ 2
         예) 외고 1,800 → 벽체 1,600 → 800 / 800
     · 03 시그니처(하단 세로결 800 + 상단 아트보드 1,200)는 아래 toneSplitOf 그대로 (라인타공 자재 절약 · 600×2,400 3조각·로스 0) */
  function artSplitOf(h0) {
    var h = Number(h0);
    var wall = (!isFinite(h) || h <= 0 || h >= TONE_EXT_STD) ? TONE_WALL_STD : Math.min(TONE_WALL_STD, Math.round(h - TONE_H_DROP));
    if (wall <= 0) wall = TONE_WALL_STD;
    var low = Math.floor(wall / 2);
    return { low: low, high: wall - low, wall: wall, standard: wall === TONE_WALL_STD };
  }
  function artSplit(c0) {
    var c = (c0 && typeof c0 === 'object') ? c0 : normalizeContract(c0);
    return artSplitOf(c && c.h);
  }
  /* 안내 문구용 — "하단 1,000 · 상단 1,000" (저층 외고 1,800 → "하단 800 · 상단 800") */
  function artSplitText(c0, sep) {
    var t = artSplit(c0);
    return '하단 ' + won(t.low) + (sep || ' · ') + '상단 ' + won(t.high);
  }
  function toneSplitOf(h0) {
    var h = Number(h0);
    var std = { low: TONE_STD_LOW, high: TONE_STD_HIGH, wall: TONE_WALL_STD, standard: true };
    if (!isFinite(h) || h <= 0 || h >= TONE_EXT_STD) return std;   /* 표준 외고 2,195 이상 → 벽체 2,000 */
    var wall = Math.min(TONE_WALL_STD, Math.round(h - TONE_H_DROP));
    if (wall <= 0) return std;
    var low = Math.min(TONE_LOW_FIXED, wall);
    return { low: low, high: wall - low, wall: wall, standard: false };
  }
  function toneSplit(c0) {
    var c = (c0 && typeof c0 === 'object') ? c0 : normalizeContract(c0);
    return toneSplitOf(c && c.h);
  }
  /* 안내 문구용 — "하단 1,000 · 상단 600" (표준은 "하단 800 · 상단 1,200") */
  function toneSplitText(c0, sep) {
    var t = toneSplit(c0);
    return '하단 ' + won(t.low) + (sep || ' · ') + '상단 ' + won(t.high);
  }
  /* 구간표(안내용) — 4,000×4,000(내경 둘레 15,120mm)까지 2m 마다 +3만 */
  function signatureTiers() {
    var out = [{ max: SIG_BASE_MM, from: 0, amount: SIG_BASE_PRICE, label: SIG_BASE_MM.toLocaleString('ko-KR') + 'mm 이하' }];
    for (var n = 1; n <= 6; n++) {
      var from = SIG_BASE_MM + (n - 1) * SIG_STEP_MM + 1, to = SIG_BASE_MM + n * SIG_STEP_MM;
      out.push({ max: to, from: from, amount: SIG_BASE_PRICE + n * SIG_STEP_PRICE,
        label: from.toLocaleString('ko-KR') + '~' + to.toLocaleString('ko-KR') + 'mm' });
    }
    return out;
  }
  /* 공개 견적·3D·관리자 단가가 같은 값 — quote.html / configurator-beta.js / admin.html */
  var WINDOWS = [
    { v: 'none',       label: '창 없음',           sub: '창이 없는 기본 구성',       price: 0 },
    { v: '600x800',    label: '시창 600×800',      sub: '600 모듈 1칸',              price: 240000 },
    { v: '800x800',    label: '시창 800×800',      sub: '검사시창',                  price: 280000 },
    { v: '1200x800',   label: '시창 1,200×800',    sub: '600 모듈 2칸',              price: 350000 },
    { v: 'double1200', label: '이중창 1,200×800',  sub: '통합이중창 · 이중 유리',    price: 450000 },
    { v: 'casement',   label: '여닫이창 600×600',  sub: '캐스먼트 · 직접 개폐',      price: 380000 }
  ];
  var PROJECTS = [
    { v: 'none',  label: '없음', price: 0 },
    { v: 'in',    label: '천장 프로젝트창 1,200×600', sub: '시스템에어컨 바람길 · 천장 개폐형', price: 350000 },
    { v: 'in600', label: '천장 프로젝트창 600×600',   sub: '시스템에어컨 바람길 · 천장 개폐형', price: 230000 }
  ];
  var LIGHTS = [
    { v: 'cob4000', label: 'COB 매립등 2구', sub: '주백색 4000K · 기본', price: 0 },
    { v: 'rail',    label: '레일등',         sub: '공간이 넓은 부스',    price: 0 },
    { v: 'rail_u',  label: '레일등 ㄷ자',    sub: '문 쪽 제외 3면',      price: 100000 }
  ];
  var LEDTEMP = [
    { v: '4000', label: '주백색 4000K', sub: '기본' },
    { v: '6500', label: '주광색 6500K', sub: '' }
  ];
  /* 저층 공간(외고 1,850㎜ 이하) 전용 — 2026-12-27 대표 확정
     · 눈부심·머리 위 열감 방지를 위해 상부 매립(COB 매립등 2구·레일등·레일등 ㄷ자)을 쓰지 않는다.
     · 옵션 선택에서 COB·레일등은 선택 불가로 잠기고 원형 직부등 1구가 자동 선택·고정된다.
     · LIGHTS 배열에는 넣지 않는다(일반 고객 선택지·관리자 목록은 그대로). light('slim1')만 인식. */
  var LOW_CEIL_MM = 1850;
  var SLIM_LIGHT = { v: 'slim1', label: '원형 직부등 1구', sub: '저층 공간 전용 · 천장 매립 없음', price: 0 };
  var LOW_CEIL_NOTE = '저층 공간(외고 1,850㎜ 이하)은 눈부심·머리 위 열감 방지를 위해 원형 직부등 1구로 쾌적하게 시공됩니다.';
  function lowCeiling(c0) {
    var c = (c0 && typeof c0 === 'object') ? c0 : normalizeContract(c0);
    var h = Number(c && c.h);
    return isFinite(h) && h > 0 && h <= LOW_CEIL_MM;
  }
  /* 2026-12-30 대표 확정 — 베오 추천 조합 12종 ("각각 특색 살린 조합" · options.html · care-beta 원탭 공용 정본).
     실제 카탈로그 값만 쓴다 — 아트보드 뉴트럴 6색(beige·beige_d·gray_l·gray_d·white·black) ·
     라인타공 8색(키: oak·walnut·white·whitewash·maple·teak·ash·dark) · 마루 oak.
     01 스탠다드 4종(첫 basic = BEST) · 02 투톤 4종(상·하 반반) · 03 시그니처 4종(하단 세로결은 시공 5색 TONE_SLAT = oak·walnut·whitewash·ash·dark만).
     02 투톤 첫 조합 = 기본값(연베이지 상단 + 진베이지 하단) · 03 시그니처 하단 색은 TONE_SLAT 밖의 키를 쓰지 않는다(없는 색·유색 필름 금지). */
  var PRESETS = [
    /* 01 스탠다드 · 통 아트보드 */
    { id: 'basic',           name: '연베이지 × 메이플',      trim: '01 스탠다드', sub: '따뜻한 스튜디오 · 라인타공 005 메이플',   set: { fin: 'off',  ab: 'beige',    sl: 'maple',  fl: 'oak' }, badge: 'BEST' },
    { id: 'white-oak',       name: '화이트 × 내추럴 오크',   trim: '01 스탠다드', sub: '클린 미니멀 · 라인타공 001 내추럴 오크',  set: { fin: 'off',  ab: 'white',    sl: 'oak',    fl: 'oak' } },
    { id: 'gray-ash',        name: '연그레이 × 애쉬 오크',   trim: '01 스탠다드', sub: '차분한 우드 · 라인타공 007 애쉬 오크',   set: { fin: 'off',  ab: 'gray_l',   sl: 'ash',    fl: 'oak' } },
    { id: 'gray-dark',       name: '진그레이 × 다크 월넛',   trim: '01 스탠다드', sub: '딥 모던 · 라인타공 008 다크 월넛',       set: { fin: 'off',  ab: 'gray_d',   sl: 'dark',   fl: 'oak' } },
    /* 02 투톤 · 상·하 반반 (50:50) */
    { id: 'twotone-beige-d',  name: '연베이지 × 진베이지', trim: '02 투톤', sub: '웜 톤온톤 · 상단 연베이지 · 하단 진베이지',   set: { fin: 'art',  ab: 'beige',    low: 'beige_d',  sl: 'oak',   fl: 'oak' }, badge: 'BEST' },
    { id: 'twotone-white-beige', name: '화이트 × 연베이지', trim: '02 투톤', sub: '소프트 브라이트 · 상단 화이트 · 하단 연베이지', set: { fin: 'art',  ab: 'white',    low: 'beige',    sl: 'oak',   fl: 'oak' } },
    { id: 'twotone-white-gray',  name: '화이트 × 연그레이', trim: '02 투톤', sub: '클린 모던 · 상단 화이트 · 하단 연그레이',     set: { fin: 'art',  ab: 'white',    low: 'gray_l',   sl: 'white', fl: 'oak' } },
    { id: 'twotone-gray-black',  name: '연그레이 × 블랙',   trim: '02 투톤', sub: '하이엔드 대비 · 상단 연그레이 · 하단 블랙',   set: { fin: 'art',  ab: 'gray_l',   low: 'black',    sl: 'dark',  fl: 'oak' } },
    /* 03 시그니처 · 하단 세로결 800 + 상단 아트보드 1,200 (세로결 시공 5색 TONE_SLAT만) */
    { id: 'slat',                  name: '연베이지 × 내추럴 오크', trim: '03 시그니처', sub: '호텔 라운지 · 하단 세로결 001 내추럴 오크',   set: { fin: 'slat', ab: 'beige',   sl: 'oak',       fl: 'oak' }, badge: '추천' },
    { id: 'slat-white-whitewash',  name: '화이트 × 화이트워시',   trim: '03 시그니처', sub: '갤러리 · 하단 세로결 004 화이트워시',         set: { fin: 'slat', ab: 'white',   sl: 'whitewash', fl: 'oak' } },
    { id: 'slat-beige-walnut',     name: '진베이지 × 미디엄 월넛', trim: '03 시그니처', sub: '클래식 라운지 · 하단 세로결 002 미디엄 월넛', set: { fin: 'slat', ab: 'beige_d', sl: 'walnut',    fl: 'oak' } },
    { id: 'slat-black-dark',       name: '블랙 × 다크 월넛',       trim: '03 시그니처', sub: '다크 스튜디오 · 하단 세로결 008 다크 월넛',   set: { fin: 'slat', ab: 'black',   sl: 'dark',      fl: 'oak' } }
  ];
  function presetOf(id) {
    for (var i = 0; i < PRESETS.length; i++) if (PRESETS[i].id === id) return PRESETS[i];
    return null;
  }
  /* 지금 선택이 이 추천 조합과 같은가 — 마감(fin) · 상단 아트보드(ab) · 마루(fl) + 투톤은 하단(low) · 나머지는 라인타공(sl) */
  function presetOn(p, s0) {
    var s = s0 || {};
    if (!p || !p.set) return false;
    if (s.fin !== p.set.fin || s.ab !== p.set.ab || s.fl !== p.set.fl) return false;
    if (p.set.fin === 'art') return s.low === p.set.low;
    return s.sl === p.set.sl;
  }
  /* 추가 옵션 — pending: 단가 협의 중이라 고객 금액에 더하지 않는다(ref 는 관리자 참고용) */
  /* 라인타공 추가 1면 — 2026-12-27 대표 확정 방식: 판 1장당 40,000원(부가세 포함) × 그 면 폭÷600 장수
     (표준 2,000×2,000 1면 = 3장 = 120,000원과 같은 금액) */
  var SLAT_PANEL_PRICE = 40000;
  var EXTRAS = [
    { k: 'fm', label: '방염 아트보드', sub: '방염 아트보드로 변경', pending: true, ref: 220000 },
    { k: 's2', label: '라인타공 추가 1면', sub: '판 1장당 40,000원 × 면 폭÷600 장수', when: 'notSlat', dyn: 'slat' },
    { k: 'fv', label: '바닥 방진·고출력', sub: '더블 전용 · 규격에 따라 금액 안내', price: 450000, priceLarge: 600000, when: 'double' }
  ];
  var CONSULT = [
    { k: 'door',   label: '방음도어 추가 1짝', sub: '방음도어 한 짝 더' },
    { k: 'aircon', label: '에어컨 타공·매설', sub: '협력업체 별도 진행' }
  ];
  /* 결제 방법 · 증빙 선택 (2026-12-27 고객케어 올인원) — 결과 코드(?r=)의 s 안에 담는 선택 필드
       pay      'bank' | 'card' | ''
       rcpt     'tax' | 'cash' | 'none' | ''   (계좌입금일 때만)
       rcptNote 최대 60자 · 휴대폰 번호·사업자등록번호 같은 숫자 덩어리는 링크에 담지 않는다 */
  var PAY_OPTS = [
    { v: 'bank', label: '계좌입금' },
    { v: 'card', label: '카드결제' }
  ];
  var RCPT_OPTS = [
    { v: 'tax',  label: '세금계산서' },
    { v: 'cash', label: '현금영수증' },
    { v: 'none', label: '미발행' }
  ];
  var PAY_LABEL = { bank: '계좌입금', card: '카드결제' };
  var RCPT_LABEL = { tax: '세금계산서', cash: '현금영수증', none: '미발행' };
  function isPay(v) { return v === 'bank' || v === 'card'; }
  function isRcpt(v) { return v === 'tax' || v === 'cash' || v === 'none'; }
  function payLabel(v) { return isPay(v) ? PAY_LABEL[v] : ''; }
  function rcptLabel(v) { return isRcpt(v) ? RCPT_LABEL[v] : ''; }
  /* 증빙 메모 — 링크(?r=)에 담기므로 휴대폰·사업자등록번호처럼 보이는 숫자 덩어리는 뺀다(개인정보 최소화).
     반환: { v: 정리된 메모(60자 이내), stripped: 무언가 빠졌는지 } */
  function cleanRcptNote(raw) {
    var t = s(raw, 60);
    if (!t) return { v: '', stripped: false };
    var out = t
      .replace(/(?:\+?82[-\s.]?)?0?1[016789][-\s.]?\d{3,4}[-\s.]?\d{4}/g, ' ')
      .replace(/\b\d{3}[-\s.]?\d{2}[-\s.]?\d{5}\b/g, ' ')
      .replace(/\b\d{6}[-\s.]?\d{7}\b/g, ' ')
      .replace(/\d{7,}/g, ' ')
      .replace(/\s{2,}/g, ' ')
      .replace(/^[\s,·\-\/]+|[\s,·\-\/]+$/g, '');
    if (out.length > 60) out = out.slice(0, 60).trim();
    return { v: out, stripped: out !== t.replace(/\s{2,}/g, ' ').trim() };
  }
  /* 결제 방법 · 증빙 1줄 요약 — 확인 시트 · 결과 화면 · 문자 초안 · 발주 메모에 같은 문구로 쓴다 */
  function payRcptLine(s0) {
    var o = s0 || {};
    if (o.pay === 'card') return '카드결제 · 페이히어 결제 링크 안내 필요';
    if (o.pay !== 'bank') return '';
    var rc = rcptLabel(o.rcpt);
    if (!rc) return '계좌입금 · 증빙 미선택';
    var note = (o.rcpt === 'tax' || o.rcpt === 'cash') ? cleanRcptNote(o.rcptNote).v : '';
    return '계좌입금 · ' + rc + (note ? ' (' + note + ')' : '');
  }
  /* 관리자 결과 붙여넣기 배지 — [{ k, v, tone }] · 구형 결과 코드(pay 없음)는 빈 배열 */
  function payRcptBadges(s0) {
    var o = s0 || {};
    var out = [];
    if (o.pay === 'card') {
      out.push({ k: '결제 방법', v: '카드결제 (페이히어 결제 링크 안내 필요)', tone: 'warn' });
      return out;
    }
    if (o.pay !== 'bank') return out;
    out.push({ k: '결제 방법', v: '계좌입금', tone: 'ok' });
    var rc = rcptLabel(o.rcpt);
    if (!rc) { out.push({ k: '증빙', v: '미선택', tone: 'muted' }); return out; }
    var note = (o.rcpt === 'tax' || o.rcpt === 'cash') ? cleanRcptNote(o.rcptNote).v : '';
    out.push({ k: '증빙', v: rc + (note ? ' · ' + note : ''), tone: o.rcpt === 'none' ? 'muted' : 'ok' });
    if (o.rcpt === 'tax') out.push({ k: '확인', v: '사업자등록증은 문자로 확인', tone: 'muted' });
    if (o.rcpt === 'cash') out.push({ k: '확인', v: '현금영수증 번호는 문자로 확인', tone: 'muted' });
    return out;
  }

  /* ---------------- 설치 희망일 1~3순위 (2026-12-28) ----------------
     대표님 일정·예약 달력은 공개하지 않는다. 고객은 원하는 설치 희망일 1~3순위만 적어 보내고 최종 날짜는 대표님이 확정한다.
       pd = [{ d:'YYYY-MM-DD', t:'am'|'pm'|'any' }, ...]  최대 3칸(빈 순위는 d:'' 자리 유지)
     · 결과 링크(?r=) s.pd 에 담긴다 — 없던 링크는 빈 3칸으로 읽힌다(하위 호환). */
  var PD_RANKS = 3;
  var PD_TIMES = [
    { v: 'am',  label: '오전' },
    { v: 'pm',  label: '오후' },
    { v: 'any', label: '무관' }
  ];
  var PD_TIME_LABEL = { am: '오전', pm: '오후', any: '무관' };
  var PD_WD = ['일', '월', '화', '수', '목', '금', '토'];
  function pdEmpty() { return [{ d: '', t: 'any' }, { d: '', t: 'any' }, { d: '', t: 'any' }]; }
  function pdNormalize(raw) {
    var out = pdEmpty();
    if (!Array.isArray(raw)) return out;
    for (var i = 0; i < PD_RANKS; i++) {
      var it = raw[i];
      if (!it || typeof it !== 'object') continue;
      var d = dateStr(it.d);
      if (!d || !pdDateOf(d)) continue;
      out[i] = { d: d, t: PD_TIME_LABEL[it.t] ? it.t : 'any' };
    }
    return out;
  }
  function pdDateOf(d) {
    var m = String(d || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return null;
    var dt = new Date(+m[1], +m[2] - 1, +m[3]);
    if (dt.getFullYear() !== +m[1] || dt.getMonth() !== +m[2] - 1 || dt.getDate() !== +m[3]) return null;
    return dt;
  }
  /* YYYY-MM-DD · 오늘 + n일 (기본 오늘) */
  function pdMinDate(extraDays) {
    var n = (extraDays == null) ? 0 : Math.round(Number(extraDays) || 0);
    var d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() + n);
    var p = function (x) { return (x < 10 ? '0' : '') + x; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }
  /* 사람이 읽는 한 칸 — 1/12(화) 오전 */
  function pdShort(d, t) {
    var dt = pdDateOf(d);
    if (!dt) return '';
    return (dt.getMonth() + 1) + '/' + dt.getDate() + '(' + PD_WD[dt.getDay()] + ') ' + (PD_TIME_LABEL[t] || '무관');
  }
  function pdEntries(s0) {
    var pd = pdNormalize(s0 && s0.pd);
    var out = [];
    for (var i = 0; i < PD_RANKS; i++) {
      if (!pd[i].d) continue;
      var txt = pdShort(pd[i].d, pd[i].t);
      if (txt) out.push({ rank: i + 1, d: pd[i].d, t: pd[i].t, text: txt });
    }
    return out;
  }
  /* 「1) 1/12(화) 오전 · 2) 1/14(목) 오후 · 3) 1/16(토) 무관」 — 빈 순위는 생략 */
  function pdLine(s0) {
    return pdEntries(s0).map(function (e) { return e.rank + ') ' + e.text; }).join(' · ');
  }

  function by(arr, key, v) {
    for (var i = 0; i < arr.length; i++) { if (arr[i][key] === v) return arr[i]; }
    return null;
  }
  function idx(arr, key, v) {
    for (var i = 0; i < arr.length; i++) { if (arr[i][key] === v) return i; }
    return -1;
  }
  function art(v) { return by(ARTBOARD, 'v', v) || by(ARTBOARD, 'v', 'beige'); }
  function slat(v) { return by(SLAT, 'v', v) || by(SLAT, 'v', 'maple'); }
  function floor(v) { return by(FLOOR, 'v', v) || by(FLOOR, 'v', 'oak'); }
  function wall(v) { return by(WALL3, 'v', v) || by(WALL3, 'v', 'right'); }
  function grade(v) { return GRADES[v] || GRADES.single; }
  function win(v) { return by(WINDOWS, 'v', v) || by(WINDOWS, 'v', 'none'); }
  function proj(v) { return by(PROJECTS, 'v', v) || by(PROJECTS, 'v', 'none'); }
  function light(v) { return by(LIGHTS, 'v', v) || (v === 'slim1' ? SLIM_LIGHT : null) || by(LIGHTS, 'v', 'cob4000'); }
  function finish(v) { return by(FINISHES, 'v', v) || by(FINISHES, 'v', 'off'); }
  function consult(k) { return by(CONSULT, 'k', k); }
  function extra(k) { return by(EXTRAS, 'k', k); }
  function won(n) { return Number(n || 0).toLocaleString('ko-KR'); }
  function today() {
    var d = new Date();
    var p = function (x) { return (x < 10 ? '0' : '') + x; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }

  /* ---------------- 링크 코드 (UTF-8 안전 base64url) ---------------- */
  function b64uEncode(str) {
    try {
      var bytes = new TextEncoder().encode(String(str));
      var bin = '';
      for (var i = 0; i < bytes.length; i += 0x8000) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      }
      return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    } catch (e) { return ''; }
  }
  function b64uDecode(s) {
    if (!s || typeof s !== 'string') return '';
    var b = s.trim().replace(/-/g, '+').replace(/_/g, '/').replace(/[^A-Za-z0-9+/=]/g, '');
    if (!b) return '';
    var pad = b.length % 4 ? '='.repeat(4 - (b.length % 4)) : '';
    var bin;
    try { bin = atob(b + pad); } catch (e) { return ''; }
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    try { return new TextDecoder().decode(bytes); } catch (e) { return ''; }
  }

  /* ---------------- 정규화 ---------------- */
  function s(v, max) { return String(v == null ? '' : v).replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max || 80); }
  function intIn(v, def, lo, hi) {
    var n = Math.round(Number(v));
    if (!isFinite(n) || n === 0) return def;
    return Math.max(lo, Math.min(hi, n));
  }
  function dateStr(v) {
    var t = String(v || '').trim();
    return /^\d{4}-\d{2}-\d{2}$/.test(t) ? t : '';
  }
  function normalizeIncluded(raw) {
    var o = raw && typeof raw === 'object' ? raw : {};
    var wv = by(WINDOWS, 'v', o.win) ? o.win : 'none';
    var pv = (o.pr === 'in' || o.pr === 'in600') ? o.pr : 'none';
    var lv = (o.li === 'rail' || o.li === 'rail_u') ? o.li : '';
    return { win: wv, pr: pv, fm: o.fm ? 1 : 0, s2: o.s2 ? 1 : 0, fv: o.fv ? 1 : 0, li: lv };
  }
  function normalizeContract(raw) {
    if (!raw || typeof raw !== 'object') return null;
    var g = GRADES[raw.g] ? raw.g : 'single';
    var amt = Math.max(0, Math.min(999999999, Math.round(Number(raw.amt) || 0)));
    /* 계약금·잔금·특이사항 메모(2026-12-27 올인원 확장) — 선택 필드. 없던 링크도 그대로 읽힌다. */
    var dpN = Math.round(Number(raw.dp));
    var dp = (isFinite(dpN) && dpN > 0) ? Math.min(amt, dpN) : 0;
    var blN = Math.round(Number(raw.bl));
    var bl = (raw.bl !== undefined && raw.bl !== null && raw.bl !== '' && isFinite(blN) && blN >= 0)
      ? Math.min(amt, blN) : Math.max(0, amt - dp);
    /* 🚪 문 위치·경첩 — 있는 링크(확정)만 읽는다. 없던 링크는 ds='' · df=0(미정) 로 읽힌다 */
    var ds = DOOR_SIDES.indexOf(raw.ds) >= 0 ? raw.ds : '';
    var da = DOOR_ALIGNS.indexOf(raw.da) >= 0 ? raw.da : '';
    var hg = DOOR_HINGES.indexOf(raw.hg) >= 0 ? raw.hg : '';
    var df = (ds && !(raw.df === 0 || raw.df === '0' || raw.df === false)) ? 1 : 0;
    var c = {
      v: 1,
      id: s(raw.id, 24) || today().replace(/-/g, '') + '-01',
      n: s(raw.n, 30),
      g: g,
      w: intIn(raw.w, 2000, 800, 5000),
      d: intIn(raw.d, 2000, 800, 5000),
      h: intIn(raw.h, TONE_EXT_STD, 1200, 3000),   /* 2026-12-29 표준 외고 정본 2,195 — 도면·3D 와 일치(구 기본값 2,280 정정) */
      amt: amt,
      dw: intIn(raw.dw, 702, 500, 1200),
      dep: raw.dep ? 1 : 0,
      dd: dateStr(raw.dd),
      dp: dp,
      bl: bl,
      m: s(raw.m, 160),
      nt: s(raw.nt, 160),
      i: normalizeIncluded(raw.i),
      ds: ds, da: da, hg: hg, df: df
    };
    return c;
  }
  /* 잠긴 문 위치 — 계약에 ds 가 있고 df=1 일 때만. 아니면 null(미정 → 고객 선택) */
  function lockedDoor(c) {
    if (!c || c.df !== 1 || DOOR_SIDES.indexOf(c.ds) < 0) return null;
    var da = DOOR_ALIGNS.indexOf(c.da) >= 0 ? c.da : 'center';
    var hg = DOOR_HINGES.indexOf(c.hg) >= 0 ? c.hg : ((da === 'left' || da === 'right') ? da : 'right');
    return { ds: c.ds, da: da, hg: hg, locked: true };
  }
  /* 화면 · 도면 · 3D 가 함께 쓰는 문 위치 최종값 — 잠긴 계약값 > 고객 선택(sel.da · sel.hg) > 기본(정면 우측 구석 · 우경첩) */
  function doorOf(c0, s0) {
    var c = normalizeContract(c0) || {};
    var lk = lockedDoor(c);
    if (lk) return lk;
    var o = s0 || {};
    var da = DOOR_ALIGNS.indexOf(o.da) >= 0 ? o.da : (DOOR_ALIGNS.indexOf(c.da) >= 0 ? c.da : 'right');
    var hg = DOOR_HINGES.indexOf(o.hg) >= 0 ? o.hg : (DOOR_HINGES.indexOf(c.hg) >= 0 ? c.hg : 'right');
    return { ds: 'front', da: da, hg: hg, locked: false };
  }
  function doorText(c0, s0) {
    var d = doorOf(c0, s0);
    return DOOR_SIDE_LABEL[d.ds] + ' · ' + DOOR_ALIGN_LABEL[d.da] + ' · ' + DOOR_HINGE_LABEL[d.hg];
  }
  function defaultSel(c) {
    var inc = (c && c.i) || {};
    var lk = lockedDoor(c);
    var da = lk ? lk.da : (c && DOOR_ALIGNS.indexOf(c.da) >= 0 ? c.da : 'right');
    var hg = lk ? lk.hg : (c && DOOR_HINGES.indexOf(c.hg) >= 0 ? c.hg : 'right');
    return {
      fin: 'off', ab: 'beige', low: 'beige_d', sl: 'maple', sf: 'back',
      s2: 0, sf2: '', win: (inc.win && inc.win !== 'none') ? inc.win : 'none', wp: 'right',
      pr: (inc.pr && inc.pr !== 'none') ? inc.pr : 'none', fl: 'oak',
      /* 저층 공간(외고 1,850㎜ 이하)은 계약 포함과 상관없이 원형 직부등 1구(slim1) 고정 — normalizeSel 과 같은 기준 */
      li: lowCeiling(c) ? 'slim1' : (inc.li || 'cob4000'), lt: '4000', fm: inc.fm ? 1 : 0, fv: inc.fv ? 1 : 0,
      cq: [], rq: '',
      pay: '', rcpt: '', rcptNote: '',
      pd: pdEmpty(),
      da: da, hg: hg
    };
  }
  function normalizeSel(raw, c) {
    var inc = (c && c.i) || {};
    var o = raw && typeof raw === 'object' ? raw : {};
    var fin = (o.fin === 'art' || o.fin === 'slat') ? o.fin : 'off';
    /* 결제·증빙 선택 필드 — 없던 구형 선택/링크는 ''로 읽힌다(하위 호환). */
    var payV = isPay(o.pay) ? o.pay : '';
    var rcptV = (payV === 'bank' && isRcpt(o.rcpt)) ? o.rcpt : '';
    var rcptNoteV = ((rcptV === 'tax' || rcptV === 'cash') ? cleanRcptNote(o.rcptNote).v : '');
    var sel = {
      fin: fin,
      ab: ARTBOARD.some(function (x) { return x.v === (AB_LEGACY[o.ab] || o.ab); }) ? (AB_LEGACY[o.ab] || o.ab) : 'beige',
      low: ARTBOARD.some(function (x) { return x.v === (AB_LEGACY[o.low] || o.low); }) ? (AB_LEGACY[o.low] || o.low) : 'beige_d',
      sl: SLAT.some(function (x) { return x.v === o.sl; }) ? o.sl : 'maple',
      sf: WALL3.some(function (x) { return x.v === o.sf; }) ? o.sf : 'back',
      s2: 0, sf2: '',
      win: 'none', wp: WALL3.some(function (x) { return x.v === o.wp; }) ? o.wp : 'right',
      pr: 'none',
      fl: FLOOR.some(function (x) { return x.v === o.fl; }) ? o.fl : 'oak',
      li: 'cob4000',
      lt: o.lt === '6500' ? '6500' : '4000',
      fm: 0, fv: 0,
      cq: [], rq: s(o.rq, 300),
      pay: payV, rcpt: rcptV, rcptNote: rcptNoteV,
      pd: pdNormalize(o.pd),
      da: 'right', hg: 'right'
    };
    /* 🚪 문 위치·경첩 — 확정(df=1)이면 계약값으로 잠그고, 미정이면 고객 선택(없으면 계약 힌트·기본) */
    var lkDoor = lockedDoor(c);
    if (lkDoor) { sel.da = lkDoor.da; sel.hg = lkDoor.hg; }
    else {
      sel.da = DOOR_ALIGNS.indexOf(o.da) >= 0 ? o.da : (DOOR_ALIGNS.indexOf(c && c.da) >= 0 ? c.da : 'right');
      sel.hg = DOOR_HINGES.indexOf(o.hg) >= 0 ? o.hg : (DOOR_HINGES.indexOf(c && c.hg) >= 0 ? c.hg : 'right');
    }
    if (fin === 'slat' && TONE_SLAT.indexOf(sel.sl) < 0) sel.sl = 'oak';
    /* 계약에 이미 들어간 옵션은 고정 */
    if (inc.win && inc.win !== 'none') sel.win = inc.win;
    else if (WINDOWS.some(function (x) { return x.v === o.win; })) sel.win = o.win;
    if (inc.pr && inc.pr !== 'none') sel.pr = inc.pr;
    else if (PROJECTS.some(function (x) { return x.v === o.pr; })) sel.pr = o.pr;
    if (inc.li) sel.li = inc.li;
    else if (LIGHTS.some(function (x) { return x.v === o.li; })) sel.li = o.li;
    /* 좁은 부스 규칙 — 짧은 변 2,000mm 미만이면 레일등·레일등 ㄷ자(3면)를 쓰지 않고 COB 매립등 2구 기본 (계약 포함은 그대로) */
    if (!inc.li && (sel.li === 'rail' || sel.li === 'rail_u') && !railAllowed(c)) sel.li = 'cob4000';
    /* 저층 공간(외고 1,850㎜ 이하) — 계약·저장값에 COB·레일등이 남아 있어도 원형 직부등 1구로 고정한다 */
    if (lowCeiling(c)) sel.li = 'slim1';
    else if (sel.li === 'slim1') sel.li = inc.li || 'cob4000';
    sel.fm = inc.fm ? 1 : (o.fm ? 1 : 0);
    if (c && c.g === 'double') sel.fv = inc.fv ? 1 : (o.fv ? 1 : 0);
    /* 추가 라인타공 1면은 기본 1단에서만 — 3D 베타는 2단 투톤에서도 추가 면을 비웁니다(같은 규칙) */
    if (fin === 'off' && !inc.s2 && o.s2) {
      sel.s2 = 1;
      var sf2 = WALL3.some(function (x) { return x.v === o.sf2; }) ? o.sf2 : '';
      if (!sf2 || sf2 === sel.sf) {
        var others = WALL3.map(function (x) { return x.v; }).filter(function (v) { return v !== sel.sf; });
        sf2 = others[0];
      }
      sel.sf2 = sf2;
    } else if (inc.s2 && fin === 'off') {
      sel.s2 = 1;
      var forced = WALL3.some(function (x) { return x.v === o.sf2; }) ? o.sf2 : '';
      if (!forced || forced === sel.sf) {
        var others2 = WALL3.map(function (x) { return x.v; }).filter(function (v) { return v !== sel.sf; });
        forced = others2[0];
      }
      sel.sf2 = forced;
    }
    var cqRaw = Array.isArray(o.cq) ? o.cq : String(o.cq || '').split(',');
    var seen = {};
    sel.cq = cqRaw.map(function (x) { return String(x).trim(); })
      .filter(function (k) { if (!consult(k) || seen[k]) return false; seen[k] = 1; return true; });
    return sel;
  }

  /* ---------------- 금액 ---------------- */
  /* 그 면의 안쪽 폭(액자틀 기준) — blueprint clearW·clearD 와 같은 계산 */
  function faceWidthMm(c0, face) {
    var c = normalizeContract(c0);
    function fin(k) { return 110 + ((c.g === 'double' || (c.g === 'plus' && k === 'front')) ? 110 : 0); }
    if (face === 'left' || face === 'right') return Math.max(0, c.d - fin('back') - fin('front'));
    return Math.max(0, c.w - fin('left') - fin('right'));
  }
  function slatPanelCount(c, face) { return Math.max(1, Math.ceil(faceWidthMm(c, face) / 600)); }
  function slatExtraAmount(c, face) { return slatPanelCount(c, face) * SLAT_PANEL_PRICE; }
  /* 03 시그니처 — 내경 둘레 2×(inW+inD) 구간별 (전 등급 통일) */
  function signaturePerimeter(c0) {
    var c = normalizeContract(c0);
    return 2 * (faceWidthMm(c, 'back') + faceWidthMm(c, 'left'));
  }
  /* 03 시그니처 가격 — 내경 둘레 2×(inW+inD), 전 등급 통일
     perimeter ≤ 7,500 → 120,000 / 초과 → 120,000 + ceil((perimeter − 7,500) ÷ 2,000) × 30,000 */
  function signaturePrice(c0) {
    var perim = signaturePerimeter(c0);
    var amount = perim <= SIG_BASE_MM ? SIG_BASE_PRICE : SIG_BASE_PRICE + Math.ceil((perim - SIG_BASE_MM) / SIG_STEP_MM) * SIG_STEP_PRICE;
    if (perim <= SIG_BASE_MM) return { amount: amount, perimeter: perim, tier: SIG_BASE_MM.toLocaleString('ko-KR') + 'mm 이하' };
    var n = Math.ceil((perim - SIG_BASE_MM) / SIG_STEP_MM);
    var from = SIG_BASE_MM + (n - 1) * SIG_STEP_MM + 1, to = SIG_BASE_MM + n * SIG_STEP_MM;
    return { amount: amount, perimeter: perim, tier: from.toLocaleString('ko-KR') + '~' + to.toLocaleString('ko-KR') + 'mm' };
  }
  /* 레일등(일반·ㄷ자) 공통 기준 — 짧은 변 2,000mm 이상에서만 고를 수 있다 */
  function railAllowed(c0) {
    var c = normalizeContract(c0);
    return Math.min(c.w, c.d) >= 2000;
  }
  function railUAllowed(c0) { return railAllowed(c0); }
  function floorvibAmount(c) {
    var large = Number(c.w) > 2400 || Number(c.d) > 2400;
    return large ? 600000 : 450000;
  }
  /* 반환: { lines:[{k,label,amount}], pending:[{k,label,ref,note}], consult:[{k,label}], add, base, total, included:[{k,label}] } */
  function compute(c0, s0) {
    var c = normalizeContract(c0);
    var sel = normalizeSel(s0, c);
    var tsm = toneSplit(c);
    var inc = c.i;
    var lines = [], pending = [], cons = [], included = [];
    var add = 0;

    if (inc.win && inc.win !== 'none') included.push({ k: 'win', label: '시창 ' + win(inc.win).label.replace(/^시창\s*/, '') });
    else if (sel.win !== 'none') {
      var w = win(sel.win);
      if (w.price > 0) lines.push({ k: 'win', label: w.label + ' · ' + wall(sel.wp).label + ' 벽', amount: w.price });
    }
    if (inc.pr && inc.pr !== 'none') included.push({ k: 'pr', label: proj(inc.pr).label });
    else if (sel.pr !== 'none') {
      var p = proj(sel.pr);
      if (p.price > 0) lines.push({ k: 'pr', label: p.label, amount: p.price });
    }
    if (inc.li) included.push({ k: 'li', label: (lowCeiling(c) ? SLIM_LIGHT.label : light(inc.li).label) });
    else if (lowCeiling(c)) included.push({ k: 'li', label: SLIM_LIGHT.label });
    else if (sel.li === 'rail_u') lines.push({ k: 'li', label: '레일등 ㄷ자 (문 쪽 제외 3면)', amount: 100000 });

    if (inc.fm) included.push({ k: 'fm', label: '방염 아트보드' });
    else if (sel.fm) pending.push({ k: 'fm', label: '방염 아트보드', ref: 220000, note: '금액 협의 중' });

    if (inc.s2) included.push({ k: 's2', label: '라인타공 추가 1면 · ' + wall(sel.sf2).label + ' 벽' });
    else if (sel.s2 && sel.fin !== 'slat') {
      var s2n = slatPanelCount(c, sel.sf2), s2amt = s2n * SLAT_PANEL_PRICE;
      lines.push({ k: 's2', label: '라인타공 추가 1면 · ' + wall(sel.sf2).label + ' 벽 (' + s2n + '장)', amount: s2amt });
    }
    if (inc.fv) included.push({ k: 'fv', label: '바닥 방진·고출력' });
    else if (c.g === 'double' && sel.fv) {
      var amt = floorvibAmount(c);
      lines.push({ k: 'fv', label: '바닥 방진·고출력' + ((c.w > 2400 || c.d > 2400) ? ' (2,400×2,400 초과)' : ''), amount: amt });
    }
    if (sel.fin === 'slat') {
      var sig = signaturePrice(c);
      lines.push({ k: 'fin', label: '03 시그니처 · 하단 세로결 ' + won(tsm.low) + ' + 상단 아트보드 ' + won(tsm.high) + ' (내경 둘레 ' + won(sig.perimeter) + 'mm · ' + sig.tier + ')', amount: sig.amount });
    }
    sel.cq.forEach(function (k) { var it = consult(k); if (it) cons.push({ k: it.k, label: it.label, note: it.sub }); });

    lines.forEach(function (l) { add += l.amount; });
    /* 💰 계약금 · 잔금 정본 (2026-12-28 대표 확정 · assets/beo-pay-math.js)
       계약금 = 기본 트림(c.amt, 옵션 추가 전)의 50% 고정(기록된 c.dp 가 있으면 그 값 고정) ·
       옵션 추가금(add)은 총액과 잔금에만 더한다: 잔금 = 총액 − 계약금. */
    var total = c.amt + add;
    var pay;
    if (root.BEO_PAY && root.BEO_PAY.calc) {
      pay = root.BEO_PAY.calc(c.amt, add, c.dp);
    } else {
      var rec = (Number(c.dp) > 0) ? Number(c.dp) : 0;
      var depF = rec > 0 ? Math.min(rec, total) : Math.floor(c.amt / 2);
      pay = { deposit: depF, balance: Math.max(0, total - depF) };
    }
    return { lines: lines, pending: pending, consult: cons, included: included, add: add, base: c.amt, total: total,
             deposit: pay.deposit, balance: pay.balance };
  }

  /* 사람이 읽는 선택 요약 — 목록: [{label, value}] */
  function describe(c0, s0) {
    var c = normalizeContract(c0); var sel = normalizeSel(s0, c);
    var tsm = toneSplit(c);
    var out = [];
    if (sel.fin === 'art') out.push({ k: 'fin', label: '마감', value: '02 투톤 · 상·하 아트보드 (상단 ' + art(sel.ab).label + ' · 하단 ' + art(sel.low).label + ')' });
    else if (sel.fin === 'slat') out.push({ k: 'fin', label: '마감', value: '03 시그니처 · 하단 세로결 ' + won(tsm.low) + ' + 상단 아트보드 ' + won(tsm.high) + ' (상단 ' + art(sel.ab).label + ' · 하단 ' + slat(sel.sl).label + ' 세로결)' });
    else {
      out.push({ k: 'fin', label: '마감', value: '01 스탠다드 · 통 아트보드' });
      out.push({ k: 'ab', label: '아트보드', value: art(sel.ab).label + ' · 3면' });
    }
    if (sel.fin === 'off') {
      var sf = slat(sel.sl);
      var v = sf.label + ' (' + sf.code + ') · ' + wall(sel.sf).label + ' 1면';
      if (sel.s2) v += ' + ' + wall(sel.sf2).label + ' 추가 1면';
      out.push({ k: 'sl', label: '라인타공', value: v });
    }
    out.push({ k: 'door', label: '문 위치', value: doorText(c, sel) + ' · 문 폭 ' + won(c.dw) + ' ㎜' });
    var wv = (c.i.win && c.i.win !== 'none') ? c.i.win : sel.win;
    if (wv !== 'none') out.push({ k: 'win', label: '시창', value: win(wv).label + ' · ' + wall(sel.wp).label + ' 벽' + ((c.i.win && c.i.win !== 'none') ? ' (계약 포함)' : '') });
    else out.push({ k: 'win', label: '시창', value: '없음' });
    var pv = (c.i.pr && c.i.pr !== 'none') ? c.i.pr : sel.pr;
    if (pv !== 'none') out.push({ k: 'pr', label: '프로젝트창', value: proj(pv).label.replace(/^천장 프로젝트창\s*/, '') + ((c.i.pr && c.i.pr !== 'none') ? ' (계약 포함)' : '') });
    out.push({ k: 'fl', label: '마루', value: floor(sel.fl).label });
    var low = lowCeiling(c);
    var lv = low ? 'slim1' : ((c.i.li) ? c.i.li : sel.li);
    if (low) out.push({ k: 'li', label: '조명', value: SLIM_LIGHT.label + ' · ' + (sel.lt === '6500' ? '주광색 6500K' : '주백색 4000K') + ' (저층 공간 자동)' });
    else out.push({ k: 'li', label: '조명', value: light(lv).label + ' · 중앙등 ' + (sel.lt === '6500' ? '주광색 6500K' : '주백색 4000K') + (c.i.li ? ' (계약 포함)' : '') });
    if (sel.fm) out.push({ k: 'fm', label: '추가', value: '방염 아트보드' + (c.i.fm ? ' (계약 포함)' : '') });
    if (c.g === 'double' && sel.fv) out.push({ k: 'fv', label: '추가', value: '바닥 방진·고출력' + (c.i.fv ? ' (계약 포함)' : '') });
    if (sel.cq.length) out.push({ k: 'cq', label: '상담 요청', value: sel.cq.map(function (k) { var it = consult(k); return it ? it.label : k; }).join(', ') });
    if (sel.rq) out.push({ k: 'rq', label: '요청 메모', value: sel.rq });
    var pdLn = pdLine(sel);
    if (pdLn) out.push({ k: 'pd', label: '설치 희망일', value: pdLn });
    return out;
  }

  /* ---------------- 링크 규격 ----------------
     계약: {v:1,t:'c', id,n,g,w,d,h,amt,dep,dd,dp,bl,nt,m, i:{win,pr,fm,s2,fv,li}}
       · dp·bl·nt 는 2026-12-27 올인원 확장에서 더한 선택 필드(계약금·잔금·특이사항 메모).
         없던 링크도 그대로 읽힌다(dp=0 · bl=amt−dp · nt='').
     결과: 위 + {t:'r', s:{fin,ab,low,sl,sf,s2,sf2,win,wp,pr,fl,li,lt,fm,fv,cq,rq, pay,rcpt,rcptNote, pd}, at:'YYYY-MM-DD'}
       · pay·rcpt·rcptNote 는 2026-12-27 결제·증빙 선택에서 더한 선택 필드(고객케어 올인원).
         없던 구형 결과 링크도 그대로 읽힌다(pay='' · rcpt='' · rcptNote='').
       · pd 는 2026-12-28 설치 희망일 1~3순위([{d:'YYYY-MM-DD',t:'am'|'pm'|'any'}×3]).
         없던 구형 결과 링크도 그대로 읽힌다(pd 3칸 빈 값). */
  function encodeContract(c0) {
    var c = normalizeContract(c0);
    var o = Object.assign({}, c, { v: VERSION, t: 'c' });
    return b64uEncode(JSON.stringify(o));
  }
  function encodeResult(c0, s0) {
    var c = normalizeContract(c0);
    var sel = normalizeSel(s0, c);
    var o = Object.assign({}, c, { v: VERSION, t: 'r', s: sel, at: today() });
    return b64uEncode(JSON.stringify(o));
  }
  function decode(raw) {
    if (raw && typeof raw === 'object') return finishDecode(raw);
    var txt = b64uDecode(String(raw || ''));
    if (!txt) return null;
    var o;
    try { o = JSON.parse(txt); } catch (e) { return null; }
    return finishDecode(o);
  }
  function finishDecode(o) {
    if (!o || typeof o !== 'object') return null;
    if (Math.round(Number(o.v)) !== VERSION) return null;
    var c = normalizeContract(o);
    if (!c) return null;
    var hasSel = !!o.s;
    var sel = hasSel ? normalizeSel(o.s, c) : null;
    return { kind: hasSel ? 'result' : 'contract', contract: c, sel: sel, at: dateStr(o.at) };
  }
  /* 텍스트나 주소에서 코드(?c= 또는 ?r=)만 뽑는다 */
  function extractCode(text) {
    var t = String(text || '').trim();
    if (!t) return '';
    var m = t.match(/[?&](?:c|r)=([A-Za-z0-9_-]+)/);
    if (m) return m[1];
    if (/^[A-Za-z0-9_-]{20,}$/.test(t)) return t;
    return '';
  }

  /* ---------------- 도면 · 3D 링크 ----------------
     blueprint.html 파라미터(관리자용 · 관리자 키 필요):
       w,d,h,gr,bb,sl,fl,lf,lm,lt,ws,wc,wn,pj,from=admin
     ★ 한계: 2단 투톤·추가 라인타공 면·방염·여닫이창은 링크로 넘지 않는다 → bpWarnings() 로 안내한다.
       높이는 blueprint(2026-12-27)가 1,980 미만을 내부 마감 높이로 보고 Δ=1,980−높이 만큼 벽판·아트보드·몰딩·면적을 자동 절단한다. */
  function blueprintUrl(c0, s0, withSel) {
    var c = normalizeContract(c0);
    var sel = normalizeSel(s0 || defaultSel(c), c);
    var p = [];
    var add = function (k, v) { if (v !== undefined && v !== null && v !== '') p.push(k + '=' + encodeURIComponent(v)); };
    add('w', c.w); add('d', c.d); add('h', c.h); add('gr', c.g);
    /* 🚪 문 위치·경첩 — 잠긴 계약값(ds·da·hg) > 고객 선택(sel.da·sel.hg) > 기본 (2026-12-27 #52642 정본) */
    var dr = doorOf(c, sel);
    add('ds', dr.ds); add('da', dr.da); add('hg', dr.hg);
    /* 🚪 문 폭(mm) — 계약 코드의 문 폭을 도면 링크 dw= 로 넘긴다 (2026-12-27 대표 지시 #52414: 도면에 700으로 열리던 문제) */
    add('dw', c.dw);
    add('from', 'admin');
    if (withSel !== false) {
      add('bb', art(sel.ab).label);
      add('sl', sel.fin === 'slat' ? slat(sel.sl).label : slat(sel.sl).label);
      /* blueprint.html 은 몰딩 자동 규칙에서 구 표기(진그레이의 이전 이름)만 블랙으로 본다.
         진그레이(gray_d) 도면 몰딩이 메이플으로 떨어지지 않도록 구 규칙과 같은 조건에서만 mc=블랙을 명시한다. */
      if (art(sel.ab).v === 'gray_d' && !/화이트/.test(slat(sel.sl).label)) add('mc', '블랙');
      add('fl', floor(sel.fl).label);
      add('lf', sel.sf);
      /* 저층 공간 원형 직부등은 도면 링크에 대응 표기가 없어 lm 을 보내지 않는다(COB 로 적지 않음) */
      if (sel.li !== 'slim1') add('lm', sel.li === 'rail_u' ? 'rail_u' : (sel.li === 'rail' ? 'rail' : 'cob'));
      if (sel.lt === '6500') add('lt', '6500');
      var wv = (c.i.win && c.i.win !== 'none') ? c.i.win : sel.win;
      if (wv !== 'none' && wv !== 'casement') { add('ws', wv); add('wc', '1'); add('wn', sel.wp); }
      var pv = (c.i.pr && c.i.pr !== 'none') ? c.i.pr : sel.pr;
      if (pv !== 'none') add('pj', pv);
    }
    return 'blueprint.html' + (p.length ? '?' + p.join('&') : '');
  }
  /* 고객용 클린 도면 링크 (2026-12-27) — blueprint.html 고객 모드(?client=1).
     · embed: care-beta 「도면 · 배치」 미리보기 iframe (embed=1 → 상단바·설정 패널·툴바 숨김)
     · customer/date/site: 도면 표제란의 고객명(가명)·작성일·현장명 (연락처·주소는 넘기지 않는다)
     문 폭(dw)·등급·규격·외고·선택 옵션은 blueprintUrl 과 같은 규칙으로 그대로 넘긴다. */
  function blueprintClientUrl(c0, s0, opts) {
    var c = normalizeContract(c0);
    var sel = normalizeSel(s0 || defaultSel(c), c);
    var o = opts || {};
    var u = blueprintUrl(c, sel, true).replace(/([?&])from=admin/, '$1from=care');
    var p = ['client=1'];
    if (o.embed) p.push('embed=1');
    if (o.customer) p.push('cu=' + encodeURIComponent(String(o.customer).slice(0, 30)));
    if (o.date) p.push('dt=' + encodeURIComponent(String(o.date)));
    if (o.site) p.push('site=' + encodeURIComponent(String(o.site).slice(0, 40)));
    /* 2026-12-30 — 돌아가기 목적지(?back=)를 링크에 싣는다. 새 탭·인앱 브라우저에서도
       blueprint 의 ← 돌아가기 / ✕ 나가기가 빈 about:blank 대신 원래 고객 페이지로 복귀한다. */
    if (o.back) p.push('back=' + encodeURIComponent(String(o.back)));
    return u + (u.indexOf('?') >= 0 ? '&' : '?') + p.join('&');
  }
  function bpWarnings(c0, s0) {
    var c = normalizeContract(c0); var sel = normalizeSel(s0, c); var w = [];
    if (sel.fin !== 'off') w.push('2단 투톤·세로결은 도면이 한 가지 아트보드 색으로만 그립니다(상단 색 기준).');
    if (sel.s2) w.push('라인타공 추가 1면은 도면 라인타공 면 1곳에만 반영됩니다.');
    if (sel.fm) w.push('방염 아트보드 여부는 도면 링크에 자동으로 넘어가지 않습니다.');
    if (sel.win === 'casement') w.push('여닫이창 600×600은 도면 개구부 자동 도해 대상이 아닙니다.');
    if (Number(c.h) < 1980) w.push('높이 ' + c.h + 'mm — blueprint 도면은 1,980 미만을 내부 마감 높이로 보고 Δ(1,980 − 높이)만큼 벽판 상단·아트보드 상단·몰딩·면적·문 위 여유를 자동 절단합니다. 도면에서 문 높이 자동 추천(100 단위)을 확인하세요.');
    if (c.g === 'double' && sel.fv) w.push('바닥 방진·고출력은 도면 자재표에 자동 반영되지 않습니다.');
    var mn = { single: { w: 1500, d: 1800 }, plus: { w: 2000, d: 2000 }, double: { w: 2200, d: 2400 } }[c.g];
    if (mn && (c.w < mn.w || c.d < mn.d)) w.push('3D 미리보기는 이 등급의 최소 규격(' + won(mn.w) + '×' + won(mn.d) + ')으로 치수를 키워 보여줍니다 — 실제 계약 규격(' + won(c.w) + '×' + won(c.d) + ')과 다릅니다.');
    if (!railAllowed(c)) w.push('짧은 변이 2,000mm 미만이라 레일등·레일등 ㄷ자(3면)는 고를 수 없습니다 — COB 매립등 2구가 기본입니다.');
    return w;
  }

  /* 3D 베타 꾸민 상태 링크(?s=) — configurator-beta.js SHARE_FIELDS(43항목·v3)와 같은 순서.
     높이 h 는 ?s= 안에 없으므로 링크에 &h= 로 따로 붙인다(베타의 높이 미리보기 전용). */
  function simShareCode(c0, s0) {
    var c = normalizeContract(c0); var sel = normalizeSel(s0 || defaultSel(c), c);
    var MOLDING_ORDER = ['white', 'maple', 'black'];
    var AB_MOLD = { white: 'white', beige: 'maple', beige_d: 'maple', gray_l: 'white', gray_d: 'black', black: 'black' };
    var SL_MOLD = { white: 'white', whitewash: 'white', maple: 'maple', oak: 'maple', ash: 'maple', walnut: 'black', teak: 'black', dark: 'black' };
    var WIN_ORDER = ['none', '600x800', '1200x800', '800x800', 'double1200', 'casement'];
    var wv = (c.i.win && c.i.win !== 'none') ? c.i.win : sel.win;
    var pv = (c.i.pr && c.i.pr !== 'none') ? c.i.pr : sel.pr;
    var lowC = lowCeiling(c);
    var lv = lowC ? 'cob4000' : (c.i.li ? c.i.li : sel.li);
    var moV = sel.fin === 'slat' ? (SL_MOLD[sel.sl] || 'maple') : (AB_MOLD[sel.ab] || 'maple');
    var sl2V = (sel.fin !== 'slat' && sel.s2) ? sel.sf2 : '';
    var toneIdx = sel.fin === 'art' ? 1 : (sel.fin === 'slat' ? 2 : 0);
    var wIdx = WIN_ORDER.indexOf(wv); if (wIdx < 0) wIdx = 0;
    /* 🚪 문 위치(DOORS: left·center·right) · 경첩(HINGES: right·left) — 계약 확정값 또는 고객 선택 */
    var drS = doorOf(c, sel);
    var doorIdx = ['left', 'center', 'right'].indexOf(drS.da); if (doorIdx < 0) doorIdx = 2;
    var hgIdx = drS.hg === 'left' ? 1 : 0;
    var arr = [
      3,
      c.w, c.d, idx(['ss', 'ssp', 'db'], null, null) < 0 ? ['ss', 'ssp', 'db'].indexOf(grade(c.g).sim) : 0,
      idx(ARTBOARD, 'v', sel.ab), idx(SLAT, 'v', sel.sl), idx(WALL3, 'v', sel.sf),
      sl2V ? 1 + idx(WALL3, 'v', sl2V) : 0,
      MOLDING_ORDER.indexOf(moV) < 0 ? 1 : MOLDING_ORDER.indexOf(moV),
      ['cob4000', 'rail', 'rail_u'].indexOf(lv) < 0 ? 0 : ['cob4000', 'rail', 'rail_u'].indexOf(lv),
      sel.lt === '6500' ? 1 : 0,
      idx(FLOOR, 'v', sel.fl),
      doorIdx, hgIdx,                                     /* 문 위치(좌측 구석·가운데·우측 구석) · 경첩(우·좌) */
      wIdx, idx(WALL3, 'v', sel.wp),
      { none: 0, in: 1, in600: 2 }[pv] || 0,
      sel.fm ? 1 : 0,
      (c.g === 'double' && sel.fv) ? 1 : 0,
      0, 0, 0, 0, 0, 0,                                  /* 운송 수도권 · 룸 어쿠스틱 없음 · 베이스트랩·디퓨저·천장 클라우드 0 */
      2, 0, 0, 0, 175, 0, 0, 0, 0, 0, 0, '',             /* 시점 내부 · 문 닫힘 · 내 공간 체험/캐릭터/악기 기본 */
      0, 0, 3000, 3400,                                  /* 치수 가이드 OFF · 내 방 크기 기본 */
      toneIdx, idx(ARTBOARD, 'v', sel.low), lowC ? 1 : 0   /* 2단 투톤 · 하단 색 · 조명 스위치(저층 공간=중앙등만 ON = 원형 직부등 1구) */
    ];
    return b64uEncode(JSON.stringify(arr));
  }
  function simUrl(c0, s0) {
    var c = normalizeContract(c0);
    /* 문 폭은 공유 코드(?s= · SHARE_FIELDS 43항목) 밖의 별도 파라미터 &dw= 로 넘긴다 — 기존 ?s= 링크 100% 호환 */
    var u = 'configurator-beta.html?s=' + simShareCode(c, s0) + '&dw=' + c.dw;
    /* 표준 외고 정본 2,195 는 파라미터 생략 — 3D 높이 미리보기(특주)로 잡히지 않게. 구 2,280 코드는 명시 전달 */
    if (Number(c.h) !== TONE_EXT_STD) u += '&h=' + c.h + '&view=exterior';
    return u;
  }

  /* ---------------- 사람이 읽는 메모 ---------------- */
  function contractIncludedText(c0) {
    var c = normalizeContract(c0); var parts = [];
    if (c.i.win !== 'none') parts.push('시창 ' + win(c.i.win).label.replace(/^시창\s*/, ''));
    if (c.i.pr !== 'none') parts.push(proj(c.i.pr).label);
    if (c.i.fm) parts.push('방염 아트보드');
    if (c.i.s2) parts.push('라인타공 추가 1면');
    if (c.i.fv) parts.push('바닥 방진·고출력');
    /* 저층 공간 계약에 레일등·COB 가 들어 있어도 실제 시공은 원형 직부등 1구 — COB 를 계약 포함으로 보여 주지 않는다 */
    if (c.i.li && !lowCeiling(c)) parts.push(light(c.i.li).label);
    return parts;
  }
  function contractMemoText(c0, baseUrl) {
    var c = normalizeContract(c0);
    var root = baseUrl ? String(baseUrl).replace(/\/+$/, '') + '/' : '';
    var g = grade(c.g);
    var L = [];
    L.push('[베오방음 계약]');
    L.push('계약번호: ' + c.id);
    L.push('고객명: ' + (c.n || ''));
    L.push('등급·규격: ' + g.label + ' · 가로 ' + won(c.w) + ' × 세로 ' + won(c.d) + ' mm · 높이 ' + won(c.h) + ' mm · 문 폭 ' + won(c.dw) + ' mm');
    L.push('계약 금액: ' + won(c.amt) + '원 (부가세 포함)');
    var depC = (Number(c.dp) > 0) ? Math.min(Number(c.dp), c.amt) : Math.floor(c.amt / 2);
    L.push('계약금: ' + won(depC) + '원 (기본 트림 50% 고정) · 잔금: ' + won(Math.max(0, c.amt - depC)) + '원');
    var inc = contractIncludedText(c);
    if (inc.length) L.push('계약 포함 옵션: ' + inc.join(', '));
    if (c.m) L.push('메모: ' + c.m);
    var drC = lockedDoor(c);
    if (drC) L.push('문 위치: ' + doorText(c, null));
    L.push('입금 확인: ' + (c.dep ? ('확인' + (c.dd ? ' · ' + c.dd : '')) : '미확인'));
    L.push('[도면] ' + root + blueprintUrl(c, null, true));
    L.push('[3D] ' + root + simUrl(c, null));
    return L.join('\n');
  }
  function finalMemoText(c0, s0, baseUrl) {
    var c = normalizeContract(c0); var sel = normalizeSel(s0, c);
    var cal = compute(c, sel);
    var root = baseUrl ? String(baseUrl).replace(/\/+$/, '') + '/' : '';
    var g = grade(c.g);
    var L = [];
    L.push('[베오방음 옵션 확정]');
    L.push('계약번호: ' + c.id + ' · 고객명: ' + (c.n || ''));
    L.push(g.label + ' · 가로 ' + won(c.w) + ' × 세로 ' + won(c.d) + ' × 높이 ' + won(c.h) + ' mm · 문 폭 ' + won(c.dw) + ' mm');
    describe(c, sel).forEach(function (it) { L.push('- ' + it.label + ': ' + it.value); });
    L.push('계약 금액: ' + won(cal.base) + '원');
    cal.lines.forEach(function (l) { L.push('+ ' + l.label + ': ' + won(l.amount) + '원'); });
    cal.pending.forEach(function (p) { L.push('· ' + p.label + ': ' + p.note + ' (금액 별도 안내)'); });
    cal.consult.forEach(function (x) { L.push('· 상담 요청: ' + x.label); });
    var payLn = payRcptLine(sel);
    if (payLn) L.push('결제·증빙: ' + payLn);
    var pdLn = pdLine(sel);
    if (pdLn) L.push('설치 희망: ' + pdLn);
    L.push('옵션 추가(확정 금액): +' + won(cal.add) + '원');
    L.push('최종 금액: ' + won(cal.total) + '원 (부가세 포함' + (cal.pending.length ? ' · 협의 중 항목 별도' : '') + ')');
    L.push('계약금: ' + won(cal.deposit) + '원 (기본 트림 50% 고정 · 옵션 추가금 미포함)');
    L.push('잔금: ' + won(cal.balance) + '원 (총액 − 계약금 · 옵션 추가금 포함)');
    L.push('[도면] ' + root + blueprintUrl(c, sel, true));
    L.push('[3D] ' + root + simUrl(c, sel));
    return L.join('\n');
  }

  var api = {
    VERSION: VERSION,
    ARTBOARD: ARTBOARD, ARTBOARD_UI: ARTBOARD_UI, AB_LEGACY: AB_LEGACY, SLAT: SLAT, TONE_SLAT: TONE_SLAT, FLOOR: FLOOR, WALL3: WALL3,
    slatStock: slatStock, slatStockLabel: slatStockLabel,
    GRADES: GRADES, FINISHES: FINISHES, WINDOWS: WINDOWS, PROJECTS: PROJECTS, LIGHTS: LIGHTS,
    LEDTEMP: LEDTEMP, EXTRAS: EXTRAS, CONSULT: CONSULT,
    LOW_CEIL_MM: LOW_CEIL_MM, SLIM_LIGHT: SLIM_LIGHT, LOW_CEIL_NOTE: LOW_CEIL_NOTE, lowCeiling: lowCeiling,
    PAY_OPTS: PAY_OPTS, RCPT_OPTS: RCPT_OPTS, PAY_LABEL: PAY_LABEL, RCPT_LABEL: RCPT_LABEL,
    payLabel: payLabel, rcptLabel: rcptLabel, cleanRcptNote: cleanRcptNote,
    payRcptLine: payRcptLine, payRcptBadges: payRcptBadges,
    PD_RANKS: PD_RANKS, PD_TIMES: PD_TIMES, PD_TIME_LABEL: PD_TIME_LABEL,
    pdEmpty: pdEmpty, pdNormalize: pdNormalize, pdDateOf: pdDateOf, pdMinDate: pdMinDate, pdShort: pdShort, pdEntries: pdEntries, pdLine: pdLine,
    DOOR_SIDES: DOOR_SIDES, DOOR_ALIGNS: DOOR_ALIGNS, DOOR_HINGES: DOOR_HINGES,
    DOOR_SIDE_LABEL: DOOR_SIDE_LABEL, DOOR_ALIGN_LABEL: DOOR_ALIGN_LABEL, DOOR_HINGE_LABEL: DOOR_HINGE_LABEL,
    art: art, slat: slat, floor: floor, wall: wall, grade: grade, win: win, proj: proj, light: light,
    finish: finish, consult: consult, extra: extra, won: won, today: today,
    lockedDoor: lockedDoor, doorOf: doorOf, doorText: doorText,
    normalizeContract: normalizeContract, normalizeSel: normalizeSel, defaultSel: defaultSel,
    compute: compute, describe: describe, floorvibAmount: floorvibAmount,
    encodeContract: encodeContract, encodeResult: encodeResult, decode: decode, extractCode: extractCode,
    blueprintUrl: blueprintUrl, blueprintClientUrl: blueprintClientUrl, bpWarnings: bpWarnings, simShareCode: simShareCode, simUrl: simUrl,
    faceWidthMm: faceWidthMm, slatPanelCount: slatPanelCount, slatExtraAmount: slatExtraAmount, SLAT_PANEL_PRICE: SLAT_PANEL_PRICE,
    signaturePerimeter: signaturePerimeter, signaturePrice: signaturePrice, signatureTiers: signatureTiers,
    SIG_BASE_MM: SIG_BASE_MM, SIG_BASE_PRICE: SIG_BASE_PRICE, SIG_STEP_MM: SIG_STEP_MM, SIG_STEP_PRICE: SIG_STEP_PRICE,
    railAllowed: railAllowed, railUAllowed: railUAllowed,
    PRESETS: PRESETS, presetOf: presetOf, presetOn: presetOn,
    TONE_WALL_STD: TONE_WALL_STD, TONE_STD_LOW: TONE_STD_LOW, TONE_STD_HIGH: TONE_STD_HIGH, TONE_LOW_FIXED: TONE_LOW_FIXED, TONE_H_DROP: TONE_H_DROP, TONE_EXT_STD: TONE_EXT_STD,
    toneSplitOf: toneSplitOf, toneSplit: toneSplit, toneSplitText: toneSplitText,
    artSplitOf: artSplitOf, artSplit: artSplit, artSplitText: artSplitText,
    contractIncludedText: contractIncludedText, contractMemoText: contractMemoText, finalMemoText: finalMemoText
  };
  root.BEOOption = api;
})(typeof window !== 'undefined' ? window : this);
