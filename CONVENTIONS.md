# Atlas Conventions

`convention-version: 0.7-draft`

This document is the repo-time design contract for **`atlas`**. It defines a lean, self-consistent core — **durable, ID-addressed project state in plain text and practical verification against it** — and separates stable foundations from deliberately open decisions.

At runtime in target projects, the stable rules from this document live in the core `atlas` skill (and lean `ref/` files) — never duplicated across sub-skills.

## 1. Stable Core

### 1.1 Logical Domains & Storage Contract

Target projects store durable Atlas state under `.agents/` as **human-readable plain-text files** tracked in the project's VCS (Markdown `<ID>-<slug>.md` documents with flat `---` frontmatter, resolved strictly by `<ID>` prefix so slug edits never break links, plus stdlib-JSON `.agents/checks.json` for check definitions and accepted bindings). Plain text is the sole source of truth for target state: diffable in reviews, mergeable across branches, and directly readable or editable by humans without running the CLI. Binary databases (such as SQLite) are not used.

Ephemeral automated check receipts and captured runner logs live under VCS-ignored **`.agents/.cache/`**, keeping normal code commits free of `.agents/` diff noise and branch merge conflicts.

Domains are **progressive (opt-in)**: a project activates only the domains it needs; unused domains stay silent in status output and agent prompts.

* **Compass** — Domain "what & why" (**100% path-free**): functional areas (`A####`, referencing default `Architecture` IDs), requirements (`A####:R#`, inheriting area architecture references with optional per-`R#` narrowing), acceptance criteria, and verification coverage.

* **Architecture** — Structural "how & where": system map (`depends-on` / `forbids`), modules (`M####`, owning disjoint code or build `paths` globs; a minimal `M####` needs only `id`, `title`, and `paths`), boundary contracts (`K####` with `path::Symbol` pointers), and decision records (`D####`). Production code paths live exclusively in `Architecture`.

* **Knowledge** — AI documentation: sourced facts (`external` with `source` + optional version/date anchor, `observed` with `reproduce` + optional `vcs_rev`/date anchor) and internal `runbook`s (`<topic>`), linked one-way via `affects: [<ID...>]`.

* **Tracker** — Persistent findings (`I####` issues with minimal priority `blocker | normal | low`) and optional human-initiated directions (`P####` proposals, deferred past `v0.1`). Closed tracker items move to `.agents/archive/` (ignored by default reads).

* **Roadmap** *(optional, deferred past `v0.1`)* — Cross-cutting delivery stages (`S#`) linking Compass and Architecture IDs.

* **Checks & Receipts** — Thin pointers in `.agents/checks.json` from check IDs to existing project commands (`argv` + `check_files`), human-accepted bindings (`check_files_digest` + `spec_digest`), and `manual` sign-offs in VCS, paired with content-addressed automated pass/fail/blocked receipts in `.agents/.cache/` (never a custom test runner).

In the target project's existing `AGENTS.md`, Atlas only maintains a minimal 1-line pointer and the repository language — never the project's general constitution.

### 1.2 Explicit Non-Goals (Kept Outside Atlas)

To prevent scope creep, false-positive friction, and token bloat, the following concerns are **explicitly outside Atlas**:

* **Delegation & harness mechanics:** No Atlas delegation skill, no platform worker profiles (OpenCode, Codex, Pi), no MCP encapsulation, and no sandbox-specific workarounds.

* **End-user documentation:** `<docs path>/` is a product deliverable like code or tests. Atlas only enforces one boundary: user docs never live under `.agents/` and are never used as a fact source.

* **General project setup & code style:** Tech stack, formatters, linters, style elicitation, and CI strategy belong to the project's own `AGENTS.md`, not Atlas.

* **Session & VCS craft:** Ephemeral plans, tasklists, debugging notes, and commit/branch conventions stay in the session or normal repo rules — never in `.agents/`.

* **Test orchestration:** Complex test matrices and build pipelines belong in project scripts (`justfile`, `Makefile`, CI), referenced by Atlas only as single commands.

