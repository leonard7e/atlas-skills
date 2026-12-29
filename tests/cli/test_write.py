"""Unit tests for Slice 5c: check add/set/remove/global-inputs, run-checks, accept, issue/proposal close."""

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


class TestSlice5cWriteAndVerify(unittest.TestCase):
    def test_check_lifecycle_candidate_run_accept_set_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            # Add a candidate check
            add = run_atlas(
                repo,
                "check",
                "add",
                "chk-smoke",
                "--mode",
                "automated",
                "--tier",
                "work",
                "--reqs",
                "A0001:R1",
                "--argv",
                sys.executable,
                "-c",
                "print('ok')",
                "--check-files",
                "tests/test_gain.py",
                "--requires",
                "python3",
            )
            self.assertEqual(add.returncode, 0, add.stderr)

            # Candidate check (accepted: false) must NOT run in default run-checks, only via --check
            r_cand = run_atlas(repo, "run-checks", "--check", "chk-smoke")
            self.assertEqual(r_cand.returncode, 0, r_cand.stdout + r_cand.stderr)
            self.assertIn("pass: 1", r_cand.stdout)

            # Accept binding
            acc = run_atlas(repo, "accept", "chk-smoke")
            self.assertEqual(acc.returncode, 0, acc.stderr)
            sh = run_atlas(repo, "show", "chk-smoke")
            self.assertIn("accepted=true | state: pass", sh.stdout)

            # Modify tier via check set -> becomes binding-stale (def_digest drift)
            mod = run_atlas(repo, "check", "set", "chk-smoke", "--tier", "release")
            self.assertEqual(mod.returncode, 0, mod.stderr)
            self.assertIn("binding-stale", mod.stdout)
            sh2 = run_atlas(repo, "show", "chk-smoke")
            self.assertIn("Binding drift: def", sh2.stdout)

            # Running binding-stale passing check exits 0 and flags binding-stale (pass)
            r_stale = run_atlas(repo, "run-checks", "--check", "chk-smoke")
            self.assertEqual(r_stale.returncode, 0)
            self.assertIn("⚠ binding-stale (pass)", r_stale.stdout)

            # Remove check
            rm = run_atlas(repo, "check", "remove", "chk-smoke")
            self.assertEqual(rm.returncode, 0, rm.stderr)
            self.assertNotEqual(run_atlas(repo, "show", "chk-smoke").returncode, 0)

    def test_global_inputs_code_stale_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("09-proposal-roadmap-and-check-change", Path(tmp))
            # Switch chk-preset-unit to a fast python command and accept
            run_atlas(
                repo,
                "check",
                "set",
                "chk-preset-unit",
                "--argv",
                sys.executable,
                "-c",
                "print('unit ok')",
            )
            run_atlas(repo, "accept", "chk-preset-unit", "chk-preset-load")
            init_git(repo)

            # First run passes
            r1 = run_atlas(repo, "run-checks", "--check", "chk-preset-unit")
            self.assertEqual(r1.returncode, 0, r1.stdout)
            self.assertIn("A0001:R1=work-ok", r1.stdout)

            # Edit pyproject.toml (global_inputs) -> code-stale ONLY, NOT binding-stale
            (repo / "pyproject.toml").write_text('[project]\nname = "preset-box"\nversion = "0.3.0"\n')
            sh = run_atlas(repo, "show", "chk-preset-unit")
            self.assertIn("state: code-stale", sh.stdout)
            self.assertNotIn("Binding drift", sh.stdout)

            # global-inputs CLI inspection & clear
            gi = run_atlas(repo, "check", "global-inputs")
            self.assertIn("pyproject.toml", gi.stdout)
            run_atlas(repo, "check", "global-inputs", "--clear")
            self.assertIn("none", run_atlas(repo, "check", "global-inputs").stdout)

    def test_blocked_check_exit_2_and_manual_signoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("05-blocked-host-and-manual", Path(tmp))
            # Accept all bindings with real digests
            run_atlas(repo, "accept", "chk-eq-unit", "chk-eq-host-unit", "chk-reaper-host")
            run_atlas(repo, "accept", "chk-ui-listen", "--manual", "pass", "--note", "Clean sweep")
            run_atlas(repo, "accept", "chk-bypass-manual", "--manual", "pass")

            # Missing reaper-cli -> exit 2 (blocked), receipt has null exit_code/log_path
            r_blk = run_atlas(repo, "run-checks", "--check", "chk-reaper-host")
            self.assertEqual(r_blk.returncode, 2, r_blk.stdout)
            self.assertIn("blocked", r_blk.stdout)
            self.assertIn("reaper-cli", r_blk.stdout)

            # Manual skipped without --note fails nonzero
            bad_skip = run_atlas(repo, "accept", "chk-ui-listen", "--manual", "skipped")
            self.assertNotEqual(bad_skip.returncode, 0)
            ok_skip = run_atlas(
                repo, "accept", "chk-ui-listen", "--manual", "skipped", "--note", "No DAW host"
            )
            self.assertEqual(ok_skip.returncode, 0, ok_skip.stderr)

            # Manual fail causes run-checks --check to exit 1
            run_atlas(repo, "accept", "chk-bypass-manual", "--manual", "fail", "--note", "Audible click")
            r_mfail = run_atlas(repo, "run-checks", "--check", "chk-bypass-manual")
            self.assertEqual(r_mfail.returncode, 1)
            self.assertIn("A0001:R3=failing", r_mfail.stdout)

    def test_log_flood_capped_and_full_log_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("07-worker-breach-and-log-flood", Path(tmp))
            run_atlas(
                repo,
                "check",
                "set",
                "chk-dsp-osc",
                "--argv",
                sys.executable,
                "-c",
                "import sys; [print(f'noise line {i}') for i in range(5000)]; sys.exit(1)",
            )
            run_atlas(repo, "accept", "chk-dsp-osc")
            res = run_atlas(repo, "run-checks", "--check", "chk-dsp-osc")
            self.assertEqual(res.returncode, 1)
            self.assertIn("5000 lines", res.stdout)
            self.assertIn("noise line 4999", res.stdout)
            self.assertNotIn("noise line 0\n", res.stdout)
            self.assertLess(len(res.stdout), 6000)
            # Full log preserved on disk
            logs = list((repo / ".agents/atlas/.cache/logs").glob("chk-dsp-osc-*.log"))
            self.assertEqual(len(logs), 1)
            self.assertEqual(len(logs[0].read_text().splitlines()), 5000)

    def test_issue_and_proposal_close_atomic_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("09-proposal-roadmap-and-check-change", Path(tmp))
            # Close proposal P0001 -> creates archive/ and moves file
            res = run_atlas(
                repo,
                "proposal",
                "close",
                "P0001",
                "--status",
                "accepted",
                "--resolution",
                "Approved by user",
                "--spawned",
                "A0001:R1",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse((repo / ".agents/atlas/tracker/P0001-preset-bank.md").exists())
            archived = repo / ".agents/atlas/archive/P0001-preset-bank.md"
            self.assertTrue(archived.is_file())
            txt = archived.read_text()
            self.assertIn("status: accepted", txt)
            self.assertIn("resolution: Approved by user", txt)
            self.assertIn("spawned: [A0001:R1]", txt)

            # Lint still passes (S2 refs archived P0001)
            lint = run_atlas(repo, "lint")
            self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)

            # Create and close an issue
            iss_path = repo / ".agents/atlas/tracker/I0001-demo.md"
            iss_path.write_text(
                "---\nid: I0001\ntitle: Demo issue\nstatus: open\npriority: normal\n---\n\nDetails.\n"
            )
            res_i = run_atlas(
                repo,
                "issue",
                "close",
                "I0001",
                "--status",
                "wontfix",
                "--resolution",
                "Out of scope",
            )
            self.assertEqual(res_i.returncode, 0, res_i.stderr)
            self.assertFalse(iss_path.exists())
            self.assertTrue((repo / ".agents/atlas/archive/I0001-demo.md").is_file())


if __name__ == "__main__":
    unittest.main()
