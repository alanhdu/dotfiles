#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Print the review commits the user left on a jj stack, with their diffs.

A review commit is one the user made with `jj new <stack commit>`, edited,
and later abandoned: it was undescribed, non-empty, and childless, its parent
was in the stack, and it is hidden now. Run from any workspace of the repo:

    find_review_commits.py 'trunk()..alan/my-bookmark'
"""

import argparse
import subprocess
import sys


def jj(*args: str) -> str:
    return subprocess.run(
        ["jj", "--ignore-working-copy", "--no-pager", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def ids(revset: str, *, at_op: str, template: str = "commit_id") -> list[str]:
    output = jj(
        "log",
        "--at-op",
        at_op,
        "--no-graph",
        "-r",
        revset,
        "-T",
        f'{template} ++ "\\n"',
    )
    return output.split()


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("stack", help="revset of the reviewed stack")
    parser.add_argument(
        "--at-op",
        metavar="OP",
        default="@",
        help="Resolve the stack at this jj operation. Search through the current operation for review commits.",
    )
    args = parser.parse_args()

    # Change IDs follow the stack through rewrites, so they also find the
    # commits it consisted of when each review commit was abandoned.
    changes = ids(f"present({args.stack})", at_op=args.at_op, template="change_id")
    if not changes:
        print(
            "Stack not found or empty. If it was merged or abandoned, "
            "try --at-op OP with an earlier operation from jj op log.",
            file=sys.stderr,
        )
        return 1
    stack = " | ".join(f"change_id({change})" for change in changes)
    candidates = (
        f"children({stack}) & visible_heads() & description(exact:'') & ~empty()"
    )
    # A review commit cannot predate the change it reviews, and the op log runs
    # newest first, so the scan stops at the operation that created the oldest
    # change. Author timestamps cannot stand in for that: rewrites can reset
    # them, which would cut the scan off too early.
    created_at = []
    for change in changes:
        evolution = jj(
            "evolog",
            "--at-op",
            args.at_op,
            "--no-graph",
            "-r",
            f"change_id({change})",
            "-T",
            'try(self.operation().time().start().utc().format("%s"), "unavailable") ++ "\\n"',
        ).split()
        if not evolution or "unavailable" in evolution:
            print("Stack history unavailable.", file=sys.stderr)
            return 1
        created_at.extend(map(int, evolution))
    created = min(created_at)
    operations = jj(
        "op",
        "log",
        "--no-graph",
        "-T",
        'id ++ "\\t" ++ time.start().utc().format("%s") ++ "\\t" ++ description ++ "\\n"',
    )
    seen = set()
    for line in operations.splitlines():
        operation, started, description = line.split("\t", 2)
        if int(started) < created:
            break
        if not description.startswith("abandon commit"):
            continue
        before = ids(candidates, at_op=f"{operation}-")
        if not before:
            continue
        # Only commits this operation abandoned: one abandoned later by another
        # kind of operation would otherwise be reported with a stale diff.
        after = set(ids(candidates, at_op=operation))
        for commit in before:
            if commit in after:
                continue
            # A change can be abandoned more than once (e.g. around an undo);
            # the newest abandonment comes first and holds its final diff.
            [change] = ids(commit, at_op="@", template="change_id")
            if change in seen or ids(commit, at_op="@", template="hidden") != ["true"]:
                continue
            seen.add(change)
            header = jj(
                "log",
                "--at-op",
                f"{operation}-",
                "--no-graph",
                "-r",
                commit,
                "-T",
                '"## review commit " ++ commit_id.short(12) ++ " on " ++ parents.map(|p| p.change_id().short(8)'
                ' ++ " " ++ p.description().first_line()).join(", ") ++ "\\n"',
            )
            print(
                header + jj("diff", "--at-op", f"{operation}-", "--git", "-r", commit)
            )

    if not seen:
        print("No review commits found.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        print(error.stderr.strip(), file=sys.stderr)
        sys.exit(error.returncode)
