# archive/legacy-20261230 — 2026-12-30 시스템 다이어트 1단계 보관함

기준: `main` `5506952` (PR #477 머지 직후 · 2026-12-30 22:46 KST) · 1-E 후속 `index-beta.html`은 `main` `4c95e02` 기준 추가 보관(2026-12-30)
근거: `deliverables/2026-12-30-system-diet-audit/DIET_AUDIT_TABLE.md` (12-30 22:36~22:45 실측)

삭제가 아니라 **이동**입니다. 원래 경로 구조를 그대로 유지했으므로 되돌리기는 아래 한 줄이면 됩니다.

```bash
git revert <이 PR 커밋 SHA>
# 또는 파일만 되돌릴 때
git mv archive/legacy-20261230/<경로> <원래 경로>
```

## 보관 파일 (12개 · 1,776,985 B · 31,837줄)

### 로드 0회 고아 에셋 (6개 · 778,842 B · 15,474줄)

전 HTML·JS·CSS·JSON·스크립트에서 `src=`/`href=`/동적 로드 참조 0건 확인 후 이동.
남은 언급은 주석·문서·과거 QA 스크립트뿐(런타임 로드 없음).

| 보관 경로 | 원래 경로 | B | 줄 | 메모 |
| --- | --- | ---: | ---: | --- |
| `assets/configurator.js` | `assets/configurator.js` | 662,289 | 13,065 | 12-28 #392 승격 후 정식은 `configurator-beta.js` 로드 |
| `assets/beo-character-v2.js` | `assets/beo-character-v2.js` | 70,155 | 1,496 | `beo-character-v3.js`가 사용 중 |
| `assets/lab-beta.js` | `assets/lab-beta.js` | 13,098 | 329 | 12-27 #327 `lab-beta.html` 스텁화 이후 사용처 0 |
| `assets/lab-beta.css` | `assets/lab-beta.css` | 21,381 | 429 | 〃 |
| `assets/beo-timetree.js` | `assets/beo-timetree.js` | 7,151 | 154 | admin·relocation-admin 모두 로드 0 |
| `assets/vendor/scrollama.min.js` | `assets/vendor/scrollama.min.js` | 4,768 | 1 | 사용처 0 (`assets/vendor/README.md` 기록만 남음) |

### `configurator-lab` 랩 묶음 (4개 · 464,469 B · 9,691줄)

유입 0 내부 검수 랩. 페이지는 이 3개 에셋만 로드했고, 페이지를 가리키는 링크는 어디에도 없습니다(robots.txt Disallow만).

| 보관 경로 | 원래 경로 | B | 줄 |
| --- | --- | ---: | ---: |
| `configurator-lab.html` | `configurator-lab.html` | 20,366 | 314 |
| `assets/configurator.css` | `assets/configurator.css` | 126,089 | 2,294 |
| `assets/configurator-lab.js` | `assets/configurator-lab.js` | 307,257 | 6,848 |
| `assets/configurator-lab.css` | `assets/configurator-lab.css` | 10,757 | 235 |

### `quote-beta.html` 구본 (1개 · 204,374 B · 3,532줄)

- 원본은 여기 `quote-beta.html`에 그대로 보관하고, 저장소 루트 `quote-beta.html`은 `quote.html`로 쿼리·해시를 넘기는 noindex 리다이렉트 스텁(약 1.6KB)으로 교체했습니다.
- `floorplan-beta.html:441` "빠른 견적" 링크 1줄을 `quote-beta.html` → `quote.html`로 교체했습니다.

### `index-beta.html` 구본 (1개 · 329,300 B · 3,140줄) — 1-E 후속

- 2026-12-26 정식 `index.html` 승격 이후 남아 있던 구 베타 홈 구본입니다(noindex 베타 페이지).
- 원본은 여기 `index-beta.html`에 그대로 보관하고, 저장소 루트 `index-beta.html`은 `index.html`로 쿼리·해시(`#products`·`#portfolio` 등)를 넘기는 noindex 리다이렉트 스텁(약 1.6KB)으로 교체했습니다.
- 내부 링크 2파일 4줄을 `index.html`로 교체: `beta.html` 3줄(로고·상단 내비·"홈 베타" 카드) · `floorplan-beta.html:440` "홈" 1줄.
- 가드 정합: `scripts/check-3d-guard.py`·`scripts/check-ui-regression-guard.py`의 `GALLERY_FILES`에서 `index-beta.html`을 제외(스텁이 되어 시공사례 그리드 검사 대상이 아님)하고 `scripts/3D-GUARD.md` 문구를 갱신했습니다.

## 이번 1단계에서 건드리지 않은 것

- `index-beta.html`: 1단계 당시 열린 PR #478·#476이 `index.html`·`index-beta.html`을 동시에 수정 중이라 충돌 방지를 위해 보류했고, 두 PR 머지 후 1-E 후속으로 archive·스텁화를 완료했습니다(위 항목).
- `assets/case-gallery.js`: 로드 0 확인됐으나 12-30 #469에서도 함께 수정된 파일이라 담당 확인 전까지 보류.
- `절대 유지` 20페이지·`configurator.html`/`configurator-beta.html`/`assets/configurator-beta.*`: 무접촉.