* **Adversarial policy engine:** No tamper-detection suites, blocking file-path fences, or rigid entry quotas. Atlas treats coding agents as forgetful, shortcut-prone juniors — not malicious attackers — favoring crisp mechanical visibility over brittle blockades.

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
| Tracker | Proposal *(optional)* | `P####` | `P0012` |
| Roadmap | Cross-cutting Stage | `S#` | `S1` |
| Knowledge | Topic | kebab-case slug | `faust-runtime` |

**Branch & concurrency note:** Sequential IDs (`atlas next-id`) are optimized for single-main / orchestrator workflows. When concurrent branches or worktrees mint IDs in parallel, `atlas lint` detects duplicate IDs on merge so collisions are caught deterministically before integration.

### 1.4 Ownership, Risk-Tiered Human Gates & Lifecycles

Bottom-up, agents report and draft; top-down, the user decides target state and confirms subjective proof.

Atlas explicitly balances **approval fatigue** against **silent drift**: hard human gates apply only where mistakes are durable and costly (target state, initial check bindings, and manual proof); everything else relies on compact mechanical visibility rather than repetitive yes/no prompts.

| Entity | Lifecycle States | Who Initiates / Edits | Human Gate |
| ----- | ----- | ----- | ----- |
| **Requirement / Bearing** | `draft → active → retired` | User decides; agent drafts | Confirmation required to activate, amend, or retire |
| **Coverage** | `unverified → observed → bound \| verified → stale` | Automated via bindings + cached receipts; agent proposes initial binding | **Tiered:** human confirms *initial* check-to-AC binding and `manual` layers; `bound` means VCS binding (`check_files_digest` + `spec_digest`) is accepted and intact, awaiting a local receipt in `.agents/.cache/` (e.g., fresh clone/worktree or `blocked` sandbox); passing receipts on an **unchanged** accepted check restore/keep `verified` automatically; if check files or normative spec text changed since acceptance, CLI flags `⚠ check files / spec modified` and holds at `stale` / `observed` until confirmed in close-out |
| **Architecture (`M`, `K`, `D`)** | `proposed → accepted → superseded` | User decides; agent drafts | Confirmation required; never mutated silently |
| **Knowledge** | `current \| stale` | Agent adds/refreshes with `source` or `reproduce` and `affects: [IDs]` | Mechanically surfaced (with version/`vcs_rev`/date anchors) via `atlas show` and `atlas affected`; no approval needed for sourced refreshes unless target state breaks |
| **Issue (`I####`)** | `open → triaged → resolved \| wontfix` | Agent or human (evidence required) | User triages and confirms close (batched at close-out; closed items move to `.agents/archive/`) |
| **Proposal (`P####`)** *(optional)* | `open → accepted \| deferred \| rejected` | **Human-initiated only** | Agents never invent, suggest, or file `P####` on their own |

**Checkpoint batching:** Normal work against already-active target state needs **zero** pre-work approval and at most **one** compact close-out checkpoint. Work changing target state uses at most **two** checkpoints: a brief target-state check up front and the close-out summary at the end.

### 1.5 Mutation Rules & CLI Enforcement

Process guardrails are **enforced by the `atlas` CLI**, not left to LLM prompt discipline alone:

* **Two-tier CLI validation on write:** Agents mutate `.agents/` through validating `atlas` CLI commands (never ad-hoc raw edits). Every write synchronously blocks on **local schema, trigger metadata, frontmatter link, and ID-uniqueness integrity**, while repo-reality checks (such as `path::Symbol` existence during mid-refactor states) run as **non-blocking warnings** and surface in `atlas lint` / close-out. Humans may still inspect or hand-edit plain-text files directly and validate via `atlas lint`.

* **No silent target-state edits:** During coding or auditing, agents never mutate Compass (`A`/`R`), Architecture (`M`/`K`/`D`), or Roadmap (`S`) silently. Unresolved conflicts discovered outside the current scope become an evidence-backed `I####`.

* **Direct human amendment (no ticket detour):** When the user explicitly requests or agrees to a target-state change in conversation, the agent applies it directly at the next checkpoint (trigger `user-direct`) — never forcing a synthetic `I####` create → triage → close loop.

