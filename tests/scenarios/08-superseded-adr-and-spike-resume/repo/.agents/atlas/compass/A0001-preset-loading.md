---
id: A0001
title: Preset Loading
status: active
arch: [M0001]
---

## R1: Swap presets without locking audio thread
- status: active
- trigger: user-direct

Audio callback observes either old or new complete preset snapshot without blocking.

- Zero mutex acquisitions occur in the audio callback.
