/* =====================================================================
 * notify-telegram 단위 테스트 (외부 발송 0 — fetch 는 전부 가짜)
 * ---------------------------------------------------------------------
 * 실행 (Node 22.6+ / 23.6+ · TypeScript 네이티브 실행):
 *   node supabase/functions/notify-telegram/test.ts
 * 실행 (Deno 2):
 *   deno run --allow-env supabase/functions/notify-telegram/test.ts
 *
 * 검증 항목
 *   1) HTML escape · 긴 본문 절삭(4096)
 *   2) 다중 chat_id 분리·중복 제거
 *   3) 시크릿 불일치 401 · 설정 누락 500 · GET 405
 *   4) 신규 제작 vs 이전설치 분기 (brand '[신규부스]' / from_region '신규설치')
 *   5) 5종 이벤트 메시지 (이전설치·신규·매물·채팅방·케어문의 + 보강 조회)
 *   6) 텔레그램 API 오류 → 502 + retry_after
 *   7) 로그 전화번호 마스킹 (원문 0)
 * ===================================================================== */
import {
  VERSION,
  escapeHtml,
  clipText,
  clampHtml,
  formatPhone,
  maskPhone,
  parseChatIds,
  formatKst,
  scopeFromMemo,
  isNewBoothQuote,
  classifyEvent,
  buildMessage,
  createHandler,
  MAX_MESSAGE,
} from "./index.ts";

let pass = 0, fail = 0;
const failures: string[] = [];

function ok(cond: boolean, name: string, detail = "") {
  if (cond) { pass++; console.log("  ✓ " + name); }
  else { fail++; failures.push(name + (detail ? " — " + detail : "")); console.log("  ✗ " + name + (detail ? " — " + detail : "")); }
}

function eq(actual: any, expected: any, name: string) {
  ok(JSON.stringify(actual) === JSON.stringify(expected), name, `got ${JSON.stringify(actual)} expected ${JSON.stringify(expected)}`);
}

/* ---------- 가짜 텔레그램/PostgREST ---------- */
interface Call { url: string; init: any; body: any }
function makeMockFetch(opts: {
  telegram?: (body: any, call: Call) => { status?: number; json: any };
  rest?: (url: string) => any[] | null;
} = {}) {
  const calls: Call[] = [];
  const fn = async (url: any, init: any = {}) => {
    const u = String(url);
    let body: any = null;
    try { body = init.body ? JSON.parse(init.body) : null; } catch { body = init.body; }
    const call: Call = { url: u, init, body };
    calls.push(call);
    if (u.startsWith("https://api.telegram.org/")) {
      const r = opts.telegram ? opts.telegram(body, call) : { status: 200, json: { ok: true, result: { message_id: 1 } } };
      return new Response(JSON.stringify(r.json), { status: r.status ?? 200, headers: { "Content-Type": "application/json" } });
    }
    if (u.includes("/rest/v1/")) {
      const rows = opts.rest ? opts.rest(u) : null;
      return new Response(JSON.stringify(rows ?? []), { status: rows ? 200 : 404, headers: { "Content-Type": "application/json" } });
    }
    throw new Error("unexpected fetch: " + u);
  };
  return { fn: fn as unknown as typeof fetch, calls };
}

const ENV_BASE: Record<string, string> = {
  TELEGRAM_BOT_TOKEN: "123456:TEST-TOKEN",
  TELEGRAM_CHAT_ID: "111111111,222222222",
  TELEGRAM_WEBHOOK_SECRET: "s3cret-webhook-value",
};
function envOf(map: Record<string, string> = ENV_BASE) {
  return (k: string) => map[k] ?? "";
}
function makeReq(body: any, headers: Record<string, string> = {}, method = "POST"): Request {
  const h = new Headers({ "Content-Type": "application/json", ...headers });
  return new Request("https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram", {
    method,
    headers: h,
    body: method === "GET" ? undefined : JSON.stringify(body),
  });
}
const SEC = { "x-webhook-secret": ENV_BASE.TELEGRAM_WEBHOOK_SECRET };

const UUID1 = "11111111-2222-3333-4444-555555555555";
const UUID2 = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
const NOW = new Date("2026-12-27T06:30:00Z"); /* 15:30 KST */

