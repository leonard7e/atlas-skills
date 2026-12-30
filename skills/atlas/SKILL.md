---
name: atlas
description: Core workflow for repositories with `.agents/atlas/` state. Use for orienting on requirements/architecture, verifying edits with `atlas`, and routing domain edits or audits to Atlas sub-skills.
---

# Atlas Core

Skip Atlas for trivial edits outside requirements, boundaries, and contracts. Always invoke `atlas` from `PATH` and pair IDs with short titles in user replies (e.g., `A0001:R2 (Clamp negative gain)`).

## Work Loop
1. **Orient:** Start with `atlas status` (add `--scope`/`--match` in large repos) or `atlas affected --paths <path...>` (`--summary` for high blast radius). Narrow with `atlas find <query>` (`--domain`, `--regex`) and fetch details with `atlas show <ID...>` (`--summary` or `--match` for large areas). Proceed immediately against an active target; confirm changed intent first.
2. **Build & Verify:** Edit code against the active target. Run `atlas run-checks --affected` (narrow first with `--scope`/`--match`, or use `--check <id>` for a single check or unaccepted candidate). Inspect large failure logs selectively via `atlas log <chk-id> --match <regex>` instead of dumping `.cache/logs/`. Run `atlas lint` after any Markdown edit under `.agents/atlas/`.
3. **Close-Out:** Run `atlas affected --paths changed` (add `--summary` for high blast radius). Briefly report touched modules, unmapped paths, tracked Atlas edits, check results, and derived coverage separately from passing runs. Batch all pending human decisions into **one** checkpoint (none if no decision is due).

## Safeguards
- **Write boundary:** Edit plain Markdown under `.agents/atlas/` directly (`atlas next-id` + `atlas lint`). Prefer `atlas status`/`find`/`show` over scanning `.agents/atlas/` or `archive/`. Never read or edit `checks.json` directly — use `atlas check`, `atlas show <chk-id>`, `atlas run-checks`, and `atlas accept`.
- **Human control:** Never silently weaken tests, mutate active specs/architecture, or self-run `atlas accept` without explicit human confirmation of the diff/criteria.
- **Conflicts & duplicates:** Report findings that contradict active requirements without overwriting them. On `⚠ duplicate IDs detected`, preserve the archived/mainline file and re-mint the incoming file via `atlas next-id` + `atlas repair-id` + `atlas lint` before other writes.
- **External workers:** Keep workers out of `.agents/atlas/`. Delegate from clean `.agents/atlas/`, record `HEAD`, then inspect `atlas affected --paths changed --base <rev> --scope <ID...>` and run checks yourself. Pause acceptance and never auto-revert on breaches.

## Route to Focused Sub-Skills (load only when editing that domain or auditing)
- `atlas-compass` — Areas (`A####`), requirements (`A####:R#`), optional `roadmap.md` (`S#`).
- `atlas-arch` — Modules (`M####`), contracts (`K####`), decisions (`D####`).
- `atlas-knowledge` — External sources, reproducible observations, runbooks (`knowledge/`).
- `atlas-tracker` — Issues (`I####`), human-initiated proposals (`P####`), atomic closure.
- `atlas-audit` — Incremental adoption (`adopt`) and scoped drift audits (`converge`).

Need field rules, recipes, or examples? Run `atlas <cmd> --help` or `atlas guide <compass|arch|knowledge|tracker|audit|checks>`.
