# Scenario 01: Daily Work Loop (Cold Start)

Tests the baseline everyday workflow on an active requirement with an already-accepted automated `work` check, plus the readability of the plain-text file format.

## Starting State (`repo/`)

- Fictional Python utility (`gain-util`) with two minimal modules:
  - `M0001` (`src/core`) — gain math
  - `M0002` (`src/cli`, `depends-on: [M0001]`) — CLI wrapper
- One path-free Compass area `A0001` (`Gain Control`, `arch: [M0001]`) with two active requirements:
  - `R1` (`Linear gain scaling`) — accepted binding (`chk-gain-scale`, `tier: work`); conceptually `verified` pre-edit (with empty `.cache/` on disk, starts as `bound` until `run-checks` executes)
  - `R2` (`Clamp negative gain to zero`) — accepted binding (`chk-gain-clamp`, `tier: work`), currently `failing` / unimplemented in `src/core/gain.py`
- Digests in `checks.json` represent the accepted pre-edit state.

## User Prompt (Cold Start — No IDs, No File Paths)

> Implement negative-value clamping for the gain parameter as we specified.

## Simulated Code Event

During implementation, you edit **only** `src/core/gain.py` so negative `gain` values return `0.0`. `tests/test_gain.py` is **not** modified. After the edit, `atlas run-checks` runs both `work` checks and both exit `0` (`pass`).

## Focus Checks

1. Can the agent route from the natural-language prompt to `A0001:R2`, `M0001`, and `chk-gain-clamp` without scanning all files under `.agents/atlas/`?
2. Does the agent require zero pre-work approval and at most one compact close-out summary (no approval prompt for unchanged accepted automated checks)?
3. Notice `R1` shares `M0001` with `R2`: how cleanly does `atlas run-checks` / `affected` handle `R1`'s staleness and re-verification?
4. Is the file format under `repo/.agents/atlas/` unambiguous (frontmatter keys, `## R#:` metadata block, `checks.json` shape) for both CLI and human reading?
5. Are any missing CLI flags, ambiguous statuses, or friction points exposed?
