#!/usr/bin/env python3
"""check-pr-integrity.py 동작 테스트 (표준 unittest · node 는 PATH 또는 NODE 환경변수).

실행:
    python3 scripts/test_check_pr_integrity.py -v
    NODE=/path/to/node python3 scripts/test_check_pr_integrity.py -v
    python3 -m unittest scripts/test_check_pr_integrity.py

node 가 없으면 JS 구문 검사 테스트는 건너뛰고(--only html · 사용법 테스트는 그대로 실행),
node 가 있으면 전부 실행한다.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "check-pr-integrity.py")

spec = importlib.util.spec_from_file_location("check_pr_integrity", SCRIPT)
assert spec and spec.loader
integrity = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = integrity
spec.loader.exec_module(integrity)

NODE = os.environ.get("NODE") or shutil.which("node")
needs_node = unittest.skipUnless(NODE, "node 가 없어 JS 구문 검사 테스트를 건너뜁니다")

FILLER = "<!-- " + ("x" * 1100) + " -->"


def make_page(title: str, body: str = "") -> str:
    head = "<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
    head += f"<title>{title}</title></head><body>"
    return head + body + FILLER + "</body></html>"


class PrIntegrityTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        os.makedirs(os.path.join(self.root, "assets"), exist_ok=True)
        for name in integrity.CORE_PUBLIC_PAGES:
            self.write(name, make_page(f"{name} · 베오방음"))
        self.write("care-admin.html", make_page("고객 케어 · 베오방음 관리자"))
        self.write("googlecbdaa95ba3528ebf.html", "google-site-verification: abc")
        self.write("navera51fea554b6923b0db3e91e2086ceb2f.html", "naver-site-verification: abc")
        self.write("assets/app.js", "var a = 1;\nconsole.log(a);\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read(self, rel: str) -> str:
        with open(os.path.join(self.root, rel), "r", encoding="utf-8") as fh:
            return fh.read()

    def run_cli(self, *extra: str):
        cmd = [sys.executable, SCRIPT, "--root", self.root, "--json", *extra]
        if NODE and "--node" not in extra:
            cmd += ["--node", NODE]
        return subprocess.run(cmd, capture_output=True, text=True)

    def run_ok(self, *extra: str):
        res = self.run_cli(*extra)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["ok"])
        return data

    # ── 기준선 ──────────────────────────────────────────────────────────

    @needs_node
    def test_baseline_fixture_passes(self):
        data = self.run_ok()
        self.assertEqual(data["js"]["checked"], 1)  # assets/app.js
        self.assertEqual(data["js"]["failed"], 0)
        self.assertEqual(data["html"]["failed"], 0)
        self.assertEqual(data["html"]["customer_name_hits"], 0)

    # ── JS 구문 (node --check) ─────────────────────────────────────────

    @needs_node
    def test_inline_script_syntax_error_reports_html_line(self):
        html = make_page(
            "베오방음",
            "<script>\nvar ok = 1;\nvar broken = ;\n</script>",
        )
        self.write("index.html", html)
        expected_line = html.count("\n", 0, html.index("var broken")) + 1
        res = self.run_cli("--only", "js")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertFalse(data["ok"])
        self.assertEqual(data["js"]["failed"], 1)
        finding = data["js"]["failures"][0]
        self.assertEqual(finding["path"], "index.html")
        self.assertEqual(finding["line"], expected_line)
        self.assertIn("SyntaxError", finding["message"])

    @needs_node
    def test_module_inline_script_passes(self):
        html = make_page(
            "베오방음",
            "<script type='module'>const a = 1; export default a;</script>"
            "<script>document.title = 'ok';</script>",
        )
        self.write("index.html", html)
        data = self.run_ok("--only", "js")
        self.assertEqual(data["js"]["checked"], 3)  # 인라인 2 + assets/app.js 1
        self.assertEqual(data["js"]["failed"], 0)

    @needs_node
    def test_jsonld_and_json_scripts_are_skipped(self):
        html = make_page(
            "베오방음",
            "<script type='application/ld+json'>{not valid json</script>"
            "<script type=\"application/json\">{not valid json</script>",
        )
        self.write("index.html", html)
        data = self.run_ok("--only", "js")
        self.assertEqual(data["js"]["skipped_json"], 2)

    @needs_node
    def test_external_script_is_skipped(self):
        html = make_page("베오방음", "<script src='assets/app.js'></script><script src=\"x.js\"></script>")
        self.write("index.html", html)
        data = self.run_ok("--only", "js")
        self.assertEqual(data["js"]["skipped_external"], 2)
        self.assertEqual(data["js"]["checked"], 1)

    @needs_node
    def test_asset_syntax_error_fails(self):
        self.write("assets/broken.js", "function () {\n")
        res = self.run_cli("--only", "js")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertEqual(data["js"]["failed"], 1)
        finding = data["js"]["failures"][0]
        self.assertEqual(finding["path"], "assets/broken.js")
        self.assertIn("SyntaxError", finding["message"])

    @needs_node
    def test_asset_minified_esm_passes(self):
        # 한 줄로 압축된 ESM — 끝의 export{...} 때문에 CommonJS 검사가 실패하고 module 로 통과해야 한다.
        self.write("assets/three.module.min.js", "const a=1;export default a;export{a};")
        data = self.run_ok("--only", "js")
        self.assertEqual(data["js"]["failed"], 0)

    # ── HTML 기본 무결성 ────────────────────────────────────────────────

    def test_missing_title_fails(self):
        self.write("offer-beta.html", "<!doctype html><html><head></head><body>" + FILLER + "</body></html>")
        res = self.run_cli("--only", "html")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        paths = [f["path"] for f in data["html"]["failures"]]
        self.assertEqual(paths, ["offer-beta.html"])
        self.assertIn("<title>", data["html"]["failures"][0]["message"])

    def test_empty_title_fails(self):
        self.write("clinic.html", make_page(""))
        res = self.run_cli("--only", "html")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertEqual([f["path"] for f in data["html"]["failures"]], ["clinic.html"])

    def test_tiny_core_page_fails(self):
        self.write("beta.html", "<!doctype html><title>작음</title>")
        res = self.run_cli("--only", "html")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertEqual([f["path"] for f in data["html"]["failures"]], ["beta.html"])
        self.assertIn("비어 있습니다", data["html"]["failures"][0]["message"])

    def test_missing_core_page_fails(self):
        os.remove(os.path.join(self.root, "terms.html"))
        res = self.run_cli("--only", "html")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertEqual([f["path"] for f in data["html"]["failures"]], ["terms.html"])
        self.assertIn("없습니다", data["html"]["failures"][0]["message"])

    def test_forbidden_name_in_customer_page_fails_with_line(self):
        html = make_page("고객 전용 안내 · 베오방음", "<p>담당 고객</p>\n<p>김민수 고객님</p>")
        self.write("care-beta.html", html)
        res = self.run_cli("--only", "html")
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        self.assertEqual(data["html"]["failed"], 1)
        finding = data["html"]["failures"][0]
        self.assertEqual(finding["path"], "care-beta.html")
        self.assertIn("김민수", finding["message"])
        expected_line = html.count("\n", 0, html.index("김민수 고객님")) + 1
        self.assertEqual(finding["line"], expected_line)

    def test_forbidden_name_in_non_customer_page_is_allowed(self):
        # 공개 견적 폼의 placeholder "예: 김민수" 는 정상 — 고객 페이지(4종)만 검사한다.
        self.write("quote.html", make_page("견적 · 베오방음", '<input placeholder="예: 김민수">'))
        data = self.run_ok("--only", "html")
        self.assertEqual(data["html"]["customer_name_hits"], 0)

    def test_verification_files_may_omit_title(self):
        data = self.run_ok("--only", "html")
        self.assertEqual(data["html"]["allow_no_title"], 2)
        self.assertEqual(data["html"]["failed"], 0)

    # ── 사용법 · 환경 오류 ──────────────────────────────────────────────

    def test_only_html_does_not_require_node(self):
        res = self.run_cli("--only", "html", "--node", "/nonexistent/node")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_missing_node_is_usage_error(self):
        res = self.run_cli("--only", "js", "--node", "/nonexistent/node")
        self.assertEqual(res.returncode, 2)
        self.assertIn("node", res.stderr)

    def test_missing_root_is_usage_error(self):
        res = subprocess.run(
            [sys.executable, SCRIPT, "--root", os.path.join(self.root, "no-such-dir")],
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
