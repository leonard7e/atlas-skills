# Atlas CLI

[Conventions](../CONVENTIONS.md) · [Schema](SCHEMA.md) · [Verification](VERIFICATION.md) · [Workflows](WORKFLOWS.md)

One executable, `atlas`, lives on `PATH`. Implementation belongs in `cli/`.
Help, `atlas guide` and validation errors explain fields, transitions and triggers.

## Write boundary

- Edit small plain-text Markdown files (`compass/`, `architecture/`, `knowledge/`,
  `tracker/`, `roadmap.md`) directly, allocating IDs with `atlas next-id` and
  validating with `atlas lint`.
- **`checks.json` is strictly CLI-only** (`atlas check add|set|remove`,
  `atlas accept`, `atlas run-checks`, `atlas show`) so large check definitions
  never flood session context.
- Dedicated CLI write commands exist only where atomicity, mechanics or gating
  apply: `init`, `check add|set|remove`, `accept`, `issue close`,
  `proposal close` and `repair-id`.

## Reasoning-safe output

- **Never truncate or drop:** exact counts, `⚠` risk markers, every `failing`,
  `blocked` or `binding-stale` check, every `blocker` issue, and one-line
  references (`ID + Title`) to affected modules, contracts (`K####`), decisions
  (`D####`, including superseded tombstones) and Knowledge (`affects`).
- **Aggregate only high-volume, low-signal data:** raw command logs (one
  representative tail per invocation: last 40 lines / 4 KiB + total line count
  + `log_path`), passing checks (`pass: N`), large file lists (`Unmapped paths`
  and per-module file lists grouped by directory or module), linked neighbors
  (one-line reference at most), `checks.json` (CLI-only), and overly broad
  `find` queries (`> 50` matches → domain counts plus a narrowing hint referencing
  `--domain`, `--regex` and `--all`).
- **Filter before truncating:** Rather than introducing new hard truncation
  thresholds, read and check commands accept composable case-insensitive regex
  and structural filters (`--regex`/`-E`, `--match <regex>`, `--domain`,
  `--scope`, plus `atlas log`) to narrow large outputs. Invalid regexes or
  unknown scope IDs exit `1`.

Only expand bodies requested by ID or topic. Always count each warning category
separately.

## Workspace initialization

