/* =========================================================================
   BEO SOUNDPROOF — 도면 제작(blueprint.html) ↔ 상담 고객(relocation_admin) 양방향 연동
   -------------------------------------------------------------------------
   · 관리자 기본 모드 전용. ?client=1 · ?embed=1 고객 클린 모드에서는 아예 동작하지 않는다
     (HTML 도 hidden, CSS html.client-mode .bp-sync 로도 숨김 — 이중 차단).
   · 새 DB 컬럼·스키마 변경 없이 기존 relocation_admin RPC(update)의 memo 태그를 정본으로 쓴다.
       [BP:{"v":1,"w":1300,"d":2000,"h":1800,"dw":600,"dh":1690,...,"st":"draft|final","at":"2026-12-27T20:31:00+09:00"}]
     — 한 줄 JSON. 기존 memo 의 다른 줄([규격]·[금액]·[제시]·[문 폭]·[문] 등)은 그대로 두고
       [BP:…] 줄만 바꿔 끼운다.
   · 불러오기 : relocation_admin list → 고객 검색·선택 → BP JSON(+DB 치수·문 폭·[문] 위치)을 캔버스에 적용
   · 저장     : relocation_admin update { id, width_mm, depth_mm, height_mm, memo }  (부분 패치 — admin·relocation-admin 이 쓰는 경로 그대로)
                💾 반영 대기(임시 저장) st="draft"  ·  ✅ 고객 계약에 반영(확정) st="final"

   admin.html · care-beta.html 이 [BP:{…}] 를 읽는 어댑터(약 5줄) — 이번 PR 범위 밖 안내:
     parseMemo 안에서
       else if (t.indexOf("[BP:") === 0) { try { bpJson = JSON.parse(t.slice(4, t.lastIndexOf("]"))); } catch(e){} }
     → bpJson.w/d/h/dw/dh/ds/da/hg/gr/ws/wn/wp/cp/cw/cd/xf/… 를 blueprint 링크 파라미터로 넘긴다.
       (불러오기·치수·문 위치·경첩·시창·기둥·높이·마감값이 모두 이 한 줄에 들어 있다)
   ========================================================================= */
