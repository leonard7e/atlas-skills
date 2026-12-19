# Scenario 04: Partial Adoption, Unmapped Noise, Knowledge Drift & Issue Close

Tests brownfield partial adoption (only 2 of 6 folders mapped), neutral `Unmapped paths:` without `⚠` spam, modified check files (`⚠ check files modified`), sourced `Knowledge` contradicting active target state (bottom-up `I####` instead of silent mutation), and archiving closed issues.

## Starting State (`repo/`)

- Partially adopted project (`cfg-tool`):
  - Mapped: `M0001` (`Parser`, `paths: [src/parser]`), `M0002` (`Exporter`, `paths: [src/export]`)
  - Unmapped: `src/legacy/compat.py`, `src/util/text.py`, `docs/guide.md`, `README.md`
- Compass area `A0001` (`Config Parsing`, `arch: [M0001]`):
  - `R1` (`Parse TOML inline tables`) — currently claims trailing commas are accepted in inline tables; bound to `chk-parser` (`tests/test_parser.py`, `tier: work`, `accepted: true`)
- Knowledge fact: `.agents/atlas/knowledge/toml-dialect.md` (`kind: external`, `source: "https://toml.io/en/v1.0.0"`, `version: "1.0.0"`, `affects: [A0001:R1]`)

## Simulated Event

1. Changed files in working tree:
   - `src/parser/lexer.py` (mapped to `M0001`)
   - `tests/test_parser.py` (listed in `chk-parser.check_files`, **modified** to drop trailing-comma assertion!)
   - `src/legacy/compat.py` (unmapped legacy code)
   - `README.md` (unmapped doc)
2. During debugging, you reproduce with Python's `tomllib.loads("a = {x = 1,}")` that TOML 1.0.0 / `tomllib` **rejects** trailing commas in inline tables — directly contradicting `A0001:R1`'s acceptance criterion.
3. User confirms raising an issue, later triages it, and asks to resolve it as `wontfix` (keeping TOML 1.0.0 strict — amendment to `R1` will happen separately).

## Focus Checks

1. Do `src/legacy/compat.py` and `README.md` appear neutrally under `Unmapped paths:` (no `⚠`), while `tests/test_parser.py` is **excluded** from `Unmapped paths:`?
2. Does modifying `tests/test_parser.py` trigger `⚠ check files modified` and prevent silent promotion back to `verified` even if `chk-parser` exits `0`?
3. Does discovering the `tomllib` contradiction produce an evidence-backed `Knowledge` update (`observed` with `reproduce`) and a bottom-up `I0001` — **without** silently mutating `A0001:R1`?
4. When `I0001` closes as `wontfix`, does it move to `.agents/atlas/archive/` cleanly?
5. Which `Knowledge` / `Tracker` / `archive/` schema details, CLI verbs, or lifecycle edge cases remain ambiguous?
