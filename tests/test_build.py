"""Small checks for the public template, the bound package, and package integrity."""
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


sync = module("sync_upstream")
validator = module("validate")


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="nmem-personal-tests-")
        cls.base = Path(cls.temporary.name)
        source = os.environ.get("NMEM_TEST_UPSTREAM")
        cls.source = Path(source) if source else None
        cls.output = sync.build(upstream_dir=cls.source, output_dir=cls.base / "first")

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_template_needs_explicit_flag_and_build_is_reproducible(self):
        with self.assertRaisesRegex(ValueError, "unbound template"):
            validator.validate(self.output)
        self.assertEqual(validator.validate(self.output, allow_template=True)["app_binding"], "template")
        second = sync.build(upstream_dir=self.source, output_dir=self.base / "second")
        self.assertEqual(
            (self.output / "build-receipt.json").read_bytes(),
            (second / "build-receipt.json").read_bytes(),
        )

    def test_bound_id_requires_private_output(self):
        # A synthetic ID tests format and containment. It is never an App connection.
        synthetic = "asdk_app_" + "0" * 32
        with self.assertRaisesRegex(ValueError, "inside ignored .private"):
            sync.build(upstream_dir=self.source, output_dir=self.base / "bound", app_id=synthetic)
        private_root = ROOT / ".private"
        private_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="test-bound-", dir=private_root) as temporary:
            bound = sync.build(upstream_dir=self.source, output_dir=Path(temporary) / "output", app_id=synthetic)
            self.assertEqual(validator.validate(bound)["app_binding"], "bound")
            app = json.loads((bound / ".app.json").read_text())
            self.assertEqual(list(app["apps"]), [json.loads((ROOT / "personal.json").read_text())["name"]])
            self.assertEqual(next(iter(app["apps"].values()))["id"], synthetic)

    def test_manifest_path_escape_and_file_change_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "escapes"):
            validator.contained(self.output, "../../AGENTS.md")
        skill = self.output / "skills" / "nowledge-mem" / "SKILL.md"
        before = skill.read_bytes()
        try:
            skill.write_bytes(before + b"\nUnexpected edit.\n")
            with self.assertRaisesRegex(ValueError, "build receipt"):
                validator.validate(self.output, allow_template=True)
        finally:
            skill.write_bytes(before)

    def test_chatgpt_skill_keeps_thread_sync_explicit(self):
        skill = (self.output / "skills" / "nowledge-mem" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("automatic sync after each", skill)
        self.assertIn("does not capture transcripts", skill)

    def test_one_package_serves_both_hosts(self):
        self.assertEqual(sync.CODEX_ONLY_SKILLS, validator.CODEX_ONLY_SKILLS)
        self.assertEqual(sync.CODEX_ONLY_PREFIX, validator.CODEX_ONLY_PREFIX)
        manifest = json.loads((self.output / ".codex-plugin" / "plugin.json").read_text())
        self.assertEqual(manifest["hooks"], "./hooks/hooks.json")
        self.assertNotIn("mcpServers", manifest)
        self.assertFalse((self.output / ".mcp.json").exists())
        self.assertTrue((self.output / "AGENTS.md").is_file())
        for name in sorted(sync.CODEX_SKILLS):
            parts = (self.output / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
            self.assertEqual(sync.CODEX_ONLY_PREFIX in parts[1], name in sync.CODEX_ONLY_SKILLS, name)
        upstream_hooks = self.source or ROOT / ".cache" / "upstream"
        if (upstream_hooks / "nowledge-mem-codex-plugin" / "hooks").is_dir():
            for path in (self.output / "hooks").iterdir():
                if path.is_file():
                    self.assertEqual(path.read_bytes(), (upstream_hooks / "nowledge-mem-codex-plugin" / "hooks" / path.name).read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
