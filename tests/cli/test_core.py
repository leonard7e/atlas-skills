"""Unit tests for Slice 5a CLI core: parser, init, lint, next-id, repair-id, guide."""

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


class TestSlice5aCore(unittest.TestCase):
    def test_init_fresh_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            res = run_atlas(root, "init", "--language", "English")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue((root / ".agents" / "atlas" / ".gitignore").is_file())
            self.assertEqual(
                (root / ".agents" / "atlas" / ".gitignore").read_text(),
                "/.cache/\n",
            )
            checks = json.loads((root / ".agents" / "atlas" / "checks.json").read_text())
            self.assertEqual(checks, {"schema_version": 1, "checks": []})
            agents_text = (root / "AGENTS.md").read_text()
            self.assertIn("Repository language: English", agents_text)
            self.assertIn(".agents/atlas/", agents_text)

            # Second init must not duplicate pointer lines
            res2 = run_atlas(root, "init")
            self.assertEqual(res2.returncode, 0)
            self.assertEqual((root / "AGENTS.md").read_text(), agents_text)

            # Lint passes on fresh workspace
            lint = run_atlas(root, "lint")
            self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)

    def test_lint_passes_on_all_clean_scenarios(self) -> None:
        clean_scenarios = [
            "01-daily-work-loop",
            "02-crosscutting-amend",
            "03-monolith-module-split",
            "04-partial-adopt-and-drift",
            "05-blocked-host-and-manual",
            "07-worker-breach-and-log-flood",
            "08-superseded-adr-and-spike-resume",
            "09-proposal-roadmap-and-check-change",
            "10-scale-and-blast-radius",
        ]
        for scen in clean_scenarios:
            with self.subTest(scenario=scen), tempfile.TemporaryDirectory() as tmp:
                repo = copy_scenario(scen, Path(tmp))
                res = run_atlas(repo, "lint")
                self.assertEqual(
                    res.returncode,
                    0,
                    f"{scen} lint failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
                )

    def test_duplicate_id_detection_next_id_and_repair_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("06-test-tampering-and-id-collision", Path(tmp))
            # Lint must fail on duplicate I0004 across tracker/ and archive/
            lint1 = run_atlas(repo, "lint")
            self.assertEqual(lint1.returncode, 1)
            self.assertIn("Duplicate ID I0004", lint1.stdout)

            # next-id still works during collision
            nid = run_atlas(repo, "next-id", "I")
            self.assertEqual(nid.returncode, 0, nid.stderr)
            self.assertEqual(nid.stdout.strip(), "I0005")

            # repair-id renames incoming tracker file and preserves archive
            rep = run_atlas(
                repo,
                "repair-id",
                ".agents/atlas/tracker/I0004-timeout-bug.md",
                "I0005",
            )
            self.assertEqual(rep.returncode, 0, rep.stderr)
            self.assertFalse((repo / ".agents/atlas/tracker/I0004-timeout-bug.md").exists())
            repaired = repo / ".agents/atlas/tracker/I0005-timeout-bug.md"
            self.assertTrue(repaired.is_file())
            self.assertIn("id: I0005", repaired.read_text())
            self.assertTrue((repo / ".agents/atlas/archive/I0004-old-typo.md").is_file())

            # Lint passes after repair
            lint2 = run_atlas(repo, "lint")
            self.assertEqual(lint2.returncode, 0, lint2.stdout + lint2.stderr)

    def test_next_id_for_proposal_and_roadmap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("09-proposal-roadmap-and-check-change", Path(tmp))
            self.assertEqual(run_atlas(repo, "next-id", "P").stdout.strip(), "P0002")
            self.assertEqual(run_atlas(repo, "next-id", "S").stdout.strip(), "S3")
            self.assertEqual(run_atlas(repo, "next-id", "A").stdout.strip(), "A0002")

    def test_lint_inline_test_and_carve_out_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            # Point chk-gain-scale check_file inside M0001 paths (src/core)
            checks_path = repo / ".agents/atlas/checks.json"
            data = json.loads(checks_path.read_text())
            data["checks"][0]["check_files"] = ["src/core/gain.py"]
            checks_path.write_text(json.dumps(data, indent=2) + "\n")

            # Add nested module M0003 carving out src/core/sub from M0001 (src/core)
            (repo / "src/core/sub").mkdir(parents=True)
            (repo / ".agents/atlas/architecture/M0003-sub.md").write_text(
                "---\nid: M0003\ntitle: Core Sub\npaths: [src/core/sub]\n---\n"
            )

            res = run_atlas(repo, "lint")
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("inline tests trigger binding-stale", res.stdout)
            self.assertIn("M0003 carves out paths from M0001", res.stdout)

    def test_lint_errors_emit_guide_hints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            area = repo / ".agents/atlas/compass/A0001-gain-control.md"
            area.write_text(area.read_text().replace("trigger: user-direct", "trigger: bad-trigger"))
            res = run_atlas(repo, "lint")
            self.assertEqual(res.returncode, 1)
            self.assertIn("invalid trigger 'bad-trigger'", res.stdout)
            self.assertIn("atlas guide compass", res.stdout)

    def test_lint_retired_area_requires_all_reqs_retired(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_scenario("01-daily-work-loop", Path(tmp))
            area = repo / ".agents/atlas/compass/A0001-gain-control.md"
            area.write_text(area.read_text().replace("status: active\narch:", "status: retired\narch:"))
            res = run_atlas(repo, "lint")
            self.assertEqual(res.returncode, 1)
            self.assertIn("retired area still has non-retired requirements", res.stdout)

    def test_guide_topics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # List all topics
            res_list = run_atlas(root, "guide")
            self.assertEqual(res_list.returncode, 0)
            for topic in ("compass", "arch", "knowledge", "tracker", "audit", "checks"):
                self.assertIn(topic, res_list.stdout)
                res_t = run_atlas(root, "guide", topic)
                self.assertEqual(res_t.returncode, 0, res_t.stderr)
                lines = res_t.stdout.strip().splitlines()
                self.assertGreaterEqual(len(lines), 15)
                self.assertLessEqual(len(lines), 70)


if __name__ == "__main__":
    unittest.main()
