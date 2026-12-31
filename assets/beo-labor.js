/* =========================================================================
   BEO SOUNDPROOF — 관리자 전용 '인력 · 일당' 기록 (관리자 전용 · 2026-12-22)
   -------------------------------------------------------------------------
   admin.html 이 이 파일 하나만 본다.
   고객 화면(relocation.html · relocation-beta.html · care-beta.html · care-doc.html)에는
   포함하지 않는다 — 고객 케어 RPC(get_customer_care)도 허용 태그 화이트리스트 밖이다.

   저장 방식 — 새 DB 컬럼 없이 기존 relocation_quotes.memo 의 [인건비] 태그 한 줄.
     [인건비] 박사장님:440000:tax|이한용:200000:cash
   · 기존 [제시]·[금액]·[일당] 태그와 같은 방식이라 relocation_admin update(memo 허용 컬럼)로
     바로 서버에 저장된다 → Supabase SQL 실행 없이 머지 즉시 동작.
   · 세그먼트 형식: 이름:일당(원):구분(tax=세금계산서 · cash=현금) — 세그먼트 구분은 |
   · 일당이 0원인 행은 줄에 적지 않는다(미입력 건은 조용히 비움).

   지급 상태 — 새 줄 [인건비지급] 이름:금액:YYYY-MM-DD|… (지급 완료된 행만 · 없는 행 = 미지급)
   · 2026-12-25 Phase 1 — [인건비] 줄은 그대로 두고 지급 줄을 하나 더한다(스키마 변경 0).
     이름 + 금액이 [인건비] 행과 같을 때만 지급으로 본다 — 금액을 고치면 자동으로 미지급으로 돌아간다.
   ========================================================================= */
