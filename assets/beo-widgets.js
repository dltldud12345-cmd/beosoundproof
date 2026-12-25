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
    var filledTx = filledEl ? filledEl.querySelector('span') : null;
    var goBtn = document.getElementById('bpwGo');
    var subEl = root.querySelector('.bpw-sub');
    var subOrig = subEl ? subEl.textContent : '';
    var help0 = root.querySelector('#bpwPanel0 .bpw-help');
    var help0Orig = help0 ? help0.textContent : '';

    var opts = Array.prototype.slice.call(root.querySelectorAll('.bpw-opt'));
    /* 해체지·설치지 선택을 각각 독립된 네 값으로 둔다 — 한쪽에서 고른 값이 다른 쪽 층수로 옮겨 담기지 않는다 (2026-12-25 #4088) */
    var state = {
      fromFloor: null, fromElev: null,
      toFloor: null, toElev: null
    };
    var stepIndex = 0;
    var timer = null;

    function pick(site, field) {
      return state[site + (field === 'floor' ? 'Floor' : 'Elev')];
    }
    function setPick(site, field, val) {
      state[site + (field === 'floor' ? 'Floor' : 'Elev')] = val;
    }
    function both(site) {
      return pick(site, 'elev') !== null && pick(site, 'floor') !== null;
    }
    function floorTx(f) { return f === null || f === undefined ? '' : (f === '3' ? '3층 이상' : f + '층'); }

    var nudges = {
      from: document.getElementById('bpwNudge0'),
      to: document.getElementById('bpwNudge1')
    };

    /* 층수·엘리베이터 중 한쪽만 골랐을 때 남은 항목을 짧게 안내한다 (#4088) */
    function updateNudge(site) {
      var el = nudges[site];
      if (!el) return;
      var floor = pick(site, 'floor');
      var elev = pick(site, 'elev');
      var msg = '';
      if (elev !== null && floor === null) msg = '층수도 골라 주세요';
      else if (floor !== null && elev === null) msg = '엘리베이터도 골라 주세요';
      el.textContent = msg;
      el.hidden = !msg;
    }

    /* 진행 구분이 '판매 · 철거'면 옮길 곳이 없으므로 해체지 1단계만 묻는다 (2026-12-24 #3787) */
    function isSaleScope() {
      var el = document.querySelector('input[name="scope"]:checked');
      return !!(el && String(el.value || '').indexOf('판매') === 0);
    }

    /* 두 값(층수·엘리베이터)을 모두 고른 뒤에만 판정한다 — 고르지 않은 층수를 임의로 채우지 않는다 (#4088) */
    function plan(site) {
      var elev = pick(site, 'elev');
      var floor = pick(site, 'floor');
      if (elev === null || floor === null) return null;
      if (elev === '있음') return { kind: 'elev', txt: '엘리베이터로 운반', tag: '엘리베이터' };
      if (floor === '1') return { kind: 'ground', txt: '1층 · 지상 운반', tag: '지상(1층)' };
      if (floor === '2') return { kind: 'stairs', txt: '2층 · 계단 운반 (폭 확인)', tag: '계단' };
      return { kind: 'ladder', txt: floorTx(floor) + ' · 사다리차 필요', tag: '사다리차' };
    }

    function show(i) {
      var sale = isSaleScope();
      clearTimeout(timer);
      stepIndex = i;
      panels.forEach(function (p, n) {
        var on = n === i;
        p.classList.toggle('is-on', on);
        p.setAttribute('aria-hidden', on ? 'false' : 'true');
      });
      segs.forEach(function (s, n) {
        s.classList.toggle('on', i === 2 ? true : n <= i);
      });
      if (segs[1]) segs[1].style.display = sale ? 'none' : '';
      root.classList.toggle('is-sale', sale);
      if (stepTx) {
        if (sale) stepTx.textContent = i === 2 ? '진단 결과' : '1 / 1';
        else stepTx.textContent = i === 0 ? '1 / 2' : i === 1 ? '2 / 2' : '진단 결과';
      }
      if (subEl) {
        subEl.textContent = sale
          ? '철거할 곳의 엘리베이터와 층수만 고르시면 사다리차가 필요한지 바로 알려 드리고, 접수 폼의 해체지 층수·엘리베이터·메모에 채워 둡니다.'
          : subOrig;
      }
      if (help0) {
        help0.textContent = sale
          ? '엘리베이터가 없으면 계단이나 사다리차로 운반합니다. 두 가지만 골라 주세요.'
          : help0Orig;
      }
      if (resetBtn) resetBtn.hidden = i !== 2;
      updateNudge('from');
      updateNudge('to');
    }

    function advance() {
      if (stepIndex === 0 && both('from')) {
        clearTimeout(timer);
        timer = setTimeout(function () {
          if (isSaleScope()) { render(); show(2); }
          else show(1);
        }, 220);
      } else if (stepIndex === 1 && !isSaleScope() && both('to')) {
        clearTimeout(timer);
        timer = setTimeout(function () { render(); show(2); }, 220);
      }
    }

    function render() {
      var sale = isSaleScope();
      var f = plan('from');
      var t = sale ? null : plan('to');
      /* 해체지(그리고 이전이면 설치지)의 층수·엘리베이터를 모두 고른 경우에만 결과를 낸다 */
      if (!f || (!sale && !t)) return;
      var toLi = toTx ? toTx.parentNode : null;
      if (toLi) toLi.style.display = sale ? 'none' : '';

      fromTx.textContent = f.txt;
      if (!sale) toTx.textContent = t.txt;

      var ladders = [];
      if (f.kind === 'ladder') ladders.push('해체지');
      if (!sale && t.kind === 'ladder') ladders.push('설치지');
      var stairs = [];
      if (f.kind === 'stairs') stairs.push('해체지');
      if (!sale && t.kind === 'stairs') stairs.push('설치지');

      if (sale) {
        if (ladders.length) {
          flagEl.textContent = '사다리차 필요';
          flagEl.classList.remove('is-calm');
          verdictEl.textContent = '해체지에 사다리차가 한 번 들어갑니다.';
        } else {
          flagEl.textContent = '사다리차 불필요';
          flagEl.classList.add('is-calm');
          if (f.kind === 'elev') verdictEl.textContent = '해체지는 엘리베이터로 운반합니다. 사다리차는 들지 않습니다(참고).';
          else if (f.kind === 'stairs') verdictEl.textContent = '해체지는 2층 · 계단으로 운반합니다. 계단 폭만 확인하면 됩니다.';
          else verdictEl.textContent = '해체지가 1층입니다. 사다리차 없이 진행합니다(참고).';
        }
      } else if (ladders.length === 2) {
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
        if (sale) notes.push('사다리차 비용은 별도로 듭니다. 견적서에 미리 적어 안내드립니다.');
        else notes.push(ladders.length === 2
          ? '사다리차 비용은 해체지·설치지 각각 따로 듭니다. 견적서에 미리 적어 안내드립니다.'
          : ladders[0] + ' 사다리차 비용은 따로 듭니다. 견적서에 미리 적어 안내드립니다.');
      }
      if (stairs.length) {
        notes.push('계단 폭과 부스 크기에 따라 양중비가 더해질 수 있습니다. 폭은 사진으로 확인합니다.');
      }
      if (f.kind === 'elev' || (!sale && t.kind === 'elev')) {
        notes.push('엘리베이터 문 폭과 부스 외경을 함께 봅니다. 문이 좁으면 계단 여부를 다시 확인합니다.');
      }
      notes.push(sale
        ? '벽걸이 에어컨이 있으면 해체 3만 원이 더해집니다.'
        : '벽걸이 에어컨이 있으면 해체 3만 원 · 해체·이동 5만 원 중에서 고르십니다.');
      notes.push(sale
        ? '부스 사진 1~2장과 해체할 곳 주소(동·구까지)만 있으면 접수됩니다.'
        : '부스 사진 1~2장과 주소(동·구까지)만 있으면 접수됩니다.');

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
      var sale = isSaleScope();
      var lines = [MEMO_TAG + ' 해체지 ' + floorTx(pick('from', 'floor')) + ' · 엘리베이터 ' + pick('from', 'elev') + ' → ' + f.tag];
      if (sale) {
        if (f.kind === 'ladder') lines.push('※ 사다리차 비용은 별도');
        if (f.kind === 'stairs') lines.push('※ 계단 폭·부스 크기에 따라 양중비가 더해질 수 있음');
        return lines.join('\n');
      }
      lines.push('· 설치지: ' + floorTx(pick('to', 'floor')) + ' · 엘리베이터 ' + pick('to', 'elev') + ' → ' + t.tag);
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
      Array.prototype.forEach.call(document.querySelectorAll('input[name="' + name + '"]'), function (o) {
        o.removeAttribute('data-bpw');
      });
      el.checked = true;
      el.setAttribute('data-bpw', '1');
      el.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    }

    /* 폼에 이미 적혀 있는 이용자 입력은 자가진단이 조용히 덮어쓰지 않는다 (2026-12-24 #3787).
       자가진단이 채운 값(data-bpw)만 새 진단 결과로 갱신하고, 직접 적은 값은 그대로 두고 메모에 덧붙인다. */
    function fillForm(f, t) {
      var sale = isSaleScope();
      var memo = document.getElementById('memo');
      var kept = [];
      var sites = [{ key: 'from', label: '해체지', floorId: 'from-floor', elevName: 'from_elevator' }];
      if (!sale) sites.push({ key: 'to', label: '설치지', floorId: 'to-floor', elevName: 'to_elevator' });

      sites.forEach(function (s) {
        /* 두 값이 모두 골라진 곳만 폼에 쓴다 — 고르지 않은 층수로 폼을 채우지 않는다 (#4088) */
        if (pick(s.key, 'floor') === null || pick(s.key, 'elev') === null) return;
        var wantFloor = floorTx(pick(s.key, 'floor'));
        var wantElev = pick(s.key, 'elev');
        var floorEl = document.getElementById(s.floorId);
        var keptFloor = '';
        if (floorEl) {
          var cur = String(floorEl.value || '').trim();
          if (!cur || floorEl.getAttribute('data-bpw')) {
            setFloor(s.floorId, wantFloor);
          } else if (cur !== wantFloor) {
            keptFloor = cur;
          }
        }
        var picked = document.querySelector('input[name="' + s.elevName + '"]:checked');
        var keptElev = '';
        if (!picked || picked.getAttribute('data-bpw')) {
          setElev(s.elevName, wantElev);
        } else if (picked.value !== wantElev) {
          keptElev = picked.value;
        }
        if (keptFloor || keptElev) {
          var parts = [];
          if (keptFloor) parts.push(keptFloor);
          if (keptElev) parts.push('엘리베이터 ' + keptElev);
          kept.push(s.label + ' ' + parts.join(' · '));
        }
      });

      if (memo) {
        var prev = root.getAttribute('data-bpw-memo') || '';
        var rest = memo.value || '';
        if (prev && rest.indexOf(prev) !== -1) {
          rest = rest.replace(prev, '').replace(/^\n+/, '').replace(/\n{2,}/g, '\n\n').replace(/\s+$/, '');
        }
        var block = memoBlock(f, t);
        if (kept.length) block += '\n※ 접수 폼에 이미 적어 두신 값(' + kept.join(', ') + ')은 그대로 두었습니다.';
        memo.value = block + (rest ? '\n\n' + rest : '');
        memo.setAttribute('data-bpw', '1');
        memo.dispatchEvent(new Event('input', { bubbles: true }));
        root.setAttribute('data-bpw-memo', block);
      }

      if (filledEl) {
        filledEl.hidden = false;
        if (filledTx) {
          if (kept.length) {
            filledTx.textContent = '접수 폼에 이미 적어 두신 값(' + kept.join(', ') + ')은 그대로 두었습니다. 진단 결과는 접수 폼 메모에 덧붙였습니다.';
          } else {
            filledTx.textContent = '접수 폼의 ' + (sale ? '해체지 ' : '') + '층수·엘리베이터·메모에 방금 진단한 내용을 채워 두었습니다. 직접 고치셔도 됩니다.';
          }
        }
      }
    }

    if (goBtn) {
      goBtn.addEventListener('click', function () {
        /* 폼 중간이 아니라 폼 제목(상단)이 보이도록 — 상단 고정 헤더 높이를 빼고 착지 (2026-12-24 #3787) */
        var form = document.getElementById('q-form');
        var head = form ? form.querySelector('.form-head') : null;
        var target = head || form;
        if (!target) return;
        var header = document.querySelector('header.site-head') || document.querySelector('.site');
        var hh = header ? header.getBoundingClientRect().height : 0;
        var y = (window.pageYOffset || document.documentElement.scrollTop || 0) + target.getBoundingClientRect().top - hh - 12;
        window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
      });
    }

    function summary() {
      var sale = isSaleScope();
      var f = plan('from');
      if (!f) return '[이전설치 사전 진단]';
      var lines = ['[이전설치 사전 진단]'];
      lines.push('· 해체지: ' + floorTx(pick('from', 'floor')) + ' · 엘리베이터 ' + pick('from', 'elev') + ' → ' + f.tag);
      if (sale) {
        if (f.kind === 'ladder') lines.push('※ 사다리차 비용은 별도');
        if (f.kind === 'stairs') lines.push('※ 계단 폭·부스 크기에 따라 양중비가 더해질 수 있음');
        return lines.join('\n');
      }
      var t = plan('to');
      if (!t) return lines.join('\n');
      lines.push('· 설치지: ' + floorTx(pick('to', 'floor')) + ' · 엘리베이터 ' + pick('to', 'elev') + ' → ' + t.tag);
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
        if (!site || !field || !val) return;
        if (isSaleScope() && site === 'to') return;
        /* 지금 화면에 열린 단계의 버튼만 받는다 — 숨은 패널의 버튼이 눌려도 다른 쪽 선택을 건드리지 않는다 (#4088) */
        var ownPanel = btn.closest ? btn.closest('.bpw-panel') : null;
        var stepPanel = site === 'from' ? panels[0] : panels[1];
        if (ownPanel !== stepPanel || !stepPanel.classList.contains('is-on')) return;

        setPick(site, field, val);
        Array.prototype.forEach.call(
          root.querySelectorAll('.bpw-opt[data-site="' + site + '"][data-field="' + field + '"]'),
          function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); }
        );
        updateNudge(site);
        advance();
      });
    });

    /* '처음부터' — 자가진단이 접수 폼에 채워 둔 값(해체지·설치지 층수·엘리베이터,
       메모의 [사전 진단] 요약)을 함께 비운다. 직접 적은 값·메모 본문·이름·연락처는 남긴다. */
    function clearFilled() {
      ['from-floor', 'to-floor'].forEach(function (id) {
        var el = document.getElementById(id);
        if (!el || !el.getAttribute('data-bpw')) return;
        el.value = '';
        el.removeAttribute('data-bpw');
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      });
      ['from_elevator', 'to_elevator'].forEach(function (name) {
        Array.prototype.forEach.call(document.querySelectorAll('input[name="' + name + '"]'), function (el) {
          if (!el.getAttribute('data-bpw')) return;
          el.checked = false;
          el.removeAttribute('data-bpw');
          el.dispatchEvent(new Event('change', { bubbles: true }));
        });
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
      state.fromFloor = null; state.fromElev = null;
      state.toFloor = null; state.toElev = null;
      opts.forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
      if (copyBtn) copyBtn.classList.remove('is-done');
      if (copyTx) copyTx.textContent = '진단 요약 복사';
      if (filledEl) filledEl.hidden = true;
      clearFilled();
      show(0);
    }
    if (resetBtn) resetBtn.addEventListener('click', reset);
    if (backBtn) backBtn.addEventListener('click', function () { clearTimeout(timer); show(0); });

    /* 사용자가 직접 적은 층수·엘리베이터는 '진단이 채운 값' 표시를 떼어 보호한다 */
    ['from-floor', 'to-floor'].forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      el.addEventListener('input', function (e) {
        if (e && e.isTrusted) el.removeAttribute('data-bpw');
      });
    });
    ['from_elevator', 'to_elevator'].forEach(function (name) {
      var inputs = Array.prototype.slice.call(document.querySelectorAll('input[name="' + name + '"]'));
      inputs.forEach(function (el) {
        el.addEventListener('change', function (e) {
          if (!e || !e.isTrusted) return;
          inputs.forEach(function (o) { o.removeAttribute('data-bpw'); });
        });
      });
    });

    /* 진행 구분을 바꾸면 자가진단은 처음부터 다시 — '판매 · 철거'에서는 해체지 1단계만 묻는다 */
    Array.prototype.forEach.call(document.querySelectorAll('input[name="scope"]'), function (r) {
      r.addEventListener('change', function () { reset(); });
    });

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
