#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Print the review commits the user left on a jj stack, with their diffs.

A review commit is one the user made with `jj new <stack commit>`, edited,
and later abandoned: it was undescribed, non-empty, and childless, its parent
was in the stack, and its change is absent from the current view. Run from any
workspace of the repo:

    find_review_commits.py 'trunk()..alan/my-bookmark'
"""

import argparse
import subprocess
import sys

REVIEW = (
    '"## review commit " ++ commit_id.short(12) ++ " on "'
    ' ++ parents.map(|p| p.change_id().short(8) ++ " "'
    r' ++ p.description().first_line()).join(", ") ++ "\n" ++ diff.git() ++ "\n"'
)


def jj(*args: str) -> str:
    return subprocess.run(
        ["jj", "--ignore-working-copy", "--no-pager", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def log(revset: str, template: str, *, at_op: str = "@") -> str:
    return jj("log", "--at-op", at_op, "--no-graph", "-r", revset, "-T", template)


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
    parser.add_argument(
        "--since-op",
        metavar="OP",
        help="Search for abandonments after OP in jj operation-log order (exclusive).",
    )
    args = parser.parse_args()

    # Change IDs follow the stack through rewrites, so they also find the
    # commits it consisted of when each review commit was abandoned.
    changes = log(
        f"present({args.stack})", r'change_id ++ "\n"', at_op=args.at_op
    ).split()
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
    history = jj(
        "evolog",
        "--at-op",
        args.at_op,
        "--no-graph",
        "-r",
        stack,
        "-T",
        r'try(self.operation().id(), "unavailable") ++ "\n"',
    ).split()
    if not history or "unavailable" in history:
        print("Stack history unavailable.", file=sys.stderr)
        return 1

    operation_filter = 'description.starts_with("abandon commit")'
    cutoff = None
    if args.since_op is not None:
        cutoff = jj("op", "log", "--at-op", args.since_op, "-G", "-n", "1", "-T", "id")
        operation_filter = f'{operation_filter} || stringify(id) == "{cutoff}"'

    operations = jj(
        "op", "log", "--at-op", "@", "-G", "-T", rf'if({operation_filter}, id ++ "\n")'
    ).split()
    if cutoff is not None:
        if cutoff not in operations:
            parser.error(
                f"--since-op {args.since_op} is absent from the current operation log"
            )
        operations = operations[: operations.index(cutoff)]

    seen = set()
    for operation in operations:
        before = f"{operation}-"
        rows = log(
            candidates, r'separate(" ", commit_id, change_id) ++ "\n"', at_op=before
        ).splitlines()
        if not rows:
            continue

        reviews = [row.split() for row in rows]
        review_changes = " | ".join(f"change_id({change})" for _, change in reviews)
        # A rebase can hide a commit while leaving its change visible.
        surviving = set(
            log(
                f"{review_changes} | at_operation({operation}, {review_changes})",
                r'change_id ++ "\n"',
            ).split()
        )
        for commit, change in reviews:
            if change in surviving or change in seen:
                continue
            # Undo can make a change available for another abandonment. The
            # operation log visits the newer abandonment first.
            seen.add(change)
            print(log(commit, REVIEW, at_op=before), end="")

    if not seen:
        print("No review commits found.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        print(error.stderr.strip(), file=sys.stderr)
        sys.exit(error.returncode)
