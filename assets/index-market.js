
(function(){
  "use strict";

  /* ============================================================
     Supabase 설정 — anon public key만 넣습니다.
     service_role 키는 절대로 이 파일에 넣지 않습니다.
     ============================================================ */
  var SB = {
    url: "https://jbqilpvxdzizumjvzgvm.supabase.co",
    key: "sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce"
  };

  var BRANDS = ["베오방음","드림디자인","조용한청년들","바른방음","쉿방음부스","탐소리큐브","소리지오","닥터방음","기타"];
  /* 부스 유형 — 등록·필터·배지 공통. 저장은 설명 첫 줄 태그 `[부스 유형: X]` 로(운영 DB 스키마 변경 없음 · 09-market-booth-type.sql 적용 후에는 booth_type 컬럼 우선) */
  var BOOTH_TYPES = ["싱글","슈퍼싱글","슈퍼싱글 플러스","더블","기타"];
  /* 동급 베오방음 신규 시작가 — index.html 라인업(#lineup)에 공개된 정가(VAT 포함)만 사용. 이전설치비는 별도·현장 조건별 변동 */
  var BOOTH_REF = {
    "싱글":            { price: 3100000, base: "1,500 × 1,800", spec: "ss",     label: "베오방음 최소 등급(슈퍼싱글) 신규" },
    "슈퍼싱글":        { price: 3100000, base: "1,500 × 1,800", spec: "ss",     label: "동급 베오방음 신규" },
    "슈퍼싱글 플러스": { price: 4800000, base: "2,000 × 2,000", spec: "ssp",    label: "동급 베오방음 플러스 신규" },
    "더블":            { price: 7500000, base: "2,200 × 2,400", spec: "double", label: "동급 베오방음 더블 신규" }
  };
  /* 설명 첫머리 구조화 태그(2026-12-27 · feat/market-form-split) — 운영 DB 컬럼 변경 없이 description 머리에 한 줄씩 저장.
     [부스 유형: X] → [설치시기: ..] → [판매사유: ..] → [내부크기: ..] → [옵션: a, b] → [옵션메모: ..] → 판매자 한마디 원문.
     모르는 [ ] 줄은 본문으로 그대로 둔다(기존 자유 서술형 매물 100% 호환). */
  var OPTION_CHIPS = ["에어컨 포함", "유리 시창 문", "천장 조명", "콘센트", "환풍기", "바닥 마감"];
  var REASON_CHIPS = ["이사", "기변", "공간 정리"];
  var DESC_TAG_DEFS = [
    ["type",    /^\[\s*(?:부스\s*)?유형\s*[:：]\s*([^\]\n]{1,30})\]\s*$/],
    ["when",    /^\[\s*(?:설치|구매)\s*시기\s*[:：]\s*([^\]\n]{1,40})\]\s*$/],
    ["reason",  /^\[\s*판매\s*사유\s*[:：]\s*([^\]\n]{1,40})\]\s*$/],
    ["inner",   /^\[\s*내부\s*크기\s*[:：]\s*([^\]\n]{1,60})\]\s*$/],
    ["options", /^\[\s*옵션\s*[:：]\s*([^\]\n]{1,240})\]\s*$/],
    ["optnote", /^\[\s*옵션\s*(?:메모|참고)\s*[:：]\s*([^\]\n]{1,80})\]\s*$/]
  ];
  var SIDO = ["서울","경기","인천","부산","대구","광주","대전","울산","세종","강원","충북","충남","전북","전남","경북","경남","제주"];
  var LABEL = {active:"판매중", reserved:"예약중", sold:"거래완료", pending:"검수 대기", hidden:"숨김"};
  var ADMIN_KEY_STORE = "beo_market_admin_key";

  var state = { all: [], tab: "pending", adminKey: "", admin: null, cur: null, curIdx: 0, picked: [] };
  /* 판매자 본인 관리(B안) 세션 — 페이지 메모리에만 둔다(저장소에 PIN 저장 안 함) */
  var mks = { auth: null, listings: [], pinPhone: "", busy: false, lockTimer: null, chatRooms: null };
  var sbReady = /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(SB.url) && SB.key.indexOf("__") !== 0;

  /* ---------- utils ---------- */
  function $(id){ return document.getElementById(id); }
  function esc(v){ return String(v == null ? "" : v).replace(/[&<>"']/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function won(p){
    p = Number(p) || 0;
    if (p <= 0) return "가격 협의";
    if (p % 10000 === 0) return (p / 10000).toLocaleString("ko-KR") + "만원";
    return p.toLocaleString("ko-KR") + "원";
  }
  function spec(l){
    var d = [l.width_mm, l.depth_mm, l.height_mm].map(function(v){ return v ? Number(v).toLocaleString("ko-KR") : "?"; });
    return d[0] + " × " + d[1] + " × " + d[2];
  }
  function shortDate(s){
    if (!s) return "";
    var d = new Date(s);
    if (isNaN(d.getTime())) return "";
    return d.getFullYear() + "." + String(d.getMonth()+1).padStart(2,"0") + "." + String(d.getDate()).padStart(2,"0");
  }
  function place(l){
    return [l.region, l.region_detail].filter(Boolean).join(" ");
  }
  function floorLine(l){
    var bits = [];
    if (l.floor_info) bits.push(l.floor_info);
    if (l.elevator) bits.push("엘리베이터 있음");
    return bits.join(" · ");
  }
  function uid(){
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function(c){
      var r = Math.random()*16|0, v = c === "x" ? r : (r&0x3|0x8);
      return v.toString(16);
    });
  }
  function digitsOnly(v){ return String(v == null ? "" : v).replace(/[^0-9]/g, ""); }

  /* ---------- 부스 유형 도우미 (2026-12-27) ---------- */
  function normBoothType(v){
    var s = String(v == null ? "" : v).replace(/\s+/g, " ").trim();
    if (!s) return "";
    var k = s.replace(/\s+/g, "").toLowerCase();
    if (k === "싱글" || k === "single") return "싱글";
    if (k === "슈퍼싱글" || k === "supersingle" || k === "ss") return "슈퍼싱글";
    if (k === "슈퍼싱글플러스" || k === "슈퍼싱글+" || k === "슈퍼싱글plus" || k === "supersingleplus" || k === "ssp" || k === "ss+") return "슈퍼싱글 플러스";
    if (k === "더블" || k === "double" || k === "db") return "더블";
    if (k === "기타" || k === "other" || k === "etc") return "기타";
    return "";
  }
  function cleanTagVal(v){
    return String(v == null ? "" : v).replace(/[\r\n]+/g, " ").replace(/[\[\]]/g, "").replace(/\s+/g, " ").trim();
  }
  function splitOptionList(v){
    return String(v == null ? "" : v).split(/\s*,\s*/).map(cleanTagVal).filter(Boolean);
  }
  /* 설명 파싱 — 첫머리 구조화 태그만 걷어내고 나머지는 판매자 한마디 원문(body) 그대로 */
  function parseDesc(desc){
    var rest = String(desc == null ? "" : desc).replace(/\r\n?/g, "\n");
    var out = { type: "", when: "", reason: "", inner: "", options: [], optnote: "", body: "" };
    var guard = 0;
    while (rest && guard++ < 12) {
      var nl = rest.indexOf("\n");
      var line = nl >= 0 ? rest.slice(0, nl) : rest;
      var hit = false;
      for (var i = 0; i < DESC_TAG_DEFS.length; i++) {
        var k = DESC_TAG_DEFS[i][0], m = line.match(DESC_TAG_DEFS[i][1]);
        if (!m) continue;
        var val = cleanTagVal(m[1]);
        if (!val) continue;
        if (k === "type") { if (out.type) continue; out.type = normBoothType(val) || val; }
        else if (k === "options") { if (out.options.length) continue; out.options = splitOptionList(val); }
        else { if (out[k]) continue; out[k] = val; }
        rest = nl >= 0 ? rest.slice(nl + 1) : "";
        hit = true;
        break;
      }
      if (!hit) break;
    }
    out.body = rest.replace(/^\n+/, "").replace(/\s+$/, "");
    return out;
  }
  /* 구조화 태그 직렬화 — 순서는 항상 [부스 유형] → [설치시기] → [판매사유] → [내부크기] → [옵션] → [옵션메모] → 한마디 */
  function buildDesc(o){
    o = o || {};
    var lines = [];
    var t = normBoothType(o.type);
    var when = cleanTagVal(o.when), reason = cleanTagVal(o.reason), inner = cleanTagVal(o.inner), note = cleanTagVal(o.optnote);
    var opts = (o.options || []).map(cleanTagVal).filter(Boolean);
    if (t) lines.push("[부스 유형: " + t + "]");
    if (when) lines.push("[설치시기: " + when + "]");
    if (reason) lines.push("[판매사유: " + reason + "]");
    if (inner) lines.push("[내부크기: " + inner + "]");
    if (opts.length) lines.push("[옵션: " + opts.join(", ") + "]");
    if (note) lines.push("[옵션메모: " + note + "]");
    var body = String(o.body == null ? "" : o.body).replace(/\r\n?/g, "\n").trim();
    if (body) lines.push(body);
    return lines.join("\n");
  }
  /* 설명 첫 줄 저장 태그 분리 — 본문에는 태그 원문이 보이지 않는다 (구 함수 이름 유지) */
  function splitBoothTag(desc){
    var p = parseDesc(desc);
    return { type: p.type, body: p.body };
  }
  function withBoothTag(desc, type){
    var p = parseDesc(desc);
    p.type = type;
    return buildDesc(p);
  }
  /* ---------- 등록·수정 폼 구조화 칸 도우미 (2026-12-27) ---------- */
  function chipBtnHTML(attr, pfx, val, label, on, ghost){
    return '<button type="button" class="mk-chip' + (ghost ? " mk-chip-ghost" : "") + '" ' + attr + '="' + esc(pfx) + '" data-val="' + esc(val) + '" aria-pressed="' + (on ? "true" : "false") + '">' + esc(label) + '</button>';
  }
  function reasonChipsHTML(pfx, cur){
    var c = String(cur || "").trim();
    return '<div class="mk-chips" role="group" aria-label="판매 사유 빠른 선택">'
      + REASON_CHIPS.map(function(v){ return chipBtnHTML("data-mkreason", pfx, v, v, c === v, false); }).join("")
      + chipBtnHTML("data-mkreason", pfx, "__custom", "직접 입력", !!c && REASON_CHIPS.indexOf(c) < 0, true)
      + '</div>';
  }
  function optionChipsHTML(pfx, sel){
    var s = sel || [];
    return '<div class="mk-chips" role="group" aria-label="옵션 선택">'
      + OPTION_CHIPS.map(function(v){ return chipBtnHTML("data-mkopt", pfx, v, v, s.indexOf(v) >= 0, false); }).join("")
      + '</div>';
  }
  /* 내부 크기 자유 입력 정리 — 1800x1800x2100 처럼 적으면 1,800 × 1,800 × 2,100 mm 로. '약 2평' 같은 문장은 그대로 */
  function fmtInnerSize(v){
    var s = String(v == null ? "" : v).replace(/\s+/g, " ").trim();
    if (!s) return "";
    var t = s.replace(/(\d),(?=\d{3}\b)/g, "$1");
    var m = t.match(/^(\d{2,4})\s*[x×*X,/]\s*(\d{2,4})\s*[x×*X,/]\s*(\d{2,4})\s*(?:mm)?$/i);
    if (!m) return s;
    return Number(m[1]).toLocaleString("ko-KR") + " × " + Number(m[2]).toLocaleString("ko-KR") + " × " + Number(m[3]).toLocaleString("ko-KR") + " mm";
  }
  function syncReasonChips(pfx){
    var inp = $(pfx + "-reason");
    if (!inp) return;
    var c = String(inp.value || "").trim();
    Array.prototype.forEach.call(document.querySelectorAll('[data-mkreason="' + pfx + '"]'), function(b){
      var v = b.getAttribute("data-val");
      var on = v === "__custom" ? (!!c && REASON_CHIPS.indexOf(c) < 0) : (c === v);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function structChipClick(t){
    if (!t || !t.closest) return false;
    var rb = t.closest("[data-mkreason]");
    if (rb) {
      var pfx = rb.getAttribute("data-mkreason"), val = rb.getAttribute("data-val");
      var inp = $(pfx + "-reason");
      if (inp) {
        if (val === "__custom") {
          if (REASON_CHIPS.indexOf(String(inp.value || "").trim()) >= 0) inp.value = "";
          try { inp.focus(); } catch (e) {}
        } else {
          inp.value = val;
        }
      }
      syncReasonChips(pfx);
      return true;
    }
    var ob = t.closest("[data-mkopt]");
    if (ob) {
      ob.setAttribute("aria-pressed", ob.getAttribute("aria-pressed") === "true" ? "false" : "true");
      return true;
    }
    return false;
  }
  function readStructFields(pfx){
    function val(suf){ var el = $(pfx + "-" + suf); return el ? String(el.value || "").trim() : ""; }
    var opts = Array.prototype.map.call(document.querySelectorAll('[data-mkopt="' + pfx + '"][aria-pressed="true"]'), function(b){ return b.getAttribute("data-val"); })
      .filter(function(v){ return OPTION_CHIPS.indexOf(v) >= 0; });
    return { when: val("when"), reason: val("reason"), inner: fmtInnerSize(val("inner")), options: opts, optnote: val("optnote") };
  }
  /* 기존 매물 추론 — 제목·설명의 단어만 본다. '이중문/이중창/이중부스' 같은 구조 표현은 더블로 보지 않는다. */
  function inferBoothType(l){
    var txt = String((l && l.title) || "") + " " + splitBoothTag(l && l.description).body;
    var t = txt.toLowerCase().replace(/\s+/g, "");
    if (/슈퍼싱글플러스|슈퍼싱글\+|슈퍼싱글plus|supersingleplus/.test(t)) return "슈퍼싱글 플러스";
    if (/슈퍼싱글|supersingle/.test(t)) return "슈퍼싱글";
    if (/싱글/.test(t.replace(/슈퍼싱글/g, ""))) return "싱글";
    if (/더블|double/.test(t)) return "더블";
    return "";
  }
  /* 저장값(컬럼 → 설명 태그) 우선, 없으면 추론. 모르면 빈 문자열 */
  function explicitBoothType(l){
    if (!l) return "";
    var col = normBoothType(l.booth_type);
    if (col) return col;
    var tag = splitBoothTag(l.description).type;
    return (tag && BOOTH_TYPES.indexOf(tag) >= 0) ? tag : "";
  }
  function boothTypeOf(l){
    return explicitBoothType(l) || inferBoothType(l);
  }
  function boothTypeBadge(l){
    var bt = boothTypeOf(l);
    return bt ? '<span class="mk-type">' + esc(bt) + '</span>' : '';
  }
  function typeOptionsHTML(sel){
    var cur = normBoothType(sel);
    return '<option value="">선택 안 함</option>' + BOOTH_TYPES.map(function(v){
      return '<option value="' + esc(v) + '"' + (v === cur ? ' selected' : '') + '>' + esc(v) + '</option>';
    }).join("");
  }
  function refStartTxt(r){ return (r.price / 10000) + "만 원"; }
  /* 상세 모달 — 희망가 아래 참고 박스 (확정 금액·보장 아님 · 현장 조건 변동 명시) */
  function refBoxHTML(l){
    var bt = boothTypeOf(l);
    var r = BOOTH_REF[bt] || null;
    var price = Number(l.price) || 0;
    var brand = l.brand || "";
    var third = brand && brand !== "베오방음";
    var html = '<div class="mk-ref" role="note" aria-label="신규 제작가 참고">'
      + '<span class="mk-ref-k">참고</span>';
    if (r) {
      html += '<p class="mk-ref-main">' + esc(r.label + " " + refStartTxt(r) + "부터") + ' <small>(' + esc("부가세 포함 · " + r.base + " 기준") + ')</small></p>'
        + '<p class="mk-ref-sub">해체·운반·재설치 비용 별도 · 거리·층수·사다리차 등 현장 조건에 따라 변동</p>';
      if (third) html += '<p class="mk-ref-diff">타사 브랜드 매물 — 베오방음 신규 시작가 기준으로 비교한 참고 금액입니다.</p>';
      if (price > 0 && price < r.price) {
        var gap = Math.round((r.price - price) / 10000);
        if (gap >= 1) html += '<p class="mk-ref-diff">신규 시작가 대비 매물가 약 ' + gap + '만 원 차이 · 이전설치비 제외' + (third ? ' (베오방음 신규 시작가 기준)' : '') + '</p>';
      }
    } else {
      html += '<p class="mk-ref-sub">해체·운반·재설치 비용 별도 · 거리·층수·사다리차 등 현장 조건에 따라 변동</p>';
    }
    var q = r ? "quote.html?spec=" + r.spec : "quote.html";
    html += '<p class="mk-ref-links"><a href="' + q + '">신규 제작 견적 보기</a><a href="relocation.html">이전설치 견적 문의</a></p>'
      + '</div>';
    return html;
  }
  function typeRefInline(t){
    var r = BOOTH_REF[normBoothType(t)];
    if (!r) return "";
    return "참고 · " + r.label + " " + refStartTxt(r) + "부터 (부가세 포함 · " + r.base + " 기준)";
  }
  function normPhone(v){
    var d = digitsOnly(v);
    if (d.indexOf("82") === 0 && d.length >= 11) d = "0" + d.slice(2);
    return d;
  }
  function fmtPhone(v){
    var d = normPhone(v).slice(0, 11);
    if (d.length < 4) return d;
    if (d.length < 8) return d.slice(0, 3) + "-" + d.slice(3);
    if (d.length < 11) return d.slice(0, 3) + "-" + d.slice(3, d.length - 4) + "-" + d.slice(d.length - 4);
    return d.slice(0, 3) + "-" + d.slice(3, 7) + "-" + d.slice(7);
  }
  function wonFull(p){ return Number(p) > 0 ? Number(p).toLocaleString("ko-KR") + "원" : "가격 협의"; }
  function freshAt(l){ return l.last_refreshed_at || l.updated_at || l.created_at || null; }
  function timeAgo(iso){
    if (!iso) return "";
    var t = new Date(iso).getTime();
    if (!t || isNaN(t)) return "";
    var ms = Date.now() - t;
    if (ms < 60000) return "방금";
    var m = Math.floor(ms / 60000);
    if (m < 60) return m + "분 전";
    var h = Math.floor(m / 60);
    if (h < 24) return h + "시간 전";
    var d = Math.floor(h / 24);
    if (d < 14) return d + "일 전";
    return "14일 이상 미갱신";
  }
  function freshText(l){
    var t = timeAgo(freshAt(l));
    if (!t) return "";
    return t === "14일 이상 미갱신" ? t : t + " 갱신";
  }
  function freshClass(l){
    var f = freshAt(l);
    return f && (Date.now() - new Date(f).getTime()) >= 14 * 86400000 ? " stale" : "";
  }
  function bumpOrder(l){
    var a = new Date(l.created_at || 0).getTime() || 0;
    var b = l.last_bumped_at ? new Date(l.last_bumped_at).getTime() : 0;
    return Math.max(a, b || 0);
  }
  function bumpedRecently(l){
    return !!(l.last_bumped_at && (Date.now() - new Date(l.last_bumped_at).getTime()) < 24 * 3600 * 1000);
  }
  function leftText(ms){
    var m = Math.max(0, Math.ceil(ms / 60000));
    if (m >= 60) return Math.floor(m / 60) + "시간 " + (m % 60) + "분";
    return m + "분";
  }
  var toastTimer = null;
  function mkToast(text, kind){
    var el = $("mk-toast");
    if (!el) return;
    el.textContent = text;
    el.className = "mk-toast is-show" + (kind === "err" ? " is-err" : "");
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function(){ el.classList.remove("is-show"); }, 2600);
  }
  function copyPlain(txt, done){
    function fallback(){
      var ta = document.createElement("textarea");
      ta.value = txt; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta);
      if (done) done();
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(function(){ if (done) done(); }, fallback);
    } else fallback();
  }
  function manageLink(tok){ return location.origin + location.pathname + "#manage=" + tok; }
  function shareListing(l){
    var url = location.origin + location.pathname + "#used";
    var data = { title: l.title || "베오방음 중고부스", text: (l.title || "") + " · " + spec(l) + " · " + won(l.price) + " — 베오방음 중고부스", url: url };
    if (navigator.share) {
      navigator.share(data).then(function(){ mkToast("공유 창을 열었어요"); }).catch(function(e){
        if (e && e.name === "AbortError") return;
        copyPlain(url, function(){ mkToast("매물 링크를 복사했어요"); });
      });
    } else {
      copyPlain(url, function(){ mkToast("매물 링크를 복사했어요"); });
    }
  }

  /* ---------- Supabase REST ---------- */
  function api(path, opts){
    opts = opts || {};
    var headers = {"apikey": SB.key, "Authorization": "Bearer " + SB.key};
    if (opts.headers) { for (var k in opts.headers) headers[k] = opts.headers[k]; }
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    return fetch(SB.url + path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body,
      cache: "no-store"
    }).then(function(res){
      return res.text().then(function(t){
        var data = null;
        try { data = t ? JSON.parse(t) : null; } catch (e) { data = null; }
        if (!res.ok) {
          var m = (data && (data.message || data.error || data.hint)) || ("요청이 처리되지 않았습니다. (" + res.status + ")");
          var err = new Error(m);
          err.status = res.status; err.code = (data && data.code) || "";
          throw err;
        }
        return data;
      });
    });
  }
  function rpc(name, body){
    return api("/" + ["rest", "v1", "rpc", name].join("/"), {method: "POST", body: JSON.stringify(body || {})});
  }
  /* 공개 목록 — 운영 DB 에 market_listings_v2 RPC 가 없어(404) 부를 때마다 콘솔 오류가 남으므로
     기본 RPC market_listings 를 바로 부른다. (2026-12-30 · Slot 3-D) */
  function fetchListings(){
    return rpc("market_listings", {});
  }
  /* 2026-12-29 · 응답이 끝내 오지 않아도 '불러오는 중…'에 갇히지 않게 10초 뒤 오류·빈 상태로 전환 */
  var MKT_LOAD_TIMEOUT_MS = 10000;
  function withTimeout(p, ms){
    return new Promise(function(resolve, reject){
      var done = false;
      var t = setTimeout(function(){
        if (done) return; done = true;
        var e = new Error("market listings timeout"); e.code = "TIMEOUT"; reject(e);
      }, ms);
      p.then(function(v){ if (done) return; done = true; clearTimeout(t); resolve(v); },
             function(e){ if (done) return; done = true; clearTimeout(t); reject(e); });
    });
  }

  /* ---------- 목록 ---------- */
  function setLoading(on){
    var el = $("mk-loading");
    if (el) el.hidden = !on;
  }
  function load(){
    if (!sbReady) {
      setLoading(false);
      showEmpty("마켓을 준비하고 있습니다", "매물 등록과 조회 기능을 연결하는 중입니다. 급하시면 아래 전화나 견적 신청 페이지로 바로 접수해 주세요.", true);
      return;
    }
    setLoading(true);
    withTimeout(fetchListings(), MKT_LOAD_TIMEOUT_MS).then(function(rows){
      state.all = Array.isArray(rows) ? rows : [];
      render();
    }).catch(function(e){
      setLoading(false);
      showEmpty("매물을 불러오지 못했습니다", "잠시 후 다시 시도해 주세요. 계속되면 전화나 견적 신청 페이지로 접수해 주시면 바로 확인해 드립니다.", true);
      /* 2026-12-29 · '연결 오류: Failed to fetch' 같은 영문 기술 메시지를 고객 화면에 노출하지 않는다 */
      try { console.warn("[market] 목록 로드 실패", e); } catch (_e) {}
      var sub = $("mk-sub");
      if (sub) sub.textContent = (e && e.code === "TIMEOUT") ? "응답이 늦어 목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요." : "목록을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.";
    }).then(function(){ setLoading(false); });
  }
  function showEmpty(title, text, keepCount){
    var empty = $("mk-empty"), grid = $("mk-grid");
    setLoading(false);
    var mkEl = $("mk-market");
    if (mkEl) mkEl.classList.add("is-zero");
    var t = $("mk-empty-title"), p = $("mk-empty-text");
    if (t) t.textContent = title;
    if (p) p.textContent = text;
    if (grid) { grid.hidden = true; grid.innerHTML = ""; }
    if (empty) empty.hidden = false;
    if (!keepCount) {
      var total = $("mk-total");
      if (total) total.textContent = "0";
    }
  }
  function render(){
    var list = state.all.slice();
    var f = {
      brand: ($("mk-brand") || {}).value || "",
      type: ($("mk-type") || {}).value || "",
      region: ($("mk-region") || {}).value || "",
      status: ($("mk-status") || {}).value || "",
      sort: ($("mk-sort") || {}).value || "new"
    };
    if (f.brand) list = list.filter(function(l){ return l.brand === f.brand; });
    if (f.type) list = list.filter(function(l){ return boothTypeOf(l) === f.type; });
    if (f.region) list = list.filter(function(l){ return String(l.region || "").indexOf(f.region) === 0; });
    if (f.status) list = list.filter(function(l){ return l.status === f.status; });
    if (f.sort === "price_asc") list.sort(function(a,b){ return (a.price||0) - (b.price||0); });
    else if (f.sort === "price_desc") list.sort(function(a,b){ return (b.price||0) - (a.price||0); });
    else list.sort(function(a,b){ return bumpOrder(b) - bumpOrder(a) || (new Date(b.created_at) - new Date(a.created_at)); });

    var mkEl = $("mk-market");
    if (mkEl) mkEl.classList.toggle("is-zero", !state.all.length);

    var total = $("mk-total");
    if (total) total.textContent = String(state.all.length);
    var sub = $("mk-sub");
    if (sub) sub.textContent = state.all.length ? "대표님이 사진과 정보를 확인한 매물만 공개됩니다." : "대표님이 사진과 정보를 확인한 매물만 공개됩니다.";

    if (!state.all.length) {
      showEmpty("아직 공개된 매물이 없습니다", "첫 매물의 주인이 되어 주세요. 사진과 규격·희망가를 올려 주시면 대표님이 확인한 뒤 공개하고, 사는 분이 문의하면 해체·운반·재설치까지 직영 시공팀이 맡습니다.");
      return;
    }
    var grid = $("mk-grid"), empty = $("mk-empty");
    if (!list.length) {
      if (empty) empty.hidden = true;
      if (grid) {
        grid.hidden = false;
        grid.innerHTML = '<p class="mk-empty-line" style="grid-column:1/-1">선택하신 조건에 맞는 매물이 없습니다. 조건을 바꿔 보시거나, 원하시는 규격·예산을 남겨 주시면 들어오는 대로 연락드립니다.</p>';
      }
      return;
    }
    if (empty) empty.hidden = true;
    if (!grid) return;
    grid.hidden = false;
    grid.innerHTML = list.map(cardHTML).join("");
  }
  function cardHTML(l){
    var photos = Array.isArray(l.photos) ? l.photos : [];
    var thumb = photos.length
      ? '<img fetchpriority="low" src="' + esc(photos[0]) + '" alt="' + esc(l.title) + ' 사진" loading="lazy" decoding="async">'
      : '<span class="mk-ph">사진 준비 중</span>';
    var cls = l.status === "reserved" ? "reserved" : (l.status === "sold" ? "sold" : "active");
    var prev = (Number(l.previous_price) > Number(l.price) && Number(l.price) > 0)
      ? '<span class="mk-prev">' + esc(won(l.previous_price)) + '</span>' : '';
    var bump = bumpedRecently(l) ? '<span class="mk-bump" aria-label="끌어올린 매물">↑ 끌올</span>' : '';
    var when = freshText(l);
    return '<article class="mk-card">'
      + '<button type="button" class="mk-card-btn" data-id="' + esc(l.id) + '" aria-label="' + esc(l.title) + ' 상세 보기">'
        + '<div class="mk-thumb">' + thumb + '<span class="mk-badge ' + cls + '">' + esc(LABEL[l.status] || l.status) + '</span>' + bump + '</div>'
        + '<div class="mk-body">'
          + '<div class="mk-meta">' + boothTypeBadge(l) + '<span>' + esc(l.brand || "기타") + '</span><span class="dotsep"></span><span class="loc">' + esc(place(l)) + '</span></div>'
          + '<b class="mk-title">' + esc(l.title) + '</b>'
          + '<span class="mk-spec">' + esc(spec(l)) + (floorLine(l) ? ' · ' + esc(floorLine(l)) : '') + '</span>'
          + '<div class="mk-pricerow">' + prev + '<b class="mk-price">' + esc(won(l.price)) + '</b></div>'
          + (when ? '<span class="mk-when' + freshClass(l) + '">' + esc(when) + '</span>' : '')
        + '</div>'
      + '</button>'
    + '</article>';
  }

  /* ---------- 모달 ---------- */
  var modal = $("mk-modal");
  var modalReturnFocus = null;   /* #4385 — 닫을 때 포커스를 돌려줄 요소(새로 열 때 기억) */
  function openModal(title, desc, html){
    if (!modal) return;
    if (modal.hidden) modalReturnFocus = document.activeElement;
    $("mk-modal-title").textContent = title;
    $("mk-modal-desc").textContent = desc || "";
    $("mk-modal-desc").hidden = !desc;
    $("mk-modal-body").innerHTML = html;
    modal.hidden = false;
    document.documentElement.classList.add("mk-open");
    void modal.offsetWidth;
    modal.classList.add("is-open");
    /* #4385 — 상세 모달에서 '판매자와 채팅하기'로 내용을 갈아끼울 때 이전 스크롤이 남아 첫 칸(닉네임)이 숨던 문제 */
    var sheet = modal.querySelector(".mk-sheet"), head = modal.querySelector(".mk-sheet-head");
    if (sheet) sheet.scrollTop = 0;
    if (sheet && head) sheet.style.setProperty("--mk-head-h", Math.round(head.getBoundingClientRect().height) + "px");
    var t = $("mk-modal-title");
    if (t) { try { t.focus({preventScroll:true}); } catch (e) { t.focus(); } }
  }
  function closeModal(){
    if (!modal || modal.hidden) return;
    clearLockTimer();
    modal.classList.remove("is-open");
    document.documentElement.classList.remove("mk-open");
    setTimeout(function(){
      if (!modal.classList.contains("is-open")) {
        modal.hidden = true;
        $("mk-modal-body").innerHTML = "";
        /* #4385 — 닫으면 모달을 연 요소(매물 카드 등)로 포커스 복귀. 다른 모달·채팅 오버레이가 열려 있으면 건너뛴다 */
        var back = modalReturnFocus; modalReturnFocus = null;
        if (back && document.contains(back) && back.focus && !document.documentElement.classList.contains("mk-open")) {
          try { back.focus({preventScroll:true}); } catch (e) { try { back.focus(); } catch (e2) {} }
        }
      }
    }, 220);
  }
  if (modal) {
    modal.addEventListener("click", function(e){
      if (e.target.closest("[data-mk-close]")) { closeModal(); }
    });
    document.addEventListener("keydown", function(e){
      if (e.key === "Escape" && !modal.hidden) { closeModal(); }
      if (e.key === "Tab" && !modal.hidden) {
        /* 포커스 트랩 — 시트 안에서만 초점이 돌게 */
        var f = modal.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),textarea:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])');
        var vis = Array.prototype.filter.call(f, function(el){ return el.offsetParent !== null || el === document.activeElement; });
        if (!vis.length) return;
        var first = vis[0], last = vis[vis.length - 1];
        var onTitle = document.activeElement && document.activeElement.id === "mk-modal-title";
        if (e.shiftKey && (document.activeElement === first || onTitle || !modal.contains(document.activeElement))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && (document.activeElement === last || !modal.contains(document.activeElement))) { e.preventDefault(); first.focus(); }
      }
    });
    /* 모바일 바텀시트 — 맨 위에서 아래로 끌면 닫힌다 */
    (function(){
      var sheet = modal.querySelector(".mk-sheet");
      if (!sheet) return;
      var sy = 0, dy = 0, drag = false;
      sheet.addEventListener("touchstart", function(e){
        if (window.innerWidth > 640 || sheet.scrollTop > 0) return;
        sy = e.touches[0].clientY; dy = 0; drag = true;
        sheet.style.transition = "none";
      }, { passive: true });
      sheet.addEventListener("touchmove", function(e){
        if (!drag) return;
        dy = e.touches[0].clientY - sy;
        if (dy > 0 && sheet.scrollTop <= 0) sheet.style.transform = "translateY(" + Math.min(dy, 240) + "px)";
      }, { passive: true });
      sheet.addEventListener("touchend", function(){
        if (!drag) return;
        drag = false;
        sheet.style.transition = "";
        sheet.style.transform = "";
        if (dy > 90) closeModal();
      });
    })();
  }

  /* ---------- 사진 ---------- */
  function compress(file){
    return new Promise(function(resolve, reject){
      var url = URL.createObjectURL(file);
      var img = new Image();
      img.onload = function(){
        try {
          var MAX = 1600, w = img.naturalWidth, h = img.naturalHeight;
          var s = Math.min(1, MAX / Math.max(w, h));
          var cv = document.createElement("canvas");
          cv.width = Math.max(1, Math.round(w * s));
          cv.height = Math.max(1, Math.round(h * s));
          var ctx = cv.getContext("2d");
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, cv.width, cv.height);
          ctx.drawImage(img, 0, 0, cv.width, cv.height);
          cv.toBlob(function(blob){
            URL.revokeObjectURL(url);
            blob ? resolve(blob) : reject(new Error("사진 변환에 실패했습니다."));
          }, "image/jpeg", 0.84);
        } catch (err) { URL.revokeObjectURL(url); reject(err); }
      };
      img.onerror = function(){ URL.revokeObjectURL(url); reject(new Error("사진을 읽지 못했습니다.")); };
      img.src = url;
    });
  }
  function uploadPhoto(blob){
    var path = "listings/" + new Date().getFullYear() + "/" + uid() + ".jpg";
    return fetch(SB.url + "/" + ["storage", "v1", "object", "listing-photos"].join("/") + "/" + path, {
      method: "POST",
      headers: {
        "apikey": SB.key,
        "Authorization": "Bearer " + SB.key,
        "Content-Type": "image/jpeg",
        "x-upsert": "false"
      },
      body: blob
    }).then(function(res){
      if (!res.ok) {
        return res.text().then(function(t){ throw new Error("사진 업로드에 실패했습니다. (" + res.status + ")"); });
      }
      return SB.url + "/" + ["storage", "v1", "object", "public", "listing-photos"].join("/") + "/" + path;
    });
  }

  /* ---------- 등록 ---------- */
  function openRegister(){
    state.picked = [];
    openModal("내 부스 무료 등록", "등록하면 바로 공개되지 않고, 대표님이 사진과 내용을 확인한 뒤 공개됩니다.", registerHTML());
    wireRegister();
  }
  function optionsHTML(arr, sel){
    return arr.map(function(v){ return '<option value="' + esc(v) + '"' + (v === sel ? ' selected' : '') + '>' + esc(v) + '</option>'; }).join("");
  }
  function registerHTML(){
    return '<form class="mk-form" id="rg-form" novalidate>'
      + '<div class="mk-label">사진 <span class="mk-hint">최대 5장 · 대표 사진이 목록에 보입니다 · 휴대폰 사진 그대로 올리시면 됩니다</span>'
        + '<div class="mk-pick" id="rg-pick"></div>'
        + '<input type="file" id="rg-file" accept="image/*" multiple hidden>'
      + '</div>'
      + '<label class="mk-label">매물 제목 <span class="req">*</span><input class="mk-control" id="rg-title" maxlength="60" placeholder="예: 드림디자인 1200×1000 부스 팝니다"></label>'
      + '<div class="mk-row">'
        + '<label class="mk-label">브랜드 <select class="mk-control" id="rg-brand">' + optionsHTML(BRANDS, "드림디자인") + '</select></label>'
        + '<label class="mk-label">부스 유형<select class="mk-control" id="rg-type">' + typeOptionsHTML("") + '</select>'
          + '<span class="mk-hint">목록과 상세에 유형 배지로 보여 드립니다. 잘 모르시면 비워 두셔도 됩니다.</span></label>'
      + '</div>'
      + '<div class="mk-label">외부 규격 <span class="mk-hint">부스 바깥 기준 · 가로 × 세로 × 높이 (mm) · 아시는 대로 적어 주세요</span>'
        + '<div class="mk-row three" style="margin-top:8px">'
          + '<label class="mk-label">가로(mm)<input class="mk-control" id="rg-w" inputmode="numeric" placeholder="1200"></label>'
          + '<label class="mk-label">세로(mm)<input class="mk-control" id="rg-d" inputmode="numeric" placeholder="1000"></label>'
          + '<label class="mk-label">높이(mm)<input class="mk-control" id="rg-h" inputmode="numeric" placeholder="2100"></label>'
        + '</div>'
      + '</div>'
      + '<div class="mk-row">'
        + '<label class="mk-label">내부 크기 <span class="mk-hint">안쪽 실사용 공간 · 모르시면 비워 두세요</span><input class="mk-control" id="rg-inner" maxlength="40" placeholder="예: 1,800 × 1,800 × 2,100 mm · 약 2평"></label>'
        + '<label class="mk-label">설치·구매 시기<input class="mk-control" id="rg-when" maxlength="24" placeholder="예: 2025년 4월"></label>'
      + '</div>'
      + '<div class="mk-label">판매 사유 <span class="mk-hint">가까운 것을 탭하거나 직접 적어 주세요 · 선택 안 해도 됩니다</span>'
        + reasonChipsHTML("rg", "")
        + '<input class="mk-control" id="rg-reason" maxlength="24" placeholder="예: 이사">'
      + '</div>'
      + '<div class="mk-label">에어컨 · 옵션 <span class="mk-hint">해당되는 것만 탭해서 켜 주세요 · 선택 안 해도 됩니다</span>'
        + optionChipsHTML("rg", [])
        + '<input class="mk-control" id="rg-optnote" maxlength="40" placeholder="옵션 참고 (선택) — 예: 에어컨 별도 금액, 선반 포함">'
      + '</div>'
      + '<div class="mk-row">'
        + '<label class="mk-label">지역 <span class="req">*</span><select class="mk-control" id="rg-sido">' + optionsHTML(SIDO, "서울") + '</select></label>'
        + '<label class="mk-label">상세 지역<input class="mk-control" id="rg-detail" maxlength="30" placeholder="예: 강남구 역삼동"></label>'
      + '</div>'
      + '<div class="mk-row">'
        + '<label class="mk-label">층수 · 위치<input class="mk-control" id="rg-floor" maxlength="30" placeholder="예: 3층 사무실"></label>'
        + '<label class="mk-check"><input type="checkbox" id="rg-elev"> 엘리베이터 있음</label>'
      + '</div>'
      + '<div class="mk-row">'
        + '<label class="mk-label">희망가(만원)<input class="mk-control" id="rg-price" inputmode="numeric" placeholder="예: 180 (비우면 가격 협의)">'
          + '<span class="mk-hint">구매자 부담 이전설치비(거리·층수별 변동)를 고려해 책정하시면 거래가 빠릅니다.</span>'
          + '<span class="mk-hint mk-ref-inline" id="rg-type-ref" hidden></span></label>'
        + '<label class="mk-label">판매자 성함 <span class="req">*</span><input class="mk-control" id="rg-name" maxlength="20" placeholder="예: 김민수"></label>'
      + '</div>'
      + '<div class="mk-row">'
        + '<label class="mk-label">연락처 <span class="req">*</span><input class="mk-control" id="rg-contact" inputmode="tel" maxlength="30" placeholder="010-0000-0000">'
          + '<span class="mk-hint">연락처는 대표님만 볼 수 있고 방문자 화면에는 나오지 않습니다.</span></label>'
        + '<div class="mk-label">관리용 비밀번호 (숫자 4자리) <span class="req">*</span>' + pinHTML("rg-pin", "관리용 비밀번호 숫자 4자리", true)
          + '<span class="mk-hint">등록 후 매물 상태·가격을 바꾸거나 내릴 때 쓰는 숫자 4자리예요. 잊어버리면 등록 직후 받는 관리 링크로 다시 들어올 수 있어요.</span></div>'
      + '</div>'
      + '<label class="mk-label">판매자 한마디 <span class="mk-hint">공간 느낌 · 눈에 보이는 하자 · 거래 참고사항을 편하게 적어 주세요 · 비워 두셔도 됩니다</span><textarea class="mk-control" id="rg-desc" maxlength="1800" rows="4" placeholder="예: 조용한 주택가 2층 방에서 1년 사용했어요. 문 닫힘은 잘 되고, 바닥에 작은 스크래치가 있어요."></textarea></label>'
      + '<label class="mk-check" style="padding-top:2px"><input type="checkbox" id="rg-agree"> 매물 정보와 개인정보(성함·연락처) 수집·이용에 동의합니다. <span class="req">*</span></label>'
      + '<p class="mk-hint" style="margin-top:2px">받는 항목·보관 기간은 <a href="privacy.html" target="_blank" rel="noopener" style="color:var(--accent-dark);font-weight:800;text-decoration:underline">개인정보처리방침</a>에서 보실 수 있습니다.</p>'
      + '<p class="mk-msg" id="rg-msg" hidden></p>'
      + '<div class="mk-foot"><button class="btn btn-ink" type="submit" id="rg-submit">등록 신청하기</button>'
        + '<span class="mk-hint" style="text-align:center">등록은 무료입니다. 검수 후 공개되면 문의가 대표님께 바로 전달됩니다.</span></div>'
    + '</form>';
  }
  function wireRegister(){
    renderPick();
    wirePin($("rg-pin"), {});
    var ty = $("rg-type");
    if (ty) ty.addEventListener("change", updateTypeRef);
    updateTypeRef();
    var file = $("rg-file");
    if (file) {
      file.addEventListener("change", function(){
        var files = Array.prototype.slice.call(file.files || []);
        files.forEach(function(f){
          if (state.picked.length >= 5) return;
          state.picked.push({file: f, url: URL.createObjectURL(f)});
        });
        file.value = "";
        renderPick();
      });
    }
    var form = $("rg-form");
    if (form) {
      form.addEventListener("submit", submitRegister);
      form.addEventListener("click", function(e){ if (structChipClick(e.target)) e.preventDefault(); });
      form.addEventListener("input", function(e){ var t = e.target; if (t && t.id === "rg-reason") syncReasonChips("rg"); });
      form.addEventListener("focusout", function(e){ var t = e.target; if (t && t.id === "rg-inner") t.value = fmtInnerSize(t.value); });
    }
  }
  function updateTypeRef(){
    var el = $("rg-type-ref");
    if (!el) return;
    var txt = typeRefInline($("rg-type") ? $("rg-type").value : "");
    el.textContent = txt;
    el.hidden = !txt;
  }
  function renderPick(){
    var box = $("rg-pick");
    if (!box) return;
    var html = state.picked.map(function(p, i){
      return '<figure><img src="' + esc(p.url) + '" alt="첨부 사진 ' + (i+1) + '" loading="lazy" decoding="async"><button type="button" data-remove="' + i + '" aria-label="사진 삭제">×</button></figure>';
    }).join("");
    if (state.picked.length < 5) {
      html += '<button type="button" class="mk-add" id="rg-add"><span style="font-size:var(--fs-5);line-height:1">+</span>사진 추가</button>';
    }
    box.innerHTML = html;
    var add = $("rg-add");
    if (add) add.addEventListener("click", function(){ var f = $("rg-file"); if (f) f.click(); });
    Array.prototype.forEach.call(box.querySelectorAll("[data-remove]"), function(b){
      b.addEventListener("click", function(){
        var i = Number(b.getAttribute("data-remove"));
        var p = state.picked.splice(i, 1)[0];
        if (p && p.url) URL.revokeObjectURL(p.url);
        renderPick();
      });
    });
  }
  function msg(el, text, kind){
    if (!el) return;
    el.textContent = text;
    el.className = "mk-msg " + (kind || "");
    el.hidden = !text;
  }
  function num(v){ var n = Number(String(v || "").replace(/[^0-9]/g, "")); return n > 0 ? n : null; }
  function submitRegister(e){
    e.preventDefault();
    var box = $("rg-msg"), btn = $("rg-submit");
    var title = ($("rg-title").value || "").trim();
    var sid = $("rg-sido").value;
    var detail = ($("rg-detail").value || "").trim();
    var name = ($("rg-name").value || "").trim();
    var contact = ($("rg-contact").value || "").trim();
    var pin = ($("rg-pin").value || "").trim();
    var agree = $("rg-agree").checked;

    if (!title) { msg(box, "매물 제목을 입력해 주세요.", "err"); $("rg-title").focus(); return; }
    if (!name) { msg(box, "판매자 성함을 입력해 주세요.", "err"); $("rg-name").focus(); return; }
    if (contact.replace(/[^0-9]/g, "").length < 8) { msg(box, "연락처를 정확히 입력해 주세요.", "err"); $("rg-contact").focus(); return; }
    if (!/^[0-9]{4}$/.test(pin)) { msg(box, "관리용 비밀번호를 숫자 4자리로 정해 주세요.", "err"); $("rg-pin").focus(); return; }
    if (!agree) { msg(box, "개인정보 수집·이용 동의에 체크해 주세요.", "err"); $("rg-agree").focus(); return; }
    if (!sbReady) { msg(box, "지금은 등록 연결을 준비 중입니다. 전화나 견적 신청 페이지로 접수해 주세요.", "err"); return; }

    var sf = readStructFields("rg");
    var descSaved = buildDesc({
      type: $("rg-type") ? $("rg-type").value : "",
      when: sf.when, reason: sf.reason, inner: sf.inner, options: sf.options, optnote: sf.optnote,
      body: ($("rg-desc").value || "").trim()
    });
    if (descSaved.length > 2000) { msg(box, "판매자 한마디가 너무 길어요. 조금만 줄여 주세요.", "err"); $("rg-desc").focus(); return; }

    btn.disabled = true;
    btn.textContent = "등록 중…";
    var photos = [];
    var chain = Promise.resolve();
    state.picked.forEach(function(p, i){
      chain = chain.then(function(){
        msg(box, "사진 업로드 중… (" + (i+1) + "/" + state.picked.length + ")", "ok");
        return compress(p.file).then(uploadPhoto).then(function(url){ photos.push(url); });
      });
    });
    chain.then(function(){
      msg(box, "매물을 저장하는 중…", "ok");
      var payload = {
        title: title,
        brand: $("rg-brand").value,
        width_mm: num($("rg-w").value),
        depth_mm: num($("rg-d").value),
        height_mm: num($("rg-h").value),
        region: sid,
        region_detail: detail,
        floor_info: ($("rg-floor").value || "").trim(),
        elevator: $("rg-elev").checked,
        price: num($("rg-price").value) ? num($("rg-price").value) * 10000 : 0,
        description: descSaved,
        photos: photos,
        seller_name: name,
        seller_contact: contact,
        edit_pin: pin
      };
      /* SQL 적용 후(v2) = 관리 링크 토큰 1회 발급 · 아직이면 기존 등록 RPC 그대로 */
      return rpc("market_create_listing_v2", {p: payload}).catch(function(err){
        if (err && (err.code === "PGRST202" || err.status === 404 || /market_create_listing_v2|schema cache/i.test(err.message || ""))) {
          return rpc("market_create_listing", {p: payload});
        }
        throw err;
      });
    }).then(function(res){
      if (!res || !res.ok) throw new Error((res && (res.message || res.error)) || "등록에 실패했습니다.");
      $("mk-modal-body").innerHTML = registerDoneHTML(pin, res.manage_token || "");
      wireDone();
      load();
    }).catch(function(err){
      msg(box, err.message || "등록에 실패했습니다.", "err");
    }).then(function(){
      btn.disabled = false;
      btn.textContent = "등록 신청하기";
    });
  }

  /* ---------- 상세 + 문의 ---------- */
  function openDetail(id){
    var l = state.all.filter(function(x){ return x.id === id; })[0];
    if (!l) return;
    state.cur = l;
    state.curIdx = 0;
    var btDesc = boothTypeOf(l);
    openModal(l.title, (LABEL[l.status] || "") + (btDesc ? " · " + btDesc : "") + " · " + (l.brand || "기타") + " · " + place(l), detailHTML(l));
    wireDetail();
  }
  function galleryHTML(l){
    var photos = Array.isArray(l.photos) ? l.photos : [];
    if (!photos.length) return '<div class="mk-gal"><span class="mk-ph">사진 준비 중</span></div>';
    var main = '<img id="mk-gal-img" src="' + esc(photos[0]) + '" alt="' + esc(l.title) + ' 사진 1" decoding="async">';
    var nav = photos.length > 1
      ? '<button type="button" class="mk-arrow prev" id="mk-gal-prev" aria-label="이전 사진"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m15 5-7 7 7 7"/></svg></button>'
        + '<button type="button" class="mk-arrow next" id="mk-gal-next" aria-label="다음 사진"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m9 5 7 7-7 7"/></svg></button>'
        + '<div class="mk-gal-nav">' + photos.map(function(_, i){ return '<button type="button" data-gal="' + i + '" aria-label="사진 ' + (i+1) + '"' + (i === 0 ? ' aria-current="true"' : '') + '></button>'; }).join("") + '</div>'
      : '';
    return '<div class="mk-gal">' + main + nav + '</div>';
  }
  function detailHTML(l){
    var bt = boothTypeOf(l);
    var pd = parseDesc(l.description);
    /* 간단 정보는 위 사양 표에 그대로 — 값이 있는 줄만 */
    var rows = [
      ["브랜드", l.brand || "기타"],
      ["외부 규격(가로×세로×높이)", spec(l) + " mm"]
    ];
    if (pd.inner) rows.push(["내부 크기", pd.inner]);
    rows.push(["지역", place(l)]);
    rows.push(["층수·이동", floorLine(l) || "등록자에게 확인"]);
    if (pd.when) rows.push(["설치·구매 시기", pd.when]);
    if (pd.reason) rows.push(["판매 사유", pd.reason]);
    rows.push(["상태", LABEL[l.status] || l.status]);
    rows.push(["희망가", won(l.price)]);
    rows.push(["등록일", shortDate(l.created_at)]);
    rows.push(["최근 갱신", freshText(l) || shortDate(freshAt(l))]);
    var cells = rows.map(function(p){ return '<div><dt>' + esc(p[0]) + '</dt><dd>' + esc(p[1]) + '</dd></div>'; }).join("");
    var optCell = (pd.options.length || pd.optnote)
      ? '<div class="mk-dl-wide mk-dl-opt"><dt>옵션</dt><dd>'
        + (pd.options.length ? '<span class="mk-opt-chips">' + pd.options.map(function(v){ return '<span class="mk-chip-out">' + esc(v) + '</span>'; }).join("") + '</span>' : '')
        + (pd.optnote ? '<span class="mk-optnote">' + esc(pd.optnote) + '</span>' : '')
        + '</dd></div>'
      : '';
    var d = (bt ? '<div><dt>부스 유형</dt><dd><span class="mk-type">' + esc(bt) + '</span></dd></div>' : '') + cells + optCell;
    var drop = (Number(l.previous_price) > Number(l.price) && Number(l.price) > 0)
      ? '<p class="mk-drop-line"><del>' + esc(wonFull(l.previous_price)) + '</del> → <b>' + esc(won(l.price)) + '</b> 가격 인하</p>' : '';
    /* 고객 글은 독립된 읽기 카드 — 줄바꿈·문단 여백 그대로(pre-line), 저장 태그 원문은 절대 노출하지 않는다 */
    var memo = pd.body
      ? '<div class="mk-memo" role="note" aria-label="판매자 한마디"><span class="mk-memo-k">판매자 한마디</span><p class="mk-memo-tx">' + esc(pd.body) + '</p></div>'
      : '';
    return galleryHTML(l)
      + '<dl class="mk-dl">' + d + '</dl>'
      + memo
      + refBoxHTML(l)
      + drop
      + '<div class="mk-share-row"><button type="button" class="mk-btn-soft" id="mk-share-detail"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>공유하기</button></div>'
      + '<div class="mk-sec mk-chat-cta">'
        + '<h4>💬 판매자와 구매 문의 (1:1 채팅)</h4>'
        + '<p>닉네임과 첫 메시지를 남기면 판매자와 1:1 대화방이 바로 열립니다. 구매·가격 문의는 판매자와 나누고, 해체·운반·재설치 도움이 필요하면 대화방에서 베오방음을 부를 수 있습니다. 연락처는 자동으로 가려집니다.</p>'
        + '<button type="button" class="btn btn-ink" id="mk-chat-open">판매자와 채팅하기</button>'
      + '</div>'
      + '<div class="mk-sec">'
        + '<h4>이전설치 견적 문의 (베오방음)</h4>'
        + '<p>문의를 남겨 주시면 베오방음이 설치 조건과 이전 비용을 확인해 연락드립니다. 해체·운반·재설치가 필요하면 직영 시공팀이 함께 진행합니다.</p>'
        + '<p>부스 구조·규격·현장 조건에 따라 이전설치 진행 가능 여부를 확인한 뒤 안내드립니다.</p>'
        + '<form class="mk-form" id="inq-form" style="margin-top:14px" novalidate>'
          + '<div class="mk-row">'
            + '<label class="mk-label">성함 <span class="req">*</span><input class="mk-control" id="inq-name" maxlength="20" placeholder="예: 김민수"></label>'
            + '<label class="mk-label">연락처 <span class="req">*</span><input class="mk-control" id="inq-contact" inputmode="tel" maxlength="30" placeholder="010-0000-0000"></label>'
          + '</div>'
          + '<div class="mk-row">'
            + '<label class="mk-label">설치할 지역<select class="mk-control" id="inq-region"><option value="">선택 안 함</option>' + optionsHTML(SIDO, "") + '</select></label>'
            + '<label class="mk-label">설치할 층수<input class="mk-control" id="inq-floor" maxlength="30" placeholder="예: 2층, 엘리베이터 없음"></label>'
          + '</div>'
          + '<label class="mk-label">문의 내용<textarea class="mk-control" id="inq-msg-text" maxlength="1500" placeholder="부스 구조·규격이나 옮길 현장 조건, 이전설치 희망 시기를 적어 주세요."></textarea></label>'
          + '<p class="mk-msg" id="inq-msg" hidden></p>'
          + '<div class="mk-foot"><button class="btn btn-ink" type="submit" id="inq-submit">이전설치 견적 문의하기</button>'
            + '<span class="mk-hint" style="text-align:center">연락처는 베오방음만 확인합니다.</span></div>'
        + '</form>'
      + '</div>';
  }
  function wireDetail(){
    var l = state.cur;
    var photos = (l && Array.isArray(l.photos)) ? l.photos : [];
    function gal(i){
      if (!photos.length) return;
      state.curIdx = (i + photos.length) % photos.length;
      var img = $("mk-gal-img");
      if (img) { img.src = photos[state.curIdx]; img.alt = l.title + " 사진 " + (state.curIdx+1); }
      Array.prototype.forEach.call(document.querySelectorAll("[data-gal]"), function(b){
        b.setAttribute("aria-current", Number(b.getAttribute("data-gal")) === state.curIdx ? "true" : "false");
      });
    }
    var prev = $("mk-gal-prev"), next = $("mk-gal-next");
    if (prev) prev.addEventListener("click", function(){ gal(state.curIdx - 1); });
    if (next) next.addEventListener("click", function(){ gal(state.curIdx + 1); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-gal]"), function(b){
      b.addEventListener("click", function(){ gal(Number(b.getAttribute("data-gal"))); });
    });
    var sh = $("mk-share-detail");
    if (sh) sh.addEventListener("click", function(){ shareListing(l); });
    var form = $("inq-form");
    if (form) form.addEventListener("submit", submitInquiry);
    var chatBtn = $("mk-chat-open");
    if (chatBtn) chatBtn.addEventListener("click", function(){ openChatStart(l); });
  }
  function submitInquiry(e){
    e.preventDefault();
    var box = $("inq-msg"), btn = $("inq-submit");
    var name = ($("inq-name").value || "").trim();
    var contact = ($("inq-contact").value || "").trim();
    if (!name) { msg(box, "성함을 입력해 주세요.", "err"); $("inq-name").focus(); return; }
    if (contact.replace(/[^0-9]/g, "").length < 8) { msg(box, "연락처를 정확히 입력해 주세요.", "err"); $("inq-contact").focus(); return; }
    btn.disabled = true;
    btn.textContent = "보내는 중…";
    rpc("market_submit_inquiry", {p: {
      listing_id: state.cur.id,
      buyer_name: name,
      buyer_contact: contact,
      target_region: $("inq-region").value,
      target_floor: ($("inq-floor").value || "").trim(),
      message: ($("inq-msg-text").value || "").trim()
    }}).then(function(res){
      if (!res || !res.ok) throw new Error((res && res.error) || "문의 접수에 실패했습니다.");
      var sec = btn.closest(".mk-sec");
      if (sec) {
        sec.innerHTML = '<div class="mk-done" style="padding-top:4px">'
          + '<span class="ic"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 13 4 4L19 7"/></svg></span>'
          + '<b>문의가 접수됐습니다</b>'
          + '<p>베오방음이 확인 후 <b>' + esc(contact) + '</b> 로 연락드립니다. 이전설치 비용은 매물 상태와 층수·거리를 보고 견적서로 먼저 안내드립니다.</p>'
          + '<button type="button" class="btn btn-line" data-mk-close>닫기</button></div>';
      }
    }).catch(function(err){
      msg(box, err.message || "문의 접수에 실패했습니다.", "err");
      btn.disabled = false;
      btn.textContent = "이전설치 견적 문의하기";
    });
  }

  /* ============================================================
     판매자 본인 관리 (B안 — 휴대폰 번호 + 4자리 비밀번호 · 관리 링크 토큰 · 2026-12-27)
     · 모든 판정은 서버 RPC(SECURITY DEFINER)가 합니다. 화면 반영은 입시(낙관적)로 하고 실패하면 롤백합니다.
     ============================================================ */
  function pinHTML(id, label, show){
    var boxes = "";
    for (var i = 0; i < 4; i++) boxes += "<i><b></b></i>";
    return '<div class="pin' + (show ? ' is-show' : '') + '" data-pin="' + esc(id) + '">'
      + '<input class="pin-native" id="' + esc(id) + '" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="4" pattern="[0-9]*" aria-label="' + esc(label) + '">'
      + '<div class="pin-dots" aria-hidden="true">' + boxes + '</div>'
    + '</div>';
  }
  function wirePin(input, opts){
    if (!input) return;
    var wrap = input.closest ? input.closest(".pin") : input.parentNode;
    var dots = wrap ? wrap.querySelectorAll(".pin-dots i") : [];
    function sync(){
      var v = digitsOnly(input.value).slice(0, 4);
      if (v !== input.value) input.value = v;
      for (var i = 0; i < dots.length; i++) {
        dots[i].classList.toggle("on", i < v.length);
        dots[i].classList.toggle("cur", i === v.length && document.activeElement === input);
        var b = dots[i].firstChild;
        if (b) b.textContent = i < v.length ? v.charAt(i) : "";
      }
      if (opts && opts.onChange) opts.onChange(v);
      if (v.length === 4 && opts && opts.onComplete) opts.onComplete(v);
    }
    input.addEventListener("input", sync);
    input.addEventListener("focus", sync);
    input.addEventListener("blur", sync);
    if (wrap && !wrap.__pinBound) {
      wrap.__pinBound = true;
      wrap.addEventListener("click", function(){ try { input.focus(); } catch (e) {} });
    }
    sync();
  }
  function clearLockTimer(){
    if (mks.lockTimer) { clearInterval(mks.lockTimer); mks.lockTimer = null; }
  }

  /* ---------- 등록 완료 화면 (관리 링크 1회 발급) ---------- */
  function registerDoneHTML(pin, tok){
    var link = tok ? manageLink(tok) : "";
    return '<div class="mk-done">'
      + '<span class="ic"><svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 13 4 4L19 7"/></svg></span>'
      + '<b>등록이 접수됐습니다</b>'
      + '<p>대표님이 사진과 내용을 확인한 뒤 공개합니다. 보통 하루 안에 확인하고, 연락처로 먼저 안내드립니다.<br>관리용 비밀번호는 <b>' + esc(pin) + '</b> 입니다.</p>'
      + (tok
          ? '<div class="mks-link"><span>내 매물 관리 링크 (지금 한 번만 보여드려요)</span>'
            + '<input id="rg-manage-link" readonly value="' + esc(link) + '" aria-label="내 매물 관리 링크">'
            + '<button type="button" class="btn btn-ink" id="rg-copy-link">링크 복사</button>'
            + '<p class="mk-hint" style="margin-top:8px">메모장이나 카카오톡 ‘나에게 보내기’에 저장해 두세요. 비밀번호를 잊어버렸을 때 이 링크로 다시 들어올 수 있습니다.</p></div>'
          : '')
      + '<button type="button" class="btn btn-line" data-mk-close>닫기</button></div>';
  }
  function wireDone(){
    var cp = $("rg-copy-link");
    var inp = $("rg-manage-link");
    if (cp && inp) cp.addEventListener("click", function(){
      copyPlain(inp.value, function(){ cp.textContent = "복사됨 ✓"; mkToast("관리 링크를 복사했어요"); });
    });
  }

  /* ---------- 인증 시트 — 1단계: 휴대폰 번호 ---------- */
  function openMyListings(){
    if (mks.auth) { openSellerSheet(); return; }
    openAuthSheet();
  }
  function openAuthSheet(notice){
    clearLockTimer();
    mks.busy = false;
    openModal("내 매물 관리", "휴대폰 번호와 4자리 비밀번호로 내 매물을 관리합니다.", authPhoneHTML(notice));
    wireAuthPhone();
  }
  function authPhoneHTML(notice){
    return '<div class="mks">'
      + (notice ? '<p class="mk-msg ' + (notice.kind === "err" ? "err" : "ok") + '" style="margin-bottom:14px">' + esc(notice.text || notice) + '</p>' : '')
      + '<p class="mks-lead">등록할 때 적은 <b>휴대폰 번호</b>와 <b>비밀번호 4자리</b>로 내 매물의 상태·가격을 바로 바꿀 수 있어요.</p>'
      + '<label class="mk-label">휴대폰 번호<input class="mk-control" id="mk-auth-phone" type="tel" inputmode="numeric" autocomplete="tel" maxlength="13" placeholder="010-0000-0000" aria-label="휴대폰 번호"></label>'
      + '<button type="button" class="btn btn-ink" id="mk-auth-next" style="margin-top:14px">다음</button>'
      + '<p class="mk-msg err" id="mk-auth-phone-msg" hidden></p>'
      + '<details class="mks-fallback"><summary>비밀번호를 잊었어요 · 관리 링크로 들어가기</summary>'
        + '<label class="mk-label">관리 링크 붙여넣기<input class="mk-control" id="mk-auth-token" placeholder="https://beosoundproof.com/#manage=..." autocomplete="off"></label>'
        + '<button type="button" class="btn btn-line" id="mk-auth-token-go">관리 링크로 확인</button>'
      + '</details>'
      + '<div class="mks-note"><b>처음이신가요?</b>등록할 때 비밀번호를 정하지 않은 매물은 베오방음 관리자(010-3001-5906)에게 초기화를 요청해 주세요. 본인 확인 후 새 관리 링크를 보내드립니다.</div>'
    + '</div>';
  }
  function extractManageToken(s){
    if (!s) return "";
    var m = String(s).match(/manage=([a-f0-9]{16,64})/i);
    if (m) return m[1];
    var t = String(s).trim();
    if (/^[a-f0-9]{16,64}$/i.test(t)) return t;
    return "";
  }
  function wireAuthPhone(){
    var ph = $("mk-auth-phone"), next = $("mk-auth-next"), box = $("mk-auth-phone-msg");
    if (ph) {
      ph.addEventListener("input", function(){
        var v = fmtPhone(ph.value);
        if (ph.value !== v) ph.value = v;
        msg(box, "", "");
      });
      ph.addEventListener("keydown", function(e){ if (e.key === "Enter"){ e.preventDefault(); if (next) next.click(); } });
      setTimeout(function(){ try { ph.focus(); } catch (e) {} }, 220);
    }
    if (next) next.addEventListener("click", function(){
      var d = normPhone(ph.value);
      if (d.length < 9) { msg(box, "휴대폰 번호를 정확히 입력해 주세요.", "err"); ph.focus(); return; }
      mks.pinPhone = d;
      openPinStep();
    });
    var tgo = $("mk-auth-token-go");
    if (tgo) tgo.addEventListener("click", function(){
      var tok = extractManageToken(($("mk-auth-token") || {}).value || "");
      if (!tok) { msg(box, "관리 링크를 다시 확인해 주세요.", "err"); return; }
      submitTokenAuth(tok);
    });
  }

  /* ---------- 인증 시트 — 2단계: 4자리 비밀번호 (4칸 도트 · 자동 제출 · shake · 잠금 카운트다운) ---------- */
  function openPinStep(){
    clearLockTimer();
    mks.busy = false;
    openModal("본인 확인", "등록할 때 정한 비밀번호 4자리를 입력해 주세요.", pinStepHTML());
    wirePinStep();
  }
  function pinStepHTML(){
    return '<div class="mks">'
      + '<button type="button" class="mks-back" id="mk-pin-back">← 번호 다시 입력</button>'
      + '<p class="mks-lead" style="text-align:center"><b>' + esc(fmtPhone(mks.pinPhone)) + '</b> 번호로 등록한 매물의<br>비밀번호 4자리를 입력해 주세요.</p>'
      + pinHTML("mk-auth-pin", "비밀번호 4자리", false)
      + '<p class="pin-msg" id="mk-pin-msg" role="alert" aria-live="assertive"></p>'
      + '<p class="pin-tries" id="mk-pin-tries" aria-live="polite"></p>'
    + '</div>';
  }
  function wirePinStep(){
    var input = $("mk-auth-pin"), back = $("mk-pin-back");
    if (back) back.addEventListener("click", function(){ clearLockTimer(); openAuthSheet(); });
    if (!input) return;
    wirePin(input, {
      onComplete: function(v){ if (!mks.busy) { mks.busy = true; submitPinAuth(v); } }
    });
    setTimeout(function(){ try { input.focus(); } catch (e) {} }, 220);
  }
  function unlockPinInput(){
    var input = $("mk-auth-pin"), wrap = document.querySelector("#mk-modal-body .pin");
    if (wrap) wrap.classList.remove("is-busy");
    if (input) {
      input.disabled = false; input.value = "";
      try { input.focus(); } catch (e) {}
      input.dispatchEvent(new Event("focus"));
    }
  }
  function submitPinAuth(pin){
    var wrap = document.querySelector("#mk-modal-body .pin");
    var input = $("mk-auth-pin"), box = $("mk-pin-msg"), tries = $("mk-pin-tries");
    if (wrap) wrap.classList.add("is-busy");
    if (input) input.disabled = true;
    if (box) box.textContent = "";
    rpc("market_seller_auth", {p_phone: mks.pinPhone, p_pin: pin}).then(function(res){
      if (res && res.ok) {
        mks.busy = false;
        mks.auth = {phone: mks.pinPhone, pin: pin, token: ""};
        mks.listings = res.listings || [];
        mks.chatRooms = null;
        clearLockTimer();
        openSellerSheet();
        return;
      }
      mks.busy = false;
      if (wrap) { wrap.classList.remove("is-busy", "is-shake"); void wrap.offsetWidth; wrap.classList.add("is-shake"); }
      var err = res && res.error;
      if (err === "locked") { startLockCountdown(res); return; }
      if (err === "no_pin") { showNoPin(); return; }
      unlockPinInput();
      if (box) box.textContent = "휴대폰 번호 또는 비밀번호를 확인해 주세요.";
      var rem = res && typeof res.remaining === "number" ? res.remaining : null;
      if (tries) tries.textContent = rem === null ? "" : (rem <= 1 ? "마지막 시도예요 · 한 번 더 틀리면 15분 동안 잠겨요" : "남은 시도 " + rem + "회");
    }).catch(function(err){
      mks.busy = false;
      unlockPinInput();
      var missing = err && /function|schema cache/i.test(err.message || "");
      if (box) box.textContent = missing ? "본인 관리 기능을 준비 중입니다. 잠시 후 다시 시도해 주세요." : "연결이 원활하지 않아요. 잠시 후 다시 시도해 주세요.";
    });
  }
  function startLockCountdown(info){
    var box = $("mk-pin-msg"), tries = $("mk-pin-tries"), input = $("mk-auth-pin"), wrap = document.querySelector("#mk-modal-body .pin");
    clearLockTimer();
    if (wrap) wrap.classList.remove("is-busy", "is-shake");
    if (input) input.disabled = true;
    var until = info && info.locked_until ? new Date(info.locked_until).getTime() : 0;
    if (!until && info && info.retry_after) until = Date.now() + info.retry_after * 1000;
    function two(n){ return (n < 10 ? "0" : "") + n; }
    function tick(){
      var left = until - Date.now();
      if (left <= 0) {
        clearLockTimer();
        if (box) box.textContent = "";
        if (tries) tries.textContent = "";
        unlockPinInput();
        return;
      }
      var s = Math.ceil(left / 1000);
      if (box) box.textContent = "비밀번호를 5번 잘못 입력해 잠겼어요.";
      if (tries) tries.textContent = "다시 시도까지 " + two(Math.floor(s / 60)) + ":" + two(s % 60);
    }
    tick();
    mks.lockTimer = setInterval(tick, 1000);
  }
  function showNoPin(){
    var body = $("mk-modal-body");
    if (!body) return;
    $("mk-modal-title").textContent = "비밀번호 초기화 안내";
    var nd = $("mk-modal-desc");
    if (nd) { nd.textContent = "등록할 때 비밀번호를 정하지 않은 매물입니다."; nd.hidden = false; }
    body.innerHTML = '<div class="mks mks-nopin">'
      + '<span class="mks-nopin-ic" aria-hidden="true">🔒</span>'
      + '<b>비밀번호가 아직 설정되지 않은 매물이에요</b>'
      + '<p>등록할 때 비밀번호를 정하지 않은 매물은 베오방음 관리자에게 초기화를 요청해 주세요. 본인 확인 후 새 관리 링크를 보내드립니다.</p>'
      + '<a class="btn btn-ink" href="tel:01030015906">010-3001-5906 관리자에게 초기화 요청</a>'
      + '<button type="button" class="btn btn-line" id="mk-nopin-back">다른 번호로 다시 확인</button>'
    + '</div>';
    var back = $("mk-nopin-back");
    if (back) back.addEventListener("click", function(){ openAuthSheet(); });
  }
  function submitTokenAuth(tok){
    if (mks.busy) return;
    mks.busy = true;
    rpc("market_seller_token_auth", {p_token: tok}).then(function(res){
      mks.busy = false;
      if (res && res.ok) {
        mks.auth = {phone: "", pin: "", token: tok};
        mks.listings = res.listings || [];
        mks.chatRooms = null;
        openSellerSheet();
        return;
      }
      openAuthSheet({text: "관리 링크가 만료됐거나 맞지 않아요. 링크를 다시 확인해 주세요.", kind: "err"});
    }).catch(function(err){
      mks.busy = false;
      var missing = err && /function|schema cache/i.test(err.message || "");
      openAuthSheet({text: missing ? "본인 관리 기능을 준비 중입니다." : "관리 링크를 확인할 수 없어요. 잠시 후 다시 시도해 주세요.", kind: "err"});
    });
  }

  /* ---------- 내 매물 시트 ---------- */
  function findMine(id){ return (mks.listings || []).filter(function(x){ return x.id === id; })[0]; }
  function bumpLabel(l){
    if (l.status !== "active") return "↑ 끌올";
    var ready = l.bump_ready_at ? new Date(l.bump_ready_at).getTime() : 0;
    var left = ready - Date.now();
    if (left > 0) return "끌올 " + leftText(left) + " 후";
    return "↑ 끌올";
  }
  function bumpCooling(l){ return !!(l.bump_ready_at && new Date(l.bump_ready_at).getTime() > Date.now()); }
  function sellerCardHTML(l){
    var pd = parseDesc(l.description);
    var photos = Array.isArray(l.photos) ? l.photos : [];
    var thumb = photos.length ? '<img src="' + esc(photos[0]) + '" alt="">' : '<span class="mk-ph">사진</span>';
    var cls = l.status === "reserved" ? "reserved" : l.status === "sold" ? "sold" : l.status === "hidden" ? "hidden" : l.status === "pending" ? "pending" : "active";
    var segIdx = l.status === "reserved" ? 1 : l.status === "sold" ? 2 : 0;
    var seg = (l.status === "hidden" || l.status === "pending") ? '' :
      '<div class="seg" role="radiogroup" aria-label="' + esc(l.title) + ' 상태 변경" data-status="' + esc(l.status) + '" data-seg-id="' + esc(l.id) + '">'
        + '<span class="seg-thumb" style="--i:' + segIdx + '"></span>'
        + ['active', 'reserved', 'sold'].map(function(st){
            return '<button type="button" class="seg-btn" role="radio" aria-checked="' + (l.status === st ? 'true' : 'false') + '" data-seg="' + st + '" data-seg-id="' + esc(l.id) + '">' + esc(LABEL[st]) + '</button>';
          }).join("")
      + '</div>';
    var prev = (Number(l.previous_price) > Number(l.price) && Number(l.price) > 0)
      ? '<span class="mk-prev">' + esc(wonFull(l.previous_price)) + '</span>' : '';
    var acts = '';
    if (l.status === "hidden" || l.status === "pending") {
      acts += '<button type="button" class="myl-btn primary" data-myl-act="restore" data-id="' + esc(l.id) + '">다시 판매중으로 올리기</button>';
    } else {
      if (l.status === "active" || l.status === "reserved") {
        acts += '<button type="button" class="myl-btn" data-myl-act="touch" data-id="' + esc(l.id) + '">✓ 판매중 확인</button>';
      }
      if (l.status === "active") {
        acts += '<button type="button" class="myl-btn" data-myl-act="bump" data-id="' + esc(l.id) + '"' + (bumpCooling(l) ? ' disabled' : '') + '>' + esc(bumpLabel(l)) + '</button>';
      }
    }
    acts += '<button type="button" class="myl-btn" data-myl-act="edit" data-id="' + esc(l.id) + '">가격·내용 수정</button>';
    acts += '<button type="button" class="myl-btn" data-myl-act="share" data-id="' + esc(l.id) + '">공유</button>';
    if (l.status !== "hidden") acts += '<button type="button" class="myl-btn danger" data-myl-act="hide" data-id="' + esc(l.id) + '">글 내리기</button>';
    var when = freshText(l);
    return '<article class="myl" data-myl="' + esc(l.id) + '">'
      + '<div class="myl-head">'
        + '<div class="myl-thumb">' + thumb + '</div>'
        + '<div class="myl-info">'
          + '<div class="myl-meta"><span class="mk-badge static ' + cls + '">' + esc(LABEL[l.status] || l.status) + '</span>'
            + (boothTypeOf(l) ? '<span class="mk-type">' + esc(boothTypeOf(l)) + '</span>' : '')
            + (when ? '<span class="mk-when' + freshClass(l) + '">' + esc(when) + '</span>' : '') + '</div>'
          + '<b class="myl-title">' + esc(l.title) + '</b>'
          + '<span class="myl-spec">' + esc(spec(l)) + ' · ' + esc(place(l) || "지역 미기재") + '</span>'
          + '<div class="mk-pricerow">' + prev + '<b class="mk-price">' + esc(won(l.price)) + '</b></div>'
        + '</div>'
      + '</div>'
      + seg
      + '<div class="myl-acts">' + acts + '</div>'
      + (!l.pin_set ? '<div class="myl-nopin"><span>비밀번호가 아직 없어요 — 관리 링크로 들어오셨으니 새 비밀번호를 정해 두세요.</span><button type="button" class="myl-btn" data-myl-act="setpin" data-id="' + esc(l.id) + '">새 비밀번호 정하기</button></div>' : '')
      + '<div class="myl-edit" hidden data-edit="' + esc(l.id) + '">'
        + '<div class="mk-row">'
          + '<label class="mk-label">희망가(원)<input class="mk-control" id="myl-price-' + esc(l.id) + '" inputmode="numeric" value="' + (Number(l.price) > 0 ? Number(l.price).toLocaleString("ko-KR") : "") + '" placeholder="비우면 가격 협의"></label>'
          + '<label class="mk-label">부스 유형<select class="mk-control" id="myl-type-' + esc(l.id) + '">' + typeOptionsHTML(explicitBoothType(l)) + '</select></label>'
        + '</div>'
        + '<div class="mk-row">'
          + '<label class="mk-label">설치·구매 시기<input class="mk-control" id="myl-' + esc(l.id) + '-when" maxlength="24" placeholder="예: 2025년 4월" value="' + esc(pd.when) + '"></label>'
          + '<label class="mk-label">내부 크기<input class="mk-control" id="myl-' + esc(l.id) + '-inner" maxlength="40" placeholder="예: 1,800 × 1,800 × 2,100 mm · 약 2평" value="' + esc(pd.inner) + '"></label>'
        + '</div>'
        + '<div class="mk-label">판매 사유' + reasonChipsHTML("myl-" + l.id, pd.reason)
          + '<input class="mk-control" id="myl-' + esc(l.id) + '-reason" maxlength="24" placeholder="예: 이사" value="' + esc(pd.reason) + '"></div>'
        + '<div class="mk-label">에어컨 · 옵션' + optionChipsHTML("myl-" + l.id, pd.options)
          + '<input class="mk-control" id="myl-' + esc(l.id) + '-optnote" maxlength="40" placeholder="옵션 참고 (선택) — 예: 에어컨 별도 금액, 선반 포함" value="' + esc(pd.optnote) + '"></div>'
        + '<label class="mk-label">판매자 한마디<textarea class="mk-control" id="myl-desc-' + esc(l.id) + '" maxlength="1800" rows="4">' + esc(pd.body || "") + '</textarea></label>'
        + '<p class="mk-msg" id="myl-edit-msg-' + esc(l.id) + '" hidden></p>'
        + '<div class="myl-edit-foot"><button type="button" class="myl-btn" data-myl-act="cancel-edit" data-id="' + esc(l.id) + '">취소</button><button type="button" class="myl-btn primary" data-myl-act="save-edit" data-id="' + esc(l.id) + '">저장</button></div>'
      + '</div>'
      + '<div class="myl-confirm" hidden data-confirm="' + esc(l.id) + '">'
        + '<span class="myl-confirm-tx">정말 내릴까요? 목록에서 사라지고, 언제든 다시 올릴 수 있어요.</span>'
        + '<div class="myl-confirm-acts"><button type="button" class="myl-btn" data-myl-act="cancel-hide" data-id="' + esc(l.id) + '">취소</button>'
        + '<button type="button" class="myl-btn danger solid" data-myl-act="confirm-hide" data-id="' + esc(l.id) + '">내리기</button></div>'
      + '</div>'
      + '<div class="myl-edit" hidden data-setpin="' + esc(l.id) + '">'
        + '<p class="mks-lead" style="margin:0">새 비밀번호 4자리를 정해 주세요.</p>'
        + pinHTML("myl-pin-" + l.id, "새 비밀번호 4자리", false)
        + '<div class="myl-edit-foot"><button type="button" class="myl-btn" data-myl-act="cancel-setpin" data-id="' + esc(l.id) + '">취소</button><button type="button" class="myl-btn primary" data-myl-act="save-setpin" data-id="' + esc(l.id) + '">비밀번호 저장</button></div>'
      + '</div>'
    + '</article>';
  }
  function openSellerSheet(){
    openModal("내 매물 관리", "상태 변경 · 가격·내용 수정 · 끌올(UP) · 글 내리기", sellerSheetHTML());
    wireSellerSheet();
    focusTop();
    loadSellerChats();
  }
  function sellerSheetHTML(){
    var list = mks.listings || [];
    var who = (mks.auth && mks.auth.token) ? "관리 링크로 접속했어요" : esc(fmtPhone(mks.auth && mks.auth.phone)) + " 인증됨";
    return '<div class="mks">'
      + '<div class="mks-top"><div><b class="mks-count">내 매물 <em>' + list.length + '</em>건</b><span class="mks-sub">' + who + '</span></div>'
        + '<button type="button" class="mks-logout" id="mk-seller-out">나가기</button></div>'
      + '<div class="mks-chatbox" id="mks-chatbox"></div>'
      + (list.length ? list.map(sellerCardHTML).join("") : '<p class="mk-empty-line">이 번호로 등록된 매물이 없습니다.</p>')
      + '<p class="mk-hint" style="margin-top:8px">상태를 바꾸면 바로 손님 화면에 반영됩니다. 오래 손대지 않은 판매중 매물은 관리자 확인 대상으로 올라갑니다.</p>'
    + '</div>';
  }
  function focusTop(){
    var body = $("mk-modal-body"), sheet = modal ? modal.querySelector(".mk-sheet") : null;
    if (sheet) { try { sheet.scrollTop = 0; } catch (e) {} }
    if (body) body.setAttribute("aria-live", "polite");
  }
  function repaintCard(id){
    var l = findMine(id);
    var el = $("mk-modal-body").querySelector('[data-myl="' + id + '"]');
    if (el && l) el.outerHTML = sellerCardHTML(l);
  }
  function paintSeg(l){
    var seg = $("mk-modal-body").querySelector('.seg[data-seg-id="' + l.id + '"]');
    if (seg) {
      seg.setAttribute("data-status", l.status);
      var idx = l.status === "reserved" ? 1 : l.status === "sold" ? 2 : 0;
      var th = seg.querySelector(".seg-thumb"); if (th) th.style.setProperty("--i", String(idx));
      Array.prototype.forEach.call(seg.querySelectorAll("[data-seg]"), function(b){
        b.setAttribute("aria-checked", b.getAttribute("data-seg") === l.status ? "true" : "false");
      });
    }
    var card = $("mk-modal-body").querySelector('[data-myl="' + l.id + '"]');
    var badge = card ? card.querySelector(".mk-badge") : null;
    if (badge) {
      badge.className = "mk-badge static " + (l.status === "reserved" ? "reserved" : l.status === "sold" ? "sold" : l.status === "hidden" ? "hidden" : "active");
      badge.textContent = LABEL[l.status] || l.status;
    }
  }
  function authArgs(){
    if (mks.auth && mks.auth.token) return {p_phone: null, p_pin: null, p_token: mks.auth.token};
    return {p_phone: mks.auth ? mks.auth.phone : null, p_pin: mks.auth ? mks.auth.pin : null, p_token: null};
  }
  function callUpdate(id, action, payload){
    var a = authArgs();
    return rpc("market_seller_update", {
      p_id: id, p_action: action, p_payload: payload || {},
      p_phone: a.p_phone, p_pin: a.p_pin, p_token: a.p_token
    }).then(function(res){ return res || {ok: false, error: "invalid"}; }, function(err){
      return {ok: false, error: "network", message: err && err.message};
    });
  }
  function handleUpdateError(res){
    var e = res && res.error;
    if (e === "locked") {
      mkToast("잠시 잠겼어요. 잠금이 풀린 뒤 다시 시도해 주세요.", "err");
      return;
    }
    if (e === "invalid" || e === "not_found") {
      mks.auth = null;
      openAuthSheet({text: "다시 인증해 주세요.", kind: "err"});
      return;
    }
    mkToast("변경하지 못했어요. 잠시 후 다시 시도해 주세요.", "err");
  }
  function statusToast(st){
    if (st === "sold") return "거래완료로 바꿨어요";
    return (LABEL[st] || st) + "으로 바꿨어요";
  }
  function changeStatus(id, st){
    var l = findMine(id);
    if (!l || !st || l.status === st) return;
    var prev = l.status, prevRef = l.last_refreshed_at, prevHidden = l.hidden_at;
    var needsRepaint = (st === "hidden" || prev === "hidden" || prev === "pending");
    l.status = st;
    if (st === "active" || st === "reserved") l.last_refreshed_at = new Date().toISOString();
    l.hidden_at = st === "hidden" ? new Date().toISOString() : null;
    if (needsRepaint) { repaintCard(id); } else { paintSeg(l); }
    mkToast(statusToast(st));
    callUpdate(id, "status", {status: st}).then(function(res){
      if (!res.ok) {
        l.status = prev; l.last_refreshed_at = prevRef; l.hidden_at = prevHidden;
        if (prev === "hidden" || prev === "pending") repaintCard(id); else paintSeg(l);
        handleUpdateError(res);
        return;
      }
      repaintCard(id);   /* 버튼도 새 상태에 맞게(판매중이면 끌올·확인 버튼, 숨김이면 다시 올리기) */
      load();
    });
  }
  function doTouch(l, btn){
    if (btn) { btn.disabled = true; btn.classList.add("is-loading"); }
    callUpdate(l.id, "touch", {}).then(function(res){
      if (!res.ok) { if (btn) { btn.disabled = false; btn.classList.remove("is-loading"); } handleUpdateError(res); return; }
      l.last_refreshed_at = res.last_refreshed_at || new Date().toISOString();
      repaintCard(l.id);
      mkToast("판매중으로 최신화했어요");
      load();
    });
  }
  function doBump(l, btn){
    if (btn) { btn.disabled = true; btn.classList.add("is-loading"); }
    callUpdate(l.id, "bump", {}).then(function(res){
      if (res.ok) {
        l.last_bumped_at = res.last_bumped_at || new Date().toISOString();
        l.bump_ready_at = res.ready_at || null;
        repaintCard(l.id);
        mkToast("목록 맨 위로 올렸어요");
        load();
      } else if (res.error === "cooldown") {
        l.bump_ready_at = res.ready_at || null;
        repaintCard(l.id);
        mkToast("아직 끌올할 수 없어요 — " + leftText(new Date(res.ready_at).getTime() - Date.now()) + " 후에 다시");
      } else {
        if (btn) { btn.disabled = false; btn.classList.remove("is-loading"); }
        handleUpdateError(res);
      }
    });
  }
  function togglePanel(id, name, on){
    var sel = name === "edit" ? '[data-edit="' + id + '"]' : name === "confirm" ? '[data-confirm="' + id + '"]' : '[data-setpin="' + id + '"]';
    var el = $("mk-modal-body").querySelector(sel);
    if (!el) return;
    el.hidden = !on;
    if (!on) return;
    if (name === "edit") { var pi = el.querySelector("input"); if (pi) { try { pi.focus(); } catch (e) {} } }
    if (name === "setpin") { var pin = el.querySelector("input.pin-native"); if (pin) { wirePin(pin, {}); try { pin.focus(); } catch (e) {} } }
    try { el.scrollIntoView({ block: "nearest", behavior: "smooth" }); } catch (e) {}
  }
  function saveEdit(l, btn){
    var pEl = $("myl-price-" + l.id), dEl = $("myl-desc-" + l.id), m = $("myl-edit-msg-" + l.id);
    var price = Number(digitsOnly(pEl ? pEl.value : ""));
    if (!isFinite(price) || price < 0) price = 0;
    var desc = dEl ? dEl.value.trim() : "";
    if (desc.length > 2000) { msg(m, "판매자 한마디는 2,000자까지 적을 수 있어요.", "err"); return; }
    var typeEl = $("myl-type-" + l.id);
    var sf = readStructFields("myl-" + l.id);
    var descSaved = buildDesc({
      type: typeEl ? typeEl.value : "",
      when: sf.when, reason: sf.reason, inner: sf.inner, options: sf.options, optnote: sf.optnote,
      body: desc
    });
    if (descSaved.length > 2000) { msg(m, "한마디가 너무 길어요. 조금만 줄여 주세요.", "err"); return; }
    var oldPrice = Number(l.price) || 0;
    btn.disabled = true; btn.classList.add("is-loading");
    callUpdate(l.id, "edit", {price: price, description: descSaved}).then(function(res){
      btn.disabled = false; btn.classList.remove("is-loading");
      if (!res.ok) { handleUpdateError(res); return; }
      l.price = res.price; l.previous_price = res.previous_price; l.description = res.description;
      l.price_changed_at = res.previous_price ? new Date().toISOString() : null;
      repaintCard(l.id);
      if (res.previous_price && Number(res.price) < oldPrice) mkToast("가격을 내렸어요 — 이전 가격에 취소선이 표시돼요");
      else mkToast("수정했어요");
      load();
    });
  }
  function doHide(l, btn){
    btn.disabled = true; btn.classList.add("is-loading");
    callUpdate(l.id, "status", {status: "hidden"}).then(function(res){
      btn.disabled = false; btn.classList.remove("is-loading");
      if (!res.ok) { handleUpdateError(res); return; }
      l.status = "hidden";
      repaintCard(l.id);
      mkToast("매물을 내렸어요 — 다시 판매중으로 올릴 수 있어요");
      load();
    });
  }
  function savePin(l, btn){
    var input = $("myl-pin-" + l.id);
    var pin = input ? digitsOnly(input.value) : "";
    if (pin.length !== 4) { mkToast("비밀번호는 숫자 4자리로 정해 주세요.", "err"); if (input) input.focus(); return; }
    btn.disabled = true; btn.classList.add("is-loading");
    callUpdate(l.id, "set_pin", {pin: pin}).then(function(res){
      btn.disabled = false; btn.classList.remove("is-loading");
      if (!res.ok) { handleUpdateError(res); return; }
      l.pin_set = true;
      repaintCard(l.id);
      mkToast("새 비밀번호를 저장했어요");
    });
  }
  function onSellerClick(e){
    if (e.target.closest && e.target.closest(".mks") && structChipClick(e.target)) return;
    var out = e.target.closest("#mk-seller-out");
    if (out) { mks.auth = null; mks.listings = []; mks.chatRooms = null; openAuthSheet(); return; }
    var cr = e.target.closest("[data-chat-room]");
    if (cr) { openChatSeller(cr.getAttribute("data-chat-room")); return; }
    var seg = e.target.closest("[data-seg]");
    if (seg) { changeStatus(seg.getAttribute("data-seg-id"), seg.getAttribute("data-seg")); return; }
    var b = e.target.closest("[data-myl-act]");
    if (!b) return;
    var id = b.getAttribute("data-id"), act = b.getAttribute("data-myl-act");
    var l = findMine(id);
    if (!l) return;
    if (act === "touch") doTouch(l, b);
    else if (act === "bump") doBump(l, b);
    else if (act === "edit") togglePanel(id, "edit", true);
    else if (act === "cancel-edit") togglePanel(id, "edit", false);
    else if (act === "save-edit") saveEdit(l, b);
    else if (act === "share") shareListing(l);
    else if (act === "hide") togglePanel(id, "confirm", true);
    else if (act === "cancel-hide") togglePanel(id, "confirm", false);
    else if (act === "confirm-hide") doHide(l, b);
    else if (act === "restore") changeStatus(id, "active");
    else if (act === "setpin") togglePanel(id, "setpin", true);
    else if (act === "cancel-setpin") togglePanel(id, "setpin", false);
    else if (act === "save-setpin") savePin(l, b);
  }
  function onSellerInput(e){
    var t = e.target;
    if (!t || !t.id) return;
    if (/^myl-.+-reason$/.test(t.id)) { syncReasonChips(t.id.replace(/-reason$/, "")); return; }
    if (t.id.indexOf("myl-price-") !== 0) return;
    var d = digitsOnly(t.value).slice(0, 12);
    var formatted = d ? Number(d).toLocaleString("ko-KR") : "";
    if (t.value !== formatted) t.value = formatted;
  }
  var sellerBound = false;
  function wireSellerSheet(){
    var body = $("mk-modal-body");
    if (!body || sellerBound) return;
    sellerBound = true;
    body.addEventListener("click", onSellerClick);
    body.addEventListener("input", onSellerInput);
    body.addEventListener("focusout", function(e){ var t = e.target; if (t && t.id && /^myl-.+-inner$/.test(t.id)) t.value = fmtInnerSize(t.value); });
  }

  /* ============================================================
     중고마켓 실시간 채팅 — 기본 1:1 대화 + 필요할 때만 베오방음 부르기 (2026-12-27)
     · 구매자: 매물 상세 '판매자와 채팅하기' → 전용 링크 #chat=<token>
     · 판매자: 내 매물 관리 인증 세션 → 매물별 1:1 채팅방 목록 + 안 읽은 배지
     · 매니저는 상시 동석하지 않는다 — '베오방음 부르기'를 누른 방만 manager_requested = true
     · 실시간: Supabase Realtime 경량 WebSocket(내용 없는 핑) + 4초 폴링(기본 동작 보장)
     · 모든 판정은 서버 RPC(SECURITY DEFINER) — 연락처 가림은 서버 masked_body
     ============================================================ */
  var CHAT_POLL_MS = 4000;
  var chat = {
    open: false, role: "", token: "", roomId: "", room: null, msgs: [],
    lastId: 0, tmpSeq: 0, poll: null, busy: false, busyCall: false, linkShown: true,
    fromDetail: null, fromSeller: false,
    ws: null, wsTimer: null, wsTries: 0, wsRef: 0, hbAt: 0
  };
  function chatTime(iso){
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
  }
  function chatNameOf(m){
    var r = m.sender_role;
    if (r === "manager") return "베오방음 매니저";
    if (r === "system") return "안내";
    var base = r === "buyer" ? "구매자" : "판매자";
    return (m.sender_name && m.sender_name !== base) ? (base + " · " + m.sender_name) : base;
  }
  function chatAuthBody(){
    if (chat.role === "buyer") return { p_token: chat.token };
    if (mks.auth && mks.auth.token) return { p_room_id: chat.roomId, p_seller_token: mks.auth.token };
    return { p_room_id: chat.roomId, p_phone: mks.auth ? mks.auth.phone : null, p_pin: mks.auth ? mks.auth.pin : null };
  }
  function chatBubbleHTML(m, i){
    var role = m.sender_role || "seller";
    var mine = role === chat.role;
    var prev = chat.msgs[i - 1];
    var showName = !mine && (!prev || prev.sender_role !== role);
    var cls = "mkc-row b-" + role + (mine ? " is-mine" : "") + (m._pending ? " is-pending" : "") + (m._failed ? " is-failed" : "");
    var badge = (m.masked && role !== "manager") ? '<span class="mkc-mask">연락처 비공개</span>' : "";
    return '<div class="' + cls + '" data-mkc-id="' + esc(m.id) + '">'
      + '<div class="mkc-bubble">'
        + (showName ? '<span class="mkc-name">' + esc(chatNameOf(m)) + '</span>' : '')
        + '<p class="mkc-tx">' + esc(m.body) + '</p>'
        + '<div class="mkc-meta">' + badge + '<time>' + esc(chatTime(m.created_at)) + '</time></div>'
        + (m._failed ? '<button type="button" class="mkc-retry" data-mkc-retry="' + esc(m.id) + '">다시 보내기</button>' : "")
      + '</div>'
    + '</div>';
  }
  function renderChatMessages(){
    var list = $("mkc-list");
    if (!list) return;
    if (!chat.msgs.length) {
      list.innerHTML = '<p class="mkc-empty">아직 메시지가 없습니다. 궁금한 점을 남겨 주세요.</p>';
      return;
    }
    list.innerHTML = chat.msgs.map(chatBubbleHTML).join("");
  }
  function chatAtBottom(){
    var list = $("mkc-list");
    if (!list) return true;
    return list.scrollHeight - list.scrollTop - list.clientHeight < 80;
  }
  function chatScrollBottom(force){
    var list = $("mkc-list");
    if (!list) return;
    if (force || chatAtBottom()) list.scrollTop = list.scrollHeight;
  }
  function chatSetConn(off){
    var el = $("mkc-conn");
    if (el) el.hidden = !off;
  }
  function chatPaintRoom(){
    var r = chat.room || {};
    var l = r.listing || {};
    var t = $("mkc-l-title"), meta = $("mkc-l-meta");
    if (t) t.textContent = l.title || "매물";
    if (meta) meta.textContent = [l.brand || "기타", spec(l) + " mm", place(l), won(l.price)].filter(Boolean).join(" · ");
    chatPaintCallBtn();
  }
  /* 베오방음 부르기 버튼 — 호출 전에는 활성, 호출 후에는 '베오방음 참여 요청됨' 상태 칩 */
  function chatPaintCallBtn(){
    var btn = $("mkc-call");
    if (!btn) return;
    var r = chat.room || {};
    var called = !!r.manager_requested;
    var ready = !!(chat.roomId || (chat.room && chat.room.id));
    btn.classList.toggle("is-called", called);
    btn.setAttribute("aria-pressed", called ? "true" : "false");
    btn.disabled = called || !ready || !!chat.busyCall;
    btn.textContent = called ? "베오방음 참여 요청됨" : (chat.busyCall ? "베오방음에 요청하는 중…" : "베오방음 부르기");
  }
  function chatApply(msgs, full){
    var arr = full ? [] : chat.msgs.slice();
    var have = {};
    arr.forEach(function(m){ if (m.id > 0) have[m.id] = 1; });
    (msgs || []).forEach(function(m){ if (m && m.id != null && !have[m.id]) { have[m.id] = 1; arr.push(m); } });
    var srv = [], loc = [];
    arr.forEach(function(m){ (m.id > 0 ? srv : loc).push(m); });
    srv.sort(function(a, b){ return a.id - b.id; });
    var seen = {};
    srv = srv.filter(function(m){ if (seen[m.id]) return false; seen[m.id] = 1; return true; });
    chat.msgs = srv.concat(loc);
    var max = chat.lastId;
    srv.forEach(function(m){ if (m.id > max) max = m.id; });
    chat.lastId = max;
    renderChatMessages();
  }
  function chatRefresh(){
    if (!chat.open || chat.busy) return;
    chat.busy = true;
    var wasFull = !(chat.lastId > 0);
    var body = chatAuthBody();
    if (!wasFull) body.p_after_id = chat.lastId;
    rpc("market_chat_open", body).then(function(res){
      chat.busy = false;
      if (!chat.open) return;
      if (!res || !res.ok) {
        if (res && res.error === "invalid") { chatStopped("채팅방을 찾을 수 없습니다. 링크를 다시 확인해 주세요."); return; }
        chatSetConn(true);
        return;
      }
      chatSetConn(false);
      if (res.room) chat.room = res.room;
      if (!chat.roomId && res.room && res.room.id) { chat.roomId = res.room.id; chatWsConnect(); }
      chatPaintRoom();
      var wasAtBot = chatAtBottom();
      chatApply(res.messages || [], wasFull);
      if (wasFull || wasAtBot) chatScrollBottom(true);
    }).catch(function(){
      chat.busy = false;
      if (chat.open) chatSetConn(true);
    });
  }
  function chatStopped(msg){
    chatStopLive();
    chat.msgs = chat.msgs.filter(function(m){ return m.id > 0; });
    renderChatMessages();
    var list = $("mkc-list");
    if (list) list.innerHTML = (list.innerHTML || "") + '<p class="mkc-empty">' + esc(msg) + '</p>';
  }
  function chatStartLive(){
    chatStopLive();
    chat.poll = setInterval(function(){
      if (!chat.open || document.hidden) return;
      chatWsBeat();
      chatRefresh();
    }, CHAT_POLL_MS);
  }
  function chatStopLive(){
    if (chat.poll) { clearInterval(chat.poll); chat.poll = null; }
    chatWsClose();
  }
  function chatWsUrl(){
    return SB.url.replace(/^https?:/, function(m){ return m === "https:" ? "wss:" : "ws:"; })
      + "/" + ["realtime", "v1", "websocket"].join("/") + "?apikey" + "=" + encodeURIComponent(SB.key) + "&vsn=1.0.0";
  }
  function chatWsClose(){
    if (chat.wsTimer) { clearTimeout(chat.wsTimer); chat.wsTimer = null; }
    if (chat.ws) {
      var ws = chat.ws; chat.ws = null;
      try { ws.onopen = ws.onmessage = ws.onerror = ws.onclose = null; ws.close(); } catch (e) {}
    }
  }
  function chatWsConnect(){
    if (!chat.open || !chat.roomId || !window.WebSocket) return;
    chatWsClose();
    var ws;
    try { ws = new WebSocket(chatWsUrl()); } catch (e) { return; }
    chat.ws = ws;
    ws.onopen = function(){
      chat.wsTries = 0;
      try {
        ws.send(JSON.stringify({ topic: "realtime:public:market_chat_messages", event: "phx_join",
          payload: { access_token: SB.key, config: { postgres_changes: [{ event: "INSERT", schema: "public", table: "market_chat_messages", filter: "room_id=eq." + chat.roomId }] } },
          ref: String(++chat.wsRef) }));
        ws.send(JSON.stringify({ topic: "realtime:market-chat-" + chat.roomId, event: "phx_join",
          payload: { access_token: SB.key, config: { broadcast: { ack: false, self: false } } },
          ref: String(++chat.wsRef) }));
      } catch (e) {}
      chat.hbAt = 0;
      chatWsBeat();
    };
    ws.onmessage = function(ev){
      var d = null;
      try { d = JSON.parse(ev.data); } catch (e) { return; }
      if (!d) return;
      if (d.event === "postgres_changes" || d.event === "broadcast") chatRefresh();
    };
    ws.onerror = function(){};
    ws.onclose = function(){
      if (chat.ws !== ws) return;
      chat.ws = null;
      if (!chat.open) return;
      var delay = Math.min(30000, 2000 * Math.pow(2, Math.min(chat.wsTries, 4)));
      chat.wsTries++;
      chat.wsTimer = setTimeout(chatWsConnect, delay);
    };
  }
  function chatWsBeat(){
    if (chat.ws && chat.ws.readyState === 1 && Date.now() - chat.hbAt > 20000) {
      chat.hbAt = Date.now();
      try { chat.ws.send(JSON.stringify({ topic: "phoenix", event: "heartbeat", payload: {}, ref: String(++chat.wsRef) })); } catch (e) {}
    }
  }
  function showChatOverlay(){
    var el = $("mk-chat");
    if (!el) return;
    chat.open = true;
    el.hidden = false;
    document.documentElement.classList.add("mk-open");
    var lb = $("mkc-linkbox");
    if (lb) lb.hidden = !(chat.role === "buyer" && chat.token && !chat.linkShown);
    var title = $("mkc-title");
    if (title) title.textContent = chat.role === "buyer" ? "판매자와 1:1 채팅" : "1:1 채팅";
    chatPaintRoom();
    renderChatMessages();
    chatScrollBottom(true);
    chatSetConn(false);
  }
  function closeChat(){
    if (!chat.open) return;
    chat.open = false;
    chatStopLive();
    chatSetConn(false);
    var el = $("mk-chat");
    if (el) el.hidden = true;
    document.documentElement.classList.remove("mk-open");
    chat.linkShown = true;
    if (/^#chat=/i.test(location.hash || "")) {
      try { history.replaceState(null, "", location.pathname + location.search + "#used"); } catch (e) {}
      try { mkLoadOnce(); } catch (e) {}   /* #chat= 딥링크로 바로 들어온 경우 매물 목록도 채운다 */
    }
    var fromDetail = chat.fromDetail, fromSeller = chat.fromSeller;
    chat.fromDetail = null; chat.fromSeller = false;
    if (fromDetail) { try { openDetail(fromDetail); } catch (e) {} }
    else if (fromSeller) { try { openSellerSheet(); } catch (e) {} }
  }
  function openChatBuyer(token){
    chat.role = "buyer"; chat.token = token; chat.roomId = ""; chat.room = null;
    chat.msgs = []; chat.lastId = 0; chat.linkShown = true; chat.busyCall = false; chat.fromDetail = null; chat.fromSeller = false;
    showChatOverlay();
    chatStartLive();
    chatRefresh();
  }
  function openChatSeller(roomId){
    chat.role = "seller"; chat.token = ""; chat.roomId = roomId; chat.room = null;
    chat.msgs = []; chat.lastId = 0; chat.linkShown = true; chat.busyCall = false; chat.fromDetail = null; chat.fromSeller = true;
    showChatOverlay();
    chatStartLive();
    chatWsConnect();
    chatRefresh();
  }
  /* 베오방음 부르기 — 이 방에만 매니저 참여 요청(manager_requested = true) + 시스템 안내 1건 */
  function chatCallManager(){
    if (!chat.open || chat.busyCall) return;
    var r = chat.room || {};
    if (r.manager_requested) return;
    var roomId = chat.roomId || (r.id || "");
    if (!roomId) return;
    var body = { p_room_id: roomId, p_role: chat.role };
    if (chat.role === "buyer") body.p_token = chat.token;
    else if (mks.auth && mks.auth.token) body.p_token = mks.auth.token;
    else { body.p_phone = mks.auth ? mks.auth.phone : null; body.p_pin = mks.auth ? mks.auth.pin : null; }
    chat.busyCall = true;
    chatPaintCallBtn();
    rpc("market_chat_request_manager", body).then(function(res){
      chat.busyCall = false;
      if (!res || !res.ok) throw new Error((res && (res.message || res.error)) || "fail");
      if (chat.room) {
        chat.room.manager_requested = true;
        chat.room.manager_requested_at = res.manager_requested_at || chat.room.manager_requested_at;
        chat.room.manager_requested_by = res.manager_requested_by || chat.role;
      }
      if (res.message) chatApply([res.message], false);
      chatPaintCallBtn();
      mkToast(res.already ? "이미 베오방음에 요청된 대화예요" : "베오방음에 도움을 요청했어요");
    }).catch(function(err){
      chat.busyCall = false;
      chatPaintCallBtn();
      var m2 = err && err.message ? err.message : "";
      if (/function|schema cache|PGRST202|not exist|404/i.test(m2)) mkToast("베오방음 호출을 준비 중입니다", "err");
      else mkToast("요청을 보내지 못했어요. 잠시 후 다시 시도해 주세요", "err");
    });
  }
  function chatGrowInput(){
    var inp = $("mkc-input");
    if (!inp) return;
    inp.style.height = "auto";
    inp.style.height = Math.min(120, Math.max(46, inp.scrollHeight)) + "px";
  }
  function chatSubmit(e){
    if (e) e.preventDefault();
    var inp = $("mkc-input");
    if (!inp || !chat.open) return;
    var text = String(inp.value || "").trim();
    if (!text) return;
    if (text.length > 1000) { mkToast("메시지는 1,000자까지 보낼 수 있어요", "err"); return; }
    inp.value = "";
    chatGrowInput();
    var tmp = {
      id: --chat.tmpSeq, raw: text, sender_role: chat.role,
      sender_name: chat.role === "buyer" ? ((chat.room && chat.room.buyer_name) || "") : "",
      body: text, masked: false, created_at: new Date().toISOString(), _pending: true, _failed: false
    };
    chat.msgs.push(tmp);
    renderChatMessages();
    chatScrollBottom(true);
    chatPost(tmp);
  }
  function chatPost(tmp){
    tmp._pending = true; tmp._failed = false;
    renderChatMessages();
    var body = chatAuthBody();
    body.p_body = tmp.raw;
    rpc("market_chat_send", body).then(function(res){
      if (!res || !res.ok) throw new Error((res && res.error) || "fail");
      var m = res.message;
      var i = chat.msgs.indexOf(tmp);
      if (i >= 0) chat.msgs[i] = m; else chat.msgs.push(m);
      if (Number(m.id) > chat.lastId) chat.lastId = Number(m.id);
      renderChatMessages();
      chatScrollBottom(true);
      chatRefresh();
    }).catch(function(){
      tmp._pending = false; tmp._failed = true;
      renderChatMessages();
      chatScrollBottom(true);
    });
  }

  /* ---------- 채팅 문의 시작 시트 (구매자) ---------- */
  function openChatStart(l){
    state.cur = l;
    chat.fromDetail = l.id;
    openModal("판매자와 채팅하기", "판매자와 1:1 대화방이 열립니다. 구매·가격 문의는 판매자와 나누고, 해체·운반·재설치 도움이 필요하면 대화방에서 베오방음을 부를 수 있습니다.", chatStartHTML(l));
    wireChatStart(l);
  }
  function chatStartHTML(l){
    return '<form class="mk-form" id="cs-form" novalidate>'
      + '<div class="mk-chat-mini"><b>' + esc(l.title) + '</b><span>' + esc([l.brand || "기타", spec(l) + " mm", place(l), won(l.price)].filter(Boolean).join(" · ")) + '</span></div>'
      + '<label class="mk-label">닉네임 <span class="req">*</span><input class="mk-control" id="cs-name" maxlength="20" placeholder="예: 부스 찾아요" autocomplete="nickname"></label>'
      + '<label class="mk-label">연락처 <span class="req">*</span><input class="mk-control" id="cs-contact" inputmode="tel" maxlength="20" placeholder="010-0000-0000" autocomplete="tel">'
        + '<span class="mk-hint">연락처는 판매자·상대 화면에 표시되지 않고, 베오방음 확인용으로만 보관됩니다.</span></label>'
      + '<label class="mk-label">첫 메시지 <span class="req">*</span><textarea class="mk-control" id="cs-body" maxlength="1000" rows="3" placeholder="예: 이 부스 아직 판매 중인가요? 거래 조건이 궁금합니다."></textarea>'
        + '<span class="mk-hint">연락처·카톡 ID·계좌번호는 상대에게 자동으로 가려집니다.</span></label>'
      + '<label class="mk-check" style="padding-top:2px"><input type="checkbox" id="cs-agree"> 채팅 상담을 위한 닉네임·연락처 수집에 동의합니다. <span class="req">*</span></label>'
      + '<p class="mk-hint">받는 항목·보관 기간은 <a href="privacy.html" target="_blank" rel="noopener" style="color:var(--accent-dark);font-weight:800;text-decoration:underline">개인정보처리방침</a>에서 보실 수 있습니다.</p>'
      + '<p class="mk-msg" id="cs-msg" hidden></p>'
      + '<div class="mk-foot"><button class="btn btn-ink" type="submit" id="cs-submit">채팅방 열기</button>'
        + '<span class="mk-hint" style="text-align:center">채팅방이 열리면 전용 링크가 한 번만 표시됩니다. 저장해 두면 다시 들어올 수 있어요.</span></div>'
    + '</form>';
  }
  function wireChatStart(l){
    var form = $("cs-form");
    if (!form) return;
    var ct = $("cs-contact");
    if (ct) ct.addEventListener("input", function(){ var v = fmtPhone(ct.value); if (ct.value !== v) ct.value = v; });
    form.addEventListener("submit", function(e){
      e.preventDefault();
      var box = $("cs-msg"), btn = $("cs-submit");
      var name = ($("cs-name").value || "").trim();
      var contact = ($("cs-contact").value || "").trim();
      var body = ($("cs-body").value || "").trim();
      if (!name) { msg(box, "닉네임을 입력해 주세요.", "err"); $("cs-name").focus(); return; }
      if (normPhone(contact).length < 9) { msg(box, "연락처를 정확히 입력해 주세요.", "err"); $("cs-contact").focus(); return; }
      if (!body) { msg(box, "첫 메시지를 입력해 주세요.", "err"); $("cs-body").focus(); return; }
      if (!$("cs-agree").checked) { msg(box, "개인정보 수집·이용 동의에 체크해 주세요.", "err"); $("cs-agree").focus(); return; }
      btn.disabled = true; btn.textContent = "채팅방을 여는 중…";
      rpc("market_chat_start", { p_listing_id: l.id, p_buyer_name: name, p_buyer_contact: contact, p_body: body }).then(function(res){
        if (!res || !res.ok) throw new Error((res && (res.message || res.error)) || "채팅방을 열지 못했습니다.");
        chat.role = "buyer"; chat.token = res.chat_token; chat.roomId = res.room_id;
        chat.room = res.room; chat.msgs = []; chat.lastId = 0; chat.tmpSeq = 0;
        chat.linkShown = false; chat.fromSeller = false;
        chatApply([res.message], true);
        var inp = $("mkc-link");
        if (inp) inp.value = location.origin + location.pathname + "#chat=" + res.chat_token;
        try { history.replaceState(null, "", location.pathname + location.search + "#chat=" + res.chat_token); } catch (err) {}
        closeModal();
        showChatOverlay();
        chatStartLive();
        chatWsConnect();
        chatRefresh();
      }).catch(function(err){
        var m2 = err && err.message ? err.message : "";
        if (/function|schema cache|PGRST202|not exist|404/i.test(m2)) {
          msg(box, "채팅 문의를 준비 중입니다. 이전설치 견적 문의는 매물 상세의 ‘이전설치 견적 문의 (베오방음)’에서 남겨 주세요.", "err");
        } else {
          msg(box, m2 || "채팅방을 열지 못했습니다. 잠시 후 다시 시도해 주세요.", "err");
        }
        btn.disabled = false; btn.textContent = "채팅방 열기";
      });
    });
  }

  /* ---------- 판매자: 내 매물 관리 안의 중개 채팅 목록 ---------- */
  function loadSellerChats(){
    if (!mks.auth) return;
    var a = { p_phone: mks.auth.token ? null : mks.auth.phone, p_pin: mks.auth.token ? null : mks.auth.pin, p_seller_token: mks.auth.token || null };
    rpc("market_chat_seller_rooms", a).then(function(res){
      mks.chatRooms = (res && res.ok && Array.isArray(res.rooms)) ? res.rooms : null;
      renderSellerChats();
    }).catch(function(){
      mks.chatRooms = null;   /* 채팅 SQL 미적용 등 — 영역을 비워 기존 화면을 그대로 둔다 */
      renderSellerChats();
    });
  }
  function sellerChatRowHTML(r){
    var un = Number(r.unread) || 0;
    return '<button type="button" class="mks-chat-row" data-chat-room="' + esc(r.id) + '">'
      + '<span class="mks-chat-ic" aria-hidden="true">💬</span>'
      + '<span class="mks-chat-tx"><b>' + esc(r.listing_title || "매물") + '</b>'
        + '<span>' + esc(r.buyer_name || "구매자") + ' · ' + esc(r.last_message_preview || "새 대화") + '</span></span>'
      + '<span class="mks-chat-side">'
        + (r.manager_requested ? '<em class="mks-chat-call">베오방음 요청됨</em>' : '')
        + (un > 0 ? '<em class="mks-chat-badge">' + (un > 99 ? "99+" : un) + '</em>' : '')
        + '<time>' + esc(timeAgo(r.last_message_at)) + '</time></span>'
    + '</button>';
  }
  function renderSellerChats(){
    var box = $("mks-chatbox");
    if (!box) return;
    var rooms = mks.chatRooms;
    if (!Array.isArray(rooms)) { box.innerHTML = ""; return; }
    var total = rooms.reduce(function(n, r){ return n + (Number(r.unread) || 0); }, 0);
    box.innerHTML = '<div class="mks-chat-head"><b>💬 1:1 채팅</b><span>' + (total > 0 ? "안 읽은 메시지 " + total + "건" : "새 메시지 없음") + '</span></div>'
      + (rooms.length
          ? rooms.map(sellerChatRowHTML).join("")
          : '<div class="mks-chat-empty">아직 받은 채팅 문의가 없습니다. 구매자가 채팅 문의를 보내면 여기에 표시되고, 안 읽은 메시지는 숫자로 알려드려요.</div>');
  }

  /* ---------- 관리자 ---------- */
  function openAdmin(){
    state.adminKey = state.adminKey || (function(){ try { return localStorage.getItem(ADMIN_KEY_STORE) || ""; } catch (e) { return ""; } })();
    if (!state.adminKey) {
      openModal("관리자", "사장님 전용 화면입니다.", adminLoginHTML());
      wireAdminLogin();
      return;
    }
    openModal("관리자", "매물 검수 · 문의 확인", '<p class="mk-state" id="mk-adm-loading"><span class="mk-spin"></span>불러오는 중입니다…</p>');
    adminFetch(true);
  }
  function adminLoginHTML(){
    return '<form class="mk-form" id="adm-form" novalidate>'
      + '<label class="mk-label">관리자 키<input class="mk-control" id="adm-key" type="password" autocomplete="off" placeholder="관리자 키를 입력하세요"></label>'
      + '<p class="mk-msg" id="adm-msg" hidden></p>'
      + '<div class="mk-foot"><button class="btn btn-ink" type="submit">확인</button></div>'
      + '<p class="mk-hint">이 기기에서는 한 번 입력하면 기억합니다. 공용 기기에서는 사용 후 로그아웃해 주세요.</p>'
    + '</form>';
  }
  /* ---------- 관리자 키 무차별 대입 완화 (2026-12-10) ----------
     틀린 키가 이어지면 시도 사이에 1초씩 지연을 걸고(최대 4초), 연속 5회 틀리면 60초 동안 입력을 잠근다.
     맞는 키는 지연도 잠금도 없이 그대로 통과한다 — 정상 로그인 흐름과 localStorage 세션은 그대로다.
     잠금 상태는 저장소에 남겨 새로고침·다른 관리자 화면에서도 그대로 적용된다. */
  var GATE_KEY = "beo-gate-key";
  var GATE_MAX = 5, GATE_LOCK_MS = 60000, GATE_STEP_MS = 1000;
  function gateRead(){
    try { var v = JSON.parse(localStorage.getItem(GATE_KEY) || "null") || {}; return { n: Number(v.n) || 0, u: Number(v.u) || 0 }; }
    catch (e) { return { n: 0, u: 0 }; }
  }
  function gateWrite(v){ try { localStorage.setItem(GATE_KEY, JSON.stringify(v)); } catch (e) {} }
  function gateInstall(o){
    var tick = null;
    function say(t){ if (o.say) { o.say(t); return; } if (o.msg) o.msg.textContent = t; }
    function off(b){ if (o.btn) o.btn.disabled = !!b; if (o.input) o.input.disabled = !!b; }
    function countdown(){
      clearInterval(tick);
      var draw = function(){
        var left = gateRead().u - Date.now();
        if (left <= 0){ clearInterval(tick); off(false); say(""); if (o.input) o.input.focus(); return; }
        off(true);
        say("시도가 많아 잠시 잠갔습니다. " + Math.ceil(left / 1000) + "초 뒤에 다시 시도해 주세요.");
      };
      draw();
      tick = setInterval(draw, 1000);
    }
    return {
      /* 잠겨 있으면 안내만 하고 false. 아니면 (실패가 쌓인 만큼) 지연 뒤 cb() */
      check: function(cb){
        var g = gateRead(), left = g.u - Date.now();
        if (left > 0){ countdown(); return false; }
        var wait = Math.min(g.n, 4) * GATE_STEP_MS;
        if (wait > 0){
          off(true); say("확인 중… (" + Math.ceil(wait / 1000) + "초)");
          setTimeout(function(){ off(false); cb(); }, wait);
          return true;
        }
        cb(); return true;
      },
      /* 실패 기록 — 5회째면 잠금. 돌려주는 값은 이번까지 연속 실패 수(잠겼으면 GATE_MAX) */
      fail: function(){
        var g = gateRead();
        g.n = (Number(g.n) || 0) + 1;
        if (g.n >= GATE_MAX){ g.n = 0; g.u = Date.now() + GATE_LOCK_MS; gateWrite(g); countdown(); return GATE_MAX; }
        gateWrite(g); return g.n;
      },
      pass: function(){ clearInterval(tick); gateWrite({ n: 0, u: 0 }); }
    };
  }

  function wireAdminLogin(){
    var form = $("adm-form");
    if (!form) return;
    var input = $("adm-key");
    var gate = gateInstall({
      input: input,
      btn: form.querySelector('button[type="submit"]'),
      say: function(t){ msg($("adm-msg"), t, "err"); }
    });
    form.addEventListener("submit", function(e){
      e.preventDefault();
      var key = (input.value || "").trim();
      if (!key) { msg($("adm-msg"), "관리자 키를 입력해 주세요.", "err"); return; }
      gate.check(function(){
        state.adminKey = key;
        msg($("adm-msg"), "확인 중…", "ok");
        adminFetch(false, function(ok, err){
          if (ok) {
            gate.pass();
            try { localStorage.setItem(ADMIN_KEY_STORE, key); } catch (err) {}
            renderAdmin();
            return;
          }
          state.adminKey = "";
          /* 서버에 못 닿은 것은 시도 횟수로 세지 않는다 — 키가 틀렸을 때만 */
          if (err && err !== "unauthorized") { msg($("adm-msg"), "불러오지 못했습니다. 다시 시도해 주세요.", "err"); return; }
          var n = gate.fail();
          if (n < GATE_MAX) msg($("adm-msg"), "관리자 키가 맞지 않습니다. (" + n + "/" + GATE_MAX + ")", "err");
        });
      });
    });
  }
  function adminFetch(fromSaved, done){
    rpc("market_admin", {p_key: state.adminKey, p_action: "list"}).then(function(res){
      if (!res || !res.ok) {
        if (done) return done(false, res && res.error);
        try { localStorage.removeItem(ADMIN_KEY_STORE); } catch (e) {}
        state.adminKey = "";
        openModal("관리자", "사장님 전용 화면입니다.", adminLoginHTML());
        wireAdminLogin();
        msg($("adm-msg"), res && res.error === "unauthorized" ? "관리자 키가 만료되었거나 맞지 않습니다. 다시 입력해 주세요." : "불러오지 못했습니다. 다시 시도해 주세요.", "err");
        return;
      }
      state.admin = res;
      if (done) return done(true);
      renderAdmin();
    }).catch(function(err){
      if (done) return done(false);
      var loading = $("mk-adm-loading");
      if (loading) loading.outerHTML = '<p class="mk-msg err" style="display:block">불러오지 못했습니다. ' + esc(err.message) + '</p>';
    });
  }
  function renderAdmin(){
    var d = state.admin || { listings: [], inquiries: [] };
    var pend = d.listings.filter(function(l){ return l.status === "pending"; });
    var news = d.inquiries.filter(function(i){ return i.status === "new"; });
    var tabs = [
      ["pending", "검수 대기 " + pend.length],
      ["all", "전체 매물 " + d.listings.length],
      ["inq", "문의 " + news.length]
    ];
    var head = '<div class="mk-adm-bar">'
      + '<div class="mk-tabs">' + tabs.map(function(t){ return '<button type="button" class="mk-tab" data-tab="' + t[0] + '" aria-pressed="' + (state.tab === t[0] ? "true" : "false") + '">' + t[1] + '</button>'; }).join("") + '</div>'
      + '<button type="button" class="mk-mini" id="adm-refresh">새로고침</button>'
      + '<button type="button" class="mk-mini danger" id="adm-logout">로그아웃</button>'
    + '</div>';
    var body = "";
    if (state.tab === "pending") {
      body = pend.length ? pend.map(function(l){ return adminCard(l); }).join("") : '<p class="mk-empty-line">검수 대기 중인 매물이 없습니다.</p>';
    } else if (state.tab === "all") {
      body = d.listings.length ? d.listings.map(function(l){ return adminCard(l); }).join("") : '<p class="mk-empty-line">등록된 매물이 없습니다.</p>';
    } else {
      body = d.inquiries.length ? d.inquiries.map(inqCard).join("") : '<p class="mk-empty-line">들어온 문의가 없습니다.</p>';
    }
    $("mk-modal-title").textContent = "관리자";
    $("mk-modal-desc").textContent = "매물 검수 · 문의 확인";
    $("mk-modal-desc").hidden = false;
    var box = $("mk-modal-body");
    box.innerHTML = head + body;
    Array.prototype.forEach.call(box.querySelectorAll("[data-tab]"), function(b){
      b.addEventListener("click", function(){ state.tab = b.getAttribute("data-tab"); renderAdmin(); });
    });
    var rf = $("adm-refresh");
    if (rf) rf.addEventListener("click", function(){ accountRefresh(); });
    var lo = $("adm-logout");
    if (lo) lo.addEventListener("click", function(){
      try { localStorage.removeItem(ADMIN_KEY_STORE); } catch (e) {}
      state.adminKey = ""; state.admin = null;
      closeModal();
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-set]"), function(b){
      b.addEventListener("click", function(){
        var id = b.getAttribute("data-id");
        var st = b.getAttribute("data-set");
        b.disabled = true;
        rpc("market_admin", {p_key: state.adminKey, p_action: "status", p_payload: {id: id, status: st}}).then(function(res){
          if (!res || !res.ok) throw new Error((res && res.error) || "변경 실패");
          accountRefresh();
        }).catch(function(err){ alert(err.message); b.disabled = false; });
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-del]"), function(b){
      b.addEventListener("click", function(){
        var id = b.getAttribute("data-del");
        if (!confirm("이 매물을 완전히 삭제할까요? 되돌릴 수 없습니다.")) return;
        b.disabled = true;
        rpc("market_admin", {p_key: state.adminKey, p_action: "delete", p_payload: {id: id}}).then(function(res){
          if (!res || !res.ok) throw new Error((res && res.error) || "삭제 실패");
          accountRefresh();
        }).catch(function(err){ alert(err.message); b.disabled = false; });
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-inq]"), function(b){
      b.addEventListener("click", function(){
        var id = b.getAttribute("data-inq");
        var st = b.getAttribute("data-inq-status");
        b.disabled = true;
        rpc("market_admin", {p_key: state.adminKey, p_action: "inquiry", p_payload: {id: id, status: st}}).then(function(res){
          if (!res || !res.ok) throw new Error((res && res.error) || "변경 실패");
          accountRefresh();
        }).catch(function(err){ alert(err.message); b.disabled = false; });
      });
    });
  }
  function accountRefresh(){
    adminFetch(false);
    load();
  }
  function adminCard(l){
    var acts = ["active","reserved","sold","hidden","pending"].map(function(st){
      return '<button type="button" class="mk-mini' + (l.status === st ? " on" : "") + '" data-set="' + st + '" data-id="' + esc(l.id) + '">' + esc(LABEL[st]) + '</button>';
    }).join("");
    var photos = Array.isArray(l.photos) ? l.photos : [];
    return '<div class="mk-adm-card">'
      + '<div class="t"><b>' + esc(l.title) + '</b><span class="mk-badge ' + esc(l.status === "active" ? "active" : l.status === "reserved" ? "reserved" : l.status === "sold" ? "sold" : l.status === "hidden" ? "hidden" : "pending") + '" style="position:static">' + esc(LABEL[l.status] || l.status) + '</span></div>'
      + '<div class="kv">'
        + '<span><b>브랜드</b> ' + esc(l.brand || "기타") + ' · <b>규격</b> ' + esc(spec(l)) + ' mm</span>'
        + '<span><b>위치</b> ' + esc(place(l)) + (l.floor_info ? ' · ' + esc(l.floor_info) : '') + (l.elevator ? ' · 엘리베이터 있음' : '') + '</span>'
        + '<span><b>희망가</b> ' + esc(won(l.price)) + ' · <b>등록</b> ' + esc(shortDate(l.created_at)) + ' · 사진 ' + photos.length + '장</span>'
        + '<span><b>판매자</b> ' + esc(l.seller_name || "-") + ' · <a href="tel:' + esc(String(l.seller_contact || "").replace(/[^0-9+]/g, "")) + '">' + esc(l.seller_contact || "-") + '</a></span>'
      + '</div>'
      + '<div class="acts">' + acts + '<button type="button" class="mk-mini danger" data-del="' + esc(l.id) + '">삭제</button></div>'
    + '</div>';
  }
  function inqCard(i){
    var st = i.status === "replied" ? "replied" : "new";
    return '<div class="mk-adm-card">'
      + '<div class="t"><b>' + esc(i.listing_title || "(삭제된 매물)") + '</b>'
        + '<span class="mk-badge ' + (st === "new" ? "active" : "sold") + '" style="position:static">' + (st === "new" ? "새 문의" : "확인 완료") + '</span></div>'
      + '<div class="kv">'
        + '<span><b>문의자</b> ' + esc(i.buyer_name) + ' · <a href="tel:' + esc(String(i.buyer_contact || "").replace(/[^0-9+]/g, "")) + '">' + esc(i.buyer_contact) + '</a></span>'
        + '<span><b>설치 희망</b> ' + esc([i.target_region, i.target_floor].filter(Boolean).join(" ") || "미기재") + ' · ' + esc(shortDate(i.created_at)) + '</span>'
      + '</div>'
      + (i.message ? '<div class="mk-inq">' + esc(i.message) + '</div>' : '')
      + '<div class="acts"><button type="button" class="mk-mini' + (st === "replied" ? " on" : "") + '" data-inq="' + esc(i.id) + '" data-inq-status="' + (st === "replied" ? "new" : "replied") + '">' + (st === "replied" ? "미확인으로 되돌리기" : "연락 완료로 표시") + '</button></div>'
    + '</div>';
  }

  /* ---------- 이벤트 연결 ---------- */
  var grid = $("mk-grid");
  if (grid) {
    grid.addEventListener("click", function(e){
      var b = e.target.closest("[data-id]");
      if (b) openDetail(b.getAttribute("data-id"));
    });
  }
  ["mk-brand","mk-type","mk-region","mk-status","mk-sort"].forEach(function(id){
    var el = $(id);
    if (el) el.addEventListener("change", render);
  });
  ["mk-register","mk-register-2"].forEach(function(id){
    var el = $(id);
    if (el) el.addEventListener("click", openRegister);
  });
  var mineBtn = $("mk-mine");
  if (mineBtn) mineBtn.addEventListener("click", openMyListings);

  /* ---------- 관리 링크(#manage=토큰)로 들어오면 바로 본인 인증 ---------- */
  function checkManageHash(){
    var m = (location.hash || "").match(/^#manage=([a-f0-9]{16,64})$/i);
    if (!m) return;
    var tok = m[1];
    try { history.replaceState(null, "", location.pathname + location.search + "#used"); } catch (e) {}
    openModal("내 매물 관리", "관리 링크로 본인 확인 중입니다…", '<p class="mk-state"><span class="mk-spin"></span>확인 중입니다…</p>');
    submitTokenAuth(tok);
  }
  checkManageHash();
  window.addEventListener("hashchange", function(){
    if (/^#manage=/.test(location.hash || "")) checkManageHash();
  });

  /* ---------- 중개 채팅 오버레이 이벤트 · #chat=<토큰> 링크 ---------- */
  var chatEl = $("mk-chat");
  if (chatEl) {
    chatEl.addEventListener("click", function(e){
      if (e.target.closest("[data-mkc-close]")) { closeChat(); return; }
      if (e.target.closest("#mkc-call")) { chatCallManager(); return; }
      var rt = e.target.closest("[data-mkc-retry]");
      if (rt) {
        var rid = Number(rt.getAttribute("data-mkc-retry"));
        var t = chat.msgs.filter(function(x){ return x.id === rid; })[0];
        if (t && t._failed) chatPost(t);
      }
    });
    var cform = $("mkc-form");
    if (cform) cform.addEventListener("submit", chatSubmit);
    var cinp = $("mkc-input");
    if (cinp) {
      cinp.addEventListener("input", chatGrowInput);
      cinp.addEventListener("keydown", function(e){
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); chatSubmit(); }
      });
    }
    var lcopy = $("mkc-link-copy");
    if (lcopy) lcopy.addEventListener("click", function(){
      var inp = $("mkc-link");
      if (!inp) return;
      copyPlain(inp.value, function(){ lcopy.textContent = "복사됨 ✓"; mkToast("채팅방 링크를 복사했어요"); });
    });
  }
  function checkChatHash(){
    var m = (location.hash || "").match(/^#chat=([a-f0-9]{16,64})$/i);
    if (!m) return;
    openChatBuyer(m[1]);
  }
  checkChatHash();
  window.addEventListener("hashchange", function(){
    if (/^#chat=/i.test(location.hash || "")) checkChatHash();
  });
  document.addEventListener("visibilitychange", function(){
    if (!document.hidden && chat.open) chatRefresh();
  });

  /* ---------- 최초 조회 — #used 섹션이 화면에 가까워질 때 1회 (승격 후 단일 스크롤 · 초기 외부 요청 0) ---------- */
  var mkLoaded = false;
  function mkRouteOn(){ return (location.hash || "").replace("#", "") === "used"; }
  function mkLoadOnce(){ if (mkLoaded) return; mkLoaded = true; load(); }
  if (mkRouteOn()) mkLoadOnce();
  window.addEventListener("hashchange", function(){
    if (mkRouteOn()) mkLoadOnce();
  });
  document.addEventListener("visibilitychange", function(){
    if (!document.hidden && mkRouteOn()) load();
  });
  (function(){
    var sec = document.getElementById("used");
    if (!sec || !("IntersectionObserver" in window)) return;
    var io = new IntersectionObserver(function(es){
      es.forEach(function(e){ if (e.isIntersecting) { mkLoadOnce(); io.disconnect(); } });
    }, { rootMargin: "400px 0px" });
    io.observe(sec);
  })();
})();
