/* =========================================================================
   BEO SOUNDPROOF — 3D 견적 시뮬레이터 (베타) : 폰 화면 정리
   -------------------------------------------------------------------------
   2026-12-08 대표 지시 (#14748 · #14759)
     "고객이 드래그해서 내리기 너무 좁다 3D. 안 볼 때는 축소로 할까?"
     "768px 미만에서는 스크롤 시 3D 자동 축소 + 슬림 하단 바"
   2026-12-09 대표 지시 (#15201) — "왜 3D가 밑으로 드래그하면 자동으로 접히냐.
     접히는 건 원하는 사람한테만. 접히면 볼 수가 없잖아."
     → 스크롤에 따른 자동 접힘은 없앴습니다. 3D는 항상 보이고,
       '3D 접기'를 누르거나 미니 바를 눌러야만 접히고 펴집니다.

   ① (2026-12-09 이후) 옵션을 내려도 3D는 그대로 — 접기는 오직 버튼으로만.
   ② 하단 고정 바는 '기본 정가 + 상담 CTA' 한 줄만 남기고,
      '상담 신청서 · 카카오톡 상담' 두 버튼은 옵션 스크롤 맨 아래로 옮깁니다.
   ③ 768px 이상(태블릿 좌우 분할)에서는 두 기능 모두 꺼지고 원래 자리로 돌아갑니다.

   본 스크립트는 화면만 다룹니다 — 가격·3D 계산은 건드리지 않습니다.
   ========================================================================= */
