# Atlas Conventions

`convention-version: 0.5-draft`

This document is the repo-time design contract for **`atlas`**. It defines a hard, self-consistent core — **only durable, ID-addressed project state and verification against it** — and separates stable foundations from deliberately open decisions.

At runtime in target projects, the stable rules from this document live in the core `atlas` skill (and lean `ref/` files) — never duplicated across sub-skills.

## 1. Stable Core

### 1.1 Logical Domains (Storage-Agnostic)

Target projects store durable Atlas state under `.agents/` across five logical domains plus thin check references (physical storage backend is decided in `## Open Decisions`):

* **Compass** — Domain "what & why": requirements (`A####`, `A####:R#`), acceptance criteria, and verified coverage.

* **Architecture** — Structural "how": system map (`depends-on` / `forbids`), modules (`M####`), boundary contracts (`K####`), and decision records (`D####`).

* **Knowledge** — AI documentation: sourced facts (`external` with `source`, `observed` with `reproduce`) and internal `runbook`s (`<topic>`).

* **Tracker** — Persistent findings (`I####` issues) and human-initiated directions (`P####` proposals).

* **Roadmap** *(optional)* — Cross-cutting delivery stages (`S#`) linking Compass and Architecture IDs.

* **Checks & Receipts** — Thin pointers from check IDs to existing project commands plus recorded pass/fail/blocked receipts (never a custom test runner).

In the target project's existing `AGENTS.md`, Atlas only maintains a minimal 1-line pointer and the repository language — never the project's general constitution.

### 1.2 Explicit Non-Goals (Kept Outside Atlas)

To prevent scope creep and token bloat, the following concerns are **explicitly outside Atlas**:

* **Delegation & harness mechanics:** No Atlas delegation skill, no platform worker profiles (OpenCode, Codex, Pi), no MCP encapsulation, and no sandbox-specific workarounds.

* **End-user documentation:** `<docs path>/` is a product deliverable like code or tests. Atlas only enforces one boundary: user docs never live under `.agents/` and are never used as a fact source.

* **General project setup & code style:** Tech stack, formatters, linters, style elicitation, and CI strategy belong to the project's own `AGENTS.md`, not Atlas.

* **Session & Git craft:** Ephemeral plans, tasklists, debugging notes, and commit/branch conventions stay in the session or normal repo rules — never in `.agents/`.

* **Test orchestration:** Complex test matrices and build pipelines belong in project scripts (`justfile`, `Makefile`, CI), referenced by Atlas only as single commands.

### 1.3 Typed IDs & Slugs

IDs are deterministic (generated via `atlas next-id`, never guessed), **immutable**, and **never reused**. Uniform 4-digit padding prevents LLM format drift:

| Domain | Entity | Pattern | Example | 
| ----- | ----- | ----- | ----- | 
| Compass | Area | `A####` | `A0001` | 
| Compass | Requirement | `A####:R#` | `A0001:R3` | 
| Architecture | Module | `M####` | `M0001` | 
| Architecture | Contract (boundary) | `K####` | `K0001` | 
| Architecture | Decision Record | `D####` | `D0001` | 
| Tracker | Issue (problem/drift) | `I####` | `I0007` | 
| Tracker | Proposal (direction/idea) | `P####` | `P0012` | 
| Roadmap | Cross-cutting Stage | `S#` | `S1` | 
| Knowledge | Topic | kebab-case slug | `faust-runtime` | 

### 1.4 Ownership, Human Gates & Lifecycles

Bottom-up, agents report and draft; top-down, the user decides target state and confirms proof.

| Entity | Lifecycle States | Who Initiates / Edits | Human Gate | 
| ----- | ----- | ----- | ----- | 
| **Requirement / Bearing** | `draft → active → retired` | User decides; agent drafts | Confirmation required to activate or amend | 
| **Coverage** | `observed → verified` | Agent proposes after executed check | User confirms promotion to `verified` | 
| **Architecture (`M`, `K`, `D`)** | `proposed → accepted → superseded` | User decides; agent drafts | Confirmation required; never mutated silently | 
| **Knowledge** | `current | stale` | Agent adds/refreshes with `source` or `reproduce` | Fact-gate runs before architecture decisions and coding | 
| **Issue (`I####`)** | `open → triaged → resolved | wontfix` | Agent or human (evidence required) | User triages and confirms close | 
| **Proposal (`P####`)** | `open → accepted | deferred | rejected` | **Human-initiated only** | Agents never invent, suggest, or file `P####` on their own | 

### 1.5 Mutation Rules (Managed Repositories)

No ad-hoc edits to `.agents/`. Mutations follow strict paths based on whether they change **target state** or **evidence**:

* **No silent target-state edits:** During coding or auditing, agents never mutate Compass (`A`/`R`), Architecture (`M`/`K`/`D`), or Roadmap (`S`) directly. Any conflict with reality becomes an evidence-backed `I####` first.

* **Authorized triggers for target-state changes:** Target state changes only from:

  1. a triaged **`I####`** (bottom-up finding),

  2. an accepted human **`P####`** (planned direction), or

  3. an **explicit direct user amendment request** — always with human confirmation before writing.

* **Traceability:** Target-state changes record their triggering ID (`I####` / `P####`) when applicable; semantic changes supersede or retire old IDs rather than silently rewriting meaning.

* **Evidence updates use proof gates, not tickets:** `Knowledge` updates require `source` or executed `reproduce`; `Coverage` promotes only after executed `atlas run-checks` plus user confirmation. If a refreshed fact breaks target state, raise `I####` instead of editing target state.

* **Main-session write boundary:** Only the main session mutates `.agents/`, and every mutation ends with `atlas lint`.

