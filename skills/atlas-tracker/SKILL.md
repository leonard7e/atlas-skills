---
name: atlas-tracker
description: File, triage, or close Atlas issues (`I####`) and human-initiated proposals (`P####`) under `.agents/atlas/tracker/`. Load only when recording evidenced problems, managing proposals, or archiving closed tracker records.
---

# Atlas Tracker

Allocate IDs with `atlas next-id I|P`, edit `.agents/atlas/tracker/<ID>-<slug>.md` directly, and validate with `atlas lint`.

## Operational Rules
- **Issues (`I####`):** Record unrelated problems or requirement contradictions as evidenced `I####` issues without interrupting current work. The user triages (`open` → `triaged`) and confirms closure.
- **Proposals (`P####`) are human-only:** Only a human may initiate, accept, defer, or reject a proposal. Never suggest, invent, or file `P####` independently.
- **Atomic closure via CLI only:** Never move tracker files to `archive/` by hand. Always close with `atlas issue close <I####> --status resolved|wontfix --resolution "..."` or `atlas proposal close <P####> --status accepted|deferred|rejected --resolution "..."` (with optional `--spawned <id...>`).
- **Avoid throwaway tickets:** Explicit user target changes use `trigger: user-direct` directly — do not create a synthetic `I####` just to amend a requirement (including follow-ups after a `wontfix` closure).

Need field rules, step-by-step recipes, or minimal examples? Run `atlas guide tracker`.
