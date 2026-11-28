# Personal deltas

Each row is a change this repository makes on top of the locked upstream packages.
Every upstream update answers one question for every row: did upstream solve the problem
natively? When it did, retire or shrink the delta in the same update and record the checked
upstream commit below. When upstream moved further away, record that too.

| # | Problem | Where | Upstream status | Retire when upstream |
|---|---|---|---|---|
| 1 | The plugin connects to a self-hosted workspace through a registered App that must stay private | `sync_upstream.py` writes `.app.json`; `bind.py` injects the ID; `validate.py` keeps a bound build in `.private/` | Not solved at `db54a8a`: the OpenAI package ships the production Cloud App ID | Upstream ships an unbound template and a supported way to bind it |
| 2 | The plugin does not capture or synchronize conversations on its own | `CLOUD_SKILL_PATCHES`, `EXPLICIT_SYNC_SECTION`, `HOSTED_SERVICE_MARKERS` | Moved away at `db54a8a`: per-reply automatic sync is the default and has no switch | Explicit sync is the default, or a documented opt-in exists |
| 3 | The plugin carries the portable `nmem-maintenance` skill | `overlay/skills/nmem-maintenance` | Upstream ships no maintenance skill | Upstream ships one that covers the pass types and the boundary table |
| 4 | The plugin keeps its own identity | `personal.json` (`name`, `display_name`, `developer_name`, `version`) | Upstream packages are named for the publisher | — |
| 5 | One package serves both hosts: hooks and CLI skills travel with the App plugin, and Codex loads them from its remote-bundle sync | `sync_upstream.py` takes hooks, `AGENTS.md`, and the seven CLI skills from the Codex package; `validate.py` requires them | Upstream keeps the Codex and OpenAI packages apart | Upstream ships one package with hooks, or Codex stops loading hooks from remote bundles |
| 6 | ChatGPT does not load skills it cannot run | `CODEX_ONLY_PREFIX`, `CODEX_ONLY_SKILLS`; `validate.py` requires the marker exactly once | Upstream's Codex skills have no host marker | Upstream marks them, or ChatGPT can run the CLI |
| 7 | Publisher fixtures and local-install scripts are not runtime assets | `DROP_FROM_CODEX`, `DROP_FROM_OPENAI` | Still shipped at `db54a8a` | Upstream stops shipping `tests/`, `scripts/`, and the submission helper |
| 8 | Public output stays unbound and free of private data | `validate.py` `PRIVACY_PATTERNS`, `check_public.py` | Repository rule, not an upstream matter | — |

An overlay copy follows its source. Re-sync it when the source changed. The only edit a copy
may carry is the generalization of a personal incident note, which this repository does not track.

## Distribution routes

| Target | Connection | Delivered by | Verified |
|---|---|---|---|
| ChatGPT, private plugin | `.app.json` to the registered self-hosted App | `scripts/bind.py` builds the ZIP from the deployed App ID; **Upload new version** on the private plugin | 2026-11-28, deployments 1.0.2 through 1.1.0: `.app.json` byte for byte, skills read back in a new chat |
| Codex, same plugin | `.app.json` through the ChatGPT account; hooks, `AGENTS.md`, and CLI skills from the synced bundle | Codex's remote-plugin sync materializes the plugin under `plugins/cache/created-by-me-remote/<name>/<version>/` and writes hook trust itself. Trigger it with `plugin/list` on `created-by-me-remote` (`forceRefetch`) or by starting Codex | 2026-11-28, deployment 1.1.0: 14 hook files landed, `plugin/list` reports `installed`/`enabled`, Context Bundle injected, hook trust written without `/hooks` |

`app_configuration_excluded` (ZIP uploads must not include `apps` or `.app.json`) is a public-directory
submission check. It does not apply to a private plugin's **Upload new version**. Do not route this
package through public submission, "With MCP", or a GitHub import: those either reject the App reference
or mark the plugin Desktop only.

Codex loads hooks from a remote bundle only in the legacy `.codex-plugin/plugin.json` format, and it
keeps the `hooks` field when it rewrites the manifest on install. The `.app.json` key is the plugin
name because that is what ChatGPT wrote when the plugin was first created; the build follows it.

## Checked

- 2026-11-28, `db54a8a` (codex plugin 0.1.58, openai plugin 0.1.1): no delta retired. Delta 3
  re-synced from the 2026-11-24 refactor of the shared skill; one incident sentence generalized.
- 2026-11-28, deployment 1.0.2 read back in ChatGPT: deltas 2 and 3 confirmed live. Upstream still
  ships no maintenance skill and no review procedure for the feed; the `nmem feed` subcommands
  (`inbox`, `reviews`, `resolve --plan-id`, `catchup`, `kg-repair`) are CLI primitives only.
- 2026-11-28, deployment 1.1.0 with `hooks/` carried: synced to Codex, hooks trusted and running.
  The two-package layout and the marketplace install were retired; delta 5 added. Source basis in
  `openai/codex` at `065e18b`: `core-plugins/src/remote/plugin_capabilities.rs` (`has_hooks`),
  `remote_bundle.rs` (`prepare_extracted_remote_plugin_root` keeps `hooks`), `plugin_bundle_archive.rs`
  (unpack filters path traversal and size only), `hooks/src/engine/discovery.rs` (`PLUGIN_ROOT` for any
  plugin source).
