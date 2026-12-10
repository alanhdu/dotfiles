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
different standard. Recommend changes only where the evidence supports
a specific intervention; explaining why no change is warranted is useful

## 1. Collect Evidence

Summarize the session with `summarize_transcript.py`, and collect the user's
review commits with `find_review_commits.py` (both in this skill's
directory). Save their output in the task's scratch directory and read it
from there, since it can exceed the tool-output limit.

```sh
$python <skill-dir>/summarize_transcript.py <codex|claude> SESSION.jsonl [CONTINUATION.jsonl...] > "$task_dir/summary.md"
$python <skill-dir>/find_review_commits.py '<stack revset>' > "$task_dir/reviews.md"   # in the jj repo
```

If the stack's bookmark or changes are gone, pass `--at-op OP` with an operation
from `jj op log` where the stack still existed.
By default, the search starts after the stack's earliest operation when its
history is available for every selected change and scans the full retained operation
log otherwise.
Pass `--since-op OP` to set the boundary explicitly. The flags can be combined.

For `$python`, use an existing Python 3.11+ that has Pydantic 2 (for
example, a project's `.venv/bin/python`). Otherwise run the scripts directly:
they go through `uv`, which needs a writable cache and network access when
their dependencies are not cached yet.

The summary has one section per user message: the tool calls since the
previous one (failed and slow calls listed), the agent's last message before
it, and the user's message. Refs like `file1:1256` cite JSONL lines; logs are
under `~/.claude/projects/<cwd-slug>/<session-id>.jsonl` (Claude) and
`~/.codex/sessions/` (Codex).

Read all of both outputs. Unless prompted, idnetify failures in the entire
session, not just the last few turns.

## 2. Select recommendations

Based on the identified frictions and corrections, suggest changes to:

1. The codebase we are working on: What would you change, given what you learned doing the work?
  - What unfinished work is there?
  - What does improvements have you noted in your `<session>/improvements.md` file?
  - What made the task harder than it needed to be ?
  - What future opportunities to improve the code are there that were
    out-of-scope for this task?
2. Missing tooling we could build: What should become a permanent tool? 
  - Look in the tool calls for ad-hoc scripts and command sequences that
    recur, slow or failing loops, and decisions an agent made by judgment that
    a program could make deterministically.
  - An instruction that can be checked mechanically is often better enforced
    by a tool than restated.
3. How can the user-controlled harness prompts, skills, and agent files be improved?
  - Review the user messages and review commits for repeated corrections,
    clarifications, and mistakes. Distinguish corrections from steering (a change of direction
    is not a mistake).
  - Focus on identifying the underlying reasoning rather than a list of prescriptive rules.
    Identify what was **missing** (implicit context/reasoning the user should supply
    up-front next time), **ambiguous** (a prompt supporting a reading the user did not intend: ask
    the user rather than guess if it is not clear), or **incorrect** (the text is wrong
    for some case or is contradictory with some other text).
  - When the instruction was clear and the agent did not follow it, say so;
    rewording it will not help. Consider whether a tool could enforce it.
  - Try to edit or delete the text responsible instead of appending, and keep the files
    small, since every line costs attention in every session. Several
    corrections often share one cause and one fix.
    
## 3. Output

Present proposed diffs for review. Apply each change only after the user
explicitly authorizes it.

Follow the template:

```markdown
# Session Audit

- Report every substantial pattern with its evidence, cause, and disposition.
  Do not substitute a link to the report or a status question for it.

# Recommendations

## Codebase

For each codebase recommendation, provide

**Problem:** <Current behavior and the mechanism causing the problem.>
**Change:** <Name the exact files and symbols to change>

## Tool

For each tooling recommendation, provide:

**Problem**: <The recurring work and/or failure and its mechanism>
**Change**: <Name the specific too to modify or a specific proposed CLI / API for the tool>
**Replaces:** <Show the actual manual steps or decisions it automates.
Explain why existing tools or a better invocation do not already suffice.>

## Harness

For each harness instruction, provide:

**Kind**: <MISSING, AMBIGUOUS, INCORRECT, or CONTRADICTORY>
**Problem**: <What the agent believed, why, and which instruction produced or failed to resolve that interpretation.>>
**Change**: <Provide an exact diff against the existing contents>