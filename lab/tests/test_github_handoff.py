from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

ENGINE = Path(__file__).resolve().parents[1] / "engine"
sys.path.insert(0, str(ENGINE))

from github_handoff import (
    GitHubHandoffError,
    build_publication_manifest,
    normalize_repository_locator,
    pull_request_body,
    validate_base_commit,
    verify_repository_metadata,
    working_branch_name,
)


class RepositoryLocatorTests(unittest.TestCase):
    def test_normalizes_https_and_git_urls(self):
        self.assertEqual(
            normalize_repository_locator("https://github.com/Example/Inventory-App.git"),
            "Example/Inventory-App",
        )
        self.assertEqual(normalize_repository_locator("Example/Inventory-App"), "Example/Inventory-App")

    def test_rejects_non_github_and_ambiguous_urls(self):
        for value in (
            "http://github.com/example/repo",
            "https://evil.example/example/repo",
            "https://github.com/example/repo/tree/main",
            "https://github.com/example/repo?tab=readme",
            "example/repo/extra",
        ):
            with self.subTest(value=value), self.assertRaises(GitHubHandoffError):
                normalize_repository_locator(value)

    def test_metadata_must_match_and_have_initialized_default_branch(self):
        metadata = {
            "full_name": "Example/Inventory-App",
            "default_branch": "main",
            "archived": False,
            "disabled": False,
            "visibility": "private",
        }
        result = verify_repository_metadata("https://github.com/Example/Inventory-App", metadata)
        self.assertEqual(result["default_branch"], "main")
        self.assertEqual(result["write_permission"], "unknown")
        with self.assertRaisesRegex(GitHubHandoffError, "identity"):
            verify_repository_metadata("Example/Other", metadata)
        metadata["default_branch"] = ""
        with self.assertRaisesRegex(GitHubHandoffError, "initial commit"):
            verify_repository_metadata("Example/Inventory-App", metadata)

    def test_archived_repository_is_rejected(self):
        with self.assertRaisesRegex(GitHubHandoffError, "Archived"):
            verify_repository_metadata(
                "Example/Inventory-App",
                {"full_name": "Example/Inventory-App", "default_branch": "main", "archived": True},
            )


class PublicationManifestTests(unittest.TestCase):
    def test_manifest_is_sorted_and_hashes_exact_utf8_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "z.txt").write_text("last\n", encoding="utf-8")
            (root / "a.txt").write_text("first\n", encoding="utf-8")
            manifest = build_publication_manifest(root)
            self.assertEqual([item["path"] for item in manifest], ["a.txt", "z.txt"])
            self.assertEqual(manifest[0]["content"], "first\n")
            self.assertEqual(len(manifest[0]["sha256"]), 64)

    def test_manifest_rejects_embedded_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.txt").write_text(
                "api_key=abcdefghijklmnopqrstuvwxyz123456", encoding="utf-8"
            )
            with self.assertRaisesRegex(GitHubHandoffError, "credential"):
                build_publication_manifest(root)

    def test_manifest_rejects_binary_and_empty_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(GitHubHandoffError, "no publishable"):
                build_publication_manifest(root)
            (root / "image.bin").write_bytes(b"\xff\xfe")
            with self.assertRaisesRegex(GitHubHandoffError, "UTF-8"):
                build_publication_manifest(root)


class BranchAndPullRequestTests(unittest.TestCase):
    def test_working_branch_is_scoped_to_mode_and_project(self):
        self.assertEqual(working_branch_name("create", "inventory-manager"), "lumos/create-inventory-manager")
        self.assertEqual(working_branch_name("modify", "inventory-manager"), "lumos/modify-inventory-manager")
        with self.assertRaises(GitHubHandoffError):
            working_branch_name("deploy", "inventory-manager")

    def test_base_commit_requires_full_sha(self):
        self.assertEqual(validate_base_commit("A" * 40), "a" * 40)
        with self.assertRaises(GitHubHandoffError):
            validate_base_commit("main")

    def test_pr_body_separates_passed_skipped_and_limitations(self):
        body = pull_request_body(
            purpose="Create inventory app scaffold",
            repository="Example/Inventory",
            base_branch="main",
            head_branch="lumos/create-inventory",
            base_commit="a" * 40,
            checks_passed=["contract validation"],
            checks_skipped=["Android emulator unavailable"],
            known_limitations=["Domain workflows are not implemented"],
        )
        self.assertIn("contract validation", body)
        self.assertIn("Android emulator unavailable", body)
        self.assertIn("Domain workflows are not implemented", body)
        self.assertIn("No merge, release or deployment", body)


if __name__ == "__main__":
    unittest.main()