function relocationRecord(over: Record<string, any> = {}) {
  return {
    id: UUID1,
    created_at: "2026-12-27T06:30:00Z",
    customer_name: "김철수",
    customer_phone: "010-1234-5678",
    booth_type: "싱글",
    brand: "인투더박스",
    width_mm: 1500, depth_mm: 1800, height_mm: 2400,
    from_region: "서울 강남구 역삼동",
    from_floor: "3층", from_elevator: "있음",
    to_region: "경기 김포시 장기동",
    to_floor: "2층", to_elevator: "없음",
    desired_date: "2026-12-30", date_flexible: true,
    memo: "[구분] 내 부스 이사\n[주차/하차] 가능\n\n가구 있어요 <확인 필요>\n[동의] {\"agree_at\":\"2026-12-27T06:30:00Z\",\"terms_version\":\"2026-12-10\"}",
    status: "new",
    ...over,
  };
}

console.log(`\n=== notify-telegram ${VERSION} · 단위 테스트 ===`);

/* ---------- 1) escape · 절삭 ---------- */
console.log("\n[1] HTML escape · 절삭");
eq(escapeHtml('<b>김&철</b> "x"'), "&lt;b&gt;김&amp;철&lt;/b&gt; \"x\"", "escapeHtml: & < > 이스케이프");
eq(escapeHtml(null), "", "escapeHtml: null → 빈 문자열");
ok(clipText("가".repeat(10000), 400).length === 400 && clipText("가".repeat(10000), 400).endsWith("…"), "clipText: 긴 본문 길이 상한 + 말줄임");
ok(clipText("짧음", 400) === "짧음", "clipText: 짧은 문자열 그대로");
{
  const long = "<b>" + "&amp;".repeat(3000);
  const cut = clampHtml(long, MAX_MESSAGE);
  ok(cut.length <= MAX_MESSAGE, "clampHtml: 4096 이하", "len=" + cut.length);
  ok(cut.endsWith("…"), "clampHtml: 말줄임으로 끝남");
  ok(!/&(amp|lt|gt|#\d+)?$/.test(cut), "clampHtml: 엔티티 중간에서 자르지 않음", "tail=" + cut.slice(-12));
  const tagCut = clampHtml("x".repeat(4090) + "<a href=\"https://beosoundproof.com\">링크</a>", MAX_MESSAGE);
  ok(tagCut.length <= MAX_MESSAGE && !/<a[^>]*$/.test(tagCut), "clampHtml: 태그 중간에서 자르지 않음");
  eq(clampHtml("짧은 본문"), "짧은 본문", "clampHtml: 짧으면 그대로");
}

/* ---------- 2) chat_id · 표시 유틸 ---------- */
console.log("\n[2] 다중 chat_id · 전화번호 · 시각");
eq(parseChatIds(" 123456 , 987654,,123456 ; @beo_channel  abc "), ["123456", "987654", "@beo_channel"], "parseChatIds: 쉼표·공백 분리 + 중복·이상값 제거");
eq(parseChatIds(""), [], "parseChatIds: 빈 값 → []");
eq(parseChatIds("111,222"), ["111", "222"], "parseChatIds: 다중 chat_id");
eq(formatPhone("01012345678"), "010-1234-5678", "formatPhone: 11자리");
eq(formatPhone("010-1234-5678"), "010-1234-5678", "formatPhone: 이미 하이픈");
eq(formatPhone("0212345678"), "02-1234-5678", "formatPhone: 10자리 서울");
eq(formatPhone(""), "", "formatPhone: 빈 값");
eq(maskPhone("010-1234-5678"), "***-****-5678", "maskPhone: 끝 4자리만 노출");
eq(maskPhone(""), "(없음)", "maskPhone: 빈 값");
eq(formatKst("2026-12-27T06:30:00Z"), "12.27 15:30", "formatKst: UTC → KST");
eq(formatKst("2026-12-27T15:30:00Z"), "12.28 00:30", "formatKst: 자정 넘김");
eq(scopeFromMemo("[구분] 판매 · 철거\n[동의] {}"), "판매 · 철거", "scopeFromMemo: [구분] 추출");

/* ---------- 3) 신규 vs 이전설치 분기 ---------- */
console.log("\n[3] 신규 제작 vs 이전설치 분기");
ok(isNewBoothQuote({ brand: "[신규부스] 슈퍼싱글 플러스" }), "brand '[신규부스]…' → 신규");
ok(isNewBoothQuote({ brand: "", from_region: "신규설치" }), "from_region '신규설치' → 신규");
ok(!isNewBoothQuote({ brand: "인투더박스", from_region: "서울 강남구" }), "일반 이전설치 → 이전설치");
eq(classifyEvent({ table: "relocation_quotes", record: { brand: "[신규부스] 더블" } }), "new_quote", "classify: 신규 견적");
eq(classifyEvent({ table: "relocation_quotes", record: { brand: "" } }), "relocation", "classify: 이전설치");
eq(classifyEvent({ table: "listings", record: {} }), "listing", "classify: listings");
eq(classifyEvent({ table: "market_chat_rooms", record: {} }), "chat_room", "classify: market_chat_rooms");
eq(classifyEvent({ table: "care_inquiries", record: {} }), "care_inquiry", "classify: care_inquiries");
eq(classifyEvent({ table: "other", record: {} }), null, "classify: 미지원 테이블 null");

{
  const m = buildMessage({ table: "relocation_quotes", record: relocationRecord() }, { now: NOW })!;
  ok(m.event === "relocation", "메시지: 이전설치 event");
  ok(m.text.includes("🚚 <b>이전설치 접수</b>"), "메시지: 이전설치 제목");
  ok(!m.text.includes("신규 제작 견적"), "메시지: 이전설치에 신규 제목 없음");
  ok(m.text.includes("📦 구분: 내 부스 이사"), "메시지: [구분] 값 표시");
  ok(m.text.includes("🪵 부스: 슈퍼싱글 · 인투더박스"), "메시지: booth_type 싱글 → 슈퍼싱글");
  ok(m.text.includes("📐 규격: 1,500 × 1,800 × 2,400 mm"), "메시지: 규격 표시");
  ok(m.text.includes("📍 출발: 서울 강남구 역삼동 3층"), "메시지: 출발지");
  ok(m.text.includes("📍 도착: 경기 김포시 장기동 2층"), "메시지: 도착지");
  ok(m.text.includes("📅 희망일: 2026-12-30 (협의 가능)"), "메시지: 희망일+협의");
  ok(m.text.includes("📞 <code>010-1234-5678</code>"), "메시지: 전화번호 코드 표기");
  ok(m.text.includes("가구 있어요 &lt;확인 필요&gt;"), "메시지: 메모 HTML escape");
  ok(!m.text.includes("[동의]") && !m.text.includes("[구분] 내 부스"), "메시지: [동의]·[구분] 줄 제거");
  ok(m.text.includes("🕒 12.27 15:30 KST"), "메시지: KST 시각");
  ok(m.text.includes('<a href="https://beosoundproof.com/admin.html">관리자에서 열기</a>'), "메시지: admin.html 링크");
}
{
  const rec = relocationRecord({ brand: "[신규부스] 슈퍼싱글 플러스", from_region: "신규설치", from_floor: "", memo: "[등급] 슈퍼싱글 플러스\n[금액] 합계 3,600,000", booth_type: "싱글" });
  const m = buildMessage({ table: "relocation_quotes", record: rec }, { now: NOW })!;
  ok(m.event === "new_quote", "신규: event new_quote");
  ok(m.text.includes("🏗️ <b>신규 제작 견적 문의</b>"), "신규: 제목");
  ok(!m.text.includes("이전설치 접수"), "신규: 이전설치 제목 없음");
  ok(m.text.includes("🏷️ 등급: 슈퍼싱글 플러스"), "신규: 등급 = brand 에서 [신규부스] 제거");
  ok(m.text.includes("📍 설치지: 경기 김포시 장기동"), "신규: 설치지 = to_region");
  ok(!m.text.includes("📍 출발"), "신규: 출발지 줄 없음");
}
{
  const m = buildMessage({ table: "relocation_quotes", record: relocationRecord({ memo: "[구분] 판매 · 철거" }) }, { now: NOW })!;
  ok(m.event === "relocation" && m.text.includes("📦 구분: 판매 · 철거"), "판매·철거: 이전설치로 분류 + 구분 표시");
}
{
  const rec = relocationRecord({ brand: "[신규부스] 더블", from_region: "" });
  ok(classifyEvent({ table: "relocation_quotes", record: rec }) === "new_quote", "신규: from_region 없어도 brand 로 판별");
}

/* ---------- 4) 핸들러 보안 게이트 ---------- */
console.log("\n[4] 핸들러 · 시크릿/메서드 게이트");
{
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const r1 = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord() }, { "x-webhook-secret": "wrong" }));
  eq(r1.status, 401, "시크릿 불일치 → 401");
  eq((await r1.json()).error, "unauthorized", "401 본문 unauthorized");
  const r2 = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord() }));
  eq(r2.status, 401, "시크릿 헤더 없음 → 401");
  const r3 = await h(makeReq(null, {}, "GET"));
  eq(r3.status, 405, "GET → 405");
  eq(mock.calls.length, 0, "게이트에서 막히면 외부 fetch 0");
}
{
  const h1 = createHandler({ env: envOf({ ...ENV_BASE, TELEGRAM_WEBHOOK_SECRET: "" }), fetchImpl: makeMockFetch().fn });
  eq((await h1(makeReq({}, SEC))).status, 500, "TELEGRAM_WEBHOOK_SECRET 없음 → 500");
  const h2 = createHandler({ env: envOf({ ...ENV_BASE, TELEGRAM_BOT_TOKEN: "" }), fetchImpl: makeMockFetch().fn });
  eq((await h2(makeReq({}, SEC))).status, 500, "TELEGRAM_BOT_TOKEN 없음 → 500");
  const h3 = createHandler({ env: envOf({ ...ENV_BASE, TELEGRAM_CHAT_ID: " , " }), fetchImpl: makeMockFetch().fn });
  eq((await h3(makeReq({}, SEC))).status, 500, "TELEGRAM_CHAT_ID 없음 → 500");
  const h4 = createHandler({ env: envOf(), fetchImpl: makeMockFetch().fn });
  const r4 = await h4(new Request("https://x", { method: "POST", body: "{not json", headers: SEC }));
  eq(r4.status, 400, "잘못된 JSON → 400");
}