* **Authorized triggers for target-state changes:** Every target-state mutation records one of:

  1. a triaged **`I####`** (bottom-up finding),

  2. an accepted human **`P####`** (planned direction), or

  3. **`user-direct`** (explicit direct user request/confirmation in session).

* **In-place evolution vs. `supersede` / `retire`:** `A####:R#`, `M####`, and `K####` may be amended **in-place** under an authorized trigger (VCS preserves edit history, avoiding ID-cascade churn across references); because accepted check bindings hash normative `R#`/`K####` text (`spec_digest`), any substantive edit — via CLI or human hand-edit — automatically degrades `verified` coverage to `stale` (`⚠ spec modified`) until re-verified/confirmed. `supersede` / `retire` is reserved for replacing, splitting, or dropping a concept, and is standard for decision records (`D####`) so rejected architectural reasoning stays preserved.

* **Evidence updates use proof gates, not tickets:** `Knowledge` updates require `source` or executed `reproduce` grounded in actual work (no speculative note dumps). `Coverage` updates via `atlas run-checks` receipts per the tiered gate rules in `1.4`. If a refreshed fact breaks target state, raise `I####` instead of editing target state.

* **Explicit Spike / Exploration path:** Exploratory prototyping requires no Atlas ceremony as long as active target state in `.agents/` remains untouched. New `M`/`K`/`D` or `A`/`R` entries are drafted only when consolidating a proven approach.

* **Main-session write boundary:** Only the main session mutates `.agents/`.

### 1.6 External Worker Boundary (Harness-Agnostic)

Atlas does not manage workers, but any external worker (Pi, OpenCode, Codex) can be used safely under three rules:

* **Write boundary:** External workers edit only code and tests in the assigned scope — never `.agents/`.

* **Narrow handoff:** The main session queries `atlas` for IDs, `path::Symbol` pointers, and checks, and passes only the bounded task packet to the worker.

* **Main-session proof:** A worker report is never verification; `atlas run-checks`, acceptance, and state updates always run in the main session.

### 1.7 Checks, Receipts & Mechanical Visibility

External test scripts and programs (e.g., `pytest` runners, headless host/DAW wrappers) stay in the project repo (`scripts/`, `tests/`) and plug into Atlas through a thin interface:

* **Canonical wrapper:** Registered automated checks point to a single canonical command (`argv`) that builds/prepares prerequisites and normalizes exit codes (`0` = `pass`, non-zero = `fail`). Ad-hoc invocations never produce acceptance receipts.

* **Explicit `blocked` state:** Receipts distinguish `pass`, `fail`, `skipped` (explicitly justified), and `blocked` (missing external tool, host, or device). Checks declare `requires` (checked in `PATH`); missing prerequisites deterministically report `blocked` and never silently `pass`.

* **Evidence layers & tiers:** Each check declares its evidence `layer` (e.g., `unit`, `core-offline`, `external-host`, `manual`) and `tier` (e.g., `work`, `release`). A `pass` on a lower layer never promotes a higher-layer or manual requirement to `verified`.

* **VCS bindings vs. cached receipts & layer-aware staleness:** VCS tracks check definitions, accepted bindings (`check_files_digest` + `spec_digest`), and `manual` sign-offs. Automated execution receipts live in VCS-ignored `.agents/.cache/`, content-addressed by `(check_id, composite_digest)` so branch switches (`git switch`) never leak stale greens. `composite_digest` hashes `check_files`, `spec_digest` (normative `R#` + linked `K####` text), and owning `M####` `paths` — hashing only direct `M####` modules for `unit`-layer checks, and including transitive `depends-on` `M####` modules for higher layers (`core-offline`, `external-host`). When any hashed input changes — including uncommitted working-tree or hand-edited `.agents/` changes — `verified` degrades deterministically to `stale`.

* **Visibility over hard fences (CLI close-out signals):** Rather than blocking healthy refactors with rigid locks, the CLI produces a compact, objective close-out summary directly from changed paths (via a thin optional VCS helper or file-hash comparison) and receipts — surfacing `⚠` attention markers when:

  1. check/test files (`check_files_digest`) or normative requirement/contract text (`spec_digest`) bound to an accepted check changed since acceptance,

  2. files outside the declared `M####` scope `paths` or files referenced by `K####` pointers were touched, or

  3. tracked `.agents/` files were modified (always listed separately in a short isolated block; `.agents/.cache/` updates never trigger this marker).

