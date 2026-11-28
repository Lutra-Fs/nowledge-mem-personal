# Query, attribution, and deployment operations

Read after the pass types in `SKILL.md` when `nmem` misbehaves or a deployment question is open. The installed deployment decides what is true now.

## Retrieval and source identity

Use the surface the session exposes: Nowledge MCP tools where they cover the operation, otherwise `nmem --json` with `jq`. The tool list differs by host, and an MCP tool's parameter names differ from the CLI's flags, so each surface's contract is read where it is used. The CLI path is reproducible across hosts: `nmem --json memories search` for durable knowledge and `nmem --json threads search` for conversations.

Inspect actual output shapes. Dirty JSON or a missing field calls for a supported richer read or plain output, and it is never read as zero results. Pagination is part of retrieval: follow the actual cursor or offset metadata, including an empty page that advertises another cursor.

Read full memories, not search previews. Thread `show` returns a bounded first page of messages; retrieve head and tail with its `--limit` and `--offset` instead of inferring the end of a conversation from the first screen. Thread list dates can be display dates rather than event or message timestamps, so tail progress without timestamps is described as tail progress. Check `--help` before assuming an option exists.

For attribution to local Hermes/Hestia activity, verify the actual local session store (`~/.hermes/state.db` in Bo's setup) and runtime identity. `source=hermes` and date-shaped IDs do not establish local execution. A Hermes session and a terminal can show different agent identities, each correct for its consumer; the Context Bundle of the session in question is the evidence for that session. Keep named agent, host agent, client source, and Space distinct, and count a Codex or ChatGPT source once, never again under an `openai` alias.

Before saying "never researched" or "first proposed," search alternate terms and threads. A missing import, an alternate wording, or an unavailable backend is an evidence gap, not evidence that the discussion never happened. A claim that something ran locally, or that one provider beats another, states the strength of its evidence: an architecture constraint (two recall lifecycles firing every turn) outranks a prompt-level instruction, and a feature list outranks neither.

`source=agent` names a pipe, not an author. `memories show` tells a record distilled in the background (it carries `source_thread_id`) from one a client saved through `memory_add`; `memories list` omits the thread. The feed's `thread_distillation_follow_up` events carry `distillation_origin`, which says what started the run.

## Remote mode and Nowledge FS

Start with `nmem --json status` and, for path access, `nmem fs capabilities --json`. Remote mode is not universally memory-only: endpoint availability depends on deployment and authorization, so check the API capability documents and installed help for the specific operation. A 404 can mean an unsupported endpoint, an inaccessible resource, or a wrong ID; keep those apart.

[Nowledge FS](https://mem.nowledge.co/docs/nowledge-fs) exposes stable Mem paths through the CLI, API, and MCP as a preview, not a local mount. Capability output lists roots, verbs, limits, and feature flags, so SQL, Cypher, replay, tail, and mounting are assumed only when it lists them. `nmem fs cat /memories/by-id/<id>.memory.md` returns a body with a frontmatter; which fields it carries is checked per resource. `recall` is memory-backed; use `grep` for exact thread or Library text. Path search can include historical records, so hydrate candidates and check lifecycle before acting.

Prefer `get_memory_by_id`, `memories show`, and KFS reads. When an operation needs a field those reads omit, use a narrowly scoped authenticated REST GET. Compare returned page IDs and cursor metadata if pagination seems stuck, and report partial coverage. REST is a fallback for reading, never a way around a guarded mutation contract.

Client config is normally `~/.nowledge-mem/config.json`, and `nmem config show` reports the effective endpoint and key status without printing the key. Credentials stay inside the tool process. Honor the configured endpoint, identity, and Space rather than a historical host. `nmem doctor` checks the connection end to end: credential home, server reachability, key validity, and per-tool registration.

After a server upgrade, restore, or migration, compare `nmem --json status`, `nmem --json stats`, the ontology revision, and one known search with the values noted before it. The server and the CLI are upgraded together, since their flags and fields drift apart.

## Cron and unattended reflection

Read job state with `jq` and interpret the actual success enums (including `ok`). Tell apart configuration drift, rate limits, invalid requests, slow non-streaming responses, and an unavailable server. A failed cron night is reported as a failed night, with local evidence where it exists and the remote evidence gap named.

Keep unattended commands simple and parsable. Named scripts hold complex parsing, per-item mutation logs, and subprocess argument arrays; fragile `python3 -c` and deeply quoted inline code stay out of cron. A running report or mutation script writes its log to the end before anyone reads excerpts: piping it into `head` stops it mid-write with SIGPIPE. Use bounded calls; queue long jobs instead of waiting more than 60 seconds in the foreground, and inspect progress later.

A local approval scanner has rejected full-width punctuation in cron arguments as a homoglyph risk (2026-09-25). When that diagnostic appears, the generated command arguments use ASCII punctuation; memory text in Chinese is unaffected. A rejected action is reported with its reason, and safeguards are left in place.

For an uncertain mutation timeout, inspect live state before retrying and resume only the remaining items from a verified ledger.

## Hermes timeout diagnosis

One import and append failure pattern is a 30-second plugin timeout. Diagnose health and response timing first, because raising timeouts does not repair an outage. Check the installed Hermes integration and its effective plugin config before recommending a value. The mitigation in that case was `timeout: 90` in `~/.hermes/nowledge-mem.json`; it is an incident-specific option, and a running process needs its own authorized restart to load configuration. The [Hermes integration docs](https://mem.nowledge.co/docs/integrations/hermes) are the source for runtime behavior.

## Wiki and Library

Wiki quality is judged by reading, not by counting: community and topic names, entity disambiguation (one thing split across types), and label proliferation. It affects browsing, while memory-level recall works regardless.

The [Library docs](https://mem.nowledge.co/docs/library) distinguish **Searchable**, **Study with AI**, and **Memories extracted**. An indexed document with zero extracted memories is a valid searchable source. Search and study it, and extract only when Bo wants durable takeaways in the graph.

Inspect source state and queue requested work with the current `nmem library list` and `extract --help` or the tools. Prefer nonblocking extraction for batches, and verify job state and the resulting memories rather than assuming a duration. Extraction can start background EVOLVES, entity, and crystal processing; wait for those results before deciding that a follow-up graph task is needed.

## Verification

Keep exact IDs and a list of successful, failed, and unknown outcomes. Hydrate full records after writes, by a read that still shows an archived record's lifecycle. An absent lifecycle field or a changed output shape is a reason to read again by another supported path, and a healthy status call alone establishes neither source identity nor whole-store completeness.
