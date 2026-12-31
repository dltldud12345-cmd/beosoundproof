
/* ---------- 제작 5단계 — 단계 선택 · 화면에 보일 때만 자동 넘김 (2026-12-22) ---------- */
(function(){
  var proc = document.getElementById('proc');
  if (!proc) return;
  var steps = Array.prototype.slice.call(proc.querySelectorAll('.proc-step'));
  var imgs = Array.prototype.slice.call(proc.querySelectorAll('.proc-img'));
  var noEl = document.getElementById('procNo');
  var nameEl = document.getElementById('procName');
  var progEl = document.getElementById('procProg');
  if (!steps.length || steps.length !== imgs.length) return;
  var cur = 0, timer = null, userTouched = false;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function show(i){
    cur = ((i % steps.length) + steps.length) % steps.length;
    steps.forEach(function(el, j){
      var on = j === cur;
      el.classList.toggle('is-active', on);
      if (on) el.setAttribute('aria-current', 'step'); else el.removeAttribute('aria-current');
    });
    imgs.forEach(function(im, j){ im.classList.toggle('is-active', j === cur); });
    if (noEl) noEl.textContent = ('0' + (cur + 1)).slice(-2);
    if (nameEl) nameEl.textContent = steps[cur].getAttribute('data-label') || '';
    if (progEl) progEl.style.transform = 'scaleX(' + ((cur + 1) / steps.length) + ')';
  }
  function stop(){ if (timer) { clearInterval(timer); timer = null; } }
  function start(){
    if (reduce || userTouched || document.hidden || timer) return;
    timer = setInterval(function(){ show(cur + 1); }, 4200);
  }
  steps.forEach(function(el, j){
    el.addEventListener('click', function(){ userTouched = true; stop(); show(j); });
  });
  document.addEventListener('visibilitychange', function(){ if (document.hidden) stop(); else start(); });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function(entries){
      entries.forEach(function(e){ if (e.isIntersecting) start(); else stop(); });
    }, {threshold: 0.25}).observe(proc);
  } else { start(); }
})();