(function () {
  "use strict";

  /* 고객 클린 모드 판별 — 도면 스크립트가 syncURL 로 주소를 다시 쓰기 전에 캡처해 둔 초기 주소(window.__BP_BOOT_QS)를 먼저 본다 */
  var bootQs = (typeof window.__BP_BOOT_QS === "string") ? window.__BP_BOOT_QS : location.search;
  var qs = new URLSearchParams(bootQs);
  /* 고객 클린 모드(?client=1 · ?embed=1)에서는 절대 비노출 — 아예 초기화하지 않는다 */
  if (qs.get("client") === "1" || qs.get("client") === "true" || qs.get("embed") === "1") return;
  if (document.documentElement.classList.contains("client-mode")) return;

  var SBX = { url: "https://jbqilpvxdzizumjvzgvm.supabase.co", key: "sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce" };
  var KEY_RELOC = "beo_relocation_admin_key";
  var KEY_MARKET = "beo_market_admin_key";
  var BP_TAG = "[BP:";
  var MEMO_MAX = 2000;

  /* mode — 'new'(기본) = 신규 설치 문의만 · 'all' = 이전설치까지 전체 (2026-12-27) */
  var state = { list: [], cur: null, loading: false, busy: false, mode: "new" };

  function $(sel) { return document.querySelector(sel); }
  function beo() { return window.__beo || null; }
  function pad2(n) { return String(n).padStart(2, "0"); }
  function todayStr() { var d = new Date(); return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()); }
  function isoNow() {
    var d = new Date(), off = -d.getTimezoneOffset(), sg = off >= 0 ? "+" : "-";
    off = Math.abs(off);
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate())
      + "T" + pad2(d.getHours()) + ":" + pad2(d.getMinutes()) + ":" + pad2(d.getSeconds())
      + sg + pad2(Math.floor(off / 60)) + ":" + pad2(off % 60);
  }
  function hhmm(iso) {
    var m = String(iso || "").match(/T(\d{2}):(\d{2})/);
    return m ? m[1] + ":" + m[2] : "";
  }
  function ymdhm(iso) {
    var m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
    return m ? (m[2] + "-" + m[3] + " " + m[4] + ":" + m[5]) : "";
  }
  function savedKey() {
    try { return localStorage.getItem(KEY_RELOC) || localStorage.getItem(KEY_MARKET) || ""; } catch (e) { return ""; }
  }

  /* ---------- relocation_admin RPC (blueprint.html 게이트와 같은 공개 키 · 같은 경로) ---------- */
  function rpc(action, payload) {
    var key = savedKey();
    if (!key) return Promise.reject(new Error("관리자 키가 없습니다 — 도면 화면에서 관리자 키로 먼저 열어 주세요"));
    var body = { p_key: key, p_action: action };
    if (payload !== undefined) body.p_payload = payload;
    return fetch(SBX.url + "/" + ["rest", "v1", "rpc", "relocation_admin"].join("/"), {
      method: "POST",
      headers: { "apikey": SBX.key, "Authorization": "Bearer " + SBX.key, "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store"
    }).then(function (res) {
      return res.text().then(function (t) {
        var d = null;
        try { d = t ? JSON.parse(t) : null; } catch (e) {}
        if (!res.ok) throw new Error((d && (d.error || d.message)) || ("HTTP " + res.status));
        if (d && d.error) {
          if (d.error === "unauthorized") throw new Error("관리자 키가 만료되었거나 맞지 않습니다 — 새로고침 후 다시 로그인하세요");
          throw new Error(d.error);
        }
        return d || {};
      });
    });
  }

  /* ---------- [BP:{…}] memo 태그 읽기 · 쓰기 ---------- */
  function parseBP(memo) {
    var lines = String(memo || "").split(/\r?\n/);
    for (var i = 0; i < lines.length; i++) {
      var t = lines[i].trim();
      if (t.indexOf(BP_TAG) !== 0) continue;
      var body = t.slice(BP_TAG.length);
      var end = body.lastIndexOf("]");
      if (end >= 0) body = body.slice(0, end);
      try { var o = JSON.parse(body); return (o && typeof o === "object") ? o : null; } catch (e) { return null; }
    }
    return null;
  }
  function withBPTag(memo, line) {
    var lines = String(memo || "").split(/\r?\n/).filter(function (l) {
      return l.trim().indexOf(BP_TAG) !== 0;
    });
    while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
    if (line) lines.push(line);
    return lines.join("\n").replace(/\n{2,}/g, "\n").trim();
  }
  /* 문 폭 — admin.html · care-admin.html 과 같은 꼴("문 폭 600")을 그대로 읽고 쓴다 */
  function doorWidthFromMemo(memo) {
    var t = String(memo || "");
    var pats = [/문\s*폭\s*[:：]?\s*([0-9][0-9,]{1,6})/, /\[\s*문\s*폭\s*\]\s*[:：]?\s*([0-9][0-9,]{1,6})/, /문폭\s*[:：]?\s*([0-9][0-9,]{1,6})/];
    for (var i = 0; i < pats.length; i++) {
      var m = t.match(pats[i]);
      if (m) { var n = Math.round(Number(String(m[1]).replace(/,/g, ""))); if (isFinite(n) && n > 0) return n; }
    }
    return 0;
  }
  function doorWidthText(memo, mm) {
    var t = String(memo == null ? "" : memo);
    var val = String(mm == null ? "" : mm).replace(/[^0-9]/g, "");
    var re = /(\[?문\s*폭\s*\]?\s*[:：]?\s*)([0-9][0-9,]{1,6})(\s*(?:mm|㎌))?/;
    var lines = t.split(/\r?\n/), hit = false;
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].match(re);
      if (!m) continue;
      hit = true;
      if (val) lines[i] = lines[i].replace(re, "문 폭 " + val + (m[3] || ""));
      else {
        var ln = lines[i].replace(re, "").replace(/\s*(?:·|\||,|-)\s*$/, "").replace(/^\s*(?:·|\||,|-)\s*/, "").replace(/(\s*[·|]\s*){2,}/g, " · ").replace(/\s+/g, " ").trim();
        if (ln) lines[i] = ln; else { lines.splice(i, 1); i--; }
      }
    }
    if (!hit && val) {
      while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
      lines.push("문 폭 " + val);
    }
    return lines.join("\n").replace(/\n{2,}/g, "\n").trim();
  }
  /* 도면 시공 개구부(602·702·802) → 문짝 기본 사이즈(600·700·800) 로 맞춰 기록 */
  function nominalDoorW(dw) {
    var v = Math.round(+dw || 0);
    if (v === 602 || v === 702 || v === 802) return v - 2;
    return v;
  }
  /* [BP] dw → 화면 #doorW 표시값 — 새 값(600/700/800)은 그대로, 예전 내경 값(602/702/802)은 −2 (2026-12-27) */
  function doorDisplayW(v) {
    var n = Math.round(+v || 0);
    if (!(n > 0)) return 700;
    return (n === 602 || n === 702 || n === 802) ? n - 2 : n;
  }
  /* [문] 태그(admin 의 "정면 · 우경첩 · …" 글자) → 도면 값 */
  function doorFromMemo(memo) {
    var lines = String(memo || "").split(/\r?\n/), tag = "";
    for (var i = 0; i < lines.length; i++) {
      var t = lines[i].trim();
      if (t.indexOf("[문]") === 0) { tag = t.replace("[문]", "").trim(); break; }
    }
    if (!tag) return null;
    var wallMap = { "정면": "front", "앞면": "front", "뒷면": "back", "좌측": "left", "왼쪽": "left", "우측": "right", "오른쪽": "right" };
    var out = {};
    Object.keys(wallMap).forEach(function (k) { if (tag.indexOf(k) === 0 || tag.indexOf(k) >= 0) { if (!out.ds) out.ds = wallMap[k]; } });
    if (tag.indexOf("좌경첩") >= 0) out.hg = "left";
    else if (tag.indexOf("우경첩") >= 0) out.hg = "right";
    return (out.ds || out.hg) ? out : null;
  }

  /* ---------- 캔버스 입력 스냅샷 ([BP:…] 에 들어가는 압축 JSON) ---------- */
  var DEFAULTS = {
    w: 1500, d: 1800, h: 2280, dw: 700, dh: null,
    ds: "front", da: "center", hg: "right", dp: null, gr: "single",
    ws: "none", wc: 1, wn: "front", wp: null,
    mod: 600, jt: 15, ct: "auto", cm: "45x2", ls: "even",
    lf: "back", lm: "cob", rs: "auto", cdia: 55, cins: 200,
    bb: "연베이지", bf: "non", ba: "",
    sl: "내추럴 오크", fl: "멜로우 오크", mc: "", lt: "4000",
    pj: "none", pjs: "left", pjv: "front", pjw: 1200, pjh: 600, pjb: 500, pjd: 800, pjg: 50,
    cp: "none", cw: 450, cdd: 680, xf: ["front", "left"],
    ro: false, rw: 3000, rd: 3500, rdw: "bottom", rdp: "center", rdl: 900,
    bd: "down", bc: 100, ba2: "top", fs: false,
    site: "", cu: "", dt: "", dwg: "BP-01"
  };
  var FIELD_MAP = [
    ["w", "W", "number"], ["d", "D", "number"], ["h", "H", "number"],
    ["dw", "doorW", "number"], ["dh", "doorH", "number"],
    ["ds", "doorSide", "string"], ["da", "doorAlign", "string"], ["hg", "doorHinge", "string"], ["dp", "doorPos", "raw"],
    ["gr", "grade", "string"],
    ["ws", "winSpec", "string"], ["wc", "winCount", "number"], ["wn", "winSide", "string"], ["wp", "winCenter", "raw"],
    ["mod", "mod", "number"], ["jt", "joint", "number"], ["ct", "ceilDir", "string"], ["cm", "ceilMarble", "string"], ["ls", "lenSplit", "string"],
    ["lf", "lineFace", "string"], ["lm", "lightMode", "string"], ["rs", "railSpec", "string"], ["cdia", "cobDia", "number"], ["cins", "cobInset", "number"],
    ["bb", "bbColor", "string"], ["bf", "bbFlame", "string"], ["ba", "bbAddr", "string"],
    ["sl", "slatColor", "string"], ["fl", "floorColor", "string"], ["mc", "moldColor", "string"], ["lt", "ledTemp", "string"],
    ["pj", "projectWin", "string"], ["pjs", "pjSide", "string"], ["pjv", "pjWind", "string"],
    ["pjw", "pjW", "number"], ["pjh", "pjH", "number"], ["pjb", "pjBack", "number"], ["pjd", "pjDist", "number"], ["pjg", "pjGap", "number"],
    ["cp", "cornerPos", "string"], ["cw", "cornerW", "number"], ["cdd", "cornerD", "number"], ["xf", "extFaces", "array"],
    ["ro", "roomOn", "bool"], ["rw", "roomW", "number"], ["rd", "roomD", "number"], ["rdw", "roomDoorWall", "string"], ["rdp", "roomDoorPos", "string"], ["rdl", "roomDoorW", "number"],
    ["bd", "boothDir", "string"], ["bc", "boothClear", "number"], ["ba2", "boothAnchor", "string"], ["fs", "fieldSteps", "bool"],
    ["site", "site", "string"], ["cu", "customer", "string"], ["dt", "date", "string"], ["dwg", "dwgNo", "string"]
  ];
  function snapshot() {
    var b = beo(), m = b && b.model;
    if (!m) return null;
    var inp = m.inp, o = { v: 1 };
    FIELD_MAP.forEach(function (f) {
      var k = f[0], ik = f[1], type = f[2], v = inp[ik], dv = DEFAULTS[k];
      if (type === "raw") {
        if (v === null || v === undefined || v === "") return;
        o[k] = +v; return;
      }
      if (type === "number") {
        v = +v; if (!isFinite(v)) v = dv; if (v === dv) return; o[k] = v; return;
      }
      if (type === "bool") { if (!!v === !!dv) return; o[k] = !!v; return; }
      if (type === "array") { if (JSON.stringify(v || []) === JSON.stringify(dv)) return; o[k] = v; return; }
      v = (v === null || v === undefined) ? "" : String(v);
      if (v === dv) return; o[k] = v;
    });
    return o;
  }

  /* ---------- 캔버스에 적용 ---------- */
  function setSeg(sel, key, val, allowed) {
    var el = $(sel); if (!el) return false;
    if (allowed && allowed.indexOf(val) < 0) return false;
    var ok = false;
    el.querySelectorAll("button").forEach(function (b) { if (b.dataset.v === val) ok = true; });
    if (!ok) return false;
    el.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.v === val)); });
    beo().state[key] = val;
    return true;
  }
  function setInput(sel, v) { var el = $(sel); if (el && v !== undefined && v !== null) el.value = v; }
  function setSelect(sel, v) {
    var el = $(sel); if (!el) return;
    var s = String(v);
    var has = Array.prototype.some.call(el.options, function (o) { return o.value === s || o.text === s; });
    if (has) { el.value = s; return; }
    if (sel === "#bbColor") { var o = document.createElement("option"); o.value = s; o.text = s; o.dataset.legacy = "1"; el.appendChild(o); el.value = s; }
  }

  function applyRecord(rec) {
    var b = beo(); if (!b || !b.model) return;
    var bp = parseBP(rec.memo) || {};
    var st = b.state;
    var memoDoor = doorWidthFromMemo(rec.memo);
    var memoDoorPos = doorFromMemo(rec.memo) || {};
    var g = function (k, fallback) { return (bp[k] !== undefined && bp[k] !== null) ? bp[k] : (fallback !== undefined ? fallback : DEFAULTS[k]); };

    /* 규격 — BP JSON 우선, 없으면 DB 치수(width_mm·depth_mm·height_mm) */
    var W = (bp.w !== undefined) ? bp.w : (+rec.width_mm || DEFAULTS.w);
    var D = (bp.d !== undefined) ? bp.d : (+rec.depth_mm || DEFAULTS.d);
    var H = (bp.h !== undefined) ? bp.h : (+rec.height_mm || DEFAULTS.h);

    setInput("#site", g("site", ""));
    setInput("#customer", g("cu", String(rec.customer_name || "")));
    setInput("#date", bp.dt || todayStr());
    setInput("#dwgNo", g("dwg"));
    setInput("#W", W); setInput("#D", D); setInput("#H", H);

    /* 문 폭 — BP dw(600/700/800 · 예전 값 602/702/802 포함) → 메모 "문 폭 N" → 기본 700 */
    var dwV = (bp.dw !== undefined) ? bp.dw : (memoDoor || DEFAULTS.dw);
    var dwShown = doorDisplayW(dwV);
    setInput("#doorW", dwShown);
    var dwSel = $("#doorWSel");
    if (dwSel) dwSel.querySelectorAll("button[data-dw]").forEach(function (b2) {
      var t = +b2.dataset.dw;
      b2.setAttribute("aria-pressed", String(Math.abs(dwShown - t) < 1));
    });
    /* 문 높이 — BP dh 가 있으면 수동으로 존중, 없으면 자동 추천(render 가 맞춤) */
    if (bp.dh !== undefined && bp.dh !== null) {
      setInput("#doorH", Math.round(+bp.dh)); st.doorHManual = true;
    } else {
      st.doorHManual = false;
    }
    /* 문 위치 · 경첩 · 등급 … 세그먼트/셀렉트 */
    setSeg("#grade", "grade", g("gr"), ["single", "plus", "double"]);
    setSeg("#doorSide", "doorSide", g("ds", memoDoorPos.ds || DEFAULTS.ds), ["front", "back", "left", "right"]);
    setSeg("#doorAlign", "doorAlign", g("da"), ["left", "center", "right"]);
    setSeg("#doorHinge", "doorHinge", g("hg", memoDoorPos.hg || DEFAULTS.hg), ["left", "right"]);
    st.doorPos = (bp.dp !== undefined && bp.dp !== null) ? +bp.dp : null;

    var ws = g("ws");
    setSeg("#winSpec", "winSpec", ws, ["none", "600x800", "800x800", "1200x800", "double1200"]);
    setInput("#winCount", g("wc"));
    setSelect("#winSide", g("wn"));
    st.winCenter = (bp.wp !== undefined && bp.wp !== null) ? +bp.wp : null;

    setInput("#mod", g("mod")); setInput("#joint", g("jt"));
    setSelect("#ceilDir", g("ct")); setSelect("#lenSplit", g("ls"));
    /* 천장 마블 두께 옵션(특수 현장용 · 선택 시만) — [BP].cm (45x2 기본 / 60x1 / 45x1) */
    setSeg("#ceilMarble", "ceilMarble", g("cm"), ["45x2", "60x1", "45x1"]);
    setSeg("#lineFace", "lineFace", g("lf"), ["back", "left", "right"]);
    setSeg("#lightMode", "lightMode", g("lm"), ["cob", "rail", "rail_u"]);
    st.lightManual = bp.lm ? bp.lm : null;
    setSelect("#railSpec", g("rs"));
    setInput("#cobDia", g("cdia")); setInput("#cobInset", g("cins"));

    setSelect("#bbColor", g("bb")); setSelect("#slatColor", g("sl")); setSelect("#floorColor", g("fl"));
    if ($("#moldColor")) { $("#moldColor").value = g("mc", ""); st.moldManual = !!g("mc", ""); }
    setInput("#bbAddr", g("ba", ""));
    setSeg("#bbFlame", "bbFlame", g("bf"), ["non", "flame"]);
    setSeg("#ledTemp", "ledTemp", g("lt"), ["4000", "6500"]);
    setSeg("#projectWin", "projectWin", g("pj"), ["none", "in"]);
    setSeg("#pjSide", "pjSide", g("pjs"), ["left", "right"]);
    setSeg("#pjWind", "pjWind", g("pjv"), ["front", "back", "left", "right"]);
    [["#pjW", "pjw"], ["#pjH", "pjh"], ["#pjBack", "pjb"], ["#pjDist", "pjd"], ["#pjGap", "pjg"]].forEach(function (p) { setInput(p[0], g(p[1])); });

    setSeg("#cornerPos", "cornerPos", g("cp"), ["none", "back-left", "back-right", "front-left", "front-right"]);
    setInput("#cornerW", g("cw")); setInput("#cornerD", g("cdd"));
    var xf = g("xf");
    st.extFaces = (Array.isArray(xf) && xf.length ? xf.slice() : DEFAULTS.xf.slice());
    /* 외부 마감 면 — 면별 세그(#extFaces button[data-v])와 프리셋 칩(#extPresets button[data-ex]) 둘 다 맞춘다 */
    var extSeg = $("#extFaces");
    if (extSeg) extSeg.querySelectorAll("button[data-v]").forEach(function (b2) {
      b2.setAttribute("aria-pressed", String(st.extFaces.indexOf(b2.dataset.v) >= 0));
    });
    var extPre = $("#extPresets");
    if (extPre) {
      extPre.querySelectorAll("button[data-ex]").forEach(function (b2) {
        var list = (b2.dataset.ex || "").split(",").filter(Boolean).sort();
        var mine = st.extFaces.slice().sort();
        var on = list.length === mine.length && list.every(function (k, i) { return k === mine[i]; });
        b2.setAttribute("aria-pressed", String(on));
      });
    }

    var ro = !!g("ro"); var roEl = $("#roomOn");
    if (roEl) { roEl.checked = ro; var rf = $("#roomFields"); if (rf) rf.style.display = ro ? "" : "none"; }
    setInput("#roomW", g("rw")); setInput("#roomD", g("rd")); setInput("#roomDoorW", g("rdl"));
    setSeg("#roomDoorWall", "roomDoorWall", g("rdw"), ["top", "bottom", "left", "right"]);
    setSeg("#roomDoorPos", "roomDoorPos", g("rdp"), ["left", "center", "right"]);
    setSeg("#boothDir", "boothDir", g("bd"), ["down", "up", "left", "right"]);
    setInput("#boothClear", g("bc"));
    setSelect("#boothAnchor", g("ba2"));
    var fsEl = $("#fieldSteps"); if (fsEl) fsEl.checked = !!g("fs");

    b.render();
  }

  /* ---------- 목록 · UI ---------- */
  /* 신규 설치 구분 — admin.html · care-admin.html 의 isNewBooth 와 같은 기준(브랜드 앞 [신규부스]) */
  function isNewBoothQuote(r) { return String((r && r.brand) || "").indexOf("[신규부스]") === 0; }
  function recName(r) { return String(r.customer_name || "").trim() || "(이름 없음)"; }
  function recDims(r) {
    var bp = parseBP(r.memo) || {};
    var w = bp.w !== undefined ? bp.w : (r.width_mm || "?"), d = bp.d !== undefined ? bp.d : (r.depth_mm || "?"), h = bp.h !== undefined ? bp.h : (r.height_mm || "?");
    return w + "×" + d + "×" + h;
  }
  function recDay(r) { var s = String(r.created_at || ""); return s ? s.slice(5, 10).replace("-", "/") : ""; }
  function recBadge(r) {
    var bp = parseBP(r.memo);
    if (!bp) return "";
    if (bp.st === "final") return " ✅확정";
    if (bp.st === "draft") return " 💾대기";
    return " 📐도면";
  }
  function optionLabel(r) {
    return recName(r) + " · " + recDims(r) + (recDay(r) ? " · " + recDay(r) : "") + recBadge(r);
  }
  function filteredList() {
    var kw = String(($("#bpSyncSearch") || {}).value || "").trim().toLowerCase();
    return state.list.filter(function (r) {
      if (state.mode === "new" && !isNewBoothQuote(r)) return false;
      if (!kw) return true;
      var hay = (recName(r) + " " + (r.from_region || "") + " " + (r.booth_type || "") + " " + (r.memo || "")).toLowerCase();
      return hay.indexOf(kw) >= 0;
    });
  }
  function paintCount(list) {
    if (state.cur || !state.list.length) return;
    var all = state.list.length, nNew = 0;
    state.list.forEach(function (r) { if (isNewBoothQuote(r)) nNew++; });
    var nOld = all - nNew;
    setStatus(state.mode === "new"
      ? "상담 고객 신규 설치 " + list.length + "명 · 이전설치 " + nOld + "명 숨김"
      : "상담 고객 전체 " + list.length + "명 (신규 " + nNew + " · 이전설치 " + nOld + ")", "");
  }
  function populate() {
    var sel = $("#bpSyncPick"); if (!sel) return;
    var keep = sel.value;
    var list = filteredList();
    sel.innerHTML = "";
    var ph = document.createElement("option");
    ph.value = ""; ph.textContent = list.length ? ("— 고객 선택 (검색 " + list.length + "명) —") : "— 검색 결과 없음 —";
    sel.appendChild(ph);
    list.forEach(function (r) {
      var o = document.createElement("option");
      o.value = String(r.id); o.textContent = optionLabel(r);
      sel.appendChild(o);
    });
    if (keep && list.some(function (r) { return String(r.id) === keep; })) sel.value = keep;
    var loadBtn = $("#bpSyncLoad");
    if (loadBtn) loadBtn.disabled = !sel.value;
    paintCount(list);
  }
  function setMode(mode) {
    state.mode = (mode === "all") ? "all" : "new";
    var seg = $("#bpSyncMode");
    if (seg) seg.querySelectorAll("button[data-mode]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.dataset.mode === state.mode));
    });
    populate();
  }
  /* 상단 고정 바의 💾 저장 — 상태 문구는 상단 바에 남긴다 */
  function topState(text, warn) {
    var el = $("#bpTopSaveState"); if (!el) return;
    el.textContent = text || "";
    el.className = "tb-save-state" + (warn ? " warn" : "");
    el.hidden = !text;
  }
  function topSaveClick() {
    if (!state.cur) {
      var bar = $("#bpSync");
      if (bar && bar.scrollIntoView) try { bar.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) {}
      var pick = $("#bpSyncPick") || $("#bpSyncSearch");
      if (pick && pick.focus) setTimeout(function () { try { pick.focus(); } catch (e) {} }, 250);
      var msg = "고객을 먼저 선택하면 고객 도면으로 저장됩니다";
      setStatus(msg, "warn");
      topState(msg, true);
      if (window.__bpToast) window.__bpToast(msg);
      return;
    }
    doSave("draft");
  }
  function setStatus(text, cls) {
    var el = $("#bpSyncStatus"); if (!el) return;
    el.textContent = text || "";
    el.className = "bs-status" + (cls ? " " + cls : "");
  }
  function paintCur() {
    var curEl = $("#bpSyncCur");
    var r = state.cur;
    var draftBtn = $("#bpSyncDraft"), finalBtn = $("#bpSyncFinal");
    if (!r) {
      if (curEl) curEl.textContent = "불러온 고객 없음";
      if (draftBtn) draftBtn.disabled = true;
      if (finalBtn) finalBtn.disabled = true;
      setStatus("", "");
      return;
    }
    if (curEl) curEl.textContent = "불러온 고객: " + recName(r) + " (" + recDims(r) + ")";
    var bp = parseBP(r.memo);
    if (bp && bp.st === "final") setStatus("✅ 확정 반영 " + (ymdhm(bp.at) || ""), "on");
    else if (bp && bp.st === "draft") setStatus("💾 반영 대기(임시) " + (ymdhm(bp.at) || ""), "");
    else setStatus("도면 기록 없음 — 저장하면 [BP] 태그가 생깁니다", "");
    topState(bp && bp.at ? ((bp.st === "final" ? "확정 반영됨" : "저장됨") + " (" + hhmm(bp.at) + ")") : "", false);
    if (draftBtn) draftBtn.disabled = !!state.busy;
    if (finalBtn) finalBtn.disabled = !!state.busy;
  }

  function loadList() {
    if (state.loading) return;
    state.loading = true;
    var sel = $("#bpSyncPick");
    if (sel) sel.innerHTML = '<option value="">불러오는 중…</option>';
    rpc("list").then(function (res) {
      state.loading = false;
      var q = (res && Array.isArray(res.quotes)) ? res.quotes.slice() : [];
      q.sort(function (a, b) { return String(b.created_at || "").localeCompare(String(a.created_at || "")); });
      state.list = q;
      populate();
    }).catch(function (err) {
      state.loading = false;
      if (sel) sel.innerHTML = '<option value="">목록을 불러오지 못했습니다</option>';
      setStatus("⚠ " + ((err && err.message) || "고객 목록을 불러오지 못했습니다"), "warn");
    });
  }

  function doLoad() {
    var sel = $("#bpSyncPick");
    var id = sel ? String(sel.value || "") : "";
    var rec = state.list.filter(function (r) { return String(r.id) === id; })[0];
    if (!rec) { setStatus("고객을 먼저 선택하세요", "warn"); return; }
    try {
      applyRecord(rec);
    } catch (err) {
      setStatus("⚠ 불러오기 실패: " + ((err && err.message) || err), "warn");
      return;
    }
    state.cur = rec;
    paintCur();
    var b = beo(), m = b && b.model;
    if (m) {
      var bpNow = parseBP(rec.memo);
      var kindTxt = bpNow ? (bpNow.st === "final" ? "확정본" : (bpNow.st === "draft" ? "반영 대기(임시)" : "도면 불러옴")) : "치수·문 폭으로 도면 생성";
      setStatus("📐 " + kindTxt + " · W" + m.W + "×D" + m.D + "×H" + m.H + (m.delta > 0 ? " · 절단 Δ" + m.delta : ""), "on");
    }
  }

  function doSave(kind) {
    var r = state.cur;
    if (!r || state.busy) return;
    var b = beo(), m = b && b.model;
    if (!m) return;
    var snap = snapshot();
    if (!snap) return;
    snap.st = kind; snap.at = isoNow(); snap.by = "blueprint";
    var tagLine = BP_TAG + JSON.stringify(snap) + "]";
    var memo = doorWidthText(String(r.memo || ""), String(nominalDoorW(m.dw)));
    memo = withBPTag(memo, tagLine);
    if (memo.length > MEMO_MAX) {
      alert("메모가 " + MEMO_MAX + "자를 넘어 저장할 수 없습니다 (" + memo.length + "자). 고객 메모를 줄인 뒤 다시 시도하세요.");
      return;
    }
    var sideKr = (m.sideName && m.sideName[m.doorSide]) || m.doorSide;
    var hingeKr = m.doorHinge === "left" ? "좌경첩" : "우경첩";
    var who = recName(r);
    var summary = "고객: " + who + "\n규격: " + m.W + " × " + m.D + " × " + m.H + " ㎜"
      + (m.delta > 0 ? " (Δ" + m.delta + " 절단 → 벽판 " + m.wallTop + " · 아트보드 " + m.artH + ")" : " (표준 · 벽판 2,000 · 아트보드 1,980)")
      + "\n문: " + sideKr + " · " + m.dw + "×" + m.dh + " · " + hingeKr + " · 문 위 여유 " + Math.max(0, m.doorTopGap) + " ㎜"
      + "\n아트보드 2분할: 하단 1,000 + 상단 " + (m.artH - 1000)
      + "\n\n" + (kind === "final"
        ? "✅ 고객 계약에 이 도면을 확정 반영합니다. 관리자·고객 화면의 정본이 됩니다. 계속할까요?"
        : "💾 고객 레코드에 임시 저장(반영 대기)합니다. 계속할까요?");
    if (!window.confirm("[고객 계약 반영] " + summary)) return;

    state.busy = true;
    $("#bpSyncDraft").disabled = true; $("#bpSyncFinal").disabled = true;
    setStatus("저장 중…", "");
    topState("저장 중…", false);
    var payload = { id: r.id, width_mm: m.W, depth_mm: m.D, height_mm: m.H, memo: memo };
    rpc("update", payload).then(function (res) {
      state.busy = false;
      if (res && res.ok === false) throw new Error(res.error || "저장에 실패했습니다");
      r.width_mm = m.W; r.depth_mm = m.D; r.height_mm = m.H; r.memo = memo;
      state.cur = r;
      paintCur();
      populate();
      var btnTxt = kind === "final" ? "✅ 고객 계약에 확정 반영됨" : "💾 반영 대기(임시) 저장됨";
      setStatus(btnTxt + " · " + hhmm(snap.at), "on");
      topState((kind === "final" ? "확정 반영됨" : "저장됨") + " (" + hhmm(snap.at) + ")", false);
      if (window.__bpToast) window.__bpToast(btnTxt); else try { console.log(btnTxt); } catch (e) {}
    }).catch(function (err) {
      state.busy = false;
      paintCur();
      setStatus("⚠ " + ((err && err.message) || "저장에 실패했습니다"), "warn");
      topState("⚠ 저장 실패", true);
    });
  }

  function boot() {
    var bar = $("#bpSync");
    if (!bar) return;
    bar.hidden = false;
    bar.addEventListener("change", function (e) {
      if (e.target && e.target.id === "bpSyncPick") {
        var btn = $("#bpSyncLoad"); if (btn) btn.disabled = !e.target.value;
      }
    });
    var search = $("#bpSyncSearch");
    if (search) search.addEventListener("input", populate);
    var loadBtn = $("#bpSyncLoad");
    if (loadBtn) loadBtn.addEventListener("click", doLoad);
    var d = $("#bpSyncDraft"); if (d) d.addEventListener("click", function () { doSave("draft"); });
    var f = $("#bpSyncFinal"); if (f) f.addEventListener("click", function () { doSave("final"); });
    var seg = $("#bpSyncMode");
    if (seg) seg.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest ? e.target.closest("button[data-mode]") : null;
      if (btn) setMode(btn.dataset.mode);
    });
    setMode(state.mode);
    /* 상단 고정 바 💾 저장 — 관리자 기본 모드에서만 연다 (?client=1·?embed=1 은 스크립트가 아예 안 돈다) */
    var ts = $("#bpTopSave");
    if (ts) { ts.hidden = false; ts.addEventListener("click", topSaveClick); }
    paintCur();
    loadList();
  }

  /* 게이트 해제(unlock → init → 첫 render) 뒤에 시작한다 */
  function ready() {
    var b = beo();
    return !!(document.body && !document.body.classList.contains("auth-locked") && b && b.model && document.querySelector("#sheets .sheet-wrap"));
  }
  function waitReady() {
    if (ready()) { boot(); return; }
    var obs = new MutationObserver(function () { if (ready()) { obs.disconnect(); boot(); } });
    obs.observe(document.body, { attributes: true, attributeFilter: ["class"], childList: true, subtree: true });
    var tries = 0;
    var iv = setInterval(function () {
      if (ready()) { clearInterval(iv); obs.disconnect(); boot(); }
      else if (++tries > 200) clearInterval(iv);
    }, 250);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", waitReady);
  else waitReady();

  /* 테스트·자동화용 핸들 (읽기 전용 상태 확인 + 스텁 주입 없이 동작) */
  window.__bpSync = {
    parseBP: parseBP, withBPTag: withBPTag, doorWidthFromMemo: doorWidthFromMemo,
    doorWidthText: doorWidthText, nominalDoorW: nominalDoorW, doorDisplayW: doorDisplayW, snapshot: snapshot,
    applyRecord: applyRecord, state: state, isNewBoothQuote: isNewBoothQuote,
    setMode: setMode, topSaveClick: topSaveClick
  };
})();
