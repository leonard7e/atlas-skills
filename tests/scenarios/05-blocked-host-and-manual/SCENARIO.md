# Scenario 05: Blocked Host Check, `work-ok` vs `verified`, Empty Cache & Manual Transitiveness

Tests the exact distinction between `bound`, `work-ok`, and `verified` on a fresh worktree (empty `.agents/atlas/.cache/`), missing external tool (`blocked`), a requirement with **zero** `work` checks (`R3`), and non-transitive invalidation for `manual` checks when a deep dependency (`M0001`) changes.

## Starting State (`repo/`)

- Fictional audio plugin (`clap-eq`) with 3 chained modules:
  - `M0001` (`DSP Core`, `paths: [src/dsp]`)
  - `M0002` (`Plugin Wrapper`, `paths: [src/plugin]`, `depends-on: [M0001]`)
  - `M0003` (`UI`, `paths: [src/ui]`, `depends-on: [M0002]`)
- Compass area `A0001` (`EQ Runtime`, `arch: [M0001]`):
  - `R1` (`Filter math matches reference`, `arch: [M0001]`) — `chk-eq-unit` (`automated`, `tier: work`, `accepted: true`)
  - `R2` (`Plugin loads glitch-free in host`, `arch: [M0002]`):
    - `chk-eq-host-unit` (`automated`, `tier: work`, `accepted: true`)
    - `chk-reaper-host` (`automated`, `tier: release`, `requires: ["reaper-cli"]`, `accepted: true`)
    - `chk-ui-listen` (`manual`, `tier: release`, `accepted: true`, previously signed off in `checks.json`)
  - `R3` (`Bypass switch has no audible click`, `arch: [M0003]`) — **zero `work` checks**, only `chk-bypass-manual` (`manual`, `tier: release`, `accepted: true`, previously signed off in `checks.json`)
- Fresh worktree: `.agents/atlas/.cache/` does **not** exist yet. `reaper-cli` is **not** installed in `PATH`.

## Events

### Event A — Fresh worktree check run
Run `atlas run-checks` (default `work`), then `atlas run-checks --tier all`. Assume all `python3 -m pytest` checks exit `0` (`pass`).

### Event B — Edit deep base module `src/dsp/filter.py` (`M0001`)
After Event A, you modify `src/dsp/filter.py` (inside `M0001`) to tweak coefficient smoothing. Run `atlas affected --paths changed`.

## Focus Checks

1. Before running checks on the empty `.cache/`, are automated checks reported as `bound` (not `unverified` or falsely `verified`), while intact `manual` sign-offs remain recognized?
2. After Event A (`work` pass, `reaper-cli` `blocked`, `chk-ui-listen` signed off):
   - Is `R1` → **`verified`**?
   - Is `R2` → **`work-ok`** (and **never** `verified`)?
   - For `R3` (0 `work` checks, 1 signed-off `manual` check): does it avoid the vacuous `work-ok` bug and resolve cleanly (to `verified`)?
3. After Event B (edit in `M0001` `src/dsp/filter.py`):
   - Do **all** automated checks along `depends-on` (`chk-eq-unit`, `chk-eq-host-unit`, `chk-reaper-host`) invalidate to `stale`?
   - Do **both** `manual` checks (`chk-ui-listen` on `M0002`, `chk-bypass-manual` on `M0003`) stay **valid** (NOT transitively invalidated by `M0001`)?
   - Does `atlas affected --paths changed` clearly show `chk-eq-host-unit` and `chk-reaper-host` as invalidated even at default `--depth 1`?
4. What is the exact state of `R2` after Event B (when `work` check is `stale`, `release` host check is `stale`/`blocked`, and `manual` sign-off is still valid)?
5. What schema gaps exist for `manual` sign-off storage inside `checks.json` (especially the digest field storing the direct `M####` hash)?
