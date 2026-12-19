---
id: A0001
title: Audio Processing
status: active
arch: [M0001, K0001]
---

## R1: Mix two mono buffers without clipping
- status: active
- trigger: user-direct

Sum two equal-length input buffers and clamp output samples to `[-1.0, 1.0]`.

- Output samples never exceed `[-1.0, 1.0]`.

## R2: Load user config from disk
- status: active
- trigger: user-direct

Load JSON config from disk with safe defaults when optional fields are absent.

- Missing optional fields fall back to documented defaults.
