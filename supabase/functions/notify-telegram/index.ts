/* =====================================================================
 * 베오방음 · notify-telegram (Supabase Edge Function)
 * ---------------------------------------------------------------------
 * 실시간 접수 알림 A안 — Supabase Database Webhook(INSERT)을 받아
 * 텔레그램 봇(Telegram Bot API sendMessage)으로 대표님 비공개 채팅에 푸시한다.
 *
 * 지원 이벤트 5종 (실제 스키마 기준 · 2026-12-27 main 확인)
 *   ① 이전설치 접수        relocation_quotes · brand 가 '[신규부스]' 로 시작하지 않음
 *                          (memo 첫 줄 [구분] 값 — 내 부스 이사 / 중고 구매 후 설치 / 판매 · 철거)
 *   ② 신규 제작 견적 문의   relocation_quotes · brand 가 '[신규부스]' 로 시작 (from_region='신규설치')
 *                          — quote.html·configurator.js·admin 신규부스 접수폼·psSentCreateQuote 가 모두 이 규약
 *   ③ 중고 매물 신규 등록   listings
 *   ④ 중고 채팅 새 문의 방  market_chat_rooms (09-market-chat.sql 적용 후 자동 동작 — 컬럼 이름이 달라도 읽도록 보조 별칭 지원)
 *   ⑤ 고객케어 문의         care_inquiries (quote_id 로 고객 이름·전화를 보강해 표시)
 *
 * 보안
 *   · x-webhook-secret 헤더 == TELEGRAM_WEBHOOK_SECRET (불일치 401 · 상수 시간 비교)
 *   · TELEGRAM_BOT_TOKEN · TELEGRAM_WEBHOOK_SECRET 은 Supabase Secrets 에만 둔다(코드 하드코딩 0)
 *   · 전화번호는 대표님 본인 비공개 채팅에만 표시하고, 로그(console.log)에는 마스킹해서만 남긴다
 *   · 텔레그램 발송 실패 시 502 + retry_after(가능하면) 반환
 *
 * 2026-12-27 · 다닐 (베오방음 관리자 시스템)
 * ===================================================================== */

export const VERSION = "2026-12-27.1";

const TELEGRAM_API = "https://api.telegram.org";
export const DEFAULT_APP_URL = "https://beosoundproof.com";
export const MAX_MESSAGE = 4096;          /* 텔레그램 sendMessage text 최대 문자 수 */
const TG_TIMEOUT_MS = 8_000;
const ENRICH_TIMEOUT_MS = 4_000;

/* 메시지 안 필드 길이 상한 (4096 가드와 별개로 필드 단위로 먼저 자른다) */
const CLIP = {
  name: 40,
  region: 80,
  memo: 400,
  message: 500,
  title: 120,
  description: 240,
};

export type NotifyEvent = "relocation" | "new_quote" | "listing" | "chat_room" | "care_inquiry";

export interface WebhookPayload {
  type?: string;
  table?: string;
  schema?: string;
  record?: Record<string, any> | null;
  old_record?: Record<string, any> | null;
}

export interface HandlerDeps {
  /** Deno.env.get 대체(테스트용 주입) */
  env?: (key: string) => string;
  /** fetch 대체(테스트용 주입) */
  fetchImpl?: typeof fetch;
  /** 현재 시각(테스트용 주입) */
  now?: () => Date;
  appUrl?: string;
}

/* =====================================================================
 * 1) 문자열·표시 유틸
 * ===================================================================== */

