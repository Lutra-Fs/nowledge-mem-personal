#!/usr/bin/env python3
"""Build the one plugin package from the locked upstream revision and the personal overlay.

Layout of the output directory:
  .codex-plugin/plugin.json  name, version, App reference, skills, hooks
  .app.json                  the registered self-hosted App, keyed by the plugin name
  hooks/                     from the upstream Codex plugin
  AGENTS.md, docs/           from the upstream Codex plugin
  skills/                    upstream Codex skills + upstream OpenAI skill + overlay/
  NOTICE.md, PERSONAL-LICENSE, upstream-provenance.json, build-receipt.json
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_APP_ID = "asdk_app_REPLACE_WITH_REGISTERED_APP_ID"
PUBLIC_OUTPUT = ROOT / "plugin"
PRIVATE_OUTPUT = ROOT / ".private" / "plugin"

# Upstream paths. The Codex plugin supplies hooks, AGENTS.md and the CLI skills;
# the OpenAI plugin supplies the one ChatGPT-facing skill and the App manifest.
LOCK = json.loads((ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
CODEX_PATH = LOCK["packages"]["codex"]["path"]
OPENAI_PATH = LOCK["packages"]["openai"]["path"]

# ChatGPT has no nmem CLI. These skills would otherwise fire on every session or
# retrieval there; their descriptions name the host that can run them.
CODEX_ONLY_PREFIX = "[Codex only; needs the nmem CLI] "
CODEX_ONLY_SKILLS = {"distill-memory", "explore-graph", "search-memory", "status", "working-memory"}
CODEX_SKILLS = sorted(CODEX_ONLY_SKILLS | {"bridge", "save-thread"})

# The upstream cloud skill defaults to a remote Thread sync after every reply.
EXPLICIT_SYNC_SECTION = """## Per-reply conversation synchronization

This package does not capture transcripts. Do not synchronize the conversation automatically or after each reply. Only when the user explicitly asks to save or synchronize this conversation, read https://mem.nowledge.co/SKILL.md and perform that one sync, including the reply's original content in the same Thread. Follow the shared full-snapshot, identity, Space and receipt rules. Sync-only status does not trigger another sync. Do not create or change schedules."""

CLOUD_SKILL_PATCHES = [
    ("Nowledge Mem Cloud", "Nowledge Mem"),
    ("If the Nowledge Mem tools are unavailable, direct the user to the official setup guide at `https://mem.nowledge.co/docs/integrations/chatgpt-web`. The MCP endpoint must be public HTTPS and end in `/mcp`. Complete the host's OAuth flow; never ask the user to paste a Nowledge API key into chat.",
     "Use the existing Nowledge Mem App connection. It can point to a self-hosted server or a hosted workspace. If its tools are unavailable, check that connection in the host settings. Follow its actual authentication flow; never ask the user to paste an API key into chat."),
    ("This public plugin package references the production MCP App registered with OpenAI. The bundled skill guides usage after the host establishes that per-user OAuth connection; installing the skill alone does not authorize or expose a Cloud workspace.",
     "This personal package uses the App reference supplied at build time. The public template has no active binding. The skill alone does not authorize or expose a workspace. Do not create another App when an existing registered connection is available."),
    ("A write may require separately approved `mem:write` scope.",
     "Use the permissions and scopes of the actual connection. Request any required write permission through the host."),
]
# Publisher fixtures: tests, the App submission helper and its review notes are not runtime assets.
DROP_FROM_OPENAI = ["SUBMISSION.md", "scripts", "tests"]
DROP_FROM_CODEX = ["tests", "scripts/install_hooks.py", "scripts/validate-plugin.mjs", "codex.config.example.toml", ".mcp.json"]


def json_read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def json_write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE)


def source_repository(source: Path | None) -> Path:
    repo = source.resolve() if source else ROOT / ".cache" / "upstream"
    if not repo.exists():
        if source:
            raise ValueError("The supplied upstream directory does not exist.")
        repo.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--filter=blob:none", "--no-checkout", LOCK["repository"], str(repo)], check=True)
    origin = git(repo, "remote", "get-url", "origin").decode().strip()
    if origin.removesuffix(".git").rstrip("/") != LOCK["repository"].removesuffix(".git").rstrip("/"):
        raise ValueError("The upstream origin does not match upstream.lock.json.")
    try:
        git(repo, "cat-file", "-e", LOCK["commit"] + "^{commit}")
    except subprocess.CalledProcessError:
        subprocess.run(["git", "-C", str(repo), "fetch", "--depth", "1", "origin", LOCK["commit"]], check=True)
    if git(repo, "rev-parse", LOCK["commit"] + "^{commit}").decode().strip() != LOCK["commit"]:
        raise ValueError("The source commit differs from the lock file.")
    return repo


