---
id: A0001
title: DSP & Mixing
status: active
arch: [M0001]
---

## R1: Maintain finite output samples
- status: active
- trigger: user-direct

Output samples must never become `NaN` or `Inf` under valid finite input buffers.

- All processed samples satisfy `math.isfinite(x)`.

## R2: Preserve stereo channel balance
- status: active
- trigger: user-direct

Unity-gain stereo signals pass through with matched left and right RMS levels.

- Channel delta stays below `0.001` on identical L/R buffers.

## R3: Zero-crossing fade on mute toggle
- status: active
- trigger: user-direct

Muting applies a short fade-out to avoid audible clicks.

- Output reaches `0.0` within 32 samples.

## R4: DC blocker cutoff stability
- status: active
- trigger: user-direct

Remove DC offset without attenuating frequencies above 40 Hz.

- DC step settles below `0.01` within 200 ms.

## R5: Filter coefficient clamping
- status: active
- trigger: user-direct

Clamp filter resonance and cutoff parameters inside stable bounds.

- Resonance stays within `[0.0, 0.99]`.

## R6: Dry/wet mix normalization
- status: active
- trigger: user-direct

Constant-power dry/wet mixing preserves perceived loudness across the sweep.

- Midpoint gain matches `-3 dB` reference within tolerance.

## R7: Block-boundary continuity
- status: active
- trigger: user-direct

Splitting a buffer across multiple process calls yields identical output.

- Single-call and chunked output match within `1e-6`.

## R8: Soft-clip saturator headroom
- status: active
- trigger: user-direct

Soft-clip saturation bounds peak output to `<= 1.0` for hot drive signals up to `+12 dB`.

- Driving a `4.0` peak sine through `saturate()` yields peak `<= 1.0`.
- Moderate signals below `0.5` stay nearly linear.

## R9: Denormal flush protection
- status: active
- trigger: user-direct

Tiny decaying tails flush smoothly to zero to avoid CPU spikes.

- Magnitudes below `1e-20` flush to `0.0`.

## R10: Sample-rate reconfiguration
- status: active
- trigger: user-direct

Updating sample rate recalculates internal coefficients cleanly.

- Reconfiguring from 44.1 kHz to 48 kHz preserves stability.

## R11: Legacy hard-clip bypass mode
- status: retired
- trigger: user-direct

Superseded by soft-clip headroom behavior in `R8`.

## R12: Bypass latency alignment
- status: active
- trigger: user-direct

Bypass mode preserves exact frame count and zero extra buffering latency.

- Output frame count equals input frame count.
