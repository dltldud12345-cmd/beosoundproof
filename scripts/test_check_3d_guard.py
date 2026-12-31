#!/usr/bin/env python3
"""check-3d-guard.py 동작 테스트 (표준 unittest · 외부 의존성 없음).

실행:
    python3 scripts/test_check_3d_guard.py -v
    python3 -m unittest scripts/test_check_3d_guard.py
"""

from __future__ import annotations

import importlib.util
import io
import contextlib
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "check-3d-guard.py")

spec = importlib.util.spec_from_file_location("check_3d_guard", SCRIPT)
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


MAIN_LIKE_ZOOM = """
function applyZoomGesture(k){
  const inside = state.view === 'interior';
  if (inside){
    const baseFov = camFovBase;
    const cap = fovWideCap(baseFov);
    const span = Math.max(0, cap - baseFov);
    if (span > 0.5){
      const rHome = interiorMaxR();
      let t = Math.max(0, Math.min(1, (cam.fov - baseFov) / span));
      if (k > 1){
        let rest = k;
        if (t < 0.001 && cam.r < rHome - 0.005){
          const want = Math.min(rHome, cam.r * k);
          rest = k / Math.max(1e-4, want / cam.r);
          cam.r = camTarget.r = want;
        }
        if (rest > 1.002 && t < 0.995){
          cam.fov = camTarget.fov = baseFov + span * t;
          cam.r = camTarget.r = rHome * (1 - 0.22 * t);
        }
      }
      invalidate();
      return;
    }
  }
  cam.r = camTarget.r = clampR(cam.r * k);
  invalidate();
}
function clampR(r){
  if (state.view === 'interior'){
    const lim = maxInsideR(cam.theta, cam.phi, cam.tx, cam.ty, cam.tz);
    return Math.max(0.34, Math.min(lim * 1.75, r));
  }
  const v = viewSettings(state.view);
  return Math.max(v.r * 0.45, Math.min(maxOrbitR(v), r));
}
"""

FIXED_ZOOM = """
function applyZoomGesture(k){
  const inside = state.view === 'interior';
  if (inside){
    const rHome = interiorMaxR();
    if (k > 1){
      // 축소: 벽 바깥 경계까지 물러난다
      const outMax = Math.max(rHome * 2.6, maxInsideR(cam.theta, cam.phi, cam.tx, cam.ty, cam.tz) * 1.9);
      cam.r = camTarget.r = Math.min(outMax, cam.r * k);
    } else {
      cam.r = camTarget.r = Math.max(0.34, cam.r * k);
    }
    invalidate();
    return;
  }
  cam.r = camTarget.r = clampR(cam.r * k);
}
function clampR(r){
  if (state.view === 'interior'){
    const lim = maxInsideR(cam.theta, cam.phi, cam.tx, cam.ty, cam.tz);
    return Math.max(0.34, Math.min(lim * 1.75, r));
  }
  return r;
}
"""


