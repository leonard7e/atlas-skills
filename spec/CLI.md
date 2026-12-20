# Atlas CLI

[Conventions](../CONVENTIONS.md) · [Schema](SCHEMA.md) · [Verification](VERIFICATION.md) · [Workflows](WORKFLOWS.md)

The design exposes one executable, `atlas`, on `PATH`. CLI logic belongs in
`cli/`. Help and actionable validation errors explain fields, transitions and
trigger requirements. The commands below describe the design surface.
Domain-specific create and amend syntax will be specified incrementally.

## Workspace initialization

`atlas init` establishes the [workspace](SCHEMA.md#storage-and-file-formats)
and maintains only a one-line pointer and repository language in the project's
existing `AGENTS.md`. For Git and jj it writes `/.cache/` as the sole line of
`.agents/atlas/.gitignore`. Other backends use their native ignore rules.

## Read operations

| Invocation | Result |
| --- | --- |
| `atlas status [--summary]` | With `--summary`, active area and module IDs and titles plus requirement, coverage, issue and open proposal counts. Omit individual requirement and proposal lists. |
| `atlas find <query>` | Search active titles and bodies, including requirement sections. Include matching superseded decision summaries. |
| `atlas show <id\|topic...>` | Full requested entry with active neighbors, bound checks, decisions linked by `refs` and Knowledge linked by `affects` with version, revision or date anchors. For a requirement, include resolved module paths, live coverage and check metadata. |

### Historical lookup

Default reads, search and hygiene lint skip archived tracker entries. Explicit
`show <ID>`, duplicate detection, ID allocation and historical issue trigger
validation include the archive. Filter retired requirements from active results.

Derive one-line decision summaries from reverse `supersedes` edges, for example
`D0001 [superseded by D0002]: <title>`. Include these for matching historical
decisions in `find` and alongside replacing decisions in `show` and `affected`.
Explicitly showing a superseded decision returns that header and its historical body.

## Impact

```text
atlas affected [--paths <path...|changed>] [--base <rev>] [--scope <id...>] [--depth N] [--summary]
```

`--paths changed` is informational and exits `0`. With `--base`, include
changes from the merge base of `<rev>...HEAD` plus working-tree edits. Core
checks operate on files and hashes. Use a thin optional VCS helper for change
discovery and ignore-aware file listing only for backends needed by projects.

### Report contents

- On duplicate IDs anywhere, including the archive, prepend
  `⚠ duplicate IDs detected — run atlas lint`.
- Separate direct `Touched modules: M#### (Title), ...` from downstream
  `depends-on` dependents. `--depth N` limits downstream display and defaults
  to `1`. Include linked decisions and anchored Knowledge as in `show`.
- Evaluate accepted check-file, specification and prompt digests globally,
  including edits confined to Atlas state. Report **every invalidated check**
  regardless of depth. Show unaffected downstream manual checks neutrally.
- List other files outside module ownership under `Unmapped paths:` without a
  warning. Exclude registered `check_files` and `.agents/atlas/` from this list.
- `--summary` omits per-file lists.

### Attention markers

Use `⚠` for the duplicate header and these risks only.

- Accepted check files or normative requirement or contract text changed
  (`⚠ check files / spec modified`, or `⚠ spec modified` for specification drift).
- Affected checks remain stale or failing.
- A file referenced by a boundary pointer changed.
- Tracked Atlas files changed. Show them in a separate short block. Cache writes
  never trigger this warning.
- The caller supplied `--scope` and edits exceed it. Accept module, contract,
  area and requirement IDs. Module scope includes its own files and bound
  check files, excluding transitive dependencies and Atlas state.

## Running checks

```text
atlas run-checks [--tier work|all] [--check <id...>] [--affected] [--force]
atlas accept <chk-id...> [--manual pass|fail|skipped [--note "..."]]
```

Run `work` checks by default. `--tier all` adds release checks. `--check` selects
explicit checks. `--affected` selects checks on directly touched modules and
downstream dependents while retaining the chosen tier. Reuse matching cached
passes unless `--force` is set. Follow [execution rules](VERIFICATION.md#check-execution)
for prerequisites and evidence.

After [human approval](WORKFLOWS.md#human-decisions), a single `atlas accept`
invocation records or refreshes binding digests in tracked `checks.json`.
`--manual` also records the human's result and snapshot. The CLI relies on
the caller for approval. Where the harness supports command-specific approval,
projects can require it for each `atlas accept` invocation.

Even after a stale binding is refreshed, edits to `checks.json` remain
visible in the VCS diff and the [tracked Atlas changes warning](#attention-markers)
while they are part of the inspected changes.

### Output and exit codes

Report per-check `pass`, `fail`, `blocked` or `skipped` and the resulting
requirement coverage. Include the reason when blocked. For manual checks
show `manual-pass`, `manual-pending` or `manual-stale` as applicable.
For architecture-only checks show `enforces: M#### — <status>`.

Print a single status line on success. On failure include the total line count,
the tail bounded by **both 40 lines and 4 KiB**, and the repository-relative
`log_path`. For an outdated binding print `binding-stale (pass)` or
`binding-stale (fail)` and explicitly summarize stale coverage. With digest
drift and a missing tool show `stale (blocked: ...)`.

| Exit | Condition |
| --- | --- |
| `1` | Any failure, including `binding-stale (fail)` |
| `2` | At least one blocked check and no failure |
| `0` | Neither failure nor blockage, including a passing run against a stale binding |

## ID allocation and repair

```text
atlas next-id <A|M|K|D|I>
atlas repair-id <old-path> <new-id>
```

`next-id` computes the maximum ID of the requested type across active and
archived records plus one. It is read-only and available during collisions.
Parallel branches can mint the same ID. Every lookup of an ambiguous ID fails
nonzero and lists all colliding paths, including lookups through `--trigger`.

Preserve the archived, mainline or historically referenced identity. Allocate
a fresh ID for the incoming record. `repair-id` alone bypasses the global
duplicate write block. It renames the selected file, updates its `id` and
lists inbound `trigger`, `refs` and `spawned` pointers for human review.

## Record changes

```text
atlas link <src> <rel> <dst> [--trigger <...>]
atlas unlink <src> <rel> <dst> [--trigger <...>]
atlas knowledge add|refresh
atlas issue create|triage|close
```

`link` and `unlink` edit [typed relationships](SCHEMA.md#relationships-and-triggers)
on the owning entity. Active-project target writes require
`--trigger <I####|P####|user-direct>` under the [authorization rules](WORKFLOWS.md#target-state-changes).
Knowledge changes follow the [evidence rules](WORKFLOWS.md#adoption-and-drift-audits).
Issue creation allocates the next ID unless supplied. Closing as `resolved`
or `wontfix` archives the file.

## Validation and lint

Every write blocks on invalid local schema, trigger metadata, frontmatter
links or ID uniqueness, subject to the [repair exception](#id-allocation-and-repair).
Working-tree discrepancies produce non-blocking warnings during writes and
remain visible at close. `atlas lint` exits `1` on integrity errors and `0`
for warnings alone.

- Flag active references to retired or superseded records, missing module
  paths, identical path prefixes and missing files or token-boundary symbols
  in contract pointers.
- With Architecture active, flag requirements lacking a module. Flag a
  parent-module mapping whose linked contract points into a carved-out child.
  When creating a nested module, emit the non-blocking warning
  `⚠ M#### carves out paths from M#### — review affected R#, K#### pointers, and add depends-on only if parent uses child`.
- During partial adoption, an orphan module is informational. It has no
  requirement references and no incoming `enforces`, `forbids` or accepted
  decision `refs`. Surface orphan drafts and high untriaged issue counts as
  hygiene indicators without quotas.
