---
id: A0001
title: Preset Management
status: active
arch: [M0001]
---

## R1: Load JSON preset
- status: active
- trigger: user-direct

Parse a JSON preset file into validated parameter values.

- Valid preset JSON loads all declared parameters.
- Missing required keys raise `ValueError`.
