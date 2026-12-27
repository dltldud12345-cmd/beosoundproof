# 🔔 텔레그램 실시간 접수 알림 — 3분 설정 가이드

새 접수가 들어오면 대표님 텔레그램(비공개 채팅)으로 **1~3초 안에** 푸시가 옵니다.
고객에게 가는 알림이 아니고, 비용도 0원(Telegram Bot API 무료 · Edge Function 1회 호출)입니다.

| 알림 | 언제 | 보이는 것 |
| --- | --- | --- |
| 🚚 **이전설치 접수** | `relocation_quotes` 새 행 (신규부스 아님) | 이름·전화(복사 가능) · 구분(내 부스 이사/중고 구매 후 설치/판매·철거) · 부스·규격 · 출발→도착 · 희망일 · 메모 · `admin.html` 링크 |
| 🏗️ **신규 제작 견적 문의** | `relocation_quotes` 새 행 중 `brand`가 `[신규부스]`로 시작 | 이름·전화 · 등급 · 규격 · 설치지 · 희망일 · 메모 · `admin.html` 링크 |
| 🛒 **중고 매물 신규 등록** | `listings` 새 행 | 제목 · 가격 · 규격·브랜드 · 지역 · 판매자·연락처 · 설명 · `admin.html` 링크 |
| 💬 **중고 채팅 새 문의** | `market_chat_rooms` 새 행 *(09-market-chat.sql 적용 후)* | 매물 제목·가격 · 문의자·연락처 · 첫 문의 · `admin.html` 링크 |
| 💌 **고객케어 새 문의** | `care_inquiries` 새 행 | 고객 이름·전화 · 주문(BEO 날짜 · 부스) · 문의 내용 · `care-admin.html?id=…` 링크 |

> 전화번호는 대표님 본인 채팅에만 `<code>`로 표시되고(탭하면 복사), 서버 로그에는 끝 4자리만 마스킹해 남깁니다.

---

## 준비물

- 텔레그램 앱 (본폰·업무폰 아무 쪽이나, 원하는 폰 전부에서 받을 수 있음)
- Supabase 대시보드 접근 — 프로젝트 `beo-used-market` (`jbqilpvxdzizumjvzgvm`)
- 터미널의 Supabase CLI (`supabase login` 되어 있어야 함)

---

## 1단계 — 봇 만들고 토큰 받기 (1분)

