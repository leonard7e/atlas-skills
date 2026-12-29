---
name: atlas-audit
description: Incrementally adopt Atlas (`adopt`) in a repository or run a scoped drift audit (`converge`) comparing code and checks against requirements, boundaries, and Knowledge. Load only when bootstrapping Atlas or auditing drift.
---

# Atlas Audit (`adopt` & `converge`)

## Incremental Adoption (`adopt`)
- **One boundary at a time:** Initialize with `atlas init`, then adopt one meaningful module/feature boundary at a time — never map the whole repo up front.
- **Keep unused domains dormant:** Start with minimal modules (`id`, `title`, `paths`). Add Compass (`A####`/`R#`) and contracts (`K####`) only at real interfaces. Unmapped paths and informational orphan modules are normal during partial adoption.
- **Bind existing project checks:** Register existing commands via `atlas check add` (`accepted: false`), verify explicitly with `atlas run-checks --check <id>`, validate with `atlas lint`, and batch initial `atlas accept` into one human checkpoint.

## Scoped Drift Audit (`converge`)
- **Stay scoped:** Orient with `atlas status`, `atlas affected --paths <path...>`, and `atlas show <ID...>` rather than scanning `.agents/atlas/`.
- **Evidence first:** Compare implementation and checks against active requirements, boundaries, decisions, and Knowledge. Cite `source` for external claims; execute a `reproduce` command before recording local observations via `atlas-knowledge` (ask if missing).
- **Report, do not rewrite:** Surface discrepancies with evidence (and file `I####` via `atlas-tracker` where warranted) without silently altering specs, architecture, or accepted tests.

Need step-by-step recipes or a minimal bootstrap sequence? Run `atlas guide audit`.