/* ---------- 5) 정상 발송 · 다중 chat_id ---------- */
console.log("\n[5] 정상 발송 · 다중 chat_id");
let logs: string[] = [];
const origLog = console.log;
async function withLog(fn: () => Promise<void>) {
  logs = [];
  console.log = (...a: any[]) => { logs.push(a.map(String).join(" ")); };
  try { await fn(); } finally { console.log = origLog; }
}
{
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  let res: Response;
  await withLog(async () => {
    res = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord() }, SEC));
  });
  eq(res!.status, 200, "정상 발송 → 200");
  const body = await res!.json();
  ok(body.ok === true && body.sent === 2 && body.event === "relocation", "응답: ok·sent=2·event=relocation", JSON.stringify(body));
  const tg = mock.calls.filter((c) => c.url.startsWith("https://api.telegram.org/"));
  eq(tg.length, 2, "chat_id 2개에 각각 1회 발송");
  eq(tg.map((c) => c.body.chat_id), ["111111111", "222222222"], "chat_id 순서·값");
  ok(tg[0].url === "https://api.telegram.org/bot123456:TEST-TOKEN/sendMessage", "Bot API sendMessage URL + 토큰");
  ok(tg[0].body.parse_mode === "HTML", "parse_mode HTML");
  ok(tg[0].body.link_preview_options?.is_disabled === true, "웹 미리보기 끔");
  ok(tg[0].body.text === tg[1].body.text, "두 chat_id 같은 본문");
  ok(tg[0].body.text.includes("이전설치 접수"), "발송 본문에 이전설치");
  ok(logs.some((l) => l.includes("[notify-telegram]") && l.includes("phone=***-****-5678")), "로그: 전화번호 마스킹 표기", logs.join(" | "));
  ok(!logs.some((l) => /1234-5678|12345678/.test(l)), "로그: 전화번호 원문 0건", logs.join(" | "));
  ok(!logs.some((l) => l.includes("TEST-TOKEN")), "로그: 봇 토큰 0건");
}

