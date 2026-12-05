import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FINDER = Path(__file__).with_name("find_review_commits.py").resolve()


class FindReviewCommitsTest(unittest.TestCase):
    def test_review_abandoned_after_selected_operation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            config = work / "jj.toml"
            config.write_text(
                '[user]\nname = "Test User"\nemail = "test@example.com"\n',
                encoding="utf-8",
            )
            repo = work / "repo"
            repo.mkdir()
            env = {**os.environ, "JJ_CONFIG": str(config)}

            def jj(*args: str) -> str:
                return subprocess.run(
                    ["jj", "--no-pager", *args],
                    cwd=repo,
                    env=env,
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout

            def find(*args: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, str(FINDER), *args, "root()..stack"],
                    cwd=repo,
                    env=env,
                    check=False,
                    capture_output=True,
                    text=True,
                )

            jj("git", "init", "--no-colocate")
            jj("describe", "-m", "Stack change")
            jj("bookmark", "create", "stack", "-r", "@")
            operation = jj("op", "log", "--no-graph", "-n", "1", "-T", "id")

            jj("new", "stack")
            (repo / "review.txt").write_text("Review feedback\n", encoding="utf-8")
            jj("abandon", "@")

            current = find()
            self.assertEqual(current.returncode, 0, current.stderr)
            self.assertIn("+Review feedback\n", current.stdout)

            jj("bookmark", "delete", "stack")
            jj("abandon", "@-")

            missing = find()
            self.assertEqual(missing.returncode, 1, missing.stderr)
            self.assertIn("--at-op OP", missing.stderr)

            historical = find("--at-op", operation)
            self.assertEqual(historical.returncode, 0, historical.stderr)
            self.assertEqual(historical.stdout, current.stdout)

            unknown = find("--at-op", "f" * len(operation))
            self.assertNotEqual(unknown.returncode, 0)
            self.assertEqual(unknown.stdout, "")
            self.assertIn("No operation ID matching", unknown.stderr)


if __name__ == "__main__":
    unittest.main()
