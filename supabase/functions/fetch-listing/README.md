# fetch-listing — 당근·중고나라·번개장터 매물 링크 자동 추출 + 단축 지도 링크 주소 풀기

베오방음 관리자(`admin.html`)용 **무료 Supabase Edge Function**.
AI·LLM·유료 API를 전혀 쓰지 않고 정규식 + HTML 메타 + JSON-LD/Remix 데이터만 읽는다. **(한도 0원)**

- 프로젝트: `beo-used-market` · ref `jbqilpvxdzizumjvzgvm`
- 주소(배포 후): `https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/fetch-listing`
- 소스: `supabase/functions/fetch-listing/index.ts` · 테스트: `test.ts` · 상태 규칙 정본: `status_rules.json` · 설정: `supabase/config.toml`

> **2027-01-01 E안** — ① 파서 엣지 케이스 보완(브랜드 사전·문답형 등급·같은 줄 외부/내부 치수·괄호축·`높`/`가`/`세` 약어·목록번호 오독 방지)
> ② `go.bgzt.link` 번개장터 공유 단축링크 해석 ③ 판매 상태 판정을 `status_rules.json` 한 기준으로 단일화(`scripts/check-market-source-links.py` 와 같은 표)
> ④ 고객 화면(`relocation.html`) 링크 붙여넣기 자동 채움 + 관리자 화면 `[자동]` 줄 배지·썸네일.

> **절대 하지 않는 것**: 이전설치비 금액 계산·자동 입력. 응답에는 금액 산출 필드가 없고, 관리자 연동 스니펫도 금액 칸(`ext-total`)을 건드리지 않는다.

---

## 1) API

### 요청

```
POST https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/fetch-listing
apikey: sb_publishable_...            (admin.html 의 SB.key, Authorization 헤더 불필요)
Content-Type: application/json

{ "url": "https://www.daangn.com/articles/1313192604?share=true" }
```

- `GET .../fetch-listing?url=<encodeURIComponent(링크)>` 도 지원 (브라우저 주소창으로 빠른 확인용)
- 문장째 붙여넣어도 안에 있는 첫 URL을 뽑아 시도한다.
- 결과는 성공·실패 모두 **HTTP 200 + JSON**(`ok` 로 성공 판별) — 예외: 잘못된 메서드 405, 비허용 오리진 403, 자체 rate limit 429.

### ① 매물 링크 응답 (`kind: "listing"`)

```json
{
  "ok": true,
  "kind": "listing",
  "source": "daangn",
  "inputUrl": "https://www.daangn.com/articles/1313192604?share=true",
  "url": "https://www.daangn.com/kr/buy-sell/%EB%B0%A9%EC%9D%8C%EB%B6%80%EC%8A%A4-885h81kspwnk/",
  "title": "방음부스",
  "price": 900000,
  "region": "경기도 수원시 권선구 권선동",
  "description": "1900 × 1800 쉿 방음부스 판매합니다.\n모델명 M2\n높이 2200\n...",
  "status": "reserved",
  "statusLabel": "예약중",
  "images": ["https://img.kr.gcp-karroter.net/...", "..."],
  "seller": "하하호호",
  "parsed": {
    "brand": "쉿",
    "width": 1900,
    "depth": 1800,
    "height": 2200,
    "grade": "",
    "options": ["에어컨"],
    "typeRaw": "",
    "condition": "",
    "model": "M2"
  },
  "text": "방음부스\n1900 × 1800 쉿 방음부스 판매합니다.\n...",
  "fetchedAt": "2026-12-20T14:26:33.000Z"
}
```

| 필드 | 뜻 |
|---|---|
| `source` | `daangn` · `joongna` · `bunjang` |
| `price` | 원 단위 숫자 (없으면 `null`, 나눔은 `0`) |
| `region` | 출발지 지역(동/시 기준, 설명글에 주소가 있으면 그 주소) |
| `status` | `active`(판매중) · `reserved`(예약중) · `sold`(거래완료) · `hidden` · `unknown` — 판정표는 `status_rules.json` 정본. 삭제된 글(`deleted`)은 성공 응답에 나오지 않고 `ok:false, reason:"not_found"` 로 떨어진다 |
| `images` | 사진 URL 배열 (당근 8장, 중고나라 8장 등) |
| `parsed.brand/width/depth/height/grade/options` | **부스 정보만** — 브랜드·가로·세로·높이(mm)·등급(슈퍼싱글/플러스/더블/미니/청력검사실/이중부스…)·옵션(에어컨·시창·시스템도어·환기팬·LED 조명…) |
| `parsed.model/condition/typeRaw` | 보조: 모델명(M2·M3·B-free 2.0), 상품 상태(사용감 적음 등), 등급 원문 표기 |
| `text` | 제목+본문 — `admin.html`의 기존 `pmParseAll()`에 그대로 넣어도 됨 |

