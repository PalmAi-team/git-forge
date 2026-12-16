import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from repo_deck import git_manager

TEST_COMMIT_TRAILER = (
    "\n\nCo-authored-by: copilot-swe-agent[bot] "
    "<198982749+Copilot@users.noreply.github.com>"
)


def run_git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


class GitManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.repo = self.root / "sample"
        self.repo.mkdir()
        run_git(self.repo, "init", "-b", "main")
        run_git(self.repo, "config", "user.name", "Test User")
        run_git(self.repo, "config", "user.email", "test@example.com")
        run_git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "tracked.txt").write_text("initial\n", encoding="utf-8")
        run_git(self.repo, "add", "tracked.txt")
        run_git(self.repo, "commit", "-m", "Initial commit" + TEST_COMMIT_TRAILER)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_discovery_status_and_recent_commit(self) -> None:
        (self.repo / "tracked.txt").write_text("changed\n", encoding="utf-8")
        (self.repo / "new.txt").write_text("new\n", encoding="utf-8")

        self.assertEqual(git_manager.discover_repositories(self.root), [self.repo])
        status = git_manager.get_status(self.repo)
        self.assertEqual(status.branch, "main")
        self.assertEqual(status.uncommitted_count, 2)
        commits = git_manager.get_recent_commits(self.repo, 1)
        self.assertEqual(commits[0].subject, "Initial commit")
        self.assertTrue(commits[0].author)

    def test_stage_and_commit_changes(self) -> None:
        (self.repo / "new.txt").write_text("content\n", encoding="utf-8")
        git_manager.stage_all(self.repo)
        git_manager.commit_changes(self.repo, "Add new file" + TEST_COMMIT_TRAILER)

        self.assertEqual(git_manager.get_status(self.repo).uncommitted_count, 0)
        self.assertEqual(git_manager.get_recent_commits(self.repo, 1)[0].subject, "Add new file")

    def test_rename_counts_as_one_uncommitted_path(self) -> None:
        run_git(self.repo, "mv", "tracked.txt", "renamed.txt")

        self.assertEqual(git_manager.get_status(self.repo).uncommitted_count, 1)

    def test_open_in_editor_passes_repository_path(self) -> None:
        with (
            patch("repo_deck.git_manager.shutil.which", return_value="/usr/bin/code"),
            patch("repo_deck.git_manager.subprocess.Popen") as popen,
        ):
            git_manager.open_in_editor(self.repo)

        popen.assert_called_once_with(["/usr/bin/code", str(self.repo)], shell=False)

    def test_commit_rejects_empty_message(self) -> None:
        with self.assertRaises(ValueError):
            git_manager.commit_changes(self.repo, "  ")


if __name__ == "__main__":
    unittest.main()