/** HTML parse_mode 안전 이스케이프 */
export function escapeHtml(v: unknown): string {
  return cleanText(v)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

/** 제어문자·앞뒤 공백 정리 (원문 값 → 평문) */
export function cleanText(v: unknown): string {
  if (v === null || v === undefined) return "";
  return String(v)
    .replace(/\u0000/g, "")
    .replace(/\r\n?/g, "\n")
    .trim();
}

/** 평문을 길이 기준으로 안전하게 자른다(자르면 … 붙임) */
export function clipText(v: unknown, max: number): string {
  const s = cleanText(v);
  if (s.length <= max) return s;
  return s.slice(0, Math.max(0, max - 1)).replace(/\s+$/, "") + "…";
}

export function digitsOnly(v: unknown): string {
  return cleanText(v).replace(/\D/g, "");
}

/** 전화번호 표시용 — 010-1234-5678 형태로 정리(알 수 없으면 원문 그대로) */
export function formatPhone(v: unknown): string {
  const raw = cleanText(v);
  const d = digitsOnly(raw);
  if (!d) return "";
  if (d.length === 11) return `${d.slice(0, 3)}-${d.slice(3, 7)}-${d.slice(7)}`;
  if (d.length === 10) {
    if (d.startsWith("02")) return `${d.slice(0, 2)}-${d.slice(2, 6)}-${d.slice(6)}`;
    return `${d.slice(0, 3)}-${d.slice(3, 6)}-${d.slice(6)}`;
  }
  return raw.length <= 24 ? raw : raw.slice(0, 23) + "…";
}

/** 로그용 마스킹 — 끝 4자리만 남긴다 ('***-****-5678') */
export function maskPhone(v: unknown): string {
  const p = formatPhone(v);
  const total = digitsOnly(p).length;
  if (!total) return "(없음)";
  let seen = 0;
  return p.replace(/\d/g, (ch) => (++seen > total - 4 ? ch : "*"));
}

/** 쉼표 구분 다중 chat_id → 정리된 배열 */
export function parseChatIds(raw: unknown): string[] {
  const out: string[] = [];
  for (const part of cleanText(raw).split(/[,;\s]+/)) {
    const id = part.trim().replace(/^["']|["']$/g, "");
    if (!id) continue;
    if (!/^-?\d+$/.test(id) && !/^@[A-Za-z0-9_]{3,}$/.test(id)) continue; /* 숫자 chat_id 또는 @channel */
    if (!out.includes(id)) out.push(id);
  }
  return out;
}

function formatWon(v: unknown): string {
  const n = Number(String(v ?? "").replace(/[^0-9.-]/g, ""));
  if (!isFinite(n) || n <= 0) return "";
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "원";
}

function formatNumber(v: unknown): string {
  const n = Number(v);
  if (!isFinite(n) || n <= 0) return "";
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/** mm 규격 — 있는 값만 '1,500 × 1,800 × 2,400 mm' */
function formatSize(rec: Record<string, any>): string {
  const parts = [rec.width_mm, rec.depth_mm, rec.height_mm].map((x) => formatNumber(x)).filter(Boolean);
  if (!parts.length) return "";
  return parts.join(" × ") + " mm";
}

/** ISO 시각 → KST 'MM.DD HH:mm' (UTC 시프트 계산이라 실행 환경 TZ 영향 없음) */
export function formatKst(iso: unknown): string {
  const s = cleanText(iso);
  if (!s) return "";
  const t = Date.parse(s);
  if (!isFinite(t)) return "";
  const k = new Date(t + 9 * 3600 * 1000);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(k.getUTCMonth() + 1)}.${p(k.getUTCDate())} ${p(k.getUTCHours())}:${p(k.getUTCMinutes())}`;
}

/** 'KST 기준 YYYY.MM.DD' (케어 주문 번호 표기와 같은 형식) */
function formatKstDate(iso: unknown): string {
  const s = cleanText(iso);
  if (!s) return "";
  const t = Date.parse(s);
  if (!isFinite(t)) return "";
  const k = new Date(t + 9 * 3600 * 1000);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${k.getUTCFullYear()}.${p(k.getUTCMonth() + 1)}.${p(k.getUTCDate())}`;
}

/** booth_type 저장값 → 표시명 (admin.html boothLabel 과 같은 규칙) */
function boothLabel(v: unknown): string {
  const s = cleanText(v);
  if (s === "싱글") return "슈퍼싱글";
  if (s === "기타") return "";
  return s;
}

/** memo 안 '[구분] …' 첫 줄 값 */
export function scopeFromMemo(memo: unknown): string {
  const m = cleanText(memo).match(/^\s*\[구분\]\s*(.+)$/m);
  return m ? m[1].trim() : "";
}

/** 화면에 보여줄 memo — [구분]·[동의] 줄은 뺀다 (구분은 따로 표시) */
function memoForDisplay(memo: unknown): string {
  return cleanText(memo)
    .split(/\r?\n/)
    .filter((l) => l.trim() !== "" && !/^\s*\[(구분|동의)\]/.test(l))
    .join("\n")
    .trim();
}

/** 텔레그램 HTML 본문이 4096자를 넘으면 태그·엔티티 중간을 피해 자른다 */
export function clampHtml(html: string, max = MAX_MESSAGE): string {
  if (html.length <= max) return html;
  const ell = "…";
  let cut = html.slice(0, max - ell.length);
  const lt = cut.lastIndexOf("<");
  const gt = cut.lastIndexOf(">");
  if (lt > gt) cut = cut.slice(0, lt);              /* '<tag' 중간에서 잘린 경우 */
  const amp = cut.lastIndexOf("&");
  const semi = cut.lastIndexOf(";");
  if (amp > semi && cut.length - amp <= 10) cut = cut.slice(0, amp); /* '&amp' 중간 */
  cut = cut.replace(/[\s\n]+$/, "");
  return cut + ell;
}

/* =====================================================================
 * 2) 이벤트 분류 — 실제 저장 규약 확인(2026-12-27 main)
 *    · 신규 제작 = brand 가 '[신규부스]' 로 시작 (from_region='신규설치')
 *      quote.html · configurator.js/beta · admin 신규부스 접수(psSentCreateQuote)
 *    · 그 외 relocation_quotes = 이전설치(내 부스 이사 / 중고 구매 후 설치 / 판매·철거)
 * ===================================================================== */
export function isNewBoothQuote(rec: Record<string, any>): boolean {
  const brand = cleanText(rec?.brand);
  const from = cleanText(rec?.from_region);
  return brand.startsWith("[신규부스]") || from === "신규설치";
}

export function classifyEvent(payload: WebhookPayload): NotifyEvent | null {
  const table = cleanText(payload?.table).toLowerCase();
  const rec = (payload?.record || {}) as Record<string, any>;
  if (table === "relocation_quotes") return isNewBoothQuote(rec) ? "new_quote" : "relocation";
  if (table === "listings") return "listing";
  if (table === "market_chat_rooms") return "chat_room";
  if (table === "care_inquiries") return "care_inquiry";
  return null;
}

/* =====================================================================
 * 3) 보강 조회 (선택) — care_inquiries → 주문(고객 이름·전화), chat_rooms → 매물 제목
 *    SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY 가 있으면 PostgREST 로 1건 읽는다.
 *    없거나 실패해도 알림 자체는 그대로 간다.
 * ===================================================================== */
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

async function sbSelectOne(
  env: (k: string) => string,
  fetchImpl: typeof fetch,
  path: string,
): Promise<Record<string, any> | null> {
  const base = cleanText(env("SUPABASE_URL")).replace(/\/+$/, "");
  const key = cleanText(env("SUPABASE_SERVICE_ROLE_KEY"));
  if (!base || !key) return null;
  try {
    const res = await fetchImpl(`${base}/rest/v1/${path}`, {
      headers: { apikey: key, Authorization: `Bearer ${key}`, Accept: "application/json" },
      signal: AbortSignal.timeout(ENRICH_TIMEOUT_MS),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return Array.isArray(data) && data.length ? data[0] : null;
  } catch {
    return null;
  }
}

export async function enrichRecord(
  event: NotifyEvent,
  rec: Record<string, any>,
  env: (k: string) => string,
  fetchImpl: typeof fetch,
): Promise<Record<string, any> | null> {
  try {
    if (event === "care_inquiry") {
      const qid = cleanText(rec?.quote_id);
      if (!UUID_RE.test(qid)) return null;
      return await sbSelectOne(
        env, fetchImpl,
        `relocation_quotes?id=eq.${qid}&select=customer_name,customer_phone,booth_type,brand,to_region,created_at&limit=1`,
      );
    }
    if (event === "chat_room") {
      const lid = cleanText(rec?.listing_id ?? rec?.listing ?? rec?.post_id);
      if (!UUID_RE.test(lid)) return null;
      return await sbSelectOne(env, fetchImpl, `listings?id=eq.${lid}&select=title,price,status,region&limit=1`);
    }
  } catch { /* 보강 실패는 무시 */ }
  return null;
}

/* =====================================================================
 * 4) 메시지 포맷터 (HTML parse_mode) — 5종
 * ===================================================================== */
export interface BuildOptions {
  enriched?: Record<string, any> | null;
  now?: Date;
  appUrl?: string;
}

export interface BuiltMessage {
  event: NotifyEvent;
  text: string;
}

function linkLine(url: string, label: string): string {
  return `🔗 <a href="${escapeHtml(url)}">${escapeHtml(label)}</a>`;
}

function header(title: string): string {
  return `${title}\n━━━━━━━━━━━━━━`;
}

function joinLines(lines: Array<string | false | null | undefined>): string {
  return lines.filter((l): l is string => typeof l === "string" && l.length > 0).join("\n");
}

function createdLine(rec: Record<string, any>, now?: Date): string {
  const at = formatKst(rec?.created_at) || (now ? formatKst(now.toISOString()) : "");
  return at ? `🕒 ${at} KST` : "";
}

function buildRelocation(rec: Record<string, any>, o: BuildOptions): string {
  const app = o.appUrl || DEFAULT_APP_URL;
  const name = clipText(rec.customer_name, CLIP.name) || "이름 미기재";
  const phone = formatPhone(rec.customer_phone);
  const scope = clipText(scopeFromMemo(rec.memo), 30) || "이전설치";
  const booth = [boothLabel(rec.booth_type), clipText(rec.brand, 40)].filter(Boolean).join(" · ");
  const size = formatSize(rec);
  const from = [clipText(rec.from_region, CLIP.region), clipText(rec.from_floor, 20)].filter(Boolean).join(" ");
  const to = [clipText(rec.to_region, CLIP.region), clipText(rec.to_floor, 20)].filter(Boolean).join(" ");
  const date = cleanText(rec.desired_date);
  const desired = date ? `${date}${rec.date_flexible ? " (협의 가능)" : ""}` : "";
  const memo = clipText(memoForDisplay(rec.memo), CLIP.memo);
  return joinLines([
    header("🚚 <b>이전설치 접수</b>"),
    `👤 ${escapeHtml(name)}` + (phone ? ` · 📞 <code>${escapeHtml(phone)}</code>` : ""),
    `📦 구분: ${escapeHtml(scope)}`,
    booth ? `🪵 부스: ${escapeHtml(booth)}` : "",
    size ? `📐 규격: ${escapeHtml(size)}` : "",
    from ? `📍 출발: ${escapeHtml(from)}` : "",
    to ? `📍 도착: ${escapeHtml(to)}` : "",
    desired ? `📅 희망일: ${escapeHtml(desired)}` : "",
    memo ? `📝 메모: ${escapeHtml(memo)}` : "",
    createdLine(rec, o.now),
    linkLine(`${app}/admin.html`, "관리자에서 열기"),
  ]);
}

function buildNewQuote(rec: Record<string, any>, o: BuildOptions): string {
  const app = o.appUrl || DEFAULT_APP_URL;
  const name = clipText(rec.customer_name, CLIP.name) || "이름 미기재";
  const phone = formatPhone(rec.customer_phone);
  const gradeMemo = (cleanText(rec.memo).match(/^\s*\[등급\]\s*(.+)$/m) || [])[1] || "";
  const grade = clipText(cleanText(rec.brand).replace(/^\[신규부스\]\s*/, "") || gradeMemo, 40);
  const size = formatSize(rec);
  const to = [clipText(rec.to_region, CLIP.region), clipText(rec.to_floor, 30)].filter(Boolean).join(" ");
  const date = cleanText(rec.desired_date);
  const memo = clipText(memoForDisplay(rec.memo), CLIP.memo);
  return joinLines([
    header("🏗️ <b>신규 제작 견적 문의</b>"),
    `👤 ${escapeHtml(name)}` + (phone ? ` · 📞 <code>${escapeHtml(phone)}</code>` : ""),
    grade ? `🏷️ 등급: ${escapeHtml(grade)}` : "",
    size ? `📐 규격: ${escapeHtml(size)}` : "",
    to ? `📍 설치지: ${escapeHtml(to)}` : "",
    date ? `📅 희망일: ${escapeHtml(date)}` : "",
    memo ? `📝 메모: ${escapeHtml(memo)}` : "",
    createdLine(rec, o.now),
    linkLine(`${app}/admin.html`, "관리자에서 열기"),
  ]);
}

function buildListing(rec: Record<string, any>, o: BuildOptions): string {
  const app = o.appUrl || DEFAULT_APP_URL;
  const title = clipText(rec.title, CLIP.title) || "(제목 없음)";
  const price = formatWon(rec.price) || "가격 미정";
  const spec = [formatSize(rec), clipText(rec.brand, 40)].filter(Boolean).join(" · ");
  const region = [clipText(rec.region, 30), clipText(rec.region_detail, 40), clipText(rec.floor_info, 24)]
    .filter(Boolean).join(" ");
  const seller = clipText(rec.seller_name, CLIP.name) || "판매자 미기재";
  const phone = formatPhone(rec.seller_contact ?? rec.seller_phone ?? rec.phone);
  const desc = clipText(String(rec.description ?? "").replace(/\s+/g, " "), CLIP.description);
  return joinLines([
    header("🛒 <b>중고 매물 신규 등록</b>"),
    `📌 ${escapeHtml(title)}`,
    `💰 ${escapeHtml(price)}`,
    spec ? `📐 ${escapeHtml(spec)}` : "",
    region ? `📍 ${escapeHtml(region)}` : "",
    `👤 ${escapeHtml(seller)}` + (phone ? ` · 📞 <code>${escapeHtml(phone)}</code>` : ""),
    desc ? `📝 ${escapeHtml(desc)}` : "",
    createdLine(rec, o.now),
    linkLine(`${app}/admin.html`, "관리자에서 열기"),
  ]);
}

function buildChatRoom(rec: Record<string, any>, o: BuildOptions): string {
  const app = o.appUrl || DEFAULT_APP_URL;
  const enr = o.enriched || {};
  const listingTitle = clipText(enr.title, CLIP.title);
  const listingPrice = formatWon(enr.price);
  const listingRef = cleanText(rec.listing_id ?? rec.listing ?? rec.post_id);
  const listingLine = listingTitle
    ? `📌 매물: ${escapeHtml(listingTitle)}${listingPrice ? ` (${escapeHtml(listingPrice)})` : ""}`
    : (listingRef ? `📌 매물 ID: <code>${escapeHtml(listingRef.slice(0, 8))}</code>` : "");
  const name = clipText(
    rec.buyer_name ?? rec.customer_name ?? rec.guest_name ?? rec.visitor_name ?? rec.seller_name ?? rec.name,
    CLIP.name,
  ) || "문의자 미기재";
  const phone = formatPhone(rec.buyer_phone ?? rec.customer_phone ?? rec.visitor_phone ?? rec.phone ?? rec.contact);
  const msg = clipText(
    rec.first_message ?? rec.last_message ?? rec.message ?? rec.preview ?? rec.content,
    CLIP.message,
  );
  return joinLines([
    header("💬 <b>중고 채팅 새 문의</b>"),
    listingLine,
    `👤 ${escapeHtml(name)}` + (phone ? ` · 📞 <code>${escapeHtml(phone)}</code>` : ""),
    msg ? `💬 문의: ${escapeHtml(msg)}` : "",
    createdLine(rec, o.now),
    linkLine(`${app}/admin.html`, "관리자에서 열기"),
  ]);
}

function buildCareInquiry(rec: Record<string, any>, o: BuildOptions): string {
  const app = o.appUrl || DEFAULT_APP_URL;
  const enr = o.enriched || {};
  const name = clipText(enr.customer_name, CLIP.name) || "고객 미기재";
  const phone = formatPhone(enr.customer_phone);
  const orderNo = formatKstDate(enr.created_at);
  const label = boothLabel(enr.booth_type);
  const grade = clipText(cleanText(enr.brand).replace(/^\[신규부스\]\s*/, ""), 40);
  const spec = !grade ? label : (!label || grade === label ? grade : (grade.startsWith(label) ? grade : `${label} · ${grade}`));
  const orderLine = orderNo
    ? `📦 주문: BEO ${escapeHtml(orderNo)}${spec ? ` · ${escapeHtml(spec)}` : ""}`
    : (spec ? `📦 주문: ${escapeHtml(spec)}` : "");
  const msg = clipText(rec.message, CLIP.message) || "(내용 없음)";
  const qid = cleanText(rec.quote_id);
  const link = UUID_RE.test(qid)
    ? `${app}/care-admin.html?id=${encodeURIComponent(qid)}`
    : `${app}/care-admin.html`;
  return joinLines([
    header("💌 <b>고객케어 새 문의</b>"),
    `👤 ${escapeHtml(name)}` + (phone ? ` · 📞 <code>${escapeHtml(phone)}</code>` : ""),
    orderLine,
    `💬 문의: ${escapeHtml(msg)}`,
    createdLine(rec, o.now),
    linkLine(link, "케어 관리에서 열기"),
  ]);
}

/** payload + 보강 정보 → 텔레그램 HTML 본문 (4096자 가드 포함) */
export function buildMessage(payload: WebhookPayload, opts: BuildOptions = {}): BuiltMessage | null {
  const event = classifyEvent(payload);
  if (!event) return null;
  const rec = (payload.record || {}) as Record<string, any>;
  let text = "";
  if (event === "relocation") text = buildRelocation(rec, opts);
  else if (event === "new_quote") text = buildNewQuote(rec, opts);
  else if (event === "listing") text = buildListing(rec, opts);
  else if (event === "chat_room") text = buildChatRoom(rec, opts);
  else if (event === "care_inquiry") text = buildCareInquiry(rec, opts);
  return { event, text: clampHtml(text) };
}

/** 로그용 전화번호 뽑기 — record/보강 정보에서 첫 번째 전화 필드 */
function phoneForLog(event: NotifyEvent, rec: Record<string, any>, enr: Record<string, any> | null): string {
  if (event === "care_inquiry") return cleanText(enr?.customer_phone ?? rec.customer_phone);
  if (event === "listing") return cleanText(rec.seller_contact ?? rec.seller_phone ?? rec.phone);
  if (event === "chat_room") return cleanText(rec.buyer_phone ?? rec.customer_phone ?? rec.phone ?? rec.contact);
  return cleanText(rec.customer_phone);
}

/* =====================================================================
 * 5) 핸들러
 * ===================================================================== */
function jsonResponse(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });
}

/** 상수 시간 문자열 비교 */
export function safeEqual(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  let diff = ab.length ^ bb.length;
  const n = Math.max(ab.length, bb.length);
  for (let i = 0; i < n; i++) diff |= (ab[i] ?? 0) ^ (bb[i] ?? 0);
  return diff === 0;
}

function shortId(id: unknown): string {
  return cleanText(id).replace(/-/g, "").slice(0, 8);
}

function maskChat(chatId: string): string {
  return chatId.length <= 3 ? "…" : `…${chatId.slice(-3)}`;
}

interface SendResult {
  ok: boolean;
  message_id?: number | null;
  error_code?: number | null;
  description?: string;
  retry_after?: number | null;
}

async function sendTelegram(
  fetchImpl: typeof fetch,
  token: string,
  chatId: string,
  text: string,
): Promise<SendResult> {
  try {
    const res = await fetchImpl(`${TELEGRAM_API}/bot${token}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: chatId,
        text,
        parse_mode: "HTML",
        link_preview_options: { is_disabled: true },
      }),
      signal: AbortSignal.timeout(TG_TIMEOUT_MS),
    });
    let data: any = null;
    try { data = await res.json(); } catch { data = null; }
    if (res.ok && data && data.ok) return { ok: true, message_id: data.result?.message_id ?? null };
    return {
      ok: false,
      error_code: data?.error_code ?? res.status,
      description: String(data?.description || `http_${res.status}`),
      retry_after: data?.parameters?.retry_after ?? null,
    };
  } catch (e) {
    return { ok: false, error_code: null, description: "network_error: " + String((e as any)?.message || e).slice(0, 120), retry_after: null };
  }
}

export function createHandler(deps: HandlerDeps = {}): (req: Request) => Promise<Response> {
  const env = deps.env || ((k: string) => {
    try { return (globalThis as any).Deno?.env?.get?.(k) ?? ""; } catch { return ""; }
  });
  const fetchImpl = deps.fetchImpl || ((...args: Parameters<typeof fetch>) => fetch(...args));
  const now = deps.now || (() => new Date());
  const appUrl = deps.appUrl || cleanText(env("APP_URL")) || DEFAULT_APP_URL;

  return async function handler(req: Request): Promise<Response> {
    if (!req || req.method !== "POST") {
      return new Response(JSON.stringify({ ok: false, error: "method_not_allowed" }), {
        status: 405,
        headers: { "Content-Type": "application/json; charset=utf-8", Allow: "POST" },
      });
    }

    /* 1) 시크릿 검증 — 헤더 x-webhook-secret */
    const expectedSecret = cleanText(env("TELEGRAM_WEBHOOK_SECRET"));
    if (!expectedSecret) return jsonResponse({ ok: false, error: "server_not_configured", detail: "TELEGRAM_WEBHOOK_SECRET missing" }, 500);
    const providedSecret = cleanText(req.headers.get("x-webhook-secret"));
    if (!providedSecret || !safeEqual(providedSecret, expectedSecret)) {
      return jsonResponse({ ok: false, error: "unauthorized" }, 401);
    }

    /* 2) 텔레그램 설정 */
    const token = cleanText(env("TELEGRAM_BOT_TOKEN"));
    const chatIds = parseChatIds(env("TELEGRAM_CHAT_ID"));
    if (!token || !chatIds.length) {
      return jsonResponse({ ok: false, error: "server_not_configured", detail: "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing" }, 500);
    }

    /* 3) 본문 */
    let payload: WebhookPayload;
    try {
      payload = await req.json() as WebhookPayload;
    } catch {
      return jsonResponse({ ok: false, error: "invalid_json" }, 400);
    }
    if (!payload || typeof payload !== "object") return jsonResponse({ ok: false, error: "invalid_payload" }, 400);

    const type = cleanText((payload as any).type).toUpperCase();
    if (type && type !== "INSERT") return jsonResponse({ ok: true, skipped: "not_insert", type }, 200);

    const table = cleanText(payload.table).toLowerCase();
    const event = classifyEvent(payload);
    if (!event) return jsonResponse({ ok: true, skipped: "unsupported_table", table }, 200);

    const rec = (payload.record || {}) as Record<string, any>;
    const id = shortId(rec.id ?? rec.quote_id);

    /* 4) 보강(선택) → 메시지 작성 */
    const enriched = await enrichRecord(event, rec, env, fetchImpl);
    const built = buildMessage(payload, { enriched, now: now(), appUrl });
    if (!built) return jsonResponse({ ok: true, skipped: "unsupported_table", table }, 200);

    /* 5) 다중 chat_id 로 발송 */
    const results: Array<SendResult & { chat: string }> = [];
    for (const chatId of chatIds) {
      const r = await sendTelegram(fetchImpl, token, chatId, built.text);
      results.push({ chat: maskChat(chatId), ...r });
    }
    const failed = results.filter((r) => !r.ok);
    const sent = results.length - failed.length;

    /* 로그 — 전화번호는 마스킹해서만 남긴다 (원문·본문·토큰 기록 금지) */
    try {
      const ph = maskPhone(phoneForLog(event, rec, enriched));
      console.log(`[notify-telegram] ${built.event} table=${table} id=${id} phone=${ph} chats=${chatIds.length} sent=${sent} failed=${failed.length} chars=${built.text.length}`);
    } catch { /* 로그 실패 무시 */ }

    if (!failed.length) {
      return jsonResponse({ ok: true, event: built.event, table, id, sent, chars: built.text.length }, 200);
    }

    const retryAfter = failed.map((r) => r.retry_after).filter((n): n is number => typeof n === "number").sort((a, b) => b - a)[0] ?? null;
    return jsonResponse({
      ok: false,
      error: "telegram_failed",
      event: built.event,
      table,
      id,
      sent,
      failed: failed.length,
      retry_after: retryAfter,
      results: failed.map((r) => ({ chat: r.chat, error_code: r.error_code ?? null, description: r.description || "", retry_after: r.retry_after ?? null })),
    }, 502);
  };
}

/* ---------- Deno Edge Runtime 진입점 ---------- */
const _deno = (globalThis as any).Deno;
if (_deno && typeof _deno.serve === "function") {
  _deno.serve(createHandler());
}
