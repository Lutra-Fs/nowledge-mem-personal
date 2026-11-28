# Nowledge Mem Personal

[![Validate](https://github.com/Lutra-Fs/nowledge-mem-personal/actions/workflows/ci.yml/badge.svg)](https://github.com/Lutra-Fs/nowledge-mem-personal/actions/workflows/ci.yml)
[![Monitor upstream](https://github.com/Lutra-Fs/nowledge-mem-personal/actions/workflows/upstream-monitor.yml/badge.svg)](https://github.com/Lutra-Fs/nowledge-mem-personal/actions/workflows/upstream-monitor.yml)

One plugin for a self-hosted [Nowledge Mem](https://mem.nowledge.co), installed once and used from both ChatGPT and Codex.

```mermaid
flowchart LR
  U[nowledge-co/community<br/>locked commit] -->|hooks, AGENTS.md,<br/>7 CLI skills| S
  U -->|nowledge-mem skill,<br/>App manifest| S
  O[overlay/<br/>nmem-maintenance] --> S
  S[sync_upstream.py] --> P[plugin/<br/>public template]
  P -->|bind.py + App ID| Z[.private/<br/>bound ZIP]
  Z -->|Upload new version| C[ChatGPT private plugin]
  C -->|remote-plugin sync| X[Codex on the owner's machines]
```

## Layout

| Path | Role |
|---|---|
| `plugin/` | The built public template, committed. CI rebuilds it from the lock and diffs. |
| `overlay/skills/nmem-maintenance/` | The owner's own skill. The only first-party content in the package. |
| `upstream.lock.json` | The upstream commit and the two upstream packages that feed the build. |
| `personal.json` | Plugin name, display name, developer name, version. The version is the deployed version. |
| `scripts/sync_upstream.py` | Builds `plugin/` from the locked commit and the overlay. |
| `scripts/bind.py` | Builds the bound ZIP for ChatGPT from the App ID of the currently deployed plugin. |
| `scripts/validate.py` | Checks the built package against its receipt, the lock, and the personal deltas. |
| `scripts/monitor_upstream.py` | Daily upstream check; opens one review PR when the tracked paths change. |
| `PERSONAL-DELTAS.md` | Every change made on top of upstream, why it exists, and when it can retire. |

## How the two hosts use one package

ChatGPT reads `.app.json` and the `nowledge-mem` skill. It never runs hooks and has no `nmem` CLI.
The five CLI skills that would otherwise fire on every session or retrieval carry
`[Codex only; needs the nmem CLI]` in their description so ChatGPT leaves them alone.

Codex, signed in to the account that owns the private plugin, syncs it as a remote bundle into
`~/.codex/plugins/cache/created-by-me-remote/<name>/<version>/`, loads `hooks/`, and writes hook
trust itself. No marketplace install, no `/hooks` approval. See [PERSONAL-DELTAS.md](PERSONAL-DELTAS.md#distribution-routes).

## Build

```bash
python3 scripts/sync_upstream.py                     # plugin/, from the locked commit
python3 scripts/validate.py plugin --allow-template  # what CI runs
```

The public template carries a placeholder App ID. A bound build goes to `.private/`:

```bash
python3 scripts/bind.py                               # reads the deployed App ID from the local cache
python3 scripts/bind.py --from-zip downloaded.zip     # or from a download of the deployed plugin
```

Upload the ZIP with **Upload new version** on the private plugin. Then in Codex, trigger the sync
(`plugin/list` with the `created-by-me-remote` marketplace kind, or restart) and confirm in a new
ChatGPT chat that the `nowledge-mem` skill says it does not capture transcripts and that
`nmem-maintenance` lists the four pass types.

## What this repository will not do

- Publish to the public plugin directory. The App reference is private by construction.
- Capture or synchronize ChatGPT transcripts. The cloud skill syncs one thread only when asked.
- Install anything. `bind.py` writes a ZIP; a human uploads it.
- Merge, install, or touch Mem data from the monitor. It opens a PR and stops.

## Monitor upstream

GitHub Actions checks upstream each day. The monitor compares only the paths in the lock file,
builds the candidate, validates it, and updates one review PR. Incompatible changes open an issue.
Every review also walks [PERSONAL-DELTAS.md](PERSONAL-DELTAS.md): for each personal change, check
whether the new upstream revision solves that problem natively and retire the change when it does.

```bash
python3 scripts/monitor_upstream.py --dry-run
```

Public scheduled workflows stop after 60 days without repository activity. Re-enable the workflow if that occurs.