`atlas init [--with-skills] [--vendor-cli]` establishes the
[workspace](SCHEMA.md#storage-and-file-formats) and maintains only a one-line
pointer and repository language in the project's existing `AGENTS.md`. For Git
and jj it writes `/.cache/` as the sole line of `.agents/atlas/.gitignore`.
Other backends use their native ignore rules.

`atlas install-skills [--target <dir>] [--vendor-cli] [--uninstall]` copies the
six flat Atlas skills into `<repo>/.agents/skills/<skill>/SKILL.md` (so
repo-local agents such as Antigravity discover them directly from VCS without
touching `.agents/atlas/`). `--vendor-cli` optionally vendors the stdlib CLI
into `.agents/bin/atlas` for self-contained remote environments.

## On-demand guides

```text
atlas guide [<compass|arch|knowledge|tracker|audit|checks>]
```

Without an argument, `atlas guide` lists available topics in one line each.
With a topic, it prints a compact (~40–60 line) step-by-step recipe and one
minimal copy-paste example for that domain. `atlas lint` and CLI validation
errors emit targeted `atlas guide <topic>` hints so workflows stay discoverable
without bloating skill files.

## Read operations

| Invocation | Result |
| --- | --- |
| `atlas status [--summary] [--issues] [--failing] [--stale] [--unverified] [--scope <id...>] [--match <regex>]` | Default to the compact summary (`--summary` is an explicit alias for the default): `⚠ duplicate IDs detected — run atlas lint` if any collision exists (global, checking `archive/` filenames too), active roadmap stage (one line, if present), optional `Scope:` header when `--scope` is set, active area and module IDs + titles, exact counts (requirements, coverage, checks including `code-stale`, issues, open proposals) and lossless risk IDs (`blocker` issues and `failing`/`blocked`/`binding-stale` checks). `--scope` (`A####`, `A####:R#`, `M####`, `K####`) and `--match <regex>` (case-insensitive on ID/title) apply uniformly to both the default summary and filtered list views. List views are not hard-truncated; large unfiltered lists may append a one-line filter hint. `--unverified` matches `unverified`, `observed` and `bound`. |
| `atlas find <query> [--domain <name...>] [--regex\|-E] [--all]` | Case-insensitive tokenized substring AND search across active titles and bodies, including requirements and roadmap stages. `--domain` restricts matching to one or more domains (`compass`, `architecture` or alias `arch`, `decisions`, `knowledge`, `tracker`, `roadmap`). `--regex`/`-E` interprets `<query>` as a case-insensitive regular expression. Return IDs or topics and titles, plus matching superseded decision tombstones. Above 50 matches (unless `--all` is passed), return domain counts and a narrowing hint citing `--domain`, `--regex` and `--all`. |
| `atlas show <id\|topic...> [--summary] [--match <regex>]` | Full requested entries with **file path and line range** for Markdown edits (omitted for CLI-only `chk-<slug>`, which shows live drift/receipt status instead), plus one-line references to active neighbors, checks, `refs` decisions and `affects` Knowledge. For requirements, resolve inherited `arch` and display derived coverage. For areas, show active `R#` in full and `retired` as one-line tombstones (`--summary` omits requirement bodies; `--match <regex>` filters displayed `R#` sections on ID, title or body while preserving file/line ranges). Supports `A####`, `A####:R#`, `M####`, `K####`, `D####`, `I####`, `P####`, `S#`, `chk-<slug>` and Knowledge topics. |
| `atlas log <chk-id> [--match <regex>] [-C <N>] [--max-matches <N>] [--count] [--tail <N>] [--head <N>] [--lines <A:B>]` | Read-only inspection of cached logs under `.agents/atlas/.cache/logs/` for an automated check. Without filter flags, print the safe tail (last 40 lines / 4 KiB), total line count, repository-relative `log_path`, and a one-line filter hint. If no log exists for the current `composite_digest`, fall back to the latest cached log for `<chk-id>` with `⚠ showing latest cached log (receipt is stale)` (exit `1` if no cached log exists or the regex/range is invalid). `--match <regex>` prints 1-based line-numbered matches (case-insensitive, with optional `-C <N>` context lines, combinable with `--tail`/`--head`). `--max-matches <N>` caps `--match` to the first `N` matching hits (before `-C` context expansion) with a one-line notice when more matches exist. `--count` prints only the count of matching lines (or lines in range when `--match` is omitted) without printing log content. `--lines <A:B>` prints 1-based inclusive line ranges. |

### Historical lookup

Default reads, search and hygiene lint skip archived tracker entries. Routine
duplicate detection scans `archive/` filenames (`<ID>-<slug>.md`) without
reading archived bodies; explicit `show <ID>`, `next-id`, `repair-id` and
`atlas lint` inspect archived records as needed. Filter retired requirements
from active results.

Derive one-line decision summaries from reverse `supersedes` edges, for example
`D0001 [superseded by D0002]: <title>`. Include these for matching historical
decisions in `find` and alongside replacing decisions in `show` and `affected`.
Explicitly showing a superseded decision returns that header and its historical body.

## Impact

```text
atlas affected [--paths <path...|changed>] [--base <rev>] [--scope <id...>] [--depth N] [--summary|--details]
```

Omitting `--paths` defaults to `--paths changed`. `--paths changed` is
informational and exits `0` (in a non-VCS directory it exits nonzero with
guidance to pass explicit `--paths`). With `--base`, include changes from the
merge base of `<rev>...HEAD` plus working-tree edits. Core checks operate on
files and hashes. Use a thin optional VCS helper for change discovery and
ignore-aware file listing only for backends needed by projects.

### Report contents

- On duplicate IDs anywhere, including the archive, prepend
  `⚠ duplicate IDs detected — run atlas lint`.
- Separate direct `Touched modules: M#### (Title), ...` from downstream
  `depends-on` dependents and modules with `forbids` edges targeting a touched
  module. `--depth N` limits downstream display and defaults to `1`. List
  affected requirements (`A####:R#` with derived coverage), linked decisions
  (with superseded tombstones) and anchored Knowledge as one-line references.
- Evaluate check-file, specification, definition (`def_digest`), `global_inputs`
  and prompt drift globally, even for Atlas-only edits. Count every invalidated
  check regardless of depth. Separate stale code, changed bindings (naming the
  drifted artifact) and expired manual approvals. Unaffected downstream manual
  checks are neutral.
- List changed `global_inputs` separately (`Global inputs:`). List other files
  outside module ownership under `Unmapped paths:` without a warning, grouping
  large lists by directory. Exclude registered `check_files`, `global_inputs`
  and `.agents/atlas/` from `Unmapped paths:`.
- `--summary` omits file lists and summarizes routine `code-stale` and
  `affected unrun bound` check lists as counts broken down by tier
  (`work` / `release`) while keeping `Touched modules`, `⚠` markers, and every
  `failing`, `blocked` and `binding-stale` check lossless. `--details`
  enumerates all affected files and checks, including invalidations beyond the
  displayed dependency depth. `--scope` remains strictly a boundary-breach
  check (it does not filter out-of-scope results).

### Attention markers

Use `⚠` for the duplicate header and these risks only.

- Accepted check definitions, check files or normative requirement/contract text
  changed (`⚠ check definition modified`, `⚠ check files modified`,
  `⚠ spec modified`, or combined `⚠ check files / spec modified`).
- Affected checks remain `bound`, `code-stale`, `binding-stale`, `blocked` or
  `failing`.
- A file referenced by a boundary pointer changed.
- Tracked Atlas files changed. Show them in a separate short block (not
  duplicated as `--scope` violations). Cache writes never trigger this warning.
- The caller supplied `--scope` and non-Atlas edits exceed it (listing offending
  paths or directory summaries; changed `global_inputs` such as `pyproject.toml`
  count as non-Atlas edits and surface here as out-of-scope). Scope expansion:
  - `M####`: files owned by `M####` plus `check_files` of checks enforcing `M####` or covering requirements whose effective `arch` includes `M####` (excluding transitive dependencies and Atlas state).
  - `K####`: files referenced by `K####` `pointers` plus files owned by modules linked via requirements or checks referencing `K####`.
  - `A####`: union of scopes for all active `R#` in `A####`.
  - `A####:R#`: files owned by `R#`'s effective `arch` modules, `pointers` of its effective `K####` contracts, and `check_files` of checks referencing `A####:R#`.

## Running checks

```text
atlas check add <chk-id> --mode automated|manual --tier work|release [--reqs <id...>] [--enforces <id...>] [--argv <arg...>] [--check-files <path...>] [--requires <cmd...>] [--prompt <text>] [--runbook <topic>]
atlas check set <chk-id> [--tier ...] [--reqs ...] [--enforces ...] [--argv ...] [--check-files ...] [--requires ...] [--prompt ...] [--runbook ...]
atlas check remove <chk-id>
atlas check global-inputs [--set <path...> | --clear]
atlas run-checks [--tier work|all] [--check <id...>] [--affected] [--scope <id...>] [--match <regex>] [--base <rev>] [--force]
atlas accept <chk-id...> [--manual pass|fail|skipped [--note "..."]]
```

`atlas check add` registers an unaccepted candidate (`accepted: false`).
`atlas check set` updates fields on an existing check without modifying
accepted digests (any definition change therefore surfaces as `binding-stale`).
`atlas check remove` deletes a check entry from `checks.json`.
`atlas check global-inputs` inspects or updates top-level `global_inputs`.

`atlas run-checks` runs `work` checks by default. `--tier all` adds release
checks. `--check` selects explicit checks and is required to run unaccepted
candidates (`accepted: false`). Within the chosen `--tier`,
`--affected [--base <rev>]` selects bound checks whose actual
[digest inputs](VERIFICATION.md#digest-inputs) (`M####`, transitive
`depends-on`, `forbids` targets, `K####` pointers, `check_files`,
`global_inputs`) intersect the changed paths or whose per-requirement
`spec_digests` / `def_digest` drifted, **plus** any currently `code-stale`,
`binding-stale` or `failing` bound checks in that tier. `--scope <id...>`
(`A####`, `A####:R#`, `M####`, `K####`) and `--match <regex>` (case-insensitive
filter on check ID) further narrow selection within the chosen `--tier`
(combinable with `--affected`) and select **only** `accepted: true` checks;
unaccepted candidates still require explicit `--check <id>`. Reuse matching
cached passes unless `--force` is set. Follow
[execution rules](VERIFICATION.md#check-execution) for prerequisites and evidence.

After [human approval](WORKFLOWS.md#human-decisions), `atlas accept` updates
`accepted: true`, `def_digest`, `check_files_digest` and `spec_digests` for the
selected bindings in tracked `checks.json` in one call. Preserve unrelated
entries and their formatting to keep diffs local. `--manual` also records
the human's result and snapshot (`--note` is required for `skipped`). Approval
relies on the caller or a harness command policy. The
[tracked Atlas warning](#attention-markers) still shows the edit while it is in
the inspected diff.

### Output and exit codes

Exit codes describe execution. Report derived requirement coverage separately.
Put `⚠ binding-stale (pass)` or `binding-stale (fail)` in the summary whenever
applicable. With digest drift and a missing tool show
`binding-stale (blocked: ...)` or `code-stale (blocked: ...)`.

Group results by status (`pass`, `fail`, `blocked`, `skipped`). Summarize
automated passes as `pass: N`; list every `fail`, `blocked` (with reason) and
`binding-stale` check explicitly. Manual checks show `manual-pass`,
`manual-fail`, `manual-skipped`, `manual-pending` or `manual-stale`.
Architecture checks show `enforces: M#### — <status>`. For failures, print one
representative log tail for the first failing **automated** check with a log
(even if a `manual-fail` precedes it; last 40 lines, at most 4 KiB) with a
one-line footer hint pointing to `atlas log <chk-id> --match <regex>`, and print
total line count + repository-relative `log_path` for every failing automated
check. Retain each full log locally.

| Exit | Condition |
| --- | --- |
| `1` | Any failure, including `binding-stale (fail)` and current `manual-fail` |
| `2` | At least one blocked check and no failure |
| `0` | Neither failure nor blockage, including a passing run against a stale binding, `manual-pending` or `manual-stale` |

## ID allocation and repair

```text
atlas next-id <A|M|K|D|I|P|S>
atlas repair-id <old-path> <new-id>
```

`next-id` computes the maximum ID of the requested type across active and
archived records (or `roadmap.md` for `S`) plus one. It is read-only and
available during collisions. Parallel branches can mint the same ID. Every
lookup of an ambiguous ID fails nonzero and lists all colliding paths.

Preserve the archived, mainline or historically referenced identity. Allocate
a fresh ID for the incoming record. `repair-id` takes a repository-relative
`<old-path>` and alone bypasses the global duplicate write block. It renames
the selected file, updates its `id` and lists all inbound pointers (`trigger`,
`refs`, `affects`, `arch`, `depends-on`, `forbids`, `supersedes`, `spawned` and
`checks.json`) for human review.

## Tracker closure

```text
atlas issue close <I####> --status resolved|wontfix --resolution "<text>" [--spawned <id...>]
atlas proposal close <P####> --status accepted|deferred|rejected --resolution "<text>" [--spawned <id...>]
```

Closing an issue (from `open` or `triaged`) or proposal atomically updates its
`status`, `resolution` (and optional `spawned`), creates `archive/` on demand,
and moves the file from `tracker/` to `archive/`. Creating or triaging tracker
records is done via direct Markdown edits plus `atlas next-id` and `atlas lint`.

## Validation and lint

`atlas lint` validates the entire workspace and exits `1` on integrity errors
and `0` for warnings alone. CLI write commands block on invalid schema, broken
links or ID collisions, subject to the [repair exception](#id-allocation-and-repair).
Working-tree discrepancies produce non-blocking warnings. Emit targeted
`atlas guide <topic>` hints alongside actionable error messages.

- Validate `trigger` syntax (`user-direct`, `I####`, `P####`) and referenced ID
  existence uniformly across all files, including archived tracker IDs (warn if
  an active record references a `wontfix`, `rejected` or `deferred` tracker ID
  as its `trigger`). Archived tracker IDs remain valid in `refs`, `affects` and
  `spawned`.
- Validate `P####` tracker files and optional `roadmap.md` (`S#` headings,
  status, trigger and `refs`).
- Flag active references to retired or superseded records (exempting
  `supersedes` edges), retiring an area with non-retired requirements, missing
  module paths, identical path prefixes and missing files or token-boundary
  symbols in contract pointers.
- Warn (non-blocking) when a registered `check_file` lies under a module's
  owned `paths` (inline tests trigger `binding-stale` on any edit to that file).
- With Architecture active, flag requirements lacking a module. Flag a
  parent-module mapping whose linked contract points into a carved-out child.
  When a nested module carves out paths from a parent, emit the non-blocking
  warning `⚠ M#### carves out paths from M#### — review affected R#, K#### pointers, and add depends-on only if parent uses child`.
- During partial adoption, an orphan module is informational. It has no
  requirement references and no incoming `enforces`, `forbids` or accepted
  decision `refs`. Group multiple informational orphan module notices
  losslessly into one compact line listing all orphan module IDs. Surface
  orphan drafts and high untriaged issue counts as hygiene indicators without
  quotas.
