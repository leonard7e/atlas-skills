# Atlas Conventions

`convention-version: 0.12-draft`

This document is the repo-time design contract for **`atlas`**. It defines a lean, self-consistent core — **durable, ID-addressed project state in plain text and practical verification against it** — and separates stable foundations from deliberately open decisions.

At runtime in target projects, the stable rules from this document live in the core `atlas` skill (and lean `ref/` files) — never duplicated across sub-skills.

## 1. Stable Core

### 1.1 Logical Domains & Storage Contract

Target projects store durable Atlas state under **`.agents/atlas/`** (keeping it separate from harness directories like `.agents/skills/` or `.agents/rules/`, and doubling as workspace detection) as **human-readable plain-text files** tracked in the project's VCS across canonical subdirectories: `compass/`, `architecture/`, `knowledge/` (`<topic>.md`, no ID prefix), `tracker/`, and flat `archive/` (plus stdlib-JSON `.agents/atlas/checks.json` for check definitions and accepted bindings). Entity Markdown files use `<ID>-<slug>.md` with flat `---` frontmatter, resolved strictly by `<ID>` prefix so slug edits never break links. Plain text is the sole source of truth for target state: diffable in reviews, mergeable across branches, and directly readable or editable by humans without running the CLI. Binary databases (such as SQLite) are not used.

Ephemeral automated check receipts and captured runner logs live under VCS-ignored **`.agents/atlas/.cache/`**, keeping normal code commits free of `.agents/atlas/` diff noise and branch merge conflicts. `atlas init` writes a one-line `.agents/atlas/.gitignore` (`/.cache/`) as a Git/jj convenience (other VCS backends ignore `.agents/atlas/.cache/` using their native ignore rules).

Domains are **progressive (opt-in)**: a project activates only the domains it needs; unused domains stay silent in status output and agent prompts.

* **Compass** — Domain "what & why" (**100% path-free**): functional areas (`A####`, referencing default `Architecture` IDs), requirements (`A####:R#`, inheriting area architecture references with optional per-`R#` narrowing), acceptance criteria, and verification coverage.

* **Architecture** — Structural "how & where": system map (`depends-on` / `forbids`), modules (`M####`, owning repo code or build path prefixes; a minimal `M####` needs only `id`, `title`, and `paths`), boundary contracts (`K####` with frontmatter `pointers: [<path::Symbol>...]`), and decision records (`D####`). Production code paths live exclusively in `Architecture`.

* **Knowledge** — AI documentation: one `kind` per file (`external` with `source` + optional `version`/`date` anchor, `observed` with `reproduce` + optional `vcs_rev`/`date` anchor, or internal `runbook`), with canonical frontmatter `title`, `kind`, `status`, `affects: [<ID...>]`, and kind-specific anchor keys so observations never overwrite external references.

* **Tracker** — Persistent findings (`I####` issues with minimal priority `blocker | normal | low`, optional `affects` / `refs` including Knowledge slugs, and `resolution` on close) and optional human-initiated directions (`P####` proposals, deferred past `v0.1`). Closed tracker items move to flat `.agents/atlas/archive/` (ignored by default reads/search/lint hygiene, still checked by `next-id`, duplicate-ID checks, explicit `show <ID>`, and historical `- trigger: I####` validation).

* **Roadmap** *(optional, deferred past `v0.1`)* — Cross-cutting delivery stages (`S#`) linking Compass and Architecture IDs.

* **Checks & Receipts** — Thin pointers in `.agents/atlas/checks.json` from check IDs (`chk-<slug>`) to existing project commands (`argv` + `check_files`) or `manual` sign-off prompts, human-accepted bindings (`check_files_digest` + per-`R#` `spec_digests` map), and `manual` sign-offs in VCS, paired with content-addressed automated pass/fail/blocked receipts in `.agents/atlas/.cache/` (never a custom test runner).

In the target project's existing `AGENTS.md`, Atlas only maintains a minimal 1-line pointer and the repository language — never the project's general constitution.

### 1.2 Explicit Non-Goals (Kept Outside Atlas)

To prevent scope creep, false-positive friction, and token bloat, the following concerns are **explicitly outside Atlas**:

