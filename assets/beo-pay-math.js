/* ============================================================
   BEO PAY MATH — 계약금 · 잔금 정산 단일 정본 (2026-12-28 대표 확정)
   ------------------------------------------------------------
   · 계약금(deposit) = 항상 "기본 트림(옵션 추가 전)" 가격의 50% 고정.
       - 계약서 · DB에 기록된 계약금(rec)이 있으면 그 금액을 고정값으로 쓴다(예: 3,200,000 → 1,600,000).
       - 기록이 없으면 기본 트림 가격의 50%(내림)를 쓴다. 옵션 추가금이 붙어도 계약금은 오르지 않는다.
   · 옵션 추가금(option add) = 총액과 잔금에만 더한다.
       total   = base + add
       balance = total − deposit
   · 기본 3,200,000 + 옵션 0      → 총액 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000
   · 기본 3,200,000 + 옵션 240,000 → 총액 3,440,000 / 계약금 1,600,000 / 잔금 1,840,000
   ============================================================ */
(function (root) {
  "use strict";
  var VERSION = "20261228a";
  function n(v) {
    if (typeof v === "number") return isFinite(v) ? Math.round(v) : 0;
    var x = Math.round(Number(String(v == null ? "" : v).replace(/[^0-9.-]/g, "")) || 0);
    return isFinite(x) ? x : 0;
  }
  /* 기본 트림(base)과 기록 계약금(rec)으로 계약금을 정한다 — 옵션 추가금(add)은 보지 않는다 */
  function depositOf(base, rec) {
    var b = Math.max(0, n(base));
    var r = n(rec);
    if (r > 0) return r;
    return Math.floor(b / 2);
  }
  function calc(base, add, rec) {
    var b = Math.max(0, n(base));
    var a = Math.max(0, n(add));
    var total = b + a;
    var dep = depositOf(b, rec);
    if (dep > total) dep = total;
    var bal = Math.max(0, total - dep);
    return { base: b, add: a, total: total, deposit: dep, balance: bal, depositFixed: true };
  }
  function won(v) {
    var x = n(v);
    return String(x).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  var api = { VERSION: VERSION, calc: calc, depositOf: depositOf, num: n, won: won };
  root.BEO_PAY = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : this);
