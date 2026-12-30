---
id: A0002
title: Voice & UI
status: active
arch: [M0002]
---

## R1: Polyphonic voice allocation
- status: active
- trigger: user-direct

Allocate up to 16 simultaneous voices using oldest-note stealing when saturated.

- The 17th note steals the oldest active voice without dropping audio frames.

## R2: Peak meter display refresh
- status: active
- trigger: user-direct
- arch: [M0003]

Update peak meter levels smoothly from voice output envelopes.

- Meter decay follows the configured release curve.
