# Atlas schema

[Conventions](../CONVENTIONS.md) · [CLI](CLI.md) · [Verification](VERIFICATION.md) · [Workflows](WORKFLOWS.md)

## Storage and file formats

The target project's `.agents/atlas/` directory identifies the workspace.
Human-readable files in version control are the sole source of durable state.
Humans can read, edit, diff and merge them directly.

| Relative location | Contents |
| --- | --- |
| `compass/` | One file per area, including its requirements |
| `architecture/` | Modules, contracts and decisions |
| `knowledge/` | One `<topic>.md` per kebab-case topic |
| `tracker/` | Active issues (`I####`) and proposals (`P####`) |
| `archive/` | Flat collection of closed tracker files |
| `roadmap.md` | Optional single-file delivery roadmap (`## S#: <Title>` stages) |
| `checks.json` | Project check definitions, optional `global_inputs`, accepted bindings and manual sign-offs in standard JSON |
| `.cache/` | Local automated receipts and logs, excluded from version control |

Standalone entities use `<ID>-<slug>.md` with flat `---` frontmatter.
Resolve by exact ID prefix so renaming the readable slug preserves references.
Knowledge uses the topic slug alone. Requirements live inside their area;
roadmap stages live inside `roadmap.md`.

## Identifiers and lifecycles

