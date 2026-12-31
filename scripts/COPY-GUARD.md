# 공개 문구 가드 — `scripts/check-copy-guard.py`

공개 페이지(`*.html`)·`llms*.txt`·`rss.xml`·`assets/configurator*.js`를 훑어 **반복 재발하는 구문구·금지 표현**을 한 번에 검출하는 **읽기 전용** 감사 CLI입니다. 파일을 고치지 않고, 기본은 리포트 모드(검출이 있어도 `exit 0`)라 기존 CI를 깨뜨리지 않습니다.

## 사용법

```bash
python3 scripts/check-copy-guard.py                    # 작업 트리 리포트 (exit 0)
python3 scripts/check-copy-guard.py --ref origin/main  # origin/main 커밋 기준 리포트
python3 scripts/check-copy-guard.py --strict           # 검출 1건 이상이면 exit 1 (게이트/CI용)
python3 scripts/check-copy-guard.py --group extended   # 금지어 10종·11년·개인번호까지
python3 scripts/check-copy-guard.py --group strict     # 2026-12-24 문구 감사 약속성·단정 표현까지
python3 scripts/check-copy-guard.py --group strict --path index.html --path offer-beta.html  # 지정 파일만
python3 scripts/check-copy-guard.py --json             # 기계 판독용 JSON
python3 scripts/check-copy-guard.py --rule slat        # 규칙 하나만 (반복 가능)
```

| 옵션 | 설명 |
| --- | --- |
| `--root PATH` | 저장소 루트 (기본: 스크립트의 부모) |
| `--ref REF` | 작업 트리 대신 git ref(예: `origin/main`)의 파일 내용 기준 |
| `--strict` | 검출 1건 이상이면 `exit 1` |
| `--json` | JSON 출력 (`summary` + `findings`) |
| `--group copy\|extended\|strict\|all` | 규칙 그룹 (기본 `copy` · `all` 은 copy+extended+strict) |
| `--rule ID` | 특정 규칙만 검사 (반복 가능) |
| `--path PATH` | 이 파일만 검사 (반복 가능 · include/exclude 보다 우선, 관리자·내부 파일 검증용) |
| `--include GLOB` | 검사 대상 글롭 (기본값 대체) |
| `--exclude GLOB` | 제외 경로 글롭 (추가) |
| `--allow-file GLOB` | 통째로 제외할 파일 (의미를 남길 때) |
| `--allow RULE:REGEX` | 해당 규칙을 이 맥락(같은 줄·속성값)에서 허용. `RULE` 은 `*` 가능 |
| `--config FILE` / `--no-config` | 허용 설정 JSON 지정 / `scripts/copy-guard.allow.json` 자동 로드 끔 |

종료 코드: `0` 기본 리포트(또는 `--strict` 검출 0) · `1` `--strict` 검출 있음 · `2` 사용법/입출력 오류.

## 기본 검사 대상

- `*.html` — 단, 관리자 페이지(`admin.html`, `*-admin.html`)와 `deliverables/**`·`docs/**`·`scripts/**`·`supabase/**` 제외
- `llms*.txt`, `rss.xml`, `assets/configurator*.js`
- **내부 제작도면 도구 `blueprint.html`(`noindex, nofollow` · `robots.txt` Disallow)은 공개 문구 대상이 아닙니다.** 판 두께 사양값(`9T`·`45T`·`60T`·`95T`·`100T`)이 공구 스펙이라 `--group extended|all`에서 213건이 잡히므로 `scripts/copy-guard.allow.json`의 `allow_files`로 제외해 두었습니다(자동 로드). 다른 환경에서는 `--allow-file blueprint.html`을 씁니다.

## 규칙 — 그룹 `copy` (기본 9종)

| id | 검출 대상 | 안내 |
| --- | --- | --- |
| `included-six` | `기본 포함 6가지` | 「기본 포함 7가지」(중앙 LED등 포함)로 통일 |
| `same-team` | `같은 팀` | 직영 시공팀·직접 시공 등 사실 기준 표현으로 |
| `slat` | `슬랫`·`슬랏` | 「라인타공」으로 통일 |
| `pre-survey` | `사전 실측` | 이전설치는 「보양·해체 준비」(신규 설치는 「현장 실측」) |
| `dedicated-vehicle` | `전용 차량` | 이전설치 공정에서 뺀 표현 — 「해체·운반·재설치」로 |
| `number-tagging` | `번호 태깅` | 같음 |
| `price-430k` | `430,000`·`430000` | 폐기 금액 — 공개 문구엔 금액 비노출 |
| `price-340` | `340만`·`3,400,000` | 폐기 금액 — 최소 제작 `1,500×1,800` = 310만 원 |
| `size-1500x1500` | `1,500×1,500` (×, x, X, ✕, * 허용) | 폐기 규격 — 최소 제작 `1,500×1,800` |

그룹 `extended` (`--group extended|all`):
`banned-thickness`(9T·45T·60T·95T·100T) · `banned-density`(밀도) · `banned-24k` · `banned-soundproof-material`(차음재) · `banned-multilayer`(다중겹) · `banned-reinforce`(보강) · `years-11`(11년) · `personal-phone`(개인번호 — 평문 값은 스크립트에 두지 않음, 탐지 패턴은 `check-copy-guard.py` 참조)

그룹 `strict` (`--group strict|all`) — 2026-12-24 문구 전수 감사(`deliverables/2026-12-24-copy-audit/audit-report.md`)의 9.5점 미만 약속성·단정 표현 13종:

