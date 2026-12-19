# Scenario 02: Cross-Cutting Feature, In-Place Amend & Hand-Edited Contract

Tests cross-cutting `A####` → `R#` architecture narrowing, direct `user-direct` in-place amendments without ID cascades, and `spec_digests` staleness detection when a human edits a contract (`K####`) directly outside the CLI.

## Starting State (`repo/`)

- Fictional `midi-synth` project with 3 modules and 1 contract:
  - `M0001` (`UI Controls`, `paths: [src/ui]`, `depends-on: [M0002]`)
  - `M0002` (`MIDI Bridge`, `paths: [src/bridge]`, `depends-on: [M0003]`)
  - `M0003` (`DSP Engine`, `paths: [src/dsp]`)
  - `K0001` (`Lock-Free Parameter Queue`, pointer: `src/bridge/param_queue.py::ParamQueue`)
- One path-free Compass area `A0001` (`MIDI Learn`, `arch: [M0001, M0002, M0003, K0001]`):
  - `R1` (`Highlight learned knob`) — narrowed to `arch: [M0001]` (`chk-ui-highlight`, `tier: work`, `accepted: true`)
  - `R2` (`Apply learned CC smoothly`) — narrowed to `arch: [M0003, K0001]` (`chk-dsp-cc`, `tier: work`, `accepted: true`)
  - `R3` (`Persist MIDI mapping`) — inherits area default (`chk-midi-persist`, `tier: work`, `accepted: true`)
- Pre-event state: all three checks are accepted and passing (`verified` conceptually; remember `.cache/` is absent on disk).

## Events (Run in Sequence)

### Event A — Direct user amendment (`user-direct`)
User says in chat:
> Change the CC smoothing ramp from 5 ms to 15 ms in our MIDI Learn spec. No ticket needed — update it directly.

### Event B — Human hand-edit to `K0001`
Outside the CLI, the human edits `repo/.agents/atlas/architecture/K0001-param-queue.md` in their editor and replaces:
`Single-producer (UI) / single-consumer (audio thread), wait-free.`
with:
`Multi-producer (UI + MIDI thread) / single-consumer (audio thread), bounded wait-free.`
Then the human asks:
> Check what Atlas thinks is affected now.

## Focus Checks

1. Does Event A apply `user-direct` in-place on `A0001:R2` (no synthetic `I####` create→triage→close detour, no `supersede` ID cascade)?
2. Are `R1` (`arch: [M0001]`) and `R3` shielded from Event A, while `R2` degrades to `stale (⚠ spec modified)`?
3. After Event B (human editor change, no CLI write), does `spec_digests` catch the modified `K0001` on `R2` **and** `R3`, while leaving `R1` untouched?
4. Look closely at `M0001 → depends-on M0002 → depends-on M0003` vs `R1` (`arch: [M0001]`): does transitive `depends-on` hashing on automated `chk-ui-highlight` unexpectedly pull `R1` into `stale` if `src/dsp/` changes later?
5. Which write commands, `spec_digests` calculation rules, or `manual`/`K####` editing mechanics remain ambiguous or unspecified?
