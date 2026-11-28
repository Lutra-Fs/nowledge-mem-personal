# Review inbox and version corrections

Read after the pass types in `SKILL.md`. This file covers the lane that resolves review-inbox flags, repairs EVOLVES history, and settles who decided what; its sections stand on their own. It adds Bo's decisions and incident lessons to the official pages on [knowledge evolution](https://mem.nowledge.co/docs/concepts/evolves), [Memory Links](https://mem.nowledge.co/docs/concepts/memory-links), [memory lifecycle](https://mem.nowledge.co/docs/concepts/memory-lifecycle), and the [review inbox](https://mem.nowledge.co/docs/api/agent/feed/events/get).

## Enumerate before resolving

Two CLI commands answer different questions. `nmem --json feed inbox` is one bounded view of the review queues and Memory Health; it lists `person_only_review_ids`, which stay with Bo, and a `commands` block of entry points. `nmem --json feed reviews --limit N --offset M` is the pager: one page of `events` with `total`, `has_more`, and `journal_incomplete`. Among the entry points, `feed catchup` and `kg-repair --run` start background work, so they are writes.

A snapshot of the store ages from the moment it is taken, and every classification built on it ages with it. On 2026-11-24 a snapshot taken before a repair was used to bucket edges afterwards: 116 edges filed as "blocked by an archived endpoint" had two active endpoints, because the records on the far side had never been non-active — they were missing from the snapshot for another reason. A bucket is only as good as the lifecycle read it rests on; before an edge is reported as blocked, both endpoints are read live (`nmem fs cat`), and the report says which read each classification came from.

Keep one entry per event, not per pair: its ID, `event_type`, and `metadata.flag_type` where present; every ID in `related_memory_ids`; and `review.allowed_actions`, `recommended_action`, and `expires_at`. Two events can share endpoints and still need different decisions, so an endpoint's record is read once and reused while the dispositions stay per event.

The queue changes while it is read. Read all pages and write down the counts per type before resolving anything: resolving shrinks the queue, so an offset advanced against a shrinking list skips events. Equal totals on two reads do not prove coverage — events and memories are many-to-many, `journal_incomplete` marks a gap, and a bounded view is not an iterator. Record the window and limits that were read. The recommended action is a proposal, and `expired_no_change` is a timer, not a verdict. The API spells actions with underscores (`no_change_needed`); `feed resolve --action` takes hyphens (`no-change-needed`). Use only the actions the event allows and the client accepts.

## Read each record in full

For every record an event names:

1. The full record: `nmem fs cat /memories/by-id/<id>.memory.md` returns the body with a frontmatter that, on this deployment, carries `lifecycle_state`, `claim_status`, `source_grounding`, and `trust_warnings`; `nmem --json memories show` returns fewer fields. Check per resource, and treat a field a read omits as unread; a missing key field justifies one narrowly scoped GET.
2. The direct EVOLVES edges in both directions (REST returns the relation in `content_relation`, while CLI flags spell `--relation`; observed on server 0.10.116 / CLI 0.10.119): `nmem --json graph evolves ID` and `nmem --json graph expand ID --depth 1` (bounded per hop, so follow truncation), or `memory_evolves_chain` and `memory_neighbors` where exposed. EVOLVES edges run older → newer. A linear chain display can hide branches, so read the direct edges and follow progression to every current successor.
3. Memory Links and, for crystals, the `CRYSTALLIZED_FROM` sources.
4. The original source when the question is who decided or said something.
5. A search of the selected Space for a missing successor or sibling.

`is_latest` moves with some lifecycle commands and not with others; lifecycle and truth are read from `lifecycle_state` and the current record's content. Creation time is when a record was written, not proof that its proposition is current: a later-edited older record can hold the authoritative outcome, and source-app attribution alone does not say which runtime produced it.

## Classify: the splits that explain most flags

