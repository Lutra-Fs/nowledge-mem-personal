"""Small checks for public templates, private bindings, and package integrity."""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


builder = module("build")
validator = module("validate")


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="nmem-personal-tests-")
        cls.base = Path(cls.temporary.name)
        source = os.environ.get("NMEM_TEST_UPSTREAM")
        cls.source = Path(source) if source else None
        cls.output = builder.build(upstream_dir=cls.source, output_dir=cls.base / "first")

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_template_needs_explicit_flag_and_build_is_reproducible(self):
        with self.assertRaisesRegex(ValueError, "unbound template"):
            validator.validate(self.output)
        self.assertEqual(validator.validate(self.output, allow_template=True)["cloud_binding"], "template")
        second = builder.build(upstream_dir=self.source, output_dir=self.base / "second")
        self.assertEqual(
            (self.output / "build-receipt.json").read_bytes(),
            (second / "build-receipt.json").read_bytes(),
        )

    def test_bound_id_requires_private_output(self):
        # A synthetic ID tests format and containment. It is never an App connection.
        synthetic = "asdk_app_" + "0" * 32
        with self.assertRaisesRegex(ValueError, "inside ignored .private"):
            builder.build(upstream_dir=self.source, output_dir=self.base / "bound", app_id=synthetic)
        private_root = ROOT / ".private"
        private_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="test-bound-", dir=private_root) as temporary:
            bound = builder.build(upstream_dir=self.source, output_dir=Path(temporary) / "output", app_id="plugin_" + synthetic)
            self.assertEqual(validator.validate(bound)["cloud_binding"], "bound")
            app = json.loads((bound / "cloud" / ".app.json").read_text())
            self.assertEqual(app["apps"]["nowledge-mem"]["id"], synthetic)

    def test_manifest_path_escape_and_file_change_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "escapes"):
            validator.contained(self.output / "cloud", "../../AGENTS.md")
        skill = self.output / "cloud" / "skills" / "nowledge-mem" / "SKILL.md"
        before = skill.read_bytes()
        try:
            skill.write_bytes(before + b"\nUnexpected edit.\n")
            with self.assertRaisesRegex(ValueError, "build receipt"):
                validator.validate(self.output, allow_template=True)
        finally:
            skill.write_bytes(before)

    def test_cloud_skill_keeps_thread_sync_explicit(self):
        skill = (self.output / "cloud" / "skills" / "nowledge-mem" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("automatic sync after each", skill)
        self.assertIn("does not capture transcripts", skill)

    def test_cloud_package_carries_hooks_and_cli_skills_for_codex(self):
        self.assertEqual(builder.CODEX_ONLY_SKILLS, validator.CODEX_ONLY_SKILLS)
        self.assertEqual(builder.CODEX_ONLY_PREFIX, validator.CODEX_ONLY_PREFIX)
        cloud = self.output / "cloud"
        self.assertEqual(json.loads((cloud / ".codex-plugin" / "plugin.json").read_text())["hooks"], "./hooks/hooks.json")
        for path in (self.output / "local" / "hooks").iterdir():
            if path.is_file():
                self.assertEqual(path.read_bytes(), (cloud / "hooks" / path.name).read_bytes(), path.name)
        for name in sorted(builder.CARRIED_SKILLS):
            skill = (cloud / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            frontmatter = skill.split("---", 2)[1]
            if name in builder.CODEX_ONLY_SKILLS:
                self.assertIn(builder.CODEX_ONLY_PREFIX, frontmatter, name)
                self.assertNotIn(builder.CODEX_ONLY_PREFIX, skill.split("---", 2)[2], name)
            else:
                self.assertNotIn(builder.CODEX_ONLY_PREFIX, frontmatter, name)
        self.assertFalse((cloud / ".mcp.json").exists())


if __name__ == "__main__":
    unittest.main()
