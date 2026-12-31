/* =====================================================================
 * 베오방음 · fetch-listing (Supabase Edge Function)
 * ---------------------------------------------------------------------
 * ① 중고 방음부스 공개 매물 링크(당근마켓 · 중고나라 · 번개장터)를 읽어
 *    제목·가격·지역·본문·상태·사진 + 부스 스펙(브랜드·가로·세로·높이·등급·옵션)을
 *    돌려준다.
 * ② 네이버지도(naver.me) · 카카오맵(kko.to) 단축 지도 링크를 풀어서
 *    상호 · 도로명 주소 · 좌표를 돌려준다.
 *
 * · AI/LLM 미사용 — 정규식 + HTML 메타 + JSON-LD/Remix 데이터만 파싱 (한도 0원)
 * · 이전설치비 금액은 절대 계산/반환하지 않는다 (다닐님이 직접 정하는 값)
 * · SSRF 방지: 허용 호스트 화이트리스트 + https 만 + 홉별 재검증 + 사설 IP 차단
 *              + 5초 타임아웃 + 응답 2.5MB 제한 + 리다이렉트 5홉 제한
 * · CORS: https://beosoundproof.com 및 로컬 테스트 오리진만 허용
 *
 * 2026-12-20 · 다닐 (베오방음 관리자 시스템)
 * 2027-01-01 · E안 — 판매 상태 판정을 status_rules.json 한 기준으로 단일화
 *              (scripts/check-market-source-links.py 와 같은 표를 쓴다) · go.bgzt.link
 *              번개장터 공유 단축링크 해석 · 파서 엣지 케이스 보완
 * ===================================================================== */

/* ---------- 설정 ---------- */
export const VERSION = "2027-01-01.1";

/* 당근·중고나라·번개장터·카카오맵은 일반 브라우저 UA를 막고 OG 크롤러 UA에는
 * 서버렌더 HTML(본문 포함)을 그대로 내려준다. (실측: 2026-12-20) */
const FETCH_UA = "facebookexternalhit/1.1";
const ACCEPT = "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8";
const ACCEPT_LANGUAGE = "ko-KR,ko;q=0.9,en;q=0.5";

const MAX_BYTES = 2_500_000;      /* 응답 최대 2.5MB */
const FETCH_TIMEOUT_MS = 5_000;   /* 링크 1개 읽기 총 5초 (리다이렉트+본문 포함) */
const MAX_REDIRECTS = 5;
const RATE_WINDOW_MS = 60_000;
const RATE_MAX = 60;              /* IP당 분당 60회 (인스턴스 로컬 방어) */

/* ---------- 허용 호스트 (SSRF 화이트리스트) ---------- */
export const LISTING_HOSTS = new Set<string>([
  /* 당근마켓 */
  "daangn.com", "www.daangn.com",
  /* 중고나라 */
  "joongna.com", "www.joongna.com", "m.joongna.com", "web.joongna.com",
  /* 번개장터 */
  "bunjang.co.kr", "www.bunjang.co.kr", "m.bunjang.co.kr",
  /* 번개장터 공유 단축링크 (상품 ID 로 풀어서 다시 읽는다) */
  "go.bgzt.link",
]);

export const MAP_HOSTS = new Set<string>([
  /* 네이버 지도 */
  "naver.me", "map.naver.com", "m.map.naver.com", "m.place.naver.com",
  "pcmap.place.naver.com", "place.naver.com",
  /* 카카오맵 */
  "kko.to", "map.kakao.com", "place.map.kakao.com", "applink.map.kakao.com",
]);

export const ALLOWED_HOSTS = new Set<string>([...LISTING_HOSTS, ...MAP_HOSTS]);

export const ALLOWED_ORIGINS = new Set<string>([
  "https://beosoundproof.com",
  "https://www.beosoundproof.com",
]);
const LOCAL_ORIGIN_RE = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

/* 위험 스킴·사설 주소 차단 */
const PRIVATE_V4_RE = /^(?:0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.|224\.|225\.|226\.|227\.|228\.|229\.|230\.|231\.|232\.|233\.|234\.|235\.|236\.|237\.|238\.|239\.|24\d\.|25[0-5]\.)/;

/* ---------- 타입 ---------- */
export type ListingSource = "daangn" | "joongna" | "bunjang";
export type PlaceSource = "naver" | "kakao";
/* 상세 상태 — 응답에는 deleted 를 빼고 나간다(삭제된 글은 ok:false not_found 로 떨어진다) */
export type StatusCode = "active" | "reserved" | "sold" | "hidden" | "deleted" | "unknown";
/* 생존 점검(check-market-source-links.py)이 기록하는 4값 — 같은 표를 투영한 결과 */
export type SurvivalStatus = "active" | "sold" | "deleted" | "unknown";

/* =====================================================================
 * 판매 상태 판정 — 단일 기준 (2027-01-01)
 * ---------------------------------------------------------------------
 * supabase/functions/fetch-listing/status_rules.json 의 rules 표가 유일한 정본이다.
 * · 이 파일(Promise 단일 배포용)은 같은 표를 아래 상수로 들고 있고,
 *   test.ts 가 status_rules.json 과 값이 같은지 매번 대조한다.
 * · scripts/check-market-source-links.py 는 같은 JSON 을 읽어 classify() 에 쓴다.
 *   그래서 같은 매물이 화면(응답)과 생존 점검에서 다른 답을 내지 않는다.
 *   (생존 점검 어휘는 4값이라 survival 표로 투영: reserved→active, hidden→unknown)
 * ===================================================================== */
export const PM_STATUS_RULES = {
  daangn: [
    ["delet", "deleted"], ["reserv", "reserved"], ["sold", "sold"], ["closed", "sold"],
    ["hidden", "hidden"], ["onsale", "active"], ["selling", "active"], ["active", "active"], ["ongoing", "active"],
  ] as [string, StatusCode][],
  joongna: { "0": "active", "1": "reserved", "2": "sold", "9": "sold", "4": "deleted" } as Record<string, StatusCode>,
  bunjang: [
    ["limitedavailability", "reserved"], ["outofstock", "sold"], ["soldout", "sold"],
    ["discontinued", "sold"], ["instock", "active"], ["onlineonly", "active"],
  ] as [string, StatusCode][],
};
export const PM_SURVIVAL_MAP: Record<StatusCode, SurvivalStatus> = {
  active: "active", reserved: "active", sold: "sold", deleted: "deleted", hidden: "unknown", unknown: "unknown",
};

/* 원시 신호 → 상세 상태. source: daangn(상태 문자열) · joongna(productStatus 코드) · bunjang(availability) */
export function canonicalStatus(source: ListingSource, signal: string | number | null | undefined): StatusCode {
  if (source === "joongna") {
    const k = String(signal == null ? "" : signal).trim();
    return PM_STATUS_RULES.joongna[k] || "unknown";
  }
  const s = String(signal == null ? "" : signal).toLowerCase().trim();
  if (!s) return "unknown";
  const rules = source === "daangn" ? PM_STATUS_RULES.daangn : PM_STATUS_RULES.bunjang;
  for (const [needle, st] of rules) if (s.includes(needle)) return st;
  return "unknown";
}

/* 상세 상태 → 생존 점검 4값 */
export function toSurvivalStatus(st: StatusCode | string): SurvivalStatus {
  return PM_SURVIVAL_MAP[st as StatusCode] || "unknown";
}

export interface ParsedBooth {
  brand: string;
  width: number | null;
  depth: number | null;
  height: number | null;
  grade: string;
  options: string[];
  /* 보조 필드 (관리자 메모용) */
  typeRaw: string;
  condition: string;
  model: string;
}

export interface ListingResult {
  ok: true;
  kind: "listing";
  source: ListingSource;
  inputUrl: string;
  url: string;
  title: string;
  price: number | null;
  region: string;
  description: string;
  status: StatusCode;
  statusLabel: string;
  images: string[];
  seller: string;
  parsed: ParsedBooth;
  text: string;             /* 제목+본문 — admin.html 기존 붙여넣기 파서(pmParseAll)에 그대로 넘길 수 있음 */
  partial?: boolean;        /* JSON-LD/OG만으로 읽은 경우 true */
  fetchedAt: string;
}

export interface PlaceResult {
  ok: true;
  kind: "place";
  source: PlaceSource;
  inputUrl: string;
  finalUrl: string;
  name: string;
  address: string;          /* 도로명 주소 */
  jibunAddress: string;     /* 지번 주소 (네이버만 제공) */
  placeId: string;
  lat: number | null;
  lng: number | null;
  fetchedAt: string;
}

/* ---------- 공통 유틸 ---------- */
class FetchFail extends Error {
  reason: string;
  constructor(reason: string) { super(reason); this.reason = reason; }
}

function normHost(u: URL): string {
  return u.hostname.toLowerCase().replace(/\.$/, "");
}

export function isIpLiteral(host: string): boolean {
  const h = host.replace(/^\[|\]$/g, "");
  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(h)) return true;
  if (h.includes(":")) return true; /* IPv6 */
  return false;
}

export function isPrivateIp(ip: string): boolean {
  const s = String(ip || "").trim().toLowerCase();
  if (!s) return true;
  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(s)) {
    if (PRIVATE_V4_RE.test(s + ".")) return true;
    const first = Number(s.split(".")[0]);
    return first >= 224;
  }
  if (s === "::1" || s === "::" || s.startsWith("fe80:") || s.startsWith("fc") || s.startsWith("fd") || s.startsWith("::ffff:")) return true;
  return false;
}

