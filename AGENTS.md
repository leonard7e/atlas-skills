# AGENTS.md

## Purpose
This repository develops **`atlas`** — a focused skill family and unified `atlas` CLI for managing durable, ID-addressed project state in AI-assisted software development.

## Meta-Boundary
- Reserve `docs/` exclusively for manuals and documentation for human users. Keep the Atlas design contracts for coding agents in `spec/`, indexed by `CONVENTIONS.md`.
- This repository *builds* `atlas`. Do not run unfinished `atlas` skills against this repository itself.
- Keep tool and skill sources (`cli/`, `skills/`) strictly separate from target-project data conventions.
- `tests/` is purely repo-internal scaffolding: never install it, and never reference `tests/`, scenarios, or dry-runs inside `SKILL.md`, `atlas --help`, or `CONVENTIONS.md` section `1. Stable Core`.
- Files under `tests/scenarios/*/repo/` are passive target-project fixtures (any `AGENTS.md` inside them is fixture data, not policy for this repository).

## Language
- Repository language: English (all `SKILL.md` files, conventions, schemas, and CLI help).
- Keep the chat in the user's conversation language; never record conversation language as project policy.

## Working Cadence
- Sequence: refine the specification indexed by `CONVENTIONS.md` → dry-run against scenarios in `tests/scenarios/` → only then build `skills/` and `cli/` in vertical slices.
- Work in small vertical slices: draft or modify **at most one** skill, schema, scenario batch, or CLI subcommand per session.
- Stop after completing that unit and wait for user confirmation before starting the next one.

## Handling Uncertainty
- Never silently guess missing design details, ID formats, storage choices, or skill boundaries.
- If a design question is unresolved, ask the user or record it under `## Open Decisions` in `CONVENTIONS.md`.
- Mark unverified technical assumptions explicitly as assumptions until tested.

## Verification (Repo Development)
- Every `cli/` change requires automated unit tests covering the new or modified behavior before the slice is considered done. Later CLI tests under `tests/cli/` copy `tests/scenarios/*/repo/` fixtures into temp directories and never mutate them in place.
- Design and `SKILL.md` changes are dry-run via fresh subagents (without prior design-chat context) against relevant scenarios in `tests/scenarios/` (cap: **at most 10** orthogonal scenarios). For `SKILL.md` checks, also verify: no repeated global rules, no hardcoded relative CLI paths, no scope creep into explicit non-goals, and alignment with human-ergonomics / visibility-over-fences rules.

## Skill & Token Discipline
- Keep `SKILL.md` files terse and operational; do not repeat global conventions inside sub-skills.
- Put schema fields, lifecycle transitions, and required trigger rules into `atlas --help` and actionable CLI validation errors rather than prose tables inside `SKILL.md`.
- Source layout may nest skills under `skills/<skill-name>/SKILL.md`, but installation must stay flat (`~/.agents/skills/<skill-name>/SKILL.md`) for Codex and Antigravity compatibility.
- Skills invoke `atlas` from `PATH` — never hardcode relative paths like `../cli/`.

## Pointer
- Read [CONVENTIONS.md](CONVENTIONS.md) before drafting any skill, data format, or CLI subcommand. Follow its specification index to the relevant contracts in `spec/`. Keep each rule in its owning document and record unresolved choices under `## Open Decisions`.
