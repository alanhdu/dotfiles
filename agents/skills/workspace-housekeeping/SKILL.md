---
name: workspace-housekeeping
description:
  Review sessions, turn their improvement notes into a handoff, and remove
  finished sessions and obsolete design docs.
---

# Workspace housekeeping

1. Review every folder under `~/agents/sessions` and identify the finished
   sessions. Check the harness and any processes still using those folders.
2. Gather all `improvements.md` notes and write a handoff in `~/agents/handoffs`
   synthesizing them. Combine duplicates and use your judgement about what is
   worth doing or not. Run empirical checks if needed.
3. Once the handoff is saved, delete the finished session folders.
4. Review `~/agents/designs` and delete designs that are already implemented or
   no longer relevant. Check what is still open before deleting a design.

## Handoff

Write for the user deciding what is worth doing. The document should
stand-alone: the user has likely forgotten the original sessions and does not
have your context.

Follow this template:

```markdown
# Session improvements

| #   | Improvement                                     | Impact             | Design doc needed? |
| --- | ----------------------------------------------- | ------------------ | ------------------ |
| 1   | [Name the improvement](#1-name-the-improvement) | why this is useful | Yes or No          |

## 1. Name the improvement

**Problem.** Explain what happens today and why it matters.

**Proposed change.** Use one or two sentences for a small fix, or one paragraph
to sketch a change whose details still need to be worked out.
```
