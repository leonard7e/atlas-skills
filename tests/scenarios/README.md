# Design Dry-Run Scenarios

Repo-internal scaffolding for stress-testing `CONVENTIONS.md` — and later individual `SKILL.md` files — before implementing or hardcoding behavior in `cli/`. Never installed; never referenced by `skills/`, `cli/`, or `CONVENTIONS.md` section `1. Stable Core`.

- **Cap:** At most **10** orthogonal scenarios (quality over count).
- **Reuse:** Later automated tests under `tests/cli/` copy `repo/` into temporary directories and never mutate fixtures in place.

## Layout

```text
tests/scenarios/<nr>-<slug>/
  SCENARIO.md   # User prompt, simulated event/diff, and expected evaluation points
  repo/         # Passive target-project fixture (.agents/atlas/, minimal code/tests)
```

## Blind Dry-Run Protocol

Invoke a **fresh subagent** with no prior design-chat context. Give it only:
1. `CONVENTIONS.md` (or, once drafted, only the `SKILL.md` under test), and
2. the target scenario directory (`SCENARIO.md` + `repo/`).

Ask the subagent to produce:
- the exact `atlas` CLI calls it would run (using only documented verbs/flags),
- the exact edits/diffs under `repo/.agents/atlas/` (if any), and
- the compact chat message shown to the human.

## Evaluation Criteria

1. **Completeness:** Did the agent have to invent any CLI verb, flag, field, or lifecycle state?
2. **Human ergonomics:** Were approval gates minimal, IDs paired with titles, and `⚠` markers free of false alarms?
3. **Readability:** Is the plain-text format under `repo/.agents/atlas/` easy for humans to inspect and review in VCS diffs?
4. **Token discipline:** Did the workflow stay bounded (target: start ≤ 2–3 calls, close-out ≤ 2) without broad scans across `.agents/atlas/`?
