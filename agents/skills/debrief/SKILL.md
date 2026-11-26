---
name: debrief
description:
  Audit a session transcript or selected mistakes and recommend durable
  improvements to the codebase, tooling, and agent instructions. Use when the
  user asks for a debrief, retrospective, or what went wrong in a session.
---

# Debrief

Recommend durable improvements in three areas: the codebase, tooling, and
agent instructions. Each draws on different evidence and is held to a
different standard. Report only the areas that have something worth doing.

## Evidence

Summarize the session with `summarize_transcript.py`, and collect the user's
review commits with `find_review_commits.py` (both in this skill's
directory). Save their output in the task's scratch directory and read it
from there, since it can exceed the tool-output limit.

```sh
$python <skill-dir>/summarize_transcript.py <codex|claude> SESSION.jsonl [CONTINUATION.jsonl...] > "$task_dir/summary.md"
$python <skill-dir>/find_review_commits.py '<stack revset>' > "$task_dir/reviews.md"   # in the jj repo
```

For `$python`, use an existing Python 3.11+ that has Pydantic 2 (for
example, a project's `.venv/bin/python`). Otherwise run the scripts directly:
they go through `uv`, which needs a writable cache and network access when
their dependencies are not cached yet.

The summary has one section per user message: the tool calls since the
previous one (failed and slow calls listed), the agent's last message before
it, and the user's message. Refs like `file1:1256` cite JSONL lines; logs are
under `~/.claude/projects/<cwd-slug>/<session-id>.jsonl` (Claude) and
`~/.codex/sessions/` (Codex).

Read all of both outputs. The latest failure is the easiest to recall but
rarely the only one that matters.

## Codebase

What would you change, given what you learned doing the work? This is future
work, so it has no scope limit: unfinished work and ledger proposals, code
that made the task harder than it needed to be, and simplifications that
would need a wider scope than the task had.

## Tooling

What should become a permanent tool? Look in the tool calls for ad-hoc
scripts and command sequences that recur, slow or failing loops, and
decisions an agent made by judgment that a program could make
deterministically. An instruction that can be checked mechanically is often
better enforced by a tool than restated.

## Instructions

Use the user's messages and review commits. Separate corrections from
steering: a change of direction is not a mistake. For each correction,
reconstruct the decision behind it (what the agent believed and why) and find
the instruction text that led there. Then classify the fix:

- **Missing:** context or reasoning the user supplied only later, or that was
  implicit and should be explicit.
- **Ambiguous:** the text supports a reading the user did not intend. The fix
  depends on what the user meant, so ask rather than guess.
- **Incorrect or contradictory:** the text is wrong for some case, or
  conflicts with other text. Change or delete it, or merge both into the
  principle behind them.

When the instruction was clear and the agent did not follow it, say so;
rewording it will not help. Consider whether a tool could enforce it.

Instructions are read by reasoning about intent, so supply the reasoning
rather than a rule for the observed case. Keep rules for what is always true:
a rule that fits only this session misleads the sessions where it does not.
Edit or delete the text responsible instead of appending, and keep the files
small, since every line costs attention in every session. Several
corrections often share one cause and one fix.

Match each change to its audience. Repository instructions (such as a repo's
`AGENTS.md` or `CLAUDE.md`) serve everyone working there, who may not share
the user's tools or conventions. Personal instructions (the user's own agent
files and skills) can carry them.

## Output

List each correction and substantial friction in one line with its source
ref and what you propose for it, including "no change" and why. Then give
the proposals, highest priority first. For each, give the problem and its
mechanism, the change (an exact diff for instructions), and why it would
change the outcome. Explain why the expected benefit justifies any added
complexity and upkeep.
