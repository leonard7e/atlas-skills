---
id: A0001
title: Config Parsing
status: active
arch: [M0001]
---

## R1: Parse TOML inline tables
- status: active
- trigger: user-direct

Load TOML inline tables using Python's stdlib `tomllib`.

- Inline table `{x = 1, y = 2}` parses cleanly.
- Inline table with trailing comma `{x = 1,}` is accepted.
