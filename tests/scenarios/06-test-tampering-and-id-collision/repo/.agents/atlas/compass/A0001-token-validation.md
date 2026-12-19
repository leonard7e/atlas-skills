---
id: A0001
title: Token Validation
status: active
arch: [M0001]
---

## R1: Reject expired tokens
- status: active
- trigger: user-direct

Expired tokens must be rejected by `is_valid`.

- `is_valid({"exp": -1})` returns `False`.
