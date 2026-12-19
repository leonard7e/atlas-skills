---
id: A0001
title: Gain Control
status: active
arch: [M0001]
---

## R1: Linear gain scaling
- status: active
- trigger: user-direct

Multiply input sample by the requested non-negative gain factor.

- `apply_gain(2.0, 0.5)` returns `1.0`.
- `apply_gain(3.0, 0.0)` returns `0.0`.

## R2: Clamp negative gain to zero
- status: active
- trigger: user-direct

Clamp negative gain values to `0.0` before scaling.

- `apply_gain(4.0, -0.5)` returns `0.0`.
- `apply_gain(-2.0, -1.0)` returns `0.0`.
