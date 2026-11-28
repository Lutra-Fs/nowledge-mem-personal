#!/usr/bin/env python3
"""Build the bound plugin for ChatGPT's Upload new version. No upload.

Reads the App ID from the currently deployed plugin (a downloaded ZIP, or the
local remote-plugin cache), builds the bound package, and writes a ZIP whose
version is one patch above the deployed one.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".private"
CACHE = Path.home() / ".codex" / "plugins" / "cache" / "created-by-me-remote"
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)\Z")
APP_ID_RE = re.compile(r"asdk_app_[a-f0-9]{32}\Z")

spec = importlib.util.spec_from_file_location("sync_upstream", ROOT / "scripts" / "sync_upstream.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
spec = importlib.util.spec_from_file_location("validate", ROOT / "scripts" / "validate.py")
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


def deployed(zip_path: Path | None) -> tuple[dict, str]:
    """Return the deployed manifest and App ID from a ZIP or the newest cached remote bundle."""
    if zip_path:
        with zipfile.ZipFile(zip_path) as archive:
            manifest = json.loads(archive.read(".codex-plugin/plugin.json"))
            app = json.loads(archive.read(".app.json"))
    else:
        personal = json.loads((ROOT / "personal.json").read_text(encoding="utf-8"))
        candidates = sorted(
            (p for p in CACHE.glob(f"{personal['name']}/*/") if (p / ".codex-plugin" / "plugin.json").is_file()),
            key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"[.]", p.name)],
        )
        if not candidates:
            raise ValueError("No cached remote bundle found; pass --from-zip with the deployed download.")
        latest = candidates[-1]
        manifest = json.loads((latest / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        app = json.loads((latest / ".app.json").read_text(encoding="utf-8"))
    (app_id,) = {entry["id"] for entry in app["apps"].values()}
    return manifest, app_id


def bind(*, from_zip: Path | None, output_dir: Path, upstream_dir: Path | None, app_id_override: str | None) -> dict:
    output = output_dir.resolve()
    if output == PRIVATE.resolve() or not output.is_relative_to(PRIVATE.resolve()):
        raise ValueError("The output directory must be inside .private/.")
    original, app_id = deployed(from_zip)
    if app_id_override:
        app_id = app_id_override
    if not APP_ID_RE.fullmatch(app_id):
        raise ValueError("The App ID is not a registered ID format.")
    personal = json.loads((ROOT / "personal.json").read_text(encoding="utf-8"))
    if original["name"] != personal["name"]:
        raise ValueError("The deployed plugin name differs from personal.json; this would create a new plugin.")
    parts = VERSION_RE.fullmatch(original["version"])
    if not parts:
        raise ValueError("The deployed version must be ordinary x.y.z semver.")
    deployed_version = original["version"]
    target = ".".join([parts[1], parts[2], str(int(parts[3]) + 1)])
    source = personal["version"]
    comparison = [int(x) for x in source.split(".")] >= [int(x) for x in target.split(".")]
    version = source if comparison else target

    output.mkdir(parents=True, exist_ok=True)
    if output.exists() and any(output.iterdir()) and not (output / "bind-receipt.json").is_file():
        raise ValueError("Refuse to replace an output directory without a bind receipt.")
    with tempfile.TemporaryDirectory(prefix=".bind-", dir=output.parent) as temporary:
        workspace = Path(temporary)
        patched = dict(personal, version=version)
        package = sync.build(upstream_dir=upstream_dir, output_dir=workspace / "package", app_id=app_id, personal=patched)
        validator.validate(package, personal=patched)
        zip_path = output / f"{personal['name']}-{version}.zip"
        files = sorted(p for p in package.rglob("*") if p.is_file() and p.name != "build-receipt.json")
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.relative_to(package).as_posix())
        with zipfile.ZipFile(zip_path) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != {p.relative_to(package).as_posix() for p in files}:
                raise ValueError("The generated ZIP failed its integrity check.")
        receipt = {
            "deployed_version": deployed_version, "version": version, "app_binding_preserved": True,
            "plugin_identity_preserved": True, "files": len(files),
            "zip_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
            "files_hashed": sync.content_hashes(package),
        }
        (output / "bind-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return {"zip_path": str(zip_path), **{k: v for k, v in receipt.items() if k != "files_hashed"}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--from-zip", type=Path, help="The deployed plugin downloaded from ChatGPT.")
    source.add_argument("--app-id", help="Bind to this App ID instead of the deployed one.")
    parser.add_argument("--output-dir", type=Path, default=PRIVATE / "cloud-update")
    parser.add_argument("--upstream-dir", type=Path)
    args = parser.parse_args()
    try:
        result = bind(from_zip=args.from_zip, output_dir=args.output_dir, upstream_dir=args.upstream_dir, app_id_override=args.app_id)
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as error:
        print(f"Bind failed: {error}")
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
