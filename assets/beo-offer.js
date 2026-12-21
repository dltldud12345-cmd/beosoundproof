/* =========================================================================
   BEO SOUNDPROOF — 관리자 전용 '제시가'(고객에게 제시한 금액 · 최종 확정가) 기록
   -------------------------------------------------------------------------
   admin.html · relocation-admin.html 이 이 파일 하나만 본다.
   고객 화면(relocation.html · relocation-beta.html · care-beta.html)에는 포함하지 않는다.

   저장 방식 — 새 DB 컬럼 없이 기존 relocation_quotes.memo 의 [제시] 태그 한 줄.
     [제시] 제시 990,000 · 확정 950,000 · 2026-12-22 · 메모: 할인 사유·조건
   · 기존 [금액]·[승인] 태그와 같은 방식이라 relocation_admin update(memo 허용 컬럼)로
     바로 서버에 저장된다 → Supabase SQL 실행 없이 머지 즉시 동작.
   · 고객 케어(get_customer_care)는 허용 태그만 내보내므로 [제시] 줄은 고객에게 가지 않는다.
   · 제시가·확정가가 모두 없으면 줄을 남기지 않는다(미입력 건은 조용히 비움).
   ========================================================================= */
(function (root) {
  "use strict";
  var TAG = "[제시]";

  function digits(v){ return String(v == null ? "" : v).replace(/[^0-9]/g, ""); }
  function num(v){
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
  function pad2(n){ return String(n).padStart(2, "0"); }
  function todayYmd(){
    var d = new Date();
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  }
  /* 실제 달력에 있는 YYYY-MM-DD 만 날짜로 인정 */
  function validDay(v){
    var s = String(v == null ? "" : v).trim();
    var m = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return "";
    var y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    var dt = new Date(y, mo - 1, d);
    if (dt.getFullYear() !== y || dt.getMonth() !== mo - 1 || dt.getDate() !== d) return "";
    return m[1] + "-" + m[2] + "-" + m[3];
  }
  function comma(v){ var n = num(v); return n ? n.toLocaleString("ko-KR") : ""; }

  /* 줄 하나("[제시] ...") 해석 → { price, final, date, memo } 또는 null */
  function parseTag(text){
    var body = String(text || "").replace(/^\s*\[제시\]\s*/, "").trim();
    if (!body) return null;
    var mp = body.match(/제시\s*([\d,]+)/);
    var mf = body.match(/확정\s*([\d,]+)/);
    var md = body.match(/(\d{4}-\d{2}-\d{2})/);
    var mm = body.match(/메모:\s*(.+)$/);
    var price = mp ? num(mp[1]) : 0;
    var final = mf ? num(mf[1]) : 0;
    if (!price && !final) return null;
    return { price: price, final: final, date: md ? md[1] : "", memo: mm ? mm[1].trim() : "" };
  }
  /* 메모 전체에서 [제시] 줄 찾기 → offer 또는 null */
  function fromMemo(memo){
    var lines = String(memo || "").split(/\r?\n/);
    for (var i = 0; i < lines.length; i++){
      if (lines[i].trim().indexOf(TAG) === 0) return parseTag(lines[i]);
    }
    return null;
  }
  /* offer → "[제시] ..." 한 줄. 제시가·확정가가 모두 없으면 "" (줄 자체를 만들지 않는다) */
  function line(o){
    if (!o) return "";
    var price = num(o.price), final = num(o.final);
    if (!price && !final) return "";
    var parts = [];
    if (price) parts.push("제시 " + price.toLocaleString("ko-KR"));
    if (final) parts.push("확정 " + final.toLocaleString("ko-KR"));
    var day = validDay(o.date);
    if (day) parts.push(day);
    var memo = String(o.memo == null ? "" : o.memo).replace(/[\r\n]+/g, " ").trim().slice(0, 160);
    if (memo) parts.push("메모: " + memo);
    return TAG + " " + parts.join(" · ");
  }
  /* 메모에서 기존 [제시] 줄을 빼고 새 줄을 붙인다(값이 비면 줄만 지운다) */
  function withMemo(memo, o){
    var kept = String(memo || "").split(/\r?\n/).filter(function(l){
      return l.trim().indexOf(TAG) !== 0;
    });
    var ln = line(o);
    if (ln) kept.push(ln);
    return kept.join("\n").trim();
  }
  /* 990,000 → "99만" · 995,000 → "99.5만" · 9,000 → "9,000원" */
  function man(v){
    var n = num(v);
    if (!n) return "";
    if (n < 10000) return n.toLocaleString("ko-KR") + "원";
    var r = Math.round((n / 10000) * 10) / 10;
    return (r % 1 === 0 ? String(Math.round(r)) : String(r)) + "만";
  }
  function text(o){
    if (!o) return "";
    var a = [];
    if (num(o.price)) a.push("제시 " + man(o.price));
    if (num(o.final)) a.push("확정 " + man(o.final));
    return a.join(" · ");
  }
  /* 목록 카드용 컴팩트 뱃지 HTML — 값이 없으면 빈 문자열(미입력 건은 조용히 비움) */
  function badgeHtml(o){
    if (!o) return "";
    var out = "";
    if (num(o.price)) out += '<span class="offer-badge" title="제시가 ' + esc(num(o.price).toLocaleString("ko-KR")) + '원' + (o.date ? ' · ' + esc(o.date) : '') + '">제시 ' + esc(man(o.price)) + '</span>';
    if (num(o.final)) out += '<span class="offer-badge final" title="최종 확정가 ' + esc(num(o.final).toLocaleString("ko-KR")) + '원">확정 ' + esc(man(o.final)) + '</span>';
    return out;
  }
  /* 숫자 입력칸 — 천단위 콤마 표시 (type=text inputmode=numeric) */
  function bindMoneyInput(el){
    if (!el || el.getAttribute("data-offer-money") === "1") return;
    el.setAttribute("data-offer-money", "1");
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
  /* 입력칸 4칸(제시가·확정가·제시일·메모) → offer 객체. 제시가·확정가 둘 다 비면 null */
  function fromInputs(priceRaw, finalRaw, dateRaw, memoRaw){
    var price = num(priceRaw), final = num(finalRaw);
    if (!price && !final) return null;
    return {
      price: price,
      final: final,
      date: validDay(dateRaw) || "",
      memo: String(memoRaw == null ? "" : memoRaw).replace(/[\r\n]+/g, " ").trim().slice(0, 160)
    };
  }

  var api = {
    TAG: TAG, digits: digits, num: num, comma: comma, todayYmd: todayYmd, validDay: validDay,
    parseTag: parseTag, fromMemo: fromMemo, line: line, withMemo: withMemo,
    man: man, text: text, badgeHtml: badgeHtml, bindMoneyInput: bindMoneyInput, fromInputs: fromInputs
  };
  root.BEO_OFFER = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