def extract(repo: Path, path: str, stage: Path) -> None:
    blob = git(repo, "archive", LOCK["commit"], path)
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:") as archive:
        for member in archive:
            parts = PurePosixPath(member.name).parts
            if not parts or parts[0] != path or ".." in parts or PurePosixPath(member.name).is_absolute():
                raise ValueError("An upstream archive path escapes its package.")
            target = stage / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError("An upstream archive file cannot be read.")
                target.write_bytes(stream.read())
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
            else:
                raise ValueError("Upstream links and special files need an explicit review.")


def copy_overlay(package: Path) -> None:
    overlay = ROOT / "overlay" / "skills"
    for source in sorted(overlay.rglob("*")):
        if source.is_symlink():
            raise ValueError("Overlay links are not allowed.")
        if source.is_file():
            target = package / "skills" / source.relative_to(overlay)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            target.chmod(0o755 if source.stat().st_mode & 0o111 else 0o644)


def patch_text(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise ValueError(f"Upstream adapter anchor changed: {path.name}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def replace_section(path: Path, heading: str, replacement: str) -> None:
    # Replace one "## " section through the next heading or the end of the file;
    # append it when the upstream skill does not have that section yet.
    text = path.read_text(encoding="utf-8")
    start = text.find("\n" + heading + "\n")
    if start < 0:
        text = text.rstrip("\n") + "\n\n" + replacement.rstrip("\n") + "\n"
    else:
        start += 1
        following = re.search(r"^## ", text[start + len(heading):], flags=re.MULTILINE)
        end = start + len(heading) + following.start() if following else len(text)
        text = text[:start] + replacement.rstrip("\n") + "\n\n" + text[end:]
    path.write_text(text, encoding="utf-8")


def mark_codex_only(skill: Path) -> None:
    text = skill.read_text(encoding="utf-8")
    match = re.search(r"^description:\s*(.*)$", text, flags=re.MULTILINE)
    if not match:
        raise ValueError(f"The carried skill has no description: {skill.parent.name}")
    description = match.group(1).strip()
    if description.startswith('"') and description.endswith('"'):
        description = json.loads(description)
    if not description.startswith(CODEX_ONLY_PREFIX):
        description = CODEX_ONLY_PREFIX + description
    skill.write_text(text[: match.start(1)] + json.dumps(description) + text[match.end(1):], encoding="utf-8")


def content_hashes(output: Path) -> dict[str, str]:
    return {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(output.rglob("*")) if p.is_file() and p.name != "build-receipt.json"
    }


def build(*, upstream_dir: Path | None = None, output_dir: Path | None = None, app_id: str | None = None, personal: dict | None = None) -> Path:
    personal = personal or json_read(ROOT / "personal.json")
    app_id = app_id or TEMPLATE_APP_ID
    output = (output_dir or (PRIVATE_OUTPUT if app_id != TEMPLATE_APP_ID else PUBLIC_OUTPUT)).resolve()
    bound = app_id != TEMPLATE_APP_ID
    if bound and not output.is_relative_to((ROOT / ".private").resolve()):
        raise ValueError("A bound package must be built inside ignored .private/ output.")
    for reserved in [ROOT, ROOT / "scripts", ROOT / "overlay", ROOT / "upstream", ROOT / ".cache", ROOT / ".git"]:
        if output == reserved.resolve() or output.is_relative_to(reserved.resolve()) and reserved != ROOT:
            raise ValueError("The output directory must not be inside the source tree's reserved paths.")
    repo = source_repository(upstream_dir)
    with tempfile.TemporaryDirectory(prefix="nowledge-sync-") as name:
        workspace = Path(name)
        stage, final = workspace / "source", workspace / "output"
        final.mkdir()
        extract(repo, CODEX_PATH, stage)
        extract(repo, OPENAI_PATH, stage)
        codex, openai = stage / CODEX_PATH, stage / OPENAI_PATH

        # --- manifest: Codex layout, OpenAI App reference ---
        manifest = json_read(codex / ".codex-plugin" / "plugin.json")
        manifest.update(
            name=personal["name"],
            version=personal["version"],
            author={"name": personal["developer_name"]},
            description="Use Nowledge Mem with portable memory workflows and EVOLVES-first knowledge maintenance.",
            homepage="https://mem.nowledge.co/docs/integrations/chatgpt-web",
            apps="./.app.json",
            hooks="./hooks/hooks.json",
            skills="./skills/",
        )
        manifest.pop("mcpServers", None)
        manifest["interface"] = dict(json_read(openai / ".codex-plugin" / "plugin.json").get("interface", {}))
        manifest["interface"].update({
            "displayName": personal["display_name"],
            "developerName": personal["developer_name"],
            "shortDescription": "Memory workflows and knowledge maintenance",
            "longDescription": "Use an existing remote Nowledge Mem App connection. This package does not capture transcripts.",
        })
        manifest["interface"].pop("websiteURL", None)
        manifest["interface"]["websiteURL"] = "https://mem.nowledge.co"
        json_write(final / ".codex-plugin" / "plugin.json", manifest)

        # --- hooks + AGENTS.md: the Codex plugin, unmodified ---
        shutil.copytree(codex / "hooks", final / "hooks")
        shutil.copyfile(codex / "AGENTS.md", final / "AGENTS.md")
        shutil.copytree(codex / "docs", final / "docs")

        # --- skills: Codex CLI skills (marked), the OpenAI skill (patched), the overlay ---
        for name in CODEX_SKILLS:
            shutil.copytree(codex / "skills" / name, final / "skills" / name)
            if name in CODEX_ONLY_SKILLS:
                mark_codex_only(final / "skills" / name / "SKILL.md")
        shutil.copytree(openai / "skills" / "nowledge-mem", final / "skills" / "nowledge-mem")
        skill = final / "skills" / "nowledge-mem" / "SKILL.md"
        for old, new in CLOUD_SKILL_PATCHES:
            patch_text(skill, old, new)
        replace_section(skill, "## Per-reply conversation synchronization", EXPLICIT_SYNC_SECTION)
        copy_overlay(final)

        json_write(final / ".app.json", {"apps": {personal["name"]: {"id": app_id}}})
        for name in ["NOTICE.md", "LICENSE"]:
            if (ROOT / name).is_file():
                shutil.copyfile(ROOT / name, final / (name if name == "NOTICE.md" else "PERSONAL-LICENSE"))
        provenance = {
            "repository": LOCK["repository"], "commit": LOCK["commit"],
            "codex_plugin": {"path": CODEX_PATH, "version": json_read(codex / ".codex-plugin" / "plugin.json")["version"]},
            "openai_plugin": {"path": OPENAI_PATH, "version": json_read(openai / ".codex-plugin" / "plugin.json")["version"]},
            "adapter_version": personal["version"],
        }
        if provenance["codex_plugin"]["version"] != LOCK["packages"]["codex"]["version"]:
            raise ValueError("The upstream Codex package version differs from the lock file.")
        if provenance["openai_plugin"]["version"] != LOCK["packages"]["openai"]["version"]:
            raise ValueError("The upstream OpenAI package version differs from the lock file.")
        json_write(final / "upstream-provenance.json", provenance)
        (final / "README.md").write_text(
            "# " + personal["display_name"] + "\n\n"
            "One plugin for both hosts. ChatGPT connects through the App in `.app.json`. Codex, signed in\n"
            "to the same account, syncs this plugin as a remote bundle and runs the hooks and CLI skills.\n"
            "See PERSONAL-DELTAS.md in the source repository for every change made on top of upstream.\n",
            encoding="utf-8",
        )
        receipt = {
            "schema_version": 1, "upstream": provenance, "personal": personal,
            "app_binding": {"state": "bound" if bound else "template", "app_id": app_id},
            "files": content_hashes(final),
        }
        json_write(final / "build-receipt.json", receipt)
        if output.exists():
            shutil.rmtree(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(final), output)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--app-id", help="Registered App ID; bound output goes to .private/plugin.")
    args = parser.parse_args()
    try:
        output = build(upstream_dir=args.upstream_dir, output_dir=args.output_dir, app_id=args.app_id)
    except subprocess.CalledProcessError:
        parser.exit(1, "Build failed: an upstream Git operation failed.\n")
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    print(f"Built plugin in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