* **Delegation & harness mechanics:** No Atlas delegation skill, no platform worker profiles (OpenCode, Codex, Pi), no MCP encapsulation, and no sandbox-specific workarounds.

* **End-user documentation:** `<docs path>/` is a product deliverable like code or tests. Atlas only enforces one boundary: user docs never live under `.agents/` and are never used as a fact source.

* **General project setup & code style:** Tech stack, formatters, linters, style elicitation, and CI strategy belong to the project's own `AGENTS.md`, not Atlas.

* **Session & VCS craft:** Ephemeral plans, tasklists, debugging notes, and commit/branch conventions stay in the session or normal repo rules — never in `.agents/atlas/`.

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
| Checks | Check | `chk-<slug>` | `chk-gain-clamp` |

**Branch & concurrency note:** Sequential IDs (`atlas next-id`) are optimized for single-main / orchestrator workflows. When concurrent branches or worktrees mint IDs in parallel, `atlas lint` detects duplicate IDs (including `archive/`) on merge so collisions are caught deterministically before integration. Any command resolving an ambiguous `<ID>` (`show`, `link`/`unlink`, `issue triage|close`, `--trigger <ID>`) fails non-zero listing all colliding file paths (never picks the first match). `atlas next-id` stays usable read-only during collisions (`max(all IDs incl. archive) + 1`). Resolution convention: keep the `archive/` / `main` / historically referenced ID and re-mint the incoming branch file via `atlas repair-id <old-path> <new-id>`.

### 1.4 Ownership, Risk-Tiered Human Gates & Lifecycles

Bottom-up, agents report and draft; top-down, the user decides target state and confirms subjective proof.

Atlas explicitly balances **approval fatigue** against **silent drift**: hard human gates apply only where mistakes are durable and costly (target state, initial check bindings, and manual proof); everything else relies on compact mechanical visibility rather than repetitive yes/no prompts.

| Entity | Lifecycle States | Who Initiates / Edits | Human Gate |
| ----- | ----- | ----- | ----- |
| **Requirement / Bearing** | `draft → active → retired` | User decides; agent drafts | Confirmation required to activate, amend, or retire |
| **Coverage** | `unverified → observed → bound \| failing \| work-ok \| verified → stale` | Automated via bindings + cached receipts; agent proposes initial binding | **Tiered:** checks bind to **`A####:R#`** (ACs stay plain Markdown bullets protected by `spec_digests[req_id]`, no AC IDs). Human confirms *initial* check-to-`R#` binding and `manual` checks. `observed` = *never-accepted* check ran and passed. `bound` = VCS binding intact, awaiting a local receipt in `.agents/atlas/.cache/` (no receipt exists yet for `check_id`). `failing` = at least one bound check ran at the current digest and exited non-zero (`fail`). `work-ok` = at least one `work` check is bound and **all** bound `work` checks pass, while `release`/`manual` checks remain open, stale, or blocked (keeps daily work unblocked without diluting `verified`). `verified` = at least one accepted check is bound and **all** bound checks (`work`, `release`, and `manual`) currently pass. `stale` has two explicit causes: **`code-stale`** (receipt exists only for an older digest after module/`K####.pointers` edits → fixed by `atlas run-checks`, *no* `atlas accept`) vs. **`binding-stale`** (`check_files_digest`, `spec_digests`, or `prompt_digest` changed → flags `⚠ check files / spec modified` and requires human confirmation via `atlas accept`) |
| **Architecture (`M`, `K`, `D`)** | `proposed → accepted → superseded` | User decides; agent drafts | Confirmation required; never mutated silently |
| **Knowledge** | `current \| stale` | Agent adds/refreshes with `source` or `reproduce` and `affects: [IDs]` | Mechanically surfaced (with version/`vcs_rev`/date anchors) via `atlas show` and `atlas affected`; no approval needed for sourced refreshes (if a refreshed fact contradicts target state, keep target state untouched and raise `I####`) |
| **Issue (`I####`)** | `open → triaged → resolved \| wontfix` | Agent or human (evidence required) | User triages and confirms close (batched at close-out; closed items move to `.agents/atlas/archive/`; any later `R#` amendment after a `wontfix` close uses `user-direct`) |
| **Proposal (`P####`)** *(optional)* | `open → accepted \| deferred \| rejected` | **Human-initiated only** | Agents never invent, suggest, or file `P####` on their own |