* **Optional enforceable `forbids`:** Architecture `forbids` rules may optionally link to a registered project check (e.g., dependency/import linter) without turning Atlas into a policy engine.

* **CLI-enforced log capping & workspace hygiene:** Check runs must not mutate tracked repo files. `atlas run-checks` captures `stdout`/`stderr` to `.agents/.cache/logs/` and prints only a bounded summary/tail plus the log path so verbose test runners never cause session token spikes. Failure artifacts go to VCS-ignored paths only.

* **Runbooks in Knowledge:** Operational setup, subsets, and debugging details for external suites live in `.agents/knowledge/` (`kind: runbook`), linked via an optional `runbook` slug on the check entry.

### 1.8 Core Capabilities (Skill Cut Still Open)

Regardless of how skills are eventually grouped or named, Atlas covers these task-oriented capabilities without duplicating workflow logic:

* **Init & Routing:** Initialize `.agents/` (plus 1-line `AGENTS.md` pointer), compact status, and *"What's next?"* routing.

* **Single Work Loop:** One unified *Start → Build → Close* loop for requirements, architectural changes, and bugfixes.

* **Drift Audit (`converge`):** Scoped comparison of code, tests, requirements, facts, and architecture boundaries.

* **Bounded Adoption (`adopt`):** Incremental onboarding of existing codebases (bounded scope, never whole-repo dumps).

### 1.9 Anti-Drift & Anti-Bloat Guardrails

* **Contracts (`K####`) store semantics + code pointers, never copied signatures:** Record responsibility, invariants (e.g., thread ownership, realtime rules), and `path::Symbol` pointers. The compiler and source code remain the single source of truth.

* **Single path resolution chain (`path → M####/K#### → A####:R#`):** `Compass` never stores file paths. `A####` declares default `M####` (and optional `K####`) references; `A####:R#` inherits that scope and may narrow it on cross-cutting areas so edits do not pull unrelated sibling requirements into context or mark them `stale`. Whenever `Architecture` is active, every effective `R#` mapping includes at least one `M####` (for directory glob ownership and receipt hashing).

* **Work threshold:** Trivial edits touching no requirement, module boundary, or contract require no Atlas ceremony.

* **Architecture threshold:** Only crate-level or top-level code/build/packaging boundaries receive `M####` (starting as a minimal 3-field entry: `id`, `title`, `paths`), and only cross-module interfaces receive `K####`. Internal helpers stay in code only.

* **Bounded L0/L1 retrieval (cold-start & path-first):** Before files change, `atlas status --summary` provides a compact active-only L0 index (`retired`/`resolved` omitted), and `atlas show <id|topic...>` returns target items with compact active neighbors, checks, `affects`-linked `Knowledge`, and 1-line tombstones for `superseded` `D####` records (preventing agents from reinventing rejected designs or falling back to broad `rg` scans across `.agents/`). Once paths are known or edited, agents enter via `atlas affected --paths <path...|changed> [--base <rev>]`.

* **Archive vs. in-place filtering:** Closed tracker items (`I####`, optional `P####`) move to `.agents/archive/` so active directories stay clean for humans and search tools; bundled `retired` `R#` sections and `superseded` `D####` records remain in place and are filtered or tombstoned by the CLI.

* **No speculative state stockpiling:** Agents never create speculative `draft`s, untracked session focus files, or generic `Knowledge` notes on spec.

* **Proposal hygiene:** `atlas status --summary` reports open proposal counts only (never full lists) to protect session context.

* **Portable cross-repo tracking:** Use neutral `export` / `import` handoffs (with optional local `--target <alias>` convenience) so cross-repo tracking works regardless of harness or sandbox.

* **Reality & hygiene linting (`atlas lint`):** Flags active references to `retired`/`superseded` IDs, duplicate IDs (branch merges), overlapping `M####` `paths` globs, `R#` mappings missing an `M####` when Architecture is active, broken `path::Symbol` pointers (missing file or token-boundary symbol match), and surfaces soft hygiene indicators (orphaned `draft`s, high untriaged `I####` counts) as visible warnings rather than rigid quotas.

