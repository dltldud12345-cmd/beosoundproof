# 3D·UI 재발 방지 CI 가드 — `scripts/check-3d-guard.py`

2026-12-30 하루 동안 3D 시뮬레이터·공홈에서 실제로 반복 터진 **6개 결함 계열**을 배포 전에 정적으로 걸러내는 **읽기 전용** 감사 CLI 입니다. 파일을 고치지 않고, 표준 라이브러리만 씁니다.

- 배경: 대표님 2026-12-30 22:01 지시 — *"9.5, 10점으로 가기 위한 오늘과 같은 오류 전수조사 점검. 시스템적으로 더 향상될 걸 가자."*
- 짝: `scripts/check-ui-regression-guard.py`(PR #475 · 조명 구수·토스트·구정본 문구·모바일 그리드 구조)와 **역할을 나눠** 3D 카메라 경계·계약금 정액 상수·경쟁사 블랙리스트 ID·공개 PII/토큰·Kelvin 옵션 라벨·모바일 갤러리 `sizes`/`warmGalleryImages`를 봅니다.

## 사용법

```bash
python3 scripts/check-3d-guard.py                 # 리포트 모드(기본 · --report 와 동일 · exit 0)
python3 scripts/check-3d-guard.py --report        # 수정 대기 경고까지 명시 출력 (CI 무회귀 · exit 0)
python3 scripts/check-3d-guard.py --strict        # CI 게이트 — HARD(하드 블로커) 1건 이상이면 exit 1
python3 scripts/check-3d-guard.py --strict-all    # 전체 게이트 — 수정 대기 경고까지 포함해 1건 이상이면 exit 1
python3 scripts/check-3d-guard.py --only camera --only blacklist
python3 scripts/check-3d-guard.py --json
python3 scripts/check-3d-guard.py --list-rules
python3 scripts/check-3d-guard.py --root /path/to/repo
```

| 옵션 | 설명 |
| --- | --- |
| `--root PATH` | 저장소 루트 (기본: 스크립트의 부모) |
| `--report` | 리포트 모드(기본값). HARD 가 있더라도 `exit 0` — 사람이 읽는 용도 |
| `--strict` | **HARD(하드 블로커)만** 게이트. 1건 이상이면 `exit 1`, 수정 대기 경고는 통과 |
| `--strict-all` | 수정 대기 경고까지 포함해 1건 이상이면 `exit 1` (두 수정 PR 머지 후 CI 승격용) |
| `--only RULE\|FAMILY` | 규칙 id 또는 계열(`copy`·`camera`·`deposit`·`mobile`·`blacklist`·`pii`)만 검사 (반복 가능) |
| `--json` | 기계 판독용 JSON (`result` · `hard_count` · `pending_count` · `findings[]`) |
| `--list-rules` | 규칙 목록만 출력 |

종료 코드: `0` 리포트/수정 대기 경고(또는 `--strict` HARD 0) · `1` `--strict` HARD 있음 / `--strict-all` 검출 있음 · `2` 사용법·입출력 오류.

## 규칙 6개와 게이트 구분

| # | 규칙 id | 계열 | 게이트 | 잡는 패턴 |
| --- | --- | --- | --- | --- |
| 1 | `kelvin-mood-conflict` | `copy` | 수정 대기 | 색온도 토글(`LEDTEMP` 4000K·6500K / 무드 라벨)이 있는데 조명 옵션 라벨에 `label:'COB 매립등 4000K'` 처럼 Kelvin 고정 표기 → 6500K 선택 시 문구 충돌. 4000K↔6500K 설명 뒤바뀜도 검출 |
| 2 | `interior-zoom-trap` | `camera` | 수정 대기 | ① 내부(`interior`) `applyZoomGesture` 축소(`k > 1`)가 화각(FOV)만 넓히고 `cam.r` 은 `Math.min(rHome, …)` / `rHome*(1-…)` 로 묶여 벽 앞에서 정지(한곳 뱅뱅) · ② `clampR` 내부 상한이 벽 한계(`maxInsideR`) 그대로(배율 ≤ 1.05) · ③ OrbitControls `enableZoom=false` · `maxDistance < 2.5` · `minDistance === maxDistance` |
| 3 | `fixed-deposit-regression` | `deposit` | **HARD** | 폐지된 계약금 정액 상수 `DEPOSIT_BY_MODEL` · 모델별 `{ ss: 1500000 … }` · `deposit = 2,000,000` · `계약금 ? 1500000 : …` (정본은 `assets/beo-pay-math.js` `BEO_PAY.depositOf(base)` = 기본 트림 50%). 주석·문서 속 폐지 메모와 데모 메모 문자열은 제외 |
| 4 | `mobile-gallery-sizes` | `mobile` | 수정 대기 | `index.html` 시공사례 `<img>` 의 `sizes` 가 `(max-width:1023px) 82vw` 로 되돌아가 ≤640px 2열 카드에 1000w 과대 로딩, 또는 `warmGalleryImages()` 에 `if (gGridMQ.matches) return;` 조기 반환 없음 (`index-beta.html` 은 2026-12-30 archive 스텁화로 검사 대상 제외) |
| 5 | `blacklist-image-id` | `blacklist` | **HARD** | 대표님이 직접 판별한 경쟁사(타사) 블랙리스트 이미지 ID `IMG_9728`·`IMG_9604`·`IMG_9802`·`IMG_9686`·`IMG_9684`·`IMG_9415` (`img_*`·`IMG-*` 대소문자 변형 포함)가 루트 HTML·`assets/**` JS/JSON·`manifest*.json` 어디에도 참조되면 안 됨 |
| 6 | `pii-secret-leak` | `pii` | **HARD** | 공개 HTML/JS(관리자 `admin.html`·`*-admin.html` 제외)에 care 토큰 원문 hex 리터럴(`?token=…`·`careToken="…"`) 또는 마스킹 안 된 개인 휴대폰 번호. 사업자 공개번호 `010-3001-5906`·플레이스홀더(`010-0000-0000`·`010-1234-5678`·`010-1111-1111` 형)·주석은 제외, 증거·메시지의 번호는 항상 `010-****-5678` 로 가림. **저장소에 남은 공개 산출물 폴더(`deliverables/`·`shots/`·`qa/`·`audit-tmp/`)와 그 안 텍스트도 같은 규칙으로 검사** — 2026-12-31 감사에서 `deliverables/` 28파일(P0 7·P1 13)이 HTTP 200 으로 공개돼 있던 유출 경로 |

### 수정 대기(PENDING) → 자동 해소

지금 `origin/main` 기준으로 남은 경고 6건은 **이미 진행 중인 두 PR 이 고치면 그대로 0건**이 됩니다.

| 규칙 | 남은 검출 | 해소 PR |
| --- | --- | --- |
| `kelvin-mood-conflict` | `assets/configurator-beta.js:135` `label:'COB 매립등 4000K'` 1건 | Slot 1 · 3D 4-bug 수정 PR (색온도 문구 통일) |
| `interior-zoom-trap` | `assets/configurator-beta.js:12271` `if (k > 1)` 내부 축소 거리 `rHome` 고정 1건 | Slot 1 · 3D 4-bug 수정 PR (내부 줌아웃) |
| `mobile-gallery-sizes` | `index.html` sizes 53장 + `warmGalleryImages` 1건 = 2건 (`index-beta.html` 은 2026-12-30 archive 스텁화로 제외) | PR #478 · 모바일 2열 그리드 sizes/warm 수정 |

두 PR 이 머지된 뒤에는 `.github/workflows/pr-check.yml` 의 5번 스텝을 `--strict-all` 로 한 글자만 올리면 6규칙 전부가 머지 차단 게이트가 됩니다.

## CI 연동

`.github/workflows/pr-check.yml` 에 5번 스텝으로 추가되어 있습니다.

```yaml
- name: "5) 3D·UI 재발 방지 가드 — HARD 블로커 게이트"
  run: python3 scripts/check-3d-guard.py --strict
```

- 현재 `origin/main` 은 HARD 0건 → **CI GREEN**.
- 블랙리스트 이미지 ID·계약금 정액 상수·공개 PII/토큰이 들어오는 순간 `--strict` 가 `exit 1` 로 머지를 막습니다.
- 수정 대기 경고는 로그에 `⚠️ … 수정 대기: Slot 1 / PR #478` 로만 표시됩니다.

## 검사 파일 경계

- 3D 문구·카메라(`copy`·`camera`): `configurator.html` · `configurator-beta.html` · `assets/configurator-beta.js` (두 HTML 이 실제로 로드하는 생산 3D 스크립트). 미사용 레거시 `assets/configurator.js`·`configurator-lab.js` 는 제외.
- 계약금·블랙리스트: 루트 `*.html`(관리자 포함) + `assets/**/*.js`(min·three 번들 제외) + `manifest*.json` (+ 블랙리스트는 `assets/**/*.json`).
- PII/토큰: 공개 `*.html`(관리자 제외) + 공개 `assets/**/*.js` + 저장소에 남은 `deliverables/`·`shots/`·`qa/`·`audit-tmp/` 폴더 전체(폴더 단위 HARD + 안의 텍스트 원문 스캔 · `.gitignore` 대상).
- `scripts/`·`docs/`·`.git/` 는 검사 대상에서 뺍니다(이 문서·가드 스크립트 자신의 규칙 표·블랙리스트 ID 문자열이 오탐이 되지 않게).

## 테스트

```bash
python3 scripts/test_check_3d_guard.py -v     # unittest 28케이스 (검출·허용·산출물 폴더·종료 코드·JSON)
```