**Checkpoint batching:** Normal work against already-active target state needs **zero** pre-work approval and at most **one** compact close-out checkpoint. Work changing target state uses at most **two** checkpoints: a brief target-state check up front and the close-out summary at the end.

### 1.5 Mutation Rules & CLI Enforcement

Process guardrails are **enforced by the `atlas` CLI**, not left to LLM prompt discipline alone:

* **Two-tier CLI validation on write:** Agents mutate `.agents/atlas/` through validating `atlas` CLI commands (never ad-hoc raw edits). Every write synchronously blocks on **local schema, trigger metadata, frontmatter link, and ID-uniqueness integrity**, while repo-reality checks (such as `path::Symbol` existence during mid-refactor states) run as **non-blocking warnings** and surface in `atlas lint` / close-out. Humans may still inspect or hand-edit plain-text files directly and validate via `atlas lint`.

* **No silent target-state edits:** During coding or auditing, agents never mutate Compass (`A`/`R`), Architecture (`M`/`K`/`D`), or Roadmap (`S`) silently. Unresolved conflicts discovered outside the current scope become an evidence-backed `I####`.

* **Direct human amendment (no ticket detour):** When the user explicitly requests or agrees to a target-state change in conversation, the agent applies it directly at the next checkpoint (trigger `user-direct`) — never forcing a synthetic `I####` create → triage → close loop.

* **Authorized triggers for target-state changes:** Every target-state mutation records one of:

  1. a triaged **`I####`** (bottom-up finding),

  2. an accepted human **`P####`** (planned direction), or

  3. **`user-direct`** (explicit direct user request/confirmation in session).

  **Minimal-entry defaults:** On minimal 3-field `M####` entries (`id`, `title`, `paths`), omitted `status` defaults to `accepted`. Omitting `trigger` is permitted only during initial bootstrap/`adopt` or human hand-edits; CLI mutations against an active repo require `--trigger`. On Compass areas `A####`, `trigger` is optional when individual `R#` sections carry their own `trigger`.

* **In-place evolution vs. `supersede` / `retire`:** `A####:R#`, `M####`, and `K####` may be amended **in-place** under an authorized trigger (VCS preserves edit history, avoiding ID-cascade churn across references); because accepted check bindings hash normative `R#` text plus linked `K####` body prose/invariants (`spec_digests[req_id]`), any substantive edit — via CLI or human hand-edit — automatically degrades `verified`, `work-ok`, or `bound` coverage to `stale` (`⚠ spec modified`) until re-verified/confirmed via `atlas accept`. `supersede` / `retire` is reserved for replacing, splitting, or dropping a concept, and is standard for decision records (`D####`) so rejected architectural reasoning stays preserved.

* **Evidence updates use proof gates, not tickets:** `Knowledge` updates require `source` or executed `reproduce` grounded in actual work (no speculative note dumps; if a user cites a spike result without a runnable `reproduce` command, ask for it rather than fabricating one). `Coverage` updates via `atlas run-checks` receipts per the tiered gate rules in `1.4`. If a refreshed fact breaks target state, raise `I####` instead of editing target state.

* **Explicit Spike / Exploration path:** Exploratory prototyping requires no Atlas ceremony as long as active target state in `.agents/atlas/` remains untouched. New `M`/`K`/`D` or `A`/`R` entries are drafted only when consolidating a proven approach.

* **Main-session write boundary:** Only the main session mutates `.agents/atlas/`.

### 1.6 External Worker Boundary (Harness-Agnostic)

Atlas does not manage workers, but any external worker (Pi, OpenCode, Codex) can be used safely under three rules:

* **Write boundary:** External workers edit only code and tests in the assigned scope — never `.agents/atlas/`.

* **Narrow handoff:** The main session queries `atlas` for IDs, `path::Symbol` pointers, and checks, and passes only the bounded task packet to the worker.

* **Main-session proof:** A worker report is never verification; `atlas run-checks`, acceptance, and state updates always run in the main session.

* **Breach recovery:** If `atlas affected --paths changed --scope <ID...>` flags tracked `.agents/atlas/` modifications after an external worker run: **(1)** do not auto-revert or run `atlas accept`, **(2)** inspect the full `.agents/atlas/` VCS diff (including `checks.json`), and **(3)** ask the human at the single close-out checkpoint to revert via VCS or explicitly ratify (`user-direct`). Content-addressed `.cache/receipts/` need no manual cleanup after a revert.

### 1.7 Checks, Receipts & Mechanical Visibility

External test scripts and programs (e.g., `pytest` runners, headless host/DAW wrappers) stay in the project repo (`scripts/`, `tests/`) and plug into Atlas through a thin interface:

* **Canonical wrapper:** Registered automated checks point to a single canonical command (`argv`) that builds/prepares prerequisites and normalizes exit codes (`0` = `pass`, non-zero = `fail`). Ad-hoc invocations never produce acceptance receipts.

* **Explicit `blocked` state:** Receipts distinguish `pass`, `fail`, `skipped` (explicitly justified), and `blocked` (missing external tool, host, or device). Checks declare optional `requires` (checked in `PATH`); missing `requires` entries **or** a missing `argv[0]` executable deterministically report `blocked` and never silently `pass`. `run-checks` always re-checks `requires` rather than short-circuiting on a cached `blocked` receipt.

* **Execution modes & tiers (no layer hierarchy):** Each check is bound to one or more **`reqs` (`A####:R#`) or `enforces` (`M####`)** entries and declares an execution mode — **automated** (`argv`, optional `requires`, `check_files`) or **`manual`** (human sign-off `prompt`, no `argv`/`check_files`) — plus **`tier: work | release`**. `atlas run-checks` runs `work` checks by default (fast daily loop), reuses matching cached `pass` receipts unless `--force` is given, and exits `0` (zero `fail`/`blocked`), `1` (at least one `fail`, including `binding-stale (fail)`), or `2` (at least one `blocked`, zero `fail`). `--tier all` runs `work` and `release`; `--check <id...>` selects explicit checks; `--affected` keeps default `--tier work` (unless `--tier all`) and selects checks on directly touched + downstream `depends-on` modules.

* **VCS bindings vs. cached receipts & staleness:** VCS tracks `.agents/atlas/checks.json` (`schema_version`, check entries with `id`, `mode`, `tier`, `argv`/`prompt`, `check_files`, optional `requires`, `reqs`, optional `enforces`, `accepted`, `check_files_digest`, `spec_digests`, and for `manual` checks `manual_signoff: {status: "pass"|"fail"|"skipped", date, direct_modules_digest, spec_digests, prompt_digest, note?}` — snapshotting `spec_digests` and `prompt_digest` independently so `atlas accept` after a spec/prompt edit never silently resurrects an old manual `pass`). Automated execution receipts live in VCS-ignored `.agents/atlas/.cache/receipts/<check_id>-<digest_hex>.json` (hex digest without the `sha256:` prefix; storing `check_id`, `composite_digest`, `status`, `exit_code` [`null` when `blocked`], `log_path` [repo-relative, `null` when `blocked`], optional `reason` [e.g., missing `requires`], `argv`, optional `vcs_rev`), content-addressed by `(check_id, composite_digest)` so branch switches (`git switch`) never leak stale greens. When `check_files_digest` or `spec_digests` mismatch on a previously accepted check, `atlas run-checks` still runs the command and writes the receipt at the current digest, prints `binding-stale (pass|fail)`, and holds coverage at `stale` (`binding-stale`) with `⚠` until confirmed via `atlas accept` (exit `0` on `binding-stale (pass)` with an explicit `stale` summary line so it is never mistaken for `verified`, exit `1` on `fail`).
  * **Canonical `spec_digests[req_id]` inputs:** SHA-256 over normalized (LF, trimmed trailing whitespace) normative `R#` title + body/AC bullets + body prose/invariants of linked `K####` contracts (sorted by `K####` ID). Lifecycle/routing metadata (`status`, `trigger`, `- arch:`, `- refs:`) and **`K####.pointers`** are **excluded** so a pure symbol rename triggers `lint`/pointer warnings instead of invalidating every inheriting check.
  * **Automated checks (`work` and `release`)** hash `check_files`, `spec_digests` (`{}` for `enforces`-only checks), **owned-only files** (longest-prefix-wins) of direct owning/`enforces` **`M####` + transitive `depends-on` `M####`** (plus `forbids` target modules for `enforces` checks), and **files referenced by linked `K####.pointers`** (so fast `work` checks catch edits in lower modules and out-of-module contract files).
  * **`manual` checks** invalidate only on changes to **owned-only files of direct owning `M####` paths, `spec_digests`, or `prompt_digest`** (never transitively over `depends-on`, avoiding perpetual manual re-checks after unrelated low-level fixes).
  * **Deterministic hash excludes:** Module hashing **always** excludes `.agents/` (preventing `.cache/` self-invalidation loops) and VCS metadata dirs (`.git/`, `.jj/`). When the optional thin VCS helper is available (e.g., `git ls-files --cached --others --exclude-standard`), it supplies tracked and non-ignored working-tree files; otherwise a fixed fallback excludes dot-dirs and common build/dependency directories (`target`, `build`, `dist`, `node_modules`, `__pycache__`, `.venv`).
  * When any hashed input changes — including uncommitted working-tree or hand-edited `.agents/atlas/` changes — `verified`, `work-ok`, or `bound` degrades deterministically to `stale`.

* **Visibility over hard fences (parameter-free close-out signals):** Rather than requiring mandatory `--scope` flags or blocking healthy refactors, `atlas affected --paths changed` (exit `0`, informational) produces a compact, objective close-out pulse:
  * If duplicate IDs exist anywhere (including `archive/`), prints a 1-line header `⚠ duplicate IDs detected — run atlas lint`.
  * Always prints direct `Touched modules: M#### (Title), ...` separately from downstream `depends-on` dependents (bounded by `--depth N`), active `D####` linked via `refs` (plus 1-line tombstones of any `D####` they supersede), neutral non-invalidated `manual` checks on affected downstream modules, and `affects`-linked `Knowledge` (with version/`vcs_rev`/date anchors). Always evaluates global `check_files_digest` / `spec_digests` / `prompt_digest` drift (even when only `.agents/atlas/` files changed and zero `M####` modules were touched) and surfaces **every** check invalidated by the edit regardless of `--depth N`.
  * Excludes `check_files` and `.agents/atlas/` from unmapped paths; lists other changed files outside all `M####` neutrally as `Unmapped paths: ...` (no `⚠`, avoiding false alarms on `docs/`, `README.md`, or partially adopted repos).
  * Surfaces **`⚠` attention markers** only for genuine risk signals:
    1. check/test files (`check_files_digest`) or normative requirement/contract text (`spec_digests`) bound to an accepted check changed since acceptance,
    2. affected checks remain `stale` (module code changed without re-running `run-checks`) or `failing`,
    3. files referenced by `K####` boundary pointers were touched,
    4. tracked `.agents/atlas/` files were modified (listed separately in a short isolated block; `.agents/atlas/.cache/` updates never trigger this marker), or
    5. optional `--scope <ID...>` was passed (valid IDs: `M####`, `K####`, `A####`, `A####:R#`; `M####` expands to owned-only paths + bound `check_files`, never transitive `depends-on`, **never** `.agents/atlas/`) and files outside that scope changed.

* **Optional enforceable `forbids`:** Architecture `forbids` rules may optionally link to a registered project check (`enforces: ["M####", ...]`, e.g., dependency/import linter) without turning Atlas into a policy engine.

* **CLI-enforced log capping & workspace hygiene:** Check runs must not mutate tracked repo files. `atlas run-checks` captures merged `stdout`/`stderr` to `.agents/atlas/.cache/logs/<check_id>-<digest_hex>.log`. Terminal output prints a 1-line status on `pass`; on `fail`, it prints total line count + the last **40 lines / 4 KiB** + repo-relative `log_path` so verbose test runners never cause session token spikes. Failure artifacts go to VCS-ignored paths only.

