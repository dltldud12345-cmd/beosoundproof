
/* =========================================================================
   빠른 견적 — 10cm 분할 정가 미리보기 + 하단 고정 바 (quote-beta.html 정본)
   -------------------------------------------------------------------------
   · 계산은 assets/ps-pricing.js 한 곳에서만 한다(3D·관리자와 같은 함수).
   · 트림별 최소 규격(1,500×1,800 / 2,000×2,000 / 2,200×2,400) 아래로는
     고를 수 없고, 고른 옵션 금액을 그 위에 더해 합계를 보여 준다.
   · 옵션 금액은 admin.html PS_OPTS · configurator-beta.js OPT_PRICE 와 같은 값.
   ========================================================================= */
(function () {
  "use strict";
  var PS = window.PSPricing;
  var card = document.getElementById("bp-card");
  if (!PS || !card) return;

  var GRADE_KEY = { ss: "value", ssp: "standard", double: "premium" };
  var MIN = {
    ss:     { w: PS.GRADES.value.min.w,    d: PS.GRADES.value.min.d },
    ssp:    { w: PS.GRADES.standard.min.w, d: PS.GRADES.standard.min.d },
    double: { w: PS.GRADES.premium.min.w,  d: PS.GRADES.premium.min.d }
  };
  var PRESET = {
    "1500x1800": { w: 1500, d: 1800 },
    "2000x2000": { w: 2000, d: 2000 },
    "2200x2400": { w: 2200, d: 2400 },
    "2400x3000": { w: 2400, d: 3000 },
    "3000x3000": { w: 3000, d: 3000 },
    "4000x4000": { w: 4000, d: 4000 }
  };
  /* 운송 5구간 — 김포(구래동) 출발 편도 거리 기준.
     표는 assets/ps-regions.js 한 곳에서 온다(관리자·베타·3D 와 같은 값).
     금액 조정은 그 파일의 각 구간 add 하나만 바꾸면 카드·하단 바·요약이 함께 따라간다. */
  var BEO_REGIONS = window.BEO_REGIONS;
  if (!BEO_REGIONS) throw new Error("assets/ps-regions.js 를 먼저 불러와야 합니다");
  var SHIP = BEO_REGIONS.SHIP.map(function (s) {
    return { v: s.l, sub: s.d + " · " + s.t, add: s.add };
  });
  function shipOf(v) {
    for (var i = 0; i < SHIP.length; i++) { if (SHIP[i].v === v) return SHIP[i]; }
    return null;
  }
  /* 옵션 판매가(부가세 포함) — admin.html PS_OPTS·configurator-beta.js OPT_PRICE 와 동일 */
  var WIN_PRICE = {
    "벽면 시창 (600×800)": { label: "시창 600×800", price: 240000 },
    "벽면 시창 (800×800)": { label: "시창 800×800", price: 280000 },
    "벽면 시창 (1,200×800)": { label: "시창 1,200×800", price: 350000 },
    "이중창 (1,200×800)": { label: "이중창 1,200×800", price: 450000 },
    "캐스먼트창 (600×600)": { label: "여닫이창 600×600 (캐스먼트)", price: 380000 }
  };

  var totalEl = document.getElementById("bp-total");
  var subEl = document.getElementById("bp-sub");
  var minEl = document.getElementById("bp-min");
  var linesEl = document.getElementById("bp-lines");
  var splitEl = document.getElementById("bp-split");
  var bigNoteEl = document.getElementById("bp-bignote");
  /* 맨 밑(견적 신청하기 바로 위) 최종 정가 — 위 카드와 같은 문자열을 그대로 받아 1원도 다르지 않게 */
  var footTotalEl = document.getElementById("bp2-total");
  var footSubEl = document.getElementById("bp2-sub");
  var footMinEl = document.getElementById("bp2-min");
  var footLinesEl = document.getElementById("bp2-lines");
  var footSplitEl = document.getElementById("bp2-split");   /* 맨 밑 박스에도 같은 분할 배지 */
  var cw = document.getElementById("cw");
  var cd = document.getElementById("cd");
  /* #3892: 해석할 수 없는 규격 입력은 최소 규격으로 덮어쓰지 않고 직전 유효값을 유지한다 */
  var lastGoodDim = { cw: "", cd: "" };
  /* #4234: 등급 변경으로 규격이 최소값까지 자동 상향될 때 상향 전 규격을 기억했다가,
     규격을 직접 바꾸지 않았다면 원래(또는 더 작은 최소값의) 등급으로 돌아올 때 그 규격으로 복원한다. */
  var preClamp = null;          /* { size: "2000x2400" | "custom", w: 2000, d: 2400 } */
  var pendingGradePick = "";    /* 사용자가 직접 누른 등급 변경 처리 중에만 preClamp 기록 */

  /* 2026-12-22 #3655: '직접 입력'으로 바꿀 때 직전에 고른 규격을 입력칸 초기값으로 채운다.
     등급 최소 규격 때문에 값을 바꿔야 할 때만 custom-note 한 줄로 알린다. */
  var prevSizeKey = (function () {
    var el = document.querySelector('input[name="size"]:checked');
    return el ? el.value : "";
  })();
  var liveNoteTimer = 0;
  function hideCustomNote() {
    clearTimeout(liveNoteTimer); liveNoteTimer = 0;
    var el = document.getElementById("custom-note");
    if (el) { el.hidden = true; el.textContent = ""; }
  }
  /* 2026-12-22 #3662: 최소 규격 판정은 축별 기준 — 가로(W) 최소 m.w · 세로(D) 최소 m.d.
     어느 축이 짧아서 어떻게 조정됐는지 그대로 알려 준다(예: 1,800×1,500 → 세로가 1,500mm로
     짧아 1,800×1,800). origW·origD 는 사용자가 넣은 값, w·d 는 조정 후 값. */
  function showCustomNote(g, origW, origD, w, d) {
    var el = document.getElementById("custom-note");
    if (!el) return;
    var m = MIN[g];
    var name = PS.GRADES[GRADE_KEY[g]].name;
    var num = function (v) { return Number(v).toLocaleString("ko-KR"); };
    var bw = origW && origW < m.w, bd = origD && origD < m.d;
    var why;
    if (bw && bd) {
      why = "가로 " + num(origW) + "mm·세로 " + num(origD) + "mm가 " + name +
        " 최소 규격(가로 " + num(m.w) + " · 세로 " + num(m.d) + "mm)보다 짧아 ";
    } else if (bw) {
      why = "가로 " + num(origW) + "mm가 " + name + " 최소 가로 " + num(m.w) + "mm보다 짧아 ";
    } else if (bd) {
      why = "세로 " + num(origD) + "mm가 " + name + " 최소 세로 " + num(m.d) + "mm보다 짧아 ";
    } else {
      why = name + " 최소 규격 " + num(m.w) + " × " + num(m.d) + "mm에 맞춰 ";
    }
    el.textContent = why + num(w) + " × " + num(d) + "mm로 조정했습니다.";
    el.hidden = false;
  }
  /* 타이핑이 멈추면 최소 미만 입력도 바로 한 줄로 알려 준다 — blur 전에도 왜 커지는지 보이게 (#3662) */
  function paintLiveMinNote() {
    liveNoteTimer = 0;
    if (checked("size") !== "custom") return;
    var g = gradeKey();
    if (!g) return;
    var m = MIN[g];
    var wv = Number(String(cw && cw.value || "").replace(/[^0-9]/g, "")) || 0;
    var dv = Number(String(cd && cd.value || "").replace(/[^0-9]/g, "")) || 0;
    if ((wv && wv < m.w) || (dv && dv < m.d)) {
      var dim = dims();
      showCustomNote(g, wv || m.w, dv || m.d, dim.w, dim.d);
    } else {
      hideCustomNote();
    }
  }
  function fitCustomToMin(w, d, m) {
    var M = PS.MAX_DIM || 4000;
    var nw = w ? Math.min(M, Math.max(m.w, w)) : 0;
    var nd = d ? Math.min(M, Math.max(m.d, d)) : 0;
    return { w: nw, d: nd, changed: (!!w && nw !== w) || (!!d && nd !== d) };
  }

  function checked(name) {
    var el = document.querySelector('input[name="' + name + '"]:checked');
    return el ? el.value : "";
  }
  function checkedList(name) {
    return Array.prototype.map.call(
      document.querySelectorAll('input[name="' + name + '"]:checked'),
      function (el) { return el.value; }
    );
  }
  function won(n) {
    return Math.round(n).toLocaleString("ko-KR") + "원";
  }
  function man(n) {
    var v = n / 10000;
    return (Math.round(v * 10) / 10).toLocaleString("ko-KR") + "만";
  }
  /* 5cm(50mm) 단위로 맞추고 최소 규격 아래·최대 4,000mm 위로는 벗어나지 않는다 (2026-12-15) */
  function snap(v, min) {
    var n = Math.round(Number(v) / PS.STEP_FINE) * PS.STEP_FINE;
    if (!n || isNaN(n)) return min;
    return Math.min(PS.MAX_DIM || 4000, Math.max(min, n));
  }

  function gradeKey() {
    var g = checked("grade");
    return GRADE_KEY[g] ? g : "";
  }
  function dims() {
    var g = gradeKey();
    var m = g ? MIN[g] : MIN.ss;
    var sizeKey = checked("size");
    if (sizeKey === "custom") {
      return {
        w: Math.min(PS.MAX_DIM || 4000, Math.max(m.w, Number(String(cw && cw.value || "").replace(/[^0-9]/g, "")) || m.w)),
        d: Math.min(PS.MAX_DIM || 4000, Math.max(m.d, Number(String(cd && cd.value || "").replace(/[^0-9]/g, "")) || m.d))
      };
    }
    var p = PRESET[sizeKey];
    if (!p) return { w: m.w, d: m.d };
    return { w: Math.max(m.w, p.w), d: Math.max(m.d, p.d) };
  }

  /* #4516 — 3D에서 넘어온 숨김 값(스타일 트림·마감 마루·저층 높이) 읽기 */
  function hiddenVal(id){ var e = document.getElementById(id); return e ? String(e.value || "").trim() : ""; }
  /* 03 시그니처 트림 추가금 — configurator-beta.js·admin.html 과 같은 정본 산식
     (내경 둘레 2×(inW+inD) ≤ 7,500mm +120,000원 · 초과분 2m당 +30,000원 · 벽두께 ss 220/220 · ssp 220/330 · db 440/440) */
  var SIG_WALL = { ss: { w: 220, d: 220 }, ssp: { w: 220, d: 330 }, "double": { w: 440, d: 440 } };
  function sigTrimAmount(w, d){
    var g = gradeKey(), t = SIG_WALL[g] || SIG_WALL.ss;
    var iw = Math.max(700, Math.round(w - t.w)), id = Math.max(700, Math.round(d - t.d));
    var perim = 2 * (iw + id);
    return perim <= 7500 ? 120000 : 120000 + Math.ceil((perim - 7500) / 2000) * 30000;
  }
  /* 옵션 합계 — 화면에 고른 것만 */
  function options(w, d) {
    var g = gradeKey();
    var out = [];
    checkedList("win").forEach(function (v) {
      var o = WIN_PRICE[v];
      if (o) out.push({ label: o.label, amount: o.price });
    });
    var opt = checkedList("opt");
    if (opt.indexOf("천장 프로젝트창 1,200×600 (시스템에어컨 연동)") >= 0) {
      out.push({ label: "천장 프로젝트창 1,200×600", amount: 350000 });
    }
    if (opt.indexOf("천장 프로젝트창 600×600 (시스템에어컨 연동)") >= 0) {
      out.push({ label: "천장 프로젝트창 600×600", amount: 230000 });
    }
    if (checked("light") === "레일등 ㄷ자 (문 쪽 제외 3면)") {
      out.push({ label: "레일등 ㄷ자 (문 쪽 제외 3면)", amount: 100000 });
    }
    /* 라인타공 추가 1면 — 기본 1면 외 한 면 더 (admin PS_OPTS · 3D OPT_PRICE 와 같은 값) */
    if (checkedList("slat2").length) {
      out.push({ label: "라인타공 추가 1면", amount: 120000 });
    }
    if (checkedList("fire").length) out.push({ label: "방염 아트보드", amount: 220000 });
    if (g === "double" && checkedList("vib").length) {
      var large = w > 2400 || d > 2400;
      out.push({ label: "바닥 방진·고출력" + (large ? " (2,400 초과)" : ""), amount: large ? 600000 : 450000 });
    }
    /* #4516 02 스타일 03 시그니처 — 3D에서 tone=slat 으로 넘어온 경우 정본 산식으로 추가 */
    if (hiddenVal("q-tone") === "slat") out.push({ label: "시그니처 트림", amount: sigTrimAmount(w, d) });
    return out;
  }
  /* 금액 내역·요약·익스프레스 상단 카드가 모두 이 목록 하나를 쓴다 — 금액에 포함된 유료 옵션이 요약에서 빠지지 않게 (#4063-2) */
  window.BEOQ_PAID_OPTS = function(){ var dm = dims(); return options(dm.w, dm.d); };
  window.BEOQ_PAINT_SUMMARY = paintSummary;   /* #4228: 간편 접수 용도 선택 뒤 '지금 고른 사양' 다시 그리기 */

  /* 에어컨 상담·라인 벽체 매설 — 기본 정가에 더하지 않고 '현장 조건별 별도 협의' 행으로 따로 표시 */
  function consultOpts() {
    var list = [];
    if (checked("ac")) list.push("에어컨 상담");
    if (checkedList("opt").indexOf("에어컨 라인 벽체 매설") >= 0) list.push("에어컨 라인 벽체 매설");
    return list;
  }

  function render() {
    /* #3671: 조명 규칙(COB/레일등)은 입력 방식과 무관하게 지금 최종 규격 값으로 매번 다시 판정 */
    if (typeof window.BEOQ_SYNC_LIGHT === "function") window.BEOQ_SYNC_LIGHT();
    paintCostPicks();
    var g = gradeKey();
    var sizeKey = checked("size");
    var anyCustom = sizeKey === "custom";

    /* --- 최소 규격 안내 --- */
    var minText = "";
    if (g) {
      /* 2026-12-22: 상단 라벨 옆 금액은 선택 규격과 무관하게 '그 등급의 최소 규격 기준가'로 고정.
         바로 아래 합계(선택 규격 금액)와 '최소 규격 대비 +○○만 원'이 함께 읽혀도 모순이 없다. */
      var minPrice = PS.price(GRADE_KEY[g], MIN[g].w, MIN[g].d);
      minText = PS.GRADES[GRADE_KEY[g]].name + " 최소 규격 " +
        MIN[g].w.toLocaleString("ko-KR") + " × " + MIN[g].d.toLocaleString("ko-KR") +
        " · " + won(minPrice) + "부터";
      var sh = document.getElementById("bp-sizehint");
      if (sh) sh.innerHTML = "<b>" + PS.GRADES[GRADE_KEY[g]].name + "</b> 최소 규격은 <b>가로 " +
        MIN[g].w.toLocaleString("ko-KR") + " × 세로 " + MIN[g].d.toLocaleString("ko-KR") +
        "</b>입니다. 가로가 " + MIN[g].w.toLocaleString("ko-KR") + "mm보다 짧거나 세로가 " +
        MIN[g].d.toLocaleString("ko-KR") + "mm보다 짧으면 그 축을 최소 규격에 맞춰 조정하고, 가로·세로 <b>10cm</b>마다 금액이 정확히 달라집니다.";
    }
    minEl.textContent = minText;
    if (footMinEl) footMinEl.textContent = minText;

    if (!g || !sizeKey) {
      totalEl.textContent = "—";
      subEl.textContent = "등급과 규격을 고르면 바로 계산됩니다 — 직접 입력은 5cm(50mm) 단위까지.";
      linesEl.innerHTML = "";
      if (splitEl) { splitEl.hidden = true; splitEl.textContent = ""; }
      if (footSplitEl) { footSplitEl.hidden = true; footSplitEl.textContent = ""; }
      if (footTotalEl) footTotalEl.textContent = "—";
      if (footSubEl) footSubEl.textContent = "등급과 규격을 고르면 합계가 여기에도 같은 값으로 표시됩니다.";
      if (footLinesEl) footLinesEl.innerHTML = "";
      setBar(null, null, shipOf(checked("region")));
      paintRegionChips();
      paintSummary();
      paintQbarCta();
      return;
    }

    var dim = dims();
    var parts = PS.parts(GRADE_KEY[g], dim.w, dim.d);
    var opts = options(dim.w, dim.d);
    var optSum = opts.reduce(function (s, o) { return s + o.amount; }, 0);
    /* 운송비는 정가 위에 맨 마지막에 — 구간 표에 정해진 금액만 (부스 크기와 무관) */
    var ship = shipOf(checked("region"));
    var shipAdd = ship ? ship.add : 0;
    var total = parts.total + optSum + shipAdd;

    totalEl.textContent = won(total);
    /* 1,500만 원 이상 — 분리 계약 안내 한 줄 (막지 않고 안내만, 2026-12-15) */
    if (bigNoteEl) bigNoteEl.hidden = !(total >= 15000000);
    var subHTML = "부스 기본 정가 <b>" + won(parts.total) + "</b> · " +
      "규격 " + dim.w.toLocaleString("ko-KR") + " × " + dim.d.toLocaleString("ko-KR") +
      " (최소 " + MIN[g].w.toLocaleString("ko-KR") + " × " + MIN[g].d.toLocaleString("ko-KR") + ")";
    subEl.innerHTML = subHTML;
    if (footTotalEl) footTotalEl.textContent = won(total);
    if (footSubEl) footSubEl.innerHTML = subHTML;

    var rows = [];
    rows.push('<li><span>부스 기본 정가 · ' + PS.GRADES[GRADE_KEY[g]].name + " " +
      dim.w.toLocaleString("ko-KR") + "×" + dim.d.toLocaleString("ko-KR") + "</span><b>" + won(parts.total) + "</b></li>");
    /* 2026-12-22 #3671: 대비액은 '최소 규격 기준가 → 지금 부스 기본 정가'의 실제 차이.
       짧은 변 2,400mm 초과 구간의 천장 이음(분할 할증)이 grow 에는 빠져 있어,
       최소가 + 대비액이 기본 정가와 1원도 어긋나지 않도록 그 몫까지 포함한다(A안: 별도 +금액 줄 없음). */
    var fromMin = parts.total - parts.base;
    if (fromMin > 0) {
      rows.push('<li class="bp-sub-line"><span>최소 규격 대비 +' + man(fromMin) +
        " (가로 +" + (parts.w - parts.minW) + "mm · 세로 +" + (parts.d - parts.minD) + "mm" +
        (parts.splitSteps ? " · 천장 이음 포함" : "") + ")</span><b>포함</b></li>");
    }
    /* 천장 분할(원장 이음) — A안: 금액 내역에는 ‘할증·+%·+금액’ 줄을 넣지 않는다.
       2,500mm 이상일 때 카드 아래 한 줄(표준 판재 안내)만 남긴다. */
    opts.forEach(function (o) {
      rows.push("<li><span>" + o.label + "</span><b>+" + won(o.amount) + "</b></li>");
    });
    /* 운송비 — 지역을 골랐을 때만 한 줄. 수도권은 '포함', 나머지는 구간 금액 */
    if (ship) {
      rows.push('<li class="bp-ship-line"><span>운송비 · ' + ship.v + " (" + ship.sub + ")</span><b>" +
        (ship.add ? "+" + won(ship.add) : "포함") + "</b></li>");
    }
    rows.push('<li class="bp-sum"><span>합계 (부가세 포함)</span><b>' + won(total) + "</b></li>");
    /* 별도 협의 항목은 합계 아래에 따로 — 합계에 포함된 것처럼 보이지 않게, 체크를 풀면 함께 사라진다 */
    var consult = consultOpts();
    if (consult.length) {
      rows.push('<li class="bp-consult-line"><span>' + consult.join(" · ") + ' · 현장 조건별 별도 협의</span><b>별도 협의</b></li>');
    }
    linesEl.innerHTML = rows.join("");
    if (footLinesEl) footLinesEl.innerHTML = linesEl.innerHTML;

    /* 10cm 키울 때 얼마씩 오르는지 — 분할 계산이 화면에서 보이게 */
    var stepTx = "지금 규격에서 10cm 키우면 — " + PS.splitText(GRADE_KEY[g], dim.w, dim.d);
    var extra = document.getElementById("bp-step");
    if (!extra) {
      extra = document.createElement("p");
      extra.id = "bp-step";
      extra.className = "bp-step";
      linesEl.parentNode.insertBefore(extra, card.querySelector(".bp-note"));
    }
    extra.textContent = stepTx;
    if (parts.wClamped || parts.dClamped) {
      extra.textContent = "최소 규격으로 맞춰 계산했습니다. " + stepTx;
    }

    /* 천장 분할 안내 배지 — 금액 바로 옆에서 이유를 보여 준다 */
    if (splitEl) {
      var notice = PS.splitNotice(parts);
      var hint = PS.splitHint(parts);
      splitEl.textContent = notice || hint;
      splitEl.hidden = !notice && !hint;
      splitEl.classList.toggle("is-split", !!notice);
    }
    if (footSplitEl) {
      footSplitEl.textContent = splitEl ? splitEl.textContent : "";
      footSplitEl.hidden = splitEl ? splitEl.hidden : true;
      footSplitEl.classList.toggle("is-split", splitEl ? splitEl.classList.contains("is-split") : false);
    }

    setBar(total, parts, ship);
    paintRegionChips();
    paintCostPicks();
    paintSummary();
    paintQbarCta();
  }

  /* #4228: 규격 안내는 지금 고른 등급의 실제 최소 규격(MIN) 기준으로 바꿔 보여 준다.
     등급을 고르기 전에만 가장 작은 규격(1,500 × 1,800)이 기준이라는 문구로 둔다. */
  var SIZE_MIN_EXAMPLE = {
    ss: { inp: [1800, 1500], out: [1800, 1800] },
    ssp: { inp: [2200, 1800], out: [2200, 2000] },
    double: { inp: [2400, 2200], out: [2400, 2400] }
  };
  function paintSizeMinHint() {
    var el = document.getElementById("size-min-hint");
    if (!el) return;
    var num = function (v) { return Number(v).toLocaleString("ko-KR"); };
    var g = gradeKey();
    if (!g || !MIN[g]) {
      el.innerHTML = "등급을 고르면 그 등급의 가로·세로 최소 규격이 각각 적용됩니다. 등급을 고르기 전에는 가장 작은 규격인 <b>가로 1,500 × 세로 1,800</b>이 기준입니다. 이보다 짧은 축은 직접 입력할 때 최소 규격에 맞춰 조정합니다 — 예: 1,800 × 1,500을 넣으면 세로가 짧아 <b>1,800 × 1,800</b>이 됩니다. 방이 이보다 좁으면 부스를 세우기 어렵습니다. 높이는 바닥·천장 마감을 포함해 현장에 맞춰 정합니다.";
      return;
    }
    var m = MIN[g], ex = SIZE_MIN_EXAMPLE[g];
    el.innerHTML = "지금 고른 등급(<b>" + PS.GRADES[GRADE_KEY[g]].name + "</b>)의 최소 규격은 <b>가로 " +
      num(m.w) + " × 세로 " + num(m.d) + "</b>입니다. 이보다 작은 규격은 고르실 수 없습니다. 직접 입력하면 짧은 축만 최소 규격에 맞춰 조정합니다 — 예: " +
      num(ex.inp[0]) + " × " + num(ex.inp[1]) + "을 넣으면 세로가 짧아 <b>" + num(ex.out[0]) + " × " + num(ex.out[1]) +
      "</b>이 됩니다. 등급을 바꾸면 그 등급의 최소 규격이 각각 적용되고, 방이 이보다 좁으면 부스를 세우기 어렵습니다. 높이는 바닥·천장 마감을 포함해 현장에 맞춰 정합니다.";
  }

  /* --- 등급을 바꾸면 그 트림의 최소 규격으로 잠근다 --- */
  function lockSizes() {
    paintSizeMinHint();
    var g = gradeKey();
    var m = g ? MIN[g] : { w: 1500, d: 1800 };
    var sizeInputs = document.querySelectorAll('input[name="size"]');
    var currentInvalid = false;
    Array.prototype.forEach.call(sizeInputs, function (inp) {
      var label = inp.closest("label");
      if (!label) return;
      var p = PRESET[inp.value];
      var locked = !!p && (p.w < m.w || p.d < m.d);
      inp.disabled = locked;
      label.classList.toggle("is-locked", locked);
      if (locked && inp.checked) currentInvalid = true;
    });
    /* 등급만 고르고 규격을 아직 안 골랐으면 그 트림의 최소 규격을 바로 잡아 준다
       (정가 카드가 '—'로 비어 있지 않게) */
    if (!currentInvalid && g && !document.querySelector('input[name="size"]:checked')) currentInvalid = true;
    if (currentInvalid) {
      /* #4234: 사용자가 등급을 바꿔 규격이 최소값으로 자동 상향되면(프리셋) 상향 전 규격을 기억 */
      if (pendingGradePick && !preClamp) {
        var curSel = document.querySelector('input[name="size"]:checked');
        if (curSel && curSel.value !== "custom" && PRESET[curSel.value]) {
          preClamp = { size: curSel.value, w: PRESET[curSel.value].w, d: PRESET[curSel.value].d };
        }
      }
      /* 지금 고른 규격이 이 트림의 최소보다 작다 → 그 트림의 최소 규격으로 */
      var target = null;
      Array.prototype.forEach.call(sizeInputs, function (inp) {
        var p = PRESET[inp.value];
        if (p && p.w === m.w && p.d === m.d) target = inp;
      });
      if (target) {
        target.checked = true;
        target.dispatchEvent(new Event("change", { bubbles: true }));
      } else {
        var custom = document.querySelector('input[name="size"][value="custom"]');
        if (custom) {
          custom.checked = true;
          custom.dispatchEvent(new Event("change", { bubbles: true }));
          if (cw) cw.value = String(m.w);
          if (cd) cd.value = String(m.d);
        }
      }
    }
    /* #3655: 직접 입력 상태에서 등급을 바꿔 새 최소 규격보다 작아지면 최소 규격으로 조정 */
    if (g && checked("size") === "custom" && cw && cd) {
      var wRaw = String(cw.value || "").replace(/[^0-9]/g, "");
      var dRaw = String(cd.value || "").replace(/[^0-9]/g, "");
      if (!wRaw && !dRaw) {
        /* 규격 없이 직접 입력만 골라 둔 상태에서 등급을 고르면 최소 규격을 채워 계산과 입력을 맞춘다 */
        if (cw.value === "" && cd.value === "") {
          cw.value = String(m.w);
          cd.value = String(m.d);
        }
        hideCustomNote();
      } else if (wRaw && dRaw) {
        var fit = fitCustomToMin(Number(wRaw), Number(dRaw), m);
        if (fit.changed) {
          /* #4234: 사용자가 등급을 바꿔 직접 입력 규격이 최소값으로 상향되면 상향 전 값을 기억 */
          if (pendingGradePick && !preClamp) preClamp = { size: "custom", w: Number(wRaw), d: Number(dRaw) };
          cw.value = String(fit.w);
          cd.value = String(fit.d);
          showCustomNote(g, Number(wRaw), Number(dRaw), fit.w, fit.d);
        } else {
          hideCustomNote();
        }
      }
    }
    /* 맞춤 입력도 최소·최대 안에서 5cm(50mm) 단위로 맞춘다 */
    if (cw && cd) {
      var snapInput = function () {
        var rawW = String(cw.value || "").trim();
        var rawD = String(cd.value || "").trim();
        var wv = rawW.replace(/[^0-9]/g, "");
        var dv = rawD.replace(/[^0-9]/g, "");
        /* #3892: 쉼표·mm·공백은 숫자만 남겨 해석한다(예: 2,500 / 2,500mm / 2500 → 2500).
           숫자가 하나도 없는 값은 최소 규격으로 덮어쓰지 않고 직전 유효값으로 되돌린다. */
        if (rawW && !wv) { if (lastGoodDim.cw) cw.value = lastGoodDim.cw; wv = String(cw.value || "").replace(/[^0-9]/g, ""); }
        else if (wv) lastGoodDim.cw = rawW;
        if (rawD && !dv) { if (lastGoodDim.cd) cd.value = lastGoodDim.cd; dv = String(cd.value || "").replace(/[^0-9]/g, ""); }
        else if (dv) lastGoodDim.cd = rawD;
        var ow = Number(wv) || 0, od = Number(dv) || 0;
        var low = (!!wv && ow < m.w) || (!!dv && od < m.d);
        var before = cw.value + "|" + cd.value;
        if (wv) { cw.value = String(snap(wv, m.w)); lastGoodDim.cw = cw.value; }
        if (dv) { cd.value = String(snap(dv, m.d)); lastGoodDim.cd = cd.value; }
        var changed = (cw.value + "|" + cd.value) !== before;
        if (low && g) showCustomNote(g, ow, od, Number(cw.value) || m.w, Number(cd.value) || m.d);
        else if (changed) hideCustomNote();
        if (changed) render();
      };
      cw.setAttribute("placeholder", String(m.w));
      cd.setAttribute("placeholder", String(m.d));
      /* 입력 전에 가로·세로 각각의 최소 규격을 보여 준다(등급을 바꾸면 함께 바뀜) — #3662 */
      var wlb = document.getElementById("cw-lb"), dlb = document.getElementById("cd-lb");
      if (wlb) wlb.textContent = "가로 (mm) · 최소 " + m.w.toLocaleString("ko-KR");
      if (dlb) dlb.textContent = "세로 (mm) · 최소 " + m.d.toLocaleString("ko-KR");
      cw.setAttribute("aria-label", "맞춤 규격 가로(mm) · 최소 " + m.w.toLocaleString("ko-KR"));
      cd.setAttribute("aria-label", "맞춤 규격 세로(mm) · 최소 " + m.d.toLocaleString("ko-KR"));
      cw.onblur = snapInput;
      cd.onblur = snapInput;
      cw.onchange = snapInput;
      cd.onchange = snapInput;
    }
    render();
  }

  /* ---------- 등급별 실속 추천 — 짧은 변 2,400mm(원장 1장) 안에서 등급+규격 원터치 ----------
     2026-12-11 대표 지시. 금액은 ps-pricing.js 그대로(부스 기본 정가)로 계산해 칩에 적는다. */
  /* 2026-12-15: 칩 라벨은 등급·규격·금액 세 줄만 둔다(뮤즈 #2203 ② — 긴 설명은 칩 밖 한 줄로).
     '표준 / 표준 플러스 / 표준 최대'는 등급명(슈퍼싱글 플러스)과 겹쳐 읽혀 감점된 자리라,
     왜 실속인지(짧은 변 2,400mm 이하 · 천장 이음 없음)는 위 머리줄 한 줄이 맡는다. */
  var COST_PICKS = [
    { id: "ss",     w: 2000, d: 2000 },
    { id: "ssp",    w: 2000, d: 2400 },
    { id: "double", w: 2400, d: 3000 }
  ];
  var COST_NAME = { ss: "슈퍼싱글", ssp: "슈퍼싱글 플러스", double: "더블" };
  function costPickOf(id){
    for (var i = 0; i < COST_PICKS.length; i++) if (COST_PICKS[i].id === id) return COST_PICKS[i];
    return null;
  }
  function paintCostPicks(){
    var buttons = document.querySelectorAll("[data-cost-pick]");
    for (var i = 0; i < buttons.length; i++){
      var b = buttons[i];
      var pick = costPickOf(b.getAttribute("data-cost-pick"));
      if (!pick) continue;
      var money = PS.price(GRADE_KEY[pick.id], pick.w, pick.d);
      var noteEl = b.querySelector("i");
      var priceTx = PS.man(money) + " 원";   /* 5,083,000 → 508.3만 원 — 반올림으로 1만 원 어긋나지 않게 */
      if (noteEl) noteEl.textContent = priceTx;
      b.setAttribute("aria-label", COST_NAME[pick.id] + " " + pick.w.toLocaleString("ko-KR") + " × "
        + pick.d.toLocaleString("ko-KR") + " 실속 추천 · " + priceTx);
      var cur = dims();
      var on = checked("grade") === pick.id && !!cur && cur.w === pick.w && cur.d === pick.d;
      b.setAttribute("aria-pressed", on ? "true" : "false");
    }
  }
  /* #4228: 실속 추천·용도 선택으로 붙었던 '…으로 맞췄습니다' 안내는 등급·규격을 직접 바꾸면 내린다 */
  function hideCostNote(){
    var note = document.getElementById("cp-note");
    if (note) { note.hidden = true; note.textContent = ""; }
  }
  function applyCostPick(pick){
    if (!pick) return;
    preClamp = null;   /* #4234: 추천 사양을 적용했으면 복원 기억 해제 */
    var grade = document.querySelector('input[name="grade"][value="' + pick.id + '"]');
    if (!grade) return;
    grade.checked = true;
    grade.dispatchEvent(new Event("change", { bubbles: true }));
    var custom = document.querySelector('input[name="size"][value="custom"]');
    if (custom){ custom.checked = true; custom.dispatchEvent(new Event("change", { bubbles: true })); }
    if (cw) cw.value = String(pick.w);
    if (cd) cd.value = String(pick.d);
    hideCustomNote();
    render();
    paintCostPicks();
    if (typeof window.BEOQ_SYNC_QUERY === "function") window.BEOQ_SYNC_QUERY();
    var note = document.getElementById("cp-note");
    if (note){
      note.textContent = COST_NAME[pick.id] + " " + pick.w.toLocaleString("ko-KR") + " × " + pick.d.toLocaleString("ko-KR") + "으로 맞췄습니다 · 짧은 변 2,400mm 이하(천장 이음 없음)";
      note.hidden = false;
    }
  }
  (function(){
    var wrap = document.getElementById("cost-picks");
    if (!wrap) return;
    wrap.addEventListener("click", function(e){
      var b = e.target && e.target.closest ? e.target.closest("[data-cost-pick]") : null;
      if (!b) return;
      applyCostPick(costPickOf(b.getAttribute("data-cost-pick")));
    });
  })();

  /* #3655: 프리셋 → 직접 입력 전환 시 입력칸을 지금 고른 규격으로 채운다 */
  Array.prototype.forEach.call(document.querySelectorAll('input[name="size"]'), function (r) {
    r.addEventListener("change", function () {
      if (!r.checked) return;
      if (r.value === "custom") {
        var prev = prevSizeKey;
        if (prev && prev !== "custom" && PRESET[prev]) {
          var p = PRESET[prev];
          var g = gradeKey();
          var m = g ? MIN[g] : MIN.ss;
          var fit = fitCustomToMin(p.w, p.d, m);
          if (cw) cw.value = String(fit.w);
          if (cd) cd.value = String(fit.d);
          if (g && fit.changed) showCustomNote(g, p.w, p.d, fit.w, fit.d);
          else hideCustomNote();
        } else if (prev !== "custom") {
          hideCustomNote();
        }
      } else {
        hideCustomNote();
      }
      prevSizeKey = r.value;
    });
  });

  /* #4234: 등급 왕복 시 자동 상향 전 규격 복원 — 사용자가 규격을 직접 바꾸지 않았을 때만 */
  function restorePreClamp(g) {
    if (!preClamp || !g || !MIN[g]) return;
    var m = MIN[g];
    if (preClamp.w < m.w || preClamp.d < m.d) return;   /* 이 등급 최소보다 아직 작으면 계속 상향 유지 */
    if (preClamp.size === "custom") {
      var custom = document.querySelector('input[name="size"][value="custom"]');
      if (!custom) return;
      custom.checked = true;
      custom.dispatchEvent(new Event("change", { bubbles: true }));
      if (cw) cw.value = String(preClamp.w);
      if (cd) cd.value = String(preClamp.d);
      hideCustomNote();
    } else {
      var preset = document.querySelector('input[name="size"][value="' + preClamp.size + '"]');
      if (!preset) return;
      preset.checked = true;
      preset.dispatchEvent(new Event("change", { bubbles: true }));
    }
    preClamp = null;
  }
  window.BEOQ_CLEAR_PRECLAMP = function () { preClamp = null; };

  /* 어떤 클릭·입력에도 다시 계산 (기존 quote.html 핸들러 뒤에 붙는다) */
  var form = document.getElementById("q-form");
  if (form) {
    form.addEventListener("change", function (e) {
      if (e.target && e.target.name === "grade") {
        if (e.isTrusted) {
          hideCostNote();   /* #4228: 등급을 직접 바꾸면 옛 추천 배너는 내린다 */
          pendingGradePick = e.target.value;
          restorePreClamp(e.target.value);   /* #4234: 상향 전 규격으로 복원 가능하면 먼저 되돌린다 */
        }
        try { lockSizes(); } finally { pendingGradePick = ""; }
        return;
      }
      if (e.isTrusted && e.target && e.target.name === "size") { hideCostNote(); preClamp = null; }   /* #4228·#4234: 규격을 직접 바꾸면 옛 추천 배너 내림·복원 기억 해제 */
      /* 천장 프로젝트창은 규격(1,200×600 · 600×600) 중 하나만 — 다른 쪽은 자동 해제 */
      if (e.target && e.target.name === "opt" && e.target.checked && e.target.value.indexOf("프로젝트창") >= 0) {
        Array.prototype.forEach.call(document.querySelectorAll('input[name="opt"]'), function (el) {
          if (el !== e.target && el.value.indexOf("프로젝트창") >= 0) el.checked = false;
        });
      }
      /* 벽 창도 천장 프로젝트창과 같이 한 면에 하나만 — 다른 벽 창을 체크하면 앞서 고른 창은 자동 해제 (#4063-2) */
      if (e.target && e.target.name === "win" && e.target.checked) {
        Array.prototype.forEach.call(document.querySelectorAll('input[name="win"]'), function (el) {
          if (el !== e.target) el.checked = false;
        });
      }
      render();
    });
    form.addEventListener("input", function (e) {
      if (e.target === cw || e.target === cd) {
        if (e.isTrusted) { hideCostNote(); preClamp = null; }   /* #4228·#4234: 직접 입력으로 규격을 바꾸면 복원 기억 해제 */
        hideCustomNote();
        clearTimeout(liveNoteTimer);
        liveNoteTimer = setTimeout(paintLiveMinNote, 350);
        render();
        return;
      }
      var id = e.target && e.target.id;
      if (id === "name" || id === "phone" || id === "area") { paintSummary(); paintQbarCta(); }
    });
    /* '새로 접수하기'(form.reset) 뒤에도 정가·선택 요약·하단 단계가 초기 상태로 돌아오게 */
    form.addEventListener("reset", function () { prevSizeKey = ""; preClamp = null; hideCustomNote(); setTimeout(function () { render(); }, 0); });
  }
  /* 접수 직전 최소 규격 한 번 더 확인 — 트림 최소보다 작으면 막는다 */
  if (form) {
    form.addEventListener("submit", function (e) {
      var g = gradeKey();
      if (!g) return;
      var dim = dims();
      var m = MIN[g];
      if (checked("size") === "custom") {
        var wv = Number(String(cw && cw.value || "").replace(/[^0-9]/g, ""));
        var dv = Number(String(cd && cd.value || "").replace(/[^0-9]/g, ""));
        if (wv && dv && (wv < m.w || dv < m.d)) {
          e.preventDefault();
          e.stopImmediatePropagation();
          var msgEl = document.getElementById("msg");
          if (msgEl) {
            msgEl.textContent = PS.GRADES[GRADE_KEY[g]].name + " 최소 규격은 " +
              m.w.toLocaleString("ko-KR") + " × " + m.d.toLocaleString("ko-KR") +
              "입니다. 그 아래로는 제작할 수 없습니다.";
            msgEl.className = "msg err";
            msgEl.hidden = false;
          }
          if (cw) cw.focus();
        }
      }
    }, true);
  }

  /* ---- 하단 고정 바 — 위 카드와 같은 total을 그대로 받아 1원도 다르지 않게 ---- */
  var barEl = document.getElementById("qbar");
  var barTotalEl = document.getElementById("qb-total");
  var barSubEl = document.getElementById("qb-sub");

  function setBar(total, parts, ship) {
    if (!barTotalEl) return;
    if (total == null) {
      barTotalEl.textContent = "—";
      barTotalEl.classList.add("is-empty");
      if (barSubEl) {
        barSubEl.textContent = "등급과 규격을 고르면 바로 계산됩니다";
        barSubEl.classList.remove("is-split");
      }
      return;
    }
    barTotalEl.textContent = won(total);
    barTotalEl.classList.remove("is-empty");
    if (barSubEl) {
      var shipTx;
      if (!ship) shipTx = "지역을 고르면 운송비까지 반영됩니다 · 도서·산간 별도 협의";
      else if (!ship.add) shipTx = "수도권 운송 포함 · 도서·산간 별도 협의";
      else shipTx = ship.v + " 운송 +" + won(ship.add) + " · 도서·산간 별도 협의";
      barSubEl.textContent = shipTx;
      barSubEl.classList.remove("is-split");
    }
  }

  /* ---- 지금 고른 사양 요약 + 하단 바 '다음 단계' CTA (2026-12-22) ---- */
  var dgt = function(v){ return String(v || "").replace(/[^0-9]/g, ""); };
  var bsumList = document.getElementById("bsum-list");
  var qbarCta = document.getElementById("qbar-cta");
  var qbarCtaT = document.getElementById("qbar-cta-t");
  var shortLight = function(v){
    return String(v || "").replace(/\s*\(주백색 4000K\)\s*$/, "").replace(/\s*\(주광색 6500K\)\s*$/, "").replace(/\s*\((?:문 쪽 제외 )?3면\)\s*$/, "");
  };
  function bsumRow(k, v, goto, missing, goLabel){
    return '<div class="bsum-row' + (missing ? " is-missing" : "") + '">' +
      '<dt>' + k + '</dt><dd>' + v + '</dd>' +
      '<button type="button" class="bsum-go" data-goto="' + goto + '" aria-label="' + k + ' 칸으로 이동">' + (goLabel || (missing ? "선택" : "변경")) + ' →</button></div>';
  }
  /* #4317-3: 옵션 한 항목 = 이름 + 금액(+괄호 안내)이 한 줄. 항목 사이 ' · '는 화면에선 숨기고 textContent에만 남긴다 */
  var BSUM_OPT_SEP = '<span class="bsum-opt-sep" aria-hidden="true"> · </span>';
  function bsumOptItem(name, amt, tail){
    return '<span class="bsum-opt"><span class="bsum-opt-n">' + name + '</span> <b class="bsum-opt-a">' + amt + '</b>' + (tail ? '<span class="bsum-opt-tail">' + tail + '</span>' : '') + '</span>';
  }
  function paintSummary(){
    if (!bsumList) return;
    var g = gradeKey();
    var sizeKey = checked("size");
    var rows = [];
    /* 0) 용도 — 간편 접수의 부스 용도(#4228). 등급을 바꿔도 고객이 고른 용도를 그대로 보여 준다 */
    var useBtn = document.querySelector(".qk-use[aria-pressed='true']");
    if (useBtn) rows.push(bsumRow("용도", String((useBtn.querySelector("b") || {}).textContent || "").trim(), "#qk-uses", false));
    /* 1) 등급·규격 */
    var gs = "", gsMiss = true, gsGo = "#grade-chips";
    if (g) {
      gs = PS.GRADES[GRADE_KEY[g]].name;
      if (sizeKey) {
        var dm = dims();
        gs += " · " + dm.w.toLocaleString("ko-KR") + " × " + dm.d.toLocaleString("ko-KR") + " mm";
        gsMiss = false;
        gsGo = "#size-chips";
      } else {
        gs += " · 규격 선택 전";
        gsGo = "#size-chips";
      }
    }
    rows.push(bsumRow("등급·규격", gs || "선택 전", gsGo, gsMiss));

    /* 금액 내역(options)과 같은 목록 — 유료 옵션은 금액과 함께 빠짐없이 적는다 (#4063-2) */
    var paidNow = options(dims().w, dims().d);
    var lightAdd = 0;
    paidNow.forEach(function(o){ if (o.label.indexOf("레일등 ㄷ자") === 0) lightAdd = o.amount; });

    /* 2) 스타일·조명 — 유료 조명(레일등 ㄷ자)은 금액도 함께 */
    var combo = checked("combo"), board = checked("board"), slat = checked("slat");
    var light = checked("light"), cen = checked("cen");
    var st = "";
    if (combo && combo !== "직접 고르기") st = combo;
    else if (board || slat) st = "직접 고르기" + (board ? " · 아트보드 " + board : "") + (slat ? " · 라인타공 " + slat : "");
    var stBits = [];
    if (st) stBits.push(st);
    /* #4516: 3D에서 넘어온 02 스타일 트림(시그니처 +금액 · 투톤)과 바닥 마루를 같은 줄에 */
    var trimNow = hiddenVal("q-tone");
    if (trimNow === "slat") {
      var sigAmt = 0;
      paidNow.forEach(function(o){ if (o.label === "시그니처 트림") sigAmt = o.amount; });
      stBits.push("시그니처 트림" + (sigAmt ? " +" + won(sigAmt) : ""));
    } else if (trimNow === "art") stBits.push("투톤 아트보드");
    var matNow = hiddenVal("q-flmat");
    if (matNow) stBits.push("마루 " + matNow);
    var slimNow = light === "원형 직부등 1구";
    if (light) stBits.push(shortLight(light) + (lightAdd ? " +" + won(lightAdd) : "") +
      (slimNow && cen ? " (" + String(cen).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim() + ")" : ""));
    /* #4239: 색온도 값을 그대로 표시 — '주백색 (4000K)' → '주백색 4000K', '상담 후 결정'은 그대로 */
    if (cen && !slimNow) stBits.push("중앙등 " + String(cen).replace(/\s*\(([^)]*)\)\s*$/, " $1").trim());
    var stTxt = stBits.join(" · ");
    rows.push(bsumRow("스타일·조명", stTxt || "선택 전", "#combo-chips", !stTxt));

    /* 3) 창·옵션 — 유료 옵션은 options()의 이름·금액 그대로, 별도 협의 항목은 따로 */
    var ob = [];
    paidNow.forEach(function(o){
      if (o.label.indexOf("레일등 ㄷ자") === 0) return;   /* 조명 줄에 금액과 함께 표시 */
      if (o.label === "시그니처 트림") return;             /* 스타일·조명 줄에 금액과 함께 표시 (#4516) */
      /* 위쪽 상단 요약과 같은 표기 — 천장 프로젝트창은 괄호 안내까지 한 줄 (#4079) */
      var tail = o.label.indexOf("천장 프로젝트창") === 0 ? " (시스템에어컨 연동)" : "";
      ob.push(bsumOptItem(o.label, "+" + won(o.amount), tail));
    });
    consultOpts().forEach(function(c){ ob.push(bsumOptItem(c, "(별도 협의)")); });
    rows.push(bsumRow("창·옵션", ob.length ? '<span class="bsum-opts">' + ob.join(BSUM_OPT_SEP) + '</span>' : "기본 포함 7가지 그대로", "#sec-opt", false));

    /* 4) 설치 지역 */
    var reg = checked("region"), areaV = String((document.getElementById("area") || {}).value || "").trim();
    var rg = reg ? (reg + (areaV.length >= 2 ? " · " + areaV : " · 상세 지역 입력 전")) : "선택 전";
    rows.push(bsumRow("설치 지역", rg, "#region-chips", !reg || areaV.length < 2));

    /* 5) 신청자 */
    var nameV = String((document.getElementById("name") || {}).value || "").trim();
    var phoneV = String((document.getElementById("phone") || {}).value || "").trim();
    var who = (nameV && dgt(phoneV).length >= 8) ? (nameV + " · " + phoneV) : (nameV || phoneV ? (nameV || "성함 입력 전") + " · " + (dgt(phoneV).length >= 8 ? phoneV : "연락처 입력 전") : "입력 전");
    rows.push(bsumRow("신청자", who, "#sec-contact", !nameV || dgt(phoneV).length < 8));

    bsumList.innerHTML = rows.join("");
  }
  function qbarNext(){
    if (!gradeKey()) {
      if (document.documentElement.classList.contains("is-quick"))
        return {t:"용도 선택", el: document.getElementById("qk-uses"), go:false};
      return {t:"등급 선택", el: document.getElementById("grade-chips"), go:false};
    }
    var sizeKey = checked("size");
    if (!sizeKey) return {t:"규격 선택", el: document.getElementById("size-chips"), go:false};
    if (sizeKey === "custom") {
      var wv = String((cw && cw.value) || "").replace(/[^0-9]/g, "");
      var dv = String((cd && cd.value) || "").replace(/[^0-9]/g, "");
      if (!wv || !dv) return {t:"규격 입력", el: cw, go:false};
    }
    if (!checked("region")) return {t:"지역 선택", el: document.getElementById("region-chips"), go:false};
    var areaV = String((document.getElementById("area") || {}).value || "").trim();
    if (areaV.length < 2) return {t:"상세 지역", el: document.getElementById("area"), go:false};
    var nameV = String((document.getElementById("name") || {}).value || "").trim();
    if (!nameV) return {t:"성함 입력", el: document.getElementById("name"), go:false};
    var phoneV = String((document.getElementById("phone") || {}).value || "");
    if (dgt(phoneV).length < 8) return {t:"연락처 입력", el: document.getElementById("phone"), go:false};
    if (!(document.getElementById("agree") && document.getElementById("agree").checked)) return {t:"동의 체크", el: document.getElementById("agree"), go:false};
    return {t:"견적 신청하기", el: document.getElementById("submit"), go:true};
  }
  function paintQbarCta(){
    if (!qbarCta || !qbarCtaT) return;
    var n = qbarNext();
    if (qbarCtaT.textContent !== n.t) qbarCtaT.textContent = n.t;
    qbarCta.classList.toggle("is-go", !!n.go);
    qbarCta.setAttribute("aria-label", (n.go ? "아래 견적 신청 버튼으로 이동" : "다음 단계로 이동: " + n.t));
  }
  if (qbarCta) qbarCta.addEventListener("click", function(){
    var n = qbarNext();
    var el = n.el;
    if (!el) return;
    var rm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var block = el.closest ? (el.closest("section.card, fieldset.card") || el) : el;
    /* 화면보다 큰 단계 카드는 제목이 보이도록 맨 위에 붙이고, 작은 칸은 가운데로 */
    var tall = block && block.getBoundingClientRect ? block.getBoundingClientRect().height > window.innerHeight * 0.6 : false;
    (block || el).scrollIntoView({behavior: rm ? "auto" : "smooth", block: tall ? "start" : "center"});
    if (el.matches && el.matches("input,textarea,select")) {
      try { el.focus({preventScroll: true}); } catch (e) {}
    }
  });
  if (bsumList) bsumList.addEventListener("click", function(e){
    var b = e.target && e.target.closest ? e.target.closest("[data-goto]") : null;
    if (!b) return;
    var tgt = document.querySelector(b.getAttribute("data-goto"));
    if (!tgt) return;
    var rm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var block = (tgt.closest && tgt.closest("section.card, fieldset.card")) || tgt;
    var tall = block.getBoundingClientRect().height > window.innerHeight * 0.6;
    block.scrollIntoView({behavior: rm ? "auto" : "smooth", block: tall ? "start" : "center"});
  });

  /* ---- 최종 카드의 설치 지역 칩 ↔ 5단계 name="region" 라디오 양방향 동기화 ----
     칩을 누르면 5단계 라디오도 선택되고, 5단계 라디오를 바꾸면 이 칩도 따라온다.
     값은 두 곳이 같은 문자열을 쓰고, id는 만들지 않는다(data-region으로 연결). */
  var regionChips = document.querySelectorAll("#bp2-region [data-region]");
  function paintRegionChips() {
    var v = checked("region");
    Array.prototype.forEach.call(regionChips, function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-region") === v ? "true" : "false");
    });
  }
  Array.prototype.forEach.call(regionChips, function (b) {
    b.addEventListener("click", function () {
      var v = b.getAttribute("data-region");
      var hit = document.querySelector('#q-form input[name="region"][value="' + v + '"]');
      if (hit && !hit.checked) {
        hit.checked = true;   /* change를 띄우면 폼 핸들러가 render까지 한 번에 처리한다 */
        hit.dispatchEvent(new Event("change", { bubbles: true }));
      } else {
        paintRegionChips();
      }
    });
  });

  /* ---- 지역명 검색 → 운송 5구간 자동 선택 -------------------------------
     시·군·구를 치면 해당 구간 라디오를 골라 change를 띄우고(위 폼 핸들러가 render까지 처리),
     바로 아래에 한 줄로 "구미 → 원거리(220~300km · +400,000원)"을 보여 준다.
     고성·광주처럼 이름이 겹치면 임의로 고르지 않고 도·시 이름을 함께 적으라고 안내만 한다.
     [2026-12-21] 세 곳(운송 구간 라디오·하단 칩 · 지역명 검색 안내 · 상세 지역)이
     항상 같은 지역·구간을 가리키도록 한 상태로 묶어 동기화한다.
     · 검색이 라디오를 바꿀 때만 autoPick으로 표시하고, 사용자가 라디오·하단 칩을 직접 바꾸면
       검색칸·안내 문구를 비우고 검색이 자동으로 채운 상세 지역도 함께 비운다.
     · 상세 지역을 직접 고치면 autoArea를 풀고 검색칸·안내를 초기화하며, 비우면 검색칸도 비운다.
     · 직접 입력한 상세 지역이 고른 구간과 다르면 안내 문구로 알려 준다(값은 덮어쓰지 않는다). */
  (function () {
    var B = window.BEO_REGIONS;
    var q = document.getElementById("region-q");
    var msgEl = document.getElementById("region-q-msg");
    var listEl = document.getElementById("region-list");
    var areaEl = document.getElementById("area");
    var qform = document.getElementById("q-form");
    if (!B || !q) return;
    var BASE = msgEl ? msgEl.textContent : "";
    var autoPick = false;   /* 검색이 라디오를 바꾸는 중 — 사용자 직접 변경과 구분 */
    var autoArea = false;   /* 상세 지역 값이 검색으로 채워졌는지 */
    if (listEl) {
      listEl.innerHTML = B.datalist().map(function (x) {
        return '<option value="' + String(x.n).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;") + '"></option>';
      }).join("");
    }
    function say(text, cls) {
      if (!msgEl) return;
      msgEl.className = "rq-msg" + (cls ? " " + cls : "");
      msgEl.textContent = text;
    }
    var pickedBySearch = false;   /* 지금 고른 구간이 검색이 자동으로 고른 것인지 */
    function pick(v) {
      var hit = document.querySelector('#q-form input[name="region"][value="' + v + '"]');
      if (!hit) return;
      if (!hit.checked) {
        hit.checked = true;
        autoPick = true;
        pickedBySearch = true;
        try { hit.dispatchEvent(new Event("change", { bubbles: true })); }
        finally { autoPick = false; }
      } else {
        paintRegionChips();
      }
    }
    /* #3671: '고성'은 지역표에 두 줄(원거리·초원거리)이 있어 find()가 이미 동명(amb)으로 돌려준다.
       '광주'는 표에 광주광역시(초원거리) 한 줄만 '광주'라 find()가 곧바로 초원거리로 고르므로,
       고성과 같은 동명 안내로 막고 '경기 광주' / '광주광역시' 중 하나를 적게 한다. */
    var HOMONYM = {
      "광주": "이 이름은 두 곳 이상이라 임의로 고르지 않았습니다 — 도·시 이름을 함께 적어 주세요 (예: 경기 광주 / 광주광역시)."
    };
    function clearAutoPick() {
      if (!pickedBySearch) return;
      var cur = document.querySelector('#q-form input[name="region"]:checked');
      pickedBySearch = false;
      if (areaEl && autoArea) { areaEl.value = ""; autoArea = false; }
      if (cur) {
        cur.checked = false;
        cur.dispatchEvent(new Event("change", { bubbles: true }));   /* render → 운송비 줄·합계 갱신 */
      } else {
        render();
      }
    }
    function areaKey() {
      if (!areaEl) return "";
      var av = String(areaEl.value || "").trim();
      if (!av) return "";
      var ar = B.find(av);
      return ar && ar.k ? ar.k : "";
    }
    function conflictNote() {
      var ak = areaKey();
      var cur = checked("region");
      if (!ak || !cur) return "";
      var want = B.shipOf(ak).l;
      return want !== cur ? "상세 지역은 " + want + " 구간입니다 — 위에서 ‘" + want + "’ 구간을 골라 주세요." : "";
    }
    function run() {
      var s = String(q.value || "").trim();
      if (!s) {
        if (areaEl && autoArea) { areaEl.value = ""; autoArea = false; }
        say(BASE);
        return;
      }
      var r = B.find(s);
      var homo = HOMONYM[B.norm(s)];
      if (homo) r = { k: "", amb: true, msg: homo };
      if (r.k) {
        pick(B.shipOf(r.k).l);
        /* 상세 지역이 비어 있거나 검색으로 채워진 값이면 새 지역명으로 맞춘다.
           사용자가 직접 타이핑한 값은 덮어쓰지 않는다. */
        if (areaEl && (!areaEl.value.trim() || autoArea)) {
          areaEl.value = s;
          autoArea = true;
        }
        var note = conflictNote();
        if (note) say(B.line(r.k, s) + " · " + note, "warn");
        else say(B.line(r.k, s), "on");
      } else {
        clearAutoPick();   /* 고르기 전에는 운송 구간을 확정하지 않는다 */
        say(r.msg || "지역을 찾지 못했습니다 — 시·군 이름으로 적어 주세요.", "warn");
      }
    }
    /* 사용자가 라디오·하단 칩으로 구간을 직접 바꾸면 검색칸·안내를 비우고,
       검색이 자동으로 채운 상세 지역도 함께 비운다(직접 입력한 값은 그대로 둔다). */
    if (qform) {
      qform.addEventListener("change", function (e) {
        if (!e.target || e.target.name !== "region" || !e.target.checked || autoPick) return;
        pickedBySearch = false;   /* 사용자가 직접 고른 구간 */
        if (q.value) q.value = "";
        if (areaEl && autoArea) { areaEl.value = ""; autoArea = false; }
        var note = conflictNote();
        if (note) say(note, "warn");
        else say(BASE);
      });
    }
    /* 상세 지역을 직접 고치면 검색칸·안내를 초기화하고, 구간과 다르면 안내만 한다. */
    if (areaEl) {
      areaEl.addEventListener("input", function () {
        autoArea = false;
        if (q.value) q.value = "";
        if (!String(areaEl.value || "").trim()) { say(BASE); return; }
        var note = conflictNote();
        if (note) say(note, "warn");
        else say(BASE);
      });
    }
    q.addEventListener("input", run);
    q.addEventListener("change", run);   /* datalist 에서 고른 때 */
  })();

  /* 바 높이 실측 → body padding-bottom·scroll-padding-bottom (마지막 입력·신청 버튼이 가리지 않게) */
  function measureBar() {
    var h = 0;
    if (barEl && !barEl.hidden) h = Math.round(barEl.getBoundingClientRect().height);
    document.documentElement.style.setProperty("--qbar-h", h + "px");
  }
  if (window.ResizeObserver && barEl) new ResizeObserver(measureBar).observe(barEl);
  else window.addEventListener("resize", measureBar);
  window.addEventListener("load", measureBar);

  /* 접수 완료 화면에서는 바를 감춘다 */
  var doneEl = document.getElementById("done");
  if (doneEl && barEl && window.MutationObserver) {
    new MutationObserver(function () {
      barEl.hidden = !doneEl.hidden;
      measureBar();
    }).observe(doneEl, { attributes: true, attributeFilter: ["hidden"] });
  }
  measureBar();

  /* 2026-12-22 #3675: 3D(다른 문서)로 갔다가 브라우저 뒤로가기로 돌아오면 브라우저는 라디오·입력값만
     되살리고 change 이벤트를 띄우지 않는다 — 그래서 선택 표시는 남고 금액·요약·하단 안내는 초기 상태('—')로
     비어 보였다. pageshow(bfcache 포함)·로드 시점에 지금 DOM 상태 그대로 다시 계산해 맞춘다. */
  function resyncFromDom() {
    prevSizeKey = checked("size") || "";
    lockSizes();   /* 안에서 render() → 금액·요약·하단 안내·조명 규칙까지 재계산 */
  }
  function scheduleResync() { setTimeout(resyncFromDom, 0); }
  window.addEventListener("pageshow", function () {
    resyncFromDom();
    scheduleResync();   /* 폼 상태 복원이 pageshow 뒤에 끝나는 브라우저까지 */
  });
  window.addEventListener("load", scheduleResync);
  /* 이미 선택돼 보이는 라디오를 다시 눌러도 change 는 안 뜬다 — 클릭 뒤 한 번 더 계산 */
  if (form) {
    form.addEventListener("click", function (e) {
      var t = e.target;
      if (!t || !t.matches || !t.matches('input[type="radio"], input[type="checkbox"]')) return;
      setTimeout(function () {
        if (t.name === "grade") lockSizes();
        else render();
      }, 0);
    });
  }

  lockSizes();
  render();
})();
