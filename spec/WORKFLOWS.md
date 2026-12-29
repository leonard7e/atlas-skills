# Atlas workflows

[Conventions](../CONVENTIONS.md) · [Schema](SCHEMA.md) · [CLI](CLI.md) · [Verification](VERIFICATION.md)

## When to use Atlas

Skip Atlas for trivial edits outside requirements, boundaries and contracts.
A help-text typo needs no prompt or report. The next verification still sees
changed inputs, including those covered by a manual sign-off.
Keep experiments informal until the user adopts a proven approach.

For a feature, bug fix or architectural change, use the same work loop.
Speak in project terms. Resolve natural-language references for the user and
pair IDs with short titles, such as `K0004 (Audio-Thread Lock-Free)`.

## Start → Build → Close

### Start

For “What's next?” or a cold start, use `atlas status` for orientation (it shows
the active roadmap stage when present, counts, and lossless risk IDs). Narrow
with `atlas find`, then request relevant entries with `atlas show`. With known
paths, start at [impact](CLI.md#impact). Follow links for applicable
requirements, decisions, facts and checks. Keep unrelated areas out of context.

Work against an active target can begin immediately. For changed intent,
confirm the proposed outcome up front. An explicit user instruction already
authorizes the change it describes.

For larger new features or cross-area planning, draft requirements (`draft`)
and architecture records (`proposed`) — plus a human-initiated `P####` or `S#`
roadmap stage when used — and present them in **one** combined intent
checkpoint before activating and building.

### Build

Implement against the agreed target. Only the main session writes Atlas state.
Edit plain-text Markdown files (`compass/`, `architecture/`, `knowledge/`,
`tracker/`, `roadmap.md`) directly with `atlas next-id` and validate with
`atlas lint`. Always mutate `checks.json` via `atlas check` / `atlas accept`,
and close tracker records atomically via `atlas issue close` /
`atlas proposal close`. Keep session notes local to the conversation. Avoid
speculative drafts, focus files and generic Knowledge entries.

Record unrelated problems as evidence-backed issues without interrupting
the task. A new fact that contradicts a requirement is a finding. Preserve
the requirement until the user decides how to resolve the conflict. Before
recording an `observed` Knowledge entry, execute a reproducible command that
demonstrates the claim (ask for it if missing).

### Close

Inspect `atlas affected --paths changed`. On pure planning or spec-draft turns
stopping at an intent checkpoint before implementation, run `atlas lint` and
`atlas affected` without prematurely executing automated checks. Otherwise, for
a widely shared module, start with relevant `run-checks --check` targets and
use `--affected` for the downstream suite. Report touched modules, unmapped
changes, tracked Atlas edits, results and outstanding checks briefly.
Distinguish a passing run from current coverage.

Batch pending decisions into **one** close-out checkpoint at most. Keep routine
results separate from decisions. Identify a modified test and what changed
before asking whether to accept it again. Distinguish that choice from approving
a new check, removing or changing an accepted check's tier, or closing an
issue. Never auto-run `atlas accept` in the same turn as `atlas check add|set`
unless the user explicitly confirmed acceptance of the changed definition. When
no decision is due, finish with information alone.

Use a focused VCS diff. If the last accepted version cannot be established,
name the available comparison base and explain the gap.

## Human decisions

| Action | Who decides |
| --- | --- |
| Activate, amend or retire a requirement, or change agreed architecture or roadmap | The user decides the target. Agents draft and apply authorized changes. |
| Bind a check for the first time, accept changed evidence criteria, or remove / change tier of an accepted check | The user reviews the check, its target, and any removal or tier change (`work` ↔ `release`, especially demoting `work` → `release`). See [invalidation](VERIFICATION.md#acceptance-and-invalidation). |
| Judge a manual result | The human supplies the sign-off. |
| Rerun an accepted automated check after a code edit | The main session runs it and derives coverage automatically. |
| Add or refresh supported Knowledge | The agent records evidence without requesting approval. |
| Report, triage or close an issue | Either party can report evidence. The user triages and confirms closure. |
| Initiate or close a proposal | Only a human may initiate, accept, defer or reject a proposal. Agents never suggest, invent or file proposals independently. |

Routine work therefore has no pre-work approval. Target changes allow at most
two checkpoints in total, one for intent and one at close.

### Target-state changes

Every change to Compass, Architecture or Roadmap needs an authorized trigger.

- `user-direct` records an explicit request or agreement in the session.
  Apply it at the next checkpoint without creating a ticket. Use this trigger
  for a later amendment after a `wontfix` closure.
- A triaged `I####` connects the change to an evidenced finding.
- An accepted human `P####` connects it to a planned direction.

See [trigger storage](SCHEMA.md#relationships-and-triggers) for bootstrap rules
and uniform `atlas lint` validation. Amend a requirement, module or contract
in place when its identity continues. VCS preserves the history. Retire or
supersede concepts being dropped, split or replaced. Supersede decision
records to retain earlier reasoning.

For a split or merge, establish new owners first. Review inherited mappings,
contract pointers, dependencies, decision references and checks before
superseding old modules. Run `atlas lint` and inspect impact. A deliberate
exception to `forbids` requires an authorized change to the rule.

## Adoption and drift audits

Initialize with `atlas init`. Adopt an existing codebase one meaningful boundary
at a time. Start with a [minimal module](SCHEMA.md#path-ownership) where useful.
Introduce contracts only at real interfaces. Leave unused domains dormant.

For a scoped drift audit (`converge`), compare implementation and checks with
the relevant requirements, facts and architectural boundaries. Report discrepancies
with evidence. For an external claim, cite its source. For an observation,
execute a command that demonstrates the claim. If a reported spike has no
reproducible command, ask for it before recording the observation.

## External workers

The harness manages delegation. Delegate from a clean `.agents/atlas/` state
and record `HEAD` (`<pre-worker-rev>`) before delegating. The main session
resolves IDs, `path::Symbol` pointers and checks and passes a bounded task to
the worker. Workers edit only assigned code and tests. The main session runs
the checks itself, handles acceptance and updates state. A worker report alone
supplies no proof.

After a worker run, inspect
`atlas affected --paths changed --base <pre-worker-rev> --scope <ID...>` so
commits created by the worker cannot bypass the diff check. If this reveals
tracked Atlas edits, pause all tracked `.agents/atlas/` writes and acceptance
and preserve the diff. Inspect the entire `.agents/atlas/` change, including
`checks.json`. At close, ask the human to choose restoration from
`<pre-worker-rev>` or explicit ratification (plus `atlas accept` where bindings
drifted). Never revert tracked Atlas edits or out-of-scope source edits
automatically. Content-addressed receipts need no cleanup after a revert.
