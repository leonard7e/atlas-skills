# atlas-skills

`atlas` is a lean hub-and-spoke skill family and unified Python 3.12 stdlib CLI for managing durable, ID-addressed project state under `.agents/atlas/` as human-readable plain text — VCS-agnostic, with a path-free Compass, local content-addressed receipt cache, risk-tiered human gates, and mechanical drift visibility.

## Installation

Requires Python 3.12+ (stdlib only, no third-party packages).

```bash
# Default (sandbox-safe copy mode): installs 6 flat skills to ~/.agents/skills/
# and the `atlas` CLI to ~/.local/bin/atlas
./install.sh

# Local development (symlinks into this repository)
./install.sh --symlink

# Uninstall
./install.sh --uninstall
```

Ensure `~/.local/bin` is on your `PATH`, then verify:

```bash
atlas --version
atlas guide
```

## Skill Family (Flat-Installed)

| Skill | Role |
| --- | --- |
| `atlas` | Ultrashort hub: universal work loop (Orient → Build & Verify → Close-Out), core safeguards, and routing |
| `atlas-compass` | Areas (`A####`), requirements (`A####:R#`), and optional `roadmap.md` (`S#`) |
| `atlas-arch` | Modules (`M####`), boundary contracts (`K####`), and decision records (`D####`) |
| `atlas-knowledge` | External sources, reproducible observations, and runbooks (`knowledge/<topic>.md`) |
| `atlas-tracker` | Issues (`I####`), human-initiated proposals (`P####`), and atomic archival closure |
| `atlas-audit` | Incremental adoption (`adopt`) and scoped drift audits (`converge`) |

Skills stay terse without `ref/` chains. Detailed step-by-step recipes and minimal copy-paste examples are available on demand via `atlas guide <compass|arch|knowledge|tracker|audit|checks>`, while schema fields and validation rules live in `atlas --help` and `atlas lint`.

## Quick Start in a Target Repository

Run directly inside any target repository (no path to `atlas-skills` needed):

```bash
atlas init --with-skills     # initialize .agents/atlas/ AND install 6 flat skills into .agents/skills/
atlas install-skills         # install or refresh .agents/skills/ in an existing repo
atlas install-skills --vendor-cli   # also vendor stdlib CLI into .agents/bin/atlas (for remote VMs)
atlas install-skills --uninstall    # remove only Atlas skills (keeps .agents/atlas/ and other skills)

atlas status                 # compact orientation: roadmap stage, counts, lossless risk IDs
atlas lint                   # validate schema, triggers, links, pointers, and checks
atlas affected --paths changed
atlas run-checks --affected
```

## Specification & Contributing

- Start with the [core principles and specification index](CONVENTIONS.md) (`0.13-draft`), then follow the contracts for [schema](spec/SCHEMA.md), [CLI](spec/CLI.md), [verification](spec/VERIFICATION.md), and [workflows](spec/WORKFLOWS.md).
- Contributors can find the [repository guidelines](AGENTS.md) and [design dry-run protocol](tests/scenarios/README.md) here.
- Run the CLI unit test suite: `python3 -m unittest discover -s tests/cli -v`