/* DNS 조회가 가능한 런타임(Deno)이면 사설 IP로 풀리는 호스트도 막는다.
 * (호스트 화이트리스트가 1차 방어, 이건 보강) */
async function checkPublicDns(host: string): Promise<void> {
  const dns = (globalThis as any).Deno?.resolveDns;
  if (typeof dns !== "function") return;
  try {
    const v4 = await dns(host, "A");
    const list: string[] = Array.isArray(v4) ? v4 : [];
    for (const ip of list) {
      if (isPrivateIp(String(ip))) throw new FetchFail("blocked_private_ip");
    }
  } catch (e) {
    if (e instanceof FetchFail) throw e;
    /* 조회 실패(런타임 DNS 제한 등)는 화이트리스트로 이미 검증됐으므로 계속 */
  }
}

export function validateInput(raw: string): { ok: true; url: URL } | { ok: false; reason: string; message: string } {
  let s = String(raw == null ? "" : raw).trim();
  if (!s) return { ok: false, reason: "empty_url", message: "링크를 입력해 주세요." };
  /* 링크가 아니라 주변 문장째 붙여넣은 경우 URL만 뽑아낸다 */
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) s = s.replace(/^[^\s]*?(https?:\/\/)/i, "$1");
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) {
    const m = s.match(/(?:www\.|m\.)?(?:daangn\.com|joongna\.com|bunjang\.co\.kr|go\.bgzt\.link|naver\.me|kko\.to|map\.naver\.com|map\.kakao\.com|place\.map\.kakao\.com|m\.place\.naver\.com)\/\S*/i);
    if (m) s = "https://" + m[0];
  }
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) return { ok: false, reason: "bad_url", message: "링크 주소를 찾지 못했어요." };
  /* 문장에 섞인 링크는 첫 URL 토큰만 */
  if (/\s/.test(s)) {
    const first = s.split(/\s+/).find((x) => /^https?:\/\//i.test(x));
    if (first) s = first;
  }
  let u: URL;
  try { u = new URL(s); } catch { return { ok: false, reason: "bad_url", message: "링크 주소 형식이 올바르지 않아요." }; }
  if (u.username || u.password) return { ok: false, reason: "host_not_allowed", message: "허용되지 않은 링크예요." };
  if (u.protocol === "http:") u.protocol = "https:"; /* http로 공유된 지도 링크는 https로 올려서만 접속 */
  if (u.protocol !== "https:") return { ok: false, reason: "host_not_allowed", message: "https 링크만 열 수 있어요." };
  if (u.port && u.port !== "443") return { ok: false, reason: "host_not_allowed", message: "허용되지 않은 포트예요." };
  const host = normHost(u);
  if (isIpLiteral(host) || !ALLOWED_HOSTS.has(host)) {
    return { ok: false, reason: "host_not_allowed", message: "지원하지 않는 링크예요. 당근·중고나라·번개장터 매물 링크나 네이버·카카오 지도 링크만 열 수 있어요." };
  }
  return { ok: true, url: u };
}

function detectSource(host: string): ListingSource | PlaceSource | "unknown" {
  if (LISTING_HOSTS.has(host)) {
    if (host.endsWith("daangn.com")) return "daangn";
    if (host.endsWith("joongna.com")) return "joongna";
    if (host.endsWith("bunjang.co.kr") || host.endsWith("bgzt.link")) return "bunjang";
  }
  if (MAP_HOSTS.has(host)) {
    if (host === "naver.me" || host.endsWith("naver.com")) return "naver";
    if (host === "kko.to" || host.endsWith("kakao.com")) return "kakao";
  }
  return "unknown";
}

function sleep(ms: number): Promise<void> { return new Promise((r) => setTimeout(r, ms)); }

/* ---------- 제한 크기 본문 읽기 ---------- */
async function readBodyLimited(res: Response, maxBytes: number): Promise<string> {
  if (!res.body) return "";
  const reader = res.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      total += value.byteLength;
      if (total > maxBytes) {
        try { await reader.cancel(); } catch { /* ignore */ }
        throw new FetchFail("too_large");
      }
      chunks.push(value);
    }
  } catch (e) {
    if (e instanceof FetchFail) throw e;
    throw new FetchFail("network_error");
  }
  const merged = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.byteLength; }
  return new TextDecoder("utf-8").decode(merged);
}

function isRedirectStatus(status: number): boolean {
  return status === 301 || status === 302 || status === 303 || status === 307 || status === 308;
}

/* 리다이렉트 Location을 다음 홉으로 검증 (https 강제 + 화이트리스트 + 자격증명/포트 금지) */
function nextHop(cur: URL, location: string): URL {
  let next: URL;
  try { next = new URL(location, cur); } catch { throw new FetchFail("bad_redirect"); }
  if (next.protocol === "http:") next.protocol = "https:";
  if (next.protocol !== "https:") throw new FetchFail("blocked_redirect");
  if (next.username || next.password) throw new FetchFail("blocked_redirect");
  if (next.port && next.port !== "443") throw new FetchFail("blocked_redirect");
  const host = normHost(next);
  if (isIpLiteral(host) || !ALLOWED_HOSTS.has(host)) throw new FetchFail("blocked_redirect");
  return next;
}

interface PageResult { url: URL; html: string; chain: string[]; }

/* 페이지 1개 읽기 — 매 홉 Location 검증, 총 timeoutMs 안에서만 */
async function fetchPage(start: URL, timeoutMs: number, acceptTypes: string[]): Promise<PageResult> {
  const deadline = Date.now() + timeoutMs;
  let cur = start;
  const chain: string[] = [cur.href];
  for (let hop = 0; hop <= MAX_REDIRECTS; hop++) {
    if (isIpLiteral(normHost(cur)) || !ALLOWED_HOSTS.has(normHost(cur))) throw new FetchFail("blocked_redirect");
    await checkPublicDns(normHost(cur));
    const remain = deadline - Date.now();
    if (remain <= 0) throw new FetchFail("timeout");
    const ctrl = new AbortController();
    const timer = setTimeout(() => { try { ctrl.abort(); } catch { /* ignore */ } }, remain);
    let res: Response;
    try {
      res = await fetch(cur.href, {
        method: "GET",
        redirect: "manual",
        signal: ctrl.signal,
        headers: { "User-Agent": FETCH_UA, "Accept": ACCEPT, "Accept-Language": ACCEPT_LANGUAGE },
      });
    } catch (e) {
      clearTimeout(timer);
      if (ctrl.signal.aborted) throw new FetchFail("timeout");
      throw new FetchFail("network_error");
    }
    try {
      if (isRedirectStatus(res.status)) {
        const loc = res.headers.get("location") || "";
        try { await res.body?.cancel(); } catch { /* ignore */ }
        if (!loc) throw new FetchFail("bad_redirect");
        if (hop === MAX_REDIRECTS) throw new FetchFail("too_many_redirects");
        cur = nextHop(cur, loc);
        chain.push(cur.href);
        continue;
      }
      if (res.status === 403) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("blocked"); }
      if (res.status === 429) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("rate_limited"); }
      if (res.status === 404 || res.status === 410) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("not_found"); }
      if (!res.ok) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("http_" + res.status); }
      const ct = (res.headers.get("content-type") || "").toLowerCase();
      if (ct && !acceptTypes.some((a) => ct.includes(a))) {
        try { await res.body?.cancel(); } catch { /* ignore */ }
        throw new FetchFail("not_html");
      }
      const html = await readBodyLimited(res, MAX_BYTES);
      return { url: cur, html, chain };
    } finally {
      clearTimeout(timer);
    }
  }
  throw new FetchFail("too_many_redirects");
}

/* =====================================================================
 * HTML 파싱 도구
 * ===================================================================== */
export function decodeEntities(s: string): string {
  return String(s == null ? "" : s)
    .replace(/&#x([0-9a-f]+);/gi, (_m, h) => { try { return String.fromCodePoint(parseInt(h, 16)); } catch { return ""; } })
    .replace(/&#(\d+);/g, (_m, d) => { try { return String.fromCodePoint(parseInt(d, 10)); } catch { return ""; } })
    .replace(/&nbsp;/gi, " ")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&amp;/gi, "&");
}

function parseAttrs(tag: string): Record<string, string> {
  const attrs: Record<string, string> = {};
  const re = /([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(tag))) {
    attrs[m[1].toLowerCase()] = decodeEntities(m[2] ?? m[3] ?? m[4] ?? "");
  }
  return attrs;
}

export interface MetaInfo { byKey: Record<string, string>; title: string; }

export function getMetas(html: string): MetaInfo {
  const byKey: Record<string, string> = {};
  const re = /<meta\b[^>]*>/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(html))) {
    const a = parseAttrs(m[0]);
    const key = String(a.property || a.name || a.id || a.itemprop || "").toLowerCase().trim();
    if (!key) continue;
    if (a.content != null && byKey[key] === undefined) byKey[key] = a.content;
  }
  const tm = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const title = tm ? decodeEntities(tm[1]).replace(/\s+/g, " ").trim() : "";
  return { byKey, title };
}