### 1.6 External Worker Boundary (Harness-Agnostic)

Atlas does not manage workers, but any external worker (Pi, OpenCode, Codex) can be used safely under three rules:

* **Write boundary:** External workers edit only code and tests in the assigned scope — never `.agents/`.

* **Narrow handoff:** The main session queries `atlas` for IDs, `path::Symbol` pointers, and checks, and passes only the bounded task packet to the worker.

* **Main-session proof:** A worker report is never verification; `atlas run-checks`, acceptance, and state updates always run in the main session.

### 1.7 Checks & External Scripts Contract

External test scripts and programs (e.g., `pytest` runners, headless host/DAW wrappers) stay in the project repo (`scripts/`, `tests/`) and plug into Atlas through a thin interface:

* **Canonical wrapper:** Registered automated checks point to a single canonical command (`argv`) that builds/prepares prerequisites and normalizes exit codes (`0` = `pass`, non-zero = `fail`). Ad-hoc invocations never produce acceptance receipts.

* **Explicit `blocked` state:** Receipts distinguish `pass`, `fail`, `skipped` (explicitly justified), and `blocked` (missing external tool, host, or device). Checks declare `requires` (checked in `PATH`); missing prerequisites deterministically report `blocked` and never silently `pass`.

* **Evidence layers & tiers:** Each check declares its evidence `layer` (e.g., `unit`, `core-offline`, `external-host`, `manual`) and `tier` (e.g., `work`, `release`). A `pass` on a lower layer never promotes a higher-layer or manual requirement to `verified`.

* **Workspace hygiene & artifacts:** Check runs must not mutate tracked repo files. Failure artifacts (logs, dumps, rendered outputs) go to git-ignored paths only; on `fail`, the wrapper outputs a compact summary plus artifact path to protect session context.

* **Runbooks in Knowledge:** Operational setup, subsets, and debugging details for external suites live in `.agents/knowledge/` (`kind: runbook`), linked via an optional `runbook` slug on the check entry.

### 1.8 Core Capabilities (Skill Cut Still Open)

Regardless of how skills are eventually grouped or named, Atlas covers these capabilities without duplicating workflow logic:

* **Init & Routing:** Initialize `.agents/` (plus 1-line `AGENTS.md` pointer), compact status, and *"What's next?"* routing.

* **Single Work Loop:** One unified *Start → Build → Close* loop for requirements, architectural changes, and bugfixes.

* **Drift Audit (`converge`):** Scoped comparison of code, tests, requirements, facts, and architecture boundaries.

* **Bounded Adoption (`adopt`):** Incremental onboarding of existing codebases (bounded scope, never whole-repo dumps).

### 1.9 Anti-Drift & Anti-Bloat Guardrails

* **Contracts (`K####`) store semantics + code pointers, never copied signatures:** Record responsibility, invariants (e.g., thread ownership, realtime rules), and `path::Symbol` pointers. The compiler and source code remain the single source of truth.

* **Work threshold:** Trivial edits touching no requirement, module boundary, or contract require no Atlas ceremony.

* **Architecture threshold:** Only crate-level or top-level module boundaries receive `M####`, and only cross-module interfaces receive `K####`. Internal helpers stay in code only.

* **Proposal hygiene:** `atlas status --summary` reports open proposal counts only (never full lists) to protect session context.

* **Portable cross-repo tracking:** Use neutral `export` / `import` handoffs (with optional local `--target <alias>` convenience) so cross-repo tracking works regardless of harness or sandbox.

* **Linting retired targets:** `atlas lint` flags active references pointing to `retired` or `superseded` IDs.

### 1.10 Unified CLI Surface (`atlas`)

All CLI logic lives under `cli/` and is exposed as a single `atlas` executable in `PATH`:

* **Cross-cutting verbs:** `atlas status [--summary]`, `atlas find`, `atlas show <id|topic>`, `atlas affected`, `atlas link <src> <rel> <dst>`, `atlas lint`, `atlas next-id <type>`, `atlas run-checks`

* **Typed relations for `link`:** `refs` (general reference), `depends-on`, `forbids`, `supersedes`, `spawned`

* **Domain subcommands:** Added incrementally per domain as slices are built.

### 1.11 Language Model

* **Repository language:** All `.agents/` data uses the project's repository language (recorded once in `AGENTS.md`).

* **Conversation language:** Chat only; never stored as a project rule.

## Open Decisions

Do not hardcode assumptions for these until resolved by a small spike or first real-world slice:

| Topic | Options | How / When to Decide | 
| ----- | ----- | ----- | 
| **Skill inventory & cut** | Fine-grained per domain vs. fewer consolidated skills (e.g., `atlas`, `atlas-work`, `atlas-tracker`, `atlas-knowledge`, `atlas-arch`, `atlas-compass`) | Decide as each capability is needed; start with the first vertical slice | 
| **Storage backend** | Single SQLite `.db` as source of truth vs. Markdown/JSONL in Git + derived SQLite index | Test with the first vertical slice against real Git diffs | 
| **Cross-repo tracker** | Local `--target <alias>` + portable `export`/`import` vs. shared local tracker DB | Decide when prototyping tracker between Synth and `faust-grip` | 
| **CLI language** | Python (stdlib) for fast schema iteration vs. Rust single binary later | Default to Python stdlib for `v0.1`; revisit once schema stabilizes | 
| **Knowledge link direction** | One-way (`knowledge` → IDs) vs. bidirectional required-fact lists | Decide during knowledge prototype | 
| **Skill installation** | Flat symlinks vs. `rsync` copy to `~/.agents/skills/` | Verify symlink behavior in Codex and Antigravity sandboxes | 