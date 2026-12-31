/* =====================================================================
 * fetch-listing 단위·실측 테스트
 * ---------------------------------------------------------------------
 * 실행 (오프라인 단위 테스트만):
 *   node supabase/functions/fetch-listing/test.ts --offline
 * 실행 (실제 링크 포함 — 당근·중고나라·번개장터·네이버·카카오):
 *   node supabase/functions/fetch-listing/test.ts
 *
 * Node 22.6+ / Deno 2 모두에서 동작 (index.ts 는 Deno 전용 API 없이 작성)
 * ===================================================================== */
import {
  validateInput, parseBooth, parsePrice, parseDaangn, parseJoongna, parseBunjang,
  extractPlaceHint, handle, VERSION,
  canonicalStatus, toSurvivalStatus, PM_STATUS_RULES, PM_SURVIVAL_MAP, bunjangIdFromShareHtml,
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

console.log(`\n=== fetch-listing ${VERSION} · 단위 테스트 ===`);

/* ---------- 1) URL 검증(SSRF 방지) ---------- */
console.log("\n[1] URL 검증 · SSRF 차단");
for (const u of [
  "https://www.daangn.com/articles/1313192604?share=true",
  "https://daangn.com/articles/1313192604",
  "https://web.joongna.com/product/221547745",
  "https://m.joongna.com/product-detail/221547745",
  "https://m.bunjang.co.kr/products/421634500",
  "https://bunjang.co.kr/products/421634500",
  "https://go.bgzt.link/64247ai",
  "go.bgzt.link/64247ai",
  "https://naver.me/FLEP2ctv",
  "https://kko.to/MFjrHx2jj",
  "https://place.map.kakao.com/1604049000",
  "https://map.naver.com/p/entry/place/1215134614",
  "https://m.place.naver.com/place/13161322/home",
  "http://naver.me/FLEP2ctv",
  "이거 봐줘 https://www.daangn.com/articles/1313192604?share=true",
  "www.daangn.com/articles/1313192604",
]) {
  const v = validateInput(u);
  ok(v.ok === true, "허용: " + u, v.ok ? "" : v.reason);
}
{
  const v = validateInput("http://naver.me/FLEP2ctv");
  ok(v.ok && v.url.protocol === "https:", "http 단축링크는 https로 승격");
}
for (const [u, reason] of [
  ["https://www.daangn.com.evil.com/articles/1", "host_not_allowed"],
  ["https://web.joongna.com@evil.com/product/1", "host_not_allowed"],
  ["http://169.254.169.254/latest/meta-data", "host_not_allowed"],
  ["http://localhost:54321/x", "host_not_allowed"],
  ["https://www.daangn.com:8443/articles/1", "host_not_allowed"],
  ["file:///etc/passwd", "host_not_allowed"],
  ["ftp://www.daangn.com/", "host_not_allowed"],
  ["https://api.supabase.co/rest/v1/rpc/x", "host_not_allowed"],
  ["https://ja.dbp.some-internal.net/", "host_not_allowed"],
  ["", "empty_url"],
  ["그냥 문장만 있습니다", "bad_url"],
] as [string, string][]) {
  const v = validateInput(u);
  ok(!v.ok && v.reason === reason, `차단: ${u} → ${reason}`, v.ok ? "허용됨" : v.reason);
}

/* ---------- 2) 부스 스펙 파서 ---------- */
console.log("\n[2] 부스 스펙 파서");
{
  const p = parseBooth("방음부스\n1900 × 1800 쉿 방음부스 판매합니다.\n모델명 M2\n높이 2200\n내부 크기: 1750 × 1650mm\n\n이전 비용은 별도입니다.\n\n이동식 에어컨도 함께 드립니다.");
  eq(p.brand, "쉿", "쉿 방음부스 → 브랜드 쉿");
  eq([p.width, p.depth, p.height], [1900, 1800, 2200], "1900×1800 / 높이 2200");
  eq(p.grade, "", "등급 표기 없음 → 빈 값");
  ok(p.options.includes("에어컨"), "이동식 에어컨 옵션 감지", JSON.stringify(p.options));
}
{
  const p = parseBooth("뮤지쿠스 B-free 2.0 방음부스 1480*1480 아이보리\n사이즈는 1480 x 1480(중형) 입니다.");
  eq(p.brand, "뮤지쿠스", "뮤지쿠스 브랜드");
  eq([p.width, p.depth, p.height], [1480, 1480, null], "1480×1480");
}
{
  const p = parseBooth("이전비 포함 쉿 방음부스 m3\n외부 사이즈 2100*2300(문쪽)\n내부 사이즈 1940*2140\n설치가능 높이 2230 이상\n더블제품으로 방음력 좋습니다. 환풍기 있으며 에어컨 내부 설치가능. 조명 사용 가능.");
  eq(p.brand, "쉿", "'쉿 방음부스' 브랜드");
  eq([p.width, p.depth, p.height], [2100, 2300, 2230], "외부 사이즈 우선 + 높이");
  eq(p.grade, "더블", "더블 등급");
  ok(p.options.includes("환기팬") && p.options.includes("에어컨 설치"), "환풍기·에어컨 설치 옵션", JSON.stringify(p.options));
}
{
  const p = parseBooth("사운드블럭 디럭스 방음부스1500*1400(바닥 이중 방음)\n외부 가로140cm,세로150cm,높이208cm\n내부 가로126cm,세로133cm,높이185cm\n시스템도어, 환풍구 있습니다");
  eq(p.brand, "사운드블럭", "사운드블럭 브랜드");
  eq([p.width, p.depth, p.height], [1400, 1500, 2080], "가로/세로/높이 cm → mm");
  ok(p.options.includes("시스템도어") && p.options.includes("환기팬"), "시스템도어·환풍구", JSON.stringify(p.options));
}
{
  const p = parseBooth("어썸 더블 방음부스 2.5 x 3.2 판매합니다!");
  eq(p.brand, "어썸", "어썸 브랜드");
  eq([p.width, p.depth], [2500, 3200], "2.5 x 3.2 m → 2500×3200");
  eq(p.grade, "더블", "어썸 더블");
}
{
  const p = parseBooth("'쉿' M3 미디용 방음부스 1600 x 2000\n시스템 유리 도어\n에어컨 내부 설치가능\n콘센트 총 4구");
  eq(p.brand, "쉿", "'쉿' M3 브랜드");
  eq([p.width, p.depth], [1600, 2000], "1600×2000");
  ok(p.options.includes("시스템도어") && p.options.includes("에어컨 설치") && p.options.includes("콘센트"), "옵션 3종", JSON.stringify(p.options));
}
{
  const p = parseBooth("방음 부스\n2개 부스가 있습니다 하나는 1500*1800 다른 하나는 1800*1500 (외경 기준)\n010-0000-0000 문자주세요\n2026년 12월 20일 거래\n500,000원");
  eq([p.width, p.depth], [1500, 1800], "전화·날짜·금액은 규격에서 제외");
}
{
  eq(parseBooth("슈퍼싱글 플러스 2000 x 2000").grade, "슈퍼싱글 플러스", "슈퍼싱글 플러스");
  eq(parseBooth("1인 구조 부스").grade, "슈퍼싱글", "1인 구조 → 슈퍼싱글");
  eq(parseBooth("2인용 부스").grade, "더블", "2인용 → 더블");
  eq(parseBooth("청력검사실 도면").grade, "청력검사실", "청력검사실");
  eq(parseBooth("미니 부스 1000 x 1000").grade, "미니", "미니");
  eq(parseBooth("[상태S급] 비흡연 더블 방음부스").condition, "S급", "S급 상태");
}
{
  eq(parsePrice("900000.0"), 900000, "당근 price '900000.0'");
  eq(parsePrice("850,000원"), 850000, "중고나라 '850,000원'");
  eq(parsePrice(1490000), 1490000, "숫자 가격");
  eq(parsePrice("나눔"), null, "가격 없음");
}

/* ---------- 2-b) 판매 상태 판정 — 단일 기준 (status_rules.json) ---------- */
console.log("\n[2-b] 판매 상태 단일 기준 (status_rules.json)");
{
  const nodeFs = await import("node:fs");
  const rulesDoc = JSON.parse(nodeFs.readFileSync(new URL("./status_rules.json", import.meta.url), "utf8"));
  eq(PM_STATUS_RULES, rulesDoc.rules, "index.ts 규칙 표 = status_rules.json rules");
  eq(PM_SURVIVAL_MAP, rulesDoc.survival, "index.ts survival 표 = status_rules.json survival");
  for (const c of rulesDoc.conformance) {
    eq(canonicalStatus(c.source, c.signal), c.canonical, `conformance ${c.source}:${c.signal} → ${c.canonical}`);
    eq(toSurvivalStatus(canonicalStatus(c.source, c.signal)), c.survival, `conformance ${c.source}:${c.signal} 생존점검 → ${c.survival}`);
  }
}
{
  /* 플랫폼 파서가 같은 표를 쓰는지 — 실패하던 신호들 */
  const dn = (status: string) => parseDaangn(
    '<script>window.__remixContext = ' + JSON.stringify({ state: { loaderData: { r: { product: {
      id: "/kr/buy-sell/x/", title: "방음부스", content: "가로 1900 세로 1800", images: ["https://img.example/a.jpg"], price: 100000, status,
    } } } } }) + ';</script>',
    new URL("https://www.daangn.com/kr/buy-sell/x/"));
  eq(dn("Ongoing")?.status, "active", "당근 Ongoing → active");
  eq(dn("Reserved")?.status, "reserved", "당근 Reserved → reserved");
  eq(dn("Closed")?.status, "sold", "당근 Closed → sold");
  eq(dn("Hidden")?.status, "hidden", "당근 Hidden → hidden");
  eq(dn("Deleted")?.status, "deleted", "당근 Deleted → deleted(응답 전 not_found 처리)");

  const jn = (ps: number) => parseJoongna(
    '<script type="application/ld+json">' + JSON.stringify({ "@type": "Product", sku: "221547745", name: "방음부스", offers: { price: "85만원", availability: "https://schema.org/InStock" } }) + '</script>'
    + '<script>{"productStatus":' + ps + ',"productTitle":"방음부스"}</script>',
    new URL("https://web.joongna.com/product/221547745"));
  eq(jn(0)?.status, "active", "중고나라 productStatus 0 → active");
  eq(jn(1)?.status, "reserved", "중고나라 productStatus 1 → reserved");
  eq(jn(2)?.status, "sold", "중고나라 productStatus 2 → sold");
  eq(jn(9)?.status, "sold", "중고나라 productStatus 9 → sold");
  eq(jn(4)?.status, "deleted", "중고나라 productStatus 4 → deleted(응답 전 not_found 처리)");

  const bj = (av: string) => parseBunjang(
    '<script type="application/ld+json">' + JSON.stringify({ "@type": "Product", sku: "421634500", name: "방음부스", offers: { price: 1490000, availability: av } }) + '</script><section>상품 상태: 사용감 적음</section>',
    new URL("https://m.bunjang.co.kr/products/421634500"));
  eq(bj("https://schema.org/InStock")?.status, "active", "번개장터 InStock → active");
  eq(bj("https://schema.org/LimitedAvailability")?.status, "reserved", "번개장터 LimitedAvailability → reserved");
  eq(bj("https://schema.org/SoldOut")?.status, "sold", "번개장터 SoldOut → sold");
}
{
  /* go.bgzt.link 랜딩(실측 2027-01-01) 에서 상품 ID만 뽑는다 */
  eq(bunjangIdFromShareHtml('<meta property="al:ios:url" content="bunjang://goto?type=product&amp;val=464755336&amp;airbridge_referrer=x" /><meta property="og:image" content="https://media.bunjang.co.kr/product/464755336_1_1798335045_w900.jpg" />'), "464755336", "bgzt 랜딩 al:ios:url val");
  eq(bunjangIdFromShareHtml('<meta property="og:image" content="https://media.bunjang.co.kr/product/458260919_1_17_w900.jpg">'), "458260919", "bgzt 랜딩 og:image product 경로");
  eq(bunjangIdFromShareHtml('<html><body>val=12345678901234567890</body></html>'), "", "bgzt 상품 ID가 아닌 긴 숫자는 버림");
  eq(bunjangIdFromShareHtml("<html>nothing</html>"), "", "bgzt 랜딩에 ID 없음");
}

/* ---------- 2-c) 실데이터 회귀 (본문 표본 · 전화번호 등 개인정보 제거본) ---------- */
console.log("\n[2-c] 실데이터 회귀 (본문 표본)");
{
  /* r01 — 문답형 등급 + 단위 뒤 괄호축 */
  const p = parseBooth("1.방음부스 외경(사이즈)\n: 1938mm(가로) x 1938(세로) x 2265mm (높이)\n\n2.싱글&세미커플&더블 (여부)\n: 싱글\n\n3.방음부스 회사명 \n: 소리지오");
  eq([p.brand, p.grade, p.width, p.depth, p.height], ["소리지오", "슈퍼싱글", 1938, 1938, 2265], "r01 괄호축·문답형 등급");
}
{
  /* r04 — 외부·내부가 같은 줄, '피아노 방음부스'는 브랜드가 아니다 */
  const p = parseBooth("피아노 방음부스 싸게 팝니다\n외경은 2450 X 2450 이고 내경은 2200 X 2200 입니다");
  eq(p.brand, "", "r04 피아노방음 오탐 없음");
  eq([p.width, p.depth, p.height], [2450, 2450, null], "r04 같은 줄 외부/내부 → 외부만");
}
{
  /* r08 — 외부/내부 같은 줄 + 소리방음부스 */
  const p = parseBooth("소리방음부스사의 그랜드피아노 용 방음부스\n• 사이즈: 외부 1911×2815×2042mm / 내부 1825×2729×1956mm");
  eq(p.brand, "소리방음부스", "r08 소리방음부스");
  eq([p.width, p.depth, p.height], [1911, 2815, 2042], "r08 같은 줄 외부/내부");
}
{
  /* r12 — 높/가/세 한 글자 약어 + 내부 치수 */
  const p = parseBooth("묵묵한 감동 방음부스\n*외부 치수\n높 2260 (재단된 부분 2200)\n가 2345\n세 2220\n\n*내부 치수\n높 1990\n가 2120\n세 1940");
  eq(p.brand, "묵묵한감동", "r12 묵묵한 감동");
  eq([p.width, p.depth, p.height], [2345, 2220, 2260], "r12 높/가/세 약어");
}
{
  /* r15 — 가로288 처럼 cm로 적은 세자리수 */
  const p = parseBooth("코렐 방음부스 피아노\n가로288\n세로195\n높이215 ");
  eq(p.brand, "코렐", "r15 코렐");
  eq([p.width, p.depth, p.height], [2880, 1950, 2150], "r15 세자리 cm → mm");
}
{
  /* r13 — 같은 줄 외부크기/내부크기 */
  const p = parseBooth("묵묵한감동 방음부스 팝니다.\n외부크기 2460 * 2300 내부크기 2080 * 2240");
  eq(p.brand, "묵묵한감동", "r13 묵묵한감동");
  eq([p.width, p.depth, p.height], [2460, 2300, null], "r13 같은 줄 외부/내부(내부크기)");
}
{
  /* r07 — '가로 약 3000 세로 3500' + 제이케이컴퍼니 */
  const p = parseBooth("제이케이컴퍼니에서 시공했고\n방 크기가 가로 약 3000  세로 3500정도입니다.");
  eq(p.brand, "제이케이컴퍼니", "r07 제이케이컴퍼니");
  eq([p.width, p.depth, p.height], [3000, 3500, null], "r07 가로 약/세로");
}
{
  /* r10 — '높이는 2350mm' */
  const p = parseBooth("외부 사이즈 2200mmx2400mm, 높이는 2350mm 입니다.\n바닥까지 방음처리");
  eq([p.width, p.depth, p.height], [2200, 2400, 2350], "r10 높이는 → 높이");
}
{
  /* 목록번호 오독 방지 — '높이' 다음 줄 "3." 은 3,000mm 가 아니다 */
  const p = parseBooth("가로 1900\n세로 1800\n높이\n3. 방음부스 회사명\n: 소리지오");
  eq([p.width, p.depth, p.height], [1900, 1800, null], "목록번호 3. 을 높이로 읽지 않음");
  eq(p.brand, "소리지오", "목록번호 줄 뒤 회사명");
}
{
  /* 문답형 등급 — 같은 줄 답 / 다른 브랜드 */
  eq(parseBooth("싱글&더블(여부): 싱글").grade, "슈퍼싱글", "문답형 같은 줄 '싱글' → 슈퍼싱글");
  eq(parseBooth("규격) : 더블").grade, "더블", "문답형 같은 줄 '더블'");
  eq(parseBooth("바른방음 시공 부스").brand, "바른방음", "바른방음 브랜드");
  eq(parseBooth("내측사이즈 202*183*200\n외부 223*205*226").width, 2230, "내측(내부) 치수는 버림");
}

/* ---------- 3) 저장해 둔 실제 HTML 파싱(오프라인) ---------- */
console.log("\n[3] 실측 HTML 파싱(저장본 있으면)");
const fs = await import("node:fs");
const probeDir = "/workspace/scratch/fetch-listing-probe";
const readProbe = (name: string) => { try { return fs.readFileSync(`${probeDir}/${name}`, "utf8"); } catch { return ""; } };
{
  const html = readProbe("daangn_1313192604.html");
  if (html) {
    const r = parseDaangn(html, new URL("https://www.daangn.com/kr/buy-sell/%EB%B0%A9%EC%9D%8C%EB%B6%80%EC%8A%A4-885h81kspwnk/?share=true"));
    ok(!!r, "당근 저장본 파싱");
    if (r) {
      eq(r.title, "방음부스", "당근 제목");
      eq(r.price, 900000, "당근 가격");
      eq(r.region, "경기도 수원시 권선구 권선동", "당근 지역");
      eq(r.status, "reserved", "당근 상태 reserved");
      eq(r.images.length, 8, "당근 사진 8장");
      eq(r.parsed.brand, "쉿", "당근 브랜드 쉿");
      eq([r.parsed.width, r.parsed.depth, r.parsed.height], [1900, 1800, 2200], "당근 규격");
    }
  } else console.log("  (저장본 없음 — 생략)");
}
{
  const html = readProbe("joongna_bot.html");
  if (html) {
    const r = parseJoongna(html, new URL("https://web.joongna.com/product/221547745"));
    ok(!!r, "중고나라 저장본 파싱");
    if (r) {
      eq(r.price, 850000, "중고나라 가격");
      eq(r.status, "reserved", "중고나라 상태 reserved");
      ok(r.region.includes("포천"), "중고나라 지역 포천", r.region);
      eq(r.parsed.brand, "뮤지쿠스", "중고나라 브랜드");
      eq([r.parsed.width, r.parsed.depth], [1480, 1480], "중고나라 규격");
      eq(r.images.length, 8, "중고나라 사진 8장");
    }
  } else console.log("  (저장본 없음 — 생략)");
}
{
  const html = readProbe("bj_bot.html");
  if (html) {
    const r = parseBunjang(html, new URL("https://m.bunjang.co.kr/products/421634500"));
    ok(!!r, "번개장터 저장본 파싱");
    if (r) {
      eq(r.price, 1490000, "번개장터 가격");
      eq(r.status, "active", "번개장터 상태 active");
      eq([r.parsed.width, r.parsed.depth], [1480, 2040], "번개장터 규격");
      ok(r.description.includes("비프리2.0"), "번개장터 본문");
      ok(/사용감 적음/.test(r.parsed.condition), "번개장터 상품상태", r.parsed.condition);
    }
  } else console.log("  (저장본 없음 — 생략)");
}

/* ---------- 4) handle() CORS·오류 처리 ---------- */
console.log("\n[4] handle() CORS · 오류 처리");
{
  const opt = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", { method: "OPTIONS", headers: { Origin: "https://beosoundproof.com" } }));
  eq(opt.status, 204, "OPTIONS 204");
  eq(opt.headers.get("access-control-allow-origin"), "https://beosoundproof.com", "허용 오리진 CORS");
  const optLocal = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", { method: "OPTIONS", headers: { Origin: "http://localhost:5500" } }));
  eq(optLocal.headers.get("access-control-allow-origin"), "http://localhost:5500", "로컬 오리진 CORS");
  const optBad = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", { method: "OPTIONS", headers: { Origin: "https://evil.example.com" } }));
  eq(optBad.headers.get("access-control-allow-origin"), null, "비허용 오리진 CORS 헤더 없음");
  const bad = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", { method: "POST", headers: { Origin: "https://evil.example.com", "Content-Type": "application/json" }, body: JSON.stringify({ url: "https://www.daangn.com/articles/1" }) }));
  eq(bad.status, 403, "비허용 오리진 403");
  const badJson = await bad.json();
  eq(badJson.ok, false, "비허용 오리진 ok:false");
  const badUrl = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: "http://169.254.169.254/latest/meta-data" }) }));
  const badUrlJ = await badUrl.json();
  ok(badUrlJ.ok === false && badUrlJ.reason === "host_not_allowed", "사설 IP 차단 응답");
}

/* ---------- 5) 실링크 테스트 ---------- */
const offline = process.argv.includes("--offline");
if (!offline) {
  console.log("\n[5] 실링크 테스트 (실제 사이트 접속)");
  async function live(url: string): Promise<any> {
    const t0 = Date.now();
    const res = await handle(new Request("https://x.supabase.co/functions/v1/fetch-listing", {
      method: "POST",
      headers: { "Content-Type": "application/json", Origin: "https://beosoundproof.com" },
      body: JSON.stringify({ url }),
    }));
    const j: any = await res.json();
    j._ms = Date.now() - t0;
    return j;
  }
  {
    const j = await live("https://www.daangn.com/articles/1313192604?share=true");
    console.log("\n  [당근] " + JSON.stringify({ ok: j.ok, source: j.source, title: j.title, price: j.price, region: j.region, status: j.status, images: j.images?.length, parsed: j.parsed, ms: j._ms }));
    ok(j.ok === true, "당근 실링크 ok");
    eq(j.source, "daangn", "당근 source");
    eq(j.title, "방음부스", "당근 제목");
    eq(j.price, 900000, "당근 가격");
    eq(j.region, "경기도 수원시 권선구 권선동", "당근 지역");
    eq(j.status, "reserved", "당근 상태");
    eq(j.statusLabel, "예약중", "당근 상태 라벨");
    eq(j.images?.length, 8, "당근 사진 8장");
    eq(j.parsed?.brand, "쉿", "당근 parsed.brand");
    eq([j.parsed?.width, j.parsed?.depth, j.parsed?.height], [1900, 1800, 2200], "당근 parsed 규격");
    ok(Array.isArray(j.parsed?.options) && j.parsed.options.includes("에어컨"), "당근 parsed 옵션 에어컨");
    ok(typeof j.description === "string" && j.description.includes("쉿 방음부스"), "당근 본문");
  }
  {
    const j = await live("https://web.joongna.com/product/221547745");
    console.log("\n  [중고나라] " + JSON.stringify({ ok: j.ok, source: j.source, title: j.title, price: j.price, region: j.region, status: j.status, images: j.images?.length, parsed: j.parsed, ms: j._ms }));
    ok(j.ok === true, "중고나라 실링크 ok");
    eq(j.source, "joongna", "중고나라 source");
    eq(j.price, 850000, "중고나라 가격");
    eq(j.status, "reserved", "중고나라 상태");
    ok(String(j.region).includes("경기도 포천시 어룡동"), "중고나라 지역", j.region);
    eq(j.parsed?.brand, "뮤지쿠스", "중고나라 브랜드");
    eq([j.parsed?.width, j.parsed?.depth], [1480, 1480], "중고나라 규격");
  }
  {
    const j = await live("https://m.bunjang.co.kr/products/421634500");
    console.log("\n  [번개장터] " + JSON.stringify({ ok: j.ok, source: j.source, title: j.title, price: j.price, region: j.region, status: j.status, images: j.images?.length, parsed: j.parsed, ms: j._ms }));
    ok(j.ok === true, "번개장터 실링크 ok");
    eq(j.source, "bunjang", "번개장터 source");
    eq(j.price, 1490000, "번개장터 가격");
    eq(j.status, "active", "번개장터 상태");
    eq([j.parsed?.width, j.parsed?.depth], [1480, 2040], "번개장터 규격");
    ok(j.description.includes("비프리2.0"), "번개장터 본문");
  }
  {
    const j = await live("https://naver.me/FLEP2ctv");
    console.log("\n  [네이버 단축] " + JSON.stringify({ ok: j.ok, source: j.source, name: j.name, address: j.address, jibunAddress: j.jibunAddress, placeId: j.placeId, ms: j._ms }));
    ok(j.ok === true, "네이버 단축 ok");
    eq(j.kind, "place", "네이버 kind place");
    eq(j.source, "naver", "네이버 source");
    eq(j.name, "광화문", "네이버 상호");
    ok(String(j.address).includes("서울 종로구 효자로 12"), "네이버 도로명 주소", j.address);
  }
  {
    const j = await live("https://naver.me/xUoNAw43");
    console.log("\n  [네이버 주소형] " + JSON.stringify({ ok: j.ok, source: j.source, name: j.name, address: j.address, ms: j._ms }));
    ok(j.ok === true, "네이버 주소형 단축 ok");
    ok(String(j.address).includes("서울특별시 강남구 선릉로93길 40") || String(j.address).includes("서울 강남구 선릉로93길 40"), "네이버 주소형 주소", JSON.stringify({ name: j.name, address: j.address }));
    ok(j.address !== "new", "네이버 주소형 주소가 'new'가 아님");
  }
  {
    const j = await live("https://kko.to/MFjrHx2jj");
    console.log("\n  [카카오 단축] " + JSON.stringify({ ok: j.ok, source: j.source, name: j.name, address: j.address, placeId: j.placeId, ms: j._ms }));
    ok(j.ok === true, "카카오 단축 ok");
    eq(j.kind, "place", "카카오 kind place");
    eq(j.source, "kakao", "카카오 source");
    ok(String(j.name).includes("스파크플러스"), "카카오 상호", j.name);
    ok(String(j.address).includes("서울 강남구 선릉로93길 40"), "카카오 도로명 주소", j.address);
  }
  {
    const j = await live("https://kko.to/IkFdzTQXJs");
    console.log("\n  [카카오 앱링크형] " + JSON.stringify({ ok: j.ok, source: j.source, name: j.name, address: j.address, placeId: j.placeId, ms: j._ms }));
    ok(j.ok === true, "카카오 앱링크형 단축 ok");
    ok(String(j.name).length > 0 && String(j.address).length > 0, "카카오 앱링크형 상호·주소", JSON.stringify({ name: j.name, address: j.address }));
  }
  {
    const j = await live("https://www.daangn.com/articles/1");
    console.log("\n  [없는 매물] " + JSON.stringify(j));
    ok(j.ok === false && j.fallback === "paste_text", "없는 매물 → ok:false + paste_text 폴백", JSON.stringify(j));
  }
  {
    const t0 = Date.now();
    const j = await live("https://www.daangn.com/articles/1313192604?share=true");
    ok(j._ms < 6000, "당근 응답 5초 예산 내", j._ms + "ms");
  }
}

console.log(`\n=== 결과: 통과 ${pass} · 실패 ${fail} ===`);
if (fail) { console.log("실패 목록:\n - " + failures.join("\n - ")); process.exit(1); }
