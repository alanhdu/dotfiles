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
a specific intervention. Use counterfactuals to compare the proposal with the
current approach and simpler alternatives: what concretely changes, and does
that difference matter for the intended outcome? No change is a valid conclusion.

## 1. Collect Evidence

Save the transcript and review commits in the task's scratch directory.

```sh
$python <skill-dir>/summarize_transcript.py <codex|claude> SESSION.jsonl [CONTINUATION.jsonl...] > "$task_dir/transcript.md"
$python <skill-dir>/find_review_commits.py '<stack revset>' > "$task_dir/reviews.md"   # in the jj repo
```

Set `$python` to a Python 3.11+ interpreter with Pydantic 2. Resolve a stack
that has since disappeared with `--at-op OP`.

Read the full transcript in order and the review commits before drafting the
debrief. Read long files in consecutive chunks. Use separate tool responses
for chunks when the tool has an aggregate output cap. Tool ranges like `file1:96–128`
point to calls or command records in the original JSONL files listed at the top.
To read one record and follow its tool call to the response, pass the JSONL
paths in file legend order.

```sh
$python <skill-dir>/read_transcript_record.py file1:96 SESSION.jsonl [CONTINUATION.jsonl...] --follow
```

Logs live under `~/.claude/projects/` and `~/.codex/sessions/`.

## 2. Output

Use the tool activity ranges to find repeated commands or scripts worth turning
into a tool. Use review commits and user messages to identify corrections and
distinguish them from changes in direction.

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
