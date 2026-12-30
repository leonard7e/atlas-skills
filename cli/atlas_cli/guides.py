"""On-demand domain guides (`atlas guide [<topic>]`) for progressive disclosure."""

from __future__ import annotations

import sys

TOPIC_SUMMARIES: dict[str, str] = {
    "compass": "Areas (A####), requirements (A####:R#), and optional roadmap.md (S#)",
    "arch": "Modules (M####), boundary contracts (K####), and decision records (D####)",
    "knowledge": "External sources, reproducible observations, and runbooks (<topic>.md)",
    "tracker": "Issues (I####) and human-initiated proposals (P####) + atomic closure",
    "audit": "Incremental adoption (adopt) and scoped drift audits (converge)",
    "checks": "CLI-only checks.json management, running checks, and human acceptance",
}

GUIDES: dict[str, str] = {
    "compass": """\
# Atlas Guide: Compass & Optional Roadmap

## Steps
1. Allocate an Area ID with `atlas next-id A` (requirements `R#` are local to their Area file).
2. Edit `.agents/atlas/compass/A####-<slug>.md` directly; keep Compass path-free.
3. Set area default `arch: [M####, ...]` in frontmatter. Remember: an explicit `- arch:` on a requirement **replaces** the area default in full (it does not merge).
4. For larger new features, write new requirements with `- status: draft` and get one combined human intent checkpoint before flipping to `active`.
5. Amend requirements in place when identity continues (`trigger: user-direct`, `I####`, or `P####`). Use `retired` when dropping or splitting a concept; retiring an area requires all its requirements to be `retired`.
6. Optional `roadmap.md` (`S#`) stays dormant unless already present or requested by the user (`atlas next-id S`).
7. Validate with `atlas lint`, then inspect `atlas affected --paths changed`. Skip premature `atlas run-checks` on pure spec-draft turns before code changes.

## Minimal Area Example (`.agents/atlas/compass/A0001-gain-control.md`)
```markdown
---
id: A0001
title: Gain Control
status: active
arch: [M0001]
---

## R1: Clamp negative gain
- status: active
- trigger: user-direct

Clamp negative gain inputs to `0.0` before scaling.

- `apply_gain(4.0, -0.5)` returns `0.0`.
```

## Minimal Roadmap Stage (`.agents/atlas/roadmap.md`, optional)
```markdown
## S1: Core Gain
- status: active
- trigger: user-direct
- refs: [A0001, M0001]

Deliver baseline gain clamping.

- `A0001:R1` verified with automated work checks.
```
""",
    "arch": """\
# Atlas Guide: Architecture (Modules, Contracts, Decisions)

## Steps
1. Allocate IDs with `atlas next-id M`, `atlas next-id K`, or `atlas next-id D`.
2. Edit `.agents/atlas/architecture/<ID>-<slug>.md` directly, then run `atlas lint`.
3. **Modules (`M####`):** Own repository-relative directory/file prefixes (`paths`). Longest matching prefix wins (nested modules carve out subtrees from parents). Minimal bootstrap modules need only `id`, `title`, `paths` (`status` defaults to `accepted`; `trigger` optional).
4. **Splits/merges:** Create new modules first, review inherited `R#` `arch` mappings, `K####` pointers, `depends-on`, `D####` refs, and checks, then mark old modules `superseded`.
5. **Contracts (`K####`):** Introduce only at real cross-module boundaries. Store invariants in prose and `pointers: [path::Symbol]` in frontmatter (keep signatures in code).
6. **Decisions (`D####`):** Never delete old reasoning. Mark replaced decisions `status: superseded` and add `supersedes: [D####]` on the new decision (omit empty `supersedes: []`).

## Minimal Module (`.agents/atlas/architecture/M0001-core.md`)
```markdown
---
id: M0001
title: Core Engine
paths: [src/core]
depends-on: []
---

Owns core math routines.
```

## Minimal Contract & Decision
```markdown
---
id: K0001
title: Parameter Queue
status: accepted
trigger: user-direct
pointers: [src/bridge/queue.py::ParamQueue]
---

Lock-free single-producer queue between UI and audio thread.
```
```markdown
---
id: D0002
title: Immutable Snapshot Swap
status: accepted
trigger: user-direct
supersedes: [D0001]
refs: [M0001]
---

Replace global mutex with immutable snapshot pointer swap.
```
""",
    "knowledge": """\
# Atlas Guide: Knowledge (`<topic>.md`)

## Steps
1. Choose a descriptive kebab-case filename under `.agents/atlas/knowledge/<topic>.md` (no numeric ID).
2. Pick exactly one `kind` so external claims, local observations, and runbooks stay separate:
   - `external`: requires `source` (optional `version`, `date`).
   - `observed`: requires an **executed** `reproduce` command demonstrating the claim (optional `vcs_rev`, `date`). If a spike has no reproducible command, ask the user before recording it.
   - `runbook`: internal operational guidance (setup, test subsets, debugging).
3. Link affected entities in `affects: [ID...]` (and optional `refs`).
4. Adding or refreshing supported Knowledge requires no human approval. If a finding contradicts an active requirement, preserve the requirement and file an `I####` issue instead.
5. Validate with `atlas lint`.

## Minimal Observed Example (`.agents/atlas/knowledge/tomllib-trailing-comma.md`)
```markdown
---
title: Python tomllib rejects trailing commas in inline tables
kind: observed
status: current
reproduce: "python3 -c 'import tomllib; tomllib.loads(\"a = {x = 1,}\")'"
date: 2026-12-29
affects: [A0001:R1]
---

Python stdlib `tomllib` (TOML 1.0.0) raises `TOMLDecodeError` on `{x = 1,}`.
```
""",
    "tracker": """\
# Atlas Guide: Tracker (`I####` Issues & `P####` Proposals)

## Steps
1. **Issues (`I####`):** Either party may record evidenced problems without interrupting current work:
   - Allocate ID: `atlas next-id I`
   - Create `.agents/atlas/tracker/I####-<slug>.md` (`status: open`, `priority: blocker|normal|low`).
   - User triages (`open -> triaged`) and confirms closure.
2. **Proposals (`P####`):** Only a human may initiate, accept, defer, or reject a proposal. Never invent or file `P####` unprompted.
   - When the user initiates one: `atlas next-id P`, create `.agents/atlas/tracker/P####-<slug>.md` (`status: open`).
3. **Atomic Closure (CLI-only):** Never move tracker files to `archive/` by hand. Use:
   - `atlas issue close I0001 --status resolved|wontfix --resolution "..." [--spawned <id...>]`
   - `atlas proposal close P0001 --status accepted|deferred|rejected --resolution "..." [--spawned <id...>]`
4. Validate with `atlas lint`.

## Minimal Issue (`.agents/atlas/tracker/I0001-timeout-bug.md`)
```markdown
---
id: I0001
title: Refresh call hangs past timeout
status: open
priority: normal
affects: [M0001]
---

Observed `refresh()` blocking indefinitely when upstream drops TCP packets.
```
""",
    "audit": """\
# Atlas Guide: Adoption (`adopt`) & Drift Audit (`converge`)

## Incremental Adoption (`adopt`)
1. Initialize once: `atlas init` (creates `.agents/atlas/`, `.gitignore`, `checks.json`, and minimal `AGENTS.md` pointer).
2. Adopt **one meaningful boundary at a time** — do not map the whole repo up front.
3. Start with a minimal module (`M####` with `id`, `title`, `paths`). Add Compass (`A####`/`R#`) and contracts (`K####`) only where behavior or cross-module invariants matter. Leave unused domains dormant.
4. Register existing project test commands as candidate checks via `atlas check add` (`accepted: false`), run with `atlas run-checks --check <id>`, and ask the human once to bind via `atlas accept`.
5. Validate with `atlas lint` (orphan modules are informational during partial adoption).

## Scoped Drift Audit (`converge`)
1. Scope the audit using `atlas status`, `atlas affected --paths <path...>`, and `atlas show <ID...>`.
2. Compare implementation and checks against active requirements (`A####:R#`), boundaries (`M####`, `K####`), decisions (`D####`), and Knowledge.
3. Verify claims with evidence: cite `source` for `external` facts; execute a `reproduce` command for `observed` facts (ask if missing).
4. Report discrepancies with evidence (and file `I####` issues for confirmed problems). Never silently rewrite requirements, architecture, or accepted tests.

## Minimal Bootstrap Sequence
```bash
atlas init
atlas next-id M          # -> M0001
# Create .agents/atlas/architecture/M0001-core.md (id, title, paths)
atlas next-id A          # -> A0001
# Create .agents/atlas/compass/A0001-core.md (one active R1)
atlas check add chk-core --mode automated --tier work --reqs A0001:R1 \\
  --argv python3 -m pytest -q tests/test_core.py --check-files tests/test_core.py
atlas lint && atlas run-checks --check chk-core
# Ask human once to confirm: atlas accept chk-core
```
""",
    "checks": """\
# Atlas Guide: Checks & Verification (`checks.json` is CLI-only)

## Rules
- **Never read or edit `.agents/atlas/checks.json` directly.** Always use `atlas check`, `atlas show <chk-id>`, `atlas run-checks`, and `atlas accept`.
- Candidate checks (`accepted: false`) run **only** when explicitly targeted with `--check <id>`.
- Changing `argv`, `tier`, `requires`, `check_files`, `reqs`, `enforces`, or `prompt` alters `def_digest` and causes `binding-stale`.
- Changing `global_inputs` (e.g. `pyproject.toml`, `Cargo.toml`) causes `code-stale` only, never `binding-stale`.
- Never self-run `atlas accept`: always present the diff/reason and get human confirmation first.

## Common Commands
```bash
# Register a candidate automated work check
atlas check add chk-gain-clamp --mode automated --tier work \\
  --reqs A0001:R2 --argv python3 -m pytest -q tests/test_gain.py \\
  --check-files tests/test_gain.py --requires python3

# Run candidate explicitly, then affected or scoped suite
atlas run-checks --check chk-gain-clamp
atlas run-checks --affected
atlas run-checks --scope M0001 --match <regex>

# Inspect cached logs for an automated check
atlas log chk-gain-clamp --match <regex> [-C N] [--max-matches N|--count]

# Modify check definition or global inputs
atlas check set chk-gain-clamp --tier release
atlas check global-inputs --set pyproject.toml

# After human approval: bind / re-accept (or record manual sign-off)
atlas accept chk-gain-clamp
atlas accept chk-ui-listen --manual pass --note "Verified in host"
```
""",
}


def cmd_guide(topic: str | None) -> int:
    if not topic:
        print("Available Atlas guides (run 'atlas guide <topic>'):")
        for name, desc in TOPIC_SUMMARIES.items():
            print(f"  {name:<10} {desc}")
        return 0
    key = topic.strip().lower()
    if key not in GUIDES:
        valid = ", ".join(TOPIC_SUMMARIES.keys())
        print(f"Error: unknown guide topic '{topic}'. Choose one of: {valid}", file=sys.stderr)
        return 1
    print(GUIDES[key].rstrip("\n"))
    return 0
