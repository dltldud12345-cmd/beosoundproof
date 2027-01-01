#!/usr/bin/env python3
"""check-ui-regression-guard.py 동작 테스트 (표준 unittest · 외부 의존성 없음).

실행:
    python3 scripts/test_check_ui_regression_guard.py -v
    python3 -m unittest scripts/test_check_ui_regression_guard.py
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "check-ui-regression-guard.py")

spec = importlib.util.spec_from_file_location("check_ui_regression_guard", SCRIPT)
guard = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = guard
spec.loader.exec_module(guard)


def write(root: str, rel: str, content: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def by_rule(findings, rule):
    return [f for f in findings if f.rule == rule]


class UiGuardUnitTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="ui-guard-test-")
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    # ── 1. 조명·색온도 ──────────────────────────────────────────────
    def test_kelvin_mood_conflict_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "/* 매립등은 주백색 4000K 고정 */",
            "const html = `<span>4000K 아늑한 밤</span><span>6500K 환한 낮</span>`;",
            "const note = 'COB 매립등 2구를 주백색 4000K로 시공합니다.';",
        ]))
        findings, _ = guard.check_lighting(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "lighting-kelvin-mood")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].line, 2)
        self.assertEqual(got[0].lines, [2])

    def test_kelvin_clean_label_passes(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "/* 매립등은 주백색 4000K 고정 */",
            "const html = `<span>주백색 4000K</span><span>주광색 6500K</span>`;",
            "const note = 'COB 매립등 2구를 주백색 4000K로 시공합니다.';",
        ]))
        findings, _ = guard.check_lighting(self.root, set(guard.RULE_IDS))
        self.assertEqual([f for f in findings if f.rule == "lighting-kelvin-mood"], [])

    def test_kelvin_swap_detected(self):
        write(self.root, "options.html", "<p>6500K 따뜻한 밤 무드</p>\n<p>4000K 환한 낮 무드</p>")
        findings, _ = guard.check_lighting(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "lighting-kelvin-mood")
        # 6500K↔따뜻/밤, 4000K↔환한 낮 두 줄 모두
        self.assertEqual([f.line for f in got], [1, 2])

    def test_bulb_count_mismatch_detected(self):
        write(self.root, "assets/configurator-beta.js",
              "showToast('조명 2구 모두 켬 — 중앙등 + COB 2구');\n")
        findings, _ = guard.check_lighting(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "lighting-bulb-count")
        self.assertEqual(len(got), 1)
        self.assertIn("3구", got[0].message)

    def test_bulb_count_two_switches_is_not_flagged(self):
        write(self.root, "assets/configurator-beta.js",
              "const d = `두 스위치 모두 켜짐 — 중앙등 1구 + COB 2구`;\n")
        findings, _ = guard.check_lighting(self.root, set(guard.RULE_IDS))
        self.assertEqual(by_rule(findings, "lighting-bulb-count"), [])

    # ── 2. 토스트 ──────────────────────────────────────────────────
    def test_duplicate_option_toast_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "if (group === 'lampMode'){",
            "  showToast(value === 'all' ? '조명 2구 모두 켬 — 중앙등 + COB 2구' : '중앙등 스위치만 켬');",
            "}",
            "showToast(value === 'off' ? '01 스탠다드 적용' : '03 시그니처 적용');",
        ]))
        findings, _ = guard.check_toasts(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "toast-duplicate")
        self.assertEqual([f.line for f in got], [2, 4])

    def test_guard_toasts_are_not_flagged(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "if (group === 'lampMode'){",
            "  if (lowCeilOn() && value !== 'center'){ showToast(LOW_CEIL_MSG); return; }",
            "  applyLampMode({ animate: true });",
            "  return;",
            "}",
            "showToast('3면 레일등은 짧은 변 2,000mm 이상부터 선택할 수 있습니다.');",
            "showToast('저층 공간(외고 1,850㎜ 이하)은 원형 직부등 1구 고정 — 레일등 ㄷ자는 선택할 수 없습니다.');",
        ]))
        findings, _ = guard.check_toasts(self.root, set(guard.RULE_IDS))
        self.assertEqual(by_rule(findings, "toast-duplicate"), [])

    def test_toast_top_overlap_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "function placeToast(t){",
            "  const st = document.getElementById('stage');",
            "  const r = st.getBoundingClientRect();",
            "  const h = t.offsetHeight || 34;",
            "  const top = Math.max(8, Math.min(window.innerHeight - h - 8, r.top + 14));",
            "  t.style.top = Math.round(top) + 'px';",
            "}",
        ]))
        findings, _ = guard.check_toasts(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "toast-overlap")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].line, 5)

    def test_toast_safe_position_passes(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "function placeToast(t){",
            "  const st = document.getElementById('stage');",
            "  const r = st.getBoundingClientRect();",
            "  const h = t.offsetHeight || 34;",
            "  const dock = st.querySelector('.stage-dock');",
            "  const dockTop = dock ? dock.getBoundingClientRect().top : (r.bottom - 58);",
            "  const fs = document.getElementById('fsToggle');",
            "  const fsR = (fs && fs.getClientRects().length) ? fs.getBoundingClientRect() : null;",
            "  const topSafe = Math.max(r.top + 8, fsR ? fsR.bottom + 8 : r.top + 8);",
            "  let top = Math.round(dockTop - 8 - h);",
            "  if (top < topSafe) top = Math.round(Math.min(r.bottom - h - 8, topSafe));",
            "  if (top < r.top + 4) top = Math.round(r.top + 4);",
            "  t.style.top = top + 'px';",
            "}",
        ]))
        findings, _ = guard.check_toasts(self.root, set(guard.RULE_IDS))
        self.assertEqual(by_rule(findings, "toast-overlap"), [])

    # ── 3. 구정본 문구·수식 ────────────────────────────────────────
    def test_legacy_deposit_fixed_table_detected(self):
        write(self.root, "checkout.html", "\n".join([
            "const DEPOSIT_BY_MODEL = { ss: 1500000, db: 2500000 };",
            "<p>규격별 정액 150만 원</p>",
            "<!-- 정액(150/200/250만) 폐지 — 기본 트림 50% -->",
            "<p>계약금 2,000,000원 (계약서 기록값)</p>",
        ]))
        findings, _, _ = guard.check_legacy(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "legacy-deposit")
        self.assertEqual([f.line for f in got], [1, 2])

    def test_legacy_inner_height_detected(self):
        write(self.root, "care-beta.html", "\n".join([
            "<p>내경 1,080 × 1,780 × 2,300 mm</p>",
            "<p>내경 1,080 × 1,780 × 약 1,533 mm</p>",
            "/* 구 내경 높이 2,350 고정값 폐지 */",
        ]))
        findings, _, _ = guard.check_legacy(self.root, set(guard.RULE_IDS))
        got = by_rule(findings, "legacy-inner-height")
        self.assertEqual([f.line for f in got], [1])

    def test_legacy_slat_and_name_with_allows(self):
        write(self.root, "quote.html", "\n".join([
            "<p>슬랫 옵션</p>",
            "<p>라인타공(슬랫) 시공</p>",
            "<p>담당: 김민수</p>",
            '<input id="name" placeholder="예: 김민수">',
        ]))
        findings, _, stats = guard.check_legacy(self.root, set(guard.RULE_IDS))
        self.assertEqual([f.line for f in by_rule(findings, "legacy-slat")], [1])
        self.assertEqual([f.line for f in by_rule(findings, "legacy-name")], [3])
        self.assertEqual(stats["placeholder_names_allowed"], 1)

    # ── 4. 시공사례 세로 그리드 (모바일·태블릿) ───────────────────────
    def _gallery_fixture(self, *, grid_rule=True, page_rule=True) -> str:
        css_grid = "    .gallery{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}\n" if grid_rule else ""
        page = "function casesPageSize(){ return gMQ.matches ? 10 : 9; }" if page_rule else "function casesPageSize(){ return 9; }"
        return "\n".join([
            "<style>",
            "@media (max-width:1023px){",
            "    .gallery{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}",
            "}",
            "@media (max-width:768px){",
            css_grid + "    .gallery .pcard{aspect-ratio:4/5}",
            "}",
            "</style>",
            "<script>",
            "var gMQ = window.matchMedia('(max-width:1023px)');",
            page,
            "</script>",
        ])

    def test_mobile_gallery_ok_passes(self):
        write(self.root, "index.html", self._gallery_fixture())
        findings, n = guard.check_mobile_gallery(self.root)
        self.assertEqual(n, 1)
        self.assertEqual(findings, [])

    def test_mobile_gallery_regression_detected(self):
        write(self.root, "index.html", self._gallery_fixture(grid_rule=False, page_rule=False))
        findings, _ = guard.check_mobile_gallery(self.root)
        msgs = [f.message for f in findings]
        self.assertTrue(any("2열 그리드" in m for m in msgs))
        self.assertTrue(any("casesPageSize" in m for m in msgs))

    def test_mobile_gallery_swipe_forced_back_detected(self):
        html = self._gallery_fixture().replace(
            "@media (max-width:768px){",
            "@media (max-width:768px){\n    .gallery{display:flex;overflow-x:auto;scroll-snap-type:x mandatory}",
        )
        write(self.root, "index.html", html)
        findings, _ = guard.check_mobile_gallery(self.root)
        self.assertTrue(any("가로 스와이프" in f.message for f in findings))

    def test_tablet_gallery_swipe_css_detected(self):
        html = self._gallery_fixture().replace(
            "@media (max-width:1023px){",
            "@media (max-width:1023px){\n    .gallery{display:flex;overflow-x:auto;scroll-snap-type:x mandatory}",
        )
        write(self.root, "index.html", html)
        findings, _ = guard.check_mobile_gallery(self.root)
        self.assertTrue(any("≤1023px .gallery 에 가로 스와이프" in f.message for f in findings))

    def test_gallery_swiper_reintroduced_detected(self):
        html = self._gallery_fixture().replace(
            "</script>",
            "var gallerySwiper = null; function initGallerySwiper(){ gallerySwiper = new window.Swiper(el, {}); }\n</script>",
        ).replace("<style>", "<style>\n  .gallery-swiper{position:relative}")
        write(self.root, "index.html", html)
        findings, _ = guard.check_mobile_gallery(self.root)
        msgs = [f.message for f in findings]
        self.assertTrue(any("index.html 에 시공사례 Swiper 잔존" in m for m in msgs))
        self.assertTrue(any("gallerySwiper" in m for m in msgs))

    # ── 5. CLI 모드/종료 코드 ──────────────────────────────────────
    def _repo_with_one_finding(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "/* 매립등은 주백색 4000K 고정 */",
            "const html = '6500K 환한 낮';",
        ]))

    def test_warn_only_exit_0_and_strict_exit_1(self):
        self._repo_with_one_finding()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc_warn = guard.main(["--root", self.root])
        self.assertEqual(rc_warn, 0)
        self.assertIn("RESULT: WARN", buf.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            rc_strict = guard.main(["--root", self.root, "--strict"])
        self.assertEqual(rc_strict, 1)
        with contextlib.redirect_stderr(io.StringIO()):
            rc_both = guard.main(["--root", self.root, "--strict", "--warn-only"])
        self.assertEqual(rc_both, 2)

    def test_clean_repo_strict_exit_0_and_json(self):
        write(self.root, "assets/configurator-beta.js", "const a = '주백색 4000K';\n")
        write(self.root, "index.html", self._gallery_fixture())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = guard.main(["--root", self.root, "--strict", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["ok"])
        self.assertEqual(data["mode"], "strict")
        self.assertEqual(data["findings_count"], 0)

    def test_unknown_only_rule_exit_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            rc = guard.main(["--root", self.root, "--only", "nope"])
        self.assertEqual(rc, 2)

    def test_list_rules_has_nine_rules(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = guard.main(["--list-rules"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(buf.getvalue().strip().splitlines()), 9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