**실패(폴백) 응답** — 차단·SPA·삭제 글:

```json
{
  "ok": false,
  "kind": "listing",
  "source": "joongna",
  "reason": "blocked",
  "message": "사이트에서 자동 읽기를 막고 있어요. 본문을 복사해 붙여넣어 주세요.",
  "fallback": "paste_text",
  "inputUrl": "https://web.joongna.com/product/123"
}
```

`fallback: "paste_text"` 가 있으면 관리자 UI에서 **본문 복붙 칸으로 안내**하면 된다.
`reason`: `blocked` · `rate_limited` · `timeout` · `too_large` · `not_found` · `parse_failed` · `network_error` · `host_not_allowed` · `blocked_redirect` · `bad_url` · `empty_url`

### ② 단축 지도 링크 응답 (`kind: "place"`)

입력 예: `https://naver.me/FLEP2ctv`, `https://kko.to/MFjrHx2jj`, `https://map.naver.com/p/entry/place/1215134614`, `https://place.map.kakao.com/1604049000`

```json
{
  "ok": true,
  "kind": "place",
  "source": "naver",
  "inputUrl": "https://naver.me/FLEP2ctv",
  "finalUrl": "https://m.place.naver.com/place/13161322/home",
  "name": "광화문",
  "address": "서울 종로구 효자로 12 국립고궁박물관",
  "jibunAddress": "서울 종로구 세종로 1-57",
  "placeId": "13161322",
  "lat": 37.5760259,
  "lng": 126.9768428,
  "fetchedAt": "2026-12-20T14:26:34.000Z"
}
```

- 네이버: `m.place.naver.com/place/{pinId}/home` 의 `roadAddress`·`address` 를 읽는다. `map.naver.com/v5/search/{검색어}/address/{x},{y},{주소},new` 형태는 URL 안 주소를 바로 쓴다.
- 카카오: `kko.to` → `map.kakao.com/?itemId=…` 또는 `applink.map.kakao.com/place?id=…` → `place.map.kakao.com/{id}` 의 OG(`og:title` 상호, `og:description` 도로명 주소).
- 실패 시 `{ ok:false, kind:"place", reason, message }` (`fallback` 없음 — 주소를 직접 넣으면 됨).

---

## 2) 실측 결과 (2026-12-20 · `test.ts` 126개 통과)

| 링크 | 결과 |
|---|---|
| `https://www.daangn.com/articles/1313192604?share=true` | 제목 `방음부스` · 900,000원 · `경기도 수원시 권선구 권선동` · `reserved`(예약중) · 사진 8장 · `쉿` 1900×1800×2200mm · 옵션 `에어컨` · 모델 `M2` · **1.15초** |
| `https://web.joongna.com/product/221547745` | 뮤지쿠스 B-free 2.0 · 850,000원 · `경기도 포천시 어룡동` · `reserved` · 1480×1480 · 사진 8장 · **0.31초** |
| `https://m.bunjang.co.kr/products/421634500` | Bee free 2.0 · 1,490,000원 · `전국` · `active` · 1480×2040 · 상태 `사용감 적음` · **0.54초** |
| `https://web.joongna.com/product/233381500` | 어썸 더블 · 2,300,000원 · `경기도 광주 태전동` · 2500×3200 · 등급 `더블` |
| `https://m.bunjang.co.kr/products/416483606` | `'쉿' M3` · 800,000원 · `reserved` · 1600×2000 · 브랜드 `쉿` |
| `https://m.bunjang.co.kr/products/412133824` | 쉿 방음부스 m3 · 3,200,000원 · 외부 2100×2300×2230 · 등급 `더블` |
| `https://naver.me/FLEP2ctv` | `광화문` · `서울 종로구 효자로 12 국립고궁박물관` (지번 `서울 종로구 세종로 1-57`) · **1.5초** |
| `https://naver.me/xUoNAw43` | `서울특별시 강남구 선릉로93길 40` |
| `https://kko.to/MFjrHx2jj` | `스파크플러스 공유오피스 선릉3호점` · `서울 강남구 선릉로93길 40 나라키움역삼A빌딩 1-2, 5-7층 커뮤니티데스크1층` |
| `https://kko.to/IkFdzTQXJs` | `각원사` · `충남 천안시 동남구 각원사길 245` |
| `https://www.daangn.com/articles/1` | `ok:false`, `reason:"not_found"`, `fallback:"paste_text"` |

