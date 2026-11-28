# Personal deltas

Each row is a change this repository makes on top of the locked upstream packages.
Every upstream update answers one question for every row: did upstream solve the problem
natively? When it did, retire or shrink the delta in the same update and record the checked
upstream commit below. When upstream moved further away, record that too.

| # | Problem | Where | Upstream status | Retire when upstream | Re-sync from |
|---|---|---|---|---|---|
| 1 | The cloud package connects to a self-hosted workspace through a registered App that must stay private | `scripts/build.py` `adapt_cloud` (`.app.json`, connection wording), `scripts/prepare_cloud_update.py` | Not solved at `db54a8a`: `.app.json` still holds the production Cloud App, and the README says a per-user endpoint cannot be embedded in a fixed package | A package can reference a self-hosted App without the official binding | — |
| 2 | The cloud package does not capture or synchronize conversations on its own | `adapt_cloud` (`longDescription`, `EXPLICIT_SYNC_SECTION`), `tests/test_build.py` | Moved away at `db54a8a`: per-reply automatic sync is the default and has no switch | Explicit sync is the default, or a documented opt-in exists | — |
| 3 | Both packages carry the portable `nmem-maintenance` skill | `overlay/common/skills/nmem-maintenance`, `copy_overlay` | Upstream ships no maintenance skill at `db54a8a` | Upstream ships one that covers the pass types and the boundary table | `~/.agents/skills/nmem-maintenance` |
| 4 | The packages keep their own identity and coexist with the community plugin | `personal.json`, `adapt_local` (installer names, example config), `validate.py` | Hardened the other way at `db54a8a`: setup requires a `nowledge-mem@` name prefix | Setup derives the source from `PLUGIN_ROOT` or accepts any marketplace name | — |
| 5 | Publisher fixtures are not runtime assets | `adapt_local`, `adapt_cloud` | Still shipped at `db54a8a` | Upstream stops shipping `tests/`, `SUBMISSION.md`, and the cloud `scripts/` | — |
| 6 | Public output stays unbound and free of private data | `validate.py`, `check_public.py` | Repository rule, not an upstream matter | — | — |

An overlay copy follows its source. Re-sync it when the source changed. The only edit a copy
may carry is the generalization of a personal incident note, which this repository does not track.

## Distribution routes

The two packages exist because their targets take different artifacts, not because the source differs.
Both come from one lock and one overlay.

| Target | Connection | Delivered by | Verified |
|---|---|---|---|
| Codex, local | `.mcp.json` to the local connector, plus lifecycle hooks | The marketplace points at `packages/local`; `codex plugin marketplace upgrade` then `codex plugin add` | 2026-11-28, 0.1.2 |
| ChatGPT, private plugin | `.app.json` to the registered self-hosted App | **Upload new version** on the private plugin, built by `scripts/prepare_cloud_update.py` from the currently deployed ZIP | 2026-11-28, deployment 1.0.2: the upload kept `.app.json` byte for byte and ChatGPT read the new skills |

`app_configuration_excluded` (ZIP uploads must not include `apps` or `.app.json`) is a public-directory
submission check. It does not apply to a private plugin's **Upload new version**. Do not route this
package through public submission, "With MCP", or a GitHub import: those either reject the App reference
or mark the plugin Desktop only. ChatGPT on the web never loads plugin hooks; that needs no configuration.

The cloud plugin is never auto-synchronized (delta 2). After any deployment, confirm in a new ChatGPT
chat that the `nowledge-mem` skill's synchronization section says so and that `nmem-maintenance` lists
the four pass types.

## Checked

- 2026-11-28, `db54a8a` (codex plugin 0.1.58, openai plugin 0.1.1): no delta retired. Delta 3
  re-synced from the 2026-11-24 refactor of the shared skill; one incident sentence generalized.
- 2026-11-28, deployment 1.0.2 uploaded and read back in ChatGPT: deltas 2 and 3 confirmed live on the
  cloud side. Upstream still ships no maintenance skill and no review procedure for the feed; the
  `nmem feed` subcommands (`inbox`, `reviews`, `resolve --plan-id`, `catchup`, `kg-repair`) are CLI
  primitives only, so delta 3 stays.
