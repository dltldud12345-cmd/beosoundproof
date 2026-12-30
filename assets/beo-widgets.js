/* ==========================================================================
   BEO 위젯 — 베타 화면 동작 (2026-12-10)
   --------------------------------------------------------------------------
   01 등급 비교 : 폰 스와이프 ↔ 위 탭 동기화 (PC 1000px~ 는 3열 고정)
   02 이전설치 자가진단 : 2단계 4탭 → 사다리차 필요 여부 판정
                          → relocation-beta.html 접수 폼(층수·엘리베이터·메모) 자동 채움

   의존성 없음. 해당 요소(#bgc / #bpw)가 없으면 그 모듈만 조용히 건너뜁니다.
   폼 자동 채움은 '진단을 마친 순간'에 일어나고, 그 뒤 접수 폼에서 층수·엘리베이터를
   직접 고치면 그 값을 다시 읽어 결과 카드와 메모 [사전 진단] 블록을 함께 갱신합니다.
   (2026-12-25 #4088 · 2026-12-26 #4097-1)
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
    /* 진단 버튼 값('1'·'2'·'3')은 기존 표기를 유지하고, 폼에 직접 적은 층수는 그 표기를 그대로 쓴다 (#4097-1) */
    function floorTx(f) {
      if (f === null || f === undefined) return '';
      if (f === '1') return '1층';
      if (f === '2') return '2층';
      if (f === '3') return '3층 이상';
      return String(f).trim();
    }

    /* 폼에 직접 적은 층수 표기를 판정 종류로 읽는다 (#4097-1).
       엘리베이터가 없을 때 1층은 지상, 2층·지하·반지하는 계단, 3층 이상은 사다리차가 필요하다. */
    function floorKind(f) {
      var raw = String(f === null || f === undefined ? '' : f).trim();
      if (!raw) return null;
      if (raw === '1') return 'ground';
      if (raw === '2') return 'stairs';
      if (raw === '3') return 'ladder';
      var s = raw.replace(/\s+/g, '').replace(/이상$/, '');
      if (s === '지하' || s === '반지하') return 'stairs';
      if (/^(?:지하|반지하|b)\d+(?:층|f)?$/i.test(s) || /^-\d+(?:층|f)?$/i.test(s)) return 'stairs';
      var m = s.match(/^(?:지상)?(\d+)(?:층|f)?$/i);
      if (m) {
        var n = parseInt(m[1], 10);
        if (!n) return 'check';
        if (n === 1) return 'ground';
        if (n === 2) return 'stairs';
        return 'ladder';
      }
      return 'check';
    }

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
      var tx = floorTx(floor);
      if (elev === '있음') return { kind: 'elev', txt: '엘리베이터로 운반', tag: '엘리베이터' };
      var kind = floorKind(floor);
      if (kind === 'ground') return { kind: 'ground', txt: tx + ' · 지상 운반', tag: '지상(1층)' };
      if (kind === 'stairs') return { kind: 'stairs', txt: tx + ' · 계단 운반 (폭 확인)', tag: '계단' };
      if (kind === 'ladder') return { kind: 'ladder', txt: tx + ' · 사다리차 필요', tag: '사다리차' };
      return { kind: 'check', txt: tx + ' · 확인 필요', tag: '확인 필요' };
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

    /* 조사 '로/으로' — 태그 끝 글자 받침으로 고른다. '지상(1층)'처럼 괄호로 끝나면 읽는 소리(층) 기준 (2026-12-30) */
    function roParticle(tag) {
      var s = String(tag || '');
      var last = s.charAt(s.length - 1);
      if (last === ')') last = s.charAt(s.length - 2);
      var code = last ? last.charCodeAt(0) - 0xAC00 : -1;
      if (code < 0 || code > 11171) return '로';
      return (code % 28) ? '으로' : '로';
    }

    function render(fromForm) {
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
      var checks = [];
      if (f.kind === 'check') checks.push('해체지');
      if (!sale && t.kind === 'check') checks.push('설치지');

      if (sale) {
        if (ladders.length) {
          flagEl.textContent = '사다리차 필요';
          flagEl.classList.remove('is-calm');
          verdictEl.textContent = '해체지에 사다리차가 한 번 들어갑니다.' + (checks.length ? ' 층수 표기도 함께 확인해 주세요.' : '');
        } else if (checks.length) {
          flagEl.textContent = '확인 필요';
          flagEl.classList.add('is-calm');
          verdictEl.textContent = '해체지 층수 표기를 확인해 주세요. 엘리베이터가 없으면 3층 이상부터 사다리차가 필요합니다.';
        } else {
          flagEl.textContent = '사다리차 불필요';
          flagEl.classList.add('is-calm');
          if (f.kind === 'elev') verdictEl.textContent = '해체지는 엘리베이터로 운반합니다. 사다리차는 들지 않습니다(참고).';
          else if (f.kind === 'stairs') verdictEl.textContent = '해체지는 ' + floorTx(pick('from', 'floor')) + ' · 계단으로 운반합니다. 계단 폭만 확인하면 됩니다.';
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
      } else if (checks.length) {
        flagEl.textContent = '확인 필요';
        flagEl.classList.add('is-calm');
        verdictEl.textContent = checks.join('·') + ' 층수 표기를 확인해 주세요. 엘리베이터가 없으면 3층 이상부터 사다리차가 필요합니다.';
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
          verdictEl.textContent = '해체지는 ' + f.tag + ', 설치지는 ' + t.tag + roParticle(t.tag) + ' 옮깁니다.';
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
      if (checks.length) {
        notes.push('층수 표기를 확인해 주시면 사다리차 필요 여부를 바로 알려 드립니다.');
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

      fillForm(f, t, fromForm);
    }

    /* --------------------------------------------------------- 폼 자동 채움 */
    var MEMO_TAG = '[사전 진단]';

    /* 이전에 넣어 둔 [사전 진단] 블록만 걷어내고, 고객이 직접 적은 다른 메모는 남긴다 (#4097-1) */
    function stripMemoBlock(val, prev) {
      var rest = val || '';
      if (prev && rest.indexOf(prev) !== -1) return rest.replace(prev, '');
      var lines = rest.split('\n');
      var out = [];
      var inBlock = false;
      for (var i = 0; i < lines.length; i++) {
        var ln = lines[i];
        if (!inBlock && ln.indexOf(MEMO_TAG) === 0) { inBlock = true; continue; }
        if (inBlock) {
          if (ln.indexOf('· 설치지:') === 0 || ln.indexOf('※') === 0) continue;
          inBlock = false;
        }
        out.push(ln);
      }
      return out.join('\n');
    }

    function tidyMemo(val) {
      return String(val || '').replace(/^\n+/, '').replace(/\n{2,}/g, '\n\n').replace(/\s+$/, '');
    }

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
    function fillForm(f, t, fromForm) {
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
        if (prev) rest = tidyMemo(stripMemoBlock(rest, prev));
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
          } else if (fromForm) {
            filledTx.textContent = '접수 폼에서 직접 고친 층수·엘리베이터에 맞춰 진단 결과와 메모를 다시 계산했습니다.';
          } else {
            filledTx.textContent = '접수 폼의 ' + (sale ? '해체지 ' : '') + '층수·엘리베이터·메모에 방금 진단한 내용을 채워 두었습니다. 직접 고치셔도 됩니다.';
          }
        }
      }
    }

    /* --------------------------------------------------- 폼 직접 수정 동기화 */
    /* 자가진단 결과가 보이는 상태에서 접수 폼의 층수·엘리베이터를 직접 고치면,
       그 값을 진단 상태로 다시 읽어 결과 카드와 메모 [사전 진단] 블록을 같은 값으로 다시 계산한다 (#4097-1). */
    function syncFromForm() {
      if (stepIndex !== 2) return;
      var sale = isSaleScope();
      var fFloor = document.getElementById('from-floor');
      var fElev = document.querySelector('input[name="from_elevator"]:checked');
      state.fromFloor = fFloor ? (String(fFloor.value || '').trim() || null) : null;
      state.fromElev = fElev ? fElev.value : null;
      if (!sale) {
        var tFloor = document.getElementById('to-floor');
        var tElev = document.querySelector('input[name="to_elevator"]:checked');
        state.toFloor = tFloor ? (String(tFloor.value || '').trim() || null) : null;
        state.toElev = tElev ? tElev.value : null;
      }
      syncPressed();
      if (plan('from') && (sale || plan('to'))) {
        render(true);
        return;
      }
      /* 폼에서 층수를 비운 경우 — 옛 결과를 그대로 두지 않고 확인 안내로 바꾼다 */
      if (flagEl) { flagEl.textContent = '확인 필요'; flagEl.classList.add('is-calm'); }
      if (verdictEl) verdictEl.textContent = '접수 폼의 층수와 엘리베이터를 다시 골라 주세요.';
      if (fromTx) fromTx.textContent = floorTx(state.fromFloor) || '-';
      if (toTx && !sale) toTx.textContent = floorTx(state.toFloor) || '-';
      if (notesEl) notesEl.innerHTML = '';
      var memoEl = document.getElementById('memo');
      if (memoEl) {
        var oldBlock = root.getAttribute('data-bpw-memo') || '';
        if (oldBlock) {
          memoEl.value = tidyMemo(stripMemoBlock(memoEl.value || '', oldBlock));
          root.removeAttribute('data-bpw-memo');
          memoEl.dispatchEvent(new Event('input', { bubbles: true }));
        }
      }
    }

    function syncPressed() {
      ['from', 'to'].forEach(function (site) {
        var f = pick(site, 'floor');
        var tx = floorTx(f);
        var code = (f === '1' || f === '2' || f === '3') ? f
          : tx === '1층' ? '1' : tx === '2층' ? '2' : tx === '3층 이상' ? '3' : '';
        Array.prototype.forEach.call(root.querySelectorAll('.bpw-opt[data-site="' + site + '"][data-field="floor"]'), function (b) {
          b.setAttribute('aria-pressed', code && b.getAttribute('data-val') === code ? 'true' : 'false');
        });
        var ev = pick(site, 'elev');
        Array.prototype.forEach.call(root.querySelectorAll('.bpw-opt[data-site="' + site + '"][data-field="elev"]'), function (b) {
          b.setAttribute('aria-pressed', ev !== null && b.getAttribute('data-val') === ev ? 'true' : 'false');
        });
      });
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
        if (prev) {
          memo.value = tidyMemo(stripMemoBlock(memo.value || '', prev));
          memo.dispatchEvent(new Event('input', { bubbles: true }));
          memo.dispatchEvent(new Event('change', { bubbles: true }));
        }
        memo.removeAttribute('data-bpw');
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

    /* 사용자가 직접 적은 층수·엘리베이터는 '진단이 채운 값' 표시를 떼어 보호하고,
       자가진단 결과가 보이는 상태라면 그 값으로 결과 카드·메모를 다시 계산한다 (#4088 · #4097-1) */
    ['from-floor', 'to-floor'].forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      el.addEventListener('input', function (e) {
        if (!e || !e.isTrusted) return;
        el.removeAttribute('data-bpw');
        syncFromForm();
      });
      el.addEventListener('change', function (e) {
        if (e && e.isTrusted) syncFromForm();
      });
    });
    ['from_elevator', 'to_elevator'].forEach(function (name) {
      var inputs = Array.prototype.slice.call(document.querySelectorAll('input[name="' + name + '"]'));
      inputs.forEach(function (el) {
        el.addEventListener('change', function (e) {
          if (!e || !e.isTrusted) return;
          inputs.forEach(function (o) { o.removeAttribute('data-bpw'); });
          syncFromForm();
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