주의(솔직한 한계):
- 번개장터 일부 매물은 `거래 지역` 이 `전국` 으로만 SSR HTML에 내려온다(판매자 동네가 HTML에 없음). 이 경우 `region` 은 설명글에 주소가 있으면 그것을 쓰고, 없으면 `전국` 이다.
- 중고나라/번개장터가 봇 UA(`facebookexternalhit/1.1`)를 막기 시작하면 `ok:false` + `fallback:"paste_text"` 로 떨어진다. 이 UA는 2026-12-20 기준 세 사이트 모두에서 서버렌더 HTML(본문 포함)을 받기 위해 필요했다.
- 당근/중고나라/번개장터 공개 글의 페이지 구조가 바뀌면 파서(JSON-LD → Remix/OG 순서)를 손봐야 할 수 있다. `test.ts` 를 다시 돌려 확인하면 된다.
- 지도 링크가 "길찾기 경로" 공유(출발/도착 쌍)면 대표 장소 하나만 반환한다.

---

## 3) 보안 · 운영 설정

- **SSRF 방지**
  - 호스트 화이트리스트(정확 일치): `daangn.com`, `www.daangn.com`, `joongna.com`, `www.joongna.com`, `m.joongna.com`, `web.joongna.com`, `bunjang.co.kr`, `www.bunjang.co.kr`, `m.bunjang.co.kr`, `go.bgzt.link`, `naver.me`, `map.naver.com`, `m.map.naver.com`, `m.place.naver.com`, `pcmap.place.naver.com`, `place.naver.com`, `kko.to`, `map.kakao.com`, `place.map.kakao.com`, `applink.map.kakao.com`
  - `https:` 만 사용(input의 `http://` 는 `https://` 로 승격), 443 외 포트 차단, `user:pass@host` 차단, IP 리터럴 차단, 가능한 런타임(Deno)에서는 DNS A 조회 후 사설 IP면 차단
  - 리다이렉트는 `redirect:"manual"` 로 **홉마다** Location 을 같은 화이트리스트로 재검증 (최대 5홉, 다른 도메인으로 넘어가면 차단)
  - 링크 1개 총 **5초** 타임아웃(리다이렉트+본문 포함), 응답 본문 **2.5MB** 제한
  - 인스턴스 로컬 IP당 분당 60회 rate limit(방어용, 정식 보장 아님)
- **CORS**: `https://beosoundproof.com`, `https://www.beosoundproof.com`, `http://localhost:*`, `http://127.0.0.1:*` 만 `Access-Control-Allow-Origin` 을 응답한다. 그 밖의 오리진 POST 는 403.
- **인증**: Supabase 신규 publishable 키(`sb_publishable_…`)는 JWT 가 아니라서 `verify_jwt` 플랫폼 검사를 끄고(`supabase/config.toml`), 함수 자체가 화이트리스트·CORS 로 보호한다. 호출 시 `apikey` 헤더만 보내면 된다(Authorization 헤더 불필요).
- **비밀값 없음**: 시크릿·토큰을 쓰지 않는다. (publishable 키는 `admin.html` 에 이미 공개된 값)

---

## 4) 배포 (다닐님 복붙 1번)

> 이 작업 환경에는 Supabase CLI·Personal Access Token 이 없다(2026-12-20 확인: `supabase`/`node` 없음, `SUPABASE_ACCESS_TOKEN` 없음, vault 에 supabase 항목 없음). 아래 둘 중 하나로 배포한다.

### 방법 A — Supabase 대시보드에 붙여넣기 (토큰·CLI 불필요, 가장 쉬움)

