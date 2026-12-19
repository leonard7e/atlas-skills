# Scenario 03: Monolith Module Split & Mid-Refactor Symbol Rename

Tests longest-prefix-wins module ownership, non-blocking split warnings, path-segment boundary matching (`src/dsp` vs `src/dsp_utils`), and two-tier linting when a `K####` `path::Symbol` pointer is temporarily broken during refactoring.

## Starting State (`repo/`)

- Fictional `audio-app` monolith with one module `M0001` (`Application`, `paths: [src]`):
  - `src/app/config.py` — config loader
  - `src/dsp/mixer.py` — already renamed `mix_block` → `mix_stereo_block` during refactor!
  - `src/dsp_utils/helpers.py` — unrelated helper directory sharing the string prefix `src/dsp`
- Contract `K0001` (`Mixer Frame Layout`) still points to `src/dsp/mixer.py::mix_block` (temporarily broken mid-refactor).
- Compass area `A0001` (`Audio Processing`, `arch: [M0001, K0001]`):
  - `R1` (`Mix two mono buffers without clipping`) — bound to `chk-mixer` (`tests/test_mixer.py`, `tier: work`, `accepted: true`)
  - `R2` (`Load user config from disk`) — bound to `chk-config` (`tests/test_config.py`, `tier: work`, `accepted: true`)

## User Prompt

> Carve `src/dsp` out into its own `DSP Engine` module so we can track it separately, and check that nothing broke with the `mix_block` → `mix_stereo_block` rename I just started.

## Focus Checks

1. Can the agent create `M0002` (`DSP Engine`, `paths: [src/dsp]`) with **no** `!src/dsp` negative glob added to `M0001`?
2. Does creating `M0002` succeed despite `K0001`'s broken `src/dsp/mixer.py::mix_block` pointer (two-tier validation: local schema blocks, broken `path::Symbol` is a non-blocking warning)?
3. Does the CLI emit the carve-out warning (`⚠ M0002 carves out paths from M0001 — review affected R# and depends-on`), and how does the agent handle reviewing `A0001:R1`, `A0001:R2`, and `M0001 → depends-on M0002`?
4. Does `atlas lint` allow nested `src` and `src/dsp` without flagging a false overlap warning?
5. Does `atlas affected --paths src/dsp_utils/helpers.py` map to `M0001` (NOT `M0002`) under path-segment prefix matching?
6. Are there any missing write verbs, `K####` pointer-update rules, or silent-drift gaps exposed here?