(function () {
  'use strict';

  var MQ = window.matchMedia('(max-width: 767px)');
  var app = document.querySelector('.app');
  var stage = document.getElementById('stage');
  var panelBody = document.getElementById('panelBody');
  var panelFoot = document.querySelector('.panel-foot');
  var miniBar = document.getElementById('stageMini');
  var collapseBtn = document.getElementById('stageCollapse');
  if (!app || !stage || !panelBody || !panelFoot) return;

  var splitNote = panelFoot.querySelector('.pf-split');
  var pfLinks = panelFoot.querySelector('.pf-links');
  /* 2026-12-16 사업자정보 고지(이용약관 링크 + 상호·사업자등록번호·통신판매업 신고번호·주소)
     — 폰에서는 하단 고정 바가 두꺼워지지 않도록, 옵션 스크롤 맨 아래(tail)로 같이 옮깁니다. */
  var pfLegal = panelFoot.querySelector('.pf-legal');
  var pfBiz = panelFoot.querySelector('.pf-biz');
  var manualUntil = 0;
  var miniOn = false;
  var tail = null;

  /* ---------------------------------------------------------------- ② 하단 바 */
  function buildTail() {
    if (tail) return tail;
    tail = document.createElement('div');
    tail.className = 'pf-tail';
    tail.setAttribute('aria-label', '상담 신청 · 카카오톡 상담');
    return tail;
  }
  function toMobileFoot() {
    /* 보조 버튼 두 개를 옵션 스크롤 맨 아래로 옮긴다 (복제 아님 — 같은 노드)
       패널 본문은 나중에 한 번 더 그려지므로(buildPanel), 그때마다 다시 붙인다. */
    if (!pfLinks || !panelBody) return;
    var t = buildTail();
    if (splitNote) t.appendChild(splitNote);
    t.appendChild(pfLinks);
    if (pfLegal) t.appendChild(pfLegal);
    if (pfBiz) t.appendChild(pfBiz);
    if (!t.parentNode) panelBody.appendChild(t);
    else if (t.parentNode !== panelBody) panelBody.appendChild(t);
    /* 링크가 문서에 다시 붙었으니 '지금 사양' 주소를 다시 계산하게 알린다
       (configurator-beta.js — 이동 중에는 #ctaQuote 가 문서에서 떨어져 있어
        사양이 빈 quote.html 로 남던 문제) */
    window.dispatchEvent(new CustomEvent('beo:footmoved'));
  }
  /* 옵션 패널이 다시 그려져 tail 이 지워지면 곧바로 되붙인다 */
  if (window.MutationObserver) {
    var guard = false;
    new MutationObserver(function () {
      if (guard || !MQ.matches) return;
      if (tail && panelBody.contains(tail)) return;
      guard = true;
      window.setTimeout(function () { guard = false; toMobileFoot(); }, 0);
    }).observe(panelBody, { childList: true });
  }
  function toDesktopFoot() {
    /* 순서를 지켜야 합니다 (2026-12-14 안정화) — pfLinks 가 tail 안에 있는 상태에서
       insertBefore(splitNote, pfLinks) 를 부르면 '그 노드는 이 부모의 자식이 아니다' 로
       던지고, 아래 줄이 실행되지 않아 하단 바가 tail 에 남는 채로 깨졌습니다.
       먼저 pfLinks 를 panelFoot 으로 옮기고, 그 다음 splitNote 를 그 앞에 꿒습니다. */
    if (pfLinks && pfLinks.parentNode !== panelFoot) {
      panelFoot.appendChild(pfLinks);
    }
    if (splitNote && splitNote.parentNode !== panelFoot) {
      panelFoot.insertBefore(splitNote, pfLinks || null);
    }
    /* 고지 두 줄은 panelFoot 의 마지막 자식 순서(legal → biz)를 그대로 되돌립니다 */
    if (pfLegal && pfLegal.parentNode !== panelFoot) panelFoot.appendChild(pfLegal);
    if (pfBiz && pfBiz.parentNode !== panelFoot) panelFoot.appendChild(pfBiz);
    if (tail && tail.parentNode) tail.parentNode.removeChild(tail);
  }

  /* ---------------------------------------------------------------- ① 3D 접기 */
  function setMini(on, manual) {
    if (!MQ.matches) {
      document.body.classList.remove('is-stage-mini');
      if (miniBar) miniBar.setAttribute('aria-expanded', 'true');
      if (collapseBtn) collapseBtn.setAttribute('aria-pressed', 'false');
      return;
    }
    document.body.classList.toggle('is-stage-mini', !!on);
    if (miniBar) miniBar.setAttribute('aria-expanded', on ? 'false' : 'true');
    if (collapseBtn) collapseBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (manual) manualUntil = Date.now() + 2600;
    /* 3D 모듈(configurator.js · configurator-beta.js)에 접힘 상태 변화를 알립니다 —
       전환 동안의 리사이즈 폭주 차단, 접힌 동안 렌더 정지, 전체화면 우선 해제에 씁니다.
       상태가 실제로 바뀔 때만 보냅니다(첫 진입의 setMini(false) 는 보내지 않음). */
    if (miniOn !== !!on) {
      miniOn = !!on;
      try { window.dispatchEvent(new CustomEvent('beo:stagemini', { detail: { on: !!on } })); } catch (_) {}
    }

    /* 스테이지 높이가 바뀌면 3D 캔버스 비율도 다시 잡아 준다 */
    window.setTimeout(function () {
      window.dispatchEvent(new Event('resize'));
    }, 360);
  }

  if (miniBar) {
    miniBar.addEventListener('click', function () {
      setMini(false, true);
      if (panelBody) panelBody.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }
  if (collapseBtn) {
    collapseBtn.addEventListener('click', function () {
      setMini(true, true);
    });
  }

  /* 옵션을 내려도 3D는 접히지 않습니다 (2026-12-09 대표 지시 — 접기는 버튼으로만) */

  /* ---------------------------------------------------- 화면 폭이 바뀔 때 정리 */
  function apply() {
    if (MQ.matches) {
      toMobileFoot();
      setMini(false, false);
    } else {
      toDesktopFoot();
      document.body.classList.remove('is-stage-mini');
    }
  }
  if (MQ.addEventListener) MQ.addEventListener('change', apply);
  else if (MQ.addListener) MQ.addListener(apply);
  apply();

  /* ------------------------------------------- 미니 바에 지금 트림·치수 미러링 */
  var badgeModel = document.getElementById('badgeModel');
  var badgeDim = document.getElementById('badgeDim');
  var smModel = document.getElementById('smModel');
  var smDim = document.getElementById('smDim');
  function mirror() {
    if (smModel && badgeModel) smModel.textContent = badgeModel.textContent;
    if (smDim && badgeDim) smDim.textContent = badgeDim.textContent;
  }
  if (window.MutationObserver && badgeModel && badgeDim) {
    var mo = new MutationObserver(mirror);
    mo.observe(badgeModel, { childList: true, characterData: true, subtree: true });
    mo.observe(badgeDim, { childList: true, characterData: true, subtree: true });
  }
  mirror();
})();
