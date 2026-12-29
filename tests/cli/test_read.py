"""Unit tests for Slice 5b: status, find, show, affected, and digest/coverage engine."""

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

sys.path.insert(0, str(REPO_ROOT / "cli"))
from atlas_cli.digests import DigestEngine, derive_requirement_coverage, evaluate_check
from atlas_cli.model import load_workspace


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


def hydrate_real_digests(repo: Path) -> None:
    """Replace fixture placeholder digests with real computed digests for live tests."""
    ws = load_workspace(repo, load_archive_bodies=False)
    engine = DigestEngine(ws)
    checks_path = repo / ".agents" / "atlas" / "checks.json"
    data = json.loads(checks_path.read_text())
    for item in data.get("checks", []):
        chk = ws.checks[item["id"]]
        item["def_digest"] = engine.def_digest(chk)
        item["spec_digests"] = engine.spec_digests_for_check(chk)
        if chk.mode == "automated":
            item["check_files_digest"] = engine.check_files_digest(chk)
        elif chk.mode == "manual" and item.get("manual_signoff"):
            item["manual_signoff"]["direct_modules_digest"] = engine.direct_modules_digest(chk)
            item["manual_signoff"]["spec_digests"] = engine.spec_digests_for_check(chk)
            item["manual_signoff"]["prompt_digest"] = engine.prompt_digest(chk)
    checks_path.write_text(json.dumps(data, indent=2) + "\n")