* **Runbooks in Knowledge:** Operational setup, subsets, and debugging details for external suites live in `.agents/atlas/knowledge/` (`kind: runbook`), linked via an optional `runbook` slug on the check entry.

### 1.8 Core Capabilities (Skill Cut Still Open)

Regardless of how skills are eventually grouped or named, Atlas covers these task-oriented capabilities without duplicating workflow logic:

* **Init & Routing:** Initialize `.agents/atlas/` (plus `.agents/atlas/.gitignore` for `/.cache/` as Git/jj convenience and 1-line `AGENTS.md` pointer), compact status, and *"What's next?"* routing.

* **Single Work Loop:** One unified *Start → Build → Close* loop for requirements, architectural changes, and bugfixes.

* **Drift Audit (`converge`):** Scoped comparison of code, tests, requirements, facts, and architecture boundaries.

* **Bounded Adoption (`adopt`):** Incremental onboarding of existing codebases (bounded scope, never whole-repo dumps).

### 1.9 Anti-Drift & Anti-Bloat Guardrails

* **Contracts (`K####`) store semantics + code pointers, never copied signatures:** Record responsibility, invariants (e.g., thread ownership, realtime rules), and frontmatter `pointers: [<path::Symbol>...]` entries. The compiler and source code remain the single source of truth.

* **Single path resolution chain (`path → M####/K#### → A####:R#`):** `Compass` never stores file paths. `A####` declares default `M####` (and optional `K####`) references; `A####:R#` inherits that scope, and an explicit per-`R#` `- arch:` **replaces** (never unions with) `A####.arch` so cross-cutting edits do not pull unrelated sibling requirements into context or mark them `stale`. Whenever `Architecture` is active, every effective `R#` mapping includes at least one `M####` (for directory ownership and receipt hashing).

* **Work threshold:** Trivial edits touching no requirement, module boundary, or contract require no Atlas ceremony.

* **Architecture threshold & longest-prefix ownership:** Only crate-level or top-level code/build/packaging boundaries receive `M####` (starting as a minimal 3-field entry: `id`, `title`, `paths`), and only cross-module interfaces receive `K####`. Internal helpers stay in code only. `M####.paths` are plain repo path prefixes (directories or files; optional trailing `/` or `/**` normalized) matched by **path-segment prefix** (`Path.is_relative_to` semantics, so `src/dsp` never matches `src/dsp_old`) with **longest-prefix-wins** (no `!` negative globs). When a new `M####` carves out a subtree from an existing parent `M####`, the CLI emits a non-blocking warning (`⚠ M#### carves out paths from M#### — review affected R#, K#### pointers, and add depends-on only if parent uses child`).

* **Bounded L0/L1 retrieval (cold-start & path-first):** Before files change, `atlas status --summary` provides a compact active-only L0 index of `A####` / `M####` titles plus `R#` / issue / proposal counts (omitting full `R#` and proposal lists to protect token budgets as projects grow). `atlas find <query>` searches active titles/bodies (including `## R#:` sections) **and** emits 1-line tombstones for matching `superseded` `D####` records (`D0001 [superseded by D0002]: <title>`, derived from reverse `supersedes` edges; omit empty `supersedes: []`). `atlas show <id|topic...>` returns target items with active neighbors, **inherited `M####.paths` for `A####:R#`**, bound checks, `refs`-linked `D####` (with tombstones of any `D####` they supersede), `affects`-linked `Knowledge` (for `superseded` `D####`, header tombstone + historical body), preventing agents from reinventing rejected designs or falling back to broad `rg` scans across `.agents/atlas/`. Once paths are known or edited, agents enter via `atlas affected --paths <path...|changed> [--base <rev>]` (`--base` uses merge-base `<rev>...HEAD` + working tree).

* **Archive vs. in-place filtering:** Closed tracker items (`I####`, optional `P####`) move to flat `.agents/atlas/archive/` so active directories stay clean for humans and search tools (`next-id`, duplicate-ID checks, explicit `show <ID>`, and historical `- trigger: I####` validation still include `archive/`); bundled `retired` `R#` sections and `superseded` `D####` records remain in place and are filtered or tombstoned by the CLI.