export function getJsonLd(html: string): any[] {
  const out: any[] = [];
  const re = /<script\b[^>]*type\s*=\s*["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(html))) {
    const raw = m[1].trim();
    if (!raw) continue;
    try { out.push(JSON.parse(raw)); } catch {
      try { out.push(JSON.parse(decodeEntities(raw))); } catch { /* skip broken JSON-LD */ }
    }
  }
  return out;
}

export function flattenLd(docs: any[]): any[] {
  const out: any[] = [];
  const visit = (x: any) => {
    if (!x) return;
    if (Array.isArray(x)) { x.forEach(visit); return; }
    if (typeof x === "object") {
      if (Array.isArray(x["@graph"])) visit(x["@graph"]);
      out.push(x);
    }
  };
  docs.forEach(visit);
  return out;
}

function ldProducts(docs: any[]): any[] {
  return flattenLd(docs).filter((n) => {
    const t = n && n["@type"];
    return t === "Product" || (Array.isArray(t) && t.includes("Product"));
  });
}

/* `window.__remixContext = {...}` 같은 대입형 JSON을 중괄호 짝맞춤으로 뽑는다 */
export function extractAssignedJson(html: string, marker: string): any | null {
  const idx = html.indexOf(marker);
  if (idx < 0) return null;
  const eq = html.indexOf("=", idx + marker.length);
  if (eq < 0) return null;
  const brace = html.indexOf("{", eq);
  if (brace < 0) return null;
  let depth = 0, inStr = false, esc = false, quote = "";
  for (let i = brace; i < html.length; i++) {
    const ch = html[i];
    if (inStr) {
      if (esc) { esc = false; continue; }
      if (ch === "\\") { esc = true; continue; }
      if (ch === quote) inStr = false;
      continue;
    }
    if (ch === '"') { inStr = true; quote = ch; continue; }
    if (ch === "{") depth++;
    else if (ch === "}") {
      depth--;
      if (depth === 0) {
        const s = html.slice(brace, i + 1);
        try { return JSON.parse(s); } catch { return null; }
      }
    }
  }
  return null;
}

function deepFindProduct(node: any, depth = 0): any | null {
  if (!node || depth > 10) return null;
  if (Array.isArray(node)) {
    for (const v of node) { const r = deepFindProduct(v, depth + 1); if (r) return r; }
    return null;
  }
  if (typeof node === "object") {
    if (typeof node.content === "string" && typeof node.title === "string" &&
        Array.isArray(node.images) && node.price !== undefined) return node;
    for (const k of Object.keys(node)) {
      const r = deepFindProduct(node[k], depth + 1);
      if (r) return r;
    }
  }
  return null;
}

export function parsePrice(v: any): number | null {
  if (v == null) return null;
  if (typeof v === "number") return Number.isFinite(v) ? Math.round(v) : null;
  if (typeof v === "object") return parsePrice(v.price ?? v.value ?? null);
  const s = String(v).replace(/,/g, "");
  const m = s.match(/\d+(?:\.\d+)?/);
  if (!m) return null;
  const n = Math.round(Number(m[0]));
  return Number.isFinite(n) ? n : null;
}

const STATUS_LABEL: Record<StatusCode, string> = {
  active: "판매중", reserved: "예약중", sold: "거래완료", hidden: "숨김", deleted: "삭제됨", unknown: "",
};

function statusFromAvailability(a: any): StatusCode {
  return canonicalStatus("bunjang", a);
}

/* "경기도 포천시 어룡동", "경기도 광주 태전동" 같은 주소 구간을 설명글에서 뽑는다 */
const REGION_PROVINCE = "(?:서울특별시|서울|부산광역시|부산|대구광역시|대구|인천광역시|인천|광주광역시|광주|대전광역시|대전|울산광역시|울산|세종특별자치시|세종|경기도|경기|강원특별자치도|강원|충청북도|충북|충청남도|충남|전북특별자치도|전북|전라남도|전남|경상북도|경북|경상남도|경남|제주특별자치도|제주)";
const REGION_RE = new RegExp(REGION_PROVINCE + "\\s+([가-힣]{2,6}(?:시|군|구)?)\\s+([가-힣0-9]{1,6}(?:동|읍|면|가|리))");

export function addressFromText(text: string): string {
  const m = String(text || "").match(REGION_RE);
  if (!m) return "";
  return m[0].replace(/\s+/g, " ").trim();
}

/* =====================================================================
 * 부스 스펙 파서 (admin.html 붙여넣기 파서 pmExtractSpec 이식)
 * ===================================================================== */
const PM_BRANDS = [
  "베오방음", "닥터방음", "뮤지쿠스", "조용한청년들", "지이방음", "소리박스", "세이브존",
  "우드사운드", "방음나라", "큐브방음", "큐브", "아지트", "어쿠스틱스",
  "하모니방음", "사운드프리", "드림방음", "에이원방음", "드림디자인", "소리지오", "탐소리큐브",
  "바른방음", "제이케이컴퍼니", "소리방음부스", "묵묵한감동", "묵묵한 감동", "코렐", "jk방음",
];
const PM_BRAND_EN: [string, string][] = [
  ["beosoundproof", "베오방음"], ["soundfree", "사운드프리"], ["drsound", "닥터방음"],
  ["musicus", "뮤지쿠스"], ["muscus", "뮤지쿠스"], ["soundbox", "소리박스"], ["beo", "베오방음"],
];
/* 낱말 하나로는 흔한 단어라 '방음/부스'나 따옴표가 붙을 때만 브랜드로 본다 */
const PM_BRAND_CONTEXT = ["쉿", "어썸", "도피오", "사운드블럭"];
const PM_BRAND_STOP = /^(?:타사|기타|미상|없음|모름|자사|부스|방음부스|방음|제조사|브랜드|중고|신규|이전|이전설치|신규설치|유형|규격|옵션|기존|현재)$/;
const PM_UNIT_SRC = "(?:mm|cm|센티미터|센티|밀리미터|밀리|m)";
const PM_NUM_SRC = "(?:\\d{3,4}|\\d{1,2}(?:[.,]\\d{1,3})?)(?![\\d.])";
const PM_NUM_LBL = "(?:\\d{3,4}|\\d{1,2}(?:[.,]\\d{1,3})?)(?![\\d.])";
const PM_AXIS_SRC = "\\s*[\\(（]\\s*[^()（），,]{1,6}\\s*[\\)）]";

const PM_TYPE_RULES: { re: RegExp; val: string }[] = [
  { re: /슈퍼\s?싱글\s?플러스|싱글\s?플러스/, val: "슈퍼싱글 플러스" },
  { re: /더블\s?프리미어/, val: "더블 프리미어" },
  { re: /세미\s?더블/, val: "세미더블" },
  { re: /청력\s?검사\s?실/, val: "청력검사실" },
  { re: /(?:^|[\s,·\/])1\s?인\s?(?:구조|용|부스)/, val: "슈퍼싱글" },
  { re: /(?:^|[\s,·\/])2\s?인\s?(?:구조|용|부스)/, val: "더블" },
  { re: /이중\s?부스|2\s?중\s?부스|이중(?!\s?(?:도어|문|창|유리))|2\s?중(?!\s?(?:도어|문|창))/, val: "이중부스" },
  { re: /(?:^|[\s,·\/])(?:단층(?:\s?부스)?|1\s?중)(?=$|[\s,·\/])/, val: "단층" },
  { re: /더블/, val: "더블" },
  { re: /슈퍼\s?싱글/, val: "슈퍼싱글" },
  { re: /(?:^|[\s,·\/])미니(?:\s?부스)?(?=$|[\s,·\/])/, val: "미니" },
  { re: /싱글/, val: "슈퍼싱글" },
];

function pmClean(s: any): string { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }

function pmNormBrand(v: any): string {
  const s = pmClean(v).replace(/^[,:：\-\/]+|[.,:：\-\/]+$/g, "");
  if (!s || s.length > 16) return "";
  const compact = s.replace(/\s+/g, "");
  const lc = compact.toLowerCase();
  for (const e of PM_BRAND_EN) { if (lc === e[0]) return e[1]; }
  for (const b of PM_BRANDS) { if (compact === b) return b; }
  if (PM_BRAND_STOP.test(compact)) return "";
  if (!/^[가-힣A-Za-z0-9]{2,14}$/.test(compact)) return "";
  return s;
}

function pmBrandEnMatch(spacedLower: string): string {
  let best: { ko: string; idx: number; len: number } | null = null;
  for (const [al, ko] of PM_BRAND_EN) {
    const pat = al.split("").join("\\s*");
    const rx = new RegExp("(?:^|[^a-z])" + pat + "(?:[^a-z]|$)");
    const m = rx.exec(spacedLower);
    if (m && (!best || m.index < best.idx || (m.index === best.idx && al.length > best.len))) {
      best = { ko, idx: m.index, len: al.length };
    }
  }
  return best ? best.ko : "";
}

