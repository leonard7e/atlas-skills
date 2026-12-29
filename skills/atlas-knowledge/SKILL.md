---
name: atlas-knowledge
description: Record or refresh Atlas Knowledge entries (`external`, `observed`, or `runbook`) under `.agents/atlas/knowledge/<topic>.md`. Load only when capturing sourced facts, reproducible observations, or operational runbooks, not for routine code edits.
---

# Atlas Knowledge

Write `.agents/atlas/knowledge/<kebab-topic>.md` directly (no numeric ID) and validate with `atlas lint`. Keep one `kind` per file so `external` claims, local `observed` facts, and internal `runbook`s stay separate.

## Operational Rules
- **Reproducible proof for `observed`:** Execute a concrete command demonstrating the claim *before* recording `kind: observed` (`reproduce:`). If a reported spike has no reproducible command, ask the user for it first — never invent one.
- **Cited source for `external`:** Always cite the upstream `source` (plus version/date when relevant). Keep `external` specs separate from local runtime observations.
- **No approval needed, never mutate specs:** Recording or refreshing supported Knowledge requires no human approval. If a fact contradicts an active requirement, keep the requirement untouched and file an evidenced `I####` issue (`atlas-tracker`) instead.
- **Signal over noise:** Anchor every entry to affected Atlas IDs (`affects: [...]`). Skip generic library docs, ephemeral debugging notes, or unverified hunches.

Need field rules, step-by-step recipes, or minimal examples? Run `atlas guide knowledge`.