(function (root) {
  "use strict";
  var TAG = "[인건비]";
  var PAID_TAG = "[인건비지급]";
  var TYPES = { cash: "현금", tax: "세금계산서" };
  /* 기본 빠른 선택 — 실제 인력만 (2026-12-31) */
  var QUICK = ["박 사장님", "이한용"];
  /* 사람 목록 숨김 — 칩·프리셋·입력 제안에서만 빼고, 과거 일정의 [인건비] 기록은 건드리지 않는다 */
  var HIDDEN_KEY = "beo_hidden_workers_v1";

  function digits(v){ return String(v == null ? "" : v).replace(/[^0-9]/g, ""); }
  function num(v){
    if (typeof v === "number") return isFinite(v) && v > 0 ? Math.round(v) : 0;
    var d = digits(v);
    if (!d) return 0;
    var n = Number(d);
    return isFinite(n) ? Math.round(n) : 0;
  }
  function esc(v){
    return String(v == null ? "" : v).replace(/[&<>"']/g, function(c){
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  /* 이름 — 구분자(| · :)·줄바꿈을 없애고 짧게 */
  function cleanName(v){
    return String(v == null ? "" : v).replace(/[|\r\n:]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 24);
  }
  function normType(v){
    var s = String(v == null ? "" : v).trim().toLowerCase();
    if (s === "tax" || /세금|계산서/.test(s)) return "tax";
    return "cash";
  }
  function typeLabel(t){ return TYPES[normType(t)] || TYPES.cash; }
  function comma(v){ var n = num(v); return n ? n.toLocaleString("ko-KR") : ""; }

  /* 배열 정리 — {name, amount, type} 모양으로 */
  function norm(list){
    var out = [];
    (Array.isArray(list) ? list : []).forEach(function(c){
      if (!c || typeof c !== "object") return;
      var name = cleanName(c.name);
      var amount = num(c.amount);
      if (!name && !amount) return;
      out.push({ name: name, amount: amount, type: normType(c.type) });
    });
    return out;
  }

  /* 줄 하나("[인건비] ...") 해석 → [{name, amount, type}] 또는 null */
  function parseTag(text){
    var body = String(text || "").replace(/^\s*\[인건비\]\s*/, "").trim();
    if (!body) return null;
    var out = [];
    body.split("|").forEach(function(seg){
      seg = String(seg || "").trim();
      if (!seg) return;
      var bits = seg.split(":");
      var type = "cash";
      var last = (bits[bits.length - 1] || "").trim().toLowerCase();
      if (/^(tax|세금계산서|계산서)$/.test(last)){ type = "tax"; bits.pop(); }
      else if (/^(cash|현금)$/.test(last)){ type = "cash"; bits.pop(); }
      var amtRaw = bits.length > 1 ? bits.pop() : "";
      var amount = num(amtRaw);
      var name = cleanName(bits.join(":"));
      if (!amount && !name) return;
      out.push({ name: name, amount: amount, type: type });
    });
    return out.length ? out : null;
  }

  /* 메모 전체에서 [인건비] 줄 찾기 → 배열 또는 null */
  function fromMemo(memo){
    var lines = String(memo || "").split(/\r?\n/);
    for (var i = 0; i < lines.length; i++){
      if (lines[i].trim().indexOf(TAG) === 0) return parseTag(lines[i]);
    }
    return null;
  }

  /* 배열 → "[인건비] ..." 한 줄. 일당이 있는 사람이 하나도 없으면 "" (줄 자체를 만들지 않는다) */
  function line(crews){
    var parts = [];
    (Array.isArray(crews) ? crews : []).forEach(function(c){
      if (!c) return;
      var amt = num(c.amount);
      if (!amt) return;
      var nm = cleanName(c.name) || "인력";
      parts.push(nm + ":" + amt + ":" + normType(c.type));
    });
    return parts.length ? TAG + " " + parts.join("|") : "";
  }

  /* ---------- [인건비지급] — 지급 완료된 행만 이름:금액:YYYY-MM-DD (없는 행 = 미지급)
     [인건비] 줄은 한 글자도 바꾸지 않는다. 같은 견적 안에서 이름 + 금액이 모두 맞는 [인건비] 행에만
     지급 표시가 붙는다 — 금액을 나중에 고치거나 행을 지우면 매칭이 깨져 자동으로 미지급이 된다. */
  function normDate(v){
    var m = String(v == null ? "" : v).trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return "";
    var dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    if (dt.getFullYear() !== Number(m[1]) || dt.getMonth() !== Number(m[2]) - 1 || dt.getDate() !== Number(m[3])) return "";
    return m[1] + "-" + m[2] + "-" + m[3];
  }
  function paidNorm(list){
    var out = [];
    (Array.isArray(list) ? list : []).forEach(function(p){
      if (!p || typeof p !== "object") return;
      var name = cleanName(p.name);
      var amount = num(p.amount);
      if (!name && !amount) return;
      out.push({ name: name, amount: amount, date: normDate(p.date) });
    });
    return out;
  }
  function parsePaidTag(text){
    var body = String(text || "").replace(/^\s*\[인건비지급\]\s*/, "").trim();
    if (!body) return [];
    var out = [];
    body.split("|").forEach(function(seg){
      seg = String(seg || "").trim();
      if (!seg) return;
      var bits = seg.split(":");
      var date = normDate(bits[bits.length - 1]);
      if (date) bits.pop();
      var amtRaw = bits.length > 1 ? bits.pop() : "";
      var amount = num(amtRaw);
      var name = cleanName(bits.join(":"));
      if (!name && !amount) return;
      out.push({ name: name, amount: amount, date: date });
    });
    return out;
  }
  function paidFromMemo(memo){
    var lines = String(memo || "").split(/\r?\n/);
    for (var i = 0; i < lines.length; i++){
      if (lines[i].trim().indexOf(PAID_TAG) === 0) return parsePaidTag(lines[i]);
    }
    return [];
  }
  /* 지급 표시를 현재 [인건비] 행과 맞춘다 — 이름 + 금액이 모두 맞는 것만 남긴다(안전한 실패 = 미지급) */
  function paidMatch(crews, paid){
    var crewsN = norm(crews);
    var out = [];
    paidNorm(paid).forEach(function(p){
      var hit = false;
      for (var i = 0; i < crewsN.length; i++){
        if (crewsN[i].amount > 0 && crewsN[i].name === p.name && crewsN[i].amount === p.amount){ hit = true; break; }
      }
      if (!hit) return;
      if (!out.some(function(x){ return x.name === p.name && x.amount === p.amount; })) out.push(p);
    });
    return out;
  }
  /* [인건비지급] 한 줄 — 현재 행과 매칭되는 지급 건만 적는다(저장 시 매칭 안 되는 줄 자동 정리) */
  function paidLine(crews, paid){
    var m = paidMatch(crews, paid);
    if (!m.length) return "";
    return PAID_TAG + " " + m.map(function(p){
      return p.name + ":" + p.amount + (p.date ? ":" + p.date : "");
    }).join("|");
  }
  function paidTotal(crews, paid){
    return paidMatch(crews, paid).reduce(function(s, p){ return s + p.amount; }, 0);
  }
  function paidCount(crews, paid){
    var crewsN = norm(crews);
    var m = paidMatch(crewsN, paid);
    var n = 0;
    crewsN.forEach(function(c){
      if (c.amount > 0 && m.some(function(p){ return p.name === c.name && p.amount === c.amount; })) n++;
    });
    return n;
  }
  /* 메모에서 기존 [인건비] 줄을 빼고 새 줄을 붙인다(값이 비면 줄만 지운다) */
  function withMemo(memo, crews){
    var kept = String(memo || "").split(/\r?\n/).filter(function(l){
      return l.trim().indexOf(TAG) !== 0;
    });
    var ln = line(crews);
    if (ln) kept.push(ln);
    return kept.join("\n").trim();
  }

  function total(crews){
    var t = 0;
    (Array.isArray(crews) ? crews : []).forEach(function(c){ t += num(c && c.amount); });
    return t;
  }

  /* 640,000 → "64만" · 445,000 → "44.5만" · 9,000 → "9,000원" */
  function man(v){
    var n = num(v);
    if (!n) return "";
    if (n < 10000) return n.toLocaleString("ko-KR") + "원";
    var r = Math.round((n / 10000) * 10) / 10;
    return (r % 1 === 0 ? String(Math.round(r)) : String(r)) + "만";
  }

  /* "박 사장님 44만(세금계산서) · 이한용 20만(현금)" */
  function text(crews){
    return norm(crews).filter(function(c){ return c.amount > 0; }).map(function(c){
      return (c.name || "인력") + " " + man(c.amount) + "(" + typeLabel(c.type) + ")";
    }).join(" · ");
  }

  /* 목록 카드용 컴팩트 뱃지 — 일당이 없으면 빈 문자열 */
  function badgeHtml(crews){
    var t = total(crews);
    if (!t) return "";
    var tip = text(crews);
    return '<span class="spay-labor" title="' + esc("일당 합계 " + t.toLocaleString("ko-KR") + "원" + (tip ? " · " + tip : "")) + '">'
      + '👷 일당 <b>' + esc(man(t)) + '</b></span>';
  }

  /* 숫자 입력칸 — 천단위 콤마 표시 (type=text inputmode=numeric) */
  function bindMoneyInput(el){
    if (!el || el.getAttribute("data-labor-money") === "1") return;
    el.setAttribute("data-labor-money", "1");
    el.addEventListener("input", function(){
      var raw = String(el.value || "");
      var caret = (typeof el.selectionStart === "number") ? el.selectionStart : raw.length;
      var before = raw.slice(0, caret).replace(/[^0-9]/g, "").length;
      var d = raw.replace(/[^0-9]/g, "").slice(0, 12);
      el.value = d ? Number(d).toLocaleString("ko-KR") : "";
      var pos = 0, seen = 0;
      while (pos < el.value.length && seen < before){
        if (/[0-9]/.test(el.value.charAt(pos))) seen++;
        pos++;
      }
      try { el.setSelectionRange(pos, pos); } catch (e) {}
    });
  }

  /* ---------- 사람 목록 숨김 (2026-12-31) — localStorage 이름 배열 · 화면 목록에서만 제외 ---------- */
  function hiddenLoad(){
    var out = [];
    try {
      var raw = (typeof localStorage !== "undefined") ? JSON.parse(localStorage.getItem(HIDDEN_KEY) || "[]") : [];
      (Array.isArray(raw) ? raw : []).forEach(function(x){
        var nm = cleanName(x);
        if (nm && out.indexOf(nm) < 0) out.push(nm);
      });
    } catch (e) {}
    return out;
  }
  function hiddenSave(list){
    var out = [];
    (Array.isArray(list) ? list : []).forEach(function(x){
      var nm = cleanName(x);
      if (nm && out.indexOf(nm) < 0) out.push(nm);
    });
    try { if (typeof localStorage !== "undefined") localStorage.setItem(HIDDEN_KEY, JSON.stringify(out)); } catch (e) {}
    return out;
  }
  function hiddenHas(name){
    var nm = cleanName(name);
    if (!nm) return false;
    return hiddenLoad().indexOf(nm) >= 0;
  }
  function hiddenAdd(name){
    var nm = cleanName(name);
    if (!nm) return hiddenLoad();
    var list = hiddenLoad();
    if (list.indexOf(nm) < 0) list.push(nm);
    return hiddenSave(list);
  }
  function hiddenRemove(name){
    var nm = cleanName(name);
    if (!nm) return hiddenLoad();
    return hiddenSave(hiddenLoad().filter(function(n){ return n !== nm; }));
  }
  /* 이름 문자열 또는 {name} 객체 목록에서 숨긴 이름만 뺀다 */
  function hiddenFilter(list){
    var hid = hiddenLoad();
    if (!hid.length) return Array.isArray(list) ? list : [];
    return (Array.isArray(list) ? list : []).filter(function(x){
      var nm = cleanName(x && typeof x === "object" ? x.name : x);
      return !nm || hid.indexOf(nm) < 0;
    });
  }

  var api = {
    TAG: TAG, PAID_TAG: PAID_TAG, TYPES: TYPES, QUICK: QUICK, HIDDEN_KEY: HIDDEN_KEY,
    hiddenLoad: hiddenLoad, hiddenSave: hiddenSave, hiddenHas: hiddenHas,
    hiddenAdd: hiddenAdd, hiddenRemove: hiddenRemove, hiddenFilter: hiddenFilter,
    digits: digits, num: num, comma: comma, cleanName: cleanName,
    normType: normType, typeLabel: typeLabel, norm: norm,
    parseTag: parseTag, fromMemo: fromMemo, line: line, withMemo: withMemo,
    normDate: normDate, paidNorm: paidNorm, parsePaidTag: parsePaidTag, paidFromMemo: paidFromMemo,
    paidMatch: paidMatch, paidLine: paidLine, paidTotal: paidTotal, paidCount: paidCount,
    total: total, man: man, text: text, badgeHtml: badgeHtml, bindMoneyInput: bindMoneyInput
  };
  root.BEO_LABOR = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
