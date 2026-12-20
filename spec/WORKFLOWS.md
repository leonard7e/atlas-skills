# Atlas workflows

[Conventions](../CONVENTIONS.md) · [Schema](SCHEMA.md) · [CLI](CLI.md) · [Verification](VERIFICATION.md)

## When to use Atlas

Skip Atlas for trivial edits that affect no requirement, module boundary or
contract. Fixing a help-text typo inside a mapped module needs no record,
prompt or close-out report. A prototype can stay exploratory while active
target state remains untouched. Record a proven approach when the user
chooses to adopt it.

For a feature, bug fix or architectural change, use the same work loop.
Speak in project terms. Resolve natural-language references for the user and
pair IDs with short titles, such as `K0004 (Audio-Thread Lock-Free)`.

## Start → Build → Close

### Start

For “What's next?” or a cold start, use `atlas status --summary` for orientation.
Narrow with `atlas find`, then request relevant entries with `atlas show`.
With known paths, start at [impact](CLI.md#impact). Follow links for applicable
requirements, decisions, facts and checks. Keep unrelated areas out of context.

Work against an active target can begin immediately. For changed intent,
confirm the proposed outcome up front. An explicit user instruction already
authorizes the change it describes.

### Build

Implement against the agreed target. Only the main session writes Atlas state,
using validating CLI commands. Humans may edit plain text directly and run
`atlas lint`. Keep session notes local to the conversation. Avoid speculative
drafts, focus files and generic Knowledge entries.

Record unrelated problems as evidence-backed issues without interrupting
the task. A new fact that contradicts a requirement is a finding. Preserve
the requirement until the user decides how to resolve the conflict.

### Close

Run the relevant registered checks and inspect `atlas affected --paths changed`.
Report touched modules, unmapped changes, check outcomes and tracked Atlas
edits briefly, even when no warning fires. Explain what passed, what remains
unproven and what requires a decision. A passing daily check can still leave
a release check outstanding.

Batch pending decisions into **one** close-out checkpoint at most. Keep routine
results separate from decisions. Identify a modified test and what changed
before asking whether to accept it again. Distinguish that choice from approving
a new check or closing an issue. When no decision is due, finish with information
alone.

Use the project's VCS diff to show what changed. Compare against the last
accepted revision when known. Otherwise name the comparison base and flag
any gap in the review. A stored digest alone cannot reconstruct earlier text.

For example, a close-out after an intentional test change might read like this.

> Both trimming checks passed. Their shared test file now covers empty
> clips as well. Do you accept the revised test for both checks?

## Human decisions

| Action | Who decides |
| --- | --- |
| Activate, amend or retire a requirement, or change agreed architecture or roadmap | The user decides the target. Agents draft and apply authorized changes. |
| Bind a check for the first time or accept changed evidence criteria | The user reviews the check and its target. See [invalidation](VERIFICATION.md#acceptance-and-invalidation). |
| Judge a manual result | The human supplies the sign-off. |
| Rerun an accepted automated check after a code edit | The main session runs it and derives coverage automatically. |
| Add or refresh supported Knowledge | The agent records evidence without requesting approval. |
| Report, triage or close an issue | Either party can report evidence. The user triages and confirms closure. |
| Initiate a proposal | Only a human may initiate one. Agents never suggest, invent or file proposals independently. |

Routine work therefore has no pre-work approval. Target changes allow at most
two checkpoints in total, one for intent and one at close.

### Target-state changes

Every change to Compass, Architecture or Roadmap needs an authorized trigger.

- `user-direct` records an explicit request or agreement in the session.
  Apply it at the next checkpoint without creating a ticket. Use this trigger
  for a later amendment after a `wontfix` closure.
- A triaged `I####` connects the change to an evidenced finding.
- An accepted human `P####` connects it to a planned direction once proposals
  are supported.

See [trigger storage](SCHEMA.md#relationships-and-triggers) for bootstrap rules.
Amend a requirement, module or contract in place when its identity continues.
VCS preserves the history. Retire or supersede concepts being dropped, split or
replaced. Supersede decision records to retain earlier reasoning.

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

The harness manages delegation. The main session resolves IDs, `path::Symbol`
pointers and checks and passes a bounded task to the worker. Workers edit
only assigned code and tests. The main session runs the checks itself,
handles acceptance and updates state. A worker report alone supplies no proof.

If `atlas affected --paths changed --scope <ID...>` reveals tracked Atlas edits
after a worker run, pause acceptance and preserve the diff. Inspect the entire
`.agents/atlas/` change, including `checks.json`. At close, ask the human to
choose VCS reversion or explicit ratification via `user-direct`. Never revert
automatically. Content-addressed receipts need no cleanup after a revert.
