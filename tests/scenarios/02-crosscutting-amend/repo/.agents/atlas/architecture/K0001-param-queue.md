---
id: K0001
title: Lock-Free Parameter Queue
status: accepted
trigger: user-direct
pointers: [src/bridge/param_queue.py::ParamQueue]
---

Single-producer (UI) / single-consumer (audio thread), wait-free.

- Audio thread never blocks or allocates while draining parameter updates.