export function pmExtractBrand(text: string): string {
  const t = String(text || "");
  const lab = t.match(/(?:제조사|브랜드|메이커|제작사)\s*[:：]?\s*([가-힣A-Za-z0-9&.\-]{2,16})/);
  if (lab) { const b = pmNormBrand(lab[1]); if (b) return b; }
  const compact = t.replace(/\s+/g, "");
  let best = "", bestIdx = -1;
  for (const nm of PM_BRANDS) {
    const idx = compact.indexOf(nm);
    if (idx < 0) continue;
    if (bestIdx < 0 || idx < bestIdx || (idx === bestIdx && nm.length > best.length)) { best = nm; bestIdx = idx; }
  }
  if (best) return best;
  for (const nm of PM_BRAND_CONTEXT) {
    const rx = new RegExp(
      nm + "[\\s'‘’\"“”]{0,3}[가-힣A-Za-z0-9.\\-]{0,10}\\s?(?:방음|부스)" +
      "|['‘’\"“”]\\s?" + nm + "\\s?['‘’\"“”]"
    );
    if (rx.test(t)) return nm;
  }
  return pmBrandEnMatch(t.toLowerCase().replace(/\s+/g, " "));
}

export function pmExtractType(text: string): { type: string; raw: string } {
  const t = String(text || "");
  /* 문답형 등급 — "2.싱글&세미커플&더블 (여부)\n: 싱글" 처럼 질문 줄 안의 '더블'을 고르지 않고
     바로 아래(또는 같은 줄) 답을 먼저 읽는다. 싱글은 화면 등급명 '슈퍼싱글'로 맞춘다. */
  const ans = t.match(/(?:여부|등급|구조|규격)\s*[\)）]?\s*(?:\n\s*)?[:：]\s*(슈퍼\s?싱글|더블|미니|싱글)(?=$|\s|[),.。])/);
  if (ans) { const v = ans[1].replace(/\s+/g, ""); return { type: v === "싱글" ? "슈퍼싱글" : v, raw: ans[1] }; }
  for (const r of PM_TYPE_RULES) {
    const m = t.match(r.re);
    if (m) {
      const raw = pmClean(m[0]).replace(/^[\s,·\/]+|[\s,·\/]+$/g, "");
      return { type: r.val, raw };
    }
  }
  return { type: "", raw: "" };
}

export function pmExtractOptions(text: string): string[] {
  const t = String(text || "");
  const opts: string[] = [];
  const add = (v: string) => { if (v && opts.indexOf(v) < 0) opts.push(v); };
  if (/시스템\s?도어|시스템\s?유리\s?도어/.test(t)) add("시스템도어");
  if (/방음\s?도어/.test(t)) add("방음도어");
  if (/이중\s?도어|이중\s?문/.test(t)) add("이중도어");
  if (/목문/.test(t)) add("목문");
  if (/시창|유리\s?창|유리\s?도어/.test(t)) add(/시창/.test(t) ? "시창" : "유리창");
  const am = t.match(/(?:에어컨|냉방)/);
  if (am) {
    const win = t.slice(Math.max(0, am.index - 10), am.index + am[0].length + 12);
    const st = /타공/.test(win) ? "타공" : (/없(?:음|어|습니다|이|고)?/.test(win) ? "없음" : (/설치/.test(win) ? "설치" : ""));
    add("에어컨" + (st ? " " + st : ""));
  }
  if (/LED|조명/i.test(t)) add("LED 조명");
  if (/콘센트/.test(t)) add("콘센트");
  if (/(?:환기\s?팬|환풍기|환풍구|환기\s?장치)/.test(t)) add("환기팬");
  if (/라인\s?타공/.test(t)) add("라인타공");
  if (/바닥\s?방진/.test(t)) add("바닥방진");
  else if (/방진/.test(t)) add("방진");
  if (/레일\s?등/.test(t)) add("레일등");
  return opts;
}

function pmToMm(numStr: any, unit: any): number {
  const s = String(numStr == null ? "" : numStr).replace(/\s/g, "");
  if (!s) return 0;
  let n: number;
  if (/^\d{1,2},\d{3}$/.test(s)) n = Number(s.replace(",", ""));
  else n = Number(s.replace(",", "."));
  if (!isFinite(n) || n <= 0) return 0;
  const u = String(unit || "").toLowerCase();
  if (u === "cm" || u.indexOf("센티") === 0) n = n * 10;
  else if (u === "mm" || u.indexOf("밀리") === 0) n = n;
  else if (u === "m") n = n * 1000;
  else if (n < 100) n = n * 1000;
  else if (n < 600) n = n * 10;
  n = Math.round(n);
  if (n < 600 || n > 8000) return 0;
  return n;
}

function pmMaskNonDim(text: string): string {
  let s = String(text || "");
  s = s.replace(/(?:\+?82[\s\-]?)?0?1[016789][\s.\-]?\d{3,4}[\s.\-]?\d{4}/g, " ");
  s = s.replace(/\d{4}\s*[.\-\/년]\s*\d{1,2}\s*[.\-\/월]\s*\d{1,2}\s*일?/g, " ");
  s = s.replace(/\d{1,2}\s*월\s*\d{1,2}\s*일/g, " ");
  s = s.replace(/\d{1,2}\s*:\s*\d{2}/g, " ");
  s = s.replace(/(?:오전|오후)\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?/g, " ");
  s = s.replace(/\d[\d,.]*\s*(?:만\s*원|원|%|개|명|회|차)/g, " ");
  return s;
}

/* 내부/내경 줄은 '그 글자 가까이에 숫자가 있을 때'(= 내부 치수)만 자른다.
 * ('그레이 내부 흡음 패널'처럼 내부 소재를 말하는 문장은 규격으로 보지 않는다) */
const INNER_DIM_RE = /(?:내부|내경|내측|inner)[^\n\d]{0,10}\d/;
const OUTER_DIM_RE = /(?:외부|외경|outer)[^\n\d]{0,12}\d/;
function pmDropInnerDims(s: string): string {
  const lines = String(s || "").split("\n");
  const hasOuter = lines.some((l) => OUTER_DIM_RE.test(l));
  if (!hasOuter) return s;
  const out: string[] = [];
  for (const l of lines) {
    if (!INNER_DIM_RE.test(l)) { out.push(l); continue; }
    const mo = l.match(OUTER_DIM_RE);
    const mi = l.match(/(?:내부|내경|내측|inner)/);
    if (mo && mi && mo.index! < mi.index!) {
      /* 같은 줄 앞쪽에 외부 치수가 있으면 내부 치수 꼬리만 잘라낸다 */
      let cut = l.slice(0, mi.index);
      cut = cut.replace(/[\/·,]?\s*$/, "");
      if (OUTER_DIM_RE.test(cut)) out.push(cut);
    }
  }
  return out.join("\n");
}

function pmDimPairRegex(): RegExp {
  return new RegExp(
    "(" + PM_NUM_SRC + ")(" + PM_AXIS_SRC + ")?\\s*(" + PM_UNIT_SRC + ")?(\\s*[x×X✕*]\\s*|\\s+)(" +
    PM_NUM_SRC + ")(" + PM_AXIS_SRC + ")?\\s*(" + PM_UNIT_SRC + ")?(?:(?:\\s*[x×X✕*]\\s*)(" +
    PM_NUM_SRC + ")(" + PM_AXIS_SRC + ")?\\s*(" + PM_UNIT_SRC + ")?)?", "g"
  );
}

function pmAxisKey(ax: any): string {
  if (!ax) return "";
  const s = String(ax).toUpperCase();
  if (/W|가로/.test(s)) return "w";
  if (/D|세로/.test(s)) return "d";
  if (/H|높이/.test(s)) return "h";
  return "";
}

function pmDimCheck(
  n1: any, ax1: any, u1: any, sep: any, n2: any, ax2: any, u2: any,
  n3: any, ax3: any, u3: any, pre: string, post: string
): { w: number; d: number; h: number } | null {
  if (!n1 || !n2) return null;
  if (pre && /[\d.,\-\/]/.test(pre)) return null;
  if (post && /^\d/.test(post)) return null;
  if (post && /^\s*(?:층|호|일|월|년|개|명|회|차|%|원|만)/.test(post)) return null;
  const sepIsX = /[x×X✕*]/.test(sep || "");
  if (!sepIsX) {
    const anyUnit = !!(u1 || u2 || u3);
    if (!anyUnit && !(/^\d{3,4}$/.test(n1) && /^\d{3,4}$/.test(n2))) return null;
  }
  const groupUnit = u1 || u2 || u3 || "";
  const a = pmToMm(n1, u1 || groupUnit);
  const b = pmToMm(n2, u2 || groupUnit);
  const c = n3 ? pmToMm(n3, u3 || groupUnit) : 0;
  if (!a || !b) return null;
  const res: { w: number; d: number; h: number } = { w: 0, d: 0, h: 0 };
  const toks: { v: number; k: string }[] = [{ v: a, k: pmAxisKey(ax1) }, { v: b, k: pmAxisKey(ax2) }];
  if (c) toks.push({ v: c, k: pmAxisKey(ax3) });
  toks.forEach((o) => { if (o.k && o.v && !res[o.k as "w" | "d" | "h"]) res[o.k as "w" | "d" | "h"] = o.v; });
  toks.forEach((o) => {
    if (!o.v) return;
    if (o.k && res[o.k as "w" | "d" | "h"] === o.v) return;
    if (!res.w) res.w = o.v; else if (!res.d) res.d = o.v; else if (!res.h) res.h = o.v;
  });
  if (!res.w || !res.d) return null;
  return { w: res.w, d: res.d, h: res.h || 0 };
}

export function pmExtractSpec(text: string): {
  type: string; typeRaw: string; brand: string; w: string; d: string; h: string; options: string[];
} {
  const t = String(text || "");
  const bt = pmExtractType(t);
  const out = { type: bt.type, typeRaw: bt.raw, brand: pmExtractBrand(t), w: "", d: "", h: "", options: pmExtractOptions(t) };
  /* 축 표기 정리 — "1938mm(가로)" → "1938(가로)mm" · "2200 높이" → "높이 2200"
     (치수를 먼저 보고 축이 괄호·뒤에 붙은 표기와 '높' 약어를 모두 읽게 한다) */
  const tAxis = t
    .replace(/(\d+(?:\.\d+)?)\s*(mm|cm|m)?\s*[\(（]\s*(가로|세로|높이|W|D|H)\s*[\)）]/g, "$1($3)$2")
    .replace(/(?<![\d,.])(?<!(?:가로|세로|높이|폭|깊이|넓이|약)[ \t]*)(\d{3,4})[ \t]*(mm|cm)?[ \t]*(높이|가로|세로|깊이|넓이|폭)(?![가-힣])/g, "$3 $1$2");
  const s0 = pmMaskNonDim(tAxis);
  const s = pmDropInnerDims(s0);
  let w = 0, d = 0, h = 0;
  const mw = s.match(new RegExp("(?:가로|넓이|폭)[ \\t]*(?:약|대략)?[ \\t]*[:：]?[ \\t]*(" + PM_NUM_LBL + ")[ \\t]*(" + PM_UNIT_SRC + ")?", "i"));
  const md = s.match(new RegExp("(?:세로|깊이)[ \\t]*(?:약|대략)?[ \\t]*[:：]?[ \\t]*(" + PM_NUM_LBL + ")[ \\t]*(" + PM_UNIT_SRC + ")?", "i"));
  /* 한 글자 약어 — 줄머리·불릿 뒤 "가 2345" · "세 2220" (단어 중간은 보지 않는다) */
  const ma = s.match(/(?:^|[\s•*])(?:가)[ \t]*[:：]?[ \t]*(\d{3,4}|\d{1,2}[,.]\d{3})\s*(mm|cm)?(?=$|[\s,])/m);
  const ms = s.match(/(?:^|[\s•*])(?:세)[ \t]*[:：]?[ \t]*(\d{3,4}|\d{1,2}[,.]\d{3})\s*(mm|cm)?(?=$|[\s,])/m);
  const mh = s.match(new RegExp("(?:높이|높)[ \\t]*(?:는|값|가)?[ \\t]*[:：]?[ \\t]*(" + PM_NUM_LBL + ")[ \\t]*(" + PM_UNIT_SRC + ")?", "i"));
  w = mw ? pmToMm(mw[1], mw[2] || "") : 0;
  d = md ? pmToMm(md[1], md[2] || "") : 0;
  h = mh ? pmToMm(mh[1], mh[2] || "") : 0;
  if (!w && ma) w = pmToMm(ma[1], ma[2] || "");
  if (!d && ms) d = pmToMm(ms[1], ms[2] || "");
  if (!w || !d || !h) {
    const rx = pmDimPairRegex();
    let mm: RegExpExecArray | null;
    while ((mm = rx.exec(s))) {
      const pre = mm.index > 0 ? s.charAt(mm.index - 1) : "";
      const post = s.slice(mm.index + mm[0].length);
      const info = pmDimCheck(mm[1], mm[2], mm[3], mm[4], mm[5], mm[6], mm[7], mm[8], mm[9], mm[10], pre, post);
      if (info) {
        if (!w) w = info.w;
        if (!d) d = info.d;
        if (!h && info.h) h = info.h;
        if (w && d) break;
      }
      if (mm.index === rx.lastIndex) rx.lastIndex++;
    }
  }
  if (w) out.w = String(w);
  if (d) out.d = String(d);
  if (h) out.h = String(h);
  return out;
}

export function extractCondition(text: string): string {
  const t = String(text || "");
  const m = t.match(/[SABC]\s?급|상태\s*(?:최상|좋음|양호|보통)|사용감\s*(?:없음|적음|있음)|거의\s*새것|미개봉|새\s*제품/);
  return m ? m[0].replace(/\s+/g, " ").trim() : "";
}

export function extractModel(text: string): string {
  const t = String(text || "");
  const m = t.match(/(?:모델명|모델)\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9\-]{0,11})/);
  if (m) return m[1];
  const m2 = t.match(/\b(?:M|M3|B)[\-\s]?(?:free)?\s?\d(?:\.\d)?\b/i);
  return m2 ? m2[0].replace(/\s+/g, " ").trim() : "";
}

export function parseBooth(text: string, conditionHint = ""): ParsedBooth {
  const t = String(text || "").replace(/\r/g, "\n");
  const sp = pmExtractSpec(t);
  return {
    brand: sp.brand || "",
    width: sp.w ? Number(sp.w) : null,
    depth: sp.d ? Number(sp.d) : null,
    height: sp.h ? Number(sp.h) : null,
    grade: sp.type || "",
    options: sp.options || [],
    typeRaw: sp.typeRaw || "",
    condition: conditionHint || extractCondition(t),
    model: extractModel(t),
  };
}

/* =====================================================================
 * ① 당근마켓
 * ===================================================================== */
function cleanDaangnTitle(t: string): string {
  return String(t || "").replace(/\s*\|\s*[^|]*당근\s*중고거래\s*$/i, "").replace(/\s*\|\s*[\d,]+\s*원\s*\|.*$/i, "").trim();
}

export function parseDaangn(html: string, finalUrl: URL): Omit<ListingResult, "ok" | "kind" | "source" | "inputUrl" | "fetchedAt"> | null {
  const metas = getMetas(html);
  const ld = ldProducts(getJsonLd(html));
  const ctx = extractAssignedJson(html, "window.__remixContext");
  let p = ctx ? deepFindProduct((ctx as any).state?.loaderData ?? ctx) : null;

  if (p) {
    const regionObj = p.region || (Array.isArray(p.regions) ? p.regions[0] : null) || {};
    const region = [regionObj.name1, regionObj.name2, regionObj.name3].filter(Boolean).join(" ") || String(regionObj.name || "");
    const rawStatus = String(p.status || "");
    const sc: StatusCode = canonicalStatus("daangn", rawStatus);
    const title = String(p.title || cleanDaangnTitle(metas.byKey["og:title"] || metas.title));
    const description = String(p.content || "");
    const images: string[] = Array.isArray(p.images) ? p.images.filter((x: any) => typeof x === "string") : [];
    let url = finalUrl.href;
    if (typeof p.id === "string" && p.id.startsWith("/")) {
      try { url = new URL(p.id, "https://www.daangn.com").href; } catch { /* keep */ }
    }
    const text = [title, description].filter(Boolean).join("\n");
    return {
      url,
      title,
      price: parsePrice(p.price),
      region,
      description,
      status: sc,
      statusLabel: STATUS_LABEL[sc],
      images,
      seller: String(p.seller?.nickname || ""),
      parsed: parseBooth(text),
      text,
    };
  }

  /* 폴백: JSON-LD Product + OG/karrot 메타 */
  const product = ld[0];
  if (!product) return null;
  const ogTitle = cleanDaangnTitle(metas.byKey["og:title"] || metas.title || "");
  const title = String(product.name || ogTitle || "").trim();
  if (!title) return null;
  const description = String(product.description || metas.byKey["og:description"] || metas.byKey["description"] || "");
  const offer = Array.isArray(product.offers) ? product.offers[0] : (product.offers || {});
  let price = parsePrice(offer.price);
  if (price == null) price = parsePrice(metas.byKey["karrot:embed_view_type:title"] || "");
  const imageVal = product.image;
  const images: string[] = Array.isArray(imageVal) ? imageVal.filter((x: any) => typeof x === "string") : (typeof imageVal === "string" ? [imageVal] : []);
  if (!images.length && metas.byKey["og:image"]) images.push(metas.byKey["og:image"]);
  const sc = statusFromAvailability(offer.availability);
  const text = [title, description].filter(Boolean).join("\n");
  return {
    url: finalUrl.href,
    title,
    price,
    region: "",
    description,
    status: sc,
    statusLabel: STATUS_LABEL[sc],
    images,
    seller: String(offer.seller?.name || ""),
    parsed: parseBooth(text),
    text,
    partial: true,
  };
}

/* =====================================================================
 * ② 중고나라
 * ===================================================================== */
function joongnaLocationName(html: string): string {
  /* RSC 데이터 안에 \"locationName\":\"포천동\" 처럼 이스케이프된 형태로 들어 있다 */
  const out: string[] = [];
  const re = /\\{0,2}"?locationName\\{0,2}"?\s*:\s*\\{0,2}"([^"\\]{1,20})/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(html))) {
    const v = m[1].trim();
    if (v && out.indexOf(v) < 0) out.push(v);
  }
  return out.join(" / ");
}

