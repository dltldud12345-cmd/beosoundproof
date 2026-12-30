/* 베오방음 고객케어 올인원 — 전용 3D 미리보기 · 옵션 선택 모듈 (2026-12-27)
   ---------------------------------------------------------------------------
   · care-beta.html 의 「제작 옵션」 섹션 전용. 카탈로그·단가·금액 계산·링크 규격은
     assets/option-select.js (window.BEOOption) 하나만 본다(options.html 과 같은 정본).
   · 3D 는 configurator-beta.html?embed=1&exact=1&view=cut&s=… 를 iframe 으로 한 번만 불러오고
     옵션을 바꿀 때마다 postMessage(beo:apply-option) 로 즉시 반영한다(새로고침 0).
   · 2026-12-27: 마지막 「STEP 04 · 결제 · 증빙 방법」 — 계좌입금/카드결제(페이히어 결제 링크),
     계좌입금일 때만 증빙(세금계산서/현금영수증/미발행)이 부드럽게 펼쳐진다.
     선택은 결과 코드(?r=)의 s.pay · s.rcpt · s.rcptNote 로 전달된다(DB 스키마 변경 0).
   · 상태
       - edit   : 내부 분위기·옵션 고르기 + 결제·증빙 + 하단 고정 바 「이대로 제작 요청!」 + 확인 시트
       - result : 제작 요청 완료 — 고른 옵션 요약 · 금액 · 선택 반영 3D · 「선택 수정하기」
   · 저장(브라우저 로컬에만)
       - beo-opt-sel-v1:<계약번호>          고르는 중인 선택(options.html 과 같은 키)
       - beo-care-allin-done-v1:<계약번호>  제작 요청 결과 코드(?r= 와 같은 코드)
*/
(function (root) {
  'use strict';
  var O = root.BEOOption;

  /* ---------------- 공통 ---------------- */
  function esc(v){
    return String(v == null ? '' : v).replace(/[&<>"']/g, function(c){
      return ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' })[c];
    });
  }
  function won(n){ return O.won(n) + '원'; }
  function otherFace(f){ return ['left','back','right'].filter(function(x){ return x !== f; })[0]; }
  function selKey(c){ return 'beo-opt-sel-v1:' + c.id; }
  function doneKey(c){ return 'beo-care-allin-done-v1:' + c.id; }
  function sameDeal(a, b){
    return !!(a && b && a.id === b.id && a.amt === b.amt && a.w === b.w && a.d === b.d && a.h === b.h && a.g === b.g);
  }

  /* ---------------- 아이콘 (인라인 SVG · currentColor) ---------------- */
  var ICON_CHECK = '<svg viewBox="0 0 12 12" fill="none" aria-hidden="true"><path d="M2.4 6.3l2.4 2.4 4.8-5.2" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  var SV = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
  function faceIcon(side){
    var x = side === 'left' ? 2 : (side === 'back' ? 9 : 16);
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.4" fill="none" stroke="currentColor" stroke-width="1.5"/><rect x="' + x + '" y="4" width="6" height="16" fill="currentColor" opacity=".9"/></svg>';
  }
  var FACE_ICON = { left: faceIcon('left'), back: faceIcon('back'), right: faceIcon('right') };

  function winIcon(v){
    if (v === 'none') return '<svg ' + SV + '><rect x="4.5" y="4.5" width="15" height="15" rx="2"/><path d="M7 17L17 7"/></svg>';
    if (v === '600x800') return '<svg ' + SV + '><rect x="7.5" y="3" width="9" height="18" rx="1.6"/><path d="M12 3v18"/></svg>';
    if (v === '800x800') return '<svg ' + SV + '><rect x="4.5" y="4.5" width="15" height="15" rx="1.6"/><path d="M12 4.5v15M4.5 12h15"/></svg>';
    if (v === '1200x800') return '<svg ' + SV + '><rect x="2.5" y="5.5" width="19" height="13" rx="1.6"/><path d="M12 5.5v13"/></svg>';
    if (v === 'double1200') return '<svg ' + SV + '><rect x="2.5" y="5.5" width="19" height="13" rx="1.6"/><rect x="5" y="8" width="14" height="8" rx=".8"/><path d="M12 5.5v13"/></svg>';
    return '<svg ' + SV + '><rect x="5" y="4.5" width="14" height="14" rx="1.6"/><path d="M5 18.5L19 4.5"/><path d="M5 15.5v3h14v-3"/></svg>';
  }
  var ICON_PROJ_NONE = '<svg ' + SV + '><path d="M3 6h18"/><rect x="7" y="9" width="10" height="8" rx="1.2"/><path d="M8 8L16 18"/></svg>';
  var ICON_PROJ_IN = '<svg ' + SV + '><path d="M3 6h18"/><rect x="5" y="9" width="14" height="7" rx="1.2"/><path d="M12 3v3M10 4.5L12 3l2 1.5"/></svg>';
  var ICON_PROJ_600 = '<svg ' + SV + '><path d="M3 6h18"/><rect x="8" y="9" width="8" height="8" rx="1.2"/><path d="M12 3v4M10 4.5L12 3l2 1.5"/></svg>';
  var ICON_LIGHT_COB = '<svg ' + SV + '><circle cx="8" cy="13" r="2.8"/><circle cx="16" cy="13" r="2.8"/><path d="M12 4v3M7 6l1.2 1.4M17 6l-1.2 1.4"/></svg>';
  var ICON_LIGHT_RAIL = '<svg ' + SV + '><path d="M3 7h18"/><circle cx="7" cy="13" r="2"/><circle cx="12" cy="13" r="2"/><circle cx="17" cy="13" r="2"/></svg>';
  var ICON_LIGHT_U = '<svg ' + SV + '><path d="M5 18V7h14v11"/><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="7" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>';
  var ICON_LIGHT_SLIM = '<svg ' + SV + '><circle cx="12" cy="12" r="4.2"/><path d="M12 4.6v1.4M12 18v1.4M4.6 12H6M18 12h1.4M6.8 6.8l1 1M16.2 16.2l1 1M17.2 6.8l-1 1M7.8 16.2l-1 1"/></svg>';
  var ICON_SUN = '<svg ' + SV + '><circle cx="12" cy="12" r="3.6"/><path d="M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M18.4 5.6l-1.6 1.6M7.2 16.8l-1.6 1.6"/></svg>';
  var ICON_COOL = '<svg ' + SV + '><path d="M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9"/><path d="M12 6l-2-1.6M12 6l2-1.6M12 18l-2 1.6M12 18l2 1.6"/></svg>';
  var ICON_FLAME = '<svg ' + SV + '><path d="M12 3c1 3 4.5 4.5 4.5 9a4.5 4.5 0 0 1-9 0c0-2 1-3.4 2-4.5.4 1.4 1.2 2 2 2.2C11.3 7.5 10.8 5 12 3z"/></svg>';
  var ICON_VIB = '<svg ' + SV + '><path d="M3 9c1.8-2.6 3.6-2.6 5.4 0s3.6 2.6 5.4 0 3.6-2.6 5.4 0"/><path d="M3 15c1.8-2.6 3.6-2.6 5.4 0s3.6 2.6 5.4 0 3.6-2.6 5.4 0"/></svg>';
  var ICON_DOOR = '<svg ' + SV + '><rect x="6" y="3.5" width="12" height="17" rx="1.6"/><circle cx="15" cy="12.5" r="1"/><path d="M6 20.5h12"/></svg>';
  var ICON_AIR = '<svg ' + SV + '><path d="M3 9h10a2.6 2.6 0 1 0-2.6-2.6"/><path d="M3 14h12.5a2.6 2.6 0 1 1-2.6 2.6"/><path d="M5 19h6"/></svg>';
  var ICON_LAYERS = '<svg ' + SV + '><path d="M4 8l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 16l8 4 8-4"/></svg>';
  var ICON_PEN = '<svg ' + SV + '><path d="M4 20l1-4.5L16.5 4a1.8 1.8 0 0 1 2.5 0l1 1a1.8 1.8 0 0 1 0 2.5L8.5 19 4 20z"/><path d="M14.5 6l3.5 3.5"/></svg>';
  var ICON_BANK = '<svg ' + SV + '><path d="M3 10h18"/><path d="M5 10v8M9.5 10v8M14.5 10v8M19 10v8"/><path d="M3 18h18M12 4l9 4H3l9-4z"/></svg>';
  var ICON_CARD = '<svg ' + SV + '><rect x="3" y="5.5" width="18" height="13" rx="2.2"/><path d="M3 9.5h18"/><path d="M6.5 14.5h4"/></svg>';
  var FIN_ICON = {
    off: '<svg viewBox="0 0 36 36" aria-hidden="true"><rect x="4" y="4" width="28" height="28" rx="6" fill="#DCC8A4" stroke="#C9B48F"/><rect x="4" y="4" width="28" height="28" rx="6" fill="none" stroke="rgba(21,18,13,.14)"/></svg>',
    art: '<svg viewBox="0 0 36 36" aria-hidden="true"><rect x="4" y="4" width="28" height="13" rx="5" fill="#DCC8A4"/><rect x="4" y="19" width="28" height="13" rx="5" fill="#C3C0B8"/><rect x="4" y="4" width="28" height="28" rx="6" fill="none" stroke="rgba(21,18,13,.14)"/></svg>',
    slat: '<svg viewBox="0 0 36 36" aria-hidden="true"><rect x="4" y="4" width="28" height="12" rx="5" fill="#DCC8A4"/><rect x="4" y="18" width="28" height="14" rx="5" fill="#CBB594"/><g stroke="#8C6E44" stroke-width="1.3"><path d="M9 19v13M14 19v13M19 19v13M24 19v13M29 19v13"/></g><rect x="4" y="4" width="28" height="28" rx="6" fill="none" stroke="rgba(21,18,13,.14)"/></svg>'
  };

  /* ---------------- 원탭 추천 분위기 — option-select.js PRESETS 정본 (2026-12-28 #53334 · 12종: 스탠다드 4 · 투톤 4 · 시그니처 4) ---------------- */
  var MOOD_PRESETS = O.PRESETS;
  var LEDTEMP_NOTE = '실제 현장 조명은 모바일 화면 밝기 설정에 따라 미세하게 다르게 보일 수 있어요.';
  var LEDTEMP_SUB = { '4000': '따뜻하고 아늑한 톤 · 기본', '6500': '맑고 선명한 작업 톤' };
  var MOLD_AB = { white:'#F3EFE6', beige:'#D9C09A', beige_d:'#D9C09A', gray_l:'#F3EFE6', gray_d:'#2F3236', black:'#2F3236' };
  var MOLD_SL = { white:'#F3EFE6', whitewash:'#F3EFE6', maple:'#D9C09A', oak:'#D9C09A', ash:'#D9C09A', walnut:'#2F3236', teak:'#2F3236', dark:'#2F3236' };
  /* 2026-12-28 대표 확정(#53746 · #53755) — STEP 01 기본 스타일(트림)은 맨 먼저 · 문구는 option-select.js FINISHES 정본 */
  /* 2026-12-28 인앱 슬림(#54457) — 01/02 부제가 둘 다 「포인트 1면 라인타공 기본」으로 같아 헷갈리던 것을 트림 특징으로 구분.
     단가는 option-select.js 정본 그대로(01·02 기본 포함 +0원 · 03 시그니처 +120,000원 유지) */
  var FIN_CARDS = [
    { v:'off',  name:'01 스탠다드', sub:'통 아트보드\n포인트 1면 라인타공' },
    { v:'art',  name:'02 투톤',     sub:'상·하 반반 아트보드\n배색' },
    { v:'slat', name:'03 시그니처', sub:'하단 세로결 800\n+ 상단 아트보드 1,200' }
  ];
  /* 03 시그니처 카드 부제 — 실제 벽체 판재 분할(표준 800/1,200 · 저층 1,000/600)을 그대로 쓴다 */
  function finCardSub(f, c){
    if (f.v !== 'slat') return f.sub;
    var ts = O.toneSplit(c);
    return '하단 세로결 ' + O.won(ts.low) + '\n+ 상단 아트보드 ' + O.won(ts.high);
  }
  /* 추천 조합 부제 — 03 시그니처 4종은 실제 벽체 판재 분할을 따른다 */
  function presetSubText(p, c){
    if (!p || !p.set || p.set.fin !== 'slat') return p ? p.sub : '';
    var ts = O.toneSplit(c);
    return '하단 세로결 ' + O.won(ts.low) + ' + 상단 아트보드 ' + O.won(ts.high);
  }

  /* ---------------- 저장값 복원 (고르는 중 선택 · 제작 요청 결과 코드) ---------------- */
  function restore(c0){
    var c = O.normalizeContract(c0);
    var out = { sel: null, code: '', at: '', mode: 'edit' };
    try {
      var done = JSON.parse(localStorage.getItem(doneKey(c)) || 'null');
      if (done && done.code){
        var dec = O.decode(done.code);
        if (dec && dec.kind === 'result' && sameDeal(dec.contract, c)){
          out.code = done.code; out.at = dec.at || done.at || ''; out.sel = dec.sel; out.mode = 'result';
          return out;
        }
      }
    } catch (e){}
    try {
      var raw = JSON.parse(localStorage.getItem(selKey(c)) || 'null');
      if (raw && raw.sel) out.sel = O.normalizeSel(raw.sel, c);
    } catch (e){}
    return out;
  }

  /* =========================================================================
     create(opts)
       opts.el        모듈을 붙일 컨테이너(빈 요소)
       opts.contract  계약(?c= 코드를 decode 한 contract)
       opts.sel       시작 선택(없으면 저장값·기본값)
       opts.mode      'edit' | 'result'
       opts.resultAt  결과 완료 날짜(YYYY-MM-DD)
       opts.token     케어 토큰(있으면 결과 링크가 ?token=…&r=… 형태)
       opts.onModeChange(mode, sel, at)  모드가 바뀔 때 알림(타임라인 갱신용)
       opts.onRequested(code)            문자/복사로 결과를 전달했을 때 알림
     ========================================================================= */
  function create(opts){
    var el = opts.el;
    if (!el) throw new Error('BEOCareAllIn: el 이 필요합니다');
    if (!O) throw new Error('BEOCareAllIn: option-select.js(BEOOption)가 먼저 필요합니다');

    var contract = O.normalizeContract(opts.contract);
    var token = String(opts.token || '');
    var mode = opts.mode === 'result' ? 'result' : 'edit';
    var resultAt = opts.resultAt || '';
    var sel = O.normalizeSel(opts.sel || O.defaultSel(contract), contract);
    /* 계약금 입금 완료(dep:1) 고객 — 계약 단계에서 결제가 이미 끝났으므로 STEP 04 결제 방법·증빙 선택 UI 는 숨기고
       잔금 합산 안내 1줄만 보여 준다 (2026-12-28 대표 선택 · ⭐ 9.6점). dep:0(입금 전) 흐름은 기존 그대로. */
    function depPaidOn(){ return !!(contract && contract.dep === 1); }
    /* 결제 방법 — 고르는 화면은 계좌입금을 기본으로 (pay 가 없던 구형 결과 링크는 그대로 '' 유지). dep:1 은 결제 선택 UI 가 없다 */
    if (mode === 'edit' && !sel.pay && !depPaidOn()) sel.pay = 'bank';
    var rcptMemo = { rcpt: sel.rcpt || '', rcptNote: sel.rcptNote || '' };
    function payLineText(){ return depPaidOn() ? '' : O.payRcptLine(sel); }
    /* 잔금 합산 안내 1줄 — 추가금 > 0 이면 잔금 합산 문구, 0원이면 잔금 금액만 깔끔하게 */
    function paidBalanceNote(cal){
      var add = cal ? (Number(cal.add) || 0) : 0;
      if (add > 0) return '옵션 추가금은 잔금에 합산됩니다 (카드·할부 요청 가능)';
      var baseAmt = Number(contract.amt) || 0;
      var dep = (Number(contract.dp) > 0) ? Number(contract.dp) : Math.floor(baseAmt / 2);
      var bal = Math.max(0, (cal ? Number(cal.total) : baseAmt) - dep);
      return '잔금 ' + O.won(bal) + '원 · 추가금 없음';
    }
    function paidNoteHtml(cal){
      if (!depPaidOn()) return '';
      return '<section class="aic aipaid" id="aiPaidNote" aria-label="잔금 안내">'
        + '<p class="aipaid-line">' + esc(paidBalanceNote(cal)) + '</p>'
        + '</section>';
    }
    var memoOpen = null;
    /* 2026-12-28 설치 희망일 1~3순위 — admin.html 에서 [설치일] 이 이미 확정된 고객은 입력 폼 대신 확정 배지를 보여 준다 */
    var PD_MIN_DAYS = 1;   /* 오늘 이후(내일부터) 날짜만 선택 — 과거 선택 방지 */
    var installDate = /^\d{4}-\d{2}-\d{2}$/.test(String(opts.installDate || '')) ? String(opts.installDate) : '';
    var installTime = String(opts.installTime || '').trim().slice(0, 12);
    var datesLocked = !!installDate;
    /* 2026-12-28 — 3D 기본 메인 + 2D 보조(도면) 탭: 링크를 열자마자 3D 가 첫 화면에 바로 뜬다 */
    var pv = { mode: '3d', ready: false, iframe: null, timer: 0, slow: false, applied: null };
    var toastTimer = 0;

    el.innerHTML =
      '<div class="ai">'
      + '<section class="aic aipvcard" id="aiPv" aria-label="선택 조합 실시간 미리보기">'
      + '<div class="aipv-head"><span class="aiceyebrow">LIVE PREVIEW</span><span class="aipv-mood" id="aiPvMood"></span>'
      + '<div class="aipv-seg" id="aiPvSeg" data-mode="3d" role="group" aria-label="미리보기 방식">'
      + '<button type="button" class="aipv-segb" data-pv="3d" aria-pressed="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg><span class="aipv-seg-l">3D 미리보기</span><span class="aipv-seg-s">3D</span></button>'
      + '<button type="button" class="aipv-segb" data-pv="2d" aria-pressed="false"><span class="aipv-seg-l">2D 도면</span><span class="aipv-seg-s">2D</span></button>'
      + '</div></div>'
      + '<p class="aipv-for" id="aiPvFor"></p>'
      + '<div class="aipv-stage" id="aiPvStage">'
      + '<div id="aiPv2d"><div class="aipv-wrap" id="aiPvWrap"></div></div>'
      + '<div class="aipv-3d" id="aiPv3d" hidden>'
      /* 3D 준비 전(2~4초)에는 뒤에 깔린 2D SVG 포스터가 그대로 보이고, 로딩 표시는 하단 반투명 칩으로만 */
      + '<div class="aipv-load" id="aiPv3dLoad" role="status">'
      + '<span class="aipv-ring" aria-hidden="true"></span>'
      + '<p>전용 3D 설계도를 불러오는 중…</p>'
      + '</div>'
      + '<button type="button" class="aipv-gate" id="aiPvGate" data-pvact="live" aria-label="3D로 돌려 보기 — 손가락으로 회전·확대">'
      + '<b><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 0 1 13.7-5.6"/><path d="M18 3v4h-4"/><path d="M20 12a8 8 0 0 1-13.7 5.6"/><path d="M6 21v-4h4"/></svg>탭해서 3D로 돌려 보기</b>'
      + '<small>손가락으로 돌리고 두 손가락으로 확대·축소 · 3D 조작 중에만 페이지가 고정됩니다</small>'
      + '</button>'
      + '<div class="aipv-livebar" id="aiPvLivebar">'
      + '<button type="button" class="aipv-chipbtn" data-pvact="full" aria-label="3D 크게 보기 — 전체 화면">⤢ 크게 보기</button>'
      + '</div>'
      + '<button type="button" class="aipv-fullclose" id="aiPvFullClose" data-pvact="fulloff" aria-label="전체 화면 닫기">✕ 닫기</button>'
      + '<p class="aipv-fullhint" aria-hidden="true">두 손가락으로 확대·축소 · 한 손가락으로 회전</p>'
      + '</div>'
      + '</div>'
      /* 2026-12-28 — 3D 카드 하단 원탭 [스크롤 / 3D 조작] 토글 (iOS Safari 스크롤 전파 잠금) */
      + '<div class="aipv-toggle" id="aiPvToggle" role="group" aria-label="3D 화면 조작 방식" hidden>'
      + '<button type="button" class="aipv-tgbtn" data-pvact="liveoff" aria-pressed="true">↕ 페이지 스크롤</button>'
      + '<button type="button" class="aipv-tgbtn" data-pvact="live" aria-pressed="false">⟳ 3D 조작</button>'
      + '</div>'
      + '<div class="aipv-chips" id="aiPvChips"></div>'
      + '<p class="aipv-hint" id="aiPvHint" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 0 1 13.7-5.6"/><path d="M18 3v4h-4"/><path d="M20 12a8 8 0 0 1-13.7 5.6"/><path d="M6 21v-4h4"/></svg><span>3D 박스를 탭하거나 ⟳ 3D 조작을 누르면 손가락으로 돌리고 두 손가락으로 확대·축소할 수 있어요. ↕ 페이지 스크롤을 누르면 다시 스크롤됩니다.</span></p>'
      + '</section>'
      + '<div id="aiBody"></div>'
      + '</div>'
      + '<div class="aibar" id="aiBar" hidden>'
      + '<div class="aibar-in">'
      + '<div class="aibar-sum"><span class="aibar-combo" id="aiBarCombo"></span>'
      + '<span class="aibar-num"><span class="aibar-l1" id="aiBarL1"></span><span class="aibar-l2" id="aiBarL2"></span></span></div>'
      + '<button type="button" class="aibtn gold aibar-cta" id="aiBtnDone" data-act="openSheet">이대로 제작 요청!</button>'
      + '</div>'
      + '</div>'
      + '<div class="aisheet" id="aiSheet" hidden>'
      + '<div class="aisheet-in" id="aiSheetIn" role="dialog" aria-modal="true" aria-labelledby="aiSheetTitle"></div>'
      + '</div>'
      + '<div class="aitoast" id="aiToast" role="status" aria-live="polite"></div>';

    function $(id){ return el.querySelector('#' + id); }
    var body = $('aiBody'), bar = $('aiBar'), sheet = $('aiSheet'), sheetIn = $('aiSheetIn'), toastEl = $('aiToast');
    var aiRoot = el.querySelector('.ai'), pvCard = $('aiPv');

    function toast(msg){
      if (!toastEl) return;
      toastEl.textContent = msg;
      toastEl.classList.add('on');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(function(){ toastEl.classList.remove('on'); }, 2200);
    }
    function fallbackCopy(text){
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        return ok;
      } catch (e){ return false; }
    }
    function copyText(text, doneMsg){
      var ok = function(){ toast(doneMsg || '복사했습니다'); };
      if (navigator.clipboard && navigator.clipboard.writeText){
        navigator.clipboard.writeText(text).then(ok, function(){ if (fallbackCopy(text)) ok(); });
      } else if (fallbackCopy(text)) ok();
    }

    /* ---------- 문자 전달 피드백 (2026-12-28) — iOS 카톡 인앱 등에서 sms: 가 안 열려도 접수 상태를 분명히 ----------
       버튼을 누르는 순간 ① 선택 요약을 동기 복사(execCommand) + 가능하면 클립보드 API ② 버튼 라벨을
       「✓ 복사됨 · 문자 앱 여는 중…」으로 바꾸고 ③ 안내 배너(다시 복사 · 카톡으로 보내기 안내 010-3001-5906)를 띄운다.
       sms: 링크는 그대로 살리기 위해 preventDefault 하지 않는다. */
    function copyPlain(text){
      var ok = false;
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
        document.body.appendChild(ta);
        ta.focus(); ta.select();
        try { ta.setSelectionRange(0, text.length); } catch (e){}
        ok = document.execCommand('copy');
        document.body.removeChild(ta);
      } catch (e){ ok = false; }
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).catch(function(){});
      } catch (e){}
      return ok;
    }
    function smsFeedbackHtml(){
      /* 2026-12-29 — sms: 는 대체 경로. 전송 전에는 요청 완료로 표시하지 않고, 문자를 보낸 뒤 「문자를 보냈어요」로 직접 확인한다 */
      var sentBtn = (mode === 'result') ? '' : '<button type="button" class="sms-fb-btn ghost" data-act="smsSent">문자를 보냈어요</button>';
      return '<p class="sms-fb-h"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg><span>문자 앱을 열고 선택 내용을 복사했어요!</span></p>'
        + '<p>아직 전송 전이에요 — 문자 앱에서 <b>[전송]</b>을 눌러 주세요. 카톡 인앱에서 안 열리면 아래 <b>[선택 내용 복사]</b> 눌러 카톡에 그대로 붙여 넣어 주세요.</p>'
        + '<div class="sms-fb-acts">'
        + '<button type="button" class="sms-fb-btn" data-sms-copy="1">선택 내용 다시 복사</button>'
        + '<a class="sms-fb-btn ghost" href="https://pf.kakao.com/_xgjLvX" target="_blank" rel="noopener">카톡으로 보내기 안내 · <span class="sms-fb-tel">010-3001-5906</span></a>'
        + sentBtn
        + '</div>';
    }
    function smsFeedback(btn, text){
      var copied = copyPlain(text);
      var host = btn.parentNode;
      if (!host) return copied;
      var box = host.querySelector('.sms-fb');
      if (!box){
        box = document.createElement('div');
        box.className = 'sms-fb'; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'assertive');
        host.insertBefore(box, btn.nextSibling);
      }
      box.innerHTML = smsFeedbackHtml();
      box.hidden = false;
      btn.textContent = copied ? '✓ 복사됨 · 문자 앱 여는 중…' : '문자 앱 여는 중… · 아래에서 다시 복사';
      btn.classList.add('is-sent');
      return copied;
    }

    function saveSel(){
      try { localStorage.setItem(selKey(contract), JSON.stringify({ sel: sel, at: Date.now() })); } catch (e){}
    }
    function clearDone(){
      try { localStorage.removeItem(doneKey(contract)); } catch (e){}
    }
    function markRequested(){
      var code = O.encodeResult(contract, sel);
      try { localStorage.setItem(doneKey(contract), JSON.stringify({ code: code, at: O.today() })); } catch (e){}
      if (opts.onRequested){ try { opts.onRequested(code); } catch (e){} }
    }

    /* ---------- 🛠 제작 요청 원탭 접수 (2026-12-29) — 문자 앱 대신 care_inquiry_submit 시스템 접수 ----------
       · 카드 결제 요청(care-beta.html submitCardReq)과 같은 기존 RPC public.care_inquiry_submit(p_token, p_phone4, p_message) 재사용
         (supabase/05-care-token.sql — 새 API·DB 컬럼 0)
       · 접수 성공 뒤에만 markRequested() — 문자 전송 전에 「제작 요청 완료」로 기록되던 어긋남을 없앤다
       · sms: 문자 앱은 대체 경로로 남기고, 결과 링크 복사 폴백도 그대로 둔다
       · 같은 선택으로 이미 접수한 건은 localStorage 기록과 비교해 중복 접수를 막는다 */
    var CARE_RPC = { url: "https://jbqilpvxdzizumjvzgvm.supabase.co", key: "sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" };   /* care-beta.html 과 같은 공개(publishable) 키 */
    var REQ = { busy: false };
    function careRpc(name, body){
      return fetch(CARE_RPC.url + "/rest/v1/rpc/" + name, {
        method: "POST",
        headers: { "apikey": CARE_RPC.key, "Authorization": "Bearer " + CARE_RPC.key, "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
        cache: "no-store"
      }).then(function(res){
        return res.text().then(function(t){
          var d = null;
          try { d = t ? JSON.parse(t) : null; } catch (e){ d = null; }
          if (!res.ok){
            if (d && String(d.code || "").indexOf("PGRST202") >= 0) throw new Error("not_ready");
            throw new Error((d && (d.message || d.error)) || ("http_" + res.status));
          }
          if (!d) throw new Error("bad_response");
          return d;
        });
      });
    }
    function reqPhone4(){
      try { return sessionStorage.getItem("beo-care-p4:" + token.slice(0, 10)) || ""; } catch (e){ return ""; }
    }
    function reqKey(){ return "beo-care-req-v1:" + (token ? token.slice(0, 10) : "pv") + ":" + String(contract.id || ""); }
    function reqSaved(){
      try {
        var o = JSON.parse(localStorage.getItem(reqKey()) || "null");
        return (o && o.sig && o.sig === JSON.stringify(sel)) ? o : null;
      } catch (e){ return null; }
    }
    function reqSave(rec){ try { localStorage.setItem(reqKey(), JSON.stringify(rec)); } catch (e){} }
    function reqAtText(iso){
      if (!iso) return "";
      var d = new Date(iso); if (isNaN(d.getTime())) return "";
      var k = new Date(d.getTime() + 9 * 3600 * 1000);
      var p2 = function(n){ return (n < 10 ? "0" : "") + n; };
      return k.getUTCFullYear() + ". " + (k.getUTCMonth() + 1) + ". " + k.getUTCDate() + ". " + p2(k.getUTCHours()) + ":" + p2(k.getUTCMinutes());
    }
    function reqMessage(cal){
      var payS = payOfCal(cal);
      var L = [];
      L.push("[제작 요청]");
      L.push("계약번호: " + (contract.id || "-"));
      L.push("고객명: " + (contract.n || "고객"));
      L.push("최종 금액: " + won(cal.total) + " (부가세 포함" + (cal.pending.length ? ", 협의 중 항목 별도" : "") + ")");
      L.push("계약금: " + won(payS.deposit) + " (기본 트림 50% 고정) · 잔금: " + won(payS.balance) + " (옵션 추가금 반영)");
      var payLine = payLineText();
      if (payLine) L.push("결제·증빙: " + payLine);
      if (depPaidOn()) L.push("잔금 안내: " + paidBalanceNote(cal));
      if (datesLocked){
        L.push("확정 설치일: " + pdFmtInstall() + (installTime ? " " + installTime : ""));
      } else {
        var pdLn = O.pdLine(sel);
        if (pdLn) L.push("설치 희망: " + pdLn);
      }
      var rq = String(sel.rq || "").trim();
      if (rq) L.push("요청 메모: " + rq);
      var link = resultUrl();
      if ((L.join("\n").length + 1 + ("선택 링크: " + link).length) > 2000) link = resultUrlNoRq();   /* RPC 상한 2,000자 — 링크가 길면 요청 메모를 뺀 링크 */
      L.push("선택 링크: " + link);
      return L.join("\n").slice(0, 2000);
    }
    function reqBtnHtml(){
      if (reqSaved()){
        return '<button type="button" class="aibtn done fluid" data-act="reqSubmit">✓ 제작 요청 접수 완료 · 다시 보기</button>';
      }
      return '<button type="button" class="aibtn gold fluid" data-act="reqSubmit"' + (REQ.busy ? ' disabled' : '') + '>' + (REQ.busy ? '접수 중…' : '제작 요청 접수하기') + '</button>';
    }
    function reqBoxEl(btn){
      var host = btn && btn.parentNode; if (!host) return null;
      var box = host.querySelector('.sms-fb');
      if (!box){
        box = document.createElement('div');
        box.className = 'sms-fb req-fb'; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'assertive');
        host.insertBefore(box, btn.nextSibling);
      } else box.classList.add('req-fb');
      box.hidden = false;
      return box;
    }
    function reqOkHtml(rec, again){
      var at = reqAtText(rec && rec.at);
      return '<p class="sms-fb-h"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg><span>'
        + (again ? '이미 제작 요청이 접수되어 있습니다' : '제작 요청이 접수되었습니다!') + '</span></p>'
        + '<p>' + (again
            ? '이미 접수된 제작 요청입니다. 문자를 다시 보내지 않으셔도 대표님께 전달되어 있습니다.'
            : '문자를 보내지 않으셔도 대표님께 바로 전달되었습니다. 확인 후 안내드립니다.')
        + (at ? ' · 접수 시각 <b>' + esc(at) + '</b>' : '') + '</p>';
    }
    function reqErrHtml(err){
      var tel = ' 급하시면 <a href="tel:01030015906">010-3001-5906</a>으로 연락 주세요.';
      if (err === 'too_many') return '<p class="sms-fb-h"><span>잠시 뒤 다시 시도해 주세요</span></p><p>요청이 잠시 많아 지금은 접수되지 않았습니다.' + tel + '</p>';
      if (err === 'need_phone4' || err === 'bad_phone4') return '<p class="sms-fb-h"><span>전화번호 뒤 4자리 확인이 필요합니다</span></p><p>페이지를 새로고침한 뒤 다시 시도해 주세요.' + tel + '</p>';
      if (err === 'invalid_token' || err === 'not_found') return '<p class="sms-fb-h"><span>링크를 확인할 수 없습니다</span></p><p>대표님께 <a href="tel:01030015906">010-3001-5906</a>으로 연락 주세요. 아래 문자로 보내기도 그대로 쓰실 수 있습니다.</p>';
      return '<p class="sms-fb-h"><span>접수하지 못했습니다</span></p><p>잠시 뒤 다시 시도해 주세요.' + tel + '</p>';
    }
    function reqSetBusy(btn, on){
      REQ.busy = !!on;
      if (!btn) return;
      btn.disabled = !!on;
      btn.textContent = on ? '접수 중…' : '제작 요청 접수하기';
    }
    function reqSubmit(btn, inSheet){
      if (inSheet){
        var miss = confUnchecked();
        if (miss.length){ confWarn(miss); return; }
      }
      var saved = reqSaved();
      if (saved){
        var bxS = reqBoxEl(btn);
        if (bxS) bxS.innerHTML = reqOkHtml(saved, true);
        return;
      }
      if (REQ.busy) return;
      var msg = reqMessage(O.compute(contract, sel));
      reqSetBusy(btn, true);
      var p;
      if (!token){
        /* 미리보기(?c= 만 있는 예시 링크) — 실제 DB 접수 없이 같은 완료 안내 */
        p = new Promise(function(res){ setTimeout(function(){ res({ ok: true, id: "preview", at: new Date().toISOString() }); }, 420); });
      } else {
        p = careRpc("care_inquiry_submit", { p_token: token, p_phone4: reqPhone4() || null, p_message: msg });
      }
      p.then(function(d){
        if (!d || d.ok !== true){
          reqSetBusy(btn, false);
          var bxE = reqBoxEl(btn);
          if (bxE) bxE.innerHTML = reqErrHtml(d && d.error);
          toast("제작 요청을 접수하지 못했습니다");
          return;
        }
        var at = d.at || new Date().toISOString();
        reqSave({ sig: JSON.stringify(sel), at: at, id: d.id || "" });
        markRequested();
        reqSetBusy(btn, false);
        btn.classList.remove('gold'); btn.classList.add('done');
        btn.innerHTML = '✓ 제작 요청 접수 완료 · 다시 보기';
        var bx = reqBoxEl(btn);
        if (bx) bx.innerHTML = reqOkHtml({ at: at }, false);
        if (sheet && !sheet.hidden && sheetIn.contains(btn)){
          var ttl = $('aiSheetTitle'); if (ttl) ttl.textContent = "제작 요청이 접수되었습니다";
        }
        /* 결과 화면(「제작 요청 완료」)으로 전환 — 시트를 닫으면 바로 보인다 */
        if (mode !== 'result'){
          mode = 'result';
          render();
          if (opts.onModeChange){ try { opts.onModeChange('result', sel, O.today()); } catch (e){} }
        }
      }).catch(function(){
        reqSetBusy(btn, false);
        var bxN = reqBoxEl(btn);
        if (bxN) bxN.innerHTML = reqErrHtml("network");
        toast("제작 요청을 접수하지 못했습니다");
      });
    }

    /* ---------------- 2D 미리보기 SVG (options.html 과 같은 그림) ---------------- */
    function pts(arr){ return arr.map(function(p){ return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '); }
    function ceilPt(u, t){ var xl = 24 + 72 * t, xr = 336 - 72 * t; return [xl + (xr - xl) * u, 24 + 46 * t]; }
    function wallPt(side, u, v){
      var x = side === 'left' ? 24 + 72 * u : 336 - 72 * u;
      var yt = 24 + 46 * u, yb = 268 - 46 * u;
      return [x, yt + (yb - yt) * v];
    }
    function winSize(kind){
      return ({ '600x800':[28,42], '800x800':[36,36], '1200x800':[56,38], 'double1200':[56,38], 'casement':[30,30] })[kind] || [0,0];
    }
    function previewSvg(){
      var ab = O.art(sel.ab), low = O.art(sel.low), sl = O.slat(sel.sl), fl = O.floor(sel.fl);
      var inc = contract.i || {};
      var lowCeil = O.lowCeiling(contract);
      var li = lowCeil ? 'slim1' : (inc.li ? inc.li : sel.li);
      var wv = (inc.win && inc.win !== 'none') ? inc.win : sel.win;
      var pvj = (inc.pr && inc.pr !== 'none') ? inc.pr : sel.pr;
      var lt = sel.lt === '6500' ? '6500' : '4000';
      var glow = lt === '6500' ? '#BCD7FF' : '#FFD49A';
      var wash = lt === '6500' ? '#DCEBFF' : '#FFE6C0';
      var mold = sel.fin === 'slat' ? (MOLD_SL[sel.sl] || '#D9C09A') : (MOLD_AB[sel.ab] || '#D9C09A');
      var s = [];
      s.push('<svg viewBox="0 0 360 280" id="aiPreviewSvg" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="선택하신 내부 분위기 미리보기" data-fin="' + sel.fin + '" data-ab="' + sel.ab + '" data-low="' + sel.low + '" data-sl="' + sel.sl + '" data-fl="' + sel.fl + '" data-win="' + wv + '" data-pr="' + pvj + '" data-li="' + li + '" data-lt="' + lt + '">');
      s.push('<defs>');
      s.push('<linearGradient id="aiPvShell" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FDFBF7"/><stop offset="1" stop-color="#E6DFD0"/></linearGradient>');
      s.push('<linearGradient id="aiPvGlass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#EEF5F8"/><stop offset="1" stop-color="#C3D5E0"/></linearGradient>');
      s.push('<radialGradient id="aiPvGlow" cx="50%" cy="4%" r="82%"><stop offset="0" stop-color="' + glow + '" stop-opacity=".88"/><stop offset=".5" stop-color="' + wash + '" stop-opacity=".30"/><stop offset="1" stop-color="' + wash + '" stop-opacity="0"/></radialGradient>');
      s.push('<pattern id="aiPvSlat" width="5" height="8" patternUnits="userSpaceOnUse"><rect width="5" height="8" fill="' + sl.hex + '"/><rect x="3.5" width="1.5" height="8" fill="' + sl.grain + '"/></pattern>');
      s.push('<clipPath id="aiPvClip"><rect x="24" y="24" width="312" height="244" rx="10"/></clipPath>');
      s.push('</defs>');
      s.push('<rect x="3" y="3" width="354" height="274" rx="20" fill="url(#aiPvShell)" stroke="#D6CCBA" stroke-width="1.2"/>');
      s.push('<rect x="24" y="24" width="312" height="244" rx="10" fill="#EFE9DC"/>');
      s.push('<g clip-path="url(#aiPvClip)">');
      /* 천장 */
      s.push('<polygon points="24,24 96,70 264,70 336,24" fill="#F7F2E7"/>');
      s.push('<line x1="128" y1="24" x2="152" y2="70" stroke="rgba(21,18,13,.06)" stroke-width="1"/>');
      s.push('<line x1="232" y1="24" x2="208" y2="70" stroke="rgba(21,18,13,.06)" stroke-width="1"/>');
      /* 바닥 */
      s.push('<polygon points="24,268 96,222 264,222 336,268" fill="' + fl.hex + '"/>');
      [0.25, 0.5, 0.75].forEach(function(t){
        s.push('<line x1="' + (24 + 312 * t).toFixed(1) + '" y1="268" x2="' + (96 + 168 * t).toFixed(1) + '" y2="222" stroke="rgba(21,18,13,.10)" stroke-width="1"/>');
      });
      /* 벽면 마감 — 02 투톤은 상·하 반반(artSplit 정본) · 03 시그니처는 toneSplit 정본 (options.html 과 같은 그림)
         02 투톤 표준 벽체(2,000) → 1,000/1,000 · 저층 외고 1,800 → 벽체 1,600 → 800/800
         03 시그니처 표준 800/1,200 · 낮은 벽체는 하단 1,000 고정 + 상단 자투리 (고객A 외고 1,800 → 1,000/600) */
      var tsP = (sel.fin === 'art') ? O.artSplit(contract) : O.toneSplit(contract);
      var tF = (tsP && tsP.wall > 0) ? Math.max(0, Math.min(1, tsP.low / tsP.wall)) : 0.4;
      var tYB = +(222 - tF * 152).toFixed(1), tYO = +(268 - tF * 244).toFixed(1);
      var tTopH = +(tYB - 70).toFixed(1), tLowH = +(222 - tYB).toFixed(1);
      if (sel.fin === 'art' || sel.fin === 'slat') {
        var lowFill = (sel.fin === 'art') ? low.hex : 'url(#aiPvSlat)';
        s.push('<rect x="96" y="70" width="168" height="' + tTopH + '" fill="' + ab.hex + '"/>');
        s.push('<rect x="96" y="' + tYB + '" width="168" height="' + tLowH + '" fill="' + lowFill + '"/>');
        s.push('<polygon points="24,24 96,70 96,' + tYB + ' 24,' + tYO + '" fill="' + ab.hex + '"/>');
        s.push('<polygon points="24,' + tYO + ' 96,' + tYB + ' 96,222 24,268" fill="' + lowFill + '"/>');
        s.push('<polygon points="336,24 264,70 264,' + tYB + ' 336,' + tYO + '" fill="' + ab.hex + '"/>');
        s.push('<polygon points="336,' + tYO + ' 264,' + tYB + ' 264,222 336,268" fill="' + lowFill + '"/>');
      } else {
        var sf = {}; sf[sel.sf] = 1; if (sel.s2 && sel.sf2) sf[sel.sf2] = 1;
        s.push('<rect x="96" y="70" width="168" height="152" fill="' + (sf.back ? 'url(#aiPvSlat)' : ab.hex) + '"/>');
        s.push('<polygon points="24,24 96,70 96,222 24,268" fill="' + (sf.left ? 'url(#aiPvSlat)' : ab.hex) + '"/>');
        s.push('<polygon points="336,24 264,70 264,222 336,268" fill="' + (sf.right ? 'url(#aiPvSlat)' : ab.hex) + '"/>');
      }
      /* 측면 음영 */
      s.push('<polygon points="24,24 96,70 96,222 24,268" fill="rgba(0,0,0,.06)"/>');
      s.push('<polygon points="336,24 264,70 264,222 336,268" fill="rgba(0,0,0,.15)"/>');
      /* 걸레받이 몰딩 */
      s.push('<rect x="96" y="215" width="168" height="7" fill="' + mold + '"/>');
      s.push('<polygon points="24,259 96,215 96,222 24,268" fill="' + mold + '" opacity=".82"/>');
      s.push('<polygon points="336,259 264,215 264,222 336,268" fill="' + mold + '" opacity=".62"/>');

      /* 시창 */
      if (wv && wv !== 'none') {
        var wh = winSize(wv);
        if (sel.wp === 'back') {
          var wx = 180 - wh[0] / 2, wy = 146 - wh[1] / 2;
          s.push('<rect x="' + wx + '" y="' + wy + '" width="' + wh[0] + '" height="' + wh[1] + '" rx="2" fill="url(#aiPvGlass)" stroke="' + mold + '" stroke-width="3"/>');
          if (wv === 'double1200') s.push('<line x1="180" y1="' + wy + '" x2="180" y2="' + (wy + wh[1]) + '" stroke="' + mold + '" stroke-width="2"/>');
          if (wv === 'casement') s.push('<line x1="' + wx + '" y1="' + wy + '" x2="' + (wx + wh[0]) + '" y2="' + (wy + wh[1]) + '" stroke="' + mold + '" stroke-width="1.6" opacity=".85"/>');
          s.push('<line x1="' + (wx + 5) + '" y1="' + (wy + 5) + '" x2="' + (wx + 11) + '" y2="' + (wy + 5) + '" stroke="#fff" stroke-width="2" opacity=".6" stroke-linecap="round"/>');
        } else {
          var side = sel.wp === 'left' ? 'left' : 'right';
          var u0 = 0.3, u1 = 0.85, v0 = 0.3, v1 = 0.66;
          if (wv === '600x800') { u0 = 0.34; u1 = 0.74; v0 = 0.22; v1 = 0.70; }
          else if (wv === '800x800' || wv === 'casement') { u0 = 0.32; u1 = 0.80; v0 = 0.26; v1 = 0.66; }
          else if (wv === '1200x800' || wv === 'double1200') { u0 = 0.22; u1 = 0.9; v0 = 0.35; v1 = 0.64; }
          var qp = [wallPt(side, u0, v0), wallPt(side, u1, v0), wallPt(side, u1, v1), wallPt(side, u0, v1)];
          s.push('<polygon points="' + pts(qp) + '" fill="url(#aiPvGlass)" stroke="' + mold + '" stroke-width="2.6" stroke-linejoin="round"/>');
          if (wv === 'double1200') {
            var mA = wallPt(side, (u0 + u1) / 2, v0), mB = wallPt(side, (u0 + u1) / 2, v1);
            s.push('<line x1="' + mA[0].toFixed(1) + '" y1="' + mA[1].toFixed(1) + '" x2="' + mB[0].toFixed(1) + '" y2="' + mB[1].toFixed(1) + '" stroke="' + mold + '" stroke-width="2"/>');
          }
          if (wv === 'casement') {
            var cA = wallPt(side, u0, v0), cB = wallPt(side, u1, v1);
            s.push('<line x1="' + cA[0].toFixed(1) + '" y1="' + cA[1].toFixed(1) + '" x2="' + cB[0].toFixed(1) + '" y2="' + cB[1].toFixed(1) + '" stroke="' + mold + '" stroke-width="1.6" opacity=".85"/>');
          }
        }
      }

      /* 조명 */
      function lamp(x, y, r){
        return '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (r * 2.6).toFixed(1) + '" fill="' + glow + '" opacity=".5"/>'
          + '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + r + '" fill="#FFFDF6" stroke="#CFC5B2" stroke-width="1"/>';
      }
      if (li === 'cob4000') {
        var l1 = ceilPt(0.34, 0.40), l2 = ceilPt(0.66, 0.40);
        s.push(lamp(l1[0], l1[1], 4.2)); s.push(lamp(l2[0], l2[1], 4.2));
      } else if (li === 'slim1') {
        /* 저층 공간 — 천장 매립 없이 천장 가운데 원형 직부등 1구만 */
        var sc = ceilPt(0.5, 0.52);
        s.push('<circle cx="' + sc[0].toFixed(1) + '" cy="' + sc[1].toFixed(1) + '" r="13" fill="none" stroke="#CFC5B2" stroke-width="1.2" opacity=".8"/>');
        s.push(lamp(sc[0], sc[1], 5));
      } else if (li === 'rail') {
        var r1 = ceilPt(0.5, 0.08), r2 = ceilPt(0.5, 0.95);
        s.push('<line x1="' + r1[0].toFixed(1) + '" y1="' + r1[1].toFixed(1) + '" x2="' + r2[0].toFixed(1) + '" y2="' + r2[1].toFixed(1) + '" stroke="#3A3833" stroke-width="1.6"/>');
        [0.22, 0.5, 0.78].forEach(function(t){ var p = ceilPt(0.5, t); s.push(lamp(p[0], p[1], 3)); });
      } else if (li === 'rail_u') {
        var b1 = ceilPt(0.1, 0.3), a1 = ceilPt(0.1, 0.9), a2 = ceilPt(0.9, 0.9), b2 = ceilPt(0.9, 0.3);
        s.push('<polyline points="' + pts([b1, a1, a2, b2]) + '" fill="none" stroke="#3A3833" stroke-width="1.6" stroke-linejoin="round"/>');
        [b1, a1, ceilPt(0.5, 0.9), a2, b2].forEach(function(p){ s.push(lamp(p[0], p[1], 2.8)); });
      }

      /* 천장 프로젝트창 */
      if (pvj && pvj !== 'none') {
        var gu0 = pvj === 'in' ? 0.3 : 0.42, gu1 = pvj === 'in' ? 0.7 : 0.58;
        var gt0 = 0.5, gt1 = 0.84;
        var gq = [ceilPt(gu0, gt0), ceilPt(gu1, gt0), ceilPt(gu1, gt1), ceilPt(gu0, gt1)];
        s.push('<polygon points="' + pts(gq) + '" fill="url(#aiPvGlass)" stroke="' + mold + '" stroke-width="2.6" stroke-linejoin="round"/>');
      }

      /* 조명 색온도 워시 */
      s.push('<rect x="24" y="24" width="312" height="244" fill="url(#aiPvGlow)" opacity=".9"/>');
      s.push('</g>');
      s.push('<rect x="24" y="24" width="312" height="244" rx="10" fill="none" stroke="rgba(21,18,13,.18)" stroke-width="1"/>');
      s.push('</svg>');
      return s.join('');
    }

    /* ---------------- 선택 조합 문구 ---------------- */
    function comboChips(){
      var inc = contract.i || {};
      var out = [];
      out.push({ c:'#F3EFE6', t:'외부 화이트' });
      var slStk = slatStockLabel(sel.sl);
      if (sel.fin === 'off') {
        out.push({ c:O.art(sel.ab).hex, t:'아트보드 ' + O.art(sel.ab).label });
        out.push({ c:O.slat(sel.sl).hex, t:'라인타공 ' + O.slat(sel.sl).label + ' ' + O.slat(sel.sl).code + ' · ' + O.wall(sel.sf).label, stk:slStk });
      } else if (sel.fin === 'art') {
        out.push({ c:O.art(sel.ab).hex, t:'상단 ' + O.art(sel.ab).label });
        out.push({ c:O.art(sel.low).hex, t:'하단 ' + O.art(sel.low).label });
      } else {
        out.push({ c:O.art(sel.ab).hex, t:'상단 ' + O.art(sel.ab).label });
        out.push({ c:O.slat(sel.sl).hex, t:'하단 세로결 ' + O.slat(sel.sl).label + ' ' + O.slat(sel.sl).code, stk:slStk });
      }
      var wv = (inc.win && inc.win !== 'none') ? inc.win : sel.win;
      if (wv && wv !== 'none') out.push({ t:(inc.win && inc.win !== 'none' ? '계약 포함 시창 ' : '시창 ') + O.win(wv).label.replace(/^시창\s*/, '') + ' · ' + O.wall(sel.wp).label });
      var drC = O.doorOf(contract, sel);
      out.push({ t:'문 ' + O.DOOR_SIDE_LABEL[drC.ds] + ' · ' + O.DOOR_ALIGN_LABEL[drC.da] + ' · ' + O.DOOR_HINGE_LABEL[drC.hg] });
      var pvj = (inc.pr && inc.pr !== 'none') ? inc.pr : sel.pr;
      if (pvj && pvj !== 'none') out.push({ t:'프로젝트창 ' + O.proj(pvj).label.replace(/^천장 프로젝트창\s*/, '') });
      var li = O.lowCeiling(contract) ? 'slim1' : (inc.li ? inc.li : sel.li);
      out.push({ t:'조명 ' + O.light(li).label });
      out.push({ t:'중앙등 ' + (sel.lt === '6500' ? '주광색 6500K' : '주백색 4000K') });
      out.push({ c:O.floor(sel.fl).hex, t:'마루 ' + O.floor(sel.fl).label });
      if (sel.fm && !inc.fm) out.push({ t:'방염 아트보드' });
      return out;
    }
    function comboSelShort(){
      /* 2026-12-28 — 하단 바 조합 문구를 01 스탠다드 · 02 투톤 · 03 시그니처 명칭으로 통일(options.html 정본과 같은 문구) */
      if (sel.fin === 'art') return '02 투톤 · ' + O.art(sel.ab).label + ' → ' + O.art(sel.low).label;
      if (sel.fin === 'slat') return '03 시그니처 · ' + O.art(sel.ab).label + ' / ' + O.slat(sel.sl).label + ' ' + O.slat(sel.sl).code;
      return '01 스탠다드 · ' + O.art(sel.ab).label + ' / ' + O.slat(sel.sl).label + ' ' + O.slat(sel.sl).code;
    }
    function previewChipsHtml(){
      return comboChips().map(function(c){
        return '<span class="aipv-chip">' + (c.c ? '<i style="background:' + esc(c.c) + '"></i>' : '') + esc(c.t) + stockTagHtml(c.stk, 'aipv-stk') + '</span>';
      }).join('');
    }

    /* ---------------- LIVE PREVIEW 카드 ---------------- */
    function syncPvCard(){
      var m = $('aiPvMood'); if (m) m.textContent = O.finish(sel.fin).label;
      var f = $('aiPvFor'); if (f) f.textContent = (contract.n || '고객') + ' 님만을 위한 전용 설계';
      var wrap = $('aiPvWrap'); if (wrap) wrap.innerHTML = previewSvg();
      var chips = $('aiPvChips'); if (chips) chips.innerHTML = previewChipsHtml();
      var seg = $('aiPvSeg');
      if (seg){
        seg.setAttribute('data-mode', pv.mode);
        var bs = seg.querySelectorAll('.aipv-segb');
        for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', bs[i].getAttribute('data-pv') === pv.mode ? 'true' : 'false');
      }
      var d2 = $('aiPv2d'), d3 = $('aiPv3d'), hint = $('aiPvHint'), stg = $('aiPvStage');
      /* 2D SVG 는 3D 모드에서도 포스터로 항상 뒤에 깔아 둔다(빈 화면 0초). is-ready 가 되면 3D iframe 이 덮으며 페이드인. */
      if (stg) stg.setAttribute('data-pvmode', pv.mode);
      if (d2){
        d2.hidden = false;
        if (pv.mode === '3d') d2.setAttribute('aria-hidden', 'true'); else d2.removeAttribute('aria-hidden');
      }
      if (d3) d3.hidden = pv.mode !== '3d';
      if (hint) hint.hidden = pv.mode !== '3d';
      syncPvToggle();
    }
    /* 3D 카드 하단 [↕ 페이지 스크롤 / ⟳ 3D 조작] 토글 상태 동기화 */
    function syncPvToggle(){
      var tg = $('aiPvToggle'); if (!tg) return;
      tg.hidden = pv.mode !== '3d';
      var box = $('aiPv3d');
      var live = !!(box && box.classList.contains('is-live'));
      var tb = tg.querySelectorAll('.aipv-tgbtn');
      for (var k = 0; k < tb.length; k++){
        var want = (tb[k].getAttribute('data-pvact') === 'live') === live;
        tb[k].setAttribute('aria-pressed', want ? 'true' : 'false');
      }
    }
    function pv3dUrl(){
      var u = 'configurator-beta.html?embed=1&exact=1&view=cut&s=' + encodeURIComponent(O.simShareCode(contract, sel))
        + '&dw=' + encodeURIComponent(contract.dw);
      /* 표준 외고 2,195(슈퍼싱글·플러스)는 생략 — 3D 높이 미리보기(특주)로 잡히지 않게(options.html pv3dUrl 과 같은 기준 · 2026-12-30 구 비교값 정정).
         더블 표준 2,207.5(계약 코드 반올림 2,208)·더블+바닥 방진 2,217.5(2,218)는 embed 배지 표시를 위해 그대로 넘기고,
         configurator-beta.js applyHeightParam 이 표준 외고 허용 오차(±1mm)로 특주 오탐을 거른다(2026-12-31). */
      if (Number(contract.h) !== 2195) u += '&h=' + encodeURIComponent(contract.h);
      if (contract.n) u += '&nm=' + encodeURIComponent(contract.n);
      return u;
    }
    function ensurePv3d(){
      if (pv.iframe) return;
      var box = $('aiPv3d');
      if (!box) return;
      var f = document.createElement('iframe');
      f.className = 'aipv3d-frame';
      f.setAttribute('title', '전용 3D 설계도 — 손가락으로 돌려 보실 수 있습니다');
      f.setAttribute('allow', 'fullscreen');
      f.src = pv3dUrl();
      f.addEventListener('error', function(){ pv3dSlow(); });
      box.appendChild(f);
      pv.iframe = f; pv.ready = false; pv.slow = false;
      clearTimeout(pv.timer);
      pv.timer = setTimeout(pv3dSlow, 15000);
    }
    function pv3dSlow(){
      if (pv.ready || pv.slow) return;
      pv.slow = true;
      var ld = $('aiPv3dLoad');
      if (!ld) return;
      ld.classList.remove('off');
      ld.classList.add('is-err');
      /* WebGL 오류·15초 타임아웃 — 2D 포스터는 그대로 남고, 한 번에 2D 도면으로 전환 */
      ld.innerHTML = '<p>3D 미리보기를 불러오지 못했습니다.</p><small>2D 도면으로 계속 보실 수 있어요.</small>'
        + '<button type="button" class="aipv-back" data-pv="2d">2D 도면으로 보기</button>';
    }
    function pvPayload(){
      var inc = contract.i || {};
      var wv = (inc.win && inc.win !== 'none') ? inc.win : sel.win;
      var pvj = (inc.pr && inc.pr !== 'none') ? inc.pr : sel.pr;
      var lv = O.lowCeiling(contract) ? 'slim1' : (inc.li ? inc.li : sel.li);
      var dr = O.doorOf(contract, sel);
      return {
        w: contract.w, d: contract.d, h: contract.h, model: O.grade(contract.g).sim,
        style: sel.fin, mainColor: sel.ab, pointColor: sel.low, slatColor: sel.sl,
        slatWall: sel.sf, slatWall2: (sel.fin === 'off' && sel.s2) ? sel.sf2 : '',
        win: wv, winPos: sel.wp, proj: pvj, light: lv, cct: sel.lt, floor: sel.fl,
        door: dr.da, doorPos: dr.da, hinge: dr.hg, dw: contract.dw,
        fm: !!sel.fm, fv: !!(contract.g === 'double' && sel.fv), name: contract.n || ''
      };
    }
    function pvPostApply(){
      if (!pv.iframe || !pv.ready) return;
      try { pv.iframe.contentWindow.postMessage({ type: 'beo:apply-option', payload: pvPayload() }, location.origin); } catch (e){}
    }
    function setPvMode(m){
      m = m === '3d' ? '3d' : '2d';
      pv.mode = m;
      if (m !== '3d') setPvLive(false);
      syncPvCard();
      if (m === '3d'){ ensurePv3d(); pvPostApply(); }
    }
    /* 2026-12-28 — 고객 페이지 세로 스크롤 보호:
       기본(비활성)은 iframe 이 터치를 가로채지 않는다. 게이트를 탭하면 is-live(그때만 회전·핀치),
       "크게 보기"를 탭하면 같은 iframe 을 화면 전체(is-full)로 키운다. */
    /* 2026-12-28 — iOS Safari 3D 스크롤 전파 잠금 (2/3):
       3D iframe 안에서 손가락이 움직이는 동안만(beo:3d-touch start·move ~ end) 바깥 페이지를 잠근다. 손 때면 즉시 해제.
       ※ 작은(sticky) 3D 에서는 html/body overflow:hidden 을 절대 켜지 않는다 — overflow 토글이 sticky 좌표·문서 높이를
         다시 계산시켜 화면이 통째로 튕기는 iOS Safari 버그의 원인이었다. aipv-touch-lock 은 touch-action·overscroll-behavior
         만 걸고, 스크롤 전파는 passive:false touchmove preventDefault 로 막는다. (overflow 잠금은 전체 화면 aipv-full-lock 전용) */
    var touchLocked = false;
    function docTouchMoveBlock(e){ if (touchLocked && e.cancelable) e.preventDefault(); }
    function lockTouchScroll(on){
      if (touchLocked === on) return;
      touchLocked = on;
      try { document.documentElement.classList.toggle('aipv-touch-lock', !!on); } catch (e){}
      try {
        if (on) document.addEventListener('touchmove', docTouchMoveBlock, { passive: false });
        else document.removeEventListener('touchmove', docTouchMoveBlock);
      } catch (e){}
    }
    function setPvLive(on){
      var box = $('aiPv3d'); if (!box) return;
      if (on) box.classList.add('is-live');
      else { box.classList.remove('is-live'); setPvFull(false); lockTouchScroll(false); }
      syncPvToggle();
    }
    function setPvFull(on){
      var box = $('aiPv3d'); if (!box) return;
      if (on){ box.classList.add('is-full'); box.classList.add('is-live'); }
      else { box.classList.remove('is-full'); box.classList.remove('is-live'); }   /* 닫으면 스크롤 자유 상태(게이트)로 돌아간다 */
      if (!on) lockTouchScroll(false);
      /* sticky 카드(position:sticky)는 stacking context 라서 전체 화면 3D(z-index 400)가 헤더·하단 바 아래로 가둬진다 → 전체 화면 중에는 카드 sticky 를 푼다 */
      if (aiRoot) aiRoot.classList.toggle('is-pvfull', !!on);
      try { document.documentElement.classList.toggle('aipv-full-lock', !!on); } catch (e){}
      try { document.body.style.overflow = on ? 'hidden' : ''; } catch (e){}
      var fc = $('aiPvFullClose');
      if (fc) { try { fc.focus({ preventScroll: true }); } catch (e){} }
      syncPvToggle();
    }
    window.addEventListener('message', function(e){
      if (e.origin !== location.origin) return;
      var d = e.data;
      if (!d || typeof d !== 'object' || !pv.iframe || e.source !== pv.iframe.contentWindow) return;
      if (d.type === 'beo:3d-ready'){
        pv.ready = true;
        clearTimeout(pv.timer);
        var box = $('aiPv3d'); if (box) box.classList.add('is-ready');
        var ld = $('aiPv3dLoad'); if (ld) ld.classList.add('off');
        pvPostApply();
      } else if (d.type === 'beo:3d-touch'){
        /* 3D 화면 안 손가락 조작 중에만 바깥 스크롤을 잠근다 (iOS Safari) — 손을 떼면 즉시 해제 */
        lockTouchScroll(d.phase === 'start' || d.phase === 'move');
      } else if (d.type === 'beo:3d-applied'){
        pv.applied = d.state || null;
      }
    });

    /* ---------------- 선택 UI 조각 ---------------- */
    /* 라인타공 재고/주문재 — 한경희마루 RG-LT3203 보유 재고 3색(001·003·008) / 주문재 5색 (option-select.js slatStock 정본) */
    function slatStockLabel(x){
      if (typeof O.slatStock !== 'function' || typeof O.slatStockLabel !== 'function') return '';
      return O.slatStock(x) === null ? '' : O.slatStockLabel(x);
    }
    function stockTagHtml(lab, cls){
      if (!lab) return '';
      return '<em class="' + (cls || 'asw-stk') + (lab === '재고' ? '' : ' ord') + '">' + esc(lab) + '</em>';
    }
    function swBlock(title, hint, act, items, cur, kind, grid){
      return '<div class="asubhead"><h3>' + esc(title) + '</h3>' + (hint ? '<span class="ahint">' + esc(hint) + '</span>' : '') + '</div>'
        + '<div class="aswgrid ' + grid + '" role="group" aria-label="' + esc(title) + '">' + items.map(function(it){
            var on = cur === it.v;
            var style = '--c:' + it.hex + (it.grain ? ';--g:' + it.grain : '');
            var lb = esc(it.label) + (it.code ? '<small>' + esc(it.code) + '</small>' : '');
            /* 라인타공 색 — 재고 3색 / 주문재 5색 구분 (2026-12-30 · 조용한 소형 배지). 아트보드 색(흰색 키 'white')은 제외 */
            var stkLab = (kind === 'slat') ? slatStockLabel(it.v) : '';
            var al = it.label + (it.code ? ' ' + it.code : '') + (stkLab ? ' ' + stkLab : '');
            return '<button type="button" class="aswbtn" data-act="' + act + '" data-v="' + esc(it.v) + '" data-stock="' + (stkLab ? (stkLab === '재고' ? '1' : '0') : '') + '" aria-pressed="' + (on ? 'true' : 'false') + '" aria-label="' + esc(al) + '">'
              + '<span class="asw-dot ' + kind + '" style="' + style + '" aria-hidden="true"></span>'
              + '<span class="asw-lb">' + lb + stockTagHtml(stkLab) + '</span>'
              + '<span class="asw-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
              + '</button>';
          }).join('') + '</div>';
    }
    function faceSeg(act, cur, aria, disV){
      return '<div class="aseg" role="group" aria-label="' + esc(aria) + '">' + O.WALL3.map(function(w){
        var dis = disV && w.v === disV;
        return '<button type="button" class="asegbtn" data-act="' + act + '" data-v="' + w.v + '" aria-pressed="' + (cur === w.v ? 'true' : 'false') + '"' + (dis ? ' disabled' : '') + '>'
          + FACE_ICON[w.v] + esc(w.label) + '</button>';
      }).join('') + '</div>';
    }
    function presetOn(p){ return O.presetOn(p, sel); }
    /* option-select.js FINISHES 정본 — 01 스탠다드 · 02 투톤은 기본 포함(priceState 'free' · +0원),
       03 시그니처는 내경 둘레 구간별 추가금이 즉시 계산된다(compute 와 같은 O.signaturePrice). */
    function finishPriceInfo(v){
      if (v === 'slat'){
        var sp = O.signaturePrice(contract);
        return { text: '+' + won(sp.amount), cls: '' };
      }
      return { text: '기본 포함 (+0원)', cls: 'free' };
    }
    /* ---------------- 문 위치 · 열림 방향 (2단계 자동 분기) ----------------
       · admin.html 정본(ds·da·hg)이 확정된 고객 → 잠긴 사양 배지(바꿀 수 없음)
       · 미정 고객 → 이 카드가 자동으로 열려 3D로 보며 직접 선택 */
    var ICON_LOCK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4.5" y="10.5" width="15" height="9.5" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/></svg>';
    function doorAlignIcon(v){
      var x = v === 'left' ? 4.5 : (v === 'right' ? 15.5 : 10);
      return '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="4" width="17" height="16" rx="1.8" stroke="currentColor" stroke-width="1.5"/><path d="M' + x + ' 20h4" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>';
    }
    function doorHingeIcon(v){
      var hx = v === 'right' ? 17 : 7, ox = v === 'right' ? 7 : 17;
      return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M4 5h16"/><path d="M' + hx + ' 5v12" stroke-width="2.2"/><path d="M' + hx + ' 5A12 12 0 0 1 ' + ox + ' 17" stroke-dasharray="2.4 2.2" stroke-width="1.1"/><circle cx="' + hx + '" cy="5" r="1.8" fill="currentColor"/></svg>';
    }
    function doorSummaryText(){
      var d = O.doorOf(contract, sel);
      return O.DOOR_SIDE_LABEL[d.ds] + ' · ' + O.DOOR_ALIGN_LABEL[d.da] + ' · ' + O.DOOR_HINGE_LABEL[d.hg] + ' · 문 폭\u00a0' + O.won(contract.dw) + '\u00a0㎜';
    }
    function doorSection(){
      var lk = O.lockedDoor(contract);
      if (lk){
        return '<section class="aic aidoor is-locked" id="aiDoorSection" data-door-locked="1" aria-label="문 위치 확정 사양">'
          + '<div class="aidoor-lock">'
          + '<span class="aidoor-lockic" aria-hidden="true">' + ICON_LOCK + '</span>'
          + '<div class="aidoor-locktx"><span class="aiceyebrow">DOOR · 확정 사양</span>'
          + '<b>문 위치 · 열림 방향은 확정 사양입니다</b>'
          + '<p class="aidoor-val" id="aiDoorLockedVal">' + esc(doorSummaryText()) + '</p>'
          + '<small>' + (lk.ds !== 'front' ? '문이 ' + esc(O.DOOR_SIDE_LABEL[lk.ds]) + ' 면에 있는 사양입니다. 3D는 정면 문 기준으로 보여 드리고, 정확한 위치는 도면(A-101)과 견적서에 반영됩니다.' : '확정된 사양이라 이 화면에서 바꿀 수 없습니다. 변경이 필요하면 010-3001-5906으로 연락 주세요.') + '</small>'
          + '</div></div></section>';
      }
      var d = O.doorOf(contract, sel);
      return '<section class="aic aidoor" id="aiDoorSection" data-door-auto="1" aria-label="문 위치와 열림 방향 고르기">'
        + '<span class="aiceyebrow">STEP 00 · 문 위치</span>'
        + '<h2 class="aic-h">문 위치 &amp; 열림 방향 고르기</h2>'
        + '<p class="aic-sub">위 3D를 돌려 보며 문이 어느 쪽에 열리는지 직접 골라 주세요. 고르신 내용은 3D·도면·견적서에 바로 반영됩니다.</p>'
        + '<div class="asubhead"><h3>문 위치</h3><span class="ahint">정면(가로 벽) 문 기준</span></div>'
        + '<div class="aseg adoor-align" role="group" aria-label="문 위치">' + O.DOOR_ALIGNS.map(function(a){
            return '<button type="button" class="asegbtn" data-act="da" data-v="' + a + '" aria-pressed="' + (d.da === a ? 'true' : 'false') + '">'
              + doorAlignIcon(a) + esc(O.DOOR_ALIGN_LABEL[a]) + '</button>';
          }).join('') + '</div>'
        + '<div class="asubhead"><h3>열림 방향 · 경첩</h3><span class="ahint">바깥으로 활짝 열었을 때 경첩이 붙는 쪽</span></div>'
        + '<div class="aseg two adoor-hinge" role="group" aria-label="열림 방향 · 경첩">' + O.DOOR_HINGES.map(function(h){
            return '<button type="button" class="asegbtn" data-act="hg" data-v="' + h + '" aria-pressed="' + (d.hg === h ? 'true' : 'false') + '">'
              + doorHingeIcon(h) + esc(O.DOOR_HINGE_LABEL[h]) + '</button>';
          }).join('') + '</div>'
        + '<div class="adoor-now"><span>지금 선택</span><b id="aiDoorNow">' + esc(doorSummaryText()) + '</b></div>'
        + '</section>';
    }
    function presetButtonHtml(p){
      var on = presetOn(p);
      var abC = O.art(p.set.ab).hex;
      /* 2026-12-28 썸네일 구조 정본 — 3D 미리보기와 한눈에 일치:
         · 01 스탠다드(fin 'off') : 좌측 포인트 1면 전체 라인타공(세로 약 29%) + 우측 넓은 통 아트보드 + 바닥 마루
         · 02 투톤(fin 'art')    : 상단 아트보드 / 하단 아트보드 + 바닥 마루
         · 03 시그니처(fin 'slat'): 상단 아트보드 / 하단 세로결 라인타공 + 바닥 마루 */
      var flC = O.floor(p.set.fl).hex;
      var board;
      if (p.set.fin === 'off'){
        var sl1 = O.slat(p.set.sl);
        board = '<i class="apr-side slat" style="--c:' + sl1.hex + ';--g:' + sl1.grain + '"></i>'
          + '<i class="apr-wall" style="background-color:' + abC + '"></i>'
          + '<i class="apr-floor" style="background-color:' + flC + '"></i>';
      } else if (p.set.fin === 'art'){
        board = '<i class="apr-top" style="background-color:' + abC + '"></i>'
          + '<i class="apr-low" style="background-color:' + O.art(p.set.low).hex + '"></i>'
          + '<i class="apr-floor" style="background-color:' + flC + '"></i>';
      } else {
        var sl3 = O.slat(p.set.sl);
        board = '<i class="apr-top" style="background-color:' + abC + '"></i>'
          + '<i class="apr-low slat" style="--c:' + sl3.hex + ';--g:' + sl3.grain + '"></i>'
          + '<i class="apr-floor" style="background-color:' + flC + '"></i>';
      }
      return '<button type="button" class="apreset" data-act="preset" data-v="' + p.id + '" data-fin="' + esc(p.set.fin) + '" aria-pressed="' + (on ? 'true' : 'false') + '">'
        + '<span class="apr-board' + (p.set.fin === 'off' ? ' one' : '') + '" aria-hidden="true">' + board + '</span>'
        + '<span class="apr-trim">' + esc(p.trim || '') + (p.badge ? '<em class="apr-badge">' + esc(p.badge) + '</em>' : '') + '</span>'
        + '<b>' + esc(p.name) + '</b>'
        + '<small>' + esc(presetSubText(p, contract)) + '</small>'
        + '<span class="apr-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
        + '</button>';
    }
    /* STEP 01 · 기본 스타일 — 2026-12-28 대표 확정(#53746 · #53755 · #53757)
       ① 트림(01 스탠다드 · 02 투톤 · 03 시그니처) 제일 먼저 → ② 선택한 트림에 맞는 추천 조합만 → ③ 조명 색감 */
    function moodSection(){
      var fin = sel.fin;
      var finLabel = O.finish(fin).label;
      var b = '';
      b += '<div class="asubhead"><h3>기본 스타일 · 트림</h3><span class="ahint">마감 구성 · 제일 먼저</span></div>'
        + '<div class="afins" role="group" aria-label="기본 스타일 — 트림 선택">' + FIN_CARDS.map(function(f){
            var on = fin === f.v;
            var pr = finishPriceInfo(f.v);
            return '<button type="button" class="afin" data-act="fin" data-v="' + f.v + '" aria-pressed="' + (on ? 'true' : 'false') + '">'
              + '<span class="afin-ic" aria-hidden="true">' + FIN_ICON[f.v] + '</span>'
              + '<b>' + esc(f.name) + '</b>'
              + '<small>' + esc(finCardSub(f, contract)).replace(/\n/g, '<br>') + '</small>'
              + '<span class="afin-pr' + (pr.cls ? ' ' + pr.cls : '') + '">' + pr.text + '</span>'
              + '<span class="aopt-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
              + '</button>';
          }).join('') + '</div>';

      /* 바로 그 밑 — 선택한 트림에 맞는 추천 조합만 깔끔하게 필터링 */
      var presets = MOOD_PRESETS.filter(function(p){ return p.set.fin === fin; });
      b += '<div class="asubhead"><h3>추천 조합</h3><span class="ahint">' + esc(finLabel) + ' 추천</span></div>'
        + '<div class="apresets' + (presets.length === 1 ? ' one' : '') + '" role="group" aria-label="' + esc(finLabel) + ' 추천 조합">' + presets.map(presetButtonHtml).join('') + '</div>';

      /* 2026-12-28 대표 확정(#53440 A안) — 조명 색감(중앙등 색온도)은 분위기·무드 단계, 추천 조합 바로 아래 한 곳에서만 */
      b += '<div class="asubhead"><h3>조명 색감</h3><span class="ahint">중앙등 색온도</span></div>'
        + '<div class="altemps" role="group" aria-label="조명 색감 — 중앙등 색온도">' + O.LEDTEMP.map(function(t){
            var on = sel.lt === t.v;
            return '<button type="button" class="altemp ' + (t.v === '6500' ? 'cool' : 'warm') + '" data-act="lt" data-v="' + t.v + '" aria-pressed="' + (on ? 'true' : 'false') + '">'
              + '<span class="altemp-dot" aria-hidden="true"></span>'
              + '<b>' + esc(t.label) + '</b>'
              + '<small>' + esc(LEDTEMP_SUB[t.v] || '') + '</small>'
              + '<span class="aopt-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
              + '</button>';
          }).join('') + '</div>'
        + '<p class="asec-note" id="ledTempNote">' + esc(LEDTEMP_NOTE) + '</p>';

      return '<section class="aic" id="aiMoodSection" aria-label="기본 스타일 선택">'
        + '<span class="aiceyebrow">STEP 01 · 기본 스타일</span><h2 class="aic-h">기본 스타일 고르기</h2>'
        + '<p class="aic-sub">트림을 먼저 고르시면 그 트림에 맞는 추천 조합만 보여 드립니다. 세부 색상·라인타공·마루·시창·조명은 아래 STEP 02 에서 바꾸실 수 있어요.</p>'
        + b + '</section>';
    }

    function optCard(act, v, on, icon, label, sub, priceText, priceCls, locked){
      /* 잠금 카드도 aria-pressed 를 유지해야 선택된 고정 카드(예: 저층 원형 직부등 1구)가 선택 모양·체크로 보인다 */
      var attrs = (locked ? ' aria-disabled="true"' : ' data-act="' + act + '"' + (v != null ? ' data-v="' + esc(v) + '"' : '')) + ' aria-pressed="' + (on ? 'true' : 'false') + '"';
      return '<button type="button" class="aopt' + (locked ? ' locked' : '') + '"' + attrs + '>'
        + '<span class="aopt-ic" aria-hidden="true">' + icon + '</span>'
        + '<span class="aopt-tx"><b>' + esc(label) + '</b>' + (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span>'
        + '<span class="aopt-pr ' + (priceCls || '') + '">' + priceText + '</span>'
        + '<span class="aopt-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
        + '</button>';
    }
    /* STEP 02 첫머리 — 선택한 트림에 해당하는 색상·라인타공만 */
    function colorBlocksHtml(){
      var b = '';
      if (sel.fin === 'off') {
        b += swBlock('아트보드 색', '실제 흡음 펠트 6색', 'ab', O.ARTBOARD_UI || O.ARTBOARD, sel.ab, 'felt', 'ab');
        b += '<div class="asubhead"><h3>라인타공 1면 위치</h3><span class="ahint">기본 1면 포함</span></div>'
          + faceSeg('sf', sel.sf, '라인타공 1면 위치');
        b += swBlock('라인타공 색', '8색 · 재고 3색 · 주문재 5색', 'sl', O.SLAT, sel.sl, 'slat', 'sl');

        var incS2 = !!(contract.i && contract.i.s2);
        var sf2 = sel.sf2 || otherFace(sel.sf);
        if (incS2) {
          b += '<div class="asubhead"><h3>라인타공 추가 1면</h3><span class="ahint">계약 포함</span></div>'
            + '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + '라인타공 추가 1면 · ' + esc(O.wall(sf2).label) + ' 벽 — 계약 포함</span></div>'
            + '<div class="asubhead"><h3>추가 라인타공 면</h3><span class="ahint">어느 벽에 넣을지 고르세요</span></div>'
            + faceSeg('sf2', O.wall(sel.sf2 || sf2).v, '추가 라인타공 면', sel.sf);
        } else {
          var cnt = O.slatPanelCount(contract, sf2), amt2 = O.slatExtraAmount(contract, sf2);
          var s2On = !!sel.s2;
          b += '<div class="asubhead"><h3>라인타공 추가 1면</h3><span class="ahint">면 폭에 따라 장수 계산</span></div>'
            + '<button type="button" class="aopt wide" data-act="s2" aria-pressed="' + (s2On ? 'true' : 'false') + '">'
            + '<span class="aopt-ic" aria-hidden="true">' + ICON_LAYERS + '</span>'
            + '<span class="aopt-tx"><b>라인타공 추가 1면</b><small>' + esc(O.wall(sf2).label) + ' 벽 ' + cnt + '장 × 40,000원 · 면 폭 ' + O.won(O.faceWidthMm(contract, sf2)) + 'mm</small></span>'
            + '<span class="aopt-pr">+' + won(amt2) + '</span>'
            + '<span class="aopt-ck" aria-hidden="true">' + ICON_CHECK + '</span></button>';
          if (s2On) {
            b += '<div class="asubhead"><h3>추가로 라인타공을 넣을 면</h3><span class="ahint">기본 1면과 다른 벽</span></div>'
              + faceSeg('sf2', O.wall(sel.sf2 || sf2).v, '추가 라인타공 면', sel.sf);
          }
        }
      } else if (sel.fin === 'art') {
        /* 02 투톤 — 상·하 반반(50:50) · option-select.js artSplit 정본 (표준 1,000/1,000 · 저층 800/800) */
        var tsA = O.artSplit(contract);
        b += swBlock('상단 아트보드 색', '상단 ' + O.won(tsA.high) + 'mm · 반반', 'ab', O.ARTBOARD_UI || O.ARTBOARD, sel.ab, 'felt', 'ab');
        b += swBlock('하단 아트보드 색', '하단 ' + O.won(tsA.low) + 'mm · 반반', 'low', O.ARTBOARD_UI || O.ARTBOARD, sel.low, 'felt', 'ab');
        b += '<p class="asec-note">허리 몰딩 없이 상·하 아트보드가 반반으로 만나는 투톤 구성입니다(' + O.artSplitText(contract) + '). 포인트 1면 라인타공까지 기본 포함(+0원)입니다.</p>';
      } else {
        var tsS = O.toneSplit(contract);
        b += swBlock('상단 아트보드 색', '상단 ' + O.won(tsS.high) + 'mm', 'ab', O.ARTBOARD_UI || O.ARTBOARD, sel.ab, 'felt', 'ab');
        b += swBlock('하단 세로결 라인타공 색', '시공 5색 · 001·002·004·007·008', 'sl', O.SLAT.filter(function(x){ return O.TONE_SLAT.indexOf(x.v) >= 0; }), sel.sl, 'slat', 'sl sl5');
        var sp = O.signaturePrice(contract);
        b += '<p class="asec-note">' + O.toneSplitText(contract) + ' 구성입니다' + (tsS.standard ? '(라인타공판 600×2,400 기준 · 로스 0mm)' : '') + '. 추가금은 내경 둘레 구간으로 자동 계산되어 금액에 바로 반영됩니다(내경 둘레 ' + O.won(sp.perimeter) + 'mm · +' + won(sp.amount) + ').</p>';
      }
      return b;
    }
    function detailSection(){
      var inc = contract.i || {};
      var incWin = (inc.win && inc.win !== 'none') ? inc.win : '';
      var incPr = (inc.pr && inc.pr !== 'none') ? inc.pr : '';
      var incLi = inc.li || '';
      var b = colorBlocksHtml();   /* STEP 02 첫머리 — 선택한 트림에 해당하는 색상·라인타공만 */

      /* 바닥 마루 */
      b += '<div class="asubhead"><h3>바닥 마루</h3><span class="ahint">2종 · 강화마루</span></div>'
        + '<div class="aopts" role="group" aria-label="바닥 마루">' + O.FLOOR.map(function(f){
            var on = sel.fl === f.v;
            var dot = '<span class="aopt-dot felt" style="background-color:' + esc(f.hex) + '"></span>';
            return optCard('fl', f.v, on, dot, f.label, '강화마루', '포함', 'free', false);
          }).join('') + '</div>';

      /* 시창 */
      b += '<div class="asubhead"><h3>시창</h3><span class="ahint">' + (incWin ? '계약 포함' : '벽면 창') + '</span></div>';
      if (incWin) {
        b += '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + esc(O.win(incWin).label) + ' — 계약 포함</span></div>';
      } else {
        b += '<div class="aopts" role="group" aria-label="벽면 시창">' + O.WINDOWS.map(function(w){
            var on = sel.win === w.v;
            var pTx = w.price ? '+' + won(w.price) : '포함';
            return optCard('win', w.v, on, winIcon(w.v), w.label, w.sub, pTx, w.price ? '' : 'free', false);
          }).join('') + '</div>';
      }
      var curWin = incWin || sel.win;
      if (curWin && curWin !== 'none') {
        b += '<div class="asubhead"><h3>시창 위치</h3><span class="ahint">어느 벽에 넣을지</span></div>' + faceSeg('wp', sel.wp, '시창 위치');
      }

      /* 프로젝트창 */
      b += '<div class="asubhead"><h3>천장 프로젝트창</h3><span class="ahint">' + (incPr ? '계약 포함' : '시스템에어컨 바람길') + '</span></div>';
      if (incPr) {
        b += '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + esc(O.proj(incPr).label) + ' — 계약 포함</span></div>';
      } else {
        b += '<div class="aopts" role="group" aria-label="천장 프로젝트창">' + O.PROJECTS.map(function(p){
            var on = sel.pr === p.v;
            var lb = p.v === 'none' ? '없음' : p.label.replace(/^천장 프로젝트창\s*/, '');
            var ic = p.v === 'in' ? ICON_PROJ_IN : (p.v === 'in600' ? ICON_PROJ_600 : ICON_PROJ_NONE);
            var pTx = p.price ? '+' + won(p.price) : '포함';
            return optCard('pr', p.v, on, ic, lb, p.v === 'none' ? '창이 없는 기본 구성' : '시스템에어컨 바람길 · 천장 개폐형', pTx, p.price ? '' : 'free', false);
          }).join('') + '</div>';
      }

      /* 조명 기구 */
      var lowCeil = O.lowCeiling(contract);
      b += '<div class="asubhead"><h3>조명 기구</h3><span class="ahint">' + (lowCeil ? '저층 공간 · 원형 직부등 고정' : (incLi ? '계약 포함' : '조명 방식')) + '</span></div>';
      if (lowCeil) {
        /* 저층 공간(외고 1,850㎜ 이하) — 원형 직부등 1구 자동 선택 고정. 상부 매립등·레일등 카드는 노출하지 않는다(2026-12-28 P1-2). */
        b += '<div class="aopts single" role="group" aria-label="조명 방식 — 저층 공간">'
          + optCard('li', 'slim1', true, ICON_LIGHT_SLIM, O.SLIM_LIGHT.label, O.SLIM_LIGHT.sub, '포함', 'free', true)
          + '</div>'
          + '<p class="alow-note" id="lowLightNote">' + ICON_CHECK + '<span>' + esc(O.LOW_CEIL_NOTE) + '</span></p>';
      } else if (incLi) {
        b += '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + esc(O.light(incLi).label) + ' — 계약 포함</span></div>';
      } else {
        var railOk = O.railAllowed(contract);
        b += '<div class="aopts" role="group" aria-label="조명 방식">' + O.LIGHTS.map(function(l){
            var on = sel.li === l.v;
            var dis = (l.v === 'rail' || l.v === 'rail_u') && !railOk;
            var ic = l.v === 'cob4000' ? ICON_LIGHT_COB : (l.v === 'rail' ? ICON_LIGHT_RAIL : ICON_LIGHT_U);
            return optCard('li', l.v, on, ic, l.label, dis ? '짧은 변 2,000mm 미만은 COB 매립등 기본' : l.sub,
              dis ? '선택 불가' : (l.price ? '+' + won(l.price) : '포함'), dis ? 'wait' : (l.price ? '' : 'free'), dis);
          }).join('') + '</div>'
          + (railOk ? '' : '<p class="asec-note">짧은 변이 2,000mm 미만인 좁은 부스는 레일등·레일등 ㄷ자(3면)를 고를 수 없어 <b>COB 매립등 2구</b>가 기본입니다.</p>');
      }
      /* 조명 색감(중앙등 색온도)은 STEP 01 조명 색감 단계로 이동 (#53440 A안) — 여기 중복 없음 */

      /* 추가 옵션 */
      var extra = '';
      if (inc.fm) extra += '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + '방염 아트보드 — 계약 포함</span></div>';
      else extra += optCard('fm', null, !!sel.fm, ICON_FLAME, '방염 아트보드', '방염 아트보드로 변경', '금액 협의 중', 'wait', false);
      if (contract.g === 'double') {
        if (inc.fv) extra += '<div class="adone-row"><span class="adonechip">' + ICON_CHECK + '바닥 방진·고출력 — 계약 포함</span></div>';
        else {
          var fvAmt = O.floorvibAmount(contract);
          extra += optCard('fv', null, !!sel.fv, ICON_VIB, '바닥 방진·고출력', '더블 전용 · ' + ((contract.w > 2400 || contract.d > 2400) ? '2,400×2,400 초과' : '2,400×2,400 이하'), '+' + won(fvAmt), '', false);
        }
      }
      b += '<div class="asubhead"><h3>추가 옵션</h3><span class="ahint">필요한 것만</span></div><div class="aopts" role="group" aria-label="추가 옵션">' + extra + '</div>';

      return '<section class="aic" id="aiDetailSection" aria-label="세부 옵션 선택">'
        + '<span class="aiceyebrow">STEP 02 · 세부 선택</span><h2 class="aic-h">색상 · 라인타공 · 마루 · 시창 · 조명</h2>'
        + '<p class="aic-sub">선택한 트림에 맞는 항목만 보여 드립니다. 바꾸고 싶은 것만 골라 주세요.</p>'
        + b + '</section>';
    }

    function memoIsOpen(){ return memoOpen === null ? !!(sel.rq && String(sel.rq).trim()) : !!memoOpen; }
    function requestSection(){
      var cqCards = O.CONSULT.map(function(c){
        var on = sel.cq.indexOf(c.k) >= 0;
        var ic = c.k === 'door' ? ICON_DOOR : ICON_AIR;
        return optCard('cq', c.k, on, ic, c.label, c.sub, on ? '요청함' : '요청', on ? '' : 'free', false);
      }).join('');
      var open = memoIsOpen();
      return '<section class="aic" id="aiRequestSection" aria-label="추가 요청">'
        + '<span class="aiceyebrow">STEP 03 · 선택</span><h2 class="aic-h">추가로 필요하신 게 있나요?</h2>'
        + '<p class="aic-sub">선택 사항입니다. 없으면 그냥 넘어가셔도 됩니다.</p>'
        + '<div class="aopts" role="group" aria-label="상담 요청">' + cqCards + '</div>'
        + '<div class="aimemo-box">'
        + '<button type="button" class="aimemo-toggle" data-act="memoToggle" aria-expanded="' + (open ? 'true' : 'false') + '" aria-controls="aiMemoWrap">'
        + '<span class="aimemo-ic" aria-hidden="true">' + ICON_PEN + '</span>'
        + '<span><b>추가 요청이 있을 때만 열기</b><small>' + (open ? '메모 접기' : '선반 · 콘센트 위치 · 문 방향 등') + '</small></span>'
        + '<span class="aimemo-chev" aria-hidden="true">' + (open ? '−' : '+') + '</span></button>'
        + '<div class="aimemowrap" id="aiMemoWrap"' + (open ? '' : ' hidden') + '>'
        + '<label class="aimemo-lb" for="aiRq">그 밖에 필요해진 것이 있나요?</label>'
        + '<textarea class="aita" id="aiRq" maxlength="300" placeholder="예: 선반, 콘센트 위치 조정, 문 여닫는 방향…">' + esc(sel.rq || '') + '</textarea>'
        + '<span class="aita-count" id="aiRqCount">' + (sel.rq || '').length + ' / 300</span>'
        + '</div></div>'
        + '<p class="asec-note">상담·요청 항목은 금액에 더하지 않습니다. 확인 후 따로 안내드립니다.</p>'
        + '</section>';
    }

    /* ---------------- 결제 · 증빙 방법 (2026-12-27) ---------------- */
    function payCardHtml(v, icon, label, sub){
      var on = (sel.pay === v);
      return '<button type="button" class="aipay-card" data-act="pay" data-v="' + v + '" aria-pressed="' + (on ? 'true' : 'false') + '">'
        + '<span class="aipay-ic" aria-hidden="true">' + icon + '</span>'
        + '<b>' + esc(label) + '</b>'
        + '<small>' + esc(sub) + '</small>'
        + '<span class="aipay-tag">부가세 포함</span>'
        + '<span class="aopt-ck" aria-hidden="true">' + ICON_CHECK + '</span>'
        + '</button>';
    }
    function rcptDetailHtml(){
      if (sel.pay !== 'bank') return '';
      if (sel.rcpt === 'tax'){
        return '<div class="aipay-note">'
          + '<label class="aipay-note-lb" for="aiRcptNote">회사명 · 받을 메일 <i>(선택)</i></label>'
          + '<input class="aipay-input" id="aiRcptNote" type="text" maxlength="60" autocomplete="off" placeholder="예: ○○상사 · bill@example.com" value="' + esc(sel.rcptNote || '') + '">'
          + '<p class="aipay-hint">사업자등록증은 문자로 보내 주시면 됩니다. 사업자등록번호·휴대폰 번호는 적지 않으셔도 됩니다.</p>'
          + '<p class="aipay-warn" id="aiRcptNoteWarn" hidden>연락처·사업자번호는 링크에 담지 않도록 뺐습니다. 문자로 보내 주시면 됩니다.</p>'
          + '</div>';
      }
      if (sel.rcpt === 'cash'){
        return '<div class="aipay-note">'
          + '<label class="aipay-note-lb" for="aiRcptNote">메모 <i>(선택)</i></label>'
          + '<input class="aipay-input" id="aiRcptNote" type="text" maxlength="60" autocomplete="off" placeholder="예: 지출증빙용 (사업자)" value="' + esc(sel.rcptNote || '') + '">'
          + '<p class="aipay-hint">휴대폰 번호 · 사업자번호는 문자로 알려 주시면 됩니다.</p>'
          + '<p class="aipay-warn" id="aiRcptNoteWarn" hidden>연락처·사업자번호는 링크에 담지 않도록 뺐습니다. 문자로 보내 주시면 됩니다.</p>'
          + '</div>';
      }
      if (sel.rcpt === 'none'){
        return '<div class="aipay-note"><p class="aipay-empty">증빙 없이 진행합니다. 발행이 필요하시면 말씀해 주세요.</p></div>';
      }
      return '<div class="aipay-note"><p class="aipay-empty">받으실 증빙을 골라 주세요. 세금계산서 · 현금영수증 · 미발행 중에서 고르실 수 있습니다.</p></div>';
    }
    function paymentSection(){
      var isCard = sel.pay === 'card';
      var rcptItems = O.RCPT_OPTS.map(function(r){
        return '<button type="button" class="asegbtn" data-act="rcpt" data-v="' + r.v + '" aria-pressed="' + (sel.rcpt === r.v ? 'true' : 'false') + '">' + esc(r.label) + '</button>';
      }).join('');
      return '<section class="aic aipay" id="aiPaySection" aria-label="결제 · 증빙 방법">'
        + '<span class="aiceyebrow">STEP 04 · 선택</span>'
        + '<h2 class="aic-h">결제 · 증빙 방법</h2>'
        + '<p class="aic-sub">계좌입금과 카드결제 금액은 같습니다(부가세 포함). 편한 결제 방법과 받으실 증빙을 골라 주세요.</p>'
        + '<div class="asubhead"><h3>결제 방법</h3><span class="ahint">부가세 포함 같은 금액</span></div>'
        + '<div class="aipays" role="group" aria-label="결제 방법">'
        + payCardHtml('bank', ICON_BANK, '계좌입금', '기업은행 계좌로 입금')
        + payCardHtml('card', ICON_CARD, '카드결제', '페이히어 결제 링크')
        + '</div>'
        + '<div class="aipay-drop" id="aiPayBank" data-open="' + (isCard ? 'false' : 'true') + '" aria-hidden="' + (isCard ? 'true' : 'false') + '"' + (isCard ? ' inert' : '') + '>'
        + '<div class="aipay-dropin"><div class="aipay-inner">'
        + '<div class="aipay-acct"><div class="aipay-acct-top"><span class="aipay-acct-k">입금 계좌</span>'
        + '<button type="button" class="aipay-acct-copy" data-act="copyAcct">계좌 복사</button></div>'
        + '<b class="aipay-acct-n">기업은행 301-115608-04-019</b>'
        + '<small class="aipay-acct-h">예금주 베오방음</small></div>'
        + '<div class="asubhead"><h3>증빙</h3><span class="ahint aipay-rcpt-hint">' + (sel.rcpt ? '선택됨' : '선택 안 하셔도 됩니다') + '</span></div>'
        + '<div class="aseg" role="group" aria-label="증빙">' + rcptItems + '</div>'
        + '<div id="aiRcptDetail">' + rcptDetailHtml() + '</div>'
        + '</div></div></div>'
        + '<div class="aipay-drop" id="aiPayCard" data-open="' + (isCard ? 'true' : 'false') + '" aria-hidden="' + (isCard ? 'false' : 'true') + '"' + (isCard ? '' : ' inert') + '>'
        + '<div class="aipay-dropin"><div class="aipay-inner"><div class="aipay-info">'
        + '<b>페이히어 결제 링크로 안내드립니다</b>'
        + '<p>결제 요청 버튼을 누르시면 문자 앱을 열지 않고 바로 접수됩니다. 대표님이 확인하신 뒤 확정 사양에 맞춘 페이히어 결제 링크를 문자로 보내드립니다.</p>'
        + '<p class="sm">링크에서 카드·할부(개월)를 고르실 수 있습니다. 결제 금액은 부가세 포함 같은 금액입니다.</p>'
        + '</div>' + cardReqBlockHtml() + '</div></div></div>'
        + '</section>';
    }
    /* 💳 카드·할부 결제 요청 — 문자 앱 대신 care_inquiry_submit 시스템 접수 (2026-12-28).
       상태(getCardReq)·접수(onCardReq)는 care-beta.html 이 넘겨준다. */
    function cardReqInfo(){
      try { return (typeof opts.getCardReq === 'function') ? opts.getCardReq() : null; } catch (e){ return null; }
    }
    function cardReqBlockInner(r){
      var amt = r && r.amount ? r.amount : 0;
      if (!r || !(amt > 0)) return '';
      var on = !!r.requested;
      return '<button type="button" class="aibtn ' + (on ? 'done' : 'primary') + ' fluid" id="aiPayCardReq" data-act="cardReq">'
        + (on ? ICON_CHECK + ' 결제 요청 접수 완료 · 다시 보기' : esc(r.kind) + ' 카드·할부 결제 요청하기') + '</button>'
        + '<p class="aipay-hint" id="aiPayCardReqNote">' + (on
            ? esc(r.kind) + ' ' + won(r.amount) + ' · 접수 완료 — 확인 후 페이히어 결제 링크를 문자로 보내드립니다.'
            : esc(r.kind) + ' ' + won(r.amount) + ' · 문자 앱을 열지 않고 바로 접수됩니다. 확인 후 페이히어 결제 링크를 문자로 보내드립니다.')
        + '</p>';
    }
    function cardReqBlockHtml(r){
      if (r === undefined) r = cardReqInfo();
      var inner = cardReqBlockInner(r);
      return '<div class="aipay-req" id="aiPayCardReqBox"' + (inner ? '' : ' hidden') + '>' + inner + '</div>';
    }
    function syncCardReq(){
      var box = $('aiPayCardReqBox'); if (!box) return;
      var inner = cardReqBlockInner(cardReqInfo());
      box.innerHTML = inner;
      if (inner) box.removeAttribute('hidden'); else box.setAttribute('hidden', '');
    }
    function bindPayNote(){
      var inp = $('aiRcptNote');
      if (!inp || inp.__payWired) return;
      inp.__payWired = true;
      inp.addEventListener('input', function(){
        if (sel.rcpt !== 'tax' && sel.rcpt !== 'cash') return;
        var cl = O.cleanRcptNote(inp.value);
        sel.rcptNote = cl.v;
        rcptMemo = { rcpt: sel.rcpt, rcptNote: sel.rcptNote };
        clearDone();
        saveSel();
        var w = $('aiRcptNoteWarn'); if (w) w.hidden = !cl.stripped;
      });
      inp.addEventListener('blur', function(){
        var cl = O.cleanRcptNote(inp.value);
        if (cl.stripped){
          inp.value = cl.v;
          var w = $('aiRcptNoteWarn'); if (w) w.hidden = false;
        }
      });
    }
    function syncPay(){
      var sec = $('aiPaySection'); if (!sec) return;
      var cards = sec.querySelectorAll('[data-act="pay"]'), i;
      for (i = 0; i < cards.length; i++) cards[i].setAttribute('aria-pressed', cards[i].getAttribute('data-v') === sel.pay ? 'true' : 'false');
      var rbs = sec.querySelectorAll('[data-act="rcpt"]');
      for (i = 0; i < rbs.length; i++) rbs[i].setAttribute('aria-pressed', rbs[i].getAttribute('data-v') === sel.rcpt ? 'true' : 'false');
      var isCard = sel.pay === 'card';
      var setDrop = function(el, open){
        if (!el) return;
        el.setAttribute('data-open', open ? 'true' : 'false');
        el.setAttribute('aria-hidden', open ? 'false' : 'true');
        if (open) el.removeAttribute('inert'); else el.setAttribute('inert', '');
      };
      setDrop($('aiPayBank'), !isCard);
      setDrop($('aiPayCard'), isCard);
      var det = $('aiRcptDetail'); if (det) det.innerHTML = rcptDetailHtml();
      var hint = sec.querySelector('.aipay-rcpt-hint'); if (hint) hint.textContent = sel.rcpt ? '선택됨' : '선택 안 하셔도 됩니다';
      bindPayNote();
    }

    /* ---------------- 설치 희망일 1~3순위 (2026-12-28) --------------
       절대 원칙: 대표님 일정·예약 달력은 공개하지 않는다. 고객은 원하는 설치 희망일 1·2·3순위만 적고 최종 날짜는 대표님이 확정한다.
       · admin.html 에서 [설치일] 이 확정된 고객(datesLocked) → 입력 폼 대신 「확정 설치일: YYYY. M. D (요일)」 배지
       · 미확정 고객 → 1순위(권장) · 2순위(선택) · 3순위(선택) 날짜 + 시간대(오전/오후/무관) 칩 */
    var ICON_CAL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.4"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/><path d="M8 13.2h2.4M13.6 13.2H16M8 16.6h2.4M13.6 16.6H16"/></svg>';
    var ICON_INFO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.2"/></svg>';
    function pdFmtInstall(){
      var dt = O.pdDateOf(installDate);
      if (!dt) return '';
      return dt.getFullYear() + '. ' + (dt.getMonth() + 1) + '. ' + dt.getDate() + ' (' + ['일','월','화','수','목','금','토'][dt.getDay()] + ')';
    }
    function pdMinAttr(){ return O.pdMinDate(PD_MIN_DAYS); }
    function pdValidValue(v){
      if (!O.pdDateOf(v)) return false;
      return String(v) >= pdMinAttr();
    }
    function datesSection(){
      if (datesLocked){
        return '<section class="aic aidates is-locked" id="aiDatesSection" data-dates-locked="1" aria-label="확정 설치일">'
          + '<div class="aidate-lock">'
          + '<span class="aidate-lockic" aria-hidden="true">' + ICON_CAL + '</span>'
          + '<div class="aidate-locktx"><span class="aiceyebrow">INSTALL DATE · 확정</span>'
          + '<h2 class="aic-h">설치일이 확정되었습니다</h2>'
          + '<p class="aidate-fixed" id="aiFixedDate">확정 설치일: ' + esc(pdFmtInstall()) + '</p>'
          + (installTime ? '<span class="aidate-fixtime">' + esc(installTime) + ' 설치</span>' : '')
          + '<small>대표님이 확정하신 설치일입니다. 일정 변경이 필요하시면 010-3001-5906으로 연락 주세요.</small>'
          + '</div></div></section>';
      }
      var min = pdMinAttr();
      var labels = ['1순위', '2순위', '3순위'];
      var rows = '';
      for (var i = 0; i < O.PD_RANKS; i++){
        var it = sel.pd[i] || { d: '', t: 'any' };
        var chips = O.PD_TIMES.map(function(t){
          var on = it.t === t.v;
          return '<button type="button" class="aidate-chip" data-act="pdtime" data-v="' + (i + 1) + ':' + t.v + '" aria-pressed="' + (on ? 'true' : 'false') + '">' + esc(t.label) + '</button>';
        }).join('');
        rows += '<div class="aidate-row' + (i === 0 ? ' is-first' : '') + '" data-rank="' + (i + 1) + '">'
          + '<div class="aidate-line">'
          + '<label class="aidate-rank" for="aiPd' + (i + 1) + '"><b>' + labels[i] + '</b>'
          + (i === 0 ? '<em class="aidate-req">권장</em>' : '<em class="aidate-opt">선택</em>') + '</label>'
          + '<input type="date" class="aidate-inp" id="aiPd' + (i + 1) + '" data-pd="' + (i + 1) + '" min="' + min + '" value="' + esc(it.d) + '" autocomplete="off" aria-label="' + labels[i] + ' 설치 희망일' + (i === 0 ? ' (권장)' : ' (선택)') + '">'
          + '</div>'
          + '<div class="aidate-times" role="group" aria-label="' + labels[i] + ' 시간대">' + chips + '</div>'
          + '</div>';
      }
      return '<section class="aic aidates" id="aiDatesSection" aria-label="설치 희망일">'
        + '<span class="aiceyebrow">STEP 05 · 설치 희망일</span>'
        + '<h2 class="aic-h">설치 희망일 1~3순위</h2>'
        + '<p class="aic-sub">원하시는 설치 날짜를 1순위부터 편하게 적어 주세요. 2·3순위는 비워 두셔도 됩니다.</p>'
        + '<div class="aidate-rows">' + rows + '</div>'
        + '<p class="aidate-note" id="aiDatesNote">' + ICON_INFO + '<span>적어 주신 1~3순위 중 제작·팀 일정을 확인해 확정 날짜를 문자로 안내해 드립니다.</span></p>'
        + '</section>';
    }
    function sheetDatesHtml(){
      if (datesLocked){
        return '<div class="aisheet-block" id="aiSheetDates"><h3>설치일</h3>'
          + '<div class="aisheet-pd is-fixed"><span class="aisheet-pdk">확정 설치일</span><b id="aiSheetFixedDate">' + esc(pdFmtInstall()) + '</b></div></div>';
      }
      var pdLn = O.pdLine(sel);
      if (!pdLn){
        return '<div class="aisheet-block" id="aiSheetDates"><h3>설치 희망일</h3>'
          + '<div class="aisheet-pd is-empty" id="aiSheetPd">아직 설치 희망일을 적지 않으셨습니다. 「더 고르기」에서 1~3순위를 적어 주시면 함께 전달됩니다.</div></div>';
      }
      return '<div class="aisheet-block" id="aiSheetDates"><h3>설치 희망일</h3>'
        + '<div class="aisheet-pd" id="aiSheetPd"><span class="aisheet-pdk">설치 희망</span><b id="aiSheetPdVal">' + esc(pdLn) + '</b></div>'
        + '<p class="aisheet-pdnote">적어 주신 1~3순위 중 제작·팀 일정을 확인해 확정 날짜를 문자로 안내해 드립니다.</p></div>';
    }

    /* ---------------- 결과 확인 ---------------- */
    function descHtml(withSwatch){
      return O.describe(contract, sel).filter(function(it){ return !(datesLocked && it.k === 'pd'); }).map(function(it){
        var sw = '';
        if (withSwatch) {
          if (it.k === 'fin' || it.k === 'ab') {
            if (sel.fin === 'slat') sw = '<i class="adot-mini slat" style="--c:' + O.art(sel.ab).hex + ';--g:' + O.art(sel.ab).hex + '"></i><i class="adot-mini slat" style="--c:' + O.slat(sel.sl).hex + ';--g:' + O.slat(sel.sl).grain + '"></i>';
            else if (sel.fin === 'art') sw = '<i class="adot-mini felt" style="--c:' + O.art(sel.ab).hex + '"></i><i class="adot-mini felt" style="--c:' + O.art(sel.low).hex + '"></i>';
            else sw = '<i class="adot-mini felt" style="--c:' + O.art(sel.ab).hex + '"></i>';
          } else if (it.k === 'sl') sw = '<i class="adot-mini slat" style="--c:' + O.slat(sel.sl).hex + ';--g:' + O.slat(sel.sl).grain + '"></i>';
          else if (it.k === 'fl') sw = '<i class="adot-mini felt" style="--c:' + O.floor(sel.fl).hex + '"></i>';
        }
        var dStk = (it.k === 'sl' || (it.k === 'fin' && sel.fin === 'slat')) ? slatStockLabel(sel.sl) : '';
        return '<div class="adesc-row">' + (withSwatch ? '<span class="adesc-sw" aria-hidden="true">' + sw + '</span>' : '')
          + '<span class="adesc-k">' + esc(it.label) + '</span><b>' + esc(it.value) + stockTagHtml(dStk) + '</b></div>';
      }).join('');
    }
    function summaryHtml(cal){
      var rows = '';
      rows += '<div class="aline"><span>계약 금액</span><b>' + won(cal.base) + '</b></div>';
      cal.lines.forEach(function(l){
        rows += '<div class="aline"><span>' + esc(l.label) + '</span><b>+' + won(l.amount) + '</b></div>';
      });
      cal.pending.forEach(function(p){
        rows += '<div class="aline pending"><span>' + esc(p.label) + '</span><b>' + esc(p.note) + ' · 별도 안내</b></div>';
      });
      cal.consult.forEach(function(c){
        rows += '<div class="aline pending"><span>' + esc(c.label) + '</span><b>상담 요청</b></div>';
      });
      rows += '<div class="aline total"><span>최종 금액' + (cal.pending.length ? ' <small>(협의 중 항목 별도)</small>' : '') + '</span><b>' + won(cal.total) + '</b></div>';
      /* 💰 계약금 · 잔금 정본 (2026-12-28 대표 확정) — 계약금은 기본 트림 50% 고정,
         옵션 추가금은 잔금에만 더한다. cal.deposit · cal.balance = O.compute(BEO_PAY) 결과. */
      var payW = payOfCal(cal);
      rows += '<div class="aline paydep"><span>계약금 <small>기본 트림 50% 고정</small></span><b>' + won(payW.deposit) + '</b></div>';
      rows += '<div class="aline paybal"><span>잔금 <small>총액 − 계약금 · 옵션 추가금 반영</small></span><b>' + won(payW.balance) + '</b></div>';
      return rows;
    }
    /* 계약금·잔금 — O.compute 가 돌려준 deposit·balance 우선, 없으면 BEO_PAY 로 같은 공식 재계산 */
    function payOfCal(cal){
      if (root.BEO_PAY && root.BEO_PAY.calc) return root.BEO_PAY.calc(cal.base, cal.add, (contract && contract.dp) || 0);
      var dep = (cal.deposit != null) ? cal.deposit : ((Number(contract && contract.dp) > 0) ? Math.min(Number(contract.dp), cal.total) : Math.floor(cal.base / 2));
      return { deposit: dep, balance: Math.max(0, cal.total - dep) };
    }
    function resultUrlFor(s0){
      var code = O.encodeResult(contract, s0);
      var base = location.pathname;
      if (token) return new URL(base + '?token=' + encodeURIComponent(token) + '&r=' + code, location.href).href;
      return new URL(base + '?r=' + code, location.href).href;
    }
    function resultUrl(){ return resultUrlFor(sel); }
    /* 접수 메시지(2,000자 상한)용 짧은 결과 링크 — 요청 메모(rq)는 메시지 본문에 따로 적으므로 링크에서는 뺀다 */
    function resultUrlNoRq(){
      if (!sel.rq) return resultUrl();
      var s2 = JSON.parse(JSON.stringify(sel)); s2.rq = "";
      return resultUrlFor(s2);
    }
    function smsText(cal){
      var L = [];
      var payS = payOfCal(cal);
      L.push('[베오방음] ' + (contract.n || '') + ' 님 옵션 선택을 마쳤습니다.');
      L.push('계약번호 ' + contract.id + ' · 최종 금액 ' + won(cal.total) + ' (부가세 포함' + (cal.pending.length ? ', 협의 중 항목 별도' : '') + ')');
      L.push('계약금 ' + won(payS.deposit) + ' (기본 트림 50% 고정) · 잔금 ' + won(payS.balance) + ' (옵션 추가금 반영)');
      var payLine = payLineText();
      if (payLine) L.push('결제·증빙: ' + payLine);
      if (depPaidOn()) L.push('잔금 안내: ' + paidBalanceNote(cal));
      /* 설치 희망일 1~3순위 — 빈 순위는 생략 (확정 고객은 확정 설치일 한 줄) */
      if (datesLocked){
        L.push('확정 설치일: ' + pdFmtInstall() + (installTime ? ' ' + installTime : ''));
      } else {
        var pdLn = O.pdLine(sel);
        if (pdLn) L.push('설치 희망: ' + pdLn);
      }
      L.push('선택 링크: ' + resultUrl());
      return L.join('\n');
    }
    function resultHtml(cal){
      var smsHref = 'sms:01030015906?&body=' + encodeURIComponent(smsText(cal));
      var payLine = payLineText();
      var paidNote = depPaidOn() ? paidBalanceNote(cal) : '';
      var dateLine = datesLocked
        ? '<div class="aires-pay aires-date" id="aiResDate"><span>확정 설치일</span><b>' + esc(pdFmtInstall()) + (installTime ? ' ' + esc(installTime) : '') + '</b></div>'
        : '';
      return '<section class="aic" aria-label="제작 요청 완료">'
        + '<div class="aires-top"><span class="aires-badge">' + ICON_CHECK + ' 제작 요청 완료' + (resultAt ? ' · ' + esc(resultAt) : '') + '</span><span class="aiceyebrow">YOUR CHOICE</span></div>'
        + '<h2 class="aic-h">고르신 옵션표</h2>'
        + '<p class="aic-sub">' + esc(contract.n || '고객') + ' 님, 고르신 내부 분위기와 금액을 한눈에 확인해 주세요.</p>'
        + '<div class="adesc-list">' + descHtml(true) + '</div>'
        + (payLine ? '<div class="aires-pay"><span>결제 · 증빙</span><b>' + esc(payLine) + '</b></div>' : '')
        + (paidNote ? '<div class="aires-pay"><span>잔금 안내</span><b>' + esc(paidNote) + '</b></div>' : '')
        + dateLine
        + '</section>'
        + '<section class="aic" aria-label="금액">'
        + '<span class="aiceyebrow">PRICE</span><h2 class="aic-h">금액</h2>'
        + '<p class="aic-sub">부가세 포함 금액입니다.</p>'
        + summaryHtml(cal)
        + '</section>'
        + '<div class="aires-acts">'
        + '<button type="button" class="aibtn primary fluid" data-act="editAgain">선택 수정하기</button>'
        + reqBtnHtml()
        + '<a class="aibtn ghost fluid" href="' + esc(O.simUrl(contract, sel)) + '" target="_blank" rel="noopener">3D로 내 부스 크게 보기 ↗</a>'
        + '<a class="aibtn ghost fluid" href="' + esc(smsHref) + '" data-allin-sms="1">문자로 베오방음에 보내기</a>'
        + '<button type="button" class="aibtn ghost fluid" data-act="copyResult">결과 링크 복사</button>'
        + '</div>'
        + '<p class="ares-door" id="aiResDoor"><span>문 위치</span><b>' + esc(O.doorText(contract, sel)) + ' · 문 폭\u00a0' + O.won(contract.dw) + '\u00a0㎜</b></p>';
    }

    /* ---------------- 하단 바 · 확인 시트 ---------------- */
    function updateBar(cal){
      var c = $('aiBarCombo'); if (c) c.textContent = comboSelShort();
      var l1 = $('aiBarL1');
      if (l1) l1.innerHTML = '옵션 추가 <b>+' + won(cal.add) + '</b>' + (cal.pending.length ? ' · 협의 중 ' + cal.pending.length + '건' : '');
      var l2 = $('aiBarL2');
      if (l2) l2.innerHTML = '최종 금액 <b>' + won(cal.total) + '</b>';
      var btn = $('aiBtnDone');
      if (btn) btn.textContent = '이대로 제작 요청!';
    }
    function bindMemo(){
      var rq = $('aiRq');
      if (!rq) return;
      rq.addEventListener('input', function(){
        if (rq.value.length > 300) rq.value = rq.value.slice(0, 300);
        sel.rq = rq.value;
        var c = $('aiRqCount'); if (c) c.textContent = rq.value.length + ' / 300';
        saveSel();
      });
    }
    /* ---------------- 제작 전 4줄 최종 확인 ---------------- */
    /* 내경 높이 정본 — 외고 − 217mm.
       골조 200 + 강화마루 8T + 천장 아트보드 9T = 217mm (바닥 90 + 천장 세움띠 110 = 골조 200 · 벽체 안쪽 강화마루 8T · 천장 아트보드 9T 마감 차감).
       2026-12-28 대표 확정(#53571 · #53617 · #53622 · #53593). 공개 화면에는 두께 수치 없이 「약 1,533 mm」처럼 약 표기만 하고,
       h 가 없거나 0 이하면 높이를 표시하지 않는다(가로 × 세로만). */
    var INNER_H_DROP = 217;
    function innerH(c){
      var h = Number(c && c.h);
      return (isFinite(h) && h > INNER_H_DROP) ? Math.round(h - INNER_H_DROP) : 0;
    }
    /* 실시공 내경 — care-beta.html 스펙 카드 · blueprint.html 고객용 A-101(artW/artD)과 1mm 까지 같다.
       외경에서 벽체(110 / 2중 220)와 내부 아트보드 마감(양쪽 9+9=18)을 뺀 실제 마감 내경.
       슈퍼싱글 (W-238)×(D-238) · 플러스 문 면(ds) 방향 -348 · 더블 (W-458)×(D-458). */
    var INNER_FINISH_DROP = 18;
    function innerOf(c, g, doorSide){
      var ih = innerH(c);
      var ds = doorSide || 'front';
      function fin(k){ return 110 + ((/더블/.test(g) || (/플러스/.test(g) && k === ds)) ? 110 : 0); }
      return { w: c.w - fin('left') - fin('right') - INNER_FINISH_DROP,
               d: c.d - fin('back') - fin('front') - INNER_FINISH_DROP, h: ih };
    }
    function finishLine(){
      if (sel.fin === 'art') return '02 투톤 · 상단 ' + O.art(sel.ab).label + ' / 하단 ' + O.art(sel.low).label;
      var stkLn = slatStockLabel(sel.sl);
      if (sel.fin === 'slat') return '03 시그니처 · 상단 ' + O.art(sel.ab).label + ' / 하단 세로결 ' + O.slat(sel.sl).label + (stkLn ? ' · ' + stkLn : '');
      return '01 스탠다드 · 아트보드 ' + O.art(sel.ab).label + ' · 라인타공 ' + O.slat(sel.sl).label + ' (' + O.slat(sel.sl).code + ')' + (stkLn ? ' · ' + stkLn : '');
    }
    function finalChecksHtml(cal){
      var g = O.grade(contract.g).label;
      var inner = innerOf(contract, g, O.doorOf(contract, sel).ds);
      var payLine = payLineText();
      var paidNote = depPaidOn() ? paidBalanceNote(cal) : '';
      return '<div class="aisheet-block aiconfirm" id="aiFinalCheck">'
        + '<h3>제작 전 최종 확인 · 4가지를 모두 확인해 주세요</h3>'
        + '<label class="aick"><input type="checkbox" data-conf="1"><span><b>① 규격 · 외고</b>'
        + '<span class="aick-dim"><em>외경</em> ' + esc(g + ' · ' + O.won(contract.w) + '\u00a0×\u00a0' + O.won(contract.d) + '\u00a0×\u00a0' + O.won(contract.h) + '\u00a0㎜') + '</span>'
        + '<span class="aick-dim"><em>내경</em> ' + esc(O.won(inner.w) + '\u00a0×\u00a0' + O.won(inner.d) + (inner.h ? '\u00a0×\u00a0약 ' + O.won(inner.h) + '\u00a0㎜' : '\u00a0㎜')) + '</span>'
        + '</span></label>'
        + '<label class="aick"><input type="checkbox" data-conf="2"><span><b>② 문 위치 · 경첩 · 문 폭</b>' + esc(doorSummaryText()) + '</span></label>'
        + '<label class="aick"><input type="checkbox" data-conf="3"><span><b>③ 내부 마감 · 아트보드</b>' + esc(finishLine()) + '</span></label>'
        + '<label class="aick"><input type="checkbox" data-conf="4"><span><b>' + (depPaidOn() ? '④ 총액 · 잔금' : '④ 총액 · 결제/증빙') + '</b>' + esc('최종 금액 ' + won(cal.total) + ' (부가세 포함)' + (depPaidOn() ? ' · ' + paidNote : (payLine ? ' · ' + payLine : ' · 결제 방법 미선택'))) + '</span></label>'
        + '</div>'
        + '<p class="aiconfirm-warn" id="aiConfWarn" role="status" aria-live="polite" hidden>위 4가지를 모두 확인하신 뒤에 요청해 주세요.</p>';
    }
    function confUnchecked(){
      var cbs = sheetIn.querySelectorAll('[data-conf]'), out = [];
      for (var i = 0; i < cbs.length; i++) if (!cbs[i].checked) out.push(cbs[i]);
      return out;
    }
    function confWarn(miss){
      var w = $('aiConfWarn');
      if (w) w.hidden = !miss.length;
      var locks = sheetIn.querySelectorAll('.aick');
      for (var i = 0; i < locks.length; i++) locks[i].classList.remove('is-warn');
      for (var j = 0; j < miss.length; j++){
        var lb = miss[j].closest ? miss[j].closest('.aick') : null;
        if (lb) lb.classList.add('is-warn');
      }
      if (miss.length && miss[0].focus){ try { miss[0].focus(); } catch (e){} }
      toast('제작 전 최종 확인 4가지를 모두 체크해 주세요');
    }
    function openSheet(){
      var cal = O.compute(contract, sel);
      var url = resultUrl();
      var payLine = payLineText();
      var smsHref = 'sms:01030015906?&body=' + encodeURIComponent(smsText(cal));
      sheetIn.innerHTML = '<div class="aisheet-grab" aria-hidden="true"></div>'
        + '<div class="aisheet-h"><div class="ttl"><span class="aiceyebrow">FINAL CHECK</span><h2 id="aiSheetTitle">이대로 제작 요청할까요?</h2></div>'
        + '<button type="button" class="aix" data-aisheet="close">닫기</button></div>'
        + finalChecksHtml(cal)
        + sheetDatesHtml()
        + '<div class="aisheet-block"><h3>고르신 분위기 · 옵션</h3>' + descHtml(true) + '</div>'
        + (payLine ? '<div class="aisheet-block"><h3>결제 · 증빙</h3><div class="aisheet-pay"><b>' + esc(payLine) + '</b></div></div>' : '')
        + '<div class="aisheet-block"><h3>금액</h3>' + summaryHtml(cal) + '</div>'
        + '<div class="aisheet-actions">'
        + reqBtnHtml()
        + '<a class="aibtn ghost fluid" href="' + esc(smsHref) + '" data-allin-sms="1">문자로 베오방음에 보내기</a>'
        + '<button type="button" class="aibtn ghost fluid" id="aiSheetCopy">결과 링크 복사</button>'
        + '<input class="aisheet-url" id="aiSheetUrl" readonly value="' + esc(url) + '" aria-label="결과 링크">'
        + '<button type="button" class="aibtn ghost fluid" data-aisheet="close">더 고르기</button>'
        + '</div>'
        + '<p class="aisheet-note">위 4가지를 확인하신 뒤 「제작 요청 접수하기」를 누르시면 문자를 보내지 않아도 바로 접수됩니다. 문자로 보내거나 결과 링크를 복사해 보내셔도 확인 후 제작에 들어갑니다.</p>';
      sheet.hidden = false;
      document.body.style.overflow = 'hidden';
    }
    function closeSheet(){
      sheet.hidden = true;
      document.body.style.overflow = '';
    }

    /* ---------------- 선택 동작 ---------------- */
    function applyAct(act, v){
      if (!sel) return;
      var inc = contract.i || {};
      if (act === 'preset') {
        var p = O.presetOf(v);
        if (!p) return;
        sel.fin = p.set.fin; sel.ab = p.set.ab; sel.fl = p.set.fl;
        if (p.set.fin === 'art') { sel.low = p.set.low; sel.sl = p.set.sl; sel.s2 = 0; sel.sf2 = ''; }
        else if (p.set.fin === 'slat') {
          sel.sl = p.set.sl;
          if (O.TONE_SLAT.indexOf(sel.sl) < 0) sel.sl = 'oak';
          sel.s2 = 0; sel.sf2 = '';
        } else { sel.sl = p.set.sl; }
      } else if (act === 'fin') {
        sel.fin = v;
        if (v === 'slat') {
          if (O.TONE_SLAT.indexOf(sel.sl) < 0) sel.sl = 'oak';
          sel.s2 = 0; sel.sf2 = '';
        } else if (v === 'art') {
          sel.s2 = 0; sel.sf2 = '';
        }
      } else if (act === 'ab') sel.ab = v;
      else if (act === 'low') sel.low = v;
      else if (act === 'sl') sel.sl = v;
      else if (act === 'sf') {
        var old = sel.sf;
        sel.sf = v;
        if (sel.s2 && sel.sf2 === v) sel.sf2 = old;
      } else if (act === 'sf2') {
        if (v !== sel.sf) sel.sf2 = v;
      } else if (act === 's2') {
        if (inc.s2 || sel.fin !== 'off') return;
        if (sel.s2) { sel.s2 = 0; sel.sf2 = ''; }
        else { sel.s2 = 1; sel.sf2 = sel.sf2 && sel.sf2 !== sel.sf ? sel.sf2 : otherFace(sel.sf); }
      } else if (act === 'win') { if (!(inc.win && inc.win !== 'none')) sel.win = v; }
      else if (act === 'da') { if (!O.lockedDoor(contract)) sel.da = v; }
      else if (act === 'hg') { if (!O.lockedDoor(contract)) sel.hg = v; }
      else if (act === 'wp') sel.wp = v;
      else if (act === 'pr') { if (!(inc.pr && inc.pr !== 'none')) sel.pr = v; }
      else if (act === 'fl') sel.fl = v;
      else if (act === 'li') { if (O.lowCeiling(contract)) return; if (!inc.li && !((v === 'rail' || v === 'rail_u') && !O.railAllowed(contract))) sel.li = v; }
      else if (act === 'lt') sel.lt = v;
      else if (act === 'fm') { if (inc.fm) return; sel.fm = sel.fm ? 0 : 1; }
      else if (act === 'fv') { if (inc.fv || contract.g !== 'double') return; sel.fv = sel.fv ? 0 : 1; }
      else if (act === 'cq') {
        var i = sel.cq.indexOf(v);
        if (i >= 0) sel.cq.splice(i, 1); else sel.cq.push(v);
      } else if (act === 'pay') {
        if (v === 'card') {
          if (sel.rcpt || sel.rcptNote) rcptMemo = { rcpt: sel.rcpt, rcptNote: sel.rcptNote || '' };
          sel.pay = 'card'; sel.rcpt = ''; sel.rcptNote = '';
        } else {
          sel.pay = 'bank';
          if (!sel.rcpt && rcptMemo && rcptMemo.rcpt) { sel.rcpt = rcptMemo.rcpt; sel.rcptNote = rcptMemo.rcptNote || ''; }
        }
      } else if (act === 'rcpt') {
        if (sel.rcpt !== v) sel.rcptNote = '';
        sel.rcpt = v;
        rcptMemo = { rcpt: sel.rcpt, rcptNote: sel.rcptNote || '' };
      } else if (act === 'pdtime') {
        /* 설치 희망일 시간대 칩 — data-v="<순위>:<am|pm|any>" */
        var pvx = String(v || '').split(':');
        var pri = Math.round(Number(pvx[0])) - 1;
        var ptv = pvx[1];
        if (datesLocked || pri < 0 || pri >= O.PD_RANKS || !O.PD_TIME_LABEL[ptv]) return;
        sel.pd[pri].t = ptv;
      }
      sel = O.normalizeSel(sel, contract);
      clearDone();
      saveSel();
      if (act === 'pay' || act === 'rcpt'){
        syncPay();
      } else {
        render();
      }
      if (opts.onSelChange){ try { opts.onSelChange(sel); } catch (e){} }
      var back = v ? el.querySelector('[data-act="' + act + '"][data-v="' + v + '"]') : el.querySelector('[data-act="' + act + '"]');
      if (back && back.focus) { try { back.focus({ preventScroll: true }); } catch (e){} }
    }

    /* 2026-12-28 STICKY STUDIO — 모바일에서 미리보기 카드가 상단 헤더 아래에 고정(is-stuck)됐을 때만 모서리·그림자를 바꾼다 */
    var stuckRaf = 0;
    function syncStuck(){
      stuckRaf = 0;
      if (!pvCard || !aiRoot) return;
      var mobile = window.innerWidth < 1024;
      var top = parseFloat(getComputedStyle(pvCard).top) || 0;
      var r = pvCard.getBoundingClientRect();
      var on = mobile && r.top <= top + 0.5 && r.top > top - 2;
      if (on !== aiRoot.classList.contains('is-stuck')) aiRoot.classList.toggle('is-stuck', on);
    }
    function queueStuck(){ if (!stuckRaf) stuckRaf = requestAnimationFrame(syncStuck); }
    /* 2026-12-28 인앱 슬림(#54457) — 모바일(≤1023px)에서는 무드 칩 줄(#aiPvChips)을 sticky 카드 밖(바로 아래 일반 흐름)으로 옮긴다.
       스크롤해 옵션을 고를 때 sticky 높이를 차지하지 않게 하고, 데스크톱에서는 카드 안(기존 그대로)으로 되돌린다. */
    function placeChips(){
      var chips = $('aiPvChips'); if (!chips || !pvCard || !pvCard.parentNode) return;
      if (window.innerWidth < 1024){
        if (chips.parentNode !== pvCard.parentNode || chips.previousElementSibling !== pvCard){
          pvCard.parentNode.insertBefore(chips, pvCard.nextSibling);
        }
      } else if (chips.parentNode !== pvCard){
        pvCard.insertBefore(chips, $('aiPvHint'));
      }
    }
    placeChips();
    window.addEventListener('scroll', queueStuck, { passive: true });
    window.addEventListener('resize', function(){ placeChips(); queueStuck(); }, { passive: true });

    function gotoEdit(){
      mode = 'edit'; resultAt = '';
      clearDone();
      saveSel();
      try {
        var u = location.pathname + (token ? '?token=' + encodeURIComponent(token) + '&c=' : '?c=') + O.encodeContract(contract);
        history.replaceState(null, '', u);
      } catch (e){}
      render();
      if (opts.onModeChange){ try { opts.onModeChange('edit', sel, ''); } catch (e){} }
      try { el.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (e){}
    }

    function bindDates(){
      if (datesLocked) return;
      var inps = el.querySelectorAll('[data-pd]');
      for (var i = 0; i < inps.length; i++) bindPdInput(inps[i]);
    }
    function bindPdInput(inp){
      if (!inp || inp.__pdWired) return;
      inp.__pdWired = true;
      var sync = function(){
        var rank = Math.round(Number(inp.getAttribute('data-pd')) || 0) - 1;
        if (rank < 0 || rank >= O.PD_RANKS) return;
        var v = String(inp.value || '').trim();
        if (v && !pdValidValue(v)){
          /* 과거·너무 이른 날짜는 받지 않는다(min 속성과 같은 기준) */
          inp.value = ''; v = '';
          toast('내일 이후 날짜부터 선택하실 수 있습니다');
        }
        if (sel.pd[rank].d === v) return;
        sel.pd[rank].d = v;
        clearDone();
        saveSel();
        if (opts.onSelChange){ try { opts.onSelChange(sel); } catch (e){} }
      };
      inp.addEventListener('input', sync);
      inp.addEventListener('change', sync);
    }
    function render(){
      if (!contract || !sel) return;
      var isResult = mode === 'result';
      var cal = O.compute(contract, sel);
      if (isResult) {
        body.innerHTML = resultHtml(cal);
        bar.hidden = true;
        document.body.classList.remove('ai-bar-on');
        if (pv.mode !== '3d') setPvMode('3d');
      } else {
        body.innerHTML = doorSection() + moodSection() + detailSection() + requestSection()
          + (depPaidOn() ? paidNoteHtml(cal) : paymentSection()) + datesSection()
          + '<p class="ainline-note">' + (depPaidOn()
              ? '마음에 드는 분위기를 고르시고' + (datesLocked ? '' : ', 설치 희망일을 적어 주신 뒤') + ' 아래 <b>이대로 제작 요청!</b> 버튼을 눌러 주세요. 계약에 없는 옵션은 최종 확인 후 안내드립니다.'
              : '마음에 드는 분위기를 고르시고, 결제 방법과 받으실 증빙' + (datesLocked ? '' : ', 설치 희망일') + '을 고르신 뒤 아래 <b>이대로 제작 요청!</b> 버튼을 눌러 주세요. 계약에 없는 옵션은 최종 확인 후 안내드립니다.') + '</p>';
        bindMemo();
        bindPayNote();
        bindDates();
        syncCardReq();
        bar.hidden = false;
        updateBar(cal);
        document.body.classList.add('ai-bar-on');
      }
      syncPvCard();
      if (pv.mode === '3d'){ ensurePv3d(); pvPostApply(); }
      queueStuck();
    }

    /* ---------------- 이벤트 ---------------- */
    el.addEventListener('click', function(e){
      var tg = e.target;
      /* 3D 스크롤 게이트 · 돌려보기 종료 · 크게 보기(전체 화면) */
      var pva = tg.closest ? tg.closest('[data-pvact]') : null;
      if (pva){
        var act3 = pva.getAttribute('data-pvact');
        if (act3 === 'live') setPvLive(true);
        else if (act3 === 'liveoff') setPvLive(false);
        else if (act3 === 'full') setPvFull(true);
        else if (act3 === 'fulloff') setPvFull(false);
        return;
      }
      var pvb = tg.closest ? tg.closest('[data-pv]') : null;
      if (pvb) { setPvMode(pvb.getAttribute('data-pv')); return; }
      var sb = tg.closest ? tg.closest('[data-aisheet]') : null;
      if (sb && sb.getAttribute('data-aisheet') === 'close') { closeSheet(); return; }
      if (tg.id === 'aiSheetCopy'){
        if (sheet && !sheet.hidden){
          var missC = confUnchecked();
          if (missC.length){ confWarn(missC); return; }
        }
        copyText(resultUrl(), '결과 링크를 복사했습니다');
        markRequested();
        var inp = $('aiSheetUrl'); if (inp) { inp.focus(); try { inp.select(); } catch (err){} }
        return;
      }
      var rqB = tg.closest ? tg.closest('[data-act="reqSubmit"]') : null;
      if (rqB) {
        reqSubmit(rqB, !!(sheet && !sheet.hidden && sheetIn.contains(rqB)));
        return;
      }
      var sms = tg.closest ? tg.closest('[data-allin-sms]') : null;
      if (sms) {
        if (sheet && !sheet.hidden){
          var missS = confUnchecked();
          if (missS.length){ e.preventDefault(); confWarn(missS); return; }
        }
        /* sms: 는 대체 경로 — 문자 앱을 여는 순간이 아니라 실제로 보낸 뒤 「문자를 보냈어요」로 요청 완료를 표시한다 */
        smsFeedback(sms, smsText(O.compute(contract, sel)));
        return;
      }
      var smsSentB = tg.closest ? tg.closest('[data-act="smsSent"]') : null;
      if (smsSentB) {
        markRequested();
        smsSentB.disabled = true;
        smsSentB.textContent = "✓ 보냈어요 — 요청 완료로 표시했습니다";
        return;
      }
      var smsC = tg.closest ? tg.closest('[data-sms-copy]') : null;
      if (smsC) {
        var okS = copyPlain(smsText(O.compute(contract, sel)));
        var hS = smsC.closest('.sms-fb') ? smsC.closest('.sms-fb').querySelector('.sms-fb-h span') : null;
        if (hS) hS.textContent = okS ? '선택 내용을 다시 복사했어요!' : '복사가 안 됐어요 — 길게 눌러 직접 복사해 주세요.';
        toast(okS ? '선택 내용을 복사했습니다' : '복사가 안 됐어요 — 길게 눌러 직접 복사해 주세요');
        return;
      }

      var cp = tg.closest ? tg.closest('[data-act="copyAcct"]') : null;
      if (cp){ copyText('기업은행 301-115608-04-019', '계좌번호를 복사했습니다'); return; }

      var b = tg.closest ? tg.closest('[data-act]') : null;
      if (!b) return;
      var act = b.getAttribute('data-act'), v = b.getAttribute('data-v') || '';
      if (act === 'cardReq') {
        if (typeof opts.onCardReq === 'function'){ try { opts.onCardReq(); } catch (e){} }
        return;
      }
      if (act === 'copyResult') { copyText(resultUrl(), '결과 링크를 복사했습니다'); markRequested(); return; }
      if (act === 'editAgain') { gotoEdit(); return; }
      if (act === 'memoToggle') { memoOpen = !memoIsOpen(); render(); return; }
      if (act === 'openSheet') { openSheet(); return; }
      applyAct(act, v);
    });
    sheet.addEventListener('click', function(e){
      if (e.target === sheet) closeSheet();
    });
    sheet.addEventListener('change', function(e){
      var cb = e.target;
      if (!cb || !cb.hasAttribute || !cb.hasAttribute('data-conf')) return;
      var lb = cb.closest ? cb.closest('.aick') : null;
      if (lb && cb.checked) lb.classList.remove('is-warn');
      if (!confUnchecked().length){
        var w = $('aiConfWarn'); if (w) w.hidden = true;
        var locks = sheetIn.querySelectorAll('.aick.is-warn');
        for (var i = 0; i < locks.length; i++) locks[i].classList.remove('is-warn');
      }
    });
    document.addEventListener('keydown', function(e){
      if (e.key === 'Escape' && sheet && !sheet.hidden) closeSheet();
      if (e.key === 'Escape'){ var b3 = $('aiPv3d'); if (b3 && b3.classList.contains('is-full')) setPvFull(false); }
    });

    /* ---------------- 시작 ---------------- */
    render();

    return {
      getContract: function(){ return contract; },
      getSel: function(){ return sel; },
      getMode: function(){ return mode; },
      getResultAt: function(){ return resultAt; },
      getCal: function(){ return O.compute(contract, sel); },
      getDatesLocked: function(){ return datesLocked; },
      getSmsText: function(){ return smsText(O.compute(contract, sel)); },
      setPvMode: setPvMode,
      openSheet: openSheet,
      closeSheet: closeSheet,
      syncCardReq: syncCardReq,
      el: el
    };
  }

  root.BEOCareAllIn = { version: '20261229c', create: create, restore: restore };
})(typeof window !== 'undefined' ? window : this);