IDs are immutable and never reused. Use [ID allocation and repair](CLI.md#id-allocation-and-repair)
for sequential IDs. Standalone numeric entity IDs have four digits.

| Entity | Pattern | Example | Lifecycle |
| --- | --- | --- | --- |
| Area | `A####` | `A0001` | `active → retired` (defaults to `active`; contains `R#` sections) |
| Requirement | `A####:R#` | `A0001:R3` | `draft → active → retired` |
| Module | `M####` | `M0001` | `proposed → accepted → superseded` |
| Boundary contract | `K####` | `K0001` | `proposed → accepted → superseded` |
| Decision record | `D####` | `D0001` | `proposed → accepted → superseded` |
| Issue | `I####` | `I0007` | `open → triaged → resolved` or `wontfix` |
| Proposal | `P####` | `P0012` | `open → accepted`, `deferred` or `rejected` |
| Roadmap stage | `S#` | `S1` | `planned → active → done` |
| Knowledge topic | kebab-case | `faust-runtime` | `current` or `stale` |
| Check | `chk-<slug>` | `chk-gain-clamp` | [Execution and coverage](VERIFICATION.md) |

### Relationships and triggers

Store relationships on the owning record in frontmatter or section metadata.
`arch` maps Compass to modules and contracts. `depends-on` and `forbids`
describe the module graph. `supersedes` points to an earlier decision,
`spawned` records resulting work, `affects` names impacted entities and
`refs` carries general references. Omit empty `supersedes: []`.

A target-state change records its [authorization](WORKFLOWS.md#target-state-changes)
in `trigger` (`user-direct`, `I####` or `P####`). An area can omit its own
trigger when its requirements carry theirs. A bootstrap or minimal module may
omit `trigger` (even when declaring `depends-on` or `forbids`). `atlas lint`
validates `trigger` syntax and referenced ID existence uniformly across all
files, regardless of how they were edited.

## Compass

Area frontmatter holds `id`, `title`, optional `status` (`active` or `retired`,
default `active`), optional `trigger`, and optional default `arch`. Retiring an
area requires all of its requirements to be `retired`.

In `A####-<slug>.md` each `## R#: <Title>` heading is immediately followed
by a tight metadata list with `- status:`, `- trigger:` and optional `- arch:`
and `- refs:`. The first blank line ends metadata. Prose and acceptance criteria
follow. Criteria are ordinary Markdown bullets without individual IDs.

The area supplies default `arch` references. A requirement's explicit `arch`
**replaces** the defaults in full. When Architecture is active, each effective
mapping includes at least one module. Contracts are optional. Resolve paths
through `path → module/contract → requirement` so siblings can have independent
scope.

## Architecture

### Path ownership

A module represents a crate or top-level code, build or packaging boundary.
Module frontmatter holds `id`, `title`, `paths`, optional `status` (defaults
to `accepted`), optional `trigger`, and optional `depends-on` / `forbids`.
Internal helpers stay in code.

Each path is a repository-relative file or directory prefix. Normalize trailing
`/` or `/**` and match whole path segments. `src/dsp` covers `src/dsp/mixer.py`
and excludes `src/dsp_old`. The longest matching prefix owns a file.
Nested modules therefore remove their subtrees from parent ownership.
Negative globs are unsupported. See [validation](CLI.md#validation-and-lint)
for carve-out warnings.

### Contracts and decisions

A cross-module contract (`K####-<slug>.md`) stores `id`, `title`, `status`,
optional `trigger` and `pointers: [<path::Symbol>...]` in frontmatter, with
responsibility and invariants in prose. Signatures stay in source code.
Decision records (`D####-<slug>.md`) store `id`, `title`, `status`, optional
`trigger`, optional `supersedes: [<D####...>]` and optional `refs` to preserve
architectural reasoning, including superseded choices.

## Knowledge and tracker

Knowledge frontmatter contains `title`, `kind`, optional `status` (defaults to
`current`), `affects: [<ID...>]`, optional `refs`, optional `topic` (if present,
must match the filename stem), plus kind-specific evidence keys:

| Kind | Frontmatter evidence keys |
| --- | --- |
| `external` | `source` with optional `version` or `date` |
| `observed` | Executed `reproduce` command with optional `vcs_rev` or `date` |
| `runbook` | Internal operational guidance for setup, subsets or debugging |

Each topic has one kind so local observations stay distinct from external claims.

Issues (`I####-<slug>.md`) store `id`, `title`, `status`, `priority` (`blocker`,
`normal` or `low`), optional `affects`, `refs` and `spawned`, and `resolution`
on close (evidence lives in prose). Proposals (`P####-<slug>.md`) store `id`,
`title`, `status` (`open`, `accepted`, `deferred` or `rejected`), optional
`affects`, `refs` and `spawned`, and `resolution` on close. Optional `affects`
and `refs` on tracker records may include Knowledge slugs. Closing an issue
(`resolved` or `wontfix`) or proposal (`accepted`, `deferred` or `rejected`)
records `resolution` and moves the file to `archive/`. Retired areas, retired
requirements and superseded decisions stay in place. See
[historical lookup](CLI.md#historical-lookup).

## Roadmap

Roadmap is optional and dormant until `.agents/atlas/roadmap.md` exists.
Each stage uses a `## S#: <Title>` heading immediately followed by a tight
metadata list with `- status:` (`planned`, `active` or `done`), `- trigger:`
and optional `- refs:` linking relevant IDs (`A####`, `M####`, `K####`,
`I####`, `P####`). The first blank line ends metadata; prose and exit-criteria
bullets follow.

## Check records

`checks.json` contains `schema_version`, optional top-level `global_inputs`
(array of repository-relative file or directory paths such as `Cargo.toml` or
`pyproject.toml`), and a `checks` array. Each check has `id`, `mode`, `tier`
(`work` or `release`), `reqs` and `accepted`. Link at least one requirement
through `reqs` or module through `enforces`. An architecture-only check uses
`reqs: []` and `spec_digests: {}`. An optional `runbook` names a Knowledge topic.

| Mode | Definition | Stored evidence |
| --- | --- | --- |
| `automated` | `argv`, `check_files`, optional `requires` | Accepted `def_digest`, `check_files_digest` and per-requirement `spec_digests`, local execution receipts |
| `manual` | Human `prompt`, no `argv` or `check_files` | Accepted `def_digest`, `spec_digests` and a versioned `manual_signoff` snapshot |

`def_digest` is the SHA-256 over the canonical check definition (`mode`, `tier`,
`argv`, `requires`, `check_files` list, `reqs`, `enforces`, `prompt`), excluding
purely informative or state fields (`runbook`, `accepted`, digests and
`manual_signoff`). When a `check_file` lies inside a module's owned `paths`
(such as inline tests), Atlas does not parse ASTs; `atlas lint` warns because
any edit to that file triggers `binding-stale`.

A manual snapshot stores `status` (`pass`, `fail` or `skipped`), `date`
(ISO-8601 `YYYY-MM-DD`), `direct_modules_digest`, `spec_digests`,
`prompt_digest` and `note` (required when `status` is `skipped`, optional
otherwise). Keep the snapshot independent of the current binding so accepting
a changed prompt or specification cannot revive an earlier pass.

### Local receipts and logs

Automated results are addressed by check ID and composite digest. In filenames
`<digest_hex>` omits the `sha256:` prefix.

- `.cache/receipts/<check_id>-<digest_hex>.json` stores `check_id`,
  `composite_digest`, `status`, `exit_code`, repository-relative `log_path`,
  `argv` and optional `reason` and `vcs_rev`. A blocked run has null
  `exit_code` and `log_path`.
- `.cache/logs/<check_id>-<digest_hex>.log` holds merged stdout and stderr.

[Verification](VERIFICATION.md#digest-inputs) defines which inputs make a receipt current.