1. 텔레그램에서 **@BotFather** 검색 → 대화 열기 → `/newbot` 전송
2. 봇 이름: 아무거나 (예: `베오방음 접수알림`)
3. 사용자 이름(아이디): 영문 + `_bot`으로 끝나야 함 (예: `beo_alert_bot` — 이미 쓰이면 뒤에 숫자)
4. BotFather가 `Use this token to access the HTTP API:` 아래에 주는 문자열이 **토큰**입니다.
   예: `123456789:AAExxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   → **비밀번호처럼 다루세요.** 채팅·깃허브·문서 어디에도 붙이지 않습니다(이 저장소는 공개 저장소).

## 2단계 — 봇에 `/start` 보내고 `chat_id` 확인 (30초)

1. 방금 만든 봇을 열고 **`/start`** 누르기 (본폰). 업무폰도 받으려면 업무폰 텔레그램에서 **같은 봇**을 열고 `/start`.
2. 브라우저 주소창에 아래 주소를 붙여 열기 (`<토큰>` 자리에 1단계 토큰):

   ```
   https://api.telegram.org/bot<토큰>/getUpdates
   ```

3. 결과에서 `"chat":{"id":123456789,` 의 숫자가 **chat_id**입니다.
   - 두 폰으로 `/start` 했다면 숫자가 두 개 보입니다. 둘 다 외우고, 아래 `TELEGRAM_CHAT_ID`에 쉼표로 나열:
     `123456789,987654321`
   - 아무것도 안 보이면: 봇에게 `/start`를 한 번 더 보내고 페이지를 새로고침하세요.
   - 그룹방에서 받으려면 chat_id가 `-`로 시작하는 음수입니다.

## 3단계 — Edge Function 배포 + Secrets 3개 등록 (1분)

저장소 폴더에서:

```bash
# (필요하면 먼저) supabase login
supabase link --project-ref jbqilpvxdzizumjvzgvm

# 배포 — --no-verify-jwt 필수! (DB 웹훅에는 Supabase JWT가 없고, 대신 x-webhook-secret으로 보호합니다)
supabase functions deploy notify-telegram --project-ref jbqilpvxdzizumjvzgvm --no-verify-jwt

# 시크릿 등록 — TELEGRAM_WEBHOOK_SECRET 은 직접 만든 임의의 긴 문자열 (예: openssl rand -hex 24 결과)
supabase secrets set --project-ref jbqilpvxdzizumjvzgvm \
  TELEGRAM_BOT_TOKEN="123456789:AAExxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" \
  TELEGRAM_CHAT_ID="123456789,987654321" \
  TELEGRAM_WEBHOOK_SECRET="내가_정한_긴_임의문자열"
```

- 대시보드로 해도 됩니다: **Project Settings → Edge Functions → Secrets** (이름을 정확히 `TELEGRAM_BOT_TOKEN` · `TELEGRAM_CHAT_ID` · `TELEGRAM_WEBHOOK_SECRET`).
- `TELEGRAM_WEBHOOK_SECRET` 값은 **따로 메모해 두세요.** 4단계에서 DB 쪽에 똑같이 넣습니다. (Secrets 화면에서는 값을 다시 안 보여 줍니다.)
- 배포 확인: 시크릿 없이 호출하면 `401`이 나와야 정상입니다.

  ```bash
  curl -sS -o /dev/null -w "%{http_code}\n" -X POST \
    "https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram" \
    -H "Content-Type: application/json" -d '{}'
  # → 401
  ```

## 4단계 — 접수 표에 트리거 연결 — **아래 A·B 중 하나만!**

> ⚠️ A와 B를 동시에 붙이면 **알림이 두 번** 옵니다. 하나만 고르세요.

### A) Supabase Dashboard Webhooks (권장 · SQL 불필요)

**Database → Webhooks → Create a new hook** 에서 표마다 1개씩 만듭니다.

| 항목 | 값 |
| --- | --- |
| Name | `beo-telegram-relocation` (표마다 다르게) |
| Table | `public.relocation_quotes` |
| Events | ✅ `Insert` 만 체크 |
| Type | `HTTP Request` |
| Method | `POST` |
| URL | `https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram` |
| HTTP Headers | `x-webhook-secret` : *(3단계에서 정한 TELEGRAM_WEBHOOK_SECRET과 똑같은 값)* |
| Body | 기본값 그대로 (`type`, `table`, `schema`, `record` 가 들어 있는 기본 JSON) |

같은 방법으로 표 3개를 만듭니다: **`relocation_quotes` · `listings` · `care_inquiries`**
(`market_chat_rooms`는 09-market-chat.sql 이 운영 DB에 적용된 뒤에 추가)

### B) SQL 파일로 한 번에 (pg_net)

1. Supabase **SQL Editor** 에서 `supabase/10-telegram-notify.sql` **전체**를 붙여 실행
   (트리거 함수 + 설정 표가 만들어지고, 지금 있는 표에만 트리거가 붙습니다. `market_chat_rooms`는 아직 없으면 건너뜀 → 09 적용 후 이 파일을 한 번 더 실행)
2. 같은 파일 맨 아래 **4) 설정값 넣기** 주석을 풀고 `여기에_TELEGRAM_WEBHOOK_SECRET_값` 자리에 3단계 시크릿을 넣어 실행:

   ```sql
   insert into beo_private.telegram_notify_config (id, edge_url, webhook_secret)
   values (1, 'https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram', '<3단계 시크릿>')
   on conflict (id) do update
     set edge_url = excluded.edge_url, webhook_secret = excluded.webhook_secret, enabled = true, updated_at = now();
   ```

   (이 INSERT 는 git에 커밋하지 말고 SQL Editor 에서만 실행하세요. 알림 끄기/켜기는 같은 표 `enabled` 값으로.)

## 5단계 — 테스트 발송 (30초 · 운영 DB에 아무것도 쓰지 않음)

터미널에서 한 번 (3단계 시크릿을 `<시크릿>` 자리에):

```bash
curl -sS -X POST "https://jbqilpvxdzizumjvzgvm.supabase.co/functions/v1/notify-telegram" \
  -H "Content-Type: application/json" \
  -H "x-webhook-secret: <시크릿>" \
  -d '{
    "type": "INSERT", "table": "relocation_quotes", "schema": "public",
    "record": {
      "id": "00000000-0000-0000-0000-000000000000",
      "created_at": "2026-12-27T06:30:00Z",
      "customer_name": "테스트고객", "customer_phone": "010-0000-0000",
      "booth_type": "싱글", "brand": "테스트브랜드",
      "width_mm": 1500, "depth_mm": 1800, "height_mm": 2400,
      "from_region": "서울 강남구", "to_region": "경기 김포시",
      "desired_date": "2026-12-30", "date_flexible": true,
      "memo": "[구분] 내 부스 이사\n테스트입니다"
    }
  }'