/* ---------- 6) 그 외 이벤트 3종 + 보강 조회 ---------- */
console.log("\n[6] 매물 · 채팅방 · 케어문의 메시지");
{
  const rec = {
    id: UUID2, created_at: "2026-12-27T06:30:00Z",
    title: "방음부스 <특가> & 급처", price: 1200000, brand: "인투더박스",
    width_mm: 1500, depth_mm: 1800, height_mm: null,
    region: "경기", region_detail: "김포시 장기동", floor_info: "1층",
    seller_name: "홍길동", seller_contact: "010-9876-5432",
    description: "상태   좋아요\n직거래만",
  };
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "listings", record: rec }, SEC));
  eq(res.status, 200, "매물 등록 → 200");
  const tg = mock.calls.find((c) => c.url.startsWith("https://api.telegram.org/"))!;
  const t = tg.body.text as string;
  ok(t.includes("🛒 <b>중고 매물 신규 등록</b>"), "매물: 제목");
  ok(t.includes("📌 방음부스 &lt;특가&gt; &amp; 급처"), "매물: 제목 escape");
  ok(t.includes("💰 1,200,000원"), "매물: 가격 콤마");
  ok(t.includes("📐 1,500 × 1,800 mm · 인투더박스"), "매물: 규격·브랜드");
  ok(t.includes("📍 경기 김포시 장기동 1층"), "매물: 지역");
  ok(t.includes("👤 홍길동 · 📞 <code>010-9876-5432</code>"), "매물: 판매자·연락처");
  ok(t.includes("📝 상태 좋아요 직거래만"), "매물: 설명 한 줄 정리");
  ok(t.includes("🕒 12.27 15:30 KST"), "매물: 시각");
}
{
  const rec = {
    id: UUID2, created_at: "2026-12-27T06:30:00Z",
    listing_id: UUID1, buyer_name: "박문의", buyer_phone: "01011112222",
    first_message: "아직 판매중인가요?", status: "open",
  };
  const mock = makeMockFetch({ rest: (u) => u.includes("/rest/v1/listings?") ? [{ title: "방음부스 팝니다", price: 800000, status: "active" }] : null });
  const env = { ...ENV_BASE, SUPABASE_URL: "https://proj.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "svc-key" };
  const h = createHandler({ env: envOf(env), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "market_chat_rooms", record: rec }, SEC));
  eq(res.status, 200, "채팅방 → 200");
  const rest = mock.calls.find((c) => c.url.includes("/rest/v1/listings?"))!;
  ok(!!rest && rest.url.includes("id=eq." + UUID1), "채팅방: listings 보강 조회");
  ok(rest.init.headers.Authorization === "Bearer svc-key", "채팅방: service role 헤더");
  const t = mock.calls.find((c) => c.url.startsWith("https://api.telegram.org/"))!.body.text as string;
  ok(t.includes("💬 <b>중고 채팅 새 문의</b>"), "채팅방: 제목");
  ok(t.includes("📌 매물: 방음부스 팝니다 (800,000원)"), "채팅방: 매물 제목·가격 보강");
  ok(t.includes("👤 박문의 · 📞 <code>010-1111-2222</code>"), "채팅방: 문의자·연락처");
  ok(t.includes("💬 문의: 아직 판매중인가요?"), "채팅방: 첫 문의");
}
{
  /* 보강 실패(키 없음)여도 알림은 간다 */
  const rec = { id: UUID2, created_at: "2026-12-27T06:30:00Z", listing_id: UUID1, customer_name: "최손님", phone: "010-2222-3333", message: "문의드려요" };
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "market_chat_rooms", record: rec }, SEC));
  eq(res.status, 200, "채팅방(보강 없음) → 200");
  const t = mock.calls.find((c) => c.url.startsWith("https://api.telegram.org/"))!.body.text as string;
  ok(t.includes("📌 매물 ID: <code>" + UUID1.slice(0, 8) + "</code>"), "채팅방: 보강 없으면 매물 ID 앞 8자");
  ok(t.includes("최손님") && t.includes("010-2222-3333"), "채팅방: customer_name/phone 별칭 인식");
}
{
  const rec = { id: UUID2, created_at: "2026-12-27T06:30:00Z", quote_id: UUID1, message: "설치 일정 문의드려요 <급해요>", status: "new" };
  const mock = makeMockFetch({
    rest: (u) => u.includes("/rest/v1/relocation_quotes?")
      ? [{ customer_name: "이주문", customer_phone: "01055556666", booth_type: "싱글", brand: "[신규부스] 슈퍼싱글", to_region: "경기 김포시", created_at: "2026-12-20T01:00:00Z" }]
      : null,
  });
  const env = { ...ENV_BASE, SUPABASE_URL: "https://proj.supabase.co/", SUPABASE_SERVICE_ROLE_KEY: "svc-key" };
  const h = createHandler({ env: envOf(env), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "care_inquiries", record: rec }, SEC));
  eq(res.status, 200, "케어문의 → 200");
  const rest = mock.calls.find((c) => c.url.includes("/rest/v1/relocation_quotes?"))!;
  ok(!!rest && rest.url.startsWith("https://proj.supabase.co/rest/v1/relocation_quotes?id=eq." + UUID1), "케어문의: 주문 보강 조회 URL");
  const t = mock.calls.find((c) => c.url.startsWith("https://api.telegram.org/"))!.body.text as string;
  ok(t.includes("💌 <b>고객케어 새 문의</b>"), "케어문의: 제목");
  ok(t.includes("👤 이주문 · 📞 <code>010-5555-6666</code>"), "케어문의: 고객 이름·전화 보강");
  ok(t.includes("📦 주문: BEO 2026.12.20 · 슈퍼싱글"), "케어문의: 주문번호·부스(중복 등급 제거)");
  ok(t.includes("💬 문의: 설치 일정 문의드려요 &lt;급해요&gt;"), "케어문의: 본문 escape");
  ok(t.includes(`<a href="https://beosoundproof.com/care-admin.html?id=${UUID1}">케어 관리에서 열기</a>`), "케어문의: care-admin.html?id= 링크");
}

