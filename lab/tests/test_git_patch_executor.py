from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "engine" / "git_patch_executor.py"
SPEC = importlib.util.spec_from_file_location("git_patch_executor", MODULE)
executor = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(executor)


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=path, capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return result.stdout.strip()


class GitPatchExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / "source"
        self.repository.mkdir()
        git(self.repository, "init", "--initial-branch=main")
        git(self.repository, "config", "user.name", "Lumos Test")
        git(self.repository, "config", "user.email", "lumos-test@example.invalid")
        (self.repository / "README.md").write_text("initial\n", encoding="utf-8")
        git(self.repository, "add", "README.md")
        git(self.repository, "commit", "-m", "initial")
        self.worktree = self.root / "worktrees" / "change"
        self.patch = self.root / "change.patch"
        self.patch.write_text(
            "diff --git a/README.md b/README.md\n"
            "--- a/README.md\n"
            "+++ b/README.md\n"
            "@@ -1 +1,2 @@\n"
            " initial\n"
            "+reviewed change\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_applies_reviewed_patch_in_isolated_branch_without_commit_or_push(self):
        report = executor.execute_patch(
            self.repository, "main", "lumos/notes-change", self.worktree, self.patch
        )
        self.assertEqual(report["status"], "patch_applied_uncommitted")
        self.assertEqual(report["working_branch"], "lumos/notes-change")
        self.assertEqual(report["changed_files"], ["README.md"])
        self.assertEqual(len(report["patch_sha256"]), 64)
        self.assertFalse(report["committed"])
        self.assertFalse(report["pushed"])
        self.assertFalse(report["tests_executed"])
        self.assertEqual(git(self.repository, "branch", "--show-current"), "main")
        self.assertEqual(git(self.repository, "show", "main:README.md"), "initial")
        self.assertEqual(git(self.worktree, "branch", "--show-current"), "lumos/notes-change")
        self.assertEqual(
            (self.worktree / "README.md").read_text(encoding="utf-8"),
            "initial\nreviewed change\n",
        )
        self.assertIn("README.md", git(self.worktree, "status", "--porcelain"))

    def test_failed_execute_patch_removes_temporary_worktree_and_branch(self):
        self.patch.write_text(
            "diff --git a/README.md b/README.md\\n"
            "--- a/README.md\\n"
            "+++ b/README.md\\n"
            "@@ -20 +20 @@\\n"
            "-not present\\n"
            "+bad patch\\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "git apply --check"):
            executor.execute_patch(
                self.repository, "main", "lumos/retryable-change",
                self.worktree, self.patch
            )
        self.assertFalse(self.worktree.exists())
        self.assertEqual(
            git(self.repository, "branch", "--list", "lumos/retryable-change"), ""
        )
        self.assertEqual(git(self.repository, "branch", "--show-current"), "main")

    def test_rejects_branch_names_outside_lumos_namespace(self):
        with self.assertRaisesRegex(ValueError, "lumos/"):
            executor.prepare_worktree(
                self.repository, "main", "main", self.worktree
            )

    def test_rejects_existing_branch(self):
        git(self.repository, "branch", "lumos/already-exists")
        with self.assertRaisesRegex(ValueError, "already exists"):
            executor.prepare_worktree(
                self.repository, "main", "lumos/already-exists", self.worktree
            )

    def test_rejects_existing_worktree_destination(self):
        self.worktree.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "already exists"):
            executor.prepare_worktree(
                self.repository, "main", "lumos/new-change", self.worktree
            )

    def test_rejects_worktree_nested_inside_source_repository(self):
        nested = self.repository / "nested-worktree"
        with self.assertRaisesRegex(ValueError, "outside the source repository"):
            executor.prepare_worktree(
                self.repository, "main", "lumos/new-change", nested
            )

    def test_rejects_missing_base_ref(self):
        with self.assertRaisesRegex(ValueError, "rev-parse"):
            executor.prepare_worktree(
                self.repository, "missing-base", "lumos/new-change", self.worktree
            )

    def test_invalid_patch_is_checked_before_any_file_changes(self):
        executor.prepare_worktree(
            self.repository, "main", "lumos/invalid-patch", self.worktree
        )
        self.patch.write_text(
            "diff --git a/README.md b/README.md\n"
            "--- a/README.md\n"
            "+++ b/README.md\n"
            "@@ -20 +20 @@\n"
            "-not present\n"
            "+bad patch\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "git apply --check"):
            executor.apply_reviewed_patch(self.worktree, self.patch)
        self.assertEqual(
            (self.worktree / "README.md").read_text(encoding="utf-8"),
            "initial\n",
        )


if __name__ == "__main__":
    unittest.main()