1. https://supabase.com/dashboard/project/jbqilpvxdzizumjvzgvm/functions 접속 (GitHub/Google 로그인)
2. **Deploy a new function** → **Via Editor**
3. 이름을 정확히 `fetch-listing` 으로 입력
4. 편집기의 템플릿을 지우고 **`supabase/functions/fetch-listing/index.ts` 전체**를 붙여넣기
5. **Deploy function** 클릭 (10~30초)
6. 배포된 함수의 **Details/설정 탭에서 "Verify JWT" 토글을 OFF** (publishable 키로 부르기 때문에 필요)

### 방법 B — CLI (PC에 Node 가 있으면 명령 2줄)

```bash
# 1) https://supabase.com/dashboard/account/tokens 에서 Personal Access Token 생성 후
cd beosoundproof
npx supabase login --token <PERSONAL_ACCESS_TOKEN>
# 2) 배포 (Docker 없이 서버 번들 · JWT 검증 끔 · 확인 질문 자동 승인)
npx supabase functions deploy fetch-listing --project-ref jbqilpvxdzizumjvzgvm --no-verify-jwt --use-api --yes
```

### 배포 확인 (curl 1줄)

```bash
curl -sS -X POST 'https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/fetch-listing' \
  -H 'apikey: sb_publishable_4JZK0mjoMFnkU8A_QbW-Iw_hcd_F3ce' \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.daangn.com/articles/1313192604?share=true"}'
```

→ `{"ok":true,"source":"daangn","title":"방음부스","price":900000,"region":"경기도 수원시 권선구 권선동",...}` 가 나오면 정상.

---

## 5) `admin.html` 연동 스니펫 (주소 라벨 수정 PR #113 이후 바로 붙일 코드)

`admin.html` 의 기존 Supabase 설정(`SB.url`, `SB.key`)과 입력칸 id(`ext-from` 해체 주소 · `ext-to` 설치 주소 · `ext-memo` 메모)를 그대로 쓴다.
**`ext-total`(이전설치비 금액)은 절대 건드리지 않는다.**

```js
/* 🔗 매물·지도 링크 자동 불러오기 — Supabase Edge Function fetch-listing (AI 한도 0원) */
var FETCH_LISTING_URL = SB.url + "/functions/v1/fetch-listing";

function fetchListingByUrl(url){
  return fetch(FETCH_LISTING_URL, {
    method: "POST",
    headers: { "apikey": SB.key, "Content-Type": "application/json" },   /* publishable 키는 apikey 헤더에만 */
    body: JSON.stringify({ url: url }),
    cache: "no-store"
  }).then(function(res){
    return res.text().then(function(t){
      var d = null;
      try { d = t ? JSON.parse(t) : null; } catch (e) {}
      if (!res.ok || !d) throw new Error((d && d.message) || ("불러오기 실패 (" + res.status + ")"));
      return d;
    });
  });
}

/* kind:"place" → 주소칸 / kind:"listing" → 출발지 주소 + 부스 메모 + [매물 링크] */
function applyFetchedListing(d, placeTarget /* "from" | "to" */){
  if (!d || !d.ok){
    toast((d && d.message) || "링크를 읽지 못했어요 — 본문을 복사해 붙여넣어 주세요");
    return;
  }
  if (d.kind === "place"){
    var el = document.getElementById(placeTarget === "to" ? "ext-to" : "ext-from");
    var addr = d.address || d.name || "";
    if (el && !el.value.trim()) el.value = addr;
    toast("📍 " + [d.name, d.address].filter(Boolean).join(" · "));
    return;
  }
  /* 매물 링크(당근·중고나라·번개장터) */
  var fromEl = document.getElementById("ext-from");
  if (fromEl && d.region && !fromEl.value.trim()) fromEl.value = d.region;

  var memoEl = document.getElementById("ext-memo");
  if (memoEl){
    var p = d.parsed || {};
    var dim = (p.width && p.depth)
      ? (p.width + "×" + p.depth + (p.height ? "×" + p.height : "") + "mm") : "";
    var booth = ["부스:", p.brand, p.grade, dim,
      (p.options && p.options.length ? "(" + p.options.join(" · ") + ")" : "")]
      .filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
    var lines = [];
    if (booth !== "부스:") lines.push(booth);
    if (d.url) lines.push("[매물 링크] " + d.url);
    var cur = String(memoEl.value || "").trim();
    lines.forEach(function(line){
      if (cur.indexOf(line) < 0) cur = cur ? (cur + "\n" + line) : line;
    });
    memoEl.value = cur;
  }
  toast("🔗 " + d.title + (d.price != null ? " · " + Number(d.price).toLocaleString("ko-KR") + "원" : "") + " 불러오기 완료" + (d.statusLabel ? " (" + d.statusLabel + ")" : ""));
  /* ※ 이전설치비(ext-total)는 건드리지 않는다 */
}
```

