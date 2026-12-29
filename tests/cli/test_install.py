"""Unit tests for install.sh (copy mode, symlink mode, uninstall, and meta-boundary)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALL_SH = REPO_ROOT / "install.sh"
EXPECTED_SKILLS = [
    "atlas",
    "atlas-compass",
    "atlas-arch",
    "atlas-knowledge",
    "atlas-tracker",
    "atlas-audit",
]


class TestInstallScript(unittest.TestCase):
    def test_copy_install_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            skills_dir = base / "skills"
            bin_dir = base / "bin"
            lib_dir = base / "lib"

            res = subprocess.run(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--copy",
                    "--skills-dir",
                    str(skills_dir),
                    "--bin-dir",
                    str(bin_dir),
                    "--lib-dir",
                    str(lib_dir),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # Verify flat installation of all 6 skills and zero tests/ installed
            installed_dirs = sorted(p.name for p in skills_dir.iterdir())
            self.assertEqual(installed_dirs, sorted(EXPECTED_SKILLS))
            for skill in EXPECTED_SKILLS:
                self.assertTrue((skills_dir / skill / "SKILL.md").is_file())
                self.assertFalse((skills_dir / skill).is_symlink())
            self.assertFalse((lib_dir / "tests").exists())

            # Verify installed CLI executes cleanly
            ver = subprocess.run(
                [str(bin_dir / "atlas"), "--version"], text=True, capture_output=True
            )
            self.assertEqual(ver.returncode, 0, ver.stderr)
            self.assertIn("atlas ", ver.stdout)

            guide = subprocess.run(
                [str(bin_dir / "atlas"), "guide", "compass"], text=True, capture_output=True
            )
            self.assertEqual(guide.returncode, 0, guide.stderr)
            self.assertIn("# Atlas Guide: Compass", guide.stdout)

            # Uninstall cleans up everything
            un = subprocess.run(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--uninstall",
                    "--skills-dir",
                    str(skills_dir),
                    "--bin-dir",
                    str(bin_dir),
                    "--lib-dir",
                    str(lib_dir),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(un.returncode, 0, un.stderr)
            self.assertEqual(list(skills_dir.iterdir()), [])
            self.assertFalse((bin_dir / "atlas").exists())
            self.assertFalse(lib_dir.exists())

    def test_symlink_install(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            skills_dir = base / "skills"
            bin_dir = base / "bin"

            res = subprocess.run(
                [
                    "bash",
                    str(INSTALL_SH),
                    "--symlink",
                    "--skills-dir",
                    str(skills_dir),
                    "--bin-dir",
                    str(bin_dir),
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            for skill in EXPECTED_SKILLS:
                self.assertTrue((skills_dir / skill).is_symlink())
                self.assertTrue((skills_dir / skill / "SKILL.md").is_file())
            self.assertTrue((bin_dir / "atlas").is_symlink())

            ver = subprocess.run(
                [str(bin_dir / "atlas"), "--version"], text=True, capture_output=True
            )
            self.assertEqual(ver.returncode, 0, ver.stderr)


if __name__ == "__main__":
    unittest.main()