### 1.10 Human Ergonomics

Atlas must stay understandable and low-friction for humans in daily work:

* **Readable filenames, immutable ID resolution:** Standalone Markdown files use `<ID>-<slug>.md` (e.g., `M0002-dsp-engine.md`) so file trees and PR diffs are immediately legible, while the CLI resolves strictly by the `<ID>` prefix so renaming a slug never breaks references.

* **Always pair IDs with short titles in conversation:** In chat and summaries, agents render `ID + title` (e.g., `K0004 (Audio-Thread Lock-Free)`). Humans never need to memorize or type raw IDs; agents resolve natural-language references via `atlas find` or the active `status --summary` index.

* **Progressive complexity:** Start small; never prompt the user to populate unused domains, and allow minimal 3-field `M####` entries (`id`, `title`, `paths`) without upfront `K####`, `D####`, or `forbids` ceremony.

* **Task-oriented interaction:** Humans speak in intent terms (*"What's next?"*, *"Build X"*, *"Audit drift"*), not internal schema taxonomy.

* **CLI orientation pulse:** Even when no `⚠` marker fires, the short CLI-generated close-out summary keeps the human's mental model of touched modules, checks, and `.agents/` state current without forcing extra approval loops.

### 1.11 Unified CLI Surface (`atlas`)

All CLI logic lives under `cli/` and is exposed as a single `atlas` executable in `PATH`:

* **Cross-cutting read/check verbs:** `atlas status [--summary]`, `atlas find <query>`, `atlas show <id|topic...>`, `atlas affected [--paths <path...|changed>] [--base <rev>] [--depth N] [--summary]`, `atlas lint`, `atlas run-checks`

* **Validating write verbs:** `atlas next-id <type>`, `atlas link <src> <rel> <dst>` (mutating explicit frontmatter relationship fields directly on the owning entity rather than a separate edge store), plus domain write commands (added incrementally per slice) with two-tier validation (`1.5`) and actionable error hints that keep `SKILL.md` files terse.

* **VCS-agnostic core:** Core staleness and change checks operate on files and content hashes. VCS detection for `--paths changed [--base <rev>]` stays a thin, optional `changed_paths()` helper added only for VCS backends actually needed — never a speculative multi-VCS adapter suite.

* **Typed relations (frontmatter fields / `link`):** `refs` (general reference), `depends-on`, `forbids`, `supersedes`, `spawned`, `affects`

### 1.12 Language Model

* **Repository language:** All `.agents/` data uses the project's repository language (recorded once in `AGENTS.md`).

* **Conversation language:** Chat only; never stored as a project rule.

## Open Decisions

Do not hardcode assumptions for these until resolved by a small spike or first real-world slice:

| Topic | Options | How / When to Decide |
| ----- | ----- | ----- |
| **Markdown frontmatter & `R#` section grammar** | Strict flat `---` YAML frontmatter parser/writer in Python stdlib (~60–80 lines, scalars + scalar lists) vs. optional `PyYAML`, plus exact `## R#:` section metadata syntax inside bundled `A####-<slug>.md` files (`.agents/checks.json` in stdlib JSON and `.agents/.cache/` receipt split are fixed) | Test with the first vertical slice against real VCS diffs, human hand-edits, and GitHub rendering |
| **Skill inventory & cut** | Task-oriented minimal set (preferred: e.g., `atlas`, `atlas-work`, `atlas-converge`, `atlas-adopt`) vs. domain-split skills; `P####` and `S#` remain deferred until core domains prove out | Decide with the first vertical slice; bias strongly toward minimal user-facing skills |
| **Cross-repo tracker** | Local `--target <alias>` + portable `export`/`import` with clear source-of-truth ownership rules | Decide when prototyping tracker between Synth and `faust-grip` |
| **CLI language** | Python (stdlib) for fast schema iteration vs. Rust single binary later | Default to Python stdlib for `v0.1`; revisit once schema stabilizes |
| **Skill installation** | Flat symlinks vs. `rsync` copy to `~/.agents/skills/` | Verify symlink behavior in Codex and Antigravity sandboxes |
