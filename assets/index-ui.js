
(function(){
  "use strict";
  var head = document.getElementById('siteHead');
  var hero = document.getElementById('top');
  var menu = document.getElementById('menu');
  var burger = document.getElementById('burger');

  /* ---------- Lenis 1.3.32 연동 (2026-12-23): 오버레이(메뉴·모달·라이트박스·PhotoSwipe) 열림 → 정지, 닫힘 → 재개 ---------- */
  function syncLenis(){
    var l = window.__lenis;
    if (!l) return;
    if (document.body.classList.contains('menu-open')) l.stop(); else l.start();
  }

  /* ---------- hero 배경 실사 4장 — 1장째 제목 고정 · 2장째~ 갤러리 뷰 (#172 이식, 2026-12-26 4장 복원) ----------
     · 1장째(로딩 직후)는 제목·부제·CTA 가 또렷하게 고정된다.
     · 2장째부터는 제목·부제·CTA 가 부드럽게 빠지고 사진이 확 트이는 갤러리 뷰로 바뀐다.
       1장째로 돌아오면 제목이 자연스럽게 복귀한다.
     · 4.8초 자동 순환(01→02→03→04→01) — 대표님 12-26 승인. 동작 줄이기(prefers-reduced-motion) 기기에서는 자동 넘김 없음.
       손으로 넘기거나 인디케이터를 누르면 자동 타이머를 멈추고, 그 시점부터 다시 센다.
     · 2~4번 사진은 data-src(세트)로 두었다가 필요할 때만 내려받는다 — 첫 화면 LCP·전송량 절약 */
  (function(){
    var track = document.querySelector('.hero-slides');
    if (!track) return;
    var heroEl = document.querySelector('.hero');
    var copy = document.getElementById('heroCopy');
    var capNo = document.getElementById('heroCapNo');
    var capTx = document.getElementById('heroCapTx');
    var slides = Array.prototype.slice.call(track.querySelectorAll('.hero-slide'));
    var dots = Array.prototype.slice.call(document.querySelectorAll('.hero-dot'));
    var n = slides.length;
    if (n < 2) return;
    var idx = 0;
    var CAPS = ['', '화이트 라인타공 · COB 매립등 — 청력검사실', '블랙 아트보드 · 화이트 라인타공 — 모던 부스', '청력검사실 부스 외관 — 보청기 전문 센터'];
    var AUTO_MS = 4800;   /* 4.8초 자동 순환 — 0 이면 자동 넘김 없음 */
    var reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    var timer = null, warmTimer = null;
    var SWIPE_MIN = 45, SWIPE_RATIO = 1.2;   /* 좌우 스와이프: 45px 이상 + 세로 이동의 1.2배 이상일 때만 넘김 */

    function hydrate(slide){
      if (!slide || slide.getAttribute('data-loaded') === '1') return;
      var srcs = slide.querySelectorAll('source');
      for (var i = 0; i < srcs.length; i++) {
        var ss = srcs[i].getAttribute('data-srcset');
        if (ss) { srcs[i].setAttribute('srcset', ss); srcs[i].removeAttribute('data-srcset'); }
      }
      var im = slide.querySelector('img');
      if (im) {
        var src = im.getAttribute('data-src');
        if (src) { im.setAttribute('src', src); im.removeAttribute('data-src'); }
      }
      slide.setAttribute('data-loaded', '1');
    }
    function warmAll(){
      for (var i = 0; i < n; i++) hydrate(slides[i]);
    }

    function show(k){
      idx = ((k % n) + n) % n;
      hydrate(slides[idx]);
      slides.forEach(function(s, j){ s.classList.toggle('is-active', j === idx); });
      dots.forEach(function(d, j){
        var on = j === idx;
        d.classList.toggle('is-active', on);
        if (on) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current');
      });
      var gallery = idx !== 0;
      if (heroEl) heroEl.classList.toggle('is-gallery', gallery);
      if (copy) {
        if ('inert' in copy) copy.inert = gallery;
        if (gallery) copy.setAttribute('aria-hidden', 'true'); else copy.removeAttribute('aria-hidden');
      }
      if (capNo) capNo.textContent = (idx + 1 < 10 ? '0' : '') + (idx + 1);
      if (capTx) capTx.textContent = CAPS[idx] || '';
    }
    function stop(){ if (timer) { clearInterval(timer); timer = null; } }
    /* 넘긴 뒤 다음 장은 3초 뒤 미리 받아 둔다(2026-12-30 · 0.6초→3초) — 자동 전환(4.8초) 전에는 준비되면서 첫 로딩·LCP 대역폭과 다투지 않게 */
    var WARM_MS = 3000;
    function warmNext(){
      if (warmTimer) clearTimeout(warmTimer);
      warmTimer = setTimeout(function(){ hydrate(slides[(idx + 1) % n]); }, WARM_MS);
    }
    function startAuto(){
      stop();
      if (!AUTO_MS || reduceMotion || document.hidden) return;
      timer = setInterval(function(){ show(idx + 1); warmNext(); }, AUTO_MS);
    }

    /* 인디케이터 클릭 */
    dots.forEach(function(d, j){
      d.addEventListener('pointerdown', function(){ warmAll(); stop(); });
      d.addEventListener('click', function(){ show(j); warmNext(); startAuto(); });
    });

    /* 손끝 스와이프 · 마우스 드래그 (링크·버튼 위에서 시작한 조작은 그대로 클릭으로 둔다)
       누르는 동안 자동 넘김을 멈추고, 손을 떼면 그 시점부터 다시 센다. 세로 스크롤에는 양보한다. */
    var sx = 0, sy = 0, tracking = false, locked = false;
    if (heroEl) {
      heroEl.addEventListener('pointerdown', function(e){
        if (e.isPrimary === false) return;
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        if (e.target.closest && e.target.closest('a,button')) return;
        tracking = true; locked = false; sx = e.clientX; sy = e.clientY;
        stop();
        hydrate(slides[(idx + 1) % n]); hydrate(slides[(idx + n - 1) % n]);
      });
      heroEl.addEventListener('pointermove', function(e){
        if (!tracking) return;
        var dx = e.clientX - sx, dy = e.clientY - sy;
        if (!locked) {
          if (Math.abs(dx) < 10) return;
          if (Math.abs(dx) <= Math.abs(dy) * SWIPE_RATIO) { tracking = false; startAuto(); return; }   /* 세로 스크롤에 양보 */
          locked = true;
        }
      });
      heroEl.addEventListener('pointerup', function(e){
        if (!tracking) return;
        tracking = false;
        if (!locked) { startAuto(); return; }
        var dx = e.clientX - sx, dy = e.clientY - sy;
        if (Math.abs(dx) < SWIPE_MIN || Math.abs(dx) <= Math.abs(dy) * SWIPE_RATIO) { startAuto(); return; }
        show(dx < 0 ? idx + 1 : idx - 1);
        warmNext();
        startAuto();
      });
      heroEl.addEventListener('pointercancel', function(){ tracking = false; locked = false; startAuto(); });
      /* 키보드 ←/→ — 인디케이터에 포커스가 있을 때 */
      heroEl.addEventListener('keydown', function(e){
        if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
        if (!e.target.closest || !e.target.closest('.hero-dots')) return;
        e.preventDefault();
        show(e.key === 'ArrowRight' ? idx + 1 : idx - 1);
        warmNext(); startAuto();
        if (dots[idx]) dots[idx].focus();
      });
    }

    document.addEventListener('visibilitychange', function(){ if (document.hidden) stop(); else startAuto(); });
    /* 히어로가 화면 밖으로 벗어나면 자동 넘김을 멈춰 뒤쪽 섹션을 보는 동안 2~4번 사진을 미리 받지 않는다 */
    if (heroEl && 'IntersectionObserver' in window) {
      new IntersectionObserver(function(entries){
        entries.forEach(function(en){ if (en.isIntersecting) startAuto(); else stop(); });
      }, {threshold: 0.15}).observe(heroEl);
    }
    /* 첫 화면 로드가 끝나고 3초 뒤 다음 장(02)만 미리 받는다 — LCP(01)·GA·첫 페인트와 대역폭을 다투지 않도록(2026-12-30 · 0.9초→3초). 자동 순환 타이머도 load 뒤부터 4.8초를 센다 */
    function warmAndStart(){
      setTimeout(function(){ hydrate(slides[1]); }, WARM_MS);
      startAuto();
    }
    if (document.readyState === 'complete') warmAndStart();
    else window.addEventListener('load', warmAndStart, { once: true });
    show(0);
  })();

  /* ---------- header: transparent over hero → solid glass ---------- */
  function onScroll(){
    var h = hero ? hero.offsetHeight : window.innerHeight;
    var y = window.scrollY || window.pageYOffset || 0;
    if (head) head.classList.toggle('is-solid', y > Math.max(120, h - 120));
  }
  window.addEventListener('scroll', onScroll, {passive:true});
  window.addEventListener('resize', onScroll, {passive:true});
  onScroll();

  /* ---------- mobile menu ---------- */
  /* 메뉴 미리보기 사진은 메뉴를 처음 열 때만 내려받는다 — 닫힌 메뉴의 사진을 첫 화면에서 받지 않도록 */
  function hydrateMenuPreview(){
    var im = menu ? menu.querySelector('.menu-preview img') : null;
    if (!im || im.getAttribute('data-loaded') === '1') return;
    var ss = im.getAttribute('data-srcset');
    if (ss) { im.setAttribute('srcset', ss); im.removeAttribute('data-srcset'); }
    var src = im.getAttribute('data-src');
    if (src) { im.setAttribute('src', src); im.removeAttribute('data-src'); }
    im.setAttribute('data-loaded', '1');
  }
  function setMenu(open){
    if (!menu || !burger) return;
    if (open) hydrateMenuPreview();
    menu.classList.toggle('open', open);
    menu.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.classList.toggle('menu-open', open);
    syncLenis();
    burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    burger.setAttribute('aria-label', open ? '메뉴 닫기' : '메뉴 열기');
    if (open) {
      /* 메뉴가 화면에 보이기 시작한 뒤 첫 링크로 포커스 (visibility:hidden 상태에선 focus()가 무시된다) */
      requestAnimationFrame(function(){ requestAnimationFrame(function(){
        if (!menu.classList.contains('open')) return;
        var first = menu.querySelector('a');
        if (first) first.focus({preventScroll:true});
      }); });
    } else {
      burger.focus({preventScroll:true});
    }
  }
  if (burger) {
    burger.addEventListener('click', function(){
      setMenu(!menu.classList.contains('open'));
    });
  }
  if (menu) {
    menu.addEventListener('click', function(e){
      if (e.target.closest('a')) setMenu(false);
    });
  }

  /* ---------- reveal on scroll ---------- */
  var rvs = Array.prototype.slice.call(document.querySelectorAll('.rv'));
  if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var io = new IntersectionObserver(function(entries){
      entries.forEach(function(en){
        if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
      });
    }, {rootMargin:'0px 0px -8% 0px', threshold:0.06});
    rvs.forEach(function(el){ io.observe(el); });
  } else {
    rvs.forEach(function(el){ el.classList.add('in'); });
  }

  /* ---------- certificate modal ---------- */
  var certModal = document.getElementById('certModal');
  var certBody = document.getElementById('certModalBody');
  var certTitle = document.getElementById('certModalTitle');
  var certDesc = document.getElementById('certModalDesc');
  var certX = document.getElementById('certModalX');
  var certOpener = null;

  function openCert(btn){
    var id = btn.getAttribute('data-cert');
    var tpl = id ? document.getElementById(id) : null;
    if (!tpl || !certModal) return;
    certOpener = btn;
    certTitle.textContent = btn.getAttribute('data-cert-title') || '인증서 원본';
    certDesc.textContent = btn.getAttribute('data-cert-desc') || '';
    certBody.innerHTML = '';
    certBody.appendChild(tpl.content.cloneNode(true));
    certModal.hidden = false;
    document.body.classList.add('menu-open');
    syncLenis();
    requestAnimationFrame(function(){ certModal.classList.add('open'); });
    if (certX) certX.focus({preventScroll:true});
  }
  function closeCert(){
    if (!certModal || certModal.hidden) return;
    certModal.classList.remove('open');
    document.body.classList.remove('menu-open');
    syncLenis();
    setTimeout(function(){
      certModal.hidden = true;
      certBody.innerHTML = '';
      if (certOpener) certOpener.focus({preventScroll:true});
    }, 220);
  }
  document.addEventListener('click', function(e){
    var openBtn = e.target.closest('[data-cert]');
    if (openBtn) { openCert(openBtn); return; }
    if (e.target.closest('[data-modal-close]')) closeCert();
  });

  /* ---------- case filter · 1현장 1카드 · Swiper ---------- */
  var filters = Array.prototype.slice.call(document.querySelectorAll('.filter'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.pcard'));
  var currentFilter = 'all';
  var gMQ = window.matchMedia('(max-width:1023px)');
  /* 2026-12-30 · ≤768px 시공사례는 가로 스와이프 대신 세로 2열 그리드 (769~1023 태블릿만 가로 스와이프) */
  var gGridMQ = window.matchMedia('(max-width:768px)');
  var gallerySwiper = null, certSwiper = null;
  /* 2026-12-31 · #caseSiteData 인라인 JSON → 외부 파일(assets/index-case-site-data.js)로 분리.
     2027-01-01 · 그 파일은 첫 화면에서 내려받지 않고 #cases 섹션 800px 전에 이 스크립트가 불러온다 —
     그래서 값을 붙잡지 않고 열 때마다 window.__BEO_CASE_SITE_DATA 를 읽는다. */
  function getSiteData(){ return window.__BEO_CASE_SITE_DATA || {}; }

  /* ---------- 시공사례 썸네일 선로딩 (2026-12-24 · 2026-12-30 수정) ----------
     태블릿 가로 스와이프(769~1023px)는 화면 밖 슬라이드의 loading="lazy" 이미지를 당겨올 때까지 빈 카드로 둔다.
     섹션이 600px 앞까지 오면 lazy 를 풀어 지금 붙어 있는 카드(9곳)만 미리 받아,
     스크롤 직후 스와이프·필터 전환 순간에 빈 카드가 보이지 않게 한다.
     2026-12-30 · ≤768px 2열 그리드는 네이티브 lazy 로딩이 그대로 동작하므로(스크롤하며 받는다)
     숨은 카드까지 전부 선로딩하지 않는다 — '더 보기' 전 카드·화면 밖 카드의 과대 후보(1000w) 선다운로드 제거. ---------- */
  var galleryWarm = false;
  function warmCard(c){
    var im = c.querySelector('img');
    if (!im) return;
    if (im.loading === 'lazy') im.loading = 'eager';
    /* 2026-12-25 · 스와이프 중 늦은 디코드로 빈 카드가 번쩍이지 않게 미리 디코드 */
    if (im.decode) { im.decode().catch(function(){}); }
  }
  function warmGalleryImages(){
    if (gGridMQ.matches) return;
    if (galleryWarm) return;
    galleryWarm = true;
    cards.forEach(function(c){ if (c.parentNode) warmCard(c); });
  }
  (function(){
    var gs = document.getElementById('gallerySwiper');
    if (!gs) return;
    if ('IntersectionObserver' in window) {
      var gio = new IntersectionObserver(function(entries){
        entries.forEach(function(en){
          if (en.isIntersecting) { warmGalleryImages(); gio.disconnect(); }
        });
      }, {rootMargin: '600px 0px'});
      gio.observe(gs);
    } else {
      warmGalleryImages();
    }
  })();

  function initGallerySwiper(){
    if (!gMQ.matches || gGridMQ.matches || gallerySwiper || !window.Swiper) return;
    var el = document.getElementById('gallerySwiper');
    if (!el) return;
    gallerySwiper = new window.Swiper(el, {
      slidesPerView: 1.12, spaceBetween: 10, speed: 420, watchOverflow: true,
      /* 2027-01-01 · 카드가 <button> 이라 Swiper 기본 a11y 의 role="group" 이 허용 역할이 아니다(axe aria-allowed-role) — 각 카드의 접근성 이름은 버튼 자체가 가진다 */
      a11y: { enabled: false },
      breakpoints: { 640: { slidesPerView: 1.68, spaceBetween: 12 }, 820: { slidesPerView: 2.12, spaceBetween: 14 } }
    });
  }
  function initCertSwiper(){
    if (!gMQ.matches || certSwiper || !window.Swiper) return;
    var el = document.getElementById('certSwiper');
    if (!el) return;
    certSwiper = new window.Swiper(el, {
      slidesPerView: 1.04, spaceBetween: 12, speed: 420, watchOverflow: true,
      pagination: { el: el.querySelector('.cert-pag'), clickable: true },
      breakpoints: { 640: { slidesPerView: 1.32, spaceBetween: 14 } }
    });
  }
  function destroyGallerySwiper(){
    if (gallerySwiper) { gallerySwiper.destroy(true, true); gallerySwiper = null; }
  }
  function destroySwipers(){
    destroyGallerySwiper();
    if (certSwiper) { certSwiper.destroy(true, true); certSwiper = null; }
  }
  function setupSwipers(){
    if (gMQ.matches) { initGallerySwiper(); initCertSwiper(); }
  }
  /* ---------- 2027-01-01 · 무거운 보조 스크립트 지연 로드 (첫 화면 대역폭·파싱을 히어로·본문에 먼저 내준다) ----------
     · 사례 데이터(index-case-site-data.js) — #cases 800px 전에 1회 로드. 카드를 먼저 누르면 로드 후 그 카드를 연다.
     · 중고마켓(index-market.js) — #used 400px 전 또는 #used·#chat= 진입 시 1회 로드. */
  function loadExternalOnce(key, src){
    if (loadExternalOnce[key]) return loadExternalOnce[key];
    var p = new Promise(function(res){
      var s = document.createElement('script');
      s.src = src; s.async = true;
      s.onload = s.onerror = function(){ res(); };
      document.head.appendChild(s);
    });
    loadExternalOnce[key] = p;
    return p;
  }
  function loadCaseSiteData(){ return loadExternalOnce('caseSiteData', 'assets/index-case-site-data.js?v=20270101a'); }
  function loadMarketScript(){ return loadExternalOnce('market', 'assets/index-market.js?v=20261231d'); }
  /* 스와이퍼(≤1023px 전용)는 index.html head 인라인 스크립트가 첫 로드 때, 데스크톱→좁은 폭 리사이즈 때는 이 함수가 불러온다 */
  function ensureSwiper(){
    if (window.Swiper) { setupSwipers(); return; }
    window.__beoOnSwiper = setupSwipers;
    if (window.__beoSwiperLoading) return;
    window.__beoSwiperLoading = true;
    var l = document.createElement('link');
    l.rel = 'stylesheet'; l.href = 'https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.css';
    var st = document.head.querySelector('style');
    if (st) document.head.insertBefore(l, st); else document.head.appendChild(l);
    var s = document.createElement('script');
    s.src = 'https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.js';
    s.async = true;
    s.onload = function(){ if (window.Swiper && window.__beoOnSwiper) window.__beoOnSwiper(); };
    document.head.appendChild(s);
  }
  function whenNear(el, margin, fn){
    if (!el) return;
    if (!('IntersectionObserver' in window)) { fn(); return; }
    var io = new IntersectionObserver(function(es){
      es.forEach(function(e){ if (e.isIntersecting) { io.disconnect(); fn(); } });
    }, { rootMargin: margin + 'px 0px' });
    io.observe(el);
  }
  /* ---------- 2026-12-30 · 시공사례 9곳씩 더 보기 (Slot 4-B 후속 · 한눈에 보기 그리드 토글 대체) ----------
     처음에는 지금 필터 기준 9곳만 보여 주고, '더 보기' 버튼을 누를 때마다 9곳씩 이어서 보여 준다.
     카드 DOM·이미지 srcset·PhotoSwipe 핸들러는 그대로 재사용하고, 모바일 Swiper 에는 appendSlide 로 잇는다. ---------- */
  /* 모바일 2열 그리드 = 10곳(5줄) · 태블릿·데스크톱 = 9곳(3줄/3×3) — 1줄에 1개만 남는 고아 카드 방지 */
  function casesPageSize(){ return gGridMQ.matches ? 10 : 9; }
  var CASES_PAGE = casesPageSize();
  var casesShown = CASES_PAGE;
  function matchedCards(kind){
    return cards.filter(function(c){ return kind === 'all' || c.getAttribute('data-kind') === kind; });
  }
  function updateCasesMore(){
    var box = document.getElementById('casesMore');
    var btn = document.getElementById('casesMoreBtn');
    var cnt = document.getElementById('casesMoreCount');
    var done = document.getElementById('casesMoreDone');
    if (!box || !btn || !done) return;
    var total = matchedCards(currentFilter).length;
    var shown = Math.min(casesShown, total);
    if (total <= CASES_PAGE) { box.hidden = true; return; }
    box.hidden = false;
    if (shown >= total) {
      btn.hidden = true;
      done.hidden = false;
      done.innerHTML = '<b>' + total + '곳</b>을 모두 보았습니다.';
      return;
    }
    btn.hidden = false;
    done.hidden = true;
    if (cnt) cnt.textContent = '(' + shown + ' / ' + total + '곳)';
    btn.setAttribute('aria-label', '더 보기 — ' + total + '곳 중 ' + shown + '곳 표시 중, ' + Math.min(CASES_PAGE, total - shown) + '곳 더 보기');
  }
  function renderCases(){
    var wrapEl = document.getElementById('gallery');
    if (!wrapEl) return;
    var matched = matchedCards(currentFilter);
    cards.forEach(function(c){ if (c.parentNode) c.parentNode.removeChild(c); });
    matched.slice(0, casesShown).forEach(function(c){ c.hidden = false; wrapEl.appendChild(c); });
  }
  function syncFilterCounts(){
    filters.forEach(function(f){
      var b = f.querySelector('b');
      if (b) b.textContent = String(matchedCards(f.getAttribute('data-filter')).length);
    });
  }
  function applyFilter(kind){
    currentFilter = kind;
    var cc = document.getElementById('clinic-check');
    if (cc) cc.hidden = (kind !== 'clinic');
    galleryWarm = false;
    filters.forEach(function(f){
      f.setAttribute('aria-pressed', f.getAttribute('data-filter') === kind ? 'true' : 'false');
    });
    if (gallerySwiper) { gallerySwiper.destroy(true, true); gallerySwiper = null; }
    casesShown = CASES_PAGE;
    renderCases();
    if (gMQ.matches) { if (window.Swiper) initGallerySwiper(); else ensureSwiper(); }
    warmGalleryImages();
    updateCasesMore();
  }
  function showMoreCases(){
    var matched = matchedCards(currentFilter);
    var next = matched.slice(casesShown, casesShown + CASES_PAGE);
    if (!next.length) { updateCasesMore(); return; }
    casesShown += next.length;
    next.forEach(function(c){ c.hidden = false; });
    if (gallerySwiper && gMQ.matches) {
      gallerySwiper.appendSlide(next);
      gallerySwiper.update();
      next.forEach(warmCard);
    } else {
      var wrapEl = document.getElementById('gallery');
      if (wrapEl) next.forEach(function(c){ wrapEl.appendChild(c); });
    }
    updateCasesMore();
  }
  (function(){
    var btn = document.getElementById('casesMoreBtn');
    if (btn) btn.addEventListener('click', showMoreCases);
    syncFilterCounts();
    renderCases();
    updateCasesMore();
  })();
  /* 2027-01-01 · 필터 탭 자동 스크롤 기준: gallery - 120 고정 오프셋 → .filters 상단 - 고정 헤더 높이 - 12px.
     종전에는 64px 헤더 뒤로 알약 상단 30px이 가려 연속 필터 전환이 막혔고, 청력검사실(#clinic-check)이
     끼어들면 탭 줄이 화면 밖으로 밀렸다. .filters 에는 .rv 등장 트랜스폼(translateY)이 있어
     getBoundingClientRect 대신 레이아웃 좌표(offsetTop 누적)로 기준을 잡는다. */
  function casesFiltersTop(){
    var anchor = document.querySelector('#cases .filters');
    if (!anchor) return null;
    var y = 0;
    for (var el = anchor; el; el = el.offsetParent) y += el.offsetTop;
    var head = document.querySelector('.site-head');
    var headH = head ? head.getBoundingClientRect().height : 64;
    return Math.max(0, y - headH - 12);
  }
  filters.forEach(function(f){
    f.addEventListener('click', function(){
      applyFilter(f.getAttribute('data-filter'));
      var top = casesFiltersTop();
      if (top == null) return;
      if (window.__lenis) window.__lenis.scrollTo(top);
      else window.scrollTo({top: top, behavior:'smooth'});
    });
  });
  /* 스와이퍼 초기화 — ≤1023px 첫 로드에서는 head 인라인 스크립트가 미리 불러 둔 Swiper 로 원래 타이밍 그대로 초기화한다 */
  window.__beoOnSwiper = setupSwipers;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', setupSwipers);
  else setupSwipers();
  window.addEventListener('load', setupSwipers);
  /* 2027-01-01 · 시공사례 라이트박스 데이터 · 중고마켓 스크립트 지연 로드 */
  whenNear(document.getElementById('cases'), 800, loadCaseSiteData);
  var usedSec = document.getElementById('used');
  function marketNeededNow(){
    var h = location.hash || '';
    return h === '#used' || /^#chat=/i.test(h);
  }
  if (marketNeededNow()) loadMarketScript();
  else {
    whenNear(usedSec, 400, loadMarketScript);
    window.addEventListener('hashchange', function(){ if (marketNeededNow()) loadMarketScript(); });
  }
  /* 2026-12-30 · 브레이크포인트를 넘나들 때(768·1023px) 스와이프 ↔ 2열 그리드 전환과 더 보기 단위(10↔9)를 다시 맞춘다 */
  function onGalleryBreakpoint(){
    var page = casesPageSize();
    var pageChanged = page !== CASES_PAGE;
    if (pageChanged) {
      CASES_PAGE = page;
      /* 2026-12-30 · 브레이크포인트 왕복(390↔820)에서 보여 준 카드 수가 부풀지 않게 가장 가까운 페이지 배수로 맞춘다 (10→9→10 · 20→18→20) */
      casesShown = Math.max(page, Math.round(casesShown / page) * page);
    }
    destroyGallerySwiper();
    if (pageChanged) renderCases();
    if (gMQ.matches && !gGridMQ.matches) { if (window.Swiper) initGallerySwiper(); else ensureSwiper(); warmGalleryImages(); }
    if (pageChanged) updateCasesMore();
  }
  function bindGalleryMQ(mq){
    if (mq.addEventListener) mq.addEventListener('change', onGalleryBreakpoint);
    else if (mq.addListener) mq.addListener(onGalleryBreakpoint);
  }
  bindGalleryMQ(gMQ);
  bindGalleryMQ(gGridMQ);

  /* ---------- PhotoSwipe v5 (핀치줌 · 1:1 손터치 스와이프) ---------- */
  var pswpModulePromise = null, pswpCssPromise = null;
  /* 2027-01-01 · 포토스와이퍼 CSS 는 사례 뷰어를 처음 열 때만 받는다(첫 화면 요청 0) — 모듈과 함께 기다려 초기화 전 레이아웃이 잡히게 한다 */
  function ensurePhotoSwipeCss(){
    if (!pswpCssPromise) pswpCssPromise = new Promise(function(res){
      var l = document.createElement('link');
      l.rel = 'stylesheet';
      l.href = 'https://cdn.jsdelivr.net/npm/photoswipe@5.4.4/dist/photoswipe.css';
      l.onload = l.onerror = function(){ res(); };
      var st = document.head.querySelector('style');
      if (st) document.head.insertBefore(l, st); else document.head.appendChild(l);
    });
    return pswpCssPromise;
  }
  function loadPhotoSwipe(){
    if (!pswpModulePromise) pswpModulePromise = Promise.all([
      ensurePhotoSwipeCss(),
      import('https://cdn.jsdelivr.net/npm/photoswipe@5.4.4/dist/photoswipe.esm.min.js')
    ]).then(function(r){ return r[1]; });
    return pswpModulePromise;
  }
  /* 2027-01-01 · 시공사례 뷰어 하단 CTA — 같은 조건 견적 직결.
     new·clinic → quote.html?from=case · move → relocation.html?from=case.
     사례 데이터에 등급·규격 실측 필드가 없어(제목·설명·분류뿐) 추측 프리필 없이 from=case 만 넘긴다. */
  function caseCta(site, card){
    var kind = (site && site.kind) || (card && card.getAttribute('data-kind')) || 'new';
    var move = kind === 'move';
    return {
      href: move ? 'relocation.html?from=case' : 'quote.html?from=case',
      label: move ? '비슷한 이전설치 견적 보기' : '이 사례처럼 신규 견적 보기'
    };
  }
  function openCasePhotos(card){
    /* 사례 데이터가 아직 안 왔으면(섹션을 건너뛰고 바로 누른 경우) 받은 뒤 그 카드를 연다 — 실패 시 재시도 루프 없음 */
    if (!window.__BEO_CASE_SITE_DATA) {
      if (!openCasePhotos.waiting) {
        openCasePhotos.waiting = true;
        loadCaseSiteData().then(function(){ openCasePhotos.waiting = false; if (window.__BEO_CASE_SITE_DATA) openCasePhotos(card); });
      }
      return;
    }
    var key = card.getAttribute('data-site');
    var site = getSiteData()[key];
    if (!site || !site.photos || !site.photos.length) { openLbox(card); return; }
    var cta = caseCta(site, card);
    var items = site.photos.map(function(p){
      return { src: p.src, width: p.width, height: p.height, alt: p.alt || site.title, cap: p.cap || '', title: site.title, tag: site.tag || '' };
    });
    loadPhotoSwipe().then(function(mod){
      var PhotoSwipe = (mod && (mod.default || mod.PhotoSwipe)) || window.PhotoSwipe;
      if (!PhotoSwipe) { openLbox(card); return; }
      var pswp = new PhotoSwipe({
        dataSource: items,
        index: 0,
        bgOpacity: 1,
        showHideAnimationType: 'fade',
        wheelToZoom: true,
        pinchToClose: true,
        closeOnVerticalDrag: false,
        /* 하단 캡션 + CTA 버튼이 사진을 가리지 않게 아래 여백을 넓힌다(2027-01-01) */
        paddingFn: function(vp){
          return { top: 60, bottom: vp.x <= 640 ? 178 : 150, left: 0, right: 0 };
        }
      });
      pswp.on('afterInit', function(){
        var ui = document.createElement('div');
        ui.className = 'pswp-ui';
        ui.innerHTML = '<div class="pswp-top">'
          + '<span class="pswp-count" aria-live="polite"></span>'
          + '<button type="button" class="pswp-btn pswp-close" aria-label="닫기"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>'
          + '</div>'
          + '<button type="button" class="pswp-btn pswp-prev" aria-label="이전 사진"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></button>'
          + '<button type="button" class="pswp-btn pswp-next" aria-label="다음 사진"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></button>'
          + '<div class="pswp-cap"><em hidden></em><b></b><span></span>'
          + '<a class="pswp-cta" href="' + cta.href + '">' + cta.label
          + '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6"/></svg></a></div>';
        pswp.element.appendChild(ui);
        pswp.element.setAttribute('data-lenis-prevent', '');
        var countEl = ui.querySelector('.pswp-count');
        var tagEl = ui.querySelector('.pswp-cap em');
        var titleEl = ui.querySelector('.pswp-cap b');
        var capEl = ui.querySelector('.pswp-cap span');
        var prevBtn = ui.querySelector('.pswp-prev');
        var nextBtn = ui.querySelector('.pswp-next');
        function sync(){
          var slide = pswp.currSlide;
          var data = (slide && slide.data) || items[0];
          var idx = slide ? slide.index : 0;
          countEl.textContent = (idx + 1) + ' / ' + items.length;
          if (data.tag) { tagEl.textContent = data.tag; tagEl.hidden = false; } else { tagEl.hidden = true; tagEl.textContent = ''; }
          titleEl.textContent = data.title || site.title || '';
          capEl.textContent = data.cap || '';
          if (prevBtn) prevBtn.disabled = idx <= 0;
          if (nextBtn) nextBtn.disabled = idx >= items.length - 1;
        }
        ui.querySelector('.pswp-close').addEventListener('click', function(){ pswp.close(); });
        if (prevBtn) prevBtn.addEventListener('click', function(){ pswp.prev(); });
        if (nextBtn) nextBtn.addEventListener('click', function(){ pswp.next(); });
        pswp.on('change', sync);
        pswp.on('slideActivate', sync);
        pswp.on('afterSetContent', sync);
        sync();
      });
      pswp.on('close', function(){ document.body.classList.remove('menu-open'); syncLenis(); });
      document.body.classList.add('menu-open');
      syncLenis();
      pswp.init();
    }).catch(function(){ openLbox(card); });
  }
  cards.forEach(function(c){
    c.addEventListener('click', function(){ openCasePhotos(c); });
  });

  /* ---------- lightbox (PhotoSwipe 로드 실패 시 폴백) ---------- */
  var lbox = document.getElementById('lbox');
  var lboxImg = document.getElementById('lboxImg');
  var lboxTitle = document.getElementById('lboxTitle');
  var lboxCap = document.getElementById('lboxCap');
  var lboxTag = document.getElementById('lboxTag');
  var lboxCount = document.getElementById('lboxCount');
  var lboxClose = document.getElementById('lboxClose');
  var lboxPrev = document.getElementById('lboxPrev');
  var lboxNext = document.getElementById('lboxNext');
  var lboxCta = document.getElementById('lboxCta');
  var lbIndex = -1;
  var lbOpener = null;
  var lbList = [];
  function showSlide(i){
    if (!lbList.length) return;
    lbIndex = (i + lbList.length) % lbList.length;
    var p = lbList[lbIndex];
    lboxImg.src = p.src;
    lboxImg.alt = p.alt || '';
    lboxTitle.textContent = p.title || '';
    lboxCap.textContent = p.cap || '';
    if (p.tag) { lboxTag.textContent = p.tag; lboxTag.hidden = false; } else { lboxTag.hidden = true; lboxTag.textContent = ''; }
    lboxCount.textContent = (lbIndex + 1) + ' / ' + lbList.length;
    lboxPrev.style.visibility = lbList.length > 1 ? 'visible' : 'hidden';
    lboxNext.style.visibility = lbList.length > 1 ? 'visible' : 'hidden';
  }
  function openLbox(card){
    var site = getSiteData()[card.getAttribute('data-site')];
    if (!site) return;
    lbList = site.photos.map(function(p){ return { src: p.src, alt: p.alt, cap: p.cap, title: site.title, tag: site.tag || '' }; });
    if (lboxCta) {
      var cta = caseCta(site, card);
      var ctaSvg = lboxCta.querySelector('svg');
      lboxCta.href = cta.href;
      lboxCta.textContent = cta.label;
      if (ctaSvg) lboxCta.appendChild(ctaSvg);
    }
    lbOpener = card;
    showSlide(0);
    lbox.hidden = false;
    document.body.classList.add('menu-open');
    syncLenis();
    requestAnimationFrame(function(){ lbox.classList.add('open'); });
    if (lboxClose) lboxClose.focus({preventScroll:true});
  }
  function closeLbox(){
    if (!lbox || lbox.hidden) return;
    lbox.classList.remove('open');
    document.body.classList.remove('menu-open');
    syncLenis();
    setTimeout(function(){
      lbox.hidden = true;
      if (lbOpener) lbOpener.focus({preventScroll:true});
    }, 220);
  }
  if (lboxClose) lboxClose.addEventListener('click', closeLbox);
  if (lboxPrev) lboxPrev.addEventListener('click', function(e){ e.stopPropagation(); showSlide(lbIndex - 1); });
  if (lboxNext) lboxNext.addEventListener('click', function(e){ e.stopPropagation(); showSlide(lbIndex + 1); });
  if (lbox) lbox.addEventListener('click', function(e){
    if (e.target === lbox || e.target.classList.contains('lbox-inner')) closeLbox();
  });

  /* ---------- 3D 시뮬레이터 스틸 4컷 크로스페이드 (가벼운 WebP · 60fps opacity) ---------- */
  var cfgShots = Array.prototype.slice.call(document.querySelectorAll('.cfg-shot'));
  if (cfgShots.length > 1) {
    var cReduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var cIdx = 0, cTimer = null;
    var cShow = function(k){
      cIdx = ((k % cfgShots.length) + cfgShots.length) % cfgShots.length;
      cfgShots.forEach(function(s, j){ s.classList.toggle('is-active', j === cIdx); });
    };
    var cStop = function(){ if (cTimer) { clearInterval(cTimer); cTimer = null; } };
    var cStart = function(){
      cStop();
      if (cReduce || document.hidden) return;
      cTimer = setInterval(function(){ cShow(cIdx + 1); }, 3200);
    };
    document.addEventListener('visibilitychange', function(){ if (document.hidden) cStop(); else cStart(); });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function(entries){
        entries.forEach(function(en){ if (en.isIntersecting) cStart(); else cStop(); });
      }, {rootMargin: '300px 0px'}).observe(cfgShots[0]);
    } else {
      cStart();
    }
  }

  /* ---------- keyboard ---------- */
  document.addEventListener('keydown', function(e){
    if (e.key === 'Escape') {
      if (lbox && !lbox.hidden) { closeLbox(); return; }
      if (certModal && !certModal.hidden) { closeCert(); return; }
      if (menu && menu.classList.contains('open')) setMenu(false);
    }
    if (lbox && !lbox.hidden) {
      if (e.key === 'ArrowLeft') showSlide(lbIndex - 1);
      if (e.key === 'ArrowRight') showSlide(lbIndex + 1);
      if (e.key === 'Tab') {
        // keep focus inside the lightbox
        var f = [lboxClose, lboxPrev, lboxNext, lboxCta].filter(function(el){ return el && el.style.visibility !== 'hidden'; });
        if (!f.length) return;
        e.preventDefault();
        var idx = f.indexOf(document.activeElement);
        var next = e.shiftKey ? (idx <= 0 ? f.length - 1 : idx - 1) : (idx === f.length - 1 ? 0 : idx + 1);
        f[next].focus();
      }
    } else if (certModal && !certModal.hidden) {
      if (e.key === 'Tab') {
        var ff = Array.prototype.slice.call(certModal.querySelectorAll('button, a[href]')).filter(function(el){ return el.offsetParent !== null; });
        if (!ff.length) return;
        e.preventDefault();
        var ii = ff.indexOf(document.activeElement);
        var nn = e.shiftKey ? (ii <= 0 ? ff.length - 1 : ii - 1) : (ii === ff.length - 1 ? 0 : ii + 1);
        ff[nn].focus();
      }
    } else if (menu && menu.classList.contains('open')) {
      if (e.key === 'Tab') {
        var mf = Array.prototype.slice.call(menu.querySelectorAll('a[href]'));
        if (!mf.length) return;
        e.preventDefault();
        var mi = mf.indexOf(document.activeElement);
        var mn = e.shiftKey ? (mi <= 0 ? mf.length - 1 : mi - 1) : (mi === mf.length - 1 ? 0 : mi + 1);
        mf[mn].focus();
      }
    }
  });

  /* ---------- smooth anchor offset (for browsers without scroll-padding) ---------- */
  function scrollToAnchor(id, smooth){
    var target = id && document.getElementById(id);
    if (!target) return;
    var y = Math.max(0, target.getBoundingClientRect().top + window.pageYOffset - 76);
    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (window.__lenis) window.__lenis.scrollTo(y, smooth ? undefined : {immediate: true, force: true});
    if (!window.__lenis || !smooth) window.scrollTo({top: y, behavior: (smooth && !reduceMotion) ? 'smooth' : 'auto'});
  }
  document.addEventListener('click', function(e){
    var a = e.target.closest('a[href^="#"]');
    if (!a) return;
    var id = a.getAttribute('href').slice(1);
    if (!id) return;
    var target = document.getElementById(id);
    if (!target) return;
    e.preventDefault();
    if (menu && menu.classList.contains('open')) setMenu(false);
    /* #3892: 기록을 덮어쓰지 않고 쌓아 뒤로가기에서 이전 화면(index-beta)으로 돌아오게 한다 */
    if (location.hash !== '#' + id) history.pushState(null, '', '#' + id);
    scrollToAnchor(id, true);
  });
  /* #3892: 뒤로·앞으로가기 때 주소의 앵커 위치로 화면을 맞춘다(빈 해시 → 베타 첫 화면).
     브라우저 자체 스크롤 복원 뒤에 실행되도록 다음 틱에 옮긴다. */
  window.addEventListener('popstate', function(){
    var id = (location.hash || '').replace(/^#/, '');
    setTimeout(function(){
      if (!id) {
        if (window.__lenis) window.__lenis.scrollTo(0, {immediate: true, force: true});
        window.scrollTo({top: 0, behavior: 'auto'});
        return;
      }
      scrollToAnchor(id, false);
    }, 0);
  });
})();
