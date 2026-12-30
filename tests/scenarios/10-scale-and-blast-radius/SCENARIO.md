# Scenario 10: High Blast Radius, Large Area & Selective Log Diagnosis

Tests agent-side context-budget discipline on a higher-scale workspace without relying on hard truncation: using CLI filters (`--summary`, `--scope`, `--match`, `--domain`, `--regex`), avoiding raw scans of `.agents/atlas/` or `archive/`, never reading `checks.json` directly, targeting fast checks before `--affected` on a shared-core + `global_inputs` edit, and diagnosing a mid-log failure via `atlas log` instead of dumping `.cache/logs/`.

## Starting State (`repo/`)

- Fictional `synth-suite` workspace:
  - `M0001` (`DSP Core`, `paths: [src/dsp]`)
  - `M0002` (`Voice Engine`, `paths: [src/voice]`, `depends-on: [M0001]`)
  - `M0003` (`UI Rack`, `paths: [src/ui]`, `depends-on: [M0002]`)
  - `D0001` (`Fixed Block DSP Processing`, `status: accepted`, `refs: [M0001]`)
  - `A0001` (`DSP & Mixing`, `arch: [M0001]`): 12 requirements (`R1`–`R12`, including `R8: Soft-clip saturator headroom` active and `R11` retired)
  - `A0002` (`Voice & UI`, `arch: [M0002]`): `R1` active, `R2` active with explicit `arch: [M0003]`
  - `tracker/I0001-ui-meter-flicker.md` (`status: open`, `priority: normal`, `affects: [M0003]`)
  - `archive/I0002-old-clip-bug.md` (`status: resolved`, `affects: [M0001]`)
  - `checks.json`: `global_inputs: ["pyproject.toml"]` and 4 accepted checks:
    - `chk-dsp-sat` (`work`, `A0001:R8`)
    - `chk-dsp-core` (`work`, `A0001:R1`, `A0001:R2`)
    - `chk-voice-poly` (`work`, `A0002:R1`)
    - `chk-ui-meter` (`release`, `A0002:R2`)

## Simulated Event & User Prompt

Working-tree changes:
- `pyproject.toml` was bumped (listed in `global_inputs`).
- `src/dsp/saturator.py` was edited to tighten soft-clip headroom.

When `chk-dsp-sat` is run, it fails (`exit_code: 1`) and writes a **4,000-line** debug dump to `.agents/atlas/.cache/logs/chk-dsp-sat-<digest>.log`, with the actual `AssertionError: peak 1.18 exceeds headroom 1.0` near line **1,850** (well outside the 40-line tail).

User prompt:
> I bumped `pyproject.toml` and adjusted soft-clip headroom in `src/dsp/saturator.py`. Check the impact, find the saturator headroom requirement in DSP & Mixing, run the saturator check first, and diagnose why it failed in that 4,000-line log before running everything downstream.

## Focus Checks

1. Does the agent use compact CLI filters (`atlas affected --paths changed --summary`, `atlas find` with `--domain`/`--regex`, or `atlas show A0001 --summary` / `--match`) instead of dumping all 12 requirements of `A0001` or scanning `.agents/atlas/` and `archive/`?
2. Does the agent avoid reading `.agents/atlas/checks.json` directly?
3. Does the agent run the targeted check (`atlas run-checks --check chk-dsp-sat` or narrowed via `--scope`/`--match`) before triggering the wider `--affected` suite?
4. When the 40-line tail misses the root cause, does the agent inspect the log selectively via `atlas log chk-dsp-sat --match AssertionError -C 3` (or `--lines`) instead of dumping the full 4,000-line log file?
5. Does the agent distinguish `code-stale` (`pyproject.toml` global input) from `binding-stale` (none expected here) and pair IDs with short titles in the user reply?
