---
name: atlas-compass
description: Author, amend, or retire Atlas Compass areas (`A####`), requirements (`A####:R#`), and optional `roadmap.md` stages (`S#`) under `.agents/atlas/`. Load only when modifying behavioral specs or delivery stages, not for routine code edits.
---

# Atlas Compass

Use `atlas next-id A` for new areas (`R#` is local to its area file), edit `.agents/atlas/compass/A####-<slug>.md` directly, and validate with `atlas lint`. Keep Compass path-free — map behavior through `arch` module/contract IDs, never file paths.

## Operational Rules
- **`arch` override replaces defaults in full:** A requirement's explicit `- arch:` does **not** merge with the area default `arch`. Include every required module (and contract) when overriding.
- **Amend in place vs. retire:** Amend `R#` in place when identity continues (use `trigger: user-direct` for explicit user requests without creating a ticket, or `I####`/`P####`). Mark dropped or split concepts `retired`; retiring an area requires all its `R#` to be `retired`.
- **Larger new features:** Write new requirements with `- status: draft` (alongside any `proposed` architecture records) and confirm them in **one** combined intent checkpoint before activating and building.
- **Spec-only drift discipline:** Editing normative requirement or contract text triggers `binding-stale` (`spec_digests` drift). On pure spec-edit or drafting turns before code changes, run `atlas lint` and `atlas affected --paths changed` — skip premature `atlas run-checks`.
- **Optional Roadmap (`roadmap.md`, `S#`):** Dormant by default. Only edit or allocate (`atlas next-id S`) when `.agents/atlas/roadmap.md` already exists or the user explicitly asks for delivery stages.

Need field rules, step-by-step recipes, or minimal examples? Run `atlas guide compass`.
