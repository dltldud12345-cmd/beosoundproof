/* 베오 사진 스와이프 뷰어 — 공용 (admin.html · relocation-admin.html · relocation.html · relocation-beta.html)
   - iOS Safari: 가로 scroll-snap 트랙(네이티브 관성 스크롤)로 손가락 좌우 스와이프
   - 확대: 두 손가락 핀치(1x~4x) · 더블탭/더블클릭 1x↔2.5x · 확대 중 드래그 패닝 · PC 휠 줌
     · 확대 중에는 트랙 스와이프를 잠가 패닝과 사진 넘김이 충돌하지 않는다
   - 기존 버튼(이전/다음/닫기/1 / N) 유지 + 배율 배지(누르면 1x 복원) + PC·접근성용 좌우 화살표 + 키보드 ←/→/Esc
   - 배경 스크롤 잠금·복원, 원본 화질 그대로 표시, 로딩 실패 안내, 1장뿐일 때 튕김 최소화 */
(function(){
  "use strict";

  var MAX_ZOOM = 4;
  var DBL_ZOOM = 2.5;
  var ZOOM_EPS = 1.02;

  function reduceMotion(){
    try { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); }
    catch (e) { return false; }
  }
  function clamp(v, lo, hi){ return Math.max(lo, Math.min(hi, v)); }
  function touchDist(a, b){
    var dx = a.clientX - b.clientX, dy = a.clientY - b.clientY;
    return Math.sqrt(dx * dx + dy * dy);
  }
  function touchMid(a, b){
    return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 };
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
      + '</div>'
      + '<button type="button" class="beo-pv-zoom" data-pv-zoom aria-label="배율 — 눌러서 원래 크기로" hidden>1×</button>';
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
    var zoomBtn = root.querySelector("[data-pv-zoom]");
    if (!zoomBtn){
      zoomBtn = document.createElement("button");
      zoomBtn.type = "button";
      zoomBtn.className = "beo-pv-zoom";
      zoomBtn.setAttribute("data-pv-zoom", "");
      zoomBtn.setAttribute("aria-label", "배율 — 눌러서 원래 크기로");
      zoomBtn.hidden = true;
      zoomBtn.textContent = "1×";
      root.appendChild(zoomBtn);
    }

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
      prog: null,
      zoom: { scale: 1, tx: 0, ty: 0, bc: null, bw: 0, bh: 0 },
      zoomImg: null,
      zoomAnimTimer: 0,
      pinch: null,
      panTouch: null,
      tap: null,
      lastTap: null,
      touchDblGuard: 0,
      lastTouchAt: 0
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

    /* ---------- 확대(줌) ---------- */
    function isZoomed(){ return st.zoom.scale > ZOOM_EPS; }
    function activeSlide(){
      return track.querySelector('.beo-pv-slide[data-pv-slide="' + st.idx + '"]') || track.children[st.idx] || null;
    }
    function activeImg(){
      var s = activeSlide();
      return s ? s.querySelector("img") : null;
    }
    function clearZoomAnimTimer(){
      if (st.zoomAnimTimer){ clearTimeout(st.zoomAnimTimer); st.zoomAnimTimer = 0; }
    }
    /* 배치(변형 전) 이미지 중심·크기 — scale 1 상태에서만 측정한다 */
    function measureBase(img){
      img = img || activeImg();
      if (!img) return false;
      var r = img.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) return false;
      st.zoom.bc = { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      st.zoom.bw = r.width;
      st.zoom.bh = r.height;
      return true;
    }
    function clampZoom(){
      var z = st.zoom;
      if (!z.bc) return;
      var vw = window.innerWidth || document.documentElement.clientWidth || 1;
      var vh = window.innerHeight || document.documentElement.clientHeight || 1;
      var W = z.bw * z.scale, H = z.bh * z.scale;
      if (W <= vw) z.tx = 0;
      else z.tx = clamp(z.tx, vw - z.bc.x - W / 2, W / 2 - z.bc.x);
      if (H <= vh) z.ty = 0;
      else z.ty = clamp(z.ty, vh - z.bc.y - H / 2, H / 2 - z.bc.y);
    }
    function updateZoomBadge(){
      var on = isZoomed();
      root.classList.toggle("is-zoomed", on);
      if (!zoomBtn) return;
      zoomBtn.hidden = !on;
      if (on){
        var t = Math.round(st.zoom.scale * 10) / 10;
        var label = (Math.abs(t - Math.round(t)) < 0.001 ? String(Math.round(t)) : t.toFixed(1)) + "×";
        zoomBtn.textContent = label;
        zoomBtn.setAttribute("aria-label", "배율 " + label + " — 눌러서 원래 크기로");
      }
    }
    function applyZoom(animate){
      var z = st.zoom;
      var img = st.zoomImg || activeImg();
      if (!img) return;
      if (z.scale <= 1.0001){
        if (st.zoomAnimTimer) clearTimeout(st.zoomAnimTimer);
        img.classList.remove("is-animating");
        img.style.transform = "";
        return;
      }
      st.zoomImg = img;
      clearZoomAnimTimer();
      if (animate && !reduceMotion()){
        img.classList.add("is-animating");
        st.zoomAnimTimer = setTimeout(function(){
          st.zoomAnimTimer = 0;
          img.classList.remove("is-animating");
        }, 240);
      } else {
        img.classList.remove("is-animating");
      }
      img.style.transform = "translate(" + z.tx.toFixed(2) + "px," + z.ty.toFixed(2) + "px) scale(" + z.scale.toFixed(4) + ")";
    }
    function resetZoom(animate){
      var had = st.zoom.scale > 1.0001 || !!st.zoomImg || st.zoom.tx !== 0 || st.zoom.ty !== 0;
      var img = st.zoomImg || activeImg();
      clearZoomAnimTimer();
      st.zoom = { scale: 1, tx: 0, ty: 0, bc: null, bw: 0, bh: 0 };
      st.zoomImg = null;
      st.pinch = null;
      st.panTouch = null;
      root.classList.remove("is-zoomed");
      track.classList.remove("is-panning");
      updateZoomBadge();
      if (img){
        if (animate && had && !reduceMotion()){
          img.classList.add("is-animating");
          img.style.transform = "";
          st.zoomAnimTimer = setTimeout(function(){
            st.zoomAnimTimer = 0;
            img.classList.remove("is-animating");
          }, 240);
        } else {
          img.classList.remove("is-animating");
          img.style.transform = "";
        }
      }
    }
    /* focal(화면 좌표) 아래의 지점을 고정한 채 targetScale 로 확대/축소 */
    function zoomAt(targetScale, focal, animate){
      var img = activeImg();
      if (!img) return;
      if (!isZoomed()){
        clearZoomAnimTimer();
        img.classList.remove("is-animating");
        img.style.transform = "";
        st.zoom = { scale: 1, tx: 0, ty: 0, bc: null, bw: 0, bh: 0 };
        if (!measureBase(img)) return;
        st.zoomImg = img;
      } else if (!st.zoom.bc){
        return;
      }
      var z = st.zoom;
      var ns = clamp(targetScale, 1, MAX_ZOOM);
      if (ns <= ZOOM_EPS + 0.0001){
        resetZoom(animate);
        return;
      }
      var f = focal || { x: (window.innerWidth || 1) / 2, y: (window.innerHeight || 1) / 2 };
      var k = ns / z.scale;
      z.tx = f.x - z.bc.x - (f.x - z.bc.x - z.tx) * k;
      z.ty = f.y - z.bc.y - (f.y - z.bc.y - z.ty) * k;
      z.scale = ns;
      clampZoom();
      applyZoom(animate);
      updateZoomBadge();
    }
    function toggleZoomAt(x, y, animate){
      if (isZoomed()) resetZoom(animate !== false);
      else zoomAt(DBL_ZOOM, { x: x, y: y }, animate !== false);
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
            resetZoom(false);
            st.idx = i;
            updateCount();
            preloadAround(i);
          }
        }
        return;
      }
      if (i !== st.idx){
        resetZoom(false);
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
      resetZoom(false);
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
      resetZoom(false);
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
      resetZoom(false);
      document.removeEventListener("keydown", onKey, true);
      window.removeEventListener("resize", onResize);
      root.classList.remove("is-open");
      root.hidden = true;
      track.classList.remove("is-dragging");
      st.drag = null;
      st.tap = null;
      st.lastTap = null;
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

      resetZoom(false);
      st.tap = null;
      st.lastTap = null;
      st.drag = null;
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
    zoomBtn.addEventListener("click", function(e){
      e.preventDefault();
      e.stopPropagation();
      if (isZoomed()) resetZoom(true);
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
    track.addEventListener("click", function(e){
      if (!st.open) return;
      if (Date.now() < st.suppressClickUntil) return;
      if (isZoomed()) return;
      var t = e.target;
      if (t && t.closest && t.closest("img, .beo-pv-err")) return;
      if (t === track || (t && t.closest && t.closest(".beo-pv-slide"))) close();
    });
    root.addEventListener("click", function(e){
      if (e.target === root) close();
    });

    /* --- 터치: 1x 스와이프는 네이티브 스크롤 유지 · 핀치 확대 · 확대 중 한 손가락 패닝 · 더블탭 --- */
    function beginPinch(e){
      var t1 = e.touches[0], t2 = e.touches[1];
      if (!t1 || !t2) return;
      if (!isZoomed()){
        /* 첫 손가락이 살짝 스크롤했더라도 현재 사진 위치로 되돌린 뒤 측정 */
        var w = track.clientWidth || 1;
        if (Math.abs(track.scrollLeft - st.idx * w) > 0.5){
          st.prog = null;
          track.scrollLeft = st.idx * w;
        }
        var img = activeImg();
        if (!img) return;
        clearZoomAnimTimer();
        img.classList.remove("is-animating");
        img.style.transform = "";
        st.zoom = { scale: 1, tx: 0, ty: 0, bc: null, bw: 0, bh: 0 };
        if (!measureBase(img)) return;
        st.zoomImg = img;
      }
      var d = touchDist(t1, t2) || 1;
      var m = touchMid(t1, t2);
      st.pinch = {
        lastDist: d, lastMid: m,
        lastScale: st.zoom.scale, lastTx: st.zoom.tx, lastTy: st.zoom.ty,
        moved: false
      };
      st.panTouch = null;
      st.tap = null;
      st.lastTap = null;
      if (st.snapTimer){ clearTimeout(st.snapTimer); st.snapTimer = 0; }
      st.suppressClickUntil = Date.now() + 400;
    }
    function updatePinch(e){
      var p = st.pinch;
      if (!p) return;
      var t1 = e.touches[0], t2 = e.touches[1];
      if (!t1 || !t2) return;
      var z = st.zoom;
      if (!z.bc) return;
      var d = touchDist(t1, t2) || 1;
      var m = touchMid(t1, t2);
      var ns = clamp(p.lastScale * (d / p.lastDist), 1, MAX_ZOOM);
      var k = ns / p.lastScale;
      z.tx = m.x - z.bc.x - (p.lastMid.x - z.bc.x - p.lastTx) * k;
      z.ty = m.y - z.bc.y - (p.lastMid.y - z.bc.y - p.lastTy) * k;
      z.scale = ns;
      clampZoom();
      applyZoom(false);
      updateZoomBadge();
      p.lastDist = d;
      p.lastMid = m;
      p.lastScale = ns;
      p.lastTx = z.tx;
      p.lastTy = z.ty;
      p.moved = true;
    }
    function startPanTouch(t){
      if (!t) return;
      st.panTouch = {
        x: t.clientX, y: t.clientY,
        tx: st.zoom.tx, ty: st.zoom.ty,
        moved: false
      };
    }
    function handleZoomedTap(x, y){
      var now = Date.now();
      if (st.lastTap && now - st.lastTap.t < 320 &&
          Math.abs(x - st.lastTap.x) < 36 && Math.abs(y - st.lastTap.y) < 36){
        st.lastTap = null;
        st.suppressClickUntil = now + 400;
        st.touchDblGuard = now + 700;
        toggleZoomAt(x, y, true);   /* 확대 중 더블탭 → 1x 복원 */
      } else {
        st.lastTap = { t: now, x: x, y: y };
      }
    }
    track.addEventListener("touchstart", function(e){
      if (!st.open) return;
      st.lastTouchAt = Date.now();
      st.prog = null;
      if (e.touches.length >= 2){
        if (e.cancelable) e.preventDefault();
        if (!st.pinch) beginPinch(e);
        return;
      }
      var t = e.touches[0];
      if (!t || st.pinch) return;
      if (isZoomed()){
        if (e.cancelable) e.preventDefault();
        startPanTouch(t);
      } else {
        var target = e.target;
        var onImg = !!(target && target.closest && target.closest("img"));
        /* 두 번째 탭이면 브라우저 기본 더블탭 확대(사파리)에 맡기지 않고 우리가 처리 */
        if (onImg && st.lastTap && Date.now() - st.lastTap.t < 330 &&
            Math.abs(t.clientX - st.lastTap.x) < 36 && Math.abs(t.clientY - st.lastTap.y) < 36 &&
            e.cancelable){
          e.preventDefault();
        }
        st.tap = { x: t.clientX, y: t.clientY, t: Date.now(), moved: false, onImg: onImg };
      }
    }, { passive: false });
    track.addEventListener("touchmove", function(e){
      if (!st.open) return;
      if (e.touches.length >= 2){
        if (e.cancelable) e.preventDefault();
        if (!st.pinch) beginPinch(e);
        updatePinch(e);
        return;
      }
      if (st.pinch){
        if (e.cancelable) e.preventDefault();
        return;
      }
      var t = e.touches[0];
      if (!t) return;
      if (isZoomed() && st.panTouch){
        var p = st.panTouch;
        var dx = t.clientX - p.x, dy = t.clientY - p.y;
        if (!p.moved){
          if (Math.abs(dx) < 4 && Math.abs(dy) < 4) return;
          p.moved = true;
        }
        if (e.cancelable) e.preventDefault();
        st.zoom.tx = p.tx + dx;
        st.zoom.ty = p.ty + dy;
        clampZoom();
        applyZoom(false);
        return;
      }
      if (st.tap && !st.tap.moved){
        if (Math.abs(t.clientX - st.tap.x) > 14 || Math.abs(t.clientY - st.tap.y) > 14) st.tap.moved = true;
      }
    }, { passive: false });
    track.addEventListener("touchend", function(e){
      if (!st.open) return;
      st.lastTouchAt = Date.now();
      if (st.pinch){
        if (e.touches.length >= 2) return;
        st.pinch = null;
        st.suppressClickUntil = Date.now() + 400;
        st.lastTap = null;
        if (!isZoomed()){
          resetZoom(false);
        } else {
          updateZoomBadge();
          if (e.touches.length === 1) startPanTouch(e.touches[0]);
        }
        return;
      }
      if (st.panTouch){
        if (e.touches.length === 0){
          var p = st.panTouch;
          st.panTouch = null;
          if (p.moved){
            st.suppressClickUntil = Date.now() + 260;
            st.lastTap = null;
          } else {
            var ct = e.changedTouches && e.changedTouches[0];
            if (ct){
              st.suppressClickUntil = Date.now() + 80;
              handleZoomedTap(ct.clientX, ct.clientY);
            }
          }
        }
        return;
      }
      if (st.tap){
        var tap = st.tap;
        st.tap = null;
        if (e.touches.length !== 0) return;
        var ct2 = e.changedTouches && e.changedTouches[0];
        if (!ct2 || tap.moved) return;   /* 네이티브 스와이프 */
        var now = Date.now();
        if (tap.onImg && now - tap.t < 350){
          if (st.lastTap && now - st.lastTap.t < 330 &&
              Math.abs(ct2.clientX - st.lastTap.x) < 36 && Math.abs(ct2.clientY - st.lastTap.y) < 36){
            st.lastTap = null;
            st.suppressClickUntil = now + 400;
            st.touchDblGuard = now + 700;
            if (e.cancelable) e.preventDefault();
            toggleZoomAt(ct2.clientX, ct2.clientY, true);
            return;
          }
          st.lastTap = { t: now, x: ct2.clientX, y: ct2.clientY };
        }
      }
    }, { passive: false });
    track.addEventListener("touchcancel", function(){
      st.pinch = null;
      st.panTouch = null;
      st.tap = null;
      st.lastTap = null;
      updateZoomBadge();
    });

    /* --- iOS Safari 페이지 핀치줌(gesture) 이중 차단 --- */
    function preventGesture(e){
      if (!st.open) return;
      if (e.cancelable) e.preventDefault();
    }
    root.addEventListener("gesturestart", preventGesture, { passive: false });
    root.addEventListener("gesturechange", preventGesture, { passive: false });

    /* --- 데스크톱: 마우스 드래그 스와이프(1x) · 확대 중 드래그 패닝 · 더블클릭 · 휠 줌 --- */
    track.addEventListener("pointerdown", function(e){
      if (!st.open || e.pointerType !== "mouse" || e.button !== 0) return;
      if (e.target && e.target.closest && e.target.closest("button")) return;
      st.prog = null;
      if (st.snapTimer){ clearTimeout(st.snapTimer); st.snapTimer = 0; }
      track.classList.remove("is-dragging");
      if (isZoomed()){
        st.drag = { id: e.pointerId, mode: "pan", x: e.clientX, y: e.clientY, tx: st.zoom.tx, ty: st.zoom.ty, moved: false };
        return;
      }
      st.drag = { id: e.pointerId, mode: "swipe", x: e.clientX, startLeft: track.scrollLeft, startIdx: st.idx, moved: false };
    });
    track.addEventListener("pointermove", function(e){
      var d = st.drag;
      if (!d || e.pointerId !== d.id) return;
      if (d.mode === "pan"){
        var dxp = e.clientX - d.x, dyp = e.clientY - d.y;
        if (!d.moved){
          if (Math.abs(dxp) < 4 && Math.abs(dyp) < 4) return;
          d.moved = true;
          track.classList.add("is-panning");
          try { track.setPointerCapture(e.pointerId); } catch (err) {}
        }
        if (e.cancelable) e.preventDefault();
        st.zoom.tx = d.tx + dxp;
        st.zoom.ty = d.ty + dyp;
        clampZoom();
        applyZoom(false);
        return;
      }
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
      if (d.mode === "pan"){
        track.classList.remove("is-panning");
        if (d.moved) st.suppressClickUntil = Date.now() + 220;
        return;
      }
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

    track.addEventListener("dblclick", function(e){
      if (!st.open) return;
      /* 터치 두 번 탭 뒤 브라우저가 합성한 dblclick 은 무시(터치 핸들러가 이미 처리) */
      if (Date.now() < st.touchDblGuard || Date.now() - st.lastTouchAt < 800) return;
      if (e.target && e.target.closest && e.target.closest("button")) return;
      if (!(e.target && e.target.closest && e.target.closest("img"))) return;
      e.preventDefault();
      st.suppressClickUntil = Date.now() + 260;
      toggleZoomAt(e.clientX, e.clientY, true);
    });
    track.addEventListener("wheel", function(e){
      if (!st.open) return;
      e.preventDefault();
      var delta = e.deltaY || 0;
      if (!delta) return;
      /* 파이어폭스·일부 브라우저의 줄/페이지 단위 휠(deltaMode)을 픽셀로 환산 */
      if (e.deltaMode === 1) delta *= 32;
      else if (e.deltaMode === 2) delta *= 100;
      var cur = st.zoom.scale;
      var mag = clamp(delta, -240, 240);
      var rate = e.ctrlKey ? 0.012 : 0.0026;
      var ns = clamp(cur * Math.exp(-mag * rate), 1, MAX_ZOOM);
      if (ns <= ZOOM_EPS + 0.0001){
        if (isZoomed()) resetZoom(true);
        return;
      }
      zoomAt(ns, { x: e.clientX, y: e.clientY }, false);
    }, { passive: false });

    var api = {
      root: root,
      track: track,
      open: open,
      close: close,
      step: step,
      goTo: goTo,
      resetZoom: resetZoom,
      getZoom: function(){ return st.zoom.scale; }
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
