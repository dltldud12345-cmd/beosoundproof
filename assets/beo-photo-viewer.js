/* 베오 사진 스와이프 뷰어 — 공용 (admin.html · relocation-admin.html · relocation.html · relocation-beta.html)
   - iOS Safari: 가로 scroll-snap 트랙(네이티브 관성 스크롤)로 손가락 좌우 스와이프
   - 기존 버튼(이전/다음/닫기/1 / N) 유지 + PC·접근성용 좌우 화살표 + 키보드 ←/→/Esc
   - 배경 스크롤 잠금·복원, 원본 화질 그대로 표시, 로딩 실패 안내, 1장뿐일 때 튕김 최소화 */
(function(){
  "use strict";

  function reduceMotion(){
    try { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); }
    catch (e) { return false; }
  }

  function buildRoot(){
    var root = document.createElement("div");
    root.className = "beo-pv";
    root.hidden = true;
    root.innerHTML = '<div class="beo-pv-track" data-pv-track tabindex="0" aria-label="사진 목록"></div>'
      + '<button type="button" class="beo-pv-arrow prev" data-pv-prev aria-label="이전 사진">‹</button>'
      + '<button type="button" class="beo-pv-arrow next" data-pv-next aria-label="다음 사진">›</button>'
      + '<div class="beo-pv-bar">'
      +   '<button type="button" data-pv-prev>이전</button>'
      +   '<span class="beo-pv-count" data-pv-count>1 / 1</span>'
      +   '<button type="button" data-pv-next>다음</button>'
      +   '<button type="button" data-pv-close aria-label="사진 뷰어 닫기">✕ 닫기</button>'
      + '</div>';
    return root;
  }

  function init(root){
    if (!root) return null;
    if (root.__beoPv) return root.__beoPv;

    root.classList.add("beo-pv");
    if (!root.hasAttribute("role")) root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    if (!root.hasAttribute("aria-label")) root.setAttribute("aria-label", "사진 크게 보기");

    var track = root.querySelector("[data-pv-track]");
    if (!track){
      track = document.createElement("div");
      track.className = "beo-pv-track";
      track.setAttribute("data-pv-track", "");
      track.tabIndex = 0;
      root.insertBefore(track, root.firstChild);
    }
    var countEl = root.querySelector("[data-pv-count]");
    var prevBtns = Array.prototype.slice.call(root.querySelectorAll("[data-pv-prev]"));
    var nextBtns = Array.prototype.slice.call(root.querySelectorAll("[data-pv-next]"));
    var closeBtns = Array.prototype.slice.call(root.querySelectorAll("[data-pv-close]"));

    var st = {
      photos: [],
      idx: 0,
      open: false,
      raf: 0,
      settleTimer: 0,
      snapTimer: 0,
      lastScrollAt: 0,
      suppressClickUntil: 0,
      lastFocus: null,
      lock: null,
      drag: null,
      prog: null
    };

    function lockScroll(){
      if (st.lock) return;
      var de = document.documentElement, b = document.body;
      st.lock = {
        htmlOv: de.style.overflow,
        bodyOv: b.style.overflow,
        hadClass: de.classList.contains("beo-pv-open")
      };
      de.classList.add("beo-pv-open");
      de.style.overflow = "hidden";
      b.style.overflow = "hidden";
    }
    function unlockScroll(){
      if (!st.lock) return;
      var de = document.documentElement, b = document.body;
      de.style.overflow = st.lock.htmlOv;
      b.style.overflow = st.lock.bodyOv;
      if (!st.lock.hadClass) de.classList.remove("beo-pv-open");
      st.lock = null;
    }

    function nearestIndex(){
      var n = st.photos.length;
      if (n <= 1) return 0;
      var w = track.clientWidth || 1;
      var i = Math.round(track.scrollLeft / w);
      return Math.max(0, Math.min(n - 1, i));
    }
    function updateCount(){
      if (countEl) countEl.textContent = (st.idx + 1) + " / " + st.photos.length;
    }
    function setNav(on){
      prevBtns.concat(nextBtns).forEach(function(b){ b.hidden = !on; });
      root.classList.toggle("is-single", !on);
    }
    function preloadAround(i){
      var n = st.photos.length;
      if (n < 2) return;
      [i - 1, i + 1].forEach(function(k){
        k = (k + n) % n;
        var url = st.photos[k];
        if (!url || url === st.photos[i]) return;
        var im = new Image();
        im.src = url;
      });
    }

    function render(){
      track.innerHTML = "";
      st.photos.forEach(function(url, i){
        var slide = document.createElement("div");
        slide.className = "beo-pv-slide";
        slide.setAttribute("data-pv-slide", String(i));
        var img = document.createElement("img");
        img.alt = "사진 " + (i + 1);
        img.decoding = "async";
        img.draggable = false;
        img.addEventListener("load", function(){ slide.classList.remove("is-error"); });
        img.addEventListener("error", function(){ slide.classList.add("is-error"); });
        img.src = url;
        if (img.complete && img.naturalWidth > 0) slide.classList.remove("is-error");
        var err = document.createElement("div");
        err.className = "beo-pv-err";
        err.textContent = "사진을 불러오지 못했습니다.";
        slide.appendChild(img);
        slide.appendChild(err);
        track.appendChild(slide);
      });
    }

    function syncFromScroll(){
      if (!st.open) return;
      var i = nearestIndex();
      if (st.prog){
        if (i === st.prog.target || Date.now() >= st.prog.until){
          st.prog = null;
          if (i !== st.idx){
            st.idx = i;
            updateCount();
            preloadAround(i);
          }
        }
        return;
      }
      if (i !== st.idx){
        st.idx = i;
        updateCount();
        preloadAround(i);
      }
    }
    function onScroll(){
      /* 버튼·키보드로 보낸 프로그램 스크롤은 '방금 스와이프함' 가드에 넣지 않는다 */
      if (!st.prog) st.lastScrollAt = Date.now();
      if (st.raf) return;
      st.raf = requestAnimationFrame(function(){
        st.raf = 0;
        syncFromScroll();
      });
      if (st.settleTimer) clearTimeout(st.settleTimer);
      st.settleTimer = setTimeout(function(){ st.settleTimer = 0; syncFromScroll(); }, 120);
    }

    function goTo(i, opts){
      var n = st.photos.length;
      if (n < 2) return;
      i = ((i % n) + n) % n;
      var prev = st.idx;
      st.idx = i;
      updateCount();
      var w = track.clientWidth || 1;
      var target = i * w;
      /* 1칸 이동은 부드럽게, 끝→처음 순환은 중간 사진을 훑지 않게 바로 이동 */
      var instant = (opts && opts.instant) || reduceMotion() || Math.abs(i - prev) > 1;
      st.prog = { target: i, until: Date.now() + (instant ? 120 : 520) };
      try {
        if (!instant && track.scrollTo) track.scrollTo({ left: target, behavior: "smooth" });
        else track.scrollLeft = target;
      } catch (e) { track.scrollLeft = target; }
      preloadAround(i);
    }
    function step(dir){
      if (!st.open || st.photos.length < 2) return;
      goTo(st.idx + dir);
    }

    function onResize(){
      if (!st.open) return;
      var w = track.clientWidth || 1;
      track.scrollLeft = st.idx * w;
    }
    function onKey(e){
      if (!st.open) return;
      var k = e.key;
      if (k === "Escape" || k === "Esc" || e.keyCode === 27){
        e.preventDefault();
        e.stopPropagation();
        close();
        return;
      }
      if (st.photos.length < 2) return;
      if (k === "ArrowLeft"){ e.preventDefault(); e.stopPropagation(); step(-1); }
      else if (k === "ArrowRight"){ e.preventDefault(); e.stopPropagation(); step(1); }
    }

    function close(){
      if (!st.open){
        root.hidden = true;
        return;
      }
      st.open = false;
      st.prog = null;
      if (st.raf){ cancelAnimationFrame(st.raf); st.raf = 0; }
      if (st.settleTimer){ clearTimeout(st.settleTimer); st.settleTimer = 0; }
      if (st.snapTimer){ clearTimeout(st.snapTimer); st.snapTimer = 0; }
      document.removeEventListener("keydown", onKey, true);
      window.removeEventListener("resize", onResize);
      root.classList.remove("is-open");
      root.hidden = true;
      track.classList.remove("is-dragging");
      st.drag = null;
      unlockScroll();
      var f = st.lastFocus;
      st.lastFocus = null;
      if (f && f.focus && document.contains(f)){
        try { f.focus({ preventScroll: true }); } catch (e) { try { f.focus(); } catch (e2) {} }
      }
    }

    function open(photos, idx){
      photos = Array.isArray(photos) ? photos.filter(function(u){ return typeof u === "string" && u; }) : [];
      if (!photos.length) return;
      idx = Number(idx);
      if (!isFinite(idx)) idx = 0;
      idx = Math.max(0, Math.min(Math.floor(idx), photos.length - 1));

      st.lastFocus = document.activeElement;
      st.photos = photos;
      st.idx = idx;
      st.prog = null;
      root.hidden = false;
      render();
      var many = photos.length > 1;
      setNav(many);
      updateCount();

      if (!st.open){
        st.open = true;
        lockScroll();
        /* 캡처 단계: 뷰어 위에서 Esc를 눌렀을 때 뒤의 관리자 패널까지 같이 닫히지 않게 */
        document.addEventListener("keydown", onKey, true);
        window.addEventListener("resize", onResize);
      }
      /* 숨김 해제 뒤 레이아웃이 잡히면 현재 사진 위치로 정렬(iOS 주소창·회전 대비 2프레임) */
      var align = function(){
        if (!st.open) return;
        var w = track.clientWidth || 1;
        track.scrollLeft = st.idx * w;
      };
      align();
      requestAnimationFrame(function(){ align(); requestAnimationFrame(align); });
      try { track.focus({ preventScroll: true }); } catch (e) { try { track.focus(); } catch (e2) {} }
      preloadAround(idx);
    }

    /* --- 버튼 --- */
    prevBtns.forEach(function(b){
      b.addEventListener("click", function(e){ e.preventDefault(); step(-1); });
    });
    nextBtns.forEach(function(b){
      b.addEventListener("click", function(e){ e.preventDefault(); step(1); });
    });
    closeBtns.forEach(function(b){
      b.addEventListener("click", function(e){ e.preventDefault(); close(); });
    });

    /* --- 트랙: 스크롤 동기화 · 바깥(배경) 클릭 닫기 --- */
    track.addEventListener("scroll", onScroll, { passive: true });
    if ("onscrollend" in window){
      track.addEventListener("scrollend", function(){
        if (!st.prog) st.lastScrollAt = Date.now();
        syncFromScroll();
      });
    }
    track.addEventListener("dragstart", function(e){ e.preventDefault(); });
    track.addEventListener("touchstart", function(){ st.prog = null; }, { passive: true });
    track.addEventListener("click", function(e){
      if (!st.open) return;
      if (Date.now() < st.suppressClickUntil) return;
      var t = e.target;
      if (t && t.closest && t.closest("img, .beo-pv-err")) return;
      if (t === track || (t && t.closest && t.closest(".beo-pv-slide"))) close();
    });
    root.addEventListener("click", function(e){
      if (e.target === root) close();
    });

    /* --- 데스크톱 마우스 드래그 스와이프(터치·트랙패드는 브라우저 네이티브 스크롤 사용) --- */
    track.addEventListener("pointerdown", function(e){
      if (!st.open || e.pointerType !== "mouse" || e.button !== 0) return;
      if (e.target && e.target.closest && e.target.closest("button")) return;
      st.prog = null;
      if (st.snapTimer){ clearTimeout(st.snapTimer); st.snapTimer = 0; }
      track.classList.remove("is-dragging");
      st.drag = { id: e.pointerId, x: e.clientX, startLeft: track.scrollLeft, startIdx: st.idx, moved: false };
    });
    track.addEventListener("pointermove", function(e){
      var d = st.drag;
      if (!d || e.pointerId !== d.id) return;
      var dx = e.clientX - d.x;
      if (!d.moved){
        if (Math.abs(dx) < 6) return;
        d.moved = true;
        track.classList.add("is-dragging");
        try { track.setPointerCapture(e.pointerId); } catch (err) {}
      }
      track.scrollLeft = d.startLeft - dx;
      st.lastScrollAt = Date.now();
    });
    function endMouseDrag(e){
      var d = st.drag;
      if (!d) return;
      st.drag = null;
      if (!d.moved) return;
      st.suppressClickUntil = Date.now() + 160;
      var n = st.photos.length;
      var w = track.clientWidth || 1;
      var movedLeft = track.scrollLeft - d.startLeft;
      /* 마우스 드래그는 48px 이상 넘기면 한 칸 — 손가락 스냅과 비슷한 감도 */
      var targetIdx = d.startIdx;
      if (Math.abs(movedLeft) > Math.max(48, w * 0.12)){
        targetIdx = Math.max(0, Math.min(n - 1, d.startIdx + (movedLeft > 0 ? 1 : -1)));
      }
      st.idx = targetIdx;
      updateCount();
      preloadAround(targetIdx);
      var target = targetIdx * w;
      st.prog = { target: targetIdx, until: Date.now() + 420 };
      if (reduceMotion() || !track.scrollTo){
        track.scrollLeft = target;
        track.classList.remove("is-dragging");
      } else {
        try { track.scrollTo({ left: target, behavior: "smooth" }); }
        catch (err) { track.scrollLeft = target; }
        st.snapTimer = setTimeout(function(){
          st.snapTimer = 0;
          track.classList.remove("is-dragging");
        }, 360);
      }
    }
    track.addEventListener("pointerup", endMouseDrag);
    track.addEventListener("pointercancel", endMouseDrag);

    var api = {
      root: root,
      track: track,
      open: open,
      close: close,
      step: step,
      goTo: goTo
    };
    root.__beoPv = api;
    return api;
  }

  function create(opts){
    opts = opts || {};
    var root = buildRoot();
    if (opts.id) root.id = opts.id;
    (opts.parent || document.body).appendChild(root);
    return init(root);
  }

  window.BeoPhotoViewer = { init: init, create: create };
})();
