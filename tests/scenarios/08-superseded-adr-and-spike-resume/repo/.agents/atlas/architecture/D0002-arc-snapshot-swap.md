---
id: D0002
title: Immutable Arc Snapshot Swap
status: accepted
trigger: user-direct
supersedes: [D0001]
refs: [M0001, M0002]
---

UI/loader builds immutable preset snapshots off-thread and swaps an atomic pointer; audio thread reads lock-free.
