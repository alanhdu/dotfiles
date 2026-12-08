import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FINDER = Path(__file__).with_name("find_review_commits.py").resolve()


class FindReviewCommitsTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        work = Path(directory.name)
        config = work / "jj.toml"
        config.write_text(
            '[user]\nname = "Test User"\nemail = "test@example.com"\n',
            encoding="utf-8",
        )
        self.repo = work / "repo"
        self.repo.mkdir()
        self.env = {**os.environ, "JJ_CONFIG": str(config)}
        self.jj("git", "init", "--no-colocate")
        self.jj("describe", "-m", "Stack base")
        self.jj("new", "-m", "Stack change")
        self.jj("bookmark", "create", "stack", "-r", "@")
        self.operation = self.jj("op", "log", "--no-graph", "-n", "1", "-T", "id")

    def jj(self, *args: str) -> str:
        return subprocess.run(
            ["jj", "--no-pager", *args],
            cwd=self.repo,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def find(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(FINDER), *args, "root()..stack"],
            cwd=self.repo,
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
        )

    def test_review_abandoned_after_selected_operation(self) -> None:
        self.jj("new", "stack")
        review = self.repo / "review.txt"
        review.write_text("Initial feedback\n", encoding="utf-8")
        self.jj("status")
        self.env["JJ_OP_TIMESTAMP"] = "2001-01-01T00:00:00Z"
        self.jj("abandon", "@")
        del self.env["JJ_OP_TIMESTAMP"]

        first = self.find()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("+Initial feedback\n", first.stdout)

        bounded = self.find("--since-op", self.operation[:12])
        self.assertEqual(bounded.returncode, 0, bounded.stderr)
        self.assertEqual(bounded.stdout, first.stdout)

        at_cutoff = self.find("--since-op", "@")
        self.assertEqual(at_cutoff.returncode, 0, at_cutoff.stderr)
        self.assertEqual(at_cutoff.stdout, "No review commits found.\n")

        self.jj("undo")
        review.write_text("Updated feedback\n", encoding="utf-8")
        self.jj("status")
        restored = self.find()
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(restored.stdout, "No review commits found.\n")

        self.jj("abandon", "@")
        self.jj("describe", "stack", "-m", "Stack change after review")
        current = self.find()
        self.assertEqual(current.returncode, 0, current.stderr)
        self.assertIn("+Updated feedback\n", current.stdout)
        self.assertNotIn("+Initial feedback\n", current.stdout)

        self.jj("bookmark", "delete", "stack")
        self.jj("abandon", "@-")

        missing = self.find()
        self.assertEqual(missing.returncode, 1, missing.stderr)
        self.assertIn("--at-op OP", missing.stderr)

        historical = self.find("--at-op", self.operation, "--since-op", self.operation)
        self.assertEqual(historical.returncode, 0, historical.stderr)
        self.assertEqual(historical.stdout, current.stdout)

        inferred_historical = self.find("--at-op", self.operation)
        self.assertEqual(inferred_historical.returncode, 0, inferred_historical.stderr)
        self.assertEqual(inferred_historical.stdout, current.stdout)

        missing_operation = "f" * len(self.operation)
        unknown = self.find("--at-op", missing_operation)
        self.assertNotEqual(unknown.returncode, 0)
        self.assertEqual(unknown.stdout, "")
        self.assertIn(missing_operation, unknown.stderr)

    def test_review_on_imported_stack_change(self) -> None:
        self.repo = self.repo.with_name("imported")
        self.repo.mkdir()
        git = ["git", "-c", "user.name=Test User", "-c", "user.email=test@example.com"]
        git_env = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        for args in [
            ["init", "--quiet"],
            ["commit", "--quiet", "--allow-empty", "-m", "Imported stack base"],
        ]:
            subprocess.run(
                [*git, *args],
                cwd=self.repo,
                env=git_env,
                check=True,
                capture_output=True,
            )
        self.jj("git", "init", "--colocate")
        import_operation = self.jj("op", "log", "--no-graph", "-n", "1", "-T", "id")

        (self.repo / "review.txt").write_text(
            "Feedback on imported change\n", encoding="utf-8"
        )
        self.jj("abandon", "@")
        self.jj("describe", "-m", "Stack change")
        self.jj("bookmark", "create", "stack")

        inferred = self.find()
        self.assertEqual(inferred.returncode, 0, inferred.stderr)
        self.assertIn("+Feedback on imported change\n", inferred.stdout)

        explicit = self.find("--since-op", import_operation)
        self.assertEqual(explicit.returncode, 0, explicit.stderr)
        self.assertEqual(explicit.stdout, inferred.stdout)

    def test_review_rebased_by_abandonment(self) -> None:
        self.jj("new", "stack")
        (self.repo / "review.txt").write_text("Review feedback\n", encoding="utf-8")
        self.jj("abandon", "stack")
        # Hide the surviving review without an abandonment, so this also
        # checks that the review change survived the earlier operation.
        self.jj("squash", "--use-destination-message")

        result = self.find("--at-op", self.operation)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "No review commits found.\n")


if __name__ == "__main__":
    unittest.main()
