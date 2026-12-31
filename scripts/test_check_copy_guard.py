#!/usr/bin/env python3
"""check-copy-guard.py 동작 테스트 (표준 unittest · 외부 의존성 없음).

실행:
    python3 scripts/test_check_copy_guard.py -v
    python3 -m unittest scripts/test_check_copy_guard.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "check-copy-guard.py")

spec = importlib.util.spec_from_file_location("check_copy_guard", SCRIPT)
guard = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = guard
spec.loader.exec_module(guard)


class GuardUnitTests(unittest.TestCase):
    def test_normalize_joins_text_split_by_tag_and_keeps_attrs(self):
        raw = '<li><b>기본 포함</b>6가지</li><meta content="사전 실측·보양">'
        visible, attrs = guard.normalize(raw)
        self.assertRegex(visible, r"기본\s*포함\s*6\s*가지")
        self.assertNotIn("사전 실측", visible)  # meta 태그는 안 보이지만
        self.assertTrue(any("사전 실측" in v for v, _ in attrs))  # 속성값으로 수집

    def test_normalize_comment_not_scanned(self):
        raw = "<!-- 기본 포함 6가지 --><p>본문</p>"
        visible, attrs = guard.normalize(raw)
        self.assertNotIn("기본 포함", visible)

    def test_entity_times_is_decoded(self):
        visible, _ = guard.normalize("<p>1,500&times;1,500</p>")
        self.assertIn("1,500×1,500", visible)

    def test_number_boundaries_avoid_false_positives(self):
        rule_340 = next(r for r in guard.COPY_RULES if r.id == "price-340")
        rule_size = next(r for r in guard.COPY_RULES if r.id == "size-1500x1500")
        rule_430 = next(r for r in guard.COPY_RULES if r.id == "price-430k")
        self.assertIsNone(rule_340.pattern.search("총 1,340만 원"))
        self.assertIsNotNone(rule_340.pattern.search("면적 340만 원대"))  # 앞이 숫자가 아니므로 잡힘
        self.assertIsNotNone(rule_340.pattern.search("340만원"))
        self.assertIsNotNone(rule_340.pattern.search("3,400,000원"))
        self.assertIsNone(rule_size.pattern.search("11,500×1,500"))
        self.assertIsNone(rule_size.pattern.search("1,500×1,5000"))
        for s in ("1,500×1,500", "1500 x 1500", "1,500 X 1,500"):
            self.assertIsNotNone(rule_size.pattern.search(s), s)
        self.assertIsNotNone(rule_430.pattern.search("430,000원"))
        self.assertIsNotNone(rule_430.pattern.search("430000"))
        self.assertIsNone(rule_430.pattern.search("1,430,000원"))

    def test_builtin_allow_contexts(self):
        cfg = guard.GuardConfig()
        same = next(r for r in guard.COPY_RULES if r.id == "same-team")
        slat = next(r for r in guard.COPY_RULES if r.id == "slat")
        self.assertTrue(guard.is_allowed(same, "index.html", "같은 팀은 아닙니다", cfg))
        self.assertFalse(guard.is_allowed(same, "index.html", "같은 팀이 맡습니다", cfg))
        self.assertTrue(guard.is_allowed(slat, "index.html", "슬랫(라인타공) 마감", cfg))
        self.assertTrue(guard.is_allowed(slat, "index.html", "라인타공(슬랫)", cfg))
        self.assertFalse(guard.is_allowed(slat, "index.html", "우드 슬랫 패널", cfg))

    def test_same_team_does_not_match_team_member(self):
        same = next(r for r in guard.COPY_RULES if r.id == "same-team")
        self.assertIsNone(same.pattern.search("같은 팀원끼리"))
        self.assertIsNotNone(same.pattern.search("같은 팀이 합니다"))

    def test_extended_rules_only_in_extended_group(self):
        copy_ids = {r.id for r in guard.select_rules("copy", None)}
        ext_ids = {r.id for r in guard.select_rules("extended", None)}
        strict_ids = {r.id for r in guard.select_rules("strict", None)}
        all_ids = {r.id for r in guard.select_rules("all", None)}
        self.assertNotIn("banned-thickness", copy_ids)
        self.assertIn("banned-thickness", ext_ids)
        self.assertIn("personal-phone", all_ids)
        self.assertEqual(len(all_ids), 17 + len(guard.STRICT_RULES))
        self.assertNotIn("absolute-block", ext_ids)
        self.assertIn("absolute-block", strict_ids)
        self.assertIn("no-later-charge", all_ids)


class GuardCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.write("index.html", "<p>기본 포함 6가지 · 같은 팀이 맡습니다</p>")
        self.write("clean.html", "<p>기본 포함 7가지 · 직영 시공팀</p>")
        self.write("admin.html", "<p>기본 포함 6가지</p>")
        self.write("llms.txt", "1,500×1,500 최소 규격")
        self.write("assets/configurator.js", "const s = '슬랫(라인타공) 마감';")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, SCRIPT, "--root", self.root, "--no-config", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_default_report_mode_exits_zero_with_findings(self):
        res = self.run_cli()
        self.assertEqual(res.returncode, 0)
        self.assertIn("검출 3건", res.stdout)  # included-six, same-team, size-1500x1500
        self.assertIn("[included-six]", res.stdout)
        self.assertNotIn("admin.html", res.stdout)  # 기본 제외

    def test_strict_exits_one_and_passes_on_clean_tree(self):
        res = self.run_cli("--strict")
        self.assertEqual(res.returncode, 1)
        # 허용 맥락으로 모두 제외하면 통과
        clean_root = tempfile.TemporaryDirectory()
        try:
            with open(os.path.join(clean_root.name, "index.html"), "w", encoding="utf-8") as fh:
                fh.write("<p>기본 포함 7가지</p>")
            res2 = subprocess.run(
                [sys.executable, SCRIPT, "--root", clean_root.name, "--no-config", "--strict"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(res2.returncode, 0)
            self.assertIn("검출 0건", res2.stdout)
        finally:
            clean_root.cleanup()

    def test_json_shape(self):
        res = self.run_cli("--json")
        data = json.loads(res.stdout)
        self.assertEqual(data["summary"]["findings"], 3)
        self.assertEqual(data["summary"]["files_scanned"], 4)  # admin.html 제외
        rules = [f["rule"] for f in data["findings"]]
        self.assertEqual(sorted(rules), ["included-six", "same-team", "size-1500x1500"])

    def test_rule_filter(self):
        res = self.run_cli("--json", "--rule", "same-team")
        data = json.loads(res.stdout)
        self.assertEqual([f["rule"] for f in data["findings"]], ["same-team"])

    def test_allow_flag_rules_exclude_allow_file_and_config(self):
        res = self.run_cli("--json", "--allow", "same-team:같은\\s*팀이\\s*맡", "--exclude", "llms.txt", "--allow-file", "index.html")
        data = json.loads(res.stdout)
        self.assertEqual(data["summary"]["findings"], 0)

        cfg_path = os.path.join(self.root, "guard.json")
        with open(cfg_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "disable_rules": ["same-team", "size-1500x1500"],
                    "allow": [{"rule": "included-six", "file": "index.html", "context": "6가지", "reason": "테스트"}],
                },
                fh,
                ensure_ascii=False,
            )
        res3 = subprocess.run(
            [sys.executable, SCRIPT, "--root", self.root, "--config", cfg_path, "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        data3 = json.loads(res3.stdout)
        self.assertEqual(data3["summary"]["findings"], 0)
        self.assertGreaterEqual(data3["summary"]["allowed_suppressed"], 1)

    def test_extended_group_catches_banned_thickness(self):
        phone = "-".join(("010", "5706", "5906"))
        self.write("blueprint.html", f"<p>외벽 마감 9T · 밀도 · {phone}</p>")
        res = self.run_cli("--group", "extended", "--json", "--rule", "banned-thickness", "--rule", "banned-density", "--rule", "personal-phone")
        data = json.loads(res.stdout)
        self.assertEqual(sorted(f["rule"] for f in data["findings"]), ["banned-density", "banned-thickness", "personal-phone"])

    def test_strict_group_and_path_option(self):
        self.write("offer-beta.html", "<p>완전 차단 · 견적서에 없는 비용을 나중에 붙이지 않습니다.</p>")
        self.write("care-admin.html", "<p>· 1년 사후 관리(추가 비용 없음)</p>")
        res = self.run_cli("--group", "strict", "--json")
        rules = [f["rule"] for f in json.loads(res.stdout)["findings"]]
        # care-admin.html 은 기본 제외(*-admin.html) → offer-beta 만
        self.assertEqual(rules, ["absolute-block", "no-later-charge"])
        res2 = self.run_cli("--group", "strict", "--json", "--path", "offer-beta.html", "--path", "care-admin.html")
        rules2 = sorted(f["rule"] for f in json.loads(res2.stdout)["findings"])
        self.assertEqual(rules2, ["absolute-block", "no-extra-cost", "no-later-charge"])
        res3 = self.run_cli("--group", "strict", "--strict", "--path", "offer-beta.html", "--rule", "no-later-charge")
        self.assertEqual(res3.returncode, 1)
        res4 = self.run_cli("--group", "strict", "--strict", "--path", "clean.html")
        self.assertEqual(res4.returncode, 0)

    def test_personal_phone_rule_detects_every_separator_form(self):
        parts = ("010", "5706", "5906")
        rule = next(r for r in guard.EXTENDED_RULES if r.id == "personal-phone")
        self.assertEqual(rule.term, "개인번호 " + "-".join(parts))
        for sep in ("-", ".", " ", ""):
            form = sep.join(parts)
            match = rule.pattern.search(form)
            self.assertIsNotNone(match, form)
            self.assertEqual(match.group(0), form)

    def test_guard_source_has_no_plain_personal_phone(self):
        phone = "-".join(("010", "5706", "5906"))
        with open(SCRIPT, encoding="utf-8") as fh:
            self.assertNotIn(phone, fh.read())

    def test_unknown_rule_is_usage_error(self):
        res = self.run_cli("--rule", "no-such-rule")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("알 수 없는 규칙", res.stderr)

    def test_git_ref_mode(self):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", "fixture"], cwd=self.root, check=True, env=env)
        # 작업 트리를 바꿔도 --ref HEAD 는 커밋 내용 기준
        self.write("index.html", "<p>기본 포함 7가지</p>")
        res = self.run_cli("--ref", "HEAD", "--json")
        data = json.loads(res.stdout)
        self.assertIn("included-six", [f["rule"] for f in data["findings"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
