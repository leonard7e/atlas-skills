"""Unit tests for filter-first token-spike protections, atlas log, and scale behavior."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ATLAS_BIN = REPO_ROOT / "cli" / "atlas"
SCENARIOS_DIR = REPO_ROOT / "tests" / "scenarios"


def run_atlas(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ATLAS_BIN), *args],
        cwd=cwd,
        text=True,
        capture_output=True,
    )


def copy_scenario(name: str, dest: Path) -> Path:
    src = SCENARIOS_DIR / name / "repo"
    target = dest / "repo"
    shutil.copytree(src, target)
    return target


def init_git(repo: Path) -> str:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    res = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True, capture_output=True, check=True
    )
    return res.stdout.strip()


def build_large_workspace(root: Path) -> None:
    """Create a synthetic large workspace (~100 reqs, ~60 checks, ~40 archive files)."""
    atlas = root / ".agents" / "atlas"
    for sub in ("compass", "architecture", "tracker", "archive", "knowledge"):
        (atlas / sub).mkdir(parents=True, exist_ok=True)
    (atlas / ".gitignore").write_text("/.cache/\n", encoding="utf-8")
    (root / "AGENTS.md").write_text(
        "# AGENTS.md\n\nRepository language: English\n\nAtlas state lives under `.agents/atlas/`.\n",
        encoding="utf-8",
    )

    # 3 modules + source files
    for idx, slug in ((1, "core"), (2, "dsp"), (3, "ui")):
        src_dir = root / "src" / slug
        src_dir.mkdir(parents=True, exist_ok=True)
        (src_dir / f"{slug}.py").write_text(f"VALUE = {idx}\n", encoding="utf-8")
        (atlas / "architecture" / f"M000{idx}-{slug}.md").write_text(
            f"---\nid: M000{idx}\ntitle: Module {slug.upper()}\npaths: [src/{slug}]\n---\n\nOwns {slug}.\n",
            encoding="utf-8",
        )

    # Shared test file outside module ownership
    tests_dir = root / "tests"
    tests_dir.mkdir(exist_ok=True)
    (tests_dir / "test_all.py").write_text("assert True\n", encoding="utf-8")

    # 4 areas x 25 reqs = 100 active reqs
    all_req_ids: list[str] = []
    for a_idx in range(1, 5):
        mod_id = f"M000{min(a_idx, 3)}"
        parts = [
            f"---\nid: A000{a_idx}\ntitle: Area {a_idx}\nstatus: active\narch: [{mod_id}]\n---\n"
        ]
        for r_idx in range(1, 26):
            rid = f"A000{a_idx}:R{r_idx}"
            all_req_ids.append(rid)
            keyword = "SPECIALTARGET" if (a_idx == 2 and r_idx == 17) else "commonterm"
            parts.append(
                f"\n## R{r_idx}: Requirement {a_idx}-{r_idx} ({keyword})\n"
                f"- status: active\n- trigger: user-direct\n\n"
                f"Detailed prose for {rid} mentioning {keyword}.\n"
                + ("Extra context line to bloat body size.\n" * 4)
            )
        (atlas / "compass" / f"A000{a_idx}-area-{a_idx}.md").write_text(
            "\n".join(parts), encoding="utf-8"
        )

    # 1 decision, 1 blocker issue, 29 normal issues
    (atlas / "architecture" / "D0001-design.md").write_text(
        "---\nid: D0001\ntitle: Core commonterm design\nstatus: accepted\ntrigger: user-direct\nrefs: [M0001]\n---\n\nReasoning.\n",
        encoding="utf-8",
    )
    (atlas / "tracker" / "I0001-blocker.md").write_text(
        "---\nid: I0001\ntitle: Critical M0002 failure\nstatus: open\npriority: blocker\naffects: [M0002]\n---\n\nBlocker details.\n",
        encoding="utf-8",
    )
    for i in range(2, 31):
        target_mod = "M0001" if i % 2 == 0 else "M0003"
        (atlas / "tracker" / f"I{i:04d}-item-{i}.md").write_text(
            f"---\nid: I{i:04d}\ntitle: Routine item {i} commonterm\nstatus: open\npriority: normal\naffects: [{target_mod}]\n---\n\nDetails.\n",
            encoding="utf-8",
        )

    # 40 large archived files (must be skipped by default status/find)
    big_body = "archivednoise " * 500
    for i in range(31, 71):
        (atlas / "archive" / f"I{i:04d}-old-{i}.md").write_text(
            f"---\nid: I{i:04d}\ntitle: Archived {i}\nstatus: resolved\nresolution: Done\n---\n\n{big_body}\n",
            encoding="utf-8",
        )

    # 60 checks across the 100 requirements
    checks = []
    for c_idx in range(1, 61):
        req_ref = all_req_ids[(c_idx - 1) % len(all_req_ids)]
        prefix = "chk-dsp" if req_ref.startswith("A0002:") else "chk-core"
        checks.append(
            {
                "id": f"{prefix}-{c_idx:02d}",
                "mode": "automated",
                "tier": "work",
                "argv": [sys.executable, "-c", "print('ok')"],
                "check_files": ["tests/test_all.py"],
                "reqs": [req_ref],
                "accepted": False,
                "spec_digests": {},
            }
        )
    (atlas / "checks.json").write_text(
        json.dumps({"schema_version": 1, "global_inputs": ["pyproject.toml"], "checks": checks}, indent=2) + "\n",
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text('[project]\nname = "large"\nversion = "0.1.0"\n', encoding="utf-8")


class TestFiltersAndScale(unittest.TestCase):
    def test_find_domain_regex_all_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "large"
            build_large_workspace(root)

            # Broad query > 50 triggers summary citing --domain, --regex, --all
            broad = run_atlas(root, "find", "commonterm")
            self.assertEqual(broad.returncode, 0, broad.stderr)
            self.assertIn("total", broad.stdout)
            self.assertIn("--domain", broad.stdout)
            self.assertIn("--regex", broad.stdout)
            self.assertIn("--all", broad.stdout)

            # --domain narrows to decisions only
            dom = run_atlas(root, "find", "commonterm", "--domain", "decisions")
            self.assertEqual(dom.returncode, 0, dom.stderr)
            self.assertIn("D0001", dom.stdout)
            self.assertNotIn("[compass]", dom.stdout)
            self.assertNotIn("[tracker]", dom.stdout)

            # arch alias works for architecture
            arch_alias = run_atlas(root, "find", "Module", "--domain", "arch")
            self.assertEqual(arch_alias.returncode, 0, arch_alias.stderr)
            self.assertIn("M0001", arch_alias.stdout)
            self.assertNotIn("[compass]", arch_alias.stdout)

            # --regex (-E) matches exact alternation
            rx = run_atlas(root, "find", "-E", "SPECIALTARGET|D0001")
            self.assertEqual(rx.returncode, 0, rx.stderr)
            self.assertIn("A0002:R17", rx.stdout)
            self.assertIn("D0001", rx.stdout)
            self.assertNotIn("A0001:R1 ", rx.stdout)

            # --all bypasses > 50 summary
            all_res = run_atlas(root, "find", "commonterm", "--all")
            self.assertEqual(all_res.returncode, 0, all_res.stderr)
            self.assertIn("A0001:R1", all_res.stdout)
            self.assertIn("I0030", all_res.stdout)
            # Archive must remain skipped
            self.assertNotIn("archivednoise", all_res.stdout)
            self.assertNotIn("I0031", all_res.stdout)

            # Invalid regex and unknown domain exit 1 cleanly
            bad_rx = run_atlas(root, "find", "--regex", "[unclosed")
            self.assertEqual(bad_rx.returncode, 1)
            self.assertIn("invalid --regex", bad_rx.stderr)
            self.assertNotIn("Traceback", bad_rx.stderr)

            bad_dom = run_atlas(root, "find", "foo", "--domain", "bogus")
            self.assertEqual(bad_dom.returncode, 1)
            self.assertIn("unknown domain", bad_dom.stderr)

    def test_status_scope_match_and_global_duplicate_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "large"
            build_large_workspace(root)

            # Accept checks so coverage is derived properly
            chk_data = json.loads((root / ".agents/atlas/checks.json").read_text())
            all_cids = [c["id"] for c in chk_data["checks"]]
            acc = run_atlas(root, "accept", *all_cids)
            self.assertEqual(acc.returncode, 0, acc.stderr)

            # Default scoped summary
            st = run_atlas(root, "status", "--scope", "M0002")
            self.assertEqual(st.returncode, 0, st.stderr)
            self.assertIn("Scope: M0002", st.stdout)
            self.assertIn("A0002 (Area 2)", st.stdout)
            self.assertNotIn("A0001 (Area 1)", st.stdout)
            self.assertIn("Requirements: 25 active", st.stdout)
            self.assertIn("I0001", st.stdout)

            # --match filters check lines without distorting requirement coverage
            # Run chk-dsp-26 (bound to A0002:R1) so A0002:R1 becomes verified
            chk_for_r1 = next(c["id"] for c in chk_data["checks"] if "A0002:R1" in c["reqs"])
            r_one = run_atlas(root, "run-checks", "--check", chk_for_r1)
            self.assertEqual(r_one.returncode, 0, r_one.stdout)
            st_match = run_atlas(root, "status", "--scope", "A0002:R1", "--match", "R1|nonexistent")
            self.assertEqual(st_match.returncode, 0, st_match.stderr)
            self.assertIn("verified=1", st_match.stdout)

            # Unfiltered --issues > 25 shows everything + hint; --scope narrows cleanly
            iss_all = run_atlas(root, "status", "--issues")
            self.assertEqual(iss_all.returncode, 0)
            self.assertIn("Issues (30 active; 1 blocker):", iss_all.stdout)
            self.assertIn("I0030", iss_all.stdout)
            self.assertIn("Hint: narrow results with --scope", iss_all.stdout)

            iss_scoped = run_atlas(root, "status", "--issues", "--scope", "M0002")
            self.assertEqual(iss_scoped.returncode, 0)
            self.assertIn("I0001", iss_scoped.stdout)
            self.assertNotIn("I0030", iss_scoped.stdout)

            # Unfiltered --unverified > 25 prints hint; --match narrows
            unv = run_atlas(root, "status", "--unverified")
            self.assertEqual(unv.returncode, 0)
            self.assertIn("Hint: narrow results with --scope", unv.stdout)

            unv_m = run_atlas(root, "status", "--unverified", "--match", "SPECIALTARGET")
            self.assertEqual(unv_m.returncode, 0)
            self.assertIn("A0002:R17", unv_m.stdout)
            self.assertNotIn("A0001:R1 ", unv_m.stdout)

            # Global duplicate banner remains visible even with narrow --scope
            dup = root / ".agents/atlas/tracker/I0031-dup.md"
            dup.write_text("---\nid: I0031\ntitle: Dup\nstatus: open\npriority: low\n---\n\nDup.\n")
            st_dup = run_atlas(root, "status", "--scope", "M0002")
            self.assertEqual(st_dup.returncode, 0)
            self.assertIn("⚠ duplicate IDs detected — run atlas lint", st_dup.stdout)

            # Unknown scope and invalid regex exit 1
            bad_scope = run_atlas(root, "status", "--scope", "M9999")
            self.assertEqual(bad_scope.returncode, 1)
            self.assertIn("unknown scope ID 'M9999'", bad_scope.stderr)

            bad_rx = run_atlas(root, "status", "--match", "(bad")
            self.assertEqual(bad_rx.returncode, 1)
            self.assertIn("invalid --match", bad_rx.stderr)

    def test_show_area_summary_and_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "large"
            build_large_workspace(root)

            full = run_atlas(root, "show", "A0002")
            summ = run_atlas(root, "show", "A0002", "--summary")
            matched = run_atlas(root, "show", "A0002", "--match", "SPECIALTARGET")

            self.assertEqual(full.returncode, 0)
            self.assertEqual(summ.returncode, 0)
            self.assertEqual(matched.returncode, 0)
            self.assertLess(len(summ.stdout), len(full.stdout))
            self.assertNotIn("Extra context line", summ.stdout)
            self.assertIn("Filter: --match SPECIALTARGET (1/25 requirement(s))", matched.stdout)
            self.assertIn("R17: Requirement 2-17", matched.stdout)
            self.assertIn("(L", matched.stdout)
            self.assertNotIn("R1: Requirement 2-1", matched.stdout)

            bad_rx = run_atlas(root, "show", "A0002", "--match", "[bad")
            self.assertEqual(bad_rx.returncode, 1)

    def test_affected_summary_and_scope_breach_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("07-worker-breach-and-log-flood", Path(tmp))
            # Add a second module check that is unaffected/code-stale
            (repo / "src/gui/other.py").write_text("x = 1\n")
            run_atlas(repo, "accept", "chk-dsp-osc")
            init_git(repo)

            # Edit in-scope + out-of-scope + spec
            (repo / "src/dsp/osc.py").write_text("# changed\n")
            (repo / "src/gui/panel.py").write_text("# breach\n")
            area = repo / ".agents/atlas/compass/A0001-synth-core.md"
            area.write_text(area.read_text() + "\n- Altered.\n")

            res = run_atlas(repo, "affected", "--paths", "changed", "--scope", "M0001", "--summary")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Touched modules: M0001 (DSP), M0002 (GUI)", res.stdout)
            self.assertIn("⚠ Tracked Atlas files changed:", res.stdout)
            self.assertIn("⚠ Edits outside --scope M0001:", res.stdout)
            self.assertIn("chk-dsp-osc: binding-stale", res.stdout)

    def test_affected_summary_collapses_routine_code_stale_and_bound(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "large"
            build_large_workspace(root)
            chk_data = json.loads((root / ".agents/atlas/checks.json").read_text())
            all_cids = [c["id"] for c in chk_data["checks"]]
            # Move 2 checks to release tier so summary verifies mixed tier breakdown
            run_atlas(root, "check", "set", all_cids[0], "--tier", "release")
            run_atlas(root, "check", "set", all_cids[1], "--tier", "release")
            run_atlas(root, "accept", *all_cids)
            init_git(root)

            # Touch global_inputs -> all 60 bound checks are affected
            (root / "pyproject.toml").write_text('[project]\nname = "large"\nversion = "0.2.0"\n')

            summ = run_atlas(root, "affected", "--paths", "changed", "--summary")
            det = run_atlas(root, "affected", "--paths", "changed", "--details")
            self.assertEqual(summ.returncode, 0, summ.stderr)
            self.assertEqual(det.returncode, 0, det.stderr)
            self.assertIn(
                "⚠ Affected unrun bound checks: 60 (work=58, release=2; omit --summary or use --details for IDs)",
                summ.stdout,
            )
            self.assertNotIn("chk-dsp-26", summ.stdout)
            self.assertIn("chk-dsp-26", det.stdout)

    def test_run_checks_scope_match_keeps_accepted_only_invariant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            # Accept existing check chk-gain-clamp (A0001:R2), add unaccepted candidate chk-gain-cand (A0001:R2)
            run_atlas(repo, "accept", "chk-gain-clamp")
            add = run_atlas(
                repo,
                "check",
                "add",
                "chk-gain-cand",
                "--mode",
                "automated",
                "--tier",
                "work",
                "--reqs",
                "A0001:R2",
                "--argv",
                sys.executable,
                "-c",
                "import sys; sys.exit(1)",
                "--check-files",
                "tests/test_gain.py",
            )
            self.assertEqual(add.returncode, 0, add.stderr)
            # Make chk-gain-clamp fast & passing
            run_atlas(
                repo,
                "check",
                "set",
                "chk-gain-clamp",
                "--argv",
                sys.executable,
                "-c",
                "print('clamp ok')",
            )
            run_atlas(repo, "accept", "chk-gain-clamp")

            # --scope A0001:R2 --match chk-gain must NOT run unaccepted chk-gain-cand (which exits 1)
            res = run_atlas(repo, "run-checks", "--scope", "A0001:R2", "--match", "^chk-gain")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("pass: 1", res.stdout)
            self.assertIn("fail: 0", res.stdout)

            # Invalid regex exits 1
            bad = run_atlas(repo, "run-checks", "--match", "[bad")
            self.assertEqual(bad.returncode, 1)

    def test_manual_fail_does_not_suppress_automated_tail_and_single_line_log_capped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("05-blocked-host-and-manual", Path(tmp))
            # Create a manual-fail that sorts BEFORE automated failure (chk-a-manual < chk-z-auto)
            run_atlas(
                repo,
                "check",
                "add",
                "chk-a-manual",
                "--mode",
                "manual",
                "--tier",
                "work",
                "--reqs",
                "A0001:R1",
                "--prompt",
                "Verify manually",
            )
            run_atlas(repo, "accept", "chk-a-manual", "--manual", "fail", "--note", "Clicked")

            # Automated failing check printing a single 100-KiB line without newlines
            run_atlas(
                repo,
                "check",
                "add",
                "chk-z-auto",
                "--mode",
                "automated",
                "--tier",
                "work",
                "--reqs",
                "A0001:R1",
                "--argv",
                sys.executable,
                "-c",
                "import sys; sys.stdout.write('X' * 100000 + 'ENDMARKER'); sys.exit(1)",
                "--check-files",
                "tests/test_filter.py",
            )
            run_atlas(repo, "accept", "chk-z-auto")

            res = run_atlas(repo, "run-checks", "--check", "chk-a-manual", "chk-z-auto")
            self.assertEqual(res.returncode, 1)
            self.assertIn("✗ chk-a-manual: manual-fail", res.stdout)
            self.assertIn("✗ chk-z-auto: fail (1 lines, log:", res.stdout)
            self.assertIn("ENDMARKER", res.stdout)
            self.assertIn("atlas log chk-z-auto --match <regex>", res.stdout)
            self.assertLess(len(res.stdout), 6000)

    def test_atlas_log_filters_and_stale_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("07-worker-breach-and-log-flood", Path(tmp))
            script = (
                "import sys\n"
                "for i in range(1, 201):\n"
                "    if i == 50:\n"
                "        print('ERROR: needle alpha at 50')\n"
                "    elif i == 120:\n"
                "        print('WARN: needle beta at 120')\n"
                "    else:\n"
                "        print(f'noise line {i}')\n"
                "sys.exit(1)\n"
            )
            run_atlas(repo, "check", "set", "chk-dsp-osc", "--argv", sys.executable, "-c", script)
            run_atlas(repo, "accept", "chk-dsp-osc")

            # No cached log yet -> exit 1
            missing = run_atlas(repo, "log", "chk-dsp-osc")
            self.assertEqual(missing.returncode, 1)
            self.assertIn("no cached log", missing.stderr)

            run_atlas(repo, "run-checks", "--check", "chk-dsp-osc")

            # Default bare `atlas log`: safe 40-line tail + hint
            bare = run_atlas(repo, "log", "chk-dsp-osc")
            self.assertEqual(bare.returncode, 0, bare.stderr)
            self.assertIn("200 lines", bare.stdout)
            self.assertIn("noise line 200", bare.stdout)
            self.assertNotIn("noise line 1\n", bare.stdout)
            self.assertIn("--match <regex>", bare.stdout)

            # --match with -C 1 shows line numbers and hunk separator
            m = run_atlas(repo, "log", "chk-dsp-osc", "--match", "needle", "-C", "1")
            self.assertEqual(m.returncode, 0, m.stderr)
            self.assertIn("49: noise line 49", m.stdout)
            self.assertIn("50: ERROR: needle alpha at 50", m.stdout)
            self.assertIn("51: noise line 51", m.stdout)
            self.assertIn("\n--\n", m.stdout)
            self.assertIn("120: WARN: needle beta at 120", m.stdout)

            # --count prints only matching line count without log lines
            cnt = run_atlas(repo, "log", "chk-dsp-osc", "--match", "needle", "--count")
            self.assertEqual(cnt.returncode, 0, cnt.stderr)
            self.assertIn("Matches for 'needle': 2 matching line(s)", cnt.stdout)
            self.assertNotIn("needle alpha", cnt.stdout)

            # --max-matches caps matching hits before -C context expansion
            mm = run_atlas(repo, "log", "chk-dsp-osc", "--match", "needle", "--max-matches", "1", "-C", "1")
            self.assertEqual(mm.returncode, 0, mm.stderr)
            self.assertIn("50: ERROR: needle alpha at 50", mm.stdout)
            self.assertIn("51: noise line 51", mm.stdout)
            self.assertNotIn("needle beta", mm.stdout)
            self.assertIn("showing first 1 of 2 matching line(s)", mm.stdout)

            # Invalid --max-matches exits 1
            self.assertEqual(run_atlas(repo, "log", "chk-dsp-osc", "--max-matches", "0").returncode, 1)

            # --head, --tail, --lines A:B
            h = run_atlas(repo, "log", "chk-dsp-osc", "--head", "3")
            self.assertEqual(h.returncode, 0)
            self.assertIn("noise line 1", h.stdout)
            self.assertNotIn("noise line 4", h.stdout)

            t = run_atlas(repo, "log", "chk-dsp-osc", "--tail", "2")
            self.assertEqual(t.returncode, 0)
            self.assertIn("noise line 199", t.stdout)
            self.assertIn("noise line 200", t.stdout)
            self.assertNotIn("noise line 198", t.stdout)

            rng = run_atlas(repo, "log", "chk-dsp-osc", "--lines", "49:51")
            self.assertEqual(rng.returncode, 0)
            self.assertIn("49: noise line 49", rng.stdout)
            self.assertIn("50: ERROR: needle alpha at 50", rng.stdout)
            self.assertIn("51: noise line 51", rng.stdout)
            self.assertNotIn("52: ", rng.stdout)

            # Mutate source -> code-stale -> fallback to latest cached log with warning banner
            (repo / "src/dsp/osc.py").write_text("# modified\n")
            stale_log = run_atlas(repo, "log", "chk-dsp-osc", "--tail", "1")
            self.assertEqual(stale_log.returncode, 0)
            self.assertIn("⚠ showing latest cached log (receipt is stale)", stale_log.stdout)
            self.assertIn("noise line 200", stale_log.stdout)

            # Error cases
            self.assertEqual(run_atlas(repo, "log", "chk-dsp-osc", "--match", "[bad").returncode, 1)
            self.assertEqual(run_atlas(repo, "log", "chk-dsp-osc", "--lines", "50:10").returncode, 1)
            self.assertEqual(run_atlas(repo, "log", "chk-unknown").returncode, 1)

            # Manual check rejected
            run_atlas(
                repo,
                "check",
                "add",
                "chk-man",
                "--mode",
                "manual",
                "--tier",
                "release",
                "--reqs",
                "A0001:R1",
                "--prompt",
                "Listen",
            )
            man_err = run_atlas(repo, "log", "chk-man")
            self.assertEqual(man_err.returncode, 1)
            self.assertIn("manual", man_err.stderr)

    def test_lint_groups_multiple_orphan_modules_losslessly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            for idx in range(3, 8):
                d = repo / "src" / f"extra{idx}"
                d.mkdir(parents=True, exist_ok=True)
                (repo / ".agents/atlas/architecture" / f"M000{idx}-extra-{idx}.md").write_text(
                    f"---\nid: M000{idx}\ntitle: Extra {idx}\npaths: [src/extra{idx}]\n---\n",
                    encoding="utf-8",
                )
            res = run_atlas(repo, "lint")
            self.assertEqual(res.returncode, 0, res.stdout)
            orphan_lines = [ln for ln in res.stdout.splitlines() if "orphan module" in ln]
            self.assertEqual(len(orphan_lines), 1, orphan_lines)
            for idx in range(3, 8):
                self.assertIn(f"M000{idx}", orphan_lines[0])

    def test_cache_prefix_collision_guard_in_log_and_has_older_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            # Create two checks where one ID is a prefix of the other: chk-dsp vs chk-dsp-sat
            for cid, msg in (("chk-dsp", "base dsp log"), ("chk-dsp-sat", "saturator log")):
                add = run_atlas(
                    repo,
                    "check",
                    "add",
                    cid,
                    "--mode",
                    "automated",
                    "--tier",
                    "work",
                    "--reqs",
                    "A0001:R2",
                    "--argv",
                    sys.executable,
                    "-c",
                    f"print('{msg}')",
                    "--check-files",
                    "tests/test_gain.py",
                )
                self.assertEqual(add.returncode, 0, add.stderr)
            self.assertEqual(run_atlas(repo, "accept", "chk-dsp", "chk-dsp-sat").returncode, 0)

            # Run ONLY chk-dsp-sat so chk-dsp has NO log or receipt of its own
            run_sat = run_atlas(repo, "run-checks", "--check", "chk-dsp-sat")
            self.assertEqual(run_sat.returncode, 0, run_sat.stdout + run_sat.stderr)

            # atlas log chk-dsp must NOT fall back to chk-dsp-sat's log
            log_base = run_atlas(repo, "log", "chk-dsp")
            self.assertEqual(log_base.returncode, 1)
            self.assertIn("no cached log", log_base.stderr)
            self.assertNotIn("saturator log", log_base.stdout)

            # has_older_receipt must NOT mistake chk-dsp-sat's receipt for an older chk-dsp receipt
            sys.path.insert(0, str(REPO_ROOT / "cli"))
            from atlas_cli.digests import DigestEngine, evaluate_check
            from atlas_cli.model import load_workspace

            ws = load_workspace(repo, load_archive_bodies=False)
            engine = DigestEngine(ws)
            ev = evaluate_check(engine, ws.checks["chk-dsp"])
            self.assertIsNotNone(ev.composite_digest)
            self.assertFalse(engine.has_older_receipt("chk-dsp", ev.composite_digest))
            self.assertEqual(ev.state, "bound")
            self.assertFalse(ev.code_stale)

            # Non-hex stale-looking file for chk-dsp must also be ignored
            fake_log = repo / ".agents/atlas/.cache/logs" / "chk-dsp-nothex.log"
            fake_log.write_text("wrong\n", encoding="utf-8")
            fake_rcpt = repo / ".agents/atlas/.cache/receipts" / "chk-dsp-nothex.json"
            fake_rcpt.write_text("{}\n", encoding="utf-8")
            self.assertEqual(run_atlas(repo, "log", "chk-dsp").returncode, 1)
            self.assertFalse(engine.has_older_receipt("chk-dsp", ev.composite_digest))

    def test_atlas_log_rejects_match_only_flags_and_bounds_huge_single_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("07-worker-breach-and-log-flood", Path(tmp))
            # Single 100-KiB line with ENDMARKER at the end
            script = "import sys; sys.stdout.write('X' * 100000 + 'ENDMARKER\\n'); sys.exit(1)"
            run_atlas(repo, "check", "set", "chk-dsp-osc", "--argv", sys.executable, "-c", script)
            run_atlas(repo, "accept", "chk-dsp-osc")
            run_atlas(repo, "run-checks", "--check", "chk-dsp-osc")

            # --max-matches and -C > 0 require --match
            mm_err = run_atlas(repo, "log", "chk-dsp-osc", "--max-matches", "5")
            self.assertEqual(mm_err.returncode, 1)
            self.assertIn("--max-matches requires --match", mm_err.stderr)

            ctx_err = run_atlas(repo, "log", "chk-dsp-osc", "-C", "2")
            self.assertEqual(ctx_err.returncode, 1)
            self.assertIn("-C/--context requires --match", ctx_err.stderr)

            # --count without --match continues to work
            cnt = run_atlas(repo, "log", "chk-dsp-osc", "--count")
            self.assertEqual(cnt.returncode, 0, cnt.stderr)
            self.assertIn("Selected lines: 1", cnt.stdout)

            # --tail 1 and --lines 1:1 cap the 100-KiB line
            t1 = run_atlas(repo, "log", "chk-dsp-osc", "--tail", "1")
            self.assertEqual(t1.returncode, 0, t1.stderr)
            self.assertIn("[line truncated:", t1.stdout)
            self.assertLessEqual(len(t1.stdout.encode("utf-8")), 5120)

            l1 = run_atlas(repo, "log", "chk-dsp-osc", "--lines", "1:1")
            self.assertEqual(l1.returncode, 0, l1.stderr)
            self.assertIn("1: ", l1.stdout)
            self.assertIn("[line truncated:", l1.stdout)
            self.assertLessEqual(len(l1.stdout.encode("utf-8")), 5120)

            # --match ENDMARKER centers window so ENDMARKER stays visible while still capped
            matched = run_atlas(repo, "log", "chk-dsp-osc", "--match", "ENDMARKER")
            self.assertEqual(matched.returncode, 0, matched.stderr)
            self.assertIn("ENDMARKER", matched.stdout)
            self.assertIn("... [truncated] ", matched.stdout)
            self.assertIn("[line truncated:", matched.stdout)
            self.assertLessEqual(len(matched.stdout.encode("utf-8")), 5120)

            # Also verify --match windowing with multibyte UTF-8 characters
            logs_dir = repo / ".agents/atlas/.cache/logs"
            log_file = next(logs_dir.glob("chk-dsp-osc-*.log"))
            log_file.write_text("é" * 5000 + "UTF8HIT" + "é" * 5000 + "\n", encoding="utf-8")
            mb = run_atlas(repo, "log", "chk-dsp-osc", "--match", "UTF8HIT")
            self.assertEqual(mb.returncode, 0, mb.stderr)
            self.assertIn("UTF8HIT", mb.stdout)
            self.assertLessEqual(len(mb.stdout.encode("utf-8")), 5120)

    def test_status_match_keeps_linked_checks_visible_via_reqs_and_enforces(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            # Add a failing check linked via reqs to A0001:R2 (whose title mentions 'clamp' / check ID does not)
            run_atlas(
                repo,
                "check",
                "add",
                "chk-xyz-alpha",
                "--mode",
                "automated",
                "--tier",
                "work",
                "--reqs",
                "A0001:R2",
                "--argv",
                sys.executable,
                "-c",
                "import sys; sys.exit(1)",
                "--check-files",
                "tests/test_gain.py",
            )
            # Add a failing architecture check enforcing M0001 (check ID does not mention module title)
            run_atlas(
                repo,
                "check",
                "add",
                "chk-arch-guard",
                "--mode",
                "automated",
                "--tier",
                "work",
                "--enforces",
                "M0001",
                "--argv",
                sys.executable,
                "-c",
                "import sys; sys.exit(1)",
                "--check-files",
                "tests/test_gain.py",
            )
            self.assertEqual(run_atlas(repo, "accept", "chk-xyz-alpha", "chk-arch-guard").returncode, 0)
            r_chk = run_atlas(repo, "run-checks", "--check", "chk-xyz-alpha", "chk-arch-guard")
            self.assertEqual(r_chk.returncode, 1)

            # Read actual R2 title keyword and M0001 title keyword from fixture
            area_text = next((repo / ".agents/atlas/compass").glob("A0001-*.md")).read_text(encoding="utf-8")
            r2_line = next(ln for ln in area_text.splitlines() if ln.startswith("## R2:"))
            req_keyword = r2_line.split(":", 1)[1].strip().split()[-1]

            mod_text = next((repo / ".agents/atlas/architecture").glob("M0001-*.md")).read_text(encoding="utf-8")
            mod_title = next(ln for ln in mod_text.splitlines() if ln.startswith("title:")).split(":", 1)[1].strip()
            mod_keyword = mod_title.split()[0]

            # Matching requirement title keeps chk-xyz-alpha visible in summary and --failing
            st_req = run_atlas(repo, "status", "--match", req_keyword)
            self.assertEqual(st_req.returncode, 0, st_req.stderr)
            self.assertIn("Checks (", st_req.stdout)
            self.assertIn("⚠ Risk checks:", st_req.stdout)
            self.assertIn("chk-xyz-alpha [fail]", st_req.stdout)

            st_req_fail = run_atlas(repo, "status", "--failing", "--match", req_keyword)
            self.assertEqual(st_req_fail.returncode, 0, st_req_fail.stderr)
            self.assertIn("chk-xyz-alpha [fail]", st_req_fail.stdout)

            # Matching module title keeps chk-arch-guard visible via enforces in summary and --failing
            st_mod = run_atlas(repo, "status", "--match", mod_keyword)
            self.assertEqual(st_mod.returncode, 0, st_mod.stderr)
            self.assertIn("Checks (", st_mod.stdout)
            self.assertIn("⚠ Risk checks:", st_mod.stdout)
            self.assertIn("chk-arch-guard [fail]", st_mod.stdout)

            st_mod_fail = run_atlas(repo, "status", "--failing", "--match", mod_keyword)
            self.assertEqual(st_mod_fail.returncode, 0, st_mod_fail.stderr)
            self.assertIn("chk-arch-guard [fail]", st_mod_fail.stdout)

    def test_guide_checks_and_affected_help_clarity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            g = run_atlas(cwd, "guide", "checks")
            self.assertEqual(g.returncode, 0, g.stderr)
            self.assertIn("atlas log", g.stdout)
            self.assertIn("--scope", g.stdout)
            self.assertIn("--match", g.stdout)

            h = run_atlas(cwd, "affected", "--help")
            self.assertEqual(h.returncode, 0, h.stderr)
            self.assertIn("Audit boundary", h.stdout)
            self.assertIn("without filtering", h.stdout)


if __name__ == "__main__":
    unittest.main()
