#!/usr/bin/env python3
"""Validate one built plugin package against its receipt, the lock file, and the personal deltas."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_APP_ID = "asdk_app_REPLACE_WITH_REGISTERED_APP_ID"
APP_ID_RE = re.compile(r"asdk_app_[a-f0-9]{32}\Z")
# Mirrors sync_upstream.py. tests/test_build.py checks that both copies agree.
CODEX_ONLY_PREFIX = "[Codex only; needs the nmem CLI] "
CODEX_ONLY_SKILLS = {"distill-memory", "explore-graph", "search-memory", "status", "working-memory"}
CODEX_SKILLS = sorted(CODEX_ONLY_SKILLS | {"bridge", "save-thread"})
HOOK_EVENTS = {"SessionStart", "SubagentStart", "UserPromptSubmit", "Stop"} | {"PostToolUse", "SessionEnd"}
# Text that would tie the package to the publisher's hosted Cloud instead of the owner's App.
HOSTED_SERVICE_MARKERS = ["cloud.nowledge.co", "references the production MCP App", "Nowledge Mem Cloud", "`mem:write`", "automatic sync after each"]
PRIVACY_PATTERNS = {
    "GitHub credential": re.compile(r"gh[pousr]_[A-Za-z0-9]{25,}"),
    "Mem credential": re.compile(r"\bnmem_[A-Za-z0-9_-]{24,}\b"),
    "personal home path": re.compile(r"/Users/[A-Za-z][^/\s]+/"),
    "memory UUID": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def contained(package: Path, reference: str, *, file: bool = False) -> Path:
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("A file reference is not text.")
    pure = PurePosixPath(reference)
    target = (package / pure).resolve()
    if ".." in pure.parts or pure.is_absolute() or not target.is_relative_to(package.resolve()):
        raise ValueError("A file reference escapes its package.")
    if file and not target.is_file():
        raise ValueError("A file reference does not point to a file.")
    return target


def validate(output: Path, *, allow_template: bool = False, personal: dict | None = None) -> dict:
    output = output.resolve()
    receipt = read_json(output / "build-receipt.json")
    lock = read_json(ROOT / "upstream.lock.json")
    personal = personal or read_json(ROOT / "personal.json")
    if receipt.get("schema_version") != 1 or receipt.get("personal") != personal:
        raise ValueError("The build receipt schema or personal metadata is invalid.")
    if receipt["upstream"]["commit"] != lock["commit"]:
        raise ValueError("The package source differs from the lock file.")
    provenance = read_json(output / "upstream-provenance.json")
    if provenance != receipt["upstream"]:
        raise ValueError("The provenance file differs from the receipt.")

    actual = {}
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("Generated packages must not contain links.")
        if path.is_file() and path.name != "build-receipt.json":
            actual[path.relative_to(output).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != receipt["files"]:
        raise ValueError("Generated files do not match the build receipt.")

    manifest = read_json(output / ".codex-plugin" / "plugin.json")
    if manifest.get("name") != personal["name"] or manifest.get("version") != personal["version"]:
        raise ValueError("The manifest name or version is invalid.")
    if "mcpServers" in manifest or (output / ".mcp.json").exists():
        raise ValueError("The package must connect through its App, not direct MCP settings.")

    # Skills: every SKILL.md has a name header, every relative link stays inside the package,
    # the carried CLI skills name their host, and the maintenance overlay is present.
    skills = contained(output, manifest["skills"])
    if not skills.is_dir() or not (skills / "nmem-maintenance" / "SKILL.md").is_file():
        raise ValueError("The shared maintenance skill is missing.")
    for name in CODEX_SKILLS + ["nowledge-mem"]:
        if not (skills / name / "SKILL.md").is_file():
            raise ValueError("The package is missing the skill: " + name)
    for skill in skills.rglob("SKILL.md"):
        text = skill.read_text(encoding="utf-8")
        frontmatter = text.split("---", 2)
        if len(frontmatter) < 3 or not re.search(r"^name:\s*\S+", frontmatter[1], flags=re.MULTILINE):
            raise ValueError("A skill has no valid name header.")
        name = skill.parent.name
        if name in CODEX_ONLY_SKILLS:
            if CODEX_ONLY_PREFIX not in frontmatter[1] or CODEX_ONLY_PREFIX in frontmatter[2]:
                raise ValueError("A CLI skill does not name its host exactly once: " + name)
        elif CODEX_ONLY_PREFIX in text:
            raise ValueError("A host marker leaked into a skill that runs everywhere: " + name)
        for reference in re.findall(r"\]\(([^\s)]+)\)", text):
            if "://" in reference or reference.startswith(("#", "mailto:")):
                continue
            target = (skill.parent / reference.split("#", 1)[0]).resolve()
            if not target.is_relative_to(output) or not target.exists():
                raise ValueError("A skill link is outside its package or is missing.")
    cloud_skill = (skills / "nowledge-mem" / "SKILL.md").read_text(encoding="utf-8")
    if any(marker in cloud_skill for marker in HOSTED_SERVICE_MARKERS):
        raise ValueError("The ChatGPT skill still assumes the publisher's hosted service or automatic sync.")

    # Hooks: the Codex contract, every command anchored to the package root.
    hook_doc = read_json(contained(output, manifest["hooks"], file=True))
    events = set(hook_doc.get("hooks", {}))
    if not {"SessionStart", "SubagentStart", "UserPromptSubmit", "Stop"} <= events <= HOOK_EVENTS:
        raise ValueError("The lifecycle hook contract changed.")
    for groups in hook_doc["hooks"].values():
        for group in groups:
            for hook in group.get("hooks", []):
                if "PLUGIN_ROOT" not in hook.get("command", ""):
                    raise ValueError("A hook does not use the package root.")
    if not (output / "AGENTS.md").is_file():
        raise ValueError("The Codex guidance file is missing.")

    # App: exactly one Nowledge Mem reference; a real ID only inside .private/.
    app = read_json(contained(output, manifest["apps"], file=True))
    if set(app) != {"apps"} or set(app["apps"]) != {personal["name"]}:
        raise ValueError("The package must have one App reference keyed by the plugin name.")
    app_id = app["apps"][personal["name"]].get("id")
    state = "template" if app_id == TEMPLATE_APP_ID else "bound"
    if state == "template":
        if not allow_template:
            raise ValueError("This is an unbound template. Use --allow-template for template validation.")
    elif not isinstance(app_id, str) or not APP_ID_RE.fullmatch(app_id):
        raise ValueError("The App ID is not a registered ID format.")
    elif not output.is_relative_to((ROOT / ".private").resolve()):
        raise ValueError("A bound package must stay in ignored .private/ output.")
    if receipt.get("app_binding") != {"state": state, "app_id": app_id}:
        raise ValueError("The App binding does not match the receipt.")

    # Privacy: nothing in the package names a credential, a home path, or a memory.
    for relative, digest in actual.items():
        if relative == ".app.json" and state == "bound":
            continue
        text = (output / relative).read_text(encoding="utf-8", errors="replace")
        for label, pattern in PRIVACY_PATTERNS.items():
            if pattern.search(text):
                raise ValueError(f"{label} found in {relative}")
    return {"source_commit": lock["commit"], "app_binding": state, "files_checked": len(actual)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "plugin")
    parser.add_argument("--allow-template", action="store_true")
    args = parser.parse_args()
    try:
        result = validate(args.output, allow_template=args.allow_template)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Validation failed: {error}")
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