| Looks like | Check first | Example |
|---|---|---|
| **Scope split** — a whole design versus one mode of it | Whether each record describes the whole or a part | "Feature X is core" versus "mode Y skips X" |
| **Subject split** — the same words about different people, projects, or clients | Who or what each record is about | Bo left a course; a partner still studies it |
| **Gate split** — two thresholds or timelines | Whether each is a different requirement | six-month approval versus 50% conditional |
| **Layer split** — a headline rule versus an exception, or a marker's view versus a student's view | Audience and binding force of each | word count for an outline versus Part A's allocation |
| **Condition split** — it worked and it failed | The operating conditions of each observation | capture in the same Space versus across Spaces |
| **Progression** — a plan and its outcome | Whether the later record completes the earlier | planned uninstall versus verified uninstall |
| **Correction** — an old value and a new one | Whether the same record was fixed | a diagram's figure corrected after checking |
| **Status versus path** — what someone is now versus where they are heading | Current status, or the route | pre-service teacher versus the teaching pathway |
| **Observation versus durable fact** — a reading and a standing value | Whether the newer record is a point-in-time measurement | a live GPS fix versus the recorded home |

Each row is a pattern with one example from Bo's store; the current facts live in Mem. Present each pair by layer, never as one old-versus-new story: full IDs, historical and current role, the exact conflicting claim, the relevant EVOLVES path, the evidence, and the proposed differences — body, graph, and Timeline action kept apart.

## Attribution, type, and grounding

