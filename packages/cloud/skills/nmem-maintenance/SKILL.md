---
name: nmem-maintenance
description: "Review Nowledge Mem flags and provenance, repair EVOLVES history, govern crystals, labels, Rules and ontology, reconcile scoped inventories, or diagnose retrieval, KFS, Library and cron failures. Use the plugin skills for routine recall, capture and thread saving."
---

# Nowledge Mem Maintenance

Bo's store has three surfaces — everyday recall, retained history, and the review inbox — and work on it ends with evidence read from the live store. Routine recall, capture, and thread saving belong to the plugin skills (search-memory, distill-memory, save-thread); this skill covers reviewing, repairing, governing, and diagnosing.

## Requirements language

In this skill and its references, MUST, MUST NOT, SHOULD, SHOULD NOT and MAY have their BCP 14 meanings ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) only when capitalized as shown. Ordinary workflow steps use plain English. A capitalized keyword marks a boundary that an incident or a contract created, and each one says why. Syntax that a script reads is written in ABNF [RFC 5234](https://www.rfc-editor.org/rfc/rfc5234); a token that must match case is marked `%s` ([RFC 7405](https://www.rfc-editor.org/rfc/rfc7405)). A rule a grammar leaves undefined is free text, understood by its name; a rule is defined only where it carries a constraint the name does not reveal.

## Vocabulary

- **Pass type** — what Bo asked for: inspect, propose, execute, or diagnose. It decides how far the steps run.
- **Lane** — the kind of request in front of you; it selects the reference to read and is also the limit of what the request authorizes.
- **Ledger** — one row per candidate record; the proof that evidence gathering is finished.
- **Carrier** — the record that holds the current version of a claim; everything a `replaces` chain leaves behind is history.
- **Plan** — a mutation previewed by the server and bound to the state it previewed (`plan_id`).
- **Read-back** — re-reading the live record after a write, before reporting it.

## Pass types

Identify the requested outcome first. Every pass runs the same steps; the pass type decides how far they run and what the report holds.

| Pass type | Bo asked to | Steps | Ends with |
|---|---|---|---|
| Inspect | explain, triage, audit, advise | 1–5 | Each item: full ID, current state, evidence, meaning, and unknowns, with the pages and limits read. The store and its queues are untouched. |
| Propose | plan, list options, prepare a cleanup | 1–5 | Each item: the exact change, its side effects, and its authorization status. Nothing is applied. |
| Execute | resolve, repair, archive, merge, apply | 1–8 | Each applied item is read back and matches; failures, unknown outcomes, already-resolved, expired, and untouched items are listed apart. |
| Diagnose | find out why it fails or returns nothing | 1–3, then probes | The read-only phenomenon is reproduced, the failing layer is named or left unknown, and the probe's coverage is stated. |

## The pass

A step is finished only when its artifact exists.

| Step | Act | Done when |
|---|---|---|
| 1 Scope | Read the Context Bundle, or `nmem --json context`. | One sentence names the pass type, what the request authorizes, and the owner, AI identity, Space, and retrieval policy in force. |
| 2 Health | `nmem --json status`. | `status` is `ok`; otherwise the pass becomes diagnosis, because an empty result during an outage says nothing. |
| 3 Evidence | Page through the lane's candidate source; read each record in full with `nmem fs cat`, its sources, its EVOLVES edges in both directions, and its current successors. | Listings were read to the last page when the request asks for everything; otherwise the pages and limits read are written down. Counts per type are written, and every candidate has a ledger row filled from live reads. |
| 4 Classify | Compare what the claims mean and when each applied. | Every row names one case — misrecorded, changed knowledge, already superseded, peer, misattributed — with the evidence that rules out the others. |
| 5 Decide | Choose the smallest change that fixes each case. | Every row has a disposition and an authorization status: already authorized, needs Bo, or not requested. |
| 6 Apply | Finish body edits and read them back; preview the graph effects; apply. | Each preview matches its row, the mutating flag was confirmed from `--help` in this session, and each mutation ran as the exact reviewed plan. |
| 7 Read back | Re-read edges, bodies, lifecycle, labels, and receipts. | The live state matches every applied row; a 409, a changed body, or a timeout leaves its row `unknown` until a live read settles it. |
| 8 Close | Record the Timeline action, answer the saving cases, deliver the report. | The receipt is recorded, each [saving case](#saving) is answered yes or no, and the report has every part of its grammar. |

### Ledger

A ledger row has exactly these fields, in this order. A field that cannot be filled yet is written `unknown`; it is never left out. Shown to Bo, each field is a column and `state` reads `raw/active/pending`. Handed to a script, each line follows this grammar.

```abnf
ledger-line  = event HTAB id HTAB title HTAB state HTAB carrier HTAB claim
               HTAB dispositions HTAB reason line-end
event        = id / "-"                     ; review-inbox event, when the row comes from one
id           = 1*VCHAR                      ; the full ID exactly as a live read returned it
title        = field-text
state        = layer "/" lifecycle "/" outcome
layer        = %s"raw" / %s"crystal" / %s"unknown"
lifecycle    = %s"active" / %s"archived" / %s"deprecated" / %s"superseded" / %s"unknown"
outcome      = %s"pending" / %s"applied" / %s"failed" / %s"unknown"
carrier      = id / %s"self" / %s"none" / %s"unknown"
claim        = field-text                   ; what the record says now, in one sentence
dispositions = token *( SP token )          ; the lane's vocabulary; a cleanup row carries one
token        = 1*( ALPHA / "-" / "_" )
reason       = field-text                   ; the evidence that rules out the other cases
field-text   = 1*( VCHAR / SP / UTF8-2 / UTF8-3 / UTF8-4 )   ; UTF8 rules: RFC 3629
line-end     = CRLF / LF
```

### Report

```abnf
report    = scope changes remainder [drift]
scope     = <pass type, lane, what was authorized, counts per type, pages and limits read>
changes   = %s"none" / 1*( id SP action SP receipt line-end )    ; one per applied row
remainder = %s"none" / 1*( item SP reason line-end )   ; pending, failed, unknown, blocked, expired, untouched
drift     = <where this skill and the live contract differ>
item      = id / 1*DIGIT                             ; a full ID, or a count of untouched items
receipt   = id / %s"none"                              ; "none" for a write with no plan token
```

`id`, `reason`, and `line-end` are defined in the ledger grammar. Deliver the parts in this order. An empty part is written `none`; `drift` is present only when something drifted.

## Boundaries

Every row is a MUST. The last column names the incident or contract it exists for.

| Boundary | Rule | Because |
|---|---|---|
| Scope | Keep the owner, AI identity, Space, and retrieval policy from step 1 for the whole pass. | A wider query succeeds by answering with another lane's knowledge. |
| Read-only | An inspect or propose pass leaves the store and its queues as it found them. A note on a review, a Memory Link, a dismiss, and a curator run are writes. | A request to explain or advise was never a request to change. |
| Authorization | Treat the request's lane as the limit of what it authorizes; archive, forget, bulk crystal changes, whole-store cleanup, and ontology changes start only when Bo asks for them. Each effect — a body edit, a successor, an edge, a closed review, a label change, a queued run — is covered by its own approval; a summary approval, an ambiguous number, an expired token, or an archive-only approval reaches none of the others. An approval already given for an unchanged plan stands and is asked for once. | A review queue and a cleanup list look alike, and authorization leaked from one effect to the next in the August 2026 batches. |
| Forget and delete | Have Bo's approval for the exact IDs, separate from an archive approval. | Archive has a way back; deletion does not. |
| Full IDs | Use each record's full ID as a live read returns it. | File names and reason columns carry a short suffix, and a prefix has resolved to the wrong record. |
| Evidence | Read every endpoint's full body and its existing EVOLVES edges before proposing a change to either. | A flag compares snippets, and the snippet omits the successor that already resolves it. |
| Plans | Apply exactly the displayed plan: same arguments, same `plan_id`. After a 409, a changed body, or a timeout, read the live state and receipt, then preview again and show the new plan. | A plan is bound to the state it previewed; a silently refreshed one applies something nobody saw. |
| No plan token | Where a surface has no plan token (a Memory Link, an entity merge, a retype), the reviewed diff is the only guarantee: recheck the exact targets right before the write, and leave it proposed if the write cannot be constrained to what was approved. | Nothing on the server binds this write to what was seen. |
| Timeline | Send a graph-changing Timeline action with the `plan_id` of the plan the person saw. Leave to Bo every review in `person_only_review_ids` and any suggestion that would change a decision he made (`--as-person`). | Same as Plans. The second sentence is the CLI's own contract. |
| History | Record a change in knowledge as a successor and keep the earlier body's text; correct in place only a misrecording. | Rewriting both endpoints manufactures agreement that never existed. |
| Superseding is one-way | Before a graph revision, list each touched record's incoming `replaces` edges and read its `lifecycle_state`; after it, read the state again. A revision that leaves a record `superseded` without Bo having chosen that is reported as an incident, because nothing restores it. | On 2026-11-24 a pair repair pushed two active records to `superseded` through edges the preview did not show, and upstream has no restore ([#932](https://github.com/nowledge-co/community/issues/932)). |
| Crystals | Wait for Bo's review of the concrete list before any bulk crystal change; remember that editing a crystal's title or content confirms it, and a status left by a mis-approved batch is not his review. | A stale flag is not a reviewed list, and an edit is a review verdict. |
| Read-back | Report a change only after re-reading the live record, the destination included. | A 200, a help page, an absent field, or a 404 says nothing about stored state. |
| Secrets | Keep credentials inside the tool process. | Printed keys end up in threads, logs, and memories. |

## Live contract check

This skill carries Bo's decisions, the lessons of past incidents, the contracts behind them, and one example command per surface. Flags, action names, event types, limits, and MCP tool names belong to the live tool and the docs, and they change faster than this file.

Look it up before running a command, building a request, or claiming that something is unsupported whenever:

- you are not certain of a subcommand, flag, enum value, or guard;
- the server returns an unfamiliar event type, action, tool schema, or error status;
- live output disagrees with an example in this skill or with an earlier note;
- `nmem --json status` shows another version pair.

You MUST look it up in these cases: a guessed flag or a remembered limit is how the incidents recorded in this skill happened. The order is cheapest authoritative source first, and each source can fail:

1. The installed runtime, which decides what executes here: `nmem <command> --help` (the flags the client accepts; it does not prove the server honors them), `nmem --json status` (versions and its `attention` entry points), `nmem fs capabilities --json` (roots, verbs, limits).
2. The official docs, which decide what things mean: the [llms.txt](https://mem.nowledge.co/llms.txt) index, then the page's `.md` form (for example `https://mem.nowledge.co/docs/concepts/evolves.md`), then the [API index](https://mem.nowledge.co/_llms/api.md) for REST contracts.
3. The desktop app, for what only its Settings pages reach: when a setting exists in the app and in neither of the first two sources, the app's own copy defines it. Read the request the page sends and the strings it displays (the `web-dist/assets` bundle under the app), and take the field names and limits from there.

A documented capability is not permission. Absence from the docs is not absence from the product: a setting Bo changed in the app is looked for in the app before it is called lost. When the docs are unreachable, read-only work continues and only the writes that depend on that contract wait; a listed URL can return 404, so an unreachable page is reported rather than guessed around. When sources disagree, the live response governs what runs, the docs govern meaning, and Bo's boundaries govern what is authorized. A limit, a default, or version-specific behavior is reported with the page or the command output it came from. If the contract remains unclear, report what could not be verified and leave the dependent change unapplied. Put every difference in the report's `drift` part; it does not by itself edit this skill or a Rule, and it is not saved as a memory.

## Lanes

Read the reference for the lane, then no others. A section can be read on its own. Each reference adds Bo's decisions and incident lessons to the official pages it names.

| The request is about | Read | It settles |
|---|---|---|
| A review-inbox flag, a contradiction, a wrong or missing version link, who decided or said something, a unit type, a claim's trust status | [evolution-review.md](references/evolution-review.md) | what the flag means, the relationship between the records, the smallest change, and the attribution, type, and grounding |
| Crystals, memory types, labels, entities, Rules, ontology | [governance.md](references/governance.md) | which of review, trust, or currency is being asked for, and the preview and apply contract of that surface |
| A cleanup across many records: an inventory, a mixed cluster, an abandoned path, routing into a skill, uncertain verdicts | [scoped-cleanup.md](references/scoped-cleanup.md) | one disposition per record |
| `nmem` failing or slow, an empty search, cron, remote mode, Nowledge FS, Library, threads | [operations.md](references/operations.md) | what this deployment can do, and what an outage hides |

Incident records from August–September 2026 are kept outside the skill, in `~/.agents/archive/nmem-maintenance-history-2026-08-to-09/` and in this repository's git history. Read them for exact dated facts; their order, defaults, and commands are superseded.

## Saving

Routine capture is the plugin's `distill-memory` business. An inspect or propose pass saves nothing: it changed no record, and its findings are the report. During an execute pass, a write to Mem belongs to the work only when it keeps knowledge intact. Each of these SHOULD be saved when its condition holds; a case that does not hold is answered "no", and a no-change pass with nothing learned leaves only its Timeline note.

1. **A successor** — a record states something true of the past and reality has changed: a new dated record linked with `replaces` or `enriches`, the earlier body left as written.
2. **A salvaged carrier** — an abandoned path or a mixed record is about to leave recall: one record holding the still-valid facts, decisions, and time anchors, read back before anything is archived.
3. **A recovered fact** — a dismissed Rule draft, a closed defect, or a dismissed flag carried something durable: the takeaway is saved before the noise is discarded.
4. **A boundary Bo confirmed** during the pass, as a `decision` — a standing one; an approval given for one batch is not a boundary.
5. **The pass's outcome** — the pass changed records in a way a later session would otherwise reopen: one `event` saying what was decided and what was deliberately left.

How to save:

- Search first with two or three phrasings, and update a record that already covers the ground before adding one.
- Ledgers, previews, receipts, and call logs are not memories; they stay in the report and the thread. Methods go into the owning skill file.
- Choose the type by meaning: `decision` for a choice Bo made, `event` for a dated outcome, `learning` for a durable lesson, `fact` for a supported reference claim, `preference` for an expressed preference.
- The test is rediscovery: a record is worth saving when a later session could not find the point in the file that holds it, in the thread, or by asking the tool. A configuration file a runtime reads from disk yields at most the preference distilled from it; an approval scoped to one batch or session yields an event only when its outcome changed something durable; the current step of work in progress stays in the thread.
- A saved record stands on its own, readable without the conversation that produced it. Preserve actual source and time evidence; pass no importance unless Bo calls the record critical; set `source` to the host name.
- Label under the active label Rule from the Context Bundle. Progression can propagate labels, so read back the final set along with the saved IDs and titles.
- Read `graph evolves` on a new record to see which edge the save produced; a `challenges` edge goes to the review queue. Report an unexpected result rather than silently making a second correction.

A method lives in the skill that performs the task, and Mem carries a pointer to it — "for X, invoke Y", or "for X, remind Bo to invoke /Y" when Y sets `disable-model-invocation: true` — rather than the method's text. A procedure memory is read against the owning skill: what the skill already says is dropped, the line it lacks is added there, and the memory is kept only for the pointer. Bo's decisions, preferences, and lessons live in Mem, because a skill cannot hold what he chose or what a run taught. A standing behavior instruction is a Rule at the narrowest scope where it is true; today's focus is Working Memory.

## Finish

Finish an inspection with its evidence, coverage and unknowns; finish a proposal with its exact changes and outstanding decisions. For execution, distinguish verified changes, failures, unknown outcomes and untouched items. Neither an empty queue nor a new memory is a completion requirement.

## When to clean

Low-quality records are cleaned by kind, when the kind is measurable, in this order:

1. **First the source.** While a setting still produces the noise, measure it (new records per day by source and shape) and stop it; a cleanup that runs before that is refilled as it runs.
2. **Then the shapes that mislead.** Records that assert something false now or that another record contradicts, because they change what an agent answers. One shape per pass, with its cluster proposed as a whole.
3. **Then the shapes that only add noise.** Duplicates, mirrors of files that live on disk, one-off instructions, transient state. They cost ranking and tokens but rarely change an answer, so they wait for a quiet slot and are batched.
4. **Last the queue Mem raises itself.** Its candidates are mostly older facts and events; read them as one more proposal, never as a target to empty.

A kind with no measurable signature is not cleaned; it is sampled, and the sample decides whether a signature exists.

A decision record is kept for a decision that still holds, not for being Bo's. Three restored on 2026-11-24 were deleted again the same hour: a bot architecture for a bot family no longer used, a classifier evaluation for a harness Bo is abandoning, and a working preference the owning skill already stated. Before a decision is kept or re-created, ask whether the thing it decided still exists and whether he still wants it decided that way; when either answer is no, the record is history and is left out of recall.
