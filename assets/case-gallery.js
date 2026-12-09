/* =========================================================================
   BEO SOUNDPROOF — 시공사례 다중 컷 갤러리 (베타 전용)
   -------------------------------------------------------------------------
   목록(`#gallery .shot`)은 현장당 대표 1장만 두고, 카드를 누르면 그 현장의
   여러 컷을 좌우 스와이프 · 화살표 · 점 인디케이터로 넘겨 봅니다.

   · 사진은 이미 저장소 `assets/` 에 있는 같은 현장 컷만 묶었습니다.
     (없는 사진을 지어내지 않습니다 — 컷이 1장인 현장은 1장 그대로.)
   · 현장을 추가하려면 아래 CASES 에 항목을 넣고, index-beta.html 의
     해당 <figure> 에 data-case="키" 만 붙이면 됩니다.
   · 2026-12-08
   ========================================================================= */
(function () {
  'use strict';

  var A = 'assets/';
  var CASES = {
    /* 수원 세류동 보컬학원 — 외관 + 내부 2컷 */
    'suwon-seoryu': {
      title: '수원 세류동 · 보컬학원',
      cuts: [
        { src: A + 'exterior-complete.jpg', alt: '수원 세류동 보컬학원 부스 외관. 백색 알판 코너와 시스템도어, 열린 문 너머 내부.', cap: '복도 외관 — 백색 알판과 시스템도어, 모서리까지 같은 톤' },
        { src: A + 'interior-academy.jpg', alt: '수원 세류동 보컬학원 부스 내부. 메이플 톤 라인타공과 아트보드, 방음창과 매립등.', cap: '내부 — 메이플 라인타공 한 면과 아트보드 세 면, 방음창' },
        { src: A + 'interior-academy-clean.jpg', alt: '수원 세류동 보컬학원 부스 내부를 반대편에서 본 모습. 라인타공 벽과 아트보드, 창.', cap: '내부 반대편 — 창을 낸 벽과 아트보드 마감' }
      ]
    },
    /* 서울 성동구 프로젝트창 — 천장 개폐 3단 */
    'seongdong-window': {
      title: '서울 성동구 · 프로젝트창',
      cuts: [
        { src: A + 'project-window-main.jpg', alt: '다크 톤 부스 내부. 천장에 개폐형 프로젝트창이 열려 있고 그 너머로 시스템에어컨이 보인다.', cap: '천장 개폐형 프로젝트창 — 열어 두면 시스템에어컨 바람이 들어옵니다' },
        { src: A + 'project-window-open.jpg', alt: '우드 톤 라인타공 천장에 설치한 프로젝트창이 완전히 열린 모습.', cap: '창 전체를 위로 열어 둔 상태' },
        { src: A + 'project-window-closed.jpg', alt: '프로젝트창을 닫은 부스 내부. 창 너머로 천장 시스템에어컨 취출구가 보인다.', cap: '닫으면 원래 방음 상태로 — 창 너머로 취출구가 보입니다' }
      ]
    },
    /* 서울 강남구 청력검사실 — 외관 + 내부(검사시창) */
    'gangnam-clinic': {
      title: '서울 강남구 · 청력검사실',
      cuts: [
        { src: A + 'clinic-exterior.jpg?v=7', alt: '서울 강남구 청력검사실 부스 외관. 흰 창틀 검사시창과 시스템도어, 우드 톤 하부 마감.', cap: '외관 — 흰 창틀 검사시창과 시스템도어' },
        { src: A + 'clinic-interior-window.jpg', alt: '청력검사실 내부. 검사시창과 선반, 화이트 라인타공 벽.', cap: '내부 — 검사시창 맞은편 선반과 라인타공 마감' }
      ]
    },
    /* 천안 — 방송용 내부 + 블랙 패널/화이트 리브 */
    'cheonan': {
      title: '천안 · 방송용 부스',
      cuts: [
        { src: A + 'interior-door.jpg?v=2', alt: '천안 아파트 방송용 부스 내부. 세 면은 차콜 아트보드, 한 면은 흰 라인타공, 매립 조명.', cap: '내부 — 차콜 아트보드 세 면과 흰 라인타공 한 면' },
        { src: A + 'case-black-panel-rib.jpg', alt: '천안 부스 내부 정면. 검정 천장과 벽 사이로 흰 라인타공 벽이 서 있다.', cap: '정면 — 검정 패널과 흰 리브, COB 매립등' }
      ]
    },
    /* 경기 성남 분당 연오크 청력검사실 — 도어/창 + 벽 톤 */
    'bundang-oak-clinic': {
      title: '경기 성남 분당 · 연오크 검사실',
      cuts: [
        { src: A + 'case-light-oak-corner-door.jpg', alt: '연오크로 마감한 검사실 외관. 열린 도어와 흰 블라인드 창, 흰 하부 마감.', cap: '도어와 시창 — 연오크 상부와 흰 하부, 블라인드' },
        { src: A + 'case-light-oak-wall-tone.jpg', alt: '연오크 검사실 외관을 옆에서 본 모습. 같은 창과 벽 톤.', cap: '옆에서 본 벽 톤 — 같은 창틀과 스커트' }
      ]
    },
    /* 인천 부평구 오크 검사실 — 정면 + 코너 */
    'bupyeong-oak-clinic': {
      title: '인천 부평구 · 오크 검사실',
      cuts: [
        { src: A + 'case-oak-front-window.jpg', alt: '오크로 마감한 인천 부평구 검사실 외관. 가운데 창에 흰 블라인드.', cap: '정면 — 오크 아트보드와 블라인드 창' },
        { src: A + 'case-oak-corner-door-window.jpg', alt: '같은 오크 검사실을 코너에서 본 모습. 열린 도어와 창.', cap: '코너 — 열린 도어 너머까지 같은 오크 톤' }
      ]
    },
    /* 서울 광진구 화이트 리브 — 선반 두 개 벽 */
    'gwangjin-rib': {
      title: '서울 광진구 · 화이트 리브',
      cuts: [
        { src: A + 'case-white-rib-shelf-pair.jpg', alt: '서울 광진구 화이트 리브 부스 내부. 흰 리브 벽과 선반 두 개, 아트보드.', cap: '내부 — 흰 리브 벽과 선반 두 개' },
        { src: A + 'case-interior-slat-shelves.jpg', alt: '같은 부스 내부를 다른 각도에서 본 모습. 선반 두 개와 콘센트.', cap: '다른 각도 — 선반과 세로 2구 콘센트' }
      ]
    },
    /* 인천 남동 → 서울 금천 이전 설치 — 2컷 */
    'move-namdong-geumcheon': {
      title: '인천 남동 → 서울 금천',
      cuts: [
        { src: A + 'case-move-12.jpg', alt: '인천 남동에서 철거해 서울 금천에 다시 세운 부스. 열린 도어 너머 책상과 창.', cap: '재설치 — 열린 도어 너머 작업 공간' },
        { src: A + 'case-move-13.jpg', alt: '같은 부스 내부. 책상과 모니터, 창.', cap: '내부 — 책상과 모니터, 기존 창 위치 그대로' }
      ]
    },
    /* 서울 구로 → 부천 이전 설치 — 2컷 */
    'move-guro-bucheon': {
      title: '서울 구로 → 부천 · 사무실 재설치',
      cuts: [
        { src: A + 'case-move-27.jpg', alt: '서울 구로에서 옮겨 부천 사무실에 다시 세운 흰 부스. 유리 파티션 옆.', cap: '재설치 — 사무실 유리 파티션 옆에 다시 세운 부스' },
        { src: A + 'case-move-28.jpg', alt: '같은 부스의 글라스 도어. 문 너머로 조명 켜진 내부.', cap: '글라스 도어 — 문 너머까지 그대로 살린 마감' }
      ]
    }
  };

  function ready(fn) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn);
    else fn();
  }

  ready(function () {
    var gallery = document.getElementById('gallery');
    if (!gallery) return;

    var shots = Array.prototype.slice.call(gallery.querySelectorAll('.shot'));
    if (!shots.length) return;

    var SVG = {
      close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18"/><path d="M6 6l12 12"/></svg>',
      prev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
      next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>',
      stack: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h11a5 5 0 0 1 0 10H9"/></svg>'
    };

    var modal = document.createElement('div');
    modal.className = 'cg-modal';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-label', '시공사례 사진 크게 보기');
    modal.innerHTML =
      '<div class="cg-shell">' +
        '<div class="cg-top">' +
          '<span class="cg-kicker">Site Gallery</span>' +
          '<h2 class="cg-title" id="cgTitle"></h2>' +
          '<span class="cg-count" id="cgCount"></span>' +
          '<button type="button" class="cg-close" id="cgClose" aria-label="닫기">' + SVG.close + '</button>' +
        '</div>' +
        '<div class="cg-stage" id="cgStage">' +
          '<div class="cg-track" id="cgTrack"></div>' +
          '<button type="button" class="cg-arrow prev" id="cgPrev" aria-label="이전 사진">' + SVG.prev + '</button>' +
          '<button type="button" class="cg-arrow next" id="cgNext" aria-label="다음 사진">' + SVG.next + '</button>' +
        '</div>' +
        '<div class="cg-bottom">' +
          '<p class="cg-caption" id="cgCap"></p>' +
          '<div class="cg-dots" id="cgDots" role="tablist" aria-label="사진 선택"></div>' +
          '<span class="cg-hint">좌우로 넘겨 보세요</span>' +
        '</div>' +
      '</div>';
    document.body.appendChild(modal);

    var elTitle = modal.querySelector('#cgTitle');
    var elCount = modal.querySelector('#cgCount');
    var elTrack = modal.querySelector('#cgTrack');
    var elStage = modal.querySelector('#cgStage');
    var elPrev = modal.querySelector('#cgPrev');
    var elNext = modal.querySelector('#cgNext');
    var elDots = modal.querySelector('#cgDots');
    var elCap = modal.querySelector('#cgCap');
    var elClose = modal.querySelector('#cgClose');

    var cuts = [];
    var idx = 0;
    var lastFocus = null;

    /* 현장별 여러 컷이 묶인 카드만 이 갤러리가 맡는다.
       data-case 가 없는 카드는 기존 라이트박스(#lbox)가 그대로 열어 전체 사진을 넘겨 봅니다. */
    shots.forEach(function (shot) {
      var img = shot.querySelector('img');
      if (!img) return;
      var caseId = shot.getAttribute('data-case');
      var data = caseId && CASES[caseId];
      if (!data) return;
      shot.setAttribute('role', 'button');
      shot.setAttribute('tabindex', '0');
      shot.setAttribute('aria-label', ((shot.querySelector('figcaption b') || {}).textContent || '시공사례') + ' 사진 크게 보기');
      /* 이 카드는 이 갤러리가 맡는다 — index-beta 의 라이트박스(#lbox)가 같이 열려
         X 를 두 번 눌러야 닫히던 문제 방지 (2026-12-09) */
      shot.setAttribute('data-cg', '1');

      var count = data.cuts.length;
      if (count > 1) {
        var badge = document.createElement('span');
        badge.className = 'cg-badge';
        badge.innerHTML = SVG.stack + count + '컷';
        var ph = shot.querySelector('.ph');
        if (ph) ph.appendChild(badge);
      }

      function open() {
        cuts = data.cuts.slice();
        idx = Math.max(0, Math.min(cuts.length - 1, parseInt(shot.getAttribute('data-cut') || '0', 10) || 0));
        elTitle.textContent = data.title;
        renderDots();
        go(idx, true);
        openModal();
        preloadAll();
      }

      shot.addEventListener('click', function (e) { e.preventDefault(); open(); });
      shot.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
      });
    });

    function renderDots() {
      elDots.innerHTML = '';
      elDots.style.display = cuts.length > 1 ? '' : 'none';
      if (cuts.length < 2) return;
      cuts.forEach(function (c, i) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'cg-dot';
        b.setAttribute('role', 'tab');
        b.setAttribute('aria-label', (i + 1) + '번째 사진');
        b.addEventListener('click', function () { go(i); });
        elDots.appendChild(b);
      });
    }

    /* 이 현장의 컷을 미리 받아 두어 넘길 때 빈 화면이 뜨지 않게 */
    function preloadAll() {
      cuts.forEach(function (c) {
        if (c && c.src) { var im = new Image(); im.src = c.src; }
      });
    }

    function go(i, silent) {
      if (i < 0) i = 0;
      if (i > cuts.length - 1) i = cuts.length - 1;
      idx = i;
      var cut = cuts[i] || { src: '', alt: '', cap: '' };
      /* 슬라이드는 처음 열 때 만들고, 그 뒤로는 이미지 교체 없이 트랙만 움직인다 */
      if (elTrack.children.length !== cuts.length) {
        elTrack.innerHTML = '';
        cuts.forEach(function (c, n) {
          var d = document.createElement('div');
          d.className = 'cg-slide';
          var im = document.createElement('img');
          im.loading = n > 1 ? 'lazy' : 'eager';
          im.decoding = 'async';
          im.src = c.src;
          im.alt = c.alt || '';
          d.appendChild(im);
          elTrack.appendChild(d);
        });
      }
      elTrack.style.transform = 'translate3d(' + (-100 * idx) + '%,0,0)';
      var capHTML = '<b>' + (elTitle.textContent || '') + '</b>' + (cut.cap || '');
      if (!silent && modal.classList.contains('is-in') && elCap) {
        elCap.classList.add('is-switching');
        clearTimeout(capTimer);
        capTimer = setTimeout(function () {
          elCap.innerHTML = capHTML;
          elCap.classList.remove('is-switching');
        }, 130);
      } else {
        elCap.innerHTML = capHTML;
        elCap.classList.remove('is-switching');
      }
      elCount.innerHTML = '<b>' + (idx + 1) + '</b> / ' + cuts.length;
      elPrev.disabled = idx === 0;
      elNext.disabled = idx === cuts.length - 1;
      /* 양옆 컷도 미리 받아 둔다 */
      [idx - 1, idx + 1].forEach(function (n) {
        var c = cuts[n];
        if (c && c.src) { var im = new Image(); im.src = c.src; }
      });
      Array.prototype.forEach.call(elDots.children, function (d, n) {
        d.setAttribute('aria-current', n === idx ? 'true' : 'false');
      });
      if (!silent) {
        var cur = elTrack.children[idx] && elTrack.children[idx].querySelector('img');
        if (cur && !cur.complete) cur.loading = 'eager';
      }
    }

    function openModal() {
      lastFocus = document.activeElement;
      modal.classList.add('is-open');
      document.body.classList.add('cg-locked');
      /* 두 프레임 뒤에 opacity 를 올려야 전환이 걸린다 */
      requestAnimationFrame(function () {
        requestAnimationFrame(function () { modal.classList.add('is-in'); });
      });
      elClose.focus({ preventScroll: true });
    }

    function closeModal() {
      modal.classList.remove('is-in');
      document.body.classList.remove('cg-locked');
      window.setTimeout(function () {
        modal.classList.remove('is-open');
        elTrack.innerHTML = '';
        cuts = [];
      }, 260);
      if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    }

    elClose.addEventListener('click', closeModal);
    elPrev.addEventListener('click', function () { go(idx - 1); });
    elNext.addEventListener('click', function () { go(idx + 1); });
    /* 사진 바깥(스테이지 여백·상단 바)을 한 번 누르면 닫힘 — 모바일에선 셸이 화면을 꽉 채워도
       사진 밖을 누르면 닫히게 (2026-12-09: X 한 번·바깥 한 번·Esc 한 번이면 모두 닫혀야 함) */
    modal.addEventListener('click', function (e) {
      if (tapMoved) return;   /* 스와이프 끝의 클릭은 닫기로 보지 않습니다 */
      if (e.target.closest('.cg-close, .cg-arrow, .cg-dot, .cg-slide img, .cg-bottom')) return;
      closeModal();
    });

    document.addEventListener('keydown', function (e) {
      if (!modal.classList.contains('is-open')) return;
      if (e.key === 'Escape') { e.preventDefault(); closeModal(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(idx - 1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); go(idx + 1); }
    });

    /* 좌우 스와이프 — 손가락·마우스 드래그 모두 */
    var dragX = null, dragY = null, dragging = false, tapMoved = false, capTimer = null;
    elStage.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      if (cuts.length < 2) return;
      dragX = e.clientX; dragY = e.clientY; dragging = true;
      elStage.classList.add('is-dragging');
    });
    elStage.addEventListener('pointermove', function (e) {
      if (!dragging) return;
      var dx = e.clientX - dragX, dy = e.clientY - dragY;
      if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 24) return;
      /* 첫·마지막 컷에서는 손가락이 덜 따라오게(저항) — 끝이라는 느낌을 줍니다 */
      var atEdge = (idx === 0 && dx > 0) || (idx === cuts.length - 1 && dx < 0);
      var move = atEdge ? dx * 0.32 : dx;
      elTrack.style.transform = 'translate3d(calc(' + (-100 * idx) + '% + ' + move + 'px),0,0)';
    });
    function endDrag(e) {
      if (!dragging) return;
      dragging = false;
      elStage.classList.remove('is-dragging');
      var dx = (e.clientX || 0) - dragX;
      var atEdge = (idx === 0 && dx > 0) || (idx === cuts.length - 1 && dx < 0);
      if (atEdge) {
        go(idx);
      } else if (Math.abs(dx) > 44) {
        if (dx < 0) go(idx + 1); else go(idx - 1);
      } else {
        go(idx);
      }
      /* 스와이프 뒤에 따라오는 클릭은 '바깥 누르기'로 보지 않습니다 */
      tapMoved = Math.abs(dx) > 8;
      window.setTimeout(function () { tapMoved = false; }, 80);
      dragX = dragY = null;
    }
    elStage.addEventListener('pointerup', endDrag);
    elStage.addEventListener('pointercancel', endDrag);
    elStage.addEventListener('pointerleave', endDrag);
  });
})();
