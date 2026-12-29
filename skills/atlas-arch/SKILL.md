---
name: atlas-arch
description: Define, split, or update Atlas Architecture modules (`M####`), boundary contracts (`K####`), and decision records (`D####`) under `.agents/atlas/architecture/`. Load only when changing architectural boundaries or decisions, not for routine code edits.
---

# Atlas Architecture

Allocate IDs with `atlas next-id M|K|D`, edit `.agents/atlas/architecture/<ID>-<slug>.md` directly, and validate with `atlas lint`.

## Operational Rules
- **Path ownership & splits:** Longest matching prefix owns a file — nested modules carve out subtrees from their parent. For splits or merges, create new modules **first**, then review inherited `R#` `arch` mappings, `K####` pointers, `depends-on` (add only if parent actually uses child), `D####` refs, and checks **before** superseding replaced modules.
- **Boundary contracts (`K####`):** Introduce only at real cross-module interfaces. Store invariants in prose and `pointers: [path::Symbol]` in frontmatter (keep signatures in code). Editing contract prose triggers `binding-stale` on linked requirements; symbol renames in `pointers` alone do not.
- **Decision records (`D####`):** Never delete old reasoning or silently revive a superseded choice. Mark replaced decisions `status: superseded` and record `supersedes: [D####]` on the replacing decision (omit empty `supersedes: []`).
- **Boundaries & `forbids`:** Keep internal helpers out of `architecture/`. A deliberate exception to a `forbids` rule requires an authorized rule change, never a silent workaround.

Need field rules, step-by-step recipes, or minimal examples? Run `atlas guide arch`.
