/* ==========================================================================
   BEO 위젯 — 베타 화면 동작 (2026-12-10)
   --------------------------------------------------------------------------
   01 등급 비교 : 폰 스와이프 ↔ 위 탭 동기화 (PC 1000px~ 는 3열 고정)
   02 이전설치 자가진단 : 2단계 4탭 → 사다리차 필요 여부 판정
                          → relocation-beta.html 접수 폼(층수·엘리베이터·메모) 자동 채움

   의존성 없음. 해당 요소(#bgc / #bpw)가 없으면 그 모듈만 조용히 건너뜁니다.
   폼 자동 채움은 '진단을 마친 순간'에만 일어나고, 사용자가 직접 고친 값은
   diagnosis 를 다시 돌리기 전까지 건드리지 않습니다.
   ========================================================================== */
(function () {
  'use strict';

  /* ======================================================================
     01 · 등급 비교 카드
     ====================================================================== */
  (function compare() {
    var root = document.getElementById('bgc');
    var rail = document.getElementById('bgcRail');
    if (!root || !rail) return;

    var cards = Array.prototype.slice.call(rail.querySelectorAll('.bgc-card'));
    var tabs = Array.prototype.slice.call(root.querySelectorAll('.bgc-tab'));
    var dots = Array.prototype.slice.call(root.querySelectorAll('.bgc-dots i'));
    var now = document.getElementById('bgcNow');
    var swipe = document.getElementById('bgcSwipe');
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

    var onMode = function () {
      if (mq.matches) {
        cards.forEach(function (c) { c.classList.remove('is-active'); });
        rail.scrollLeft = 0;
        paint(0);
      } else {
        paint(current);
      }
    };
    if (mq.addEventListener) mq.addEventListener('change', onMode);
    else if (mq.addListener) mq.addListener(onMode);
  })();

  /* ======================================================================
     02 · 이전설치 10초 자가진단
     ====================================================================== */
  (function relocate() {
    var root = document.getElementById('bpw');
    if (!root) return;

    var panels = [
      document.getElementById('bpwPanel0'),
      document.getElementById('bpwPanel1'),
      document.getElementById('bpwPanel2')
    ];
    if (!panels[0] || !panels[1] || !panels[2]) return;

    var stepTx = document.getElementById('bpwStepTx');
    var segs = Array.prototype.slice.call(root.querySelectorAll('.bpw-steps i'));
    var resetBtn = document.getElementById('bpwReset');
    var backBtn = document.getElementById('bpwBack0');
    var copyBtn = document.getElementById('bpwCopy');
    var copyTx = document.getElementById('bpwCopyTx');
    var flagEl = document.getElementById('bpwFlag');
    var verdictEl = document.getElementById('bpwVerdict');
    var fromTx = document.getElementById('bpwFromTx');
    var toTx = document.getElementById('bpwToTx');
    var notesEl = document.getElementById('bpwNotes');
    var fineEl = document.getElementById('bpwFine');
    var filledEl = document.getElementById('bpwFilled');
    var goBtn = document.getElementById('bpwGo');

    var opts = Array.prototype.slice.call(root.querySelectorAll('.bpw-opt'));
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
        stepTx.textContent = i === 0 ? '1 / 2' : i === 1 ? '2 / 2' : '진단 결과';
      }
      if (resetBtn) resetBtn.hidden = i !== 2;
    }

    function both(site) {
      return state[site].elev !== null && state[site].floor !== null;
    }

    function advance() {
      if (stepIndex === 0 && both('from')) {
        clearTimeout(timer);
        timer = setTimeout(function () { show(1); }, 220);
      } else if (stepIndex === 1 && both('to')) {
        clearTimeout(timer);
        timer = setTimeout(function () { render(); show(2); }, 220);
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
          verdictEl.textContent = '두 곳 모두 엘리베이터로 옮깁니다. 사다리차는 들지 않습니다.';
        } else if (f.kind === 'stairs' && t.kind === 'stairs') {
          verdictEl.textContent = '두 곳 모두 계단으로 옮깁니다. 계단 폭만 확인하면 됩니다.';
        } else if (f.kind === 'ground' && t.kind === 'ground') {
          verdictEl.textContent = '두 곳 모두 1층입니다. 사다리차 없이 바로 옮깁니다.';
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
          : '진단은 참고용입니다. 실제 운반 방식은 사진을 보고 견적서에 적어 안내드립니다.';
      }

      fillForm(f, t);
    }

    /* --------------------------------------------------------- 폼 자동 채움 */
    var MEMO_TAG = '[사전 진단]';

    function memoBlock(f, t) {
      var lines = [MEMO_TAG + ' 해체지 ' + floorTx(state.from.floor) + ' · 엘리베이터 ' + state.from.elev + ' → ' + f.tag];
      lines.push('· 설치지: ' + floorTx(state.to.floor) + ' · 엘리베이터 ' + state.to.elev + ' → ' + t.tag);
      if (f.kind === 'ladder' || t.kind === 'ladder') lines.push('※ 사다리차 비용은 해체지·설치지 각각 별도');
      if (f.kind === 'stairs' || t.kind === 'stairs') lines.push('※ 계단 폭·부스 크기에 따라 양중비가 더해질 수 있음');
      return lines.join('\n');
    }

    function setFloor(id, val) {
      var el = document.getElementById(id);
      if (!el) return false;
      el.value = val;
      el.setAttribute('data-bpw', '1');
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    }

    function setElev(name, val) {
      var el = document.querySelector('input[name="' + name + '"][value="' + val + '"]');
      if (!el) return false;
      el.checked = true;
      el.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    }

    function fillForm(f, t) {
      var memo = document.getElementById('memo');

      setFloor('from-floor', floorTx(state.from.floor));
      setFloor('to-floor', floorTx(state.to.floor));
      setElev('from_elevator', state.from.elev);
      setElev('to_elevator', state.to.elev);

      if (memo) {
        var prev = root.getAttribute('data-bpw-memo') || '';
        var rest = memo.value || '';
        if (prev && rest.indexOf(prev) !== -1) {
          rest = rest.replace(prev, '').replace(/^\n+/, '').replace(/\n{2,}/g, '\n\n').replace(/\s+$/, '');
        }
        var block = memoBlock(f, t);
        memo.value = block + (rest ? '\n\n' + rest : '');
        memo.setAttribute('data-bpw', '1');
        memo.dispatchEvent(new Event('input', { bubbles: true }));
        root.setAttribute('data-bpw-memo', block);
      }

      if (filledEl) filledEl.hidden = false;
    }

    if (goBtn) {
      goBtn.addEventListener('click', function () {
        var place = document.getElementById('place-h');
        var card = place ? place.closest('.card') : null;
        var target = card || document.getElementById('from-floor');
        if (target && target.scrollIntoView) {
          target.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      });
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
          root.querySelectorAll('.bpw-opt[data-site="' + site + '"][data-field="' + field + '"]'),
          function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); }
        );
        advance();
      });
    });

    /* '처음부터' — 자가진단이 접수 폼에 채워 둔 값(해체지·설치지 층수·엘리베이터,
       메모의 [사전 진단] 요약)을 함께 비운다. 사용자가 직접 쓴 메모 본문·이름·연락처는 남긴다. */
    function clearFilled() {
      ['from-floor', 'to-floor'].forEach(function (id) {
        var el = document.getElementById(id);
        if (!el) return;
        el.value = '';
        el.removeAttribute('data-bpw');
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      });
      ['from_elevator', 'to_elevator'].forEach(function (name) {
        Array.prototype.forEach.call(
          document.querySelectorAll('input[name="' + name + '"]'),
          function (el) {
            if (!el.checked) return;
            el.checked = false;
            el.dispatchEvent(new Event('change', { bubbles: true }));
          }
        );
      });
      var memo = document.getElementById('memo');
      if (memo) {
        var prev = root.getAttribute('data-bpw-memo') || '';
        var rest = memo.value || '';
        if (prev && rest.indexOf(prev) !== -1) {
          rest = rest.replace(prev, '').replace(/^\n+/, '').replace(/\n{2,}/g, '\n\n').replace(/\s+$/, '');
        }
        if (prev) memo.value = rest;
        memo.removeAttribute('data-bpw');
        if (prev) {
          memo.dispatchEvent(new Event('input', { bubbles: true }));
          memo.dispatchEvent(new Event('change', { bubbles: true }));
        }
      }
      root.removeAttribute('data-bpw-memo');
    }

    function reset() {
      clearTimeout(timer);
      state.from = { elev: null, floor: null };
      state.to = { elev: null, floor: null };
      opts.forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
      if (copyBtn) copyBtn.classList.remove('is-done');
      if (copyTx) copyTx.textContent = '진단 요약 복사';
      if (filledEl) filledEl.hidden = true;
      clearFilled();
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
