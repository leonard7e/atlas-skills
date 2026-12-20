# Atlas Conventions

`convention-version: 0.12-draft`

Atlas helps people and coding agents work on large projects across sessions.
When the codebase no longer fits in context, agents can overlook a requirement,
revive a rejected design or mistake a weakened test for a fix. Atlas connects
the intended behavior, the decisions behind it and the evidence that still
applies to the current code.

The [specification index](#specification-index) links the four detailed
contracts for the Atlas skill family and the unified `atlas` CLI.

## 1. Stable Core

### Design principles

- **Keep the cost proportional to the risk.** A cosmetic typo needs no bookkeeping.
  A changed acceptance criterion deserves human review. Add a safeguard only
  when it prevents a concrete mistake worth the ongoing effort.
- **Retrieve a small working context.** Start with titles, IDs or changed paths.
  Follow relevant links on demand. A change to a shared module must still expose
  every invalidated check, even when the dependency view is short.
- **Keep intent under human control.** Agents may discover drift and propose
  changes. People decide the target state and judge subjective evidence.
  Batch decisions and explain their consequences in ordinary project language.
- **Make evidence inspectable.** Store durable state as reviewable, ID-addressed
  plain text in version control. Keep automated results local and tied to their
  inputs so a cached pass remains valid only while those inputs match.
- **Make risk visible.** Reject inconsistent records at write time. Surface
  discrepancies with the working tree for review so a refactor can proceed
  through intermediate states.

### Domain model

Adopt domains incrementally. Unused domains stay silent in prompts and status.

| Domain | Question it answers |
| --- | --- |
| Compass | What behavior matters and why? Areas, requirements, acceptance criteria and coverage stay path-free. |
| Architecture | Where does it live and what constrains it? Modules own production paths, contracts describe boundaries, and decisions preserve reasoning. |
| Knowledge | Which external sources, reproducible observations and runbooks inform the work? |
| Tracker | Which reported problems or human proposals need a decision? |
| Checks & Receipts | Which project checks support a claim, and are their results current? |
| Roadmap | Which delivery stages span areas and modules? |

Proposals and Roadmap are optional and deferred beyond `v0.1`.

### Explicit non-goals

- The project owns its toolchain, style, CI, test matrices and build pipelines.
  Atlas calls existing project commands.
- End-user documentation belongs outside `.agents/` and never serves as a fact source.
- Session plans, task lists, debugging notes and VCS practices stay with the
  session or project.
- The harness owns command approval policies, worker orchestration, platform
  profiles, MCP wrappers and sandbox workarounds.
- Atlas addresses omissions and shortcuts. Adversarial tamper detection,
  blocking path fences and rigid entry quotas are outside its scope.

### Language and delivery

Target-project data uses the repository language recorded once in its `AGENTS.md`.
Conversation language stays in chat. At runtime the core `atlas` skill and lean
`ref/` files carry shared guidance once. Sub-skills refer to it.

## Specification index

Each document owns the rules for its question. Follow the links as needed.

| Question | Authoritative reference |
| --- | --- |
| What can be stored, linked or archived? | [Schema](spec/SCHEMA.md) |
| What can I invoke and what will it report? | [CLI](spec/CLI.md) |
| When does evidence count or expire? | [Verification](spec/VERIFICATION.md) |
| When do I act, ask or leave Atlas out? | [Workflows](spec/WORKFLOWS.md) |

## Open Decisions

Keep these choices open until a design exercise or the relevant implementation
slice supplies evidence. The linked specifications contain the settled parts.

### Implementation choices

- **Frontmatter parser.** Compare a small Python stdlib reader/writer for flat
  scalars and scalar lists with PyYAML. Check hand edits, VCS diffs and GitHub
  rendering against the [file formats](spec/SCHEMA.md#storage-and-file-formats).
- **Skill boundaries.** Validate a minimal task-oriented set (`atlas`,
  `atlas-work`, `atlas-converge`, `atlas-adopt`) against a domain split before
  drafting skills.
- **Cross-repository tracking.** Prototype portable `export` / `import` between
  Synth and `faust-grip`. Decide authoritative ownership and the optional local
  `--target <alias>` convenience.
- **CLI language.** Default to Python stdlib for `v0.1`. Revisit a Rust binary
  once the schema stabilizes.
- **Installation.** Verify flat symlinks in Codex and Antigravity sandboxes
  against copying with `rsync` to `~/.agents/skills/`.

### Contract questions

- **Coverage.** When several checks disagree, how should a current failure,
  stale binding, missing receipt or pending manual review combine into a single
  requirement state? Preserve the [defined cases](spec/VERIFICATION.md#coverage).
- **Scale.** How much detail should bare `status`, broad `find` matches and
  `show` neighbors return? How should a large impact report stay readable while
  identifying every invalidated check? Can global duplicate detection avoid
  reading archived records during routine work?
- **Scope.** How should contract, area and requirement IDs expand for
  [scope reporting](spec/CLI.md#impact)? Only module expansion is fully specified.
- **Orientation.** How should “What's next?” locate and weigh blockers,
  failing checks, triaged issues and missing coverage from a compact index?
- **Issue closure.** When does a direct request to close an issue already
  satisfy the human checkpoint?
- **Check selection.** Should `run-checks --affected` include checks invalidated
  only by specification edits, contract pointers or `forbids` targets? How
  should selection account for a branch comparison?
- **Evidence storage.** How are [digest inputs](spec/VERIFICATION.md#digest-inputs)
  serialized, and where does the accepted prompt digest live independently
  of a manual sign-off?
- **Record changes.** Specify area status, module defaults beyond minimal
  records and how edits replace inherited references atomically. Decide whether
  duplicate IDs also block local receipt writes.