/* ---------- 7) 텔레그램 오류 → 502 / 스킵 / 긴 본문 ---------- */
console.log("\n[7] 텔레그램 오류 · 스킵 · 긴 본문");
{
  const mock = makeMockFetch({ telegram: () => ({ status: 429, json: { ok: false, error_code: 429, description: "Too Many Requests: retry after 12", parameters: { retry_after: 12 } } }) });
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord() }, SEC));
  eq(res.status, 502, "텔레그램 429 → 502");
  const b = await res.json();
  ok(b.ok === false && b.error === "telegram_failed" && b.retry_after === 12 && b.failed === 2, "502 본문: retry_after·failed", JSON.stringify(b));
  ok(b.results?.[0]?.error_code === 429 && b.results[0].chat === "…111", "502 results: 오류코드 + chat 마스킹");
}
{
  const mock = makeMockFetch({ telegram: (_b, c) => c.body.chat_id === "111111111" ? { status: 200, json: { ok: true, result: { message_id: 1 } } } : { status: 400, json: { ok: false, error_code: 400, description: "Bad Request: chat not found" } } });
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord() }, SEC));
  const b = await res.json();
  ok(res.status === 502 && b.sent === 1 && b.failed === 1 && b.retry_after === null, "부분 성공: sent=1·failed=1·502");
  ok(b.results[0].description.includes("chat not found"), "부분 성공: 실패 사유 포함");
}
{
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const r1 = await h(makeReq({ type: "UPDATE", table: "relocation_quotes", record: relocationRecord() }, SEC));
  const b1 = await r1.json();
  ok(r1.status === 200 && b1.skipped === "not_insert", "UPDATE 이벤트 → 스킵 200");
  const r2 = await h(makeReq({ type: "INSERT", table: "unknown_table", record: {} }, SEC));
  const b2 = await r2.json();
  ok(r2.status === 200 && b2.skipped === "unsupported_table", "미지원 테이블 → 스킵 200");
  eq(mock.calls.length, 0, "스킵 시 외부 fetch 0");
}
{
  const longMemo = "[구분] 내 부스 이사\n" + ("<아주 긴 메모 & 특수문자> ".repeat(800));
  const mock = makeMockFetch();
  const h = createHandler({ env: envOf(), fetchImpl: mock.fn, now: () => NOW });
  const res = await h(makeReq({ type: "INSERT", table: "relocation_quotes", record: relocationRecord({ memo: longMemo }) }, SEC));
  eq(res.status, 200, "긴 본문 → 200");
  const t = mock.calls.find((c) => c.url.startsWith("https://api.telegram.org/"))!.body.text as string;
  ok(t.length <= 4096, "긴 본문: 4096자 이하", "len=" + t.length);
  ok(t.includes("…"), "긴 본문: 메모 필드 말줄임");
  ok(!t.includes("<아주"), "긴 본문: 원문 태그 미노출(이스케이프 유지)");
  ok(!/&(amp|lt|gt)?$/.test(t), "긴 본문: 엔티티 중간 절단 없음");
  ok(t.includes("🔗 <a href=\"https://beosoundproof.com/admin.html\">"), "긴 본문: 링크 줄 보존");
  ok(t.includes("🕒 12.27 15:30 KST"), "긴 본문: 시각 줄 보존");
  ok((t.match(/<a /g) || []).length === (t.match(/<\/a>/g) || []).length, "긴 본문: 태그 짝 유지");
}

/* ---------- 결과 ---------- */
console.log(`\n=== 결과: PASS ${pass} · FAIL ${fail} ===`);
if (fail) {
  console.log("실패 항목:");
  for (const f of failures) console.log("  - " + f);
  if (typeof (globalThis as any).process !== "undefined") (globalThis as any).process.exit(1);
  else throw new Error("tests failed");
}