Choose the type by what the record means: a reference claim is a `fact`, a durable lesson a `learning`, framing `context`, taste a `preference`, a choice a `decision`, intended work a `plan`, a dated outcome an `event`, a reusable method a `procedure` ([Memories](https://mem.nowledge.co/docs/memories)). Source app and type are independent: a source-derived fact stays a `fact` with honest grounding, and a historical bug report stays true as history after the bug is fixed.

Read the original source before deciding who chose an option, which subject it concerns, what date or conditions apply, and whether a diagnosis was tentative. An AI suggestion is evidence of a discussion; a decision is recorded when Bo made one. Cite what the source says: dates, DOIs, and first-party evidence are read, never supplied to quiet a flag.

Grounding, type, and claim status are checked one at a time, and a field a read omits is a reason to read again rather than to reclassify.

## Choose the relationship from what the claims mean

```abnf
review-token = %s"correct-body" / %s"relink" / %s"peer-link" / %s"mark-unrelated" / %s"no-change"
```

A row's `dispositions` lists every token it needs: one event can call for a body correction, a graph repair, and a Timeline action.

| The records … | So the change is |
|---|---|
| say the same thing about the same subject, and one supersedes the other | `relink` as `replaces`; the older body stays as history |
| add genuine depth to knowledge that still holds | a new successor, then `relink` as `enriches`; read the resulting visibility |
| independently arrive at the same understanding | `relink` as `confirms`; the validation edge decides neither record's lifecycle |
| bring unresolved counter-evidence | `relink` as `challenges`; the uncertainty stays visible |
| are facets, conditions, projects, or clients that read well together | left as peers; `peer-link` only when reading them together improves retrieval |
| belong to different people or subjects, or carry a mistaken edge | the mistaken edge repaired, then `mark-unrelated` |
| already lead through a correct chain to a current successor | `no-change`; the review closes with that chain as the note |

A relationship that validates a claim does not decide either record's lifecycle. Different observations under different conditions both hold. A plan followed by its completion is progression. Similarity scores and matching titles find candidates; they decide nothing.

Read the edge's own `reason` before judging the relation. Among 324 `challenges` edges read on 2026-11-24, 209 carried a reason that named another relation — 124 said `enriches`, 34 `confirms`, 51 `replaces` — so most stored contradictions are a relation the detector mislabelled, not a pair it mismatched. The pair surface can turn `challenges` into `confirms` and nothing else: `--relation` accepts those two, so an edge that should be `enriches` is left as it is and reported, because `confirms` and `enriches` are different claims. A self-loop (`A` challenges `A`) is refused with `422 memory_ids must contain exactly two distinct IDs` and is reported the same way.

An edge written by `user_action` is Bo's own decision from a review; a rule of thumb does not revise it.

## Change content only for its own reason

- **Misrecorded** — wrong subject, scope, source attribution, or unit type, or a claim that was never true: correct the live record. Its durable lesson can become a `learning`; its dated outcome an `event`.
- **Changed knowledge:** create a dated successor and link it; the old body keeps its text.
- **Already superseded:** leave the body; repair an edge or an erroneous successor only when the evidence requires it.
- **Mixed record:** move the still-valid detail into its proper carrier before replacing the record as a whole, and leave unsupported diagnoses, old tables, and proposals behind.
- **Crystal:** read the whole synthesis and its sources first; an edit to title or content confirms it.

Finish and read back content edits before the final graph preview, because a plan is bound to the state it previewed.

## Three surfaces, three contracts

Each surface has its own preview and apply flags. None stands in for another, and a flag that executes is not an approval.

**Timeline review — `nmem feed resolve`.** Six actions: `keep-newer-as-latest`, `keep-older-as-latest`, `keep-both-linked`, `no-change-needed`, `dismiss`, and `custom-note-only` (which needs `--note`). The graph-changing ones preview by default and apply only with `--plan-id`; `--memory-id` is evidence already belonging to the event; `--as-person` belongs to a person at an interactive terminal. "Newer" in an action name is not authority: read which endpoint the preview selects, and for `keep-both-linked` read the exact relation it writes.

```bash
nmem --json feed resolve EVENT --action keep-newer-as-latest --preview --note "Evidence and scope"
# After the displayed plan is reviewed:
nmem --json feed resolve EVENT --action keep-newer-as-latest --plan-id PLAN_ID --note "Evidence and scope"
```

On an endpoint this contract guards, report the limitation: the legacy `/resolve` route and other mutation endpoints are not ways around it. After an allowed note or resolution, read its actual receipt and state rather than inferring closure from the action name. `resolution=dismissed` can coexist with the semantic action `no_change_needed`; report both.

**Pair revision — `nmem memories evolves revise`.** Exactly two IDs and a desired state: `keep-memory` with `--authoritative`, `keep-both-linked` with `--relation confirms` or `challenges`, or `mark-unrelated`. It previews without the apply flag and applies the same pair and decision with `--apply-plan`. It neither links same-topic peers nor creates an `enriches` edge.

```bash
nmem --json memories evolves revise OLD NEW --decision keep-memory --authoritative NEW --reason "Verified replacement"
nmem --json memories evolves revise A B --decision keep-both-linked --relation confirms --reason "Independent corroboration"
nmem --json memories evolves revise A B --decision mark-unrelated --reason "Independent client branches"
```

Review `current_edges`, the removed and created effects, visibility, preserved labels, and `can_apply` with its failure reasons. Apply recomputes visibility from the remaining replacement graph and writes a governance receipt, which makes it preferable to raw edge deletion or a visibility PATCH.

**Direction repair — `nmem memories evolves repair-direction`.** For links written in the wrong order before source-time ordering: a windowed preview (`--limit`, `--through`) applied with `--apply-plan`, and `--undo` also previews first. It is its own authorized plan, not a follow-up to resolving one flag. Note: while `nmem memories evolves --help` (CLI 0.10.119) lists this subcommand, its server endpoint returned `404` on server 0.10.116, so `--help` output is not proof that it runs on this deployment.

**Peers — `nmem memories link add`.** A same-Space Memory Link (`--type`, optional `--bidirectional`, `--reason`) writes directly, with no plan token, so it follows the no-plan-token boundary in `SKILL.md`. A new peer link leaves a mistaken progression edge in place, so reconcile that edge first.

**Topology is not pair-local.** With `B → A → C` present, a proposed `C → B` closes a cycle: inspect the whole path, repair the demonstrably wrong edge in its own authorized plan, read back, then preview the next correction.

**A pair revision recomputes visibility from the edges it leaves behind.** Dissolving a pair's edges removes the pair's own claim on each record; every other incoming `replaces` edge still counts. A record still "replaced" by anything — an archived record included — comes out of the revision as `superseded`, out of everyday recall, and the preview does not show this. It happened on 2026-11-24: two active records were released from a mutual `replaces` pair, and both fell to `superseded` because a third, already archived record still carried a `replaces` edge to each. No CLI command, documented API, or desktop control restores a superseded record ([upstream #932](https://github.com/nowledge-co/community/issues/932), open since 2026-09-29), and the pair tool refuses an archived endpoint with `422`, so those edges cannot be dissolved first.

Before applying `mark-unrelated` on a pair, list every incoming `replaces` edge of both records (`nmem --json graph evolves ID`). Proceed only when each record's incoming `replaces` edges are exactly the ones this revision removes. Otherwise the pair is reported with the blocking edges named, and left as it is.

**Deleting a record removes its edges, and that is the one way past an archived endpoint.** `nmem memories delete` cascades the record's relationships by default, so a record that is itself due for removal takes its wrong edges with it. Verified on 2026-11-24: an archived record carrying four wrong `replaces` edges was deleted, and the four edges went with it. What it does not do is restore the records those edges had superseded — their `lifecycle_state` stays as written, because visibility is stored, not recomputed from the graph. `PATCH /memories/{id}` with `lifecycle_state` returns `200` and leaves the value unchanged. So deleting clears the blockage and nothing more; a record already pushed to `superseded` stays there until upstream ships a restore.

**An auto-distilled duplicate can arrive as the newer record.** When the distiller repeats a memory that was written by hand minutes earlier, detection may store `hand-written → duplicate` as `replaces`: the hand-written record stays active but is no longer latest, and no review item is raised (`nmem feed reviews` does not list it; an `evolves_detected` info event does). Deleting the duplicate alone leaves the hand-written record not latest. Revise the pair first (`revise HAND DUPLICATE --decision keep-memory --authoritative HAND`, preview, then `--apply-plan`), read back that the hand-written record is active and latest, and delete the duplicate after that (2026-11-26). `nmem memories list` and `stats.memories` count active records that are also latest, so an active record that was replaced appears in neither.

On `409`, a changed body or edge, or a stale plan, read fresh evidence and review a fresh plan. After an unknown outcome, read live state and receipts before retrying: an idempotent replay can return an earlier decision that differs from the requested one, and the report keeps the original receipt.

A graph action propagates labels to the endpoint it keeps. One kept record grew from five labels to fourteen as three reviews resolved into it, and the second review naming that endpoint returned `409` because the first had changed it. After each applied action, read the kept endpoint's labels and reconcile them under Bo's Rule, and preview a sibling review afresh instead of reusing its earlier plan.

## Verify, then close

Read back the expected direct edge with its direction and relation and the removed wrong edges; the relevant progression paths and every legitimate current branch; the bodies of changed and current records, and unchanged historical bodies where preservation was intended; **`lifecycle_state` of every record the action touched, compared with its value before**; inherited labels; the recorded Timeline action, its receipt, and the remaining queue pages.

An event closes under its own contract. A cleanup event closes when every candidate it names has a reviewed disposition, its truncated or hidden ID lists included. A replaced historical record is already out of everyday recall, so archive, deprecate, and forget remain separate decisions. After a partial success or an uncertain outcome, fetch receipts and the remaining queue again before reporting; an unrelated health batch is reported as untouched rather than used as a completion target. Count newly resolved, already resolved, expired, blocked, and untouched events separately.

## Practice checks

Already-replaced history → no body rewrite. Conditional facets → peers, linked only when it helps retrieval. Reversed edge → verified authority instead of creation-date order. Cycle → inspect and repair the dependency. Stale plan → explicit re-preview. Labels propagated unexpectedly → inspect and reconcile. Successful graph repair → verify, then close only the redundant review.