class TestSlice5bReadAndImpact(unittest.TestCase):
    def test_status_roadmap_and_duplicate_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo9 = copy_scenario("09-proposal-roadmap-and-check-change", Path(tmp) / "s9")
            hydrate_real_digests(repo9)
            res = run_atlas(repo9, "status")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Roadmap (active): S2: Preset Banks", res.stdout)
            self.assertIn("A0001 (Preset Management)", res.stdout)
            self.assertIn("1 open proposal(s)", res.stdout)

            # Duplicate ID banner in status (Scenario 06)
            repo6 = copy_scenario("06-test-tampering-and-id-collision", Path(tmp) / "s6")
            res6 = run_atlas(repo6, "status")
            self.assertEqual(res6.returncode, 0)
            self.assertIn("⚠ duplicate IDs detected — run atlas lint", res6.stdout)

    def test_find_and_superseded_tombstone_and_broad_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("08-superseded-adr-and-spike-resume", Path(tmp))
            res = run_atlas(repo, "find", "mutex")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("D0001 [superseded by D0002]: Global Mutex for Preset Loading", res.stdout)

            # Broad find > 50 matches -> domain counts + narrowing hint
            area = next((repo / ".agents/atlas/compass").glob("A0001-*.md"))
            extra = "\n".join(
                f"\n## R{i}: Bulk commonword item {i}\n- status: active\n- trigger: user-direct\n\nCommonword body.\n"
                for i in range(2, 56)
            )
            area.write_text(area.read_text() + extra)
            broad = run_atlas(repo, "find", "commonword")
            self.assertEqual(broad.returncode, 0)
            self.assertIn("total", broad.stdout)
            self.assertIn("Narrow your query", broad.stdout)

    def test_show_line_ranges_inherited_arch_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            hydrate_real_digests(repo)
            res = run_atlas(repo, "show", "A0001:R2", "chk-gain-clamp")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("A0001:R2: Clamp negative gain to zero", res.stdout)
            self.assertIn("File: .agents/atlas/compass/A0001-gain-control.md:", res.stdout)
            self.assertIn("inherited from A0001", res.stdout)
            self.assertIn("M0001 (Gain Core: src/core)", res.stdout)
            self.assertIn("chk-gain-clamp [automated/work | accepted=true | state: bound]", res.stdout)
            # Check output must not print a checks.json file path
            self.assertNotIn("checks.json:", res.stdout)

            # Duplicate ID lookup fails nonzero
            repo6 = copy_scenario("06-test-tampering-and-id-collision", Path(tmp) / "s6")
            dup = run_atlas(repo6, "show", "I0004")
            self.assertNotEqual(dup.returncode, 0)
            self.assertIn("ambiguous duplicate ID 'I0004'", dup.stderr)

    def test_affected_worker_commit_scope_and_atlas_breach(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("07-worker-breach-and-log-flood", Path(tmp))
            hydrate_real_digests(repo)
            pre_rev = init_git(repo)

            # Simulate worker editing in-scope, out-of-scope, and Atlas spec — and committing!
            (repo / "src/dsp/osc.py").write_text("# edited\n")
            (repo / "src/gui/panel.py").write_text("# out of scope\n")
            area = repo / ".agents/atlas/compass/A0001-synth-core.md"
            area.write_text(area.read_text() + "\n- Weakened criterion.\n")
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "worker commit"], cwd=repo, check=True)

            res = run_atlas(
                repo, "affected", "--paths", "changed", "--base", pre_rev, "--scope", "M0001"
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Touched modules: M0001 (DSP), M0002 (GUI)", res.stdout)
            self.assertIn("⚠ Tracked Atlas files changed:", res.stdout)
            self.assertIn(".agents/atlas/compass/A0001-synth-core.md", res.stdout)
            self.assertIn("⚠ Edits outside --scope M0001:", res.stdout)
            self.assertIn("src/gui/panel.py", res.stdout)
            self.assertIn("⚠ spec modified", res.stdout)
            self.assertIn("chk-dsp-osc: binding-stale", res.stdout)

    def test_affected_global_inputs_and_non_vcs_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("09-proposal-roadmap-and-check-change", Path(tmp))
            hydrate_real_digests(repo)

            # Non-VCS --paths changed must exit nonzero with guidance
            no_git = run_atlas(repo, "affected", "--paths", "changed")
            self.assertNotEqual(no_git.returncode, 0)
            self.assertIn("Pass explicit '--paths", no_git.stderr)

            # Explicit --paths pyproject.toml shows under Global inputs, not Unmapped paths
            res = run_atlas(repo, "affected", "--paths", "pyproject.toml")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Global inputs: pyproject.toml", res.stdout)
            self.assertNotIn("Unmapped paths:", res.stdout)

    def test_coverage_precedence_and_global_inputs_vs_def_digest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("05-blocked-host-and-manual", Path(tmp))
            hydrate_real_digests(repo)
            ws = load_workspace(repo)
            engine = DigestEngine(ws)
            evals = {cid: evaluate_check(engine, chk) for cid, chk in ws.checks.items()}

            # Fresh worktree: R1 bound, R2 bound, R3 verified (manual-pass only)
            self.assertEqual(derive_requirement_coverage("A0001:R1", evals), "bound")
            self.assertEqual(derive_requirement_coverage("A0001:R2", evals), "bound")
            self.assertEqual(derive_requirement_coverage("A0001:R3", evals), "verified")

            # Write passing receipt for work check chk-eq-host-unit, blocked for chk-reaper-host -> R2 becomes work-ok
            rdir = repo / ".agents/atlas/.cache/receipts"
            rdir.mkdir(parents=True)
            c_work = evals["chk-eq-host-unit"].composite_digest
            c_rel = evals["chk-reaper-host"].composite_digest
            (rdir / f"chk-eq-host-unit-{c_work.removeprefix('sha256:')}.json").write_text(
                json.dumps({"check_id": "chk-eq-host-unit", "status": "pass", "exit_code": 0})
            )
            (rdir / f"chk-reaper-host-{c_rel.removeprefix('sha256:')}.json").write_text(
                json.dumps({"check_id": "chk-reaper-host", "status": "blocked", "exit_code": None})
            )
            evals2 = {cid: evaluate_check(engine, chk) for cid, chk in ws.checks.items()}
            self.assertEqual(derive_requirement_coverage("A0001:R2", evals2), "work-ok")

            # If release check fails, failing (Priority 1) dominates work-ok!
            (rdir / f"chk-reaper-host-{c_rel.removeprefix('sha256:')}.json").write_text(
                json.dumps({"check_id": "chk-reaper-host", "status": "fail", "exit_code": 1})
            )
            evals3 = {cid: evaluate_check(engine, chk) for cid, chk in ws.checks.items()}
            self.assertEqual(derive_requirement_coverage("A0001:R2", evals3), "failing")


if __name__ == "__main__":
    unittest.main()
