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
  Only registered runs produce receipts. Project scripts own complex orchestration.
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
Record accepted digests in version control. Re-evaluate the current working
tree, including uncommitted changes and human edits, whenever determining
whether evidence still applies.

| Cause | Consequence | Recovery |
| --- | --- | --- |
| Code inputs changed and only an older receipt exists | `code-stale` | Rerun the automated check. No new binding approval is needed. |
| Accepted check files, normative specification or manual prompt changed | `binding-stale` | Review the change and confirm the binding through `atlas accept`. |
| Direct module inputs for a manual sign-off changed | Earlier sign-off no longer applies | Obtain a current human sign-off. |

A changed binding can still be tested. Store the result under the current
digest and expose both the execution outcome and stale binding. Even a passing
run leaves the binding stale until confirmed. Refreshing a binding alone
cannot renew an expired manual sign-off.

## Coverage

Coverage is derived per requirement from the available evidence.

| State | Meaning |
| --- | --- |
| `unverified` | No evidence establishes coverage. |
| `observed` | A candidate check passed and has never been accepted. |
| `bound` | The accepted binding is intact and no local receipt exists yet for the check ID, as in a fresh worktree. |
| `failing` | A bound check failed at the current digest. |
| `work-ok` | At least one work check is bound and all bound work checks pass. Release or manual checks remain pending, stale or blocked. |
| `verified` | At least one check is accepted and every bound check, including release and manual checks, currently passes. |
| `stale` | Previously applicable evidence or a binding has lost validity as described above. |

For a run against a stale binding, the binding stays stale even when the
execution fails. Aggregation across conflicting checks is an
[open decision](../CONVENTIONS.md#contract-questions).

## Digest inputs

### Normative specification

For each `spec_digests[req_id]` compute SHA-256 over the requirement title,
body and acceptance bullets plus the prose and invariants of linked contracts
in contract ID order. Normalize line endings to LF and trim trailing whitespace.
Exclude `status`, `trigger`, `arch` and `refs` metadata and contract `pointers`.
A symbol rename alone therefore does not change the specification digest.

### Automated evidence

The composite digest covers the check files, specification digests and the
following code inputs.

- Files [owned](SCHEMA.md#path-ownership) by direct requirement modules or
  `enforces` modules and their transitive `depends-on` dependencies.
- For enforcement checks, files owned by `forbids` target modules as well.
- Files referenced by linked contract pointers, including files outside the
  owning modules.

Reuse each unchanged file's digest across checks within an invocation.
Invalidation alone runs no checks. Reuse a cached pass only for the same
check ID and digest.

### Manual evidence

Compare only the direct owning modules' own files, the specification digests
and the prompt digest. A change confined to a transitive dependency can expire
automated evidence while leaving a manual sign-off current.

### File selection

Always exclude `.agents/`, `.git/` and `.jj/` from module hashing. This keeps
receipt and log writes from invalidating their own inputs. The optional VCS
helper lists tracked and non-ignored working-tree files, for example with
`git ls-files --cached --others --exclude-standard`. The fallback excludes
dot-directories and `target`, `build`, `dist`, `node_modules`, `__pycache__`
and `.venv`.
