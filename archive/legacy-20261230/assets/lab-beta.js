/* ==========================================================================
   BEO LAB — 베타 샘플 동작 (2026-12-10)
   --------------------------------------------------------------------------
   01 등급 비교 : 모바일 스와이프 ↔ 탭 동기화 (데스크톱은 3열 고정)
   02 이전설치 자가진단 : 2단계 4탭 → 사다리차 필요 여부 판정 → 요약 복사
   의존성 없음. 실패해도 페이지는 그대로 읽힙니다.
   ========================================================================== */
(function () {
  'use strict';

  /* ------------------------------------------------------------ 상단 바 */
  var head = document.getElementById('labHead');
  if (head) {
    var onScroll = function () {
      if (window.scrollY > 8) head.classList.add('is-scrolled');
      else head.classList.remove('is-scrolled');
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  /* ------------------------------------------------- 01 등급 비교 카드 */
  (function compare() {
    var rail = document.getElementById('gcRail');
    if (!rail) return;

    var cards = Array.prototype.slice.call(rail.querySelectorAll('.gc-card'));
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.gc-tab'));
    var dots = Array.prototype.slice.call(document.querySelectorAll('.gc-dots i'));
    var now = document.getElementById('gcNow');
    var swipe = document.getElementById('gcSwipe');
    if (cards.length < 2) return;

    var mq = window.matchMedia('(min-width: 1000px)');
    var current = 0;
    var ticking = false;
    var touched = false;

    function step() {
      return cards[1].offsetLeft - cards[0].offsetLeft || 1;
    }

    function paint(i) {
      current = i;
      tabs.forEach(function (t, n) {
        t.setAttribute('aria-selected', n === i ? 'true' : 'false');
        t.setAttribute('tabindex', n === i ? '0' : '-1');
      });
      dots.forEach(function (d, n) {
        d.classList.toggle('on', n === i);
      });
      cards.forEach(function (c, n) {
        c.classList.toggle('is-active', !mq.matches && n === i);
      });
      if (now) now.textContent = ('0' + (i + 1)).slice(-2);
    }

    function readScroll() {
      if (mq.matches) return;
      var i = Math.round(rail.scrollLeft / step());
      i = Math.max(0, Math.min(cards.length - 1, i));
      if (i !== current) paint(i);
    }

    rail.addEventListener('scroll', function () {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(function () {
        ticking = false;
        readScroll();
      });
    }, { passive: true });

    rail.addEventListener('pointerdown', function () { touched = true; }, { passive: true });

    rail.addEventListener('scroll', function () {
      if (!touched || !swipe || swipe.classList.contains('is-off')) return;
      if (Math.abs(rail.scrollLeft) > 8) swipe.classList.add('is-off');
    }, { passive: true });

    tabs.forEach(function (tab, i) {
      tab.addEventListener('click', function () {
        if (mq.matches) return;
        paint(i);
        rail.scrollTo({ left: cards[i].offsetLeft - cards[0].offsetLeft, behavior: 'smooth' });
      });
      tab.addEventListener('keydown', function (e) {
        var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
        if (!d) return;
        e.preventDefault();
        var n = (i + d + tabs.length) % tabs.length;
        tabs[n].focus();
        tabs[n].click();
      });
    });

    paint(0);

    // 데스크톱 ↔ 모바일 전환 시 상태 정리
    var onMode = function () {
      if (mq.matches) {
        cards.forEach(function (c) { c.classList.remove('is-active'); });
        rail.scrollLeft = 0;
        paint(0);
      }
    };
    if (mq.addEventListener) mq.addEventListener('change', onMode);
    else if (mq.addListener) mq.addListener(onMode);
  })();

  /* --------------------------------------------- 02 이전설치 자가진단 */
  (function relocate() {
    var rw = document.getElementById('rw');
    if (!rw) return;

    var panels = [
      document.getElementById('rwPanel0'),
      document.getElementById('rwPanel1'),
      document.getElementById('rwPanel2')
    ];
    var stepTx = document.getElementById('rwStepTx');
    var segs = Array.prototype.slice.call(rw.querySelectorAll('.rw-steps i'));
    var resetBtn = document.getElementById('rwReset');
    var backBtn = document.getElementById('rwBack0');
    var copyBtn = document.getElementById('rwCopy');
    var copyTx = document.getElementById('rwCopyTx');
    var flagEl = document.getElementById('rwFlag');
    var verdictEl = document.getElementById('rwVerdict');
    var fromTx = document.getElementById('rwFromTx');
    var toTx = document.getElementById('rwToTx');
    var notesEl = document.getElementById('rwNotes');
    var fineEl = document.getElementById('rwFine');

    var opts = Array.prototype.slice.call(rw.querySelectorAll('.rw-opt'));
    var state = {
      from: { elev: null, floor: null },
      to: { elev: null, floor: null }
    };
    var stepIndex = 0;
    var timer = null;

    function floorTx(f) { return f === '3' ? '3층 이상' : f + '층'; }

    function plan(site) {
      if (site.elev === '있음') return { kind: 'elev', txt: '엘리베이터로 운반', tag: '엘리베이터' };
      if (site.floor === '1') return { kind: 'ground', txt: '1층 · 지상 운반', tag: '지상(1층)' };
      if (site.floor === '2') return { kind: 'stairs', txt: '2층 · 계단 운반 (폭 확인)', tag: '계단' };
      return { kind: 'ladder', txt: floorTx(site.floor) + ' · 사다리차 필요', tag: '사다리차' };
    }

    function show(i) {
      stepIndex = i;
      panels.forEach(function (p, n) {
        var on = n === i;
        p.classList.toggle('is-on', on);
        p.setAttribute('aria-hidden', on ? 'false' : 'true');
      });
      segs.forEach(function (s, n) {
        s.classList.toggle('on', i === 2 ? true : n <= i);
      });
      if (stepTx) {
        stepTx.textContent = i === 0 ? '1 / 2 · 지금 부스가 있는 곳'
          : i === 1 ? '2 / 2 · 새로 놓을 곳'
            : '진단 결과';
      }
      if (resetBtn) resetBtn.hidden = i !== 2;
      keepInView();
    }

    function keepInView() {
      var top = rw.getBoundingClientRect().top;
      if (top < 60) {
        window.scrollTo({ top: window.scrollY + top - 76, behavior: 'smooth' });
      }
    }

    function both(site) {
      return state[site].elev !== null && state[site].floor !== null;
    }

    function advance() {
      if (stepIndex === 0 && both('from')) {
        clearTimeout(timer);
        timer = setTimeout(function () { show(1); }, 240);
      } else if (stepIndex === 1 && both('to')) {
        clearTimeout(timer);
        timer = setTimeout(function () { render(); show(2); }, 240);
      }
    }

    function render() {
      var f = plan(state.from);
      var t = plan(state.to);
      var ladders = [];
      if (f.kind === 'ladder') ladders.push('해체지');
      if (t.kind === 'ladder') ladders.push('설치지');
      var stairs = [];
      if (f.kind === 'stairs') stairs.push('해체지');
      if (t.kind === 'stairs') stairs.push('설치지');

      fromTx.textContent = f.txt;
      toTx.textContent = t.txt;

      if (ladders.length === 2) {
        flagEl.textContent = '사다리차 필요';
        flagEl.classList.remove('is-calm');
        verdictEl.textContent = '해체지와 설치지 모두 사다리차가 필요합니다.';
      } else if (ladders.length === 1) {
        flagEl.textContent = '사다리차 필요';
        flagEl.classList.remove('is-calm');
        verdictEl.textContent = ladders[0] + '에 사다리차가 한 번 들어갑니다.';
      } else {
        flagEl.textContent = '사다리차 불필요';
        flagEl.classList.add('is-calm');
        if (f.kind === 'elev' && t.kind === 'elev') {
          verdictEl.textContent = '두 곳 모두 엘리베이터로 옮깁니다. 사다리차는 들지 않습니다(참고).';
        } else if (f.kind === 'stairs' && t.kind === 'stairs') {
          verdictEl.textContent = '두 곳 모두 계단으로 옮깁니다. 계단 폭만 확인하면 됩니다.';
        } else if (f.kind === 'ground' && t.kind === 'ground') {
          verdictEl.textContent = '두 곳 모두 1층입니다. 사다리차 없이 진행할 수 있습니다(참고).';
        } else {
          verdictEl.textContent = '해체지는 ' + f.tag + ', 설치지는 ' + t.tag + '로 옮깁니다.';
        }
      }

      var notes = [];
      if (ladders.length) {
        notes.push(ladders.length === 2
          ? '사다리차 비용은 해체지·설치지 각각 따로 듭니다. 견적서에 미리 적어 안내드립니다.'
          : ladders[0] + ' 사다리차 비용은 따로 듭니다. 견적서에 미리 적어 안내드립니다.');
      }
      if (stairs.length) {
        notes.push('계단 폭과 부스 크기에 따라 양중비가 더해질 수 있습니다. 폭은 사진으로 확인합니다.');
      }
      if (f.kind === 'elev' || t.kind === 'elev') {
        notes.push('엘리베이터 문 폭과 부스 외경을 함께 봅니다. 문이 좁으면 계단 여부를 다시 확인합니다.');
      }
      notes.push('벽걸이 에어컨이 있으면 해체 3만 원 · 해체·이동 5만 원 중에서 고르십니다.');
      notes.push('부스 사진 1~2장과 주소(동·구까지)만 있으면 접수됩니다.');

      notesEl.innerHTML = '';
      notes.slice(0, 4).forEach(function (tx) {
        var li = document.createElement('li');
        li.textContent = tx;
        notesEl.appendChild(li);
      });

      if (fineEl) {
        fineEl.textContent = ladders.length
          ? '사다리차는 현장 여건에 따라 당일 배차가 어려울 수 있습니다. 날짜를 먼저 알려주시면 맞춰 준비합니다.'
          : '사진 1~2장만 있으면 접수됩니다. 접수 후 사진을 보고 견적서로 안내드립니다.';
      }
    }

    function summary() {
      var f = plan(state.from);
      var t = plan(state.to);
      var lines = ['[이전설치 사전 진단]'];
      lines.push('· 해체지: ' + floorTx(state.from.floor) + ' · 엘리베이터 ' + state.from.elev + ' → ' + f.tag);
      lines.push('· 설치지: ' + floorTx(state.to.floor) + ' · 엘리베이터 ' + state.to.elev + ' → ' + t.tag);
      if (f.kind === 'ladder' || t.kind === 'ladder') lines.push('※ 사다리차 비용은 해체지·설치지 각각 별도');
      if (f.kind === 'stairs' || t.kind === 'stairs') lines.push('※ 계단 폭·부스 크기에 따라 양중비가 더해질 수 있음');
      return lines.join('\n');
    }

    opts.forEach(function (btn) {
      btn.setAttribute('aria-pressed', 'false');
      btn.addEventListener('click', function () {
        var site = btn.getAttribute('data-site');
        var field = btn.getAttribute('data-field');
        var val = btn.getAttribute('data-val');
        if (!site || !field) return;

        state[site][field] = val;
        Array.prototype.forEach.call(
          rw.querySelectorAll('.rw-opt[data-site="' + site + '"][data-field="' + field + '"]'),
          function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); }
        );
        advance();
      });
    });

    function reset() {
      clearTimeout(timer);
      state.from = { elev: null, floor: null };
      state.to = { elev: null, floor: null };
      opts.forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
      if (copyBtn) copyBtn.classList.remove('is-done');
      if (copyTx) copyTx.textContent = '진단 요약 복사';
      show(0);
    }
    if (resetBtn) resetBtn.addEventListener('click', reset);
    if (backBtn) backBtn.addEventListener('click', function () { clearTimeout(timer); show(0); });

    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        var tx = summary();
        var done = function () {
          if (copyTx) copyTx.textContent = '복사했습니다';
          copyBtn.classList.add('is-done');
          setTimeout(function () {
            if (copyTx) copyTx.textContent = '진단 요약 복사';
            copyBtn.classList.remove('is-done');
          }, 2200);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(tx).then(done, function () { legacy(tx, done); });
        } else {
          legacy(tx, done);
        }
      });
    }

    function legacy(tx, done) {
      var ta = document.createElement('textarea');
      ta.value = tx;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); done(); } catch (e) { /* 복사 실패 시 화면 유지 */ }
      document.body.removeChild(ta);
    }

    show(0);
  })();
})();