호출 예 (기존 붙여넣기 파서 `pmParseAll` 과 이어 붙이기):

```js
var m = String(rawInput).match(/https?:\/\/[^\s"'<>]+|\b(?:naver\.me|kko\.to)\/\S+/i);
if (m){
  fetchListingByUrl(m[0]).then(function(d){ applyFetchedListing(d, "from"); })
    .catch(function(e){ toast(e.message || "링크를 읽지 못했어요"); });
}
/* 매물이면 기존 파서로 한 번 더 돌려 주소·층수·연락처까지 뽑고 싶을 때 */
// var parsedAgain = pmParseAll(d.text);
```

---

## 6) 테스트 실행

```bash
# 오프라인 단위 테스트 (URL 검증·SSRF·스펙 파서·저장 HTML 파싱·CORS·상태 규칙 대조)
node supabase/functions/fetch-listing/test.ts --offline

# 실링크 전체 테스트 (당근·중고나라·번개장터·네이버·카카오 — 실제 접속)
node supabase/functions/fetch-listing/test.ts

# 생존 점검 스크립트 단위 테스트 (같은 status_rules.json 대조 포함)
python3 scripts/test_check_market_source_links.py
```

(2027-01-01 오프라인 결과: **155 통과 · 0 실패** — 기존 84개 유지 + 상태 단일 기준·실데이터 회귀 71개 추가. python 79 통과.)

---

## 7) 판매 상태 판정 — 단일 기준 (`status_rules.json`)

`status_rules.json` 이 유일한 정본이다. 이 함수(`index.ts` 의 `PM_STATUS_RULES`)와 `scripts/check-market-source-links.py` 가 같은 표를 쓰고,
두 테스트(`test.ts` · `test_check_market_source_links.py`)가 같은 `conformance` 케이스로 매번 대조한다.

| 원시 신호 | 상세 상태(응답) | 생존 점검 4값 |
|---|---|---|
| 당근 `Ongoing`·`OnSale`·`Selling`·`Active` | `active` | `active` |
| 당근 `Reserved` | `reserved` | `active` (reason `daangn_status_reserved`) |
| 당근 `Sold`·`Closed` | `sold` | `sold` |
| 당근 `Hidden` | `hidden` | `unknown` |
| 당근 `Deleted` | `deleted` → `ok:false not_found` | `deleted` |
| 중고나라 `productStatus` 0 / 1 / 2 · 9 / 4 | `active` / `reserved` / `sold` / `deleted`→`not_found` | `active` / `active` / `sold` / `deleted` |
| 번개장터 `InStock`·`OnlineOnly` / `LimitedAvailability` / `SoldOut` | `active` / `reserved` / `sold` | `active` / `active` / `sold` |

## 8) 화면 연동 (E안 · 2027-01-01)

- `relocation.html` `#listing-link`: 붙여넣기 250ms 디바운스 → `“매물 정보를 불러오는 중입니다…”`(aria-live, 1.8초 상한) → 성공 시 제조사·등급·가로×세로×높이·동네를 **빈 칸만** 채움. 실패/404/미배포/타임아웃이면 `“링크는 잘 저장됐어요. 아는 항목만 선택해 주세요”` 로 폴백하고 접수는 막지 않는다.
- **판매가(`price`)는 고객 화면에 절대 보이지 않는다** — 접수 메모 `[자동] {json}` 한 줄로만 저장된다.
- `relocation-admin.html` · `admin.html` 은 그 `[자동]` 줄을 읽어 `📦 매물 자동 추출` 배지 + 매물 사진 썸네일(최대 3장, 핫링크 실패 시 조용히 숨김)을 보여 준다. `care-admin.html` 은 `[자동]` 을 시스템 태그로 숨긴다.
