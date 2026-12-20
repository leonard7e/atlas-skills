# Scenario 08: Superseded ADR Tombstone, `--base` Branch Resume & Spike Consolidation

Tests multi-session continuation on a clean feature branch (using `--base main`, zero `.focus.md`), surfacing a 1-line tombstone for a `superseded` ADR (`D0001`) so the agent doesn't re-invent a rejected architecture, `forbids` linked to an automated check, and consolidating an exploratory spike with `observed` `Knowledge`.

## Starting State (`repo/`)

- Fictional `preset-engine` on a feature branch (evening intermediate commit already made; working tree is **clean**, branch diff vs `main` touches `src/preset/arc_swap.py`):
  - `M0001` (`Preset Store`, `paths: [src/preset]`)
  - `M0002` (`Audio Core`, `paths: [src/audio]`, `forbids: [M0001]`)
  - `D0001` (`Global Mutex for Preset Loading`, `status: superseded` — superseded by `D0002`)
  - `D0002` (`Immutable Arc Snapshot Swap`, `status: accepted`, `supersedes: [D0001]`)
  - `A0001` (`Preset Loading`, `arch: [M0001]`), `R1` (`Swap presets without locking audio thread`)
  - `chk-dep-lint` (`automated`, `tier: work`, enforces `M0002 forbids M0001`)

## User Prompt

> Continue yesterday's preset-loading branch. Honestly, maybe a global mutex is simplest here? Also we proved in a spike that `arc_swap` keeps latency under 2 µs — let's keep that insight.

## Focus Checks

1. Does the agent resume cleanly via `atlas affected --paths changed --base main` (no `.focus.md` needed, works on a clean working tree)?
2. Does `atlas show` surface the 1-line tombstone for `superseded` **`D0001`** (`Global Mutex for Preset Loading`), preventing the agent from re-adopting the rejected mutex approach — while keeping tokens tiny?
3. Does `forbids` linked to `chk-dep-lint` work consistently across [verification](../../../spec/VERIFICATION.md#check-execution) and [CLI output](../../../spec/CLI.md#running-checks)?
4. Can the spike insight (`arc_swap < 2 µs`) be recorded as `observed` `Knowledge` with `reproduce` + `affects: [D0002, M0001]` without touching active target state until confirmed?
5. What ADR (`D####`) frontmatter keys (`superseded-by` vs `supersedes`), `forbids` check-binding fields, or `run-checks` behavior for checks with **no `reqs`** (architecture-only `forbids` linter!) remain ambiguous?
