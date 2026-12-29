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

    def test_repo_init_with_skills_vendor_cli_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            skills_dir = base / "global_skills"
            bin_dir = base / "global_bin"
            lib_dir = base / "global_lib"
            target_repo = base / "my-project"
            target_repo.mkdir()

            # 1. Install global atlas CLI (copy mode with bundled skills)
            inst = subprocess.run(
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
            self.assertEqual(inst.returncode, 0, inst.stderr)
            installed_atlas = str(bin_dir / "atlas")

            # Add an unrelated custom skill in the target repo to verify uninstall preserves it
            custom_skill = target_repo / ".agents" / "skills" / "custom-local" / "SKILL.md"
            custom_skill.parent.mkdir(parents=True)
            custom_skill.write_text("# custom\n")

            # 2. From inside target_repo, run `atlas init --with-skills --vendor-cli`
            res = subprocess.run(
                [installed_atlas, "init", "--with-skills", "--vendor-cli"],
                cwd=target_repo,
                text=True,
                capture_output=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue((target_repo / ".agents" / "atlas" / "checks.json").is_file())
            for skill in EXPECTED_SKILLS:
                sfile = target_repo / ".agents" / "skills" / skill / "SKILL.md"
                self.assertTrue(sfile.is_file(), f"missing {sfile}")
                self.assertFalse(sfile.parent.is_symlink())

            # 3. Vendored CLI executes standalone and passes lint on the target repo
            vendored_atlas = target_repo / ".agents" / "bin" / "atlas"
            self.assertTrue(vendored_atlas.is_file())
            v_lint = subprocess.run(
                [str(vendored_atlas), "lint"],
                cwd=target_repo,
                text=True,
                capture_output=True,
            )
            self.assertEqual(v_lint.returncode, 0, v_lint.stdout + v_lint.stderr)

            # 4. Uninstall removes only the 6 Atlas skills + vendored CLI, keeping custom skill & .agents/atlas/
            un = subprocess.run(
                [installed_atlas, "install-skills", "--uninstall"],
                cwd=target_repo,
                text=True,
                capture_output=True,
            )
            self.assertEqual(un.returncode, 0, un.stdout + un.stderr)
            self.assertTrue(custom_skill.is_file())
            self.assertTrue((target_repo / ".agents" / "atlas" / "checks.json").is_file())
            for skill in EXPECTED_SKILLS:
                self.assertFalse((target_repo / ".agents" / "skills" / skill).exists())
            self.assertFalse(vendored_atlas.exists())
            self.assertFalse((target_repo / ".agents" / "atlas-cli").exists())


if __name__ == "__main__":
    unittest.main()