* **No speculative state stockpiling:** Agents never create speculative `draft`s, untracked session focus files, or generic `Knowledge` notes on spec.

* **Proposal hygiene:** `atlas status --summary` reports open proposal counts only (never full lists) to protect session context.

* **Portable cross-repo tracking:** Use neutral `export` / `import` handoffs (with optional local `--target <alias>` convenience) so cross-repo tracking works regardless of harness or sandbox.

* **Reality & hygiene linting (`atlas lint`):** Exits `1` on hard integrity errors (duplicate IDs across active dirs + `archive/`, invalid schema/links) and `0` on soft warnings. Flags active references to `retired`/`superseded` IDs, duplicate identical `M####` path prefixes or non-existent declared `M####` paths (nested subtrees are valid under longest-prefix-wins), `R#` mappings missing an `M####` when Architecture is active, **orphaned `M####` (zero `R#` references and not referenced by `enforces`, `forbids`, or accepted `D####.refs` — soft info note during partial adoption)** or `R#` referencing a parent `M####` while a linked `K####` pointer lives under a carved-out child `M####`, broken `path::Symbol` pointers (missing file or token-boundary symbol match), and surfaces soft hygiene indicators (orphaned `draft`s, high untriaged `I####` counts) as visible warnings rather than rigid quotas.

### 1.10 Human Ergonomics

Atlas must stay understandable and low-friction for humans in daily work:

* **Readable filenames, immutable ID resolution:** Standalone Markdown files use `<ID>-<slug>.md` (e.g., `M0002-dsp-engine.md`) so file trees and PR diffs are immediately legible, while the CLI resolves strictly by the `<ID>` prefix so renaming a slug never breaks references.

* **Always pair IDs with short titles in conversation:** In chat and summaries, agents render `ID + title` (e.g., `K0004 (Audio-Thread Lock-Free)`). Humans never need to memorize or type raw IDs; agents resolve natural-language references via `atlas find` or the active `status --summary` index.

* **Progressive complexity:** Start small; never prompt the user to populate unused domains, and allow minimal 3-field `M####` entries (`id`, `title`, `paths`) without upfront `K####`, `D####`, or `forbids` ceremony.

* **Task-oriented interaction:** Humans speak in intent terms (*"What's next?"*, *"Build X"*, *"Audit drift"*), not internal schema taxonomy.

* **CLI orientation pulse:** Even when no `⚠` marker fires, the short CLI-generated close-out summary keeps the human's mental model of touched modules, unmapped paths, checks, and `.agents/atlas/` state current without forcing extra approval loops.

### 1.11 Unified CLI Surface (`atlas`)

All CLI logic lives under `cli/` and is exposed as a single `atlas` executable in `PATH`:

* **Cross-cutting read/check verbs:** `atlas status [--summary]`, `atlas find <query>`, `atlas show <id|topic...>`, `atlas affected [--paths <path...|changed>] [--base <rev>] [--scope <id...>] [--depth N] [--summary]`, `atlas lint`, `atlas run-checks [--tier work|all] [--check <id...>] [--affected] [--force]`

* **Read/check output contracts:**
  * `status --summary` — active `A####` / `M####` titles + coverage/issue/open-proposal counts only (never full `R#` or proposal lists).
  * `show <id|topic...>` — full entry plus active neighbors; for `A####:R#`, inlines resolved `M####.paths`, live coverage state, and bound check metadata; for `D####`, includes 1-line `superseded` tombstones; resolves archived `I####` when requested explicitly.
  * `run-checks` — prints per-check `pass | fail | blocked | skipped` (and `manual-pass | manual-pending | manual-stale` for manual checks), `reason` when `blocked`, `enforces: M#### — <status>` for `reqs: []` architecture checks, `binding-stale (pass|fail)` on digest drift, `log_path` + tail cap on failure, and resulting `A####:R#` coverage states (exit `0` = zero `fail`/`blocked`, `1` = `fail`, `2` = `blocked` with zero `fail`). On digest drift + missing tool, displays `stale (blocked: ...)`.
  * `affected --paths changed` — exit `0` (informational); duplicate-ID 1-line header when present, direct `Touched modules:` separated from downstream `depends-on` dependents (`--depth N`, default `1`), `refs`-linked `D####` (with superseded tombstones), neutral `Unmapped paths:`, neutral non-invalidated downstream `manual` checks, `affects`-linked `Knowledge` with anchors, global `spec_digests`/`check_files_digest`/`prompt_digest` drift, **all invalidated checks regardless of `--depth`**, and `⚠` markers (`1.7`); `--summary` omits per-file lists.

