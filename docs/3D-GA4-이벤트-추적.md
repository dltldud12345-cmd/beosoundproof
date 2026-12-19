# 3D 시뮬레이터 GA4 클릭 이벤트 (2026-12-16)

`configurator.html` · `configurator-beta.html` 에서 GA4(`G-R6BJY75WQN`)로 보내는 클릭 이벤트입니다.
"3D 안에서 어디까지 눌러 보고 어디서 멈추는지"를 보려고 만들었습니다.

- 코드 위치: `assets/configurator.js` · `assets/configurator-beta.js` 의 `gaEvent()` 와 각 핸들러
- gtag 가 없거나(광고 차단·스크립트 실패) 오류가 나도 화면은 그대로 동작합니다(`try/catch`).
- 이름·전화번호·주소 등 **개인정보는 파라미터에 넣지 않습니다.**
- 슬라이더·드래그·숫자 입력은 900ms 디바운스로 **손을 뗀 뒤 마지막 값 한 번만** 보냅니다.

## 공통 파라미터 (모든 이벤트)

| 이름 | 값 |
| --- | --- |
| `page_variant` | `live`(정식) / `beta`(베타) — 베타 트래픽을 정식과 구분 |
| `booth_tier` | `ss` / `ssp` / `db` |
| `booth_w`, `booth_d` | 외경 mm |

## 이벤트

### `booth_tier_select`
등급(슈퍼싱글·플러스·더블) 선택. `tier`, `tier_name`, `w`, `d`, `trigger`(`grade` / `model` / `cost_pick` / `lab_grade`)

### `booth_size_change`
규격 변경. `source`(`slider` / `input` / `input_commit` / `step` / `lab_widen`), `w`, `d`, `tier`
— 연속 조작은 마지막 값 한 번만.

### `booth_option_toggle`
옵션 선택. `option`, `value`, `on`
- 스위치: `project` · `flame` · `slat2` · `railu` · `floorvib`
- 칩·세그: `window` · `door` · `hinge` · `artboard` · `slat` · `light` · `ledTemp` · `floor` · `ship`
- 위치: `slat_position` · `window_position`

### `booth_preset_or_view`
시점 전환·체험 조작. `action`, `value`
`view` · `mode` · `quick_view` · `view_reset` · `door_toggle` · `preset` · `tone_fix` ·
`background` · `instrument` · `motion` · `height` · `character` · `instrument_size` · `slot_save` · `slot_load`

### `booth_quote_cta_click`
상담·견적·결제로 나가는 클릭. `cta`, `placement`
- `cta`: `spec_modal`(하단 "이 사양으로 견적 상담") · `quote_form` · `relocation_form` · `checkout` · `kakao` · `tel` · `sms` · `lead_submit`
- `placement`: `panel_foot` · `modal` · `header` · `stage` · `panel` · `other`
- 상담 신청서 제출 결과는 `result`: `success` / `error` (`lead_submit` 일 때)

### `booth_share_copy` (2026-12-18 · 베타만)
'꾸민 3D 한 줄 공유' 링크 복사. `placement`, `result`
- `placement`: `panel`(옵션 패널 하단 '공유 링크 복사') · `modal`
- `result`: `ok` / `fail`(클립보드 차단 등)
- 주소 형식·항목은 [3D-꾸민상태-공유-URL-규격.md](3D-꾸민상태-공유-URL-규격.md)

### `dim_guide_toggle` (2026-12-19 · 정식·베타)
스테이지 도구 `치수` 토글(외경 치수선·문 열림 820mm 스윙). `on`(`true` / `false`)

## GA4 화면에서 보려면

이벤트는 바로 **실시간(Realtime)** 과 **DebugView** 에서 보입니다. 보고서에서 `tier`·`option`·`cta` 같은
값으로 나눠 보려면 GA4 관리자 → 맞춤 정의 → **맞춤 측정기준(custom dimension)** 에 아래를 한 번 등록합니다.

| 측정기준 이름 | 이벤트 파라미터 | 범위 |
| --- | --- | --- |
| 3D 페이지 구분 | `page_variant` | 이벤트 |
| 3D 등급 | `tier` | 이벤트 |
| 3D 옵션 | `option` | 이벤트 |
| 3D 체험 조작 | `action` | 이벤트 |
| 3D 상담 경로 | `cta` | 이벤트 |

## 실측 검증

`scripts/verify-ga4-3d.py` — 로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 1440×900·390×844를 열어
`window.dataLayer` 에 이벤트가 쌓이는지, 콘솔 에러가 0건인지 확인합니다. GTM·GA·Supabase 요청은 막아
실제 속성·DB에 테스트 데이터가 들어가지 않게 합니다.

```
LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu python3 scripts/verify-ga4-3d.py live-desktop
# live-mobile · beta-desktop · beta-mobile · deep-live-desktop
```
