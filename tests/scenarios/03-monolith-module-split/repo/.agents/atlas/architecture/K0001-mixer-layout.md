---
id: K0001
title: Mixer Frame Layout
status: accepted
trigger: user-direct
pointers: [src/dsp/mixer.py::mix_block]
---

Mixes equal-length float buffers in place without allocating on the audio thread.
