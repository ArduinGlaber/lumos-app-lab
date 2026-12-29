from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


mod = _load("modification_orchestrator")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


class ModificationOrchestratorTests(unittest.TestCase):
    def _client_repo(self, temp: str) -> tuple[Path, Path]:
        repo = Path(temp) / "client"
        repo.mkdir()
        _git(repo, "init", "-b", "main")
        (repo / "app.py").write_text("VALUE = 1\n")
        (repo / "test_app.py").write_text(
            "import unittest\nfrom app import VALUE\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_value(self):\n        self.assertEqual(VALUE, 2)\n"
        )
        _git(repo, "add", "--all")
        _git(repo, "-c", "user.name=T", "-c", "user.email=t@local.invalid",
             "commit", "-m", "init")
        patch = Path(temp) / "change.patch"
        patch.write_text(
            "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n"
            "@@ -1 +1 @@\n-VALUE = 1\n+VALUE = 2\n"
        )
        return repo, patch

    def _run(self, temp, repo, patch, **kwargs):
        return mod.run_modification(
            repo,
            base_ref="main",
            working_branch="lumos/bump-value",
            worktree=Path(temp) / "worktree",
            patch=patch,
            purpose="Bump VALUE to 2",
            repository_locator="owner/client",
            **kwargs,
        )

    def test_approved_change_runs_client_tests_and_prepares_pr(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, patch = self._client_repo(temp)
            manifest = self._run(temp, repo, patch, approved=True,
                                 test_command=[sys.executable, "-m", "unittest", "-v"])
            self.assertEqual(manifest["status"], "ready_for_publication", manifest["blockers"])
            self.assertFalse(manifest["committed"])
            self.assertFalse(manifest["pushed"])
            self.assertIn("Bump VALUE to 2", manifest["pull_request_body"])
            # Default branch of the client is untouched.
            self.assertEqual((repo / "app.py").read_text(), "VALUE = 1\n")
            self.assertEqual((Path(temp) / "worktree" / "app.py").read_text(), "VALUE = 2\n")

    def test_without_approval_nothing_is_patched(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, patch = self._client_repo(temp)
            manifest = self._run(temp, repo, patch, approved=False)
            self.assertEqual(manifest["status"], "awaiting_approval")
            self.assertFalse((Path(temp) / "worktree").exists())

    def test_dirty_client_repo_is_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, patch = self._client_repo(temp)
            (repo / "app.py").write_text("VALUE = 99\n")
            manifest = self._run(temp, repo, patch, approved=True)
            self.assertEqual(manifest["status"], "blocked")
            self.assertFalse((Path(temp) / "worktree").exists())

    def test_failing_client_tests_fail_the_run(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, patch = self._client_repo(temp)
            manifest = self._run(temp, repo, patch, approved=True,
                                 test_command=[sys.executable, "-c", "raise SystemExit(3)"])
            self.assertEqual(manifest["status"], "failed")
            self.assertTrue((Path(temp) / "worktree").exists())


if __name__ == "__main__":
    unittest.main()