```

- 응답: `{"ok":true,"event":"relocation","table":"relocation_quotes","id":"00000000","sent":1,"chars":...}`
- 텔레그램에 **🚚 이전설치 접수** 메시지가 1~3초 안에 오면 성공입니다.
- 신규 견적 형식도 보려면 같은 요청에서 `"brand":"[신규부스] 슈퍼싱글 플러스"`, `"from_region":"신규설치"`로 바꿔 한 번 더.
- 4096자 넘는 본문은 자동으로 안전하게 잘려 발송됩니다.

---

## 문제 해결 — 알림이 안 올 때 체크리스트 3가지

**① 시크릿·토큰 3개의 이름과 값**
- Supabase → Project Settings → Edge Functions → Secrets 에 `TELEGRAM_BOT_TOKEN` · `TELEGRAM_CHAT_ID` · `TELEGRAM_WEBHOOK_SECRET` 이 정확한 이름으로 있고, 4단계(웹훅 헤더 또는 SQL 설정 행)의 secret 값과 **완전히 똑같은지**.

**② 트리거(웹훅)가 붙었는지**
- A 방식: Database → Webhooks 목록에 3개(+market_chat_rooms)가 `Enabled` 상태인지.
- B 방식: SQL Editor 에서 검증 SQL ① (`pg_trigger` 에서 `beo_notify_telegram`), ② (`telegram_notify_config` 1행 · `enabled=true`). 09-market-chat.sql 을 뒤에 적용했다면 `10-telegram-notify.sql` 을 한 번 더 실행.

**③ 로그에서 어디서 막혔는지**
- Edge Function 로그: Database/Dashboard → **Edge Functions → notify-telegram → Logs** — `[notify-telegram] 이전설치 table=relocation_quotes id=… phone=***-****-5678 chats=1 sent=1 failed=0` 형태로 남습니다.
- B 방식이면 SQL Editor 에서 `select id, status_code, left(content::text, 200), created from net._http_response order by created desc limit 5;`

| 보이는 증상 | 원인 → 해결 |
| --- | --- |
| 응답 `401 unauthorized` / 로그 status 401 | secret 불일치 — 웹훅 헤더(또는 SQL 설정 행)와 `TELEGRAM_WEBHOOK_SECRET` 값을 같게 |
| 응답 `500 server_not_configured` | Secrets 이름 오타·누락 — 3개 이름 확인 |
| 응답 `502 telegram_failed` (`chat not found`) | chat_id 오타 또는 봇에 `/start` 안 함 → 봇 열고 `/start` 후 재확인 |
| 응답 `502` (`Unauthorized` / `Not Found`) | `TELEGRAM_BOT_TOKEN` 오타 · 토큰 재발급됨 → Secrets 갱신 |
| 응답 `502` (`retry_after` 숫자) | 텔레그램 일시 제한 — 몇 초 뒤 자동 해소, 같은 접수는 재전송 불필요 |
| 응답은 `200 ok:true` 인데 폰에 안 옴 | chat_id가 다른 계정이거나 봇을 차단한 상태 — 봇 대화방에서 차단 해제 |
| **두 번** 옴 | A(웹훅)와 B(SQL) 둘 다 붙음 → 한쪽만 남김 (웹훅 삭제 또는 `[ROLLBACK]` 실행) |

---

## 보안 메모

- 봇 토큰·시크릿·고객 전화번호는 **git(공개 저장소)·메신저에 붙이지 않습니다.** Secrets 는 Supabase 에만, B 방식의 secret 은 `beo_private.telegram_notify_config`(anon 접근 불가 · RLS)에만 저장합니다.
- 이 함수는 `x-webhook-secret` 헤더가 맞아야만 동작합니다(틀리면 401 · 상수 시간 비교). `--no-verify-jwt` 로 배포하는 이유는 DB 웹훅에 Supabase JWT가 없기 때문이고, 보호는 시크릿이 맡습니다.
- 발송 대상은 대표님 본인 비공개 채팅(chat_id)뿐입니다. 고객에게 가는 메시지는 없습니다.
- 로그에는 전화번호를 끝 4자리만 마스킹해 남기고, 메시지 원문·토큰은 남기지 않습니다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `supabase/functions/notify-telegram/index.ts` | Edge Function — 웹훅 검증(401) · 5종 메시지 포맷(HTML escape · 4096 절삭) · 다중 chat_id 발송 · 실패 시 502 |
| `supabase/functions/notify-telegram/test.ts` | 단위 테스트 115건 (외부 발송 0 · 가짜 fetch) — `node supabase/functions/notify-telegram/test.ts` |
| `supabase/10-telegram-notify.sql` | (선택 B) pg_net 트리거 · 설정 표 · [적용 후 검증 SQL] · [ROLLBACK] — **미적용** |
| `docs/TELEGRAM_NOTIFY_SETUP.md` | 이 문서 |

미적용입니다 — 대표님 승인 후에만 Supabase 에 적용합니다.
