/* 베오방음 · BEO ATELIER 견적서 문서 (공용, 2026-12-27)
   ---------------------------------------------------------------------------
   · care-beta.html 「견적서 보기 · PDF 저장」 모달과 care-admin.html 「확정 PDF 바로 만들기」가
     같은 양식 · 같은 문구를 쓴다. (admin.html 견적서 qiCanvas · QIC 크림 아이보리 × 딥 네이비 톤)
   · 이 파일은 HTML 문자열만 만든다 — 실제 값(금액·문 폭·옵션·결제·증빙)은 호출하는 쪽이
     하나의 정본(계약 코드 · 올인원 값)에서 읽어 넘긴다.
   · 공개 문구 금지어(두께 수치 표기 · 자재명 · 비용 관련 표현 등)를 쓰지 않는다.
*/
(function (root) {
  'use strict';

  var SUP = {
    name: '베오방음', rep: '이시영', regNo: '412-29-01799', tel: '010-3001-5906',
    addr: '경기도 김포시 김포한강10로133번길 127, 530-AC06호(구래동)',
    web: 'beosoundproof.com', bank: '기업은행', acct: '301-115608-04-019', holder: '이시영 (베오방음)'
  };

  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function won(n) { return Math.round(Number(n) || 0).toLocaleString('ko-KR'); }
  function wonTxt(n) { return won(n) + ' 원'; }
  /* 확정 금액(부가세 포함) → 공급가액 · 부가세 10% 분리 (admin.html moneySplit 과 같은 산식) */
  function splitTax(total, rate) {
    var t = Math.max(0, Math.round(Number(total) || 0));
    var r = (rate === 0) ? 0 : 0.1;
    var vat = r ? Math.round(t / 11) : 0;
    return { total: t, vat: vat, supply: t - vat, rate: r };
  }
  var WD = ['일', '월', '화', '수', '목', '금', '토'];
  function dateText(ds) {
    var m = String(ds || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return String(ds || '');
    var d = new Date(+m[1], +m[2] - 1, +m[3]);
    return (+m[1]) + '. ' + (+m[2]) + '. ' + (+m[3]) + '. (' + WD[d.getDay()] + ')';
  }
  function dateDot(ds) {
    var m = String(ds || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? (m[1] + '.' + m[2] + '.' + m[3]) : String(ds || '');
  }
  /* 메모의 설치일 "2027-01-05 오전" → "2027. 1. 5. (화) 오전" */
  function installText(raw) {
    var s = String(raw || '').trim();
    var m = s.match(/^(\d{4})-(\d{2})-(\d{2})\s*(.*)$/);
    if (!m) return s;
    var d = new Date(+m[1], +m[2] - 1, +m[3]);
    return (+m[1]) + '. ' + (+m[2]) + '. ' + (+m[3]) + '. (' + WD[d.getDay()] + ')' + (m[4] ? ' ' + m[4] : '');
  }
  /* 신규 제작 견적서 기본 유의사항 — admin.html qiNotesDefault('견적서', 신규설치) 와 같은 문구 */
  function notesNew(pay) {
    var pk = (pay === '카드결제') ? '결제' : '입금';
    return [
      '본 견적서의 유효기간은 작성일로부터 7일입니다.',
      '우천·폭설 등 기상 상황에 따라 시공 일정이 조정될 수 있으며, 그 경우 새 일정을 바로 안내드립니다.',
      '사다리차·양중이 필요한 경우 그 비용은 고객 부담입니다.',
      '시공 일정 변경이 필요하시면 가능한 한 이른 시점에 연락 주시기 바랍니다. 담당자가 확인 후 새 일정을 확정해 드립니다.',
      '계약금 ' + pk + ' 확인 후 바로 자재 재단이 시작됩니다. ' + pk + ' 확인 이후에는 치수·사양 변경 및 취소·환불이 어렵습니다.',
      '시공 완료일로부터 1년간 사후 관리를 제공합니다.'
    ];
  }

  var CSS = `
.atq-sheet{--navy:#14243A;--gold:#B09159;--goldInk:#8A6B3C;--goldInk2:#7A5C2E;--goldSoft:#D6C4A0;--cream:#FBF9F5;--cream2:#F5F0E6;--ink:#101315;--body:#3E4852;--mut:#666E75;--line:#E2DACB;--line2:#EDE6DA;
  background:var(--cream);color:var(--ink);border:1px solid var(--line);border-radius:14px;
  font-family:'Pretendard','Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo','Malgun Gothic',sans-serif;
  font-size:12.5px;line-height:1.6;letter-spacing:-.01em;word-break:keep-all;overflow-wrap:break-word;
  padding:22px 20px 18px;box-sizing:border-box;max-width:800px;margin:0 auto;text-align:left;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}
.atq-sheet *{box-sizing:border-box}
.atq-sheet p{margin:0}
.atq-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.atq-brand img{height:22px;width:auto;display:block}
.atq-brand span{display:block;margin-top:5px;font-size:9px;font-weight:700;letter-spacing:.14em;color:var(--body)}
.atq-meta{text-align:right;line-height:1.5;flex:none}
.atq-meta b{display:block;font-size:10.5px;font-weight:800;letter-spacing:.32em;color:var(--goldInk2)}
.atq-meta span{display:block;font-size:8.8px;font-weight:600;letter-spacing:.1em;color:var(--body)}
.atq-meta i{display:block;margin-top:3px;font-style:normal;font-size:11px;font-weight:700;color:var(--navy);letter-spacing:.02em}
.atq-title{display:flex;align-items:flex-end;justify-content:space-between;gap:10px 14px;flex-wrap:wrap;margin-top:10px}
.atq-title h1{margin:0;font-family:'Noto Serif KR','AppleMyungjo','NanumMyeongjo','Noto Serif CJK KR',Batang,serif;font-weight:400;font-size:32px;line-height:1.2;letter-spacing:.26em;color:var(--navy)}
.atq-title .atq-en{margin:4px 0 0;font-size:8px;font-weight:600;letter-spacing:.24em;color:var(--mut)}
.atq-dates{display:flex;gap:16px;margin:0 0 0 auto;text-align:right}
.atq-dates dt{font-size:8.5px;font-weight:700;letter-spacing:.16em;color:var(--mut)}
.atq-dates dd{margin:1px 0 0;font-size:11.5px;font-weight:700;color:var(--ink);white-space:nowrap}
.atq-headline{margin:10px 0 0;padding:8px 12px;border-left:3px solid var(--gold);background:var(--cream2);font-size:12px;font-weight:700;color:var(--navy);line-height:1.55}
.atq-band{display:grid;grid-template-columns:1.35fr 1fr 1fr 1.15fr;gap:0;margin-top:12px;background:var(--navy);border-left:3px solid var(--gold);color:#fff}
.atq-band > div{padding:10px 12px;border-left:1px solid rgba(255,255,255,.12);min-width:0}
.atq-band > div:first-child{border-left:0}
.atq-band span{display:block;font-size:9px;font-weight:700;letter-spacing:.16em;color:var(--goldSoft);line-height:1.4}
.atq-band b{display:block;margin-top:3px;font-size:19px;font-weight:800;letter-spacing:-.02em;line-height:1.25;font-variant-numeric:tabular-nums;white-space:nowrap}
.atq-band > div:not(:first-child) b{font-size:14.5px}
.atq-band i{display:block;margin-top:2px;font-style:normal;font-size:9px;color:rgba(255,255,255,.68);line-height:1.4}
.atq-sec{margin-top:16px}
.atq-sec > h2{display:flex;align-items:baseline;gap:8px;margin:0 0 8px;font-size:11.5px;font-weight:800;letter-spacing:.1em;color:var(--navy)}
.atq-sec > h2 i{font-style:normal;font-size:9px;font-weight:800;letter-spacing:.1em;color:var(--goldInk)}
.atq-sec > h2::after{content:"";flex:1;height:1px;background:var(--line2);transform:translateY(-3px)}
.atq-parties{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.atq-party{border:1px solid var(--line);background:#fff;padding:10px 12px 11px;border-top:3px solid var(--navy)}
.atq-party.cli{border-top-color:var(--gold)}
.atq-party h3{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 6px;padding-bottom:6px;border-bottom:1px solid var(--line2);font-size:10px;font-weight:800;letter-spacing:.14em;color:var(--navy)}
.atq-party.cli h3{color:var(--goldInk)}
.atq-party h3 small{font-size:7.5px;letter-spacing:.12em;color:var(--mut);font-weight:600}
.atq-party dl{margin:0;display:grid;gap:3px}
.atq-party dl > div{display:grid;grid-template-columns:72px minmax(0,1fr);gap:4px;font-size:11px;line-height:1.45}
.atq-party dt{color:var(--mut);font-weight:500}
.atq-party dd{margin:0;font-weight:700;color:var(--ink)}
.atq-party dl > div.atq-name dd{color:var(--navy);font-weight:800;font-size:12.5px}
.atq-tbl{width:100%;border-collapse:collapse;table-layout:fixed;background:#fff;border:1px solid var(--line2)}
.atq-tbl thead th{background:var(--navy);color:var(--goldSoft);font-size:9px;font-weight:700;letter-spacing:.1em;text-align:left;padding:7px 8px;white-space:nowrap}
.atq-tbl thead th.r{text-align:right}
.atq-tbl thead th.c{text-align:center}
.atq-tbl td{padding:9px 8px;border-top:1px solid var(--line2);vertical-align:top;font-size:11.5px;line-height:1.5}
.atq-tbl tbody tr:nth-child(even) td{background:var(--cream)}
.atq-tbl .c-name{width:20%;font-weight:800;color:var(--ink)}
.atq-tbl .c-spec{color:var(--body);font-size:10.8px}
.atq-tbl .c-qty{width:8%;text-align:center;color:var(--body)}
.atq-tbl .c-amt{width:25%;text-align:right;font-weight:800;color:var(--navy);white-space:nowrap;font-variant-numeric:tabular-nums}
.atq-opts{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:1fr 1fr;gap:5px 12px}
.atq-opts li{position:relative;padding-left:12px;font-size:11px;color:var(--body);line-height:1.5}
.atq-opts li::before{content:"";position:absolute;left:2px;top:7px;width:4px;height:4px;border-radius:50%;background:var(--gold)}
.atq-opts li b{color:var(--ink);font-weight:800;margin-right:5px}
.atq-memo{margin:8px 0 0;padding:8px 11px;background:var(--cream2);border:1px solid var(--line2);font-size:11px;color:var(--body);line-height:1.55}
.atq-memo b{color:var(--navy);margin-right:5px}
.atq-money{background:#fff;border:1px solid var(--line2)}
.atq-mrow{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:7px 12px;border-top:1px solid var(--line2);font-size:11.5px;color:var(--body)}
.atq-mrow:first-child{border-top:0}
.atq-mrow b{font-weight:700;color:var(--navy);font-variant-numeric:tabular-nums;white-space:nowrap}
.atq-mrow.sub span{color:var(--mut)}
.atq-mtotal{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-top:6px;background:var(--navy);border-left:3px solid var(--gold);color:#fff;padding:10px 14px}
.atq-mtotal span{font-size:10px;font-weight:700;letter-spacing:.14em;color:var(--goldSoft)}
.atq-mtotal b{font-size:21px;font-weight:800;letter-spacing:-.02em;white-space:nowrap;font-variant-numeric:tabular-nums}
.atq-taxnote{margin:6px 0 0;font-size:9.5px;color:var(--mut)}
.atq-pay{background:var(--cream2);border:1px solid var(--line);border-left:3px solid var(--gold);padding:10px 12px}
.atq-pay .lb{display:block;font-size:9px;font-weight:700;letter-spacing:.16em;color:var(--mut)}
.atq-pay .acct{display:block;margin-top:2px;font-size:16px;font-weight:800;color:var(--navy);letter-spacing:.02em}
.atq-pay .holder{display:block;font-size:10.5px;color:var(--mut);font-weight:600}
.atq-pay p{margin:6px 0 0;font-size:11px;color:var(--body);line-height:1.55}
.atq-pay p b{color:var(--navy);margin-right:5px}
.atq-notes{margin:0;padding:0;list-style:none;display:grid;gap:4px}
.atq-notes li{display:grid;grid-template-columns:20px minmax(0,1fr);gap:2px;font-size:10.8px;color:var(--body);line-height:1.55}
.atq-notes li i{font-style:normal;font-size:9px;font-weight:700;color:var(--goldInk);padding-top:1px}
.atq-links{margin-top:12px;padding:8px 11px;border:1px dashed var(--line);border-radius:8px;background:#fff;font-size:9.5px;color:var(--mut);line-height:1.6}
.atq-links b{display:block;font-size:8.5px;font-weight:800;letter-spacing:.12em;color:var(--goldInk);margin-top:4px}
.atq-links b:first-child{margin-top:0}
.atq-links .atq-url{display:block;color:var(--navy);text-decoration:none;word-break:break-all;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:9.3px}
.atq-sign{display:flex;justify-content:space-between;align-items:flex-end;gap:10px;margin-top:14px;padding-top:10px;border-top:1px solid var(--line)}
.atq-sign p{margin:0;font-size:10.5px;color:var(--body);line-height:1.55}
.atq-sign .sig{text-align:right;white-space:nowrap}
.atq-sign .sig span{display:block;font-size:8.5px;font-weight:700;color:var(--goldInk2);letter-spacing:.14em}
.atq-sign .sig b{display:block;font-size:11.5px;font-weight:800;color:var(--navy)}
.atq-sign .sig i{font-style:normal;font-weight:500;color:var(--goldInk)}
.atq-foot{display:flex;justify-content:space-between;gap:10px;margin-top:10px;padding-top:8px;border-top:1px solid var(--line2);font-size:8.6px;color:var(--mut);line-height:1.55}
.atq-foot .r{text-align:right;white-space:nowrap}
.atq-foot b{color:var(--navy);font-weight:800}
@media (max-width:480px){
  .atq-sheet{padding:16px 13px 14px;font-size:12px}
  .atq-title h1{font-size:26px;letter-spacing:.2em}
  .atq-band{grid-template-columns:1fr 1fr}
  .atq-band > div:nth-child(3){border-left:0}
  .atq-band > div:nth-child(n+3){border-top:1px solid rgba(255,255,255,.12)}
  .atq-band b{font-size:17px}
  .atq-band > div:not(:first-child) b{font-size:13.5px}
  .atq-parties{grid-template-columns:1fr}
  .atq-party dl > div{grid-template-columns:82px minmax(0,1fr)}
  .atq-opts{grid-template-columns:1fr}
  .atq-tbl thead th{padding:6px 5px;letter-spacing:.04em}
  .atq-tbl td{padding:8px 5px}
  .atq-tbl .c-name{width:24%}
  .atq-tbl .c-qty{width:9%}
  .atq-tbl .c-amt{width:27%}
  .atq-dates{gap:10px}
  .atq-dates{width:100%;justify-content:space-between;text-align:left;margin-left:0}
  .atq-dates > div + div{text-align:right}
  .atq-sign{flex-direction:column;align-items:flex-start}
  .atq-sign .sig{text-align:left}
  .atq-foot{flex-direction:column}
  .atq-foot .r{text-align:left}
}
@media print{
  .atq-sheet{width:210mm !important;max-width:none !important;min-height:297mm;border:0 !important;border-radius:0 !important;margin:0 auto !important;padding:13mm 13mm 11mm !important;font-size:12px}
  .atq-sheet a{color:inherit !important}
  .atq-sheet .atq-band,.atq-sheet .atq-mtotal,.atq-sheet .atq-tbl thead th{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
`;

  function ensureStyle() {
    if (typeof document === 'undefined') return;
    if (document.getElementById('beo-atelier-quote-css')) return;
    var st = document.createElement('style');
    st.id = 'beo-atelier-quote-css';
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  /* data: {
       kindEn:'QUOTATION', docNo, dateText, validText, title:'견 적 서', headline,
       band:{ total, deposit, balance, depositNote, install, installNote },
       customer:{ rows:[[label,value],...] },
       items:[{ name, spec, qty, amount }], extraItems:[{ label, spec, amount|'' }],
       options:[ string | {k,v} ], memo, pending:[...],
       deposit, balance, depositPaid, pay:{ title, main, sub, line, note },
       notes:[...], links:{ blueprint, sim }, stageLine, signNote
     } */
  function sheetHtml(d) {
    d = d || {};
    var t = splitTax(d.total);
    var cust = d.customer || {};
    var band = d.band || {};

    var supRows = ''
      + '<div><dt>상호</dt><dd>' + esc(SUP.name) + '</dd></div>'
      + '<div><dt>대표</dt><dd>' + esc(SUP.rep) + '</dd></div>'
      + '<div><dt>사업자등록번호</dt><dd>' + esc(SUP.regNo) + '</dd></div>'
      + '<div><dt>연락처</dt><dd>' + esc(SUP.tel) + '</dd></div>'
      + '<div><dt>주소</dt><dd>' + esc(SUP.addr) + '</dd></div>';
    var cliRows = (cust.rows || []).map(function (r, i) {
      return '<div' + (i === 0 ? ' class="atq-name"' : '') + '><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1] == null || r[1] === '' ? '-' : r[1]) + '</dd></div>';
    }).join('');

    var itemRows = (d.items || []).map(function (it) {
      return '<tr><td class="c-name">' + esc(it.name) + '</td><td class="c-spec">' + esc(it.spec || '') + '</td>'
        + '<td class="c-qty">' + esc(it.qty == null ? 1 : it.qty) + '</td>'
        + '<td class="c-amt">' + esc(won(it.amount)) + ' 원</td></tr>';
    }).join('');
    (d.extraItems || []).forEach(function (x) {
      var amt = Number(x.amount) || 0;
      itemRows += '<tr><td class="c-name">' + esc(x.label) + '</td><td class="c-spec">' + esc(x.spec || '선택 옵션') + '</td>'
        + '<td class="c-qty">1</td><td class="c-amt">' + (amt > 0 ? esc(won(amt)) + ' 원' : '별도 안내') + '</td></tr>';
    });

    var optsHtml = (d.options || []).filter(function (o) { return o && (typeof o === 'string' ? o.trim() : (o.v || '').trim()); }).map(function (o) {
      if (typeof o === 'string') return '<li>' + esc(o) + '</li>';
      var k = String(o.k || '').trim();
      var v = String(o.v || '').trim();
      /* describe() 값이 항목 이름을 다시 붙이거나 재단 코드(3자리)를 달고 오면 고객용으로 정리 */
      if (k && v.indexOf(k) === 0) v = v.slice(k.length).trim();
      v = v.replace(/\s*\(\d{3}\)/g, '').trim();
      return '<li><b>' + esc(k) + '</b>' + esc(v) + '</li>';
    }).join('');
    var pendHtml = (d.pending || []).filter(Boolean).map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('');

    var dep = Math.max(0, Math.round(Number(d.deposit) || 0));
    var bal = (d.balance != null) ? Math.max(0, Math.round(Number(d.balance) || 0)) : Math.max(0, t.total - dep);
    var showSplit = dep > 0;
    var moneyRows = ''
      + '<div class="atq-mrow"><span>공급가액</span><b>' + esc(won(t.supply)) + ' 원</b></div>'
      + '<div class="atq-mrow"><span>부가세 (10%)</span><b>' + esc(won(t.vat)) + ' 원</b></div>'
      + (showSplit ? '<div class="atq-mrow"><span>계약금' + (d.depositPaid ? ' (입금 확인)' : '') + '</span><b>' + esc(won(dep)) + ' 원</b></div>' : '')
      + (showSplit ? '<div class="atq-mrow sub"><span>잔금</span><b>' + esc(won(bal)) + ' 원</b></div>' : '');

    var pay = d.pay || {};
    var payHtml = ''
      + '<div class="atq-pay">'
      + '<span class="lb">' + esc(pay.title || '입 금 계 좌') + '</span>'
      + '<b class="acct">' + esc(pay.main || (SUP.bank + ' ' + SUP.acct)) + '</b>'
      + '<span class="holder">' + esc(pay.sub || ('예금주 ' + SUP.holder)) + '</span>'
      + (pay.line ? '<p><b>결제 방법 · 증빙</b>' + esc(pay.line) + '</p>' : '')
      + (pay.note ? '<p>' + esc(pay.note) + '</p>' : '')
      + '</div>';

    var notes = (d.notes || []).filter(function (x) { return String(x || '').trim(); }).map(function (s, i) {
      return '<li><i>' + ('0' + (i + 1)).slice(-2) + '</i><span>' + esc(s) + '</span></li>';
    }).join('');

    var links = d.links || {};
    var decUri = function (u) { try { return decodeURI(String(u)); } catch (e) { return String(u); } };
    var linksHtml = '';
    if (links.blueprint || links.sim) {
      linksHtml = '<div class="atq-links">'
        + (links.blueprint ? '<b>고객용 도면 · A-101 벽체 평면도</b><a class="atq-url" href="' + esc(links.blueprint) + '" target="_blank" rel="noopener">' + esc(decUri(links.blueprint)) + '</a>' : '')
        + (links.sim ? '<b>3D 미리보기</b><a class="atq-url" href="' + esc(links.sim) + '" target="_blank" rel="noopener">' + esc(decUri(links.sim)) + '</a>' : '')
        + '</div>';
    }

    var bandCells = ''
      + '<div><span>총 견적 금액</span><b>' + esc(won(t.total)) + ' 원</b><i>' + esc(band.totalNote || '부가세 포함') + '</i></div>'
      + '<div><span>계약금</span><b>' + (showSplit ? esc(won(dep)) + ' 원' : '—') + '</b><i>' + esc(band.depositNote || (showSplit ? (d.depositPaid ? '입금 확인 완료' : '입금 확인 전') : '계약금 미정')) + '</i></div>'
      + '<div><span>잔금</span><b>' + (showSplit ? esc(won(bal)) + ' 원' : '—') + '</b><i>' + esc(band.balanceNote || (showSplit ? '총 금액 − 계약금' : ' ')) + '</i></div>'
      + '<div><span>설치일</span><b style="font-size:13.5px">' + esc(band.install || '일정 조율 중') + '</b><i>' + esc(band.installNote || ' ') + '</i></div>';

    return '<article class="atq-sheet" data-atq-sheet>'
      + '<header class="atq-head">'
      + '<div class="atq-brand"><img src="assets/logo-horizontal.png" alt="베오방음 BEO SOUNDPROOF"></div>'
      + '<div class="atq-meta"><b>' + esc(d.kindEn || 'QUOTATION') + '</b><span>BEO ATELIER · SOUNDPROOF STUDIO</span><i>NO. ' + esc(d.docNo || '-') + '</i></div>'
      + '</header>'
      + '<div class="atq-title">'
      + '<div><h1>' + esc(d.title || '견 적 서') + '</h1><p class="atq-en">SUPPLY &amp; INSTALLATION QUOTATION</p></div>'
      + '<dl class="atq-dates">'
      + '<div><dt>작 성 일</dt><dd>' + esc(d.dateText || '-') + '</dd></div>'
      + '<div><dt>유 효 기 간</dt><dd>' + esc(d.validText || '작성일로부터 7일') + '</dd></div>'
      + '</dl>'
      + '</div>'
      + (d.headline ? '<p class="atq-headline">' + esc(d.headline) + '</p>' : '')
      + '<section class="atq-band">' + bandCells + '</section>'
      + '<section class="atq-sec"><h2><i>01</i>공급자 · 공급받는자</h2>'
      + '<div class="atq-parties">'
      + '<div class="atq-party sup"><h3>공 급 자 <small>SUPPLIER</small></h3><dl>' + supRows + '</dl></div>'
      + '<div class="atq-party cli"><h3>공 급 받 는 자 <small>CLIENT</small></h3><dl>' + cliRows + '</dl></div>'
      + '</div></section>'
      + '<section class="atq-sec"><h2><i>02</i>품목 및 산출내역</h2>'
      + '<table class="atq-tbl"><colgroup><col style="width:20%"><col><col style="width:8%"><col style="width:25%"></colgroup>'
      + '<thead><tr><th>품 명</th><th>규 격</th><th class="c">수량</th><th class="r">금 액</th></tr></thead>'
      + '<tbody>' + itemRows + '</tbody></table></section>'
      + (optsHtml ? '<section class="atq-sec"><h2><i>03</i>옵션 사항</h2><ul class="atq-opts">' + optsHtml + '</ul>'
        + (d.memo ? '<p class="atq-memo"><b>안내</b>' + esc(d.memo) + '</p>' : '') + '</section>' : (d.memo ? '<section class="atq-sec"><h2><i>03</i>안내 사항</h2><p class="atq-memo"><b>안내</b>' + esc(d.memo) + '</p></section>' : ''))
      + (pendHtml ? '<p class="atq-taxnote" style="margin-top:6px">· ' + esc((d.pending || []).join(' · ')) + '</p>' : '')
      + '<section class="atq-sec"><h2><i>04</i>금액</h2>'
      + '<div class="atq-money">' + moneyRows + '</div>'
      + '<div class="atq-mtotal"><span>총 견적 금액 · 부가세 포함</span><b>' + esc(won(t.total)) + ' 원</b></div>'
      + '<p class="atq-taxnote">공급가액과 부가세를 분리 표기 · 부가세 10% 포함 금액입니다.</p></section>'
      + '<section class="atq-sec"><h2><i>05</i>결제 안내</h2>' + payHtml + '</section>'
      + (notes ? '<section class="atq-sec"><h2><i>06</i>안내 및 유의사항</h2><ol class="atq-notes">' + notes + '</ol></section>' : '')
      + linksHtml
      + '<div class="atq-sign"><p>' + esc(d.stageLine || '위 확정 사양 그대로 시공됩니다. 다른 점이 있으면 010-3001-5906으로 연락 주세요.') + '</p>'
      + '<div class="sig"><span>BEO SOUNDPROOF</span><b>베오방음 · 대표 이시영 <i>(인)</i></b></div></div>'
      + '<footer class="atq-foot"><div>' + esc(SUP.name) + ' · 대표 ' + esc(SUP.rep) + ' · 사업자등록번호 ' + esc(SUP.regNo)
      + '<br>' + esc(SUP.addr) + '</div>'
      + '<div class="r"><b>' + esc(SUP.tel) + '</b><br>' + esc(SUP.web) + '</div></footer>'
      + '</article>';
  }

  root.BEOAtelierQuote = {
    SUP: SUP, esc: esc, won: won, wonTxt: wonTxt, splitTax: splitTax,
    dateText: dateText, dateDot: dateDot, installText: installText, notesNew: notesNew,
    CSS: CSS, ensureStyle: ensureStyle, sheetHtml: sheetHtml
  };
})(typeof window !== 'undefined' ? window : this);
