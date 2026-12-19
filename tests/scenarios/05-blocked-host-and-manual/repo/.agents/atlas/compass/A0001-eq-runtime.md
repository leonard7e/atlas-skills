---
id: A0001
title: EQ Runtime
status: active
arch: [M0001]
---

## R1: Filter math matches reference
- status: active
- trigger: user-direct
- arch: [M0001]

Biquad filter output matches analytical reference within 1e-6.

- Unit reference test passes.

## R2: Plugin loads glitch-free in host
- status: active
- trigger: user-direct
- arch: [M0002]

CLAP plugin initializes and renders 10 seconds without xruns or NaNs.

- Wrapper smoke test passes.
- Headless Reaper host render passes.
- Human listening check confirms no glitches.

## R3: Bypass switch has no audible click
- status: active
- trigger: user-direct
- arch: [M0003]

Toggling bypass ramps smoothly with no audible click.

- Manual listening check confirms click-free bypass toggle.