| id | 검출 대상 | 안내 |
| --- | --- | --- |
| `no-later-charge` | `나중에 붙이지/청구하지 않습니다` | 「견적서에 적힌 항목 외 비용이 더 필요한 경우, 진행 전에 먼저 안내하고 동의를 받은 뒤 진행합니다.」 |
| `no-extra-cost` | `추가 비용 없음`·`추가 비용 없이 보수` (단, `하자를 추가 비용 없이 보수`는 허용) | 「1년 하자 보수(이용약관 기준)」 |
| `absolute-block` | `완전 차단` | 「4면 2중 구성」 |
| `absolute-soundproof` | `확실한 방음` | 「더 나은 차음을 위해」 |
| `almost-none` | `거의 없음`·`거의 들리지 않` | 「들어오는 소리 줄임」·「소리를 줄이는 구조」 |
| `not-possible` | `불가합니다` | 「어렵습니다」 (이용약관 제07조 표현) |
| `hanhe-typo` | `수도권 한해` | 「수도권에 한해 무료」 |
| `one-day-finish` | `하루에 끝냅니다` | 「오전 반입으로 시작해 검수까지 진행합니다(규격·현장에 따라 1~2일)」 |
| `ladder-certain` | `사다리차는 들지 않`·`사다리차 없이 (바로) 옮깁/진행` (`(참고)` 있으면 허용) | 자가진단 결과에 「(참고)」 또는 기준 병기 |
| `date-promise` | `원하시는 날짜에 맞춰` | 「희망하시는 일정 알려 주시면 가능한 날짜 확인해서 안내드릴게요」 |
| `instant-reserve` | `바로 예약 확정` | 「계약금 입금 확인 후 예약이 확정됩니다」 |
| `banned-vent` | `환기` | 고객 노출 금지어 — 「공기 순환」·「공조」 |
| `banned-free` | `무상` | 고객 노출 금지어 — 「기본 포함」 등으로 |

### 검출 방식 메모

- 태그(HTML)를 걷어낸 **보이는 글자** 기준으로 검사해 `<b>기본 포함</b>6가지`, `기본 포함 <br> 6가지`, `&times;` 같은 표기도 잡습니다.
- `alt`·`content`·`aria-label`·`data-title`·`data-cap` 등 **태그 속성값**도 공개 문구로 보고 함께 검사합니다.
- HTML 주석(`<!-- ... -->`)은 검사하지 않습니다. 다만 `<script>`·`<style>` 안 코드와 `assets/configurator*.js`의 `//`·`/* */` 주석은 지우지 않으므로, 코드 주석 속 단어(현재 main 기준 `configurator*.js` 주석의 `45T`·`9T` 5건 · `quote-beta.html` CSS 주석의 `보강` 1건)는 확장 규칙에 잡힙니다. 공개 문구만 볼 때는 기본 그룹(`copy`)만 쓰거나 `--rule`로 좁힙니다.
- 숫자는 앞뒤 숫자 경계를 확인해 `1,340만`, `11,500×1,500`, `1,430,000` 같은 다른 금액/규격은 오탐하지 않습니다.
- 내장 허용 맥락: `같은 팀은 아닙니다`(부정문), `슬랫(라인타공)`·`라인타공(슬랫)`(용어 병기).

## 오탐 허용 설정

사례명·부정문 등 의도된 표현은 `--allow` 또는 설정 JSON으로 맥락째 허용합니다. 기본 자동 로드 파일은 `scripts/copy-guard.allow.json` 이고, 형식은 `scripts/copy-guard.allow.example.json` 을 복사해 씁니다.

```json
{
  "allow": [
    {"rule": "slat", "file": "index-beta.html", "context": "우드 슬랫 스터디", "reason": "현장 사례 고유 명칭"},
    {"rule": "same-team", "context": "같은 팀이 아닌", "reason": "부정문"}
  ],
  "allow_files": ["smartstore-preview.html", "blueprint.html"],
  "disable_rules": [],
  "exclude": ["quote-*.html"]
}
```

- `context` 는 정규식이며, 검출된 줄(속성값이면 그 값)에 걸리면 그 검출을 제외합니다. 제외 건수는 요약의 `허용 맥락 제외 N건`으로 보고됩니다.
- `file` 은 선택(생략하면 모든 파일). 글롭은 `*`·`**` 지원, `/` 없는 패턴은 파일명 기준.
- `allow_files` 는 파일을 통째로 검사 대상에서 뺍니다(내부 도구 `blueprint.html` 등 공개 문구가 아닌 파일). 현재 저장소의 `scripts/copy-guard.allow.json` 은 `blueprint.html` 한 건만 제외하고 규칙은 모두 켜 둔 상태입니다.

## 테스트

```bash
python3 scripts/test_check_copy_guard.py -v
```

15개 테스트(태그 분리·엔티티·속성값·주석·숫자 경계·내장/CLI/설정 허용·`--strict` 종료 코드·JSON·`--ref`·`--group strict`·`--path`)가 외부 의존성 없이 돕니다.

## CI 예시 (선택)

기존 워크플로가 없으니, 도입할 때는 새 문구가 섞인 PR만 막도록 바꾼 파일 범위에 `--strict` 를 거는 편이 안전합니다. 예:

```yaml
- run: python3 scripts/check-copy-guard.py --strict --rule included-six --rule slat --rule price-340 --rule price-430k --rule size-1500x1500
```

(현재 main 잔존 검출이 정리되기 전까지는 위처럼 규칙을 좁혀 거는 것을 권장합니다.)