class Guard3dUnitTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="3d-guard-test-")
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    # ── 1. Kelvin / Mood ────────────────────────────────────────────
    def test_kelvin_label_conflict_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const LIGHT = [",
            "  { v:'cob4000', label:'COB 매립등 4000K', sub:'2구 · 주백색', temp:4000 },",
            "];",
            "const LEDTEMP = [",
            "  { v:'4000', label:'주백색 4000K' },",
            "  { v:'6500', label:'주광색 6500K' }",
            "];",
        ]))
        findings, _ = guard.check_kelvin(self.root)
        got = by_rule(findings, "kelvin-mood-conflict")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].line, 2)

    def test_kelvin_dynamic_label_passes(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const LIGHT = [",
            "  { v:'cob4000', label:'COB 매립등', sub:'2구 · 주백색', temp:4000 },",
            "];",
            "const LEDTEMP = [ { v:'4000' }, { v:'6500' } ];",
            "const note = 'COB 매립등 2구를 주백색 4000K로 시공합니다.';",
        ]))
        findings, _ = guard.check_kelvin(self.root)
        self.assertEqual(by_rule(findings, "kelvin-mood-conflict"), [])

    def test_kelvin_no_mood_toggle_not_flagged(self):
        write(self.root, "assets/configurator-beta.js",
              "const LIGHT = [{ v:'cob4000', label:'COB 매립등 4000K' }];\n")
        findings, _ = guard.check_kelvin(self.root)
        self.assertEqual(by_rule(findings, "kelvin-mood-conflict"), [])

    def test_kelvin_comment_not_flagged(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const LEDTEMP = [ { v:'4000' }, { v:'6500' } ];",
            "/* label:'COB 매립등 4000K' 는 옛 표기임 */",
            "// 4000K 환한 낮 (뒤바뀐 메모)",
        ]))
        findings, _ = guard.check_kelvin(self.root)
        self.assertEqual(by_rule(findings, "kelvin-mood-conflict"), [])

    def test_kelvin_swap_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const LEDTEMP = [ { v:'4000' }, { v:'6500' } ];",
            "const a = '6500K 아늑한 밤 무드';",
            "const b = '4000K 환한 낮 무드';",
        ]))
        findings, _ = guard.check_kelvin(self.root)
        self.assertEqual(sorted(f.line for f in by_rule(findings, "kelvin-mood-conflict")), [2, 3])

    # ── 2. 내부 줌아웃 트랩 ──────────────────────────────────────────
    def test_interior_zoom_trap_detected(self):
        write(self.root, "assets/configurator-beta.js", MAIN_LIKE_ZOOM)
        findings, _ = guard.check_camera(self.root)
        got = by_rule(findings, "interior-zoom-trap")
        self.assertEqual(len(got), 1)
        self.assertIn("rHome", got[0].message)

    def test_interior_zoom_fixed_passes(self):
        write(self.root, "assets/configurator-beta.js", FIXED_ZOOM)
        findings, _ = guard.check_camera(self.root)
        self.assertEqual(by_rule(findings, "interior-zoom-trap"), [])

    def test_clamp_r_wall_limit_without_margin_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "function clampR(r){",
            "  if (state.view === 'interior'){",
            "    const lim = maxInsideR(cam.theta, cam.phi, cam.tx, cam.ty, cam.tz);",
            "    return Math.max(0.34, Math.min(lim, r));",
            "  }",
            "  return r;",
            "}",
        ]))
        findings, _ = guard.check_camera(self.root)
        got = by_rule(findings, "interior-zoom-trap")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].line, 2)

    def test_orbitcontrols_disabled_zoom_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const controls = new OrbitControls(camera, el);",
            "controls.enableZoom = false;",
        ]))
        findings, _ = guard.check_camera(self.root)
        self.assertEqual(len(by_rule(findings, "interior-zoom-trap")), 1)

    def test_orbitcontrols_tight_max_distance_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const controls = new OrbitControls(camera, el);",
            "controls.maxDistance = 1.8;",
            "controls.minDistance = 0.8;",
        ]))
        findings, _ = guard.check_camera(self.root)
        got = by_rule(findings, "interior-zoom-trap")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].line, 2)

    def test_orbitcontrols_locked_min_max_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "new OrbitControls(camera, el);",
            "controls.minDistance = 3.0;",
            "controls.maxDistance = 3.0;",
        ]))
        findings, _ = guard.check_camera(self.root)
        self.assertEqual(len(by_rule(findings, "interior-zoom-trap")), 1)

    def test_orbitcontrols_healthy_passes(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const controls = new OrbitControls(camera, el);",
            "controls.enableZoom = true;",
            "controls.minDistance = 0.6;",
            "controls.maxDistance = 9;",
        ]))
        findings, _ = guard.check_camera(self.root)
        self.assertEqual(by_rule(findings, "interior-zoom-trap"), [])

    # ── 3. 계약금 정액 상수 ─────────────────────────────────────────
    def test_deposit_constant_detected(self):
        write(self.root, "assets/configurator-beta.js", "\n".join([
            "const DEPOSIT_BY_MODEL = { ss: 1500000, s: 2000000, l: 2500000 };",
            "function dep(m){ return DEPOSIT_BY_MODEL[m]; }",
        ]))
        findings, _ = guard.check_deposit(self.root)
        got = by_rule(findings, "fixed-deposit-regression")
        self.assertGreaterEqual(len(got), 1)
        self.assertEqual(got[0].line, 1)

    def test_deposit_assignment_detected(self):
        write(self.root, "care-beta.html", "<script>var deposit = 2000000;</script>\n")
        findings, _ = guard.check_deposit(self.root)
        self.assertEqual(len(by_rule(findings, "fixed-deposit-regression")), 1)

    def test_deposit_model_map_detected(self):
        write(self.root, "admin.html", "const TABLE = { ss: 1,500,000, m: 2,500,000 };\n")
        # ss: 1 은 숫자 1 — 금액 1,500,000 만 있는 m 이 매칭되도록 패턴 확인용
        write(self.root, "admin.html", "const TABLE = { ss: 1500000, s: 2000000 };\n")
        findings, _ = guard.check_deposit(self.root)
        self.assertEqual(len(by_rule(findings, "fixed-deposit-regression")), 1)

    def test_deposit_clean_and_prose_sample_pass(self):
        write(self.root, "assets/beo-pay-math.js",
              "function depositOf(base){ return Math.floor(base/2); }\n")
        write(self.root, "care-beta.html",
              "var memo = '합계 5,320,000 · 계약금 2,000,000';\n// 폐지: DEPOSIT_BY_MODEL\n")
        findings, _ = guard.check_deposit(self.root)
        self.assertEqual(by_rule(findings, "fixed-deposit-regression"), [])

    # ── 4. 모바일 갤러리 sizes / warm ───────────────────────────────
    def test_mobile_gallery_main_like_regression_detected(self):
        bad_img = ('<img src="a-700.webp" sizes="(max-width:1023px) 82vw, (max-width:1300px) 31vw, 400px" '
                   'width="1000" height="750" loading="lazy">')
        write(self.root, "index.html", "\n".join([
            bad_img,
            "<script>",
            "function warmGalleryImages(){",
            "  if (galleryWarm) return;",
            "  galleryWarm = true;",
            "}",
            "</script>",
        ]))
        write(self.root, "index-beta.html", "<p>clean</p>\n")
        findings, _ = guard.check_mobile_gallery(self.root)
        got = by_rule(findings, "mobile-gallery-sizes")
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0].line, 1)
        self.assertEqual(got[1].line, 3)

    def test_mobile_gallery_pr478_like_passes(self):
        good_img = ('<img src="a-700.webp" sizes="(max-width:640px) calc(50vw - 21px), '
                    '(max-width:768px) calc(50vw - 35px), (max-width:1023px) 42vw, '
                    '(max-width:1300px) 31vw, 400px" width="1000" height="750" loading="lazy">')
        write(self.root, "index.html",
              good_img + "\n<script>\nfunction warmGalleryImages(){\n  if (gGridMQ.matches) return;\n}\n</script>\n")
        write(self.root, "index-beta.html",
              good_img + "\n<script>\nfunction warmGalleryImages(){\n  if (gGridMQ.matches) return;\n}\n</script>\n")
        findings, _ = guard.check_mobile_gallery(self.root)
        self.assertEqual(by_rule(findings, "mobile-gallery-sizes"), [])

    # ── 5. 블랙리스트 이미지 ID ─────────────────────────────────────
    def test_blacklist_id_detected_in_html_and_js(self):
        write(self.root, "index.html", '<img src="assets/IMG_9728.webp" alt="">\n')
        write(self.root, "assets/app.js", "const banned = ['img_9604.jpg'];\n")
        write(self.root, "manifest.json", '{"icons":[{"src":"IMG_9415.png"}]}\n')
        findings, _ = guard.check_blacklist(self.root)
        got = by_rule(findings, "blacklist-image-id")
        self.assertEqual(sorted(f.path for f in got),
                         ["assets/app.js", "index.html", "manifest.json"])

    def test_blacklist_clean_and_scripts_ignored(self):
        write(self.root, "index.html", '<img src="assets/IMG_9001.webp" alt="">\n')
        write(self.root, "scripts/check-3d-guard.py", "BLACKLIST = ('IMG_9728',)\n")
        findings, _ = guard.check_blacklist(self.root)
        self.assertEqual(by_rule(findings, "blacklist-image-id"), [])

    # ── 6. 공개 PII · 토큰 ─────────────────────────────────────────
    def test_pii_raw_care_token_detected(self):
        write(self.root, "care-beta.html",
              '<a href="care-beta.html?token=9f8e7d6c5b4a39281706f5e4d3c2b1a0">열기</a>\n')
        findings, _ = guard.check_pii(self.root)
        got = by_rule(findings, "pii-secret-leak")
        self.assertEqual(len(got), 1)
        self.assertNotIn("9f8e7d6c5b4a3928", got[0].evidence)

    def test_pii_unmasked_phone_detected_in_public_html_only(self):
        write(self.root, "care-beta.html", '<p>담당 010-9876-5432</p>\n')
        write(self.root, "admin.html", '<p>고객 010-5555-6666</p>\n')
        findings, _ = guard.check_pii(self.root)
        got = by_rule(findings, "pii-secret-leak")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].path, "care-beta.html")
        self.assertIn("010-****-5432", got[0].message)
        self.assertNotIn("9876", got[0].evidence)

    def test_pii_business_phone_and_placeholders_pass(self):
        write(self.root, "configurator.html",
              '<a href="tel:01030015906">010-3001-5906</a>\n'
              '<input placeholder="010-0000-0000">\n'
              '<p>예시 010-1234-5678</p>\n')
        findings, _ = guard.check_pii(self.root)
        self.assertEqual(by_rule(findings, "pii-secret-leak"), [])

    def test_pii_artifact_folder_with_phone_detected(self):
        # 2026-12-31 감사: deliverables/ 28파일이 HTTP 200 으로 공개돼 있던 유출 경로
        write(self.root, "deliverables/qa/report.md", "고객 010-3415-1111\n")
        write(self.root, "deliverables/qa/header.png", "PNG")
        findings, _ = guard.check_pii(self.root)
        got = by_rule(findings, "pii-secret-leak")
        self.assertEqual(sorted(f.path for f in got), ["deliverables/", "deliverables/qa/report.md"])
        self.assertTrue(all("3415" not in f.evidence for f in got))
        phone = [f for f in got if f.path.endswith("report.md")][0]
        self.assertIn("010-****-1111", phone.message)

    def test_pii_artifact_folder_absent_passes(self):
        write(self.root, "index.html", "<p>clean</p>\n")
        findings, _ = guard.check_pii(self.root)
        self.assertEqual(by_rule(findings, "pii-secret-leak"), [])

    # ── CLI / 종료 코드 ────────────────────────────────────────────
    def _run(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = guard.main(argv)
        return code, buf.getvalue()

    def test_cli_report_strict_strict_all_exit_codes(self):
        write(self.root, "assets/configurator-beta.js", MAIN_LIKE_ZOOM)
        # 대기 경고만 있음 → report 0 · strict 0 · strict-all 1
        self.assertEqual(self._run(["--root", self.root])[0], 0)
        self.assertEqual(self._run(["--root", self.root, "--report"])[0], 0)
        self.assertEqual(self._run(["--root", self.root, "--strict"])[0], 0)
        self.assertEqual(self._run(["--root", self.root, "--strict-all"])[0], 1)
        # 하드 블로커 추가 → strict 1
        write(self.root, "index.html", '<img src="assets/IMG_9728.webp">\n')
        self.assertEqual(self._run(["--root", self.root, "--strict"])[0], 1)
        self.assertEqual(self._run(["--root", self.root, "--report"])[0], 0)

    def test_cli_json_output_shape(self):
        write(self.root, "assets/configurator-beta.js", MAIN_LIKE_ZOOM)
        write(self.root, "index.html", "<p>clean</p>\n")
        write(self.root, "index-beta.html", "<p>clean</p>\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = guard.main(["--root", self.root, "--json", "--strict"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["mode"], "strict")
        self.assertEqual(data["hard_count"], 0)
        self.assertEqual(data["pending_count"], 1)
        self.assertEqual(data["findings"][0]["gate"], "pending")

    def test_cli_rejects_conflicting_modes(self):
        code, _ = self._run(["--root", self.root, "--strict", "--strict-all"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
