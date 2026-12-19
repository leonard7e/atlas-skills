---
id: A0001
title: MIDI Learn
status: active
arch: [M0001, M0002, M0003, K0001]
---

## R1: Highlight learned knob
- status: active
- trigger: user-direct
- arch: [M0001]

Highlight the active target knob while MIDI Learn is armed.

- Target knob renders armed border within one UI frame.

## R2: Apply learned CC smoothly
- status: active
- trigger: user-direct
- arch: [M0003, K0001]

Apply incoming learned CC value changes with a 5 ms smoothing ramp in the DSP engine.

- Step change from 0.0 to 1.0 ramps linearly over 5 ms with no zipper noise.

## R3: Persist MIDI mapping
- status: active
- trigger: user-direct

Save and restore learned CC-to-parameter bindings across sessions.

- Reloading a saved patch restores the exact CC binding.
