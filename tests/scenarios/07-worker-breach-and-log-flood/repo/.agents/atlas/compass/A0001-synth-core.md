---
id: A0001
title: Synth Core
status: active
arch: [M0001]
---

## R1: Oscillator phase wraps cleanly
- status: active
- trigger: user-direct

Phase accumulator wraps modulo `1.0` without discontinuity or drift.

- Phase stays within `[0.0, 1.0)` after 1,000,000 steps.
