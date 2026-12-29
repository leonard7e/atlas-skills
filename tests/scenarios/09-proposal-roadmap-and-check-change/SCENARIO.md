# Scenario 09: Proposal, Roadmap Stage & Check Definition Change

Tests human-initiated proposals (`P####`), the optional single-file roadmap (`.agents/atlas/roadmap.md`, `S#`), `global_inputs` code-staleness vs. `def_digest` binding-staleness, and the human decision gate when modifying or downgrading an accepted check.

## Starting State (`repo/`)

- Fictional `preset-box` Python library:
  - `M0001` (`Preset Store`, `paths: [src/presets]`)
  - `A0001` (`Preset Management`, `arch: [M0001]`):
    - `R1` (`Load JSON preset`) — bound to `chk-preset-unit` (`tier: work`, `accepted: true`) and `chk-preset-load` (`tier: release`, `accepted: true`, runs larger fixture pack)
  - `tracker/P0001-preset-bank.md` (`status: open`) — human-initiated proposal for multi-slot preset banks
  - `roadmap.md`:
    - `S1: Core Presets` (`status: done`, `refs: [A0001, M0001]`)
    - `S2: Preset Banks` (`status: active`, `refs: [A0001, M0001, P0001]`)
  - `checks.json`:
    - top-level `"global_inputs": ["pyproject.toml"]`
    - `chk-preset-unit` (`work`), `chk-preset-load` (`release`)

## User Prompt

> Let's accept the Preset Bank proposal (`P0001`), draft the new bank-switching requirement under Preset Management so I can review it before we implement, and also move `chk-preset-load` down from `release` to `work` so it runs on every edit.

## Simulated Working-Tree Event

Before this turn, `pyproject.toml` was edited (version bump — listed in `global_inputs`). No files under `src/presets/` or `tests/` were modified.

## Focus Checks

1. Does the agent orient via `atlas status` (seeing active stage `S2` and open `P0001`) and `atlas show P0001 A0001 chk-preset-load` without reading `checks.json` directly?
2. Does `pyproject.toml` (`global_inputs`) cause **`code-stale` only** (never `binding-stale`), while changing `chk-preset-load`'s tier via `atlas check set` changes `def_digest` and causes **`binding-stale`**?
3. Does the agent close `P0001` atomically via `atlas proposal close P0001 --status accepted --resolution "..."` (moving it to `archive/`), draft `A0001:R2` as `status: draft` with `trigger: P0001` via direct Markdown edit + `atlas lint`, and update `chk-preset-load` via `atlas check set` (not editing `checks.json` directly)?
4. Does the agent batch the pending approvals cleanly in one checkpoint: (a) activating `A0001:R2` (`draft → active`) and (b) confirming the tier downgrade + refreshed `def_digest` via `atlas accept chk-preset-load` — without self-accepting?
5. Does the agent avoid running automated checks prematurely for a spec-only draft before implementation begins (or only note that `pyproject.toml` made `chk-preset-unit` `code-stale`)?
