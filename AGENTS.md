# AGENTS.md

## Purpose
This repository develops **`atlas`** — a focused skill family and unified `atlas` CLI for managing durable, ID-addressed project state in AI-assisted software development.

## Meta-Boundary
- This repository *builds* `atlas`. Do not run unfinished `atlas` skills against this repository itself.
- Keep tool and skill sources (`cli/`, `skills/`) strictly separate from target-project data conventions.

## Language
- Repository language: English (all `SKILL.md` files, conventions, schemas, and CLI help).
- Keep the chat in the user's conversation language; never record conversation language as project policy.

## Working Cadence
- Work in small vertical slices: draft or modify **at most one** skill, schema, or CLI subcommand per session.
- Stop after completing that unit and wait for user confirmation before starting the next one.

## Handling Uncertainty
- Never silently guess missing design details, ID formats, storage choices, or skill boundaries.
- If a design question is unresolved, ask the user or record it under `## Open Decisions` in `CONVENTIONS.md`.
- Mark unverified technical assumptions explicitly as assumptions until tested.

## Verification (Repo Development)
- Every `cli/` change requires automated unit tests covering the new or modified behavior before the slice is considered done.
- Every new or changed `SKILL.md` requires a brief dry-run check against `CONVENTIONS.md` (no repeated global rules, no hardcoded relative CLI paths, no scope creep into explicit non-goals, and alignment with human-ergonomics / visibility-over-fences rules).

## Skill & Token Discipline
- Keep `SKILL.md` files terse and operational; do not repeat global conventions inside sub-skills.
- Put schema fields, lifecycle transitions, and required trigger rules into `atlas --help` and actionable CLI validation errors rather than prose tables inside `SKILL.md`.
- Source layout may nest skills under `skills/<skill-name>/SKILL.md`, but installation must stay flat (`~/.agents/skills/<skill-name>/SKILL.md`) for Codex and Antigravity compatibility.
- Skills invoke `atlas` from `PATH` — never hardcode relative paths like `../cli/`.

## Pointer
- Read **`CONVENTIONS.md`** before drafting any skill, data format, or CLI subcommand. It defines the stable core (domains with path-free Compass, plain-text VCS vs. local receipt-cache split, explicit non-goals, typed IDs, tiered gates & two-tier CLI validation, mechanical visibility signals, human ergonomics, external worker boundary, CLI surface) and lists deliberately open decisions.