export function parseJoongna(html: string, finalUrl: URL): Omit<ListingResult, "ok" | "kind" | "source" | "inputUrl" | "fetchedAt"> | null {
  const metas = getMetas(html);
  const products = ldProducts(getJsonLd(html));
  const pid = (finalUrl.pathname.match(/\/product\/(\d+)/) || [])[1] || "";
  const product = products.find((x) => pid && String(x.sku) === pid) || products[0];
  if (!product) return null;
  const ogTitle = String(metas.byKey["og:title"] || "").replace(/\s*\|\s*중고나라.*$/, "").trim();
  const title = String(product.name || ogTitle || metas.title.replace(/\s*\|\s*중고나라.*$/, "")).trim();
  if (!title) return null;
  const description = String(product.description || metas.byKey["og:description"] || metas.byKey["description"] || "");
  const offer = Array.isArray(product.offers) ? product.offers[0] : (product.offers || {});
  const price = parsePrice(offer.price);
  const imageVal = product.image;
  const images: string[] = Array.isArray(imageVal) ? imageVal.filter((x: any) => typeof x === "string") : (typeof imageVal === "string" ? [imageVal] : []);
  if (!images.length && metas.byKey["og:image"]) images.push(metas.byKey["og:image"]);

  /* 상태 — 이 표(status_rules.json)를 생존 점검 스크립트와 함께 쓴다.
     productStatus(0=판매중,1=예약중,2·9=완료,4=삭제) 를 먼저 보고, 없을 때만 배지 글자·availability. */
  let sc: StatusCode = "unknown";
  const psMatch = html.match(/productStatus\\{0,2}"?\s*:\s*(\d)/);
  const ps = psMatch ? Number(psMatch[1]) : -1;
  const psStatus = ps >= 0 ? canonicalStatus("joongna", ps) : "unknown";
  if (psStatus !== "unknown") sc = psStatus;
  else if (/예약\s?중/.test(html)) sc = "reserved";
  else if (/거래\s?완료|판매\s?완료/.test(html)) sc = "sold";
  if (sc === "unknown") sc = statusFromAvailability(offer.availability);

  const locName = joongnaLocationName(html);
  const region = addressFromText(title + "\n" + description) || locName;
  const text = [title, description].filter(Boolean).join("\n");
  return {
    url: finalUrl.href,
    title,
    price,
    region,
    description,
    status: sc,
    statusLabel: STATUS_LABEL[sc],
    images,
    seller: String(offer.seller?.name || ""),
    parsed: parseBooth(text),
    text,
  };
}

/* =====================================================================
 * ③ 번개장터
 * ===================================================================== */
function stripTagsToLines(html: string): string {
  return decodeEntities(
    String(html || "")
      .replace(/<!--[\s\S]*?-->/g, " ")
      .replace(/<(?:br|\/p|\/li|\/dt|\/dd|\/h\d|\/div|\/section)\b[^>]*>/gi, "\n")
      .replace(/<[^>]+>/g, " ")
  ).split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n");
}

export function parseBunjang(html: string, finalUrl: URL): Omit<ListingResult, "ok" | "kind" | "source" | "inputUrl" | "fetchedAt"> | null {
  const metas = getMetas(html);
  const products = ldProducts(getJsonLd(html));
  const pid = (finalUrl.pathname.match(/\/products\/(\d+)/) || [])[1] || "";
  const product = products.find((x) => pid && String(x.sku) === pid) || products.find((x) => x.offers) || products[0];
  if (!product) return null;
  const titleRaw = String(product.name || metas.byKey["og:title"] || metas.title || "");
  const title = titleRaw.replace(/\s*\|\s*[^|]*번개장터.*$/, "").trim();
  if (!title) return null;

  const sectionMatch = html.match(/<section\b[^>]*>([\s\S]*?)<\/section>/i);
  const sectionText = sectionMatch ? stripTagsToLines(sectionMatch[1]) : "";
  let description = String(product.description || "").trim();
  if (!description) description = String(metas.byKey["og:description"] || "").replace(/^.*?가격:\s*[\d,]+원\s*/, "").trim();
  if (!description) {
    /* 본문 <p> 폴백 */
    const pm = sectionMatch ? sectionMatch[1].match(/<hr\s*\/?>\s*<p[^>]*>([\s\S]*?)<\/p>/i) : null;
    if (pm) description = stripTagsToLines(pm[1]).replace(/\n/g, "\n");
  }
  const offer = Array.isArray(product.offers) ? product.offers[0] : (product.offers || {});
  const price = parsePrice(offer.price);
  const imageVal = product.image;
  const images: string[] = Array.isArray(imageVal) ? imageVal.filter((x: any) => typeof x === "string") : (typeof imageVal === "string" ? [imageVal] : []);
  if (!images.length && metas.byKey["og:image"]) images.push(metas.byKey["og:image"]);

  let sc = statusFromAvailability(offer.availability);
  if (sc === "unknown") {
    if (/예약\s?중/.test(sectionText)) sc = "reserved";
    else if (/판매\s?완료|거래\s?완료/.test(sectionText)) sc = "sold";
    else if (title) sc = "active";
  }
  const condMatch = sectionText.match(/상품상태\s*\n?\s*([^\n]{1,20})/);
  const conditionHint = condMatch ? condMatch[1].trim() : "";
  const tradeMatch = sectionText.match(/거래\s*지역\s*:?\s*([^\n]{1,30})/);
  const tradeRegion = tradeMatch ? tradeMatch[1].trim() : "";
  let region = tradeRegion && tradeRegion !== "전국" ? tradeRegion : "";
  if (!region) region = addressFromText(description) || tradeRegion;

  const text = [title, description].filter(Boolean).join("\n");
  return {
    url: finalUrl.href,
    title,
    price,
    region,
    description,
    status: sc,
    statusLabel: STATUS_LABEL[sc],
    images,
    seller: String(offer.seller?.name || ""),
    parsed: parseBooth(text, conditionHint),
    text,
  };
}

/* =====================================================================
 * ④ 단축 지도 링크 풀기 (네이버지도 · 카카오맵)
 * ===================================================================== */
interface PlaceHint {
  source: PlaceSource;
  placeId: string;
  name: string;
  address: string;
  jibunAddress: string;
  lat: number | null;
  lng: number | null;
  finalUrl: string;
}

function numOrNull(v: any): number | null {
  const n = Number(v);
  return Number.isFinite(n) && n !== 0 ? n : null;
}

/* 리다이렉트된 URL에서 상호/주소/장소ID를 바로 알 수 있으면 뽑는다 */
export function extractPlaceHint(u: URL): PlaceHint | null {
  const host = normHost(u);
  const q = u.searchParams;

  if (host === "kko.to" || host === "naver.me") return null;

  /* 카카오맵: map.kakao.com/?itemId=1604049000 */
  if (host === "map.kakao.com") {
    const itemId = q.get("itemId") || q.get("id") || "";
    if (itemId) return { source: "kakao", placeId: itemId, name: "", address: "", jibunAddress: "", lat: numOrNull(q.get("y") || q.get("lat")), lng: numOrNull(q.get("x") || q.get("lng")), finalUrl: u.href };
    return null;
  }
  /* 카카오맵 앱링크: applink.map.kakao.com/place?id=10118504 */
  if (host === "applink.map.kakao.com") {
    const id = q.get("id") || "";
    if (id) return { source: "kakao", placeId: id, name: "", address: "", jibunAddress: "", lat: null, lng: null, finalUrl: u.href };
    return null;
  }
  /* 카카오맵 장소: place.map.kakao.com/1604049000 */
  if (host === "place.map.kakao.com") {
    const id = (u.pathname.match(/\/(\d+)/) || [])[1] || "";
    if (id) return { source: "kakao", placeId: id, name: "", address: "", jibunAddress: "", lat: null, lng: null, finalUrl: u.href };
    return null;
  }

  /* 네이버 장소: m.place.naver.com/place/13161322/home, pcmap.place.naver.com/place/..., map.naver.com/p/entry/place/13161322 */
  if (host === "m.place.naver.com" || host === "pcmap.place.naver.com" || host === "place.naver.com" || host === "map.naver.com" || host === "m.map.naver.com") {
    const path = decodeURIComponent(u.pathname);
    const placePath = path.match(/\/(?:place|restaurant|hairshop|hospital|beauty|attraction|accommodation|cafe)\/(\d+)/) || path.match(/\/entry\/place\/(\d+)/);
    const pinId = q.get("pinId") || q.get("id") || "";
    const placeId = (placePath && placePath[1]) || pinId;
    /* map.naver.com/v5/search/{검색어}/address/{x},{y},{주소},new?... */
    const addrSeg = path.split("/address/")[1]?.split("/")[0] || "";
    const addrParts = addrSeg.split(",").map((x) => x.trim()).filter(Boolean);
    const addrFromPath = addrParts.find((p, i) => i >= 2 && p !== "new" && /[가-힣]/.test(p)) || "";
    const queryFromPath = path.split("/search/")[1]?.split("/")[0] || "";
    const lat = numOrNull(q.get("lat") || q.get("y"));
    const lng = numOrNull(q.get("lng") || q.get("x"));
    const title = q.get("title") || q.get("query") || "";
    if (addrFromPath) {
      const query = queryFromPath.trim();
      return {
        source: "naver",
        placeId,
        name: title || query,
        address: addrFromPath,
        jibunAddress: "",
        lat, lng,
        finalUrl: u.href,
      };
    }
    if (placeId) {
      return {
        source: "naver",
        placeId,
        name: title,
        address: "",
        jibunAddress: "",
        lat, lng,
        finalUrl: u.href,
      };
    }
  }
  return null;
}

/* 네이버 플레이스 페이지에서 상호·도로명·지번 주소 추출 */
export function parseNaverPlaceHtml(html: string, hint: PlaceHint): PlaceHint {
  const metas = getMetas(html);
  const ogTitle = (metas.byKey["og:title"] || metas.title || "").replace(/[\u0000-\u001f]/g, "").replace(/\s*:\s*네이버\s*$/, "").trim();
  const mRoad = html.match(/\\?"roadAddress\\?"\s*:\s*"((?:[^"\\]|\\.)*)"/);
  const mJibun = html.match(/\\?"address\\?"\s*:\s*"((?:[^"\\]|\\.)*)"/);
  const decodeJsonStr = (s: string): string => {
    try { return JSON.parse('"' + s + '"'); } catch { return s; }
  };
  const road = mRoad ? decodeJsonStr(mRoad[1]) : "";
  const jibun = mJibun ? decodeJsonStr(mJibun[1]) : "";
  /* 주소가 아닌 값(쿠키/스크립트)이 잡히지 않게 한글 주소 형태만 채택 */
  const plausible = (s: string) => /[가-힣]/.test(s) && /(?:로|길|동|읍|면|가)/.test(s) && s.length <= 120;
  const roadAddr = plausible(road) ? road : "";
  const jibunAddr = plausible(jibun) ? jibun : "";
  return {
    ...hint,
    name: hint.name || ogTitle,
    address: hint.address || roadAddr,
    jibunAddress: jibunAddr,
    lat: hint.lat ?? numOrNull((html.match(/"lat"\s*:\s*"?(\d{2}\.\d+)/) || [])[1]),
    lng: hint.lng ?? numOrNull((html.match(/"lng"\s*:\s*"?(\d{2,3}\.\d+)/) || [])[1]),
  };
}

export function parseKakaoPlaceHtml(html: string, hint: PlaceHint): PlaceHint {
  const metas = getMetas(html);
  const name = decodeEntities(metas.byKey["og:title"] || metas.title.replace(/\s*\|\s*카카오맵\s*$/, "") || "").trim();
  const desc = decodeEntities(metas.byKey["og:description"] || "").trim();
  return {
    ...hint,
    name: hint.name || name,
    address: hint.address || desc,
    jibunAddress: hint.jibunAddress || "",
  };
}

/* 지도 링크: 리다이렉트를 따라가며 힌트가 나오면 멈추고, 없으면 최종 HTML OG를 읽는다 */
async function resolvePlace(inputUrl: URL): Promise<PlaceResult> {
  const source = detectSource(normHost(inputUrl)) as PlaceSource;
  const startedAt = Date.now();
  let hint = extractPlaceHint(inputUrl);
  let finalUrl = inputUrl;
  let html = "";

  if (!hint) {
    /* 1단계: 리다이렉트만 따라가기 (HTML은 힌트가 없을 때만 읽는다) */
    const deadline = Date.now() + FETCH_TIMEOUT_MS;
    let cur = inputUrl;
    const chain: string[] = [cur.href];
    let done = false;
    for (let hop = 0; hop <= MAX_REDIRECTS && !done; hop++) {
      if (isIpLiteral(normHost(cur)) || !ALLOWED_HOSTS.has(normHost(cur))) throw new FetchFail("blocked_redirect");
      await checkPublicDns(normHost(cur));
      const remain = deadline - Date.now();
      if (remain <= 0) throw new FetchFail("timeout");
      const ctrl = new AbortController();
      const timer = setTimeout(() => { try { ctrl.abort(); } catch { /* ignore */ } }, remain);
      let res: Response;
      try {
        res = await fetch(cur.href, {
          method: "GET",
          redirect: "manual",
          signal: ctrl.signal,
          headers: { "User-Agent": FETCH_UA, "Accept": ACCEPT, "Accept-Language": ACCEPT_LANGUAGE },
        });
      } catch {
        clearTimeout(timer);
        throw new FetchFail(ctrl.signal.aborted ? "timeout" : "network_error");
      }
      try {
        if (isRedirectStatus(res.status)) {
          const loc = res.headers.get("location") || "";
          try { await res.body?.cancel(); } catch { /* ignore */ }
          if (!loc) throw new FetchFail("bad_redirect");
          if (hop === MAX_REDIRECTS) throw new FetchFail("too_many_redirects");
          cur = nextHop(cur, loc);
          chain.push(cur.href);
          const h = extractPlaceHint(cur);
          if (h) { hint = h; finalUrl = cur; done = true; }
          continue;
        }
        if (res.status === 403) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("blocked"); }
        if (res.status === 429) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("rate_limited"); }
        if (res.status === 404 || res.status === 410) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("not_found"); }
        if (!res.ok) { try { await res.body?.cancel(); } catch { /* ignore */ } throw new FetchFail("http_" + res.status); }
        const ct = (res.headers.get("content-type") || "").toLowerCase();
        if (ct && !ct.includes("text/html") && !ct.includes("application/xhtml")) {
          try { await res.body?.cancel(); } catch { /* ignore */ }
          throw new FetchFail("not_html");
        }
        html = await readBodyLimited(res, MAX_BYTES);
        finalUrl = cur;
        hint = extractPlaceHint(cur);
        done = true;
      } finally {
        clearTimeout(timer);
      }
    }
    if (!done) throw new FetchFail("too_many_redirects");
    if (!hint) {
      /* 최종 URL에서 ID조차 못 찾으면 OG 메타만으로 상호·주소를 시도 */
      const metas = getMetas(html);
      const name = decodeEntities(metas.byKey["og:title"] || "").trim();
      const desc = decodeEntities(metas.byKey["og:description"] || "").trim();
      if (!name && !desc) throw new FetchFail("parse_failed");
      return {
        ok: true, kind: "place", source, inputUrl: inputUrl.href, finalUrl: finalUrl.href,
        name, address: desc, jibunAddress: "", placeId: "", lat: null, lng: null,
        fetchedAt: new Date().toISOString(),
      };
    }
  }

  /* 2단계: 장소 상세 페이지에서 도로명 주소 보강 (남은 5초 예산 안에서) */
  const baseHint: PlaceHint = hint as PlaceHint;
  const elapsed = Date.now() - startedAt;
  const remainMs = Math.max(1500, FETCH_TIMEOUT_MS - elapsed);
  let enriched: PlaceHint = baseHint;
  if (baseHint.source === "naver" && baseHint.placeId) {
    const placeUrl = new URL("https://m.place.naver.com/place/" + encodeURIComponent(baseHint.placeId) + "/home");
    try {
      const page = await fetchPage(placeUrl, remainMs, ["text/html", "application/xhtml"]);
      enriched = parseNaverPlaceHtml(page.html, { ...baseHint, finalUrl: page.url.href });
    } catch (e) {
      if (!baseHint.address && !baseHint.name) throw e; /* 주소도 이름도 없으면 실패로 */
    }
  } else if (baseHint.source === "kakao" && baseHint.placeId) {
    const placeUrl = new URL("https://place.map.kakao.com/" + encodeURIComponent(baseHint.placeId));
    try {
      const page = await fetchPage(placeUrl, remainMs, ["text/html", "application/xhtml"]);
      enriched = parseKakaoPlaceHtml(page.html, { ...baseHint, finalUrl: page.url.href });
    } catch (e) {
      if (!baseHint.address && !baseHint.name) throw e;
    }
  } else if (baseHint.source === "kakao" && !baseHint.address && finalUrl && html) {
    enriched = parseKakaoPlaceHtml(html, baseHint);
  } else if (baseHint.source === "naver" && !baseHint.address && html) {
    enriched = parseNaverPlaceHtml(html, baseHint);
  }

  if (!enriched.name && !enriched.address) throw new FetchFail("parse_failed");

  return {
    ok: true,
    kind: "place",
    source: enriched.source,
    inputUrl: inputUrl.href,
    finalUrl: enriched.finalUrl,
    name: enriched.name,
    address: enriched.address,
    jibunAddress: enriched.jibunAddress,
    placeId: enriched.placeId,
    lat: enriched.lat,
    lng: enriched.lng,
    fetchedAt: new Date().toISOString(),
  };
}

/* =====================================================================
 * ④-2 번개장터 공유 단축링크 (go.bgzt.link/{short}) → 상품 ID
 * ---------------------------------------------------------------------
 * 랜딩 HTML(200 · 앱 유도 페이지)의 meta al:ios:url content … val={상품ID} 또는
 * og:image … /product/{상품ID}_1_… 에서 숫자 ID만 뽑는다. 고객이 채팅으로 받은
 * 공유 링크가 대부분 이 모양이라 이걸 풀어야 매물을 읽을 수 있다 (2027-01-01 실측).
 * 숫자 ID만 인정하고 다시 m.bunjang.co.kr 화이트리스트 주소로만 요청한다(SSRF 불변).
 * ===================================================================== */
export function bunjangIdFromShareHtml(html: string): string {
  const s = String(html || "");
  const meta = s.match(/<meta[^>]+(?:property|name)\s*=\s*["']al:(?:ios|android):url["'][^>]*content\s*=\s*["'][^"']*?[?&](?:amp;)?val=(\d{4,12})/i);
  if (meta) return meta[1];
  const og = s.match(/\/product\/(\d{4,12})_\d+/);
  if (og) return og[1];
  const any = s.match(/[?&](?:amp;)?val=(\d{4,12})(?:&|"|')/);
  return any ? any[1] : "";
}

/* =====================================================================
 * 목록 링크 처리
 * ===================================================================== */
async function resolveListing(inputUrl: URL): Promise<ListingResult> {
  const host = normHost(inputUrl);
  const source = detectSource(host) as ListingSource;
  /* 번개장터 공유 단축링크 — 랜딩에서 상품 ID를 찾아 상품 주소로 다시 읽는다 */
  let target = inputUrl;
  if (host === "go.bgzt.link" || host.endsWith(".bgzt.link")) {
    const land = await fetchPage(inputUrl, FETCH_TIMEOUT_MS, ["text/html", "application/xhtml"]);
    const pid = bunjangIdFromShareHtml(land.html);
    if (!/^\d{4,12}$/.test(pid)) throw new FetchFail("parse_failed");
    target = new URL("https://m.bunjang.co.kr/products/" + pid);
  }
  const page = await fetchPage(target, FETCH_TIMEOUT_MS, ["text/html", "application/xhtml"]);
  let r: ReturnType<typeof parseDaangn> = null;
  if (source === "daangn") r = parseDaangn(page.html, page.url);
  else if (source === "joongna") {
    r = parseJoongna(page.html, page.url);
    /* 지워진 글 — HTTP 200이라도 본문이 삭제를 명시하거나 productStatus=4 면 not_found 로 */
    if (!r && (/삭제된\s*상품입니다/.test(page.html) || /productStatus\\{0,2}"?\s*:\s*4(?!\d)/.test(page.html))) throw new FetchFail("not_found");
  } else if (source === "bunjang") {
    r = parseBunjang(page.html, page.url);
    if (!r && /삭제된\s*상품|삭제되었거나|존재하지 않는 상품/.test(page.html)) throw new FetchFail("not_found");
  }
  if (r && r.status === "deleted") throw new FetchFail("not_found");
  if (!r || (!r.title && !r.description)) throw new FetchFail("parse_failed");
  return {
    ok: true,
    kind: "listing",
    source,
    inputUrl: inputUrl.href,
    ...r,
    fetchedAt: new Date().toISOString(),
  };
}

/* =====================================================================
 * 실패 응답 · 요청 처리 · CORS
 * ===================================================================== */
const FAIL_MESSAGES: Record<string, string> = {
  empty_url: "링크를 입력해 주세요.",
  bad_url: "링크 주소 형식이 올바르지 않아요.",
  host_not_allowed: "지원하지 않는 링크예요. 당근·중고나라·번개장터 매물 링크나 네이버·카카오 지도 링크만 열 수 있어요.",
  blocked: "사이트에서 자동 읽기를 막고 있어요. 본문을 복사해 붙여넣어 주세요.",
  blocked_redirect: "허용되지 않은 주소로 이동하는 링크예요.",
  blocked_private_ip: "허용되지 않은 주소예요.",
  rate_limited: "사이트 요청이 잠시 제한됐어요. 잠시 후 다시 시도하거나 본문을 복사해 붙여넣어 주세요.",
  timeout: "사이트 응답이 5초 안에 오지 않았어요. 잠시 후 다시 시도하거나 본문을 복사해 붙여넣어 주세요.",
  too_large: "페이지가 너무 커서 읽지 못했어요. 본문을 복사해 붙여넣어 주세요.",
  not_found: "매물을 찾을 수 없어요. 삭제됐거나 주소가 바뀌었을 수 있어요.",
  parse_failed: "페이지에서 정보를 찾지 못했어요. 본문을 복사해 붙여넣어 주세요.",
  network_error: "사이트에 연결하지 못했어요. 잠시 후 다시 시도하거나 본문을 복사해 붙여넣어 주세요.",
  not_html: "페이지가 아닌 응답이 왔어요. 본문을 복사해 붙여넣어 주세요.",
  bad_redirect: "링크 이동 주소가 올바르지 않아요.",
  too_many_redirects: "링크 이동이 너무 많아 읽지 못했어요.",
  origin_not_allowed: "허용되지 않은 페이지에서 호출했어요.",
  method_not_allowed: "POST 또는 GET으로 호출해 주세요.",
  invalid_body: "요청 본문에 url을 넣어 주세요.",
  rate_limited_client: "요청이 너무 잦아요. 1분 뒤 다시 시도해 주세요.",
  internal_error: "일시적인 오류가 났어요. 잠시 후 다시 시도해 주세요.",
};

export function failPayload(kind: string, reason: string, inputUrl: string, source = "") {
  const base: any = {
    ok: false,
    kind,
    reason,
    message: FAIL_MESSAGES[reason] || FAIL_MESSAGES.internal_error,
    inputUrl: inputUrl || "",
    fetchedAt: new Date().toISOString(),
  };
  if (source) base.source = source;
  if (kind === "listing" && !["host_not_allowed", "empty_url", "bad_url", "origin_not_allowed", "method_not_allowed", "invalid_body", "rate_limited_client"].includes(reason)) {
    base.fallback = "paste_text"; /* 일부 차단·SPA 글은 본문 복붙 폴백 */
  }
  return base;
}

function originAllowed(o: string): boolean {
  if (!o) return true; /* 브라우저 밖(curl·테스트)은 Origin 헤더 없음 */
  return ALLOWED_ORIGINS.has(o) || LOCAL_ORIGIN_RE.test(o);
}

export function corsHeaders(origin: string): Record<string, string> {
  const h: Record<string, string> = {
    "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
    "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
  if (origin && originAllowed(origin)) h["Access-Control-Allow-Origin"] = origin;
  return h;
}

function jsonResponse(data: unknown, status: number, origin: string): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...corsHeaders(origin) },
  });
}

/* 인스턴스 로컬 rate limit (IP당 분당 RATE_MAX) */
const rateHits = new Map<string, number[]>();
function clientIp(req: Request): string {
  const xff = req.headers.get("x-forwarded-for") || "";
  const first = xff.split(",")[0].trim();
  return first || req.headers.get("cf-connecting-ip") || req.headers.get("x-real-ip") || "";
}
function rateLimited(ip: string): boolean {
  if (!ip || ip === "unknown") return false;
  const now = Date.now();
  const arr = (rateHits.get(ip) || []).filter((t) => now - t < RATE_WINDOW_MS);
  arr.push(now);
  rateHits.set(ip, arr);
  if (rateHits.size > 5000) { /* 메모리 정리 */
    for (const [k, v] of rateHits) { if (!v.length || now - v[v.length - 1] > RATE_WINDOW_MS) rateHits.delete(k); }
  }
  return arr.length > RATE_MAX;
}

export async function handle(req: Request): Promise<Response> {
  const origin = req.headers.get("origin") || "";
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(origin) });
  }
  if (req.method !== "POST" && req.method !== "GET") {
    return jsonResponse(failPayload("unknown", "method_not_allowed", ""), 405, origin);
  }
  if (origin && !originAllowed(origin)) {
    return jsonResponse(failPayload("unknown", "origin_not_allowed", ""), 403, origin);
  }
  const ip = clientIp(req);
  if (rateLimited(ip)) {
    return jsonResponse(failPayload("unknown", "rate_limited_client", ""), 429, origin);
  }

  let rawUrl = "";
  if (req.method === "GET") {
    try { rawUrl = new URL(req.url).searchParams.get("url") || ""; } catch { rawUrl = ""; }
  } else {
    const ct = (req.headers.get("content-type") || "").toLowerCase();
    try {
      const text = await req.text();
      if (ct.includes("application/json") || /^\s*[\{"']/.test(text)) {
        const body = JSON.parse(text);
        rawUrl = typeof body === "string" ? body : String(body?.url ?? body?.link ?? "");
      } else {
        rawUrl = text.trim();
      }
    } catch {
      return jsonResponse(failPayload("unknown", "invalid_body", ""), 200, origin);
    }
  }

  const validated = validateInput(rawUrl);
  if (!validated.ok) {
    const host = (() => { try { return normHost(new URL(rawUrl)); } catch { return ""; } })();
    const src = host ? detectSource(host) : "unknown";
    const kind = LISTING_HOSTS.has(host) ? "listing" : (MAP_HOSTS.has(host) ? "place" : "unknown");
    return jsonResponse(failPayload(kind, validated.reason, rawUrl, src !== "unknown" ? src : ""), 200, origin);
  }

  const u = validated.url;
  const host = normHost(u);
  const source = detectSource(host);
  const kind = LISTING_HOSTS.has(host) ? "listing" : "place";

  try {
    if (kind === "listing") {
      const result = await resolveListing(u);
      return jsonResponse(result, 200, origin);
    }
    const result = await resolvePlace(u);
    return jsonResponse(result, 200, origin);
  } catch (e) {
    const reason = e instanceof FetchFail ? e.reason : "internal_error";
    const out = failPayload(kind, reason, u.href, source !== "unknown" ? source : "");
    if (kind === "listing") out.fallback = "paste_text";
    return jsonResponse(out, 200, origin);
  }
}

/* ---------- Deno Edge Runtime 진입점 ---------- */
const _deno = (globalThis as any).Deno;
if (_deno && typeof _deno.serve === "function") {
  _deno.serve(handle);
}
