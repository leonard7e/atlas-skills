# Atlas verification

[Conventions](../CONVENTIONS.md) · [Schema](SCHEMA.md#check-records) · [CLI](CLI.md#running-checks) · [Workflows](WORKFLOWS.md#human-decisions)

A passing command answers “Did this run succeed?” Acceptance answers “Does
this check demonstrate the intended behavior?” Coverage needs both answers
for the current inputs.

## Check execution

Bind checks to requirements or to modules whose architecture rules they enforce.
For example, a project import linter can enforce a module's `forbids` rule.
Mode describes how to obtain evidence. Tier selects the daily `work` set or
additional `release` checks.

- **Automated.** Register one canonical `argv` that prepares prerequisites and
  normalizes exit codes. Zero means `pass`, any other exit means `fail`.
  Only registered runs produce receipts. Unaccepted candidate checks
  (`accepted: false`) run only when explicitly targeted via `--check <id>`.
  Project scripts own complex orchestration.
- **Blocked.** Check `requires` on `PATH` and the availability of `argv[0]`.
  Missing prerequisites, hosts or devices block verification. Recheck availability
  on the next run even if a blocked receipt exists.
- **Manual.** Present the prompt to a human. Only an explicit sign-off supplies
  manual evidence. Preserve its [snapshot](SCHEMA.md#check-records) separately.
- **Skipped.** A skip requires an explicit justification and supplies no pass.

Check runs must leave tracked files untouched. Capture merged output in the
[local log](SCHEMA.md#local-receipts-and-logs) and keep failure artifacts in
VCS-ignored locations. The [CLI](CLI.md#running-checks) bounds terminal output.

## Acceptance and invalidation

An initial binding requires human confirmation of the check and its target.
Record accepted digests (`def_digest`, `check_files_digest` and `spec_digests`)
in version control. Re-evaluate the current working tree, including uncommitted
changes and human edits, whenever determining whether evidence still applies.

| Cause | Consequence | Recovery |
| --- | --- | --- |
| Module code inputs, contract pointers or top-level `global_inputs` changed and only an older receipt exists | `code-stale` | Rerun the automated check. No new binding approval is needed. |
| Accepted `def_digest`, `check_files_digest` or `spec_digests` changed (including `argv`, `tier`, `requires`, `reqs`, `enforces`, `check_files` or manual `prompt`) | `binding-stale` | Review the change and confirm the binding through `atlas accept`. |
| Direct module inputs for a manual sign-off changed | Earlier sign-off no longer applies | Obtain a current human sign-off. |

Top-level `global_inputs` changes trigger `code-stale` only, never
`binding-stale`. If a `check_file` lies inside a module's owned `paths` (inline
tests), any edit to that file changes `check_files_digest` and triggers
`binding-stale`.

A changed binding can still be tested. Store the result under the current
digest and expose both the execution outcome and stale binding (for example
`binding-stale (pass)` or `binding-stale (fail)`). Even a passing run leaves
the binding stale until confirmed. Refreshing a binding alone cannot renew an
expired manual sign-off.

## Coverage

Coverage is derived per requirement from its linked checks using strict
precedence (highest matching row wins):

| Priority | State | Condition |
| --- | --- | --- |
| 1 | `failing` | Any bound check fails at its current digest, including `binding-stale (fail)` and a current manual `fail`. Always dominates `stale`, `work-ok` and `bound`. |
| 2 | `verified` | At least one check is bound, and every bound check (`work`, `release` and `manual`) has an intact binding and currently passes. |
| 3 | `work-ok` | No bound check is `failing`; at least one `work` check is bound and every bound `work` check has an intact binding and currently passes; remaining `release` or `manual` checks are pending (`bound`), `stale`, `blocked` or `skipped`. |
| 4 | `stale` | Bound checks exist, none are `failing`, `verified`/`work-ok` are not met, and at least one bound check is `binding-stale`, `code-stale`, `blocked`, `skipped` or has an expired manual sign-off. |
| 5 | `bound` | Bound checks exist with intact bindings, none are `failing`, `stale`, `blocked` or `skipped`, and at least one lacks a current receipt or sign-off (e.g. a fresh worktree). |
| 6 | `observed` | No checks are bound, and at least one candidate check (`accepted: false`) passed at its current digest. |
| 7 | `unverified` | No bound checks and no passing candidate check. |

For a run against a stale binding, the binding remains stale even when the
execution fails (`binding-stale (fail)` still rolls up to `failing`).

## Digest inputs

### Canonical serialization

Format all digests as `sha256:<lowercase-hex>`.

- **File sets** (`check_files_digest`, `direct_modules_digest`, code inputs,
  `global_inputs`): sort repository-relative POSIX paths (`/` separators) in
  lexicographic byte order. Hash each file's raw bytes once (`file_sha256`),
  then hash lines of `<relpath>\0<file_sha256>\n` (an empty file set hashes
  empty bytes `""`). Including relative paths ensures renames change the digest
  while allowing unchanged file digests to be reused across checks.
- **Check definition (`def_digest`)**: SHA-256 over canonical UTF-8 JSON
  (sorted keys, compact `,` and `:` separators) of `mode`, `tier`, sorted
  `reqs`, sorted `enforces` (omitted list fields normalize to `[]`), plus `argv`
  (exact order), sorted `requires` and sorted `check_files` for `automated`, or
  normalized `prompt` (LF line endings, trailing whitespace trimmed per line
  and stripped) for `manual`. Omit `runbook`, `accepted`, digests and
  `manual_signoff`.
- **Manual prompt (`prompt_digest`)**: SHA-256 over the normalized `prompt`
  stored independently inside `manual_signoff`.

### Normative specification

Normalize text by converting line endings to LF, trimming trailing whitespace
on each line, and stripping leading/trailing blank lines. For each
`spec_digests[req_id]`, compute SHA-256 over canonical UTF-8 JSON (sorted keys,
compact separators) of `{"title": <req title without ## R#:>, "body": <req body
and acceptance bullets>, "contracts": [{"id": <K####>, "title": <contract title>,
"body": <contract prose and invariants>}, ...]}` ordered by contract ID.
Exclude area prose, `status`, `trigger`, `arch` and `refs` metadata, and
contract `pointers`. A symbol rename alone therefore does not change the
specification digest.

### Automated evidence

The `composite_digest` is SHA-256 over canonical UTF-8 JSON containing
`def_digest`, `check_files_digest`, `spec_digests` (sorted by requirement ID),
`code_files` (sorted `[relpath, file_sha256]` pairs) and `global_inputs`
(sorted `[relpath, file_sha256]` pairs, omitted when empty). `code_files`
collects:

- Files [owned](SCHEMA.md#path-ownership) by direct requirement modules or
  `enforces` modules and their transitive `depends-on` dependencies.
- For enforcement checks, files owned by `forbids` target modules as well.
- Files referenced by linked contract pointers, including files outside the
  owning modules.

Reuse each unchanged file's digest across checks within an invocation.
Invalidation alone runs no checks. Reuse a cached pass only for the same
check ID and `composite_digest`. Distinguish `code-stale` from `bound` by
checking whether `.cache/receipts/<check_id>-*.json` contains an older receipt
for a different digest.

### Manual evidence

Compare only the deduplicated files of direct owning modules (from `reqs`
effective `arch` and/or `enforces`, excluding `depends-on` and `global_inputs`,
serialized as `direct_modules_digest`), the `spec_digests` and `prompt_digest`.
A change confined to a transitive dependency or `global_inputs` can expire
automated evidence while leaving a manual sign-off current.

### File selection

Always exclude `.agents/`, `.git/` and `.jj/` from module hashing. This keeps
receipt and log writes from invalidating their own inputs. The optional VCS
helper lists tracked and non-ignored working-tree files, for example with
`git ls-files --cached --others --exclude-standard`. The fallback excludes
dot-directories and `target`, `build`, `dist`, `node_modules`, `__pycache__`
and `.venv`.