* **Validating write verbs:** `atlas next-id <A|M|K|D|I>`, `atlas repair-id <old-path> <new-id>` (exempt from global duplicate-ID write block; renames `<ID>-<slug>.md` + `id:` and lists inbound `trigger`/`refs`/`spawned` pointers for human review), `atlas link <src> <rel> <dst> [--trigger <...>]` / `atlas unlink <src> <rel> <dst> [--trigger <...>]` (mutating explicit frontmatter fields or `A####:R#` bullet metadata directly on the owning entity rather than a separate edge store), `atlas accept <chk-id...> [--manual pass|fail|skipped [--note "..."]]` (records/refreshes binding digests and manual sign-off snapshots only after human confirmation), `atlas knowledge add|refresh`, `atlas issue create|triage|close` (`create` auto-mints ID via `next-id` unless supplied; `close` as `resolved | wontfix` moves to `archive/`), plus remaining domain create/amend verbs (added incrementally per slice, taking `--trigger <I####|P####|user-direct>` for active-repo target-state writes) with two-tier validation (`1.5`) and actionable error hints that keep `SKILL.md` files terse.

* **VCS-agnostic core:** Core staleness and change checks operate on files and content hashes. VCS detection for `--paths changed [--base <rev>]` and ignore-aware file listing stays a thin, optional helper added only for VCS backends actually needed — never a speculative multi-VCS adapter suite.

* **Typed relations (frontmatter fields / `link`):** `arch` (Compass → `M####`/`K####`), `refs` (general reference), `depends-on`, `forbids`, `supersedes`, `spawned`, `affects`

### 1.12 Language Model

* **Repository language:** All `.agents/atlas/` data uses the project's repository language (recorded once in `AGENTS.md`).

* **Conversation language:** Chat only; never stored as a project rule.

## Open Decisions

Do not hardcode assumptions for these until validated by repo-internal design scenarios (`tests/scenarios/`) or the first vertical slice:

| Topic | Options | How / When to Decide |
| ----- | ----- | ----- |
| **Markdown frontmatter parser** | Strict flat `---` YAML frontmatter parser/writer in Python stdlib (~60–80 lines, scalars + scalar lists) vs. optional `PyYAML`. (Settled: `.agents/atlas/checks.json` in stdlib JSON, `.agents/atlas/.cache/` receipt split, and bundled `A####-<slug>.md` using `## R#: <Title>` followed immediately by a tight bullet list of known metadata keys — `- status:`, `- trigger:`, optional `- arch:` / `- refs:` — terminating at the first blank line before prose/AC bullets.) | Dry-run against `tests/scenarios/` for VCS diffs, human hand-edits, and GitHub rendering before coding the parser |
| **Skill inventory & cut** | Task-oriented minimal set (preferred: e.g., `atlas`, `atlas-work`, `atlas-converge`, `atlas-adopt`) vs. domain-split skills; `P####` and `S#` remain deferred until core domains prove out | Dry-run against `tests/scenarios/` and lock before drafting `skills/` |
| **Cross-repo tracker** | Local `--target <alias>` + portable `export`/`import` with clear source-of-truth ownership rules | Decide when prototyping tracker between Synth and `faust-grip` |
| **CLI language** | Python (stdlib) for fast schema iteration vs. Rust single binary later | Default to Python stdlib for `v0.1`; revisit once schema stabilizes |
| **Skill installation** | Flat symlinks vs. `rsync` copy to `~/.agents/skills/` | Verify symlink behavior in Codex and Antigravity sandboxes |
