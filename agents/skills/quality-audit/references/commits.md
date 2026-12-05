# Commit review

Assess the resulting stack once the code is settled, against
[AGENTS.md's commit guidance](../../../AGENTS.md#commits-and-version-control).
The checks and examples below elaborate it.

Read every commit's parent-relative patch, including changes later removed or
overwritten. Write its purpose in one sentence from the patch before reading
its message. A clean final tree does not establish that every prefix of the
stack is mergeable.

## Review checklist and required evidence

Include the evidence below in the report. Mark an item inapplicable only with a
concrete reason.

For each commit, return a compact table that accounts for every changed file.
`commit | purpose | changed symbols/path groups | disposition`.

Then ensure:

- [ ] Classify each hunk as a move, a required API adaptation, or a separate
      improvement. Unbundle independent improvements into separate commits.
      Mechanical commits preserve fixtures, assertions and contract details;
      put redesign and simplification in later commits.
- [ ] Purely mechanical moves and renames precede the commits that use them:
      they can merge without reviewers understanding the full refactor.
- [ ] Every commit avoids churn (e.g. reformatting, renaming) unless required by
      the change. Churn makes reviewing harder by creating diff noise.
- [ ] Fixups are folded into their owning commits. Otherwise, reviewers waste
      time on broken/bad commits and have to update their understanding later.
- [ ] For work the user asked to review separately, name its final change ID
      and check that its parent-relative patch still isolates that work. If the
      split was folded away, cite the user's approval.
- [ ] Assess commits and bookmarks separately. An independent change can
      warrant a commit within an existing milestone. Propose a new bookmark
      when it delivers a distinct, usable milestone and explain what the
      extra PR buys. Treat changes to agreed milestones as proposals.

## Example: an extraction and its motivating adoption

One commit extracts an existing numerical operation behind a shared interface
without changing behavior. The next adopts it in a second algorithm. Both pass
checks with their prerequisites, but the extraction's motivation is much clearer
alongside the adoption. Prefer two commits in this case, with the extraction
immediately followed by the adoption: the changes remain separately reviewable
while the reason for the extraction stays close. Mergeable prefixes alone would
not justify scattering them across the stack.

## Message checklist

- [ ] Follow the linked guidance and repository format, including subject
      conventions and wrapping. Identify configured message checks for the
      parent to run.
- [ ] Compare the title and body with the purpose you wrote from the patch.
      If the title could describe another change, propose a replacement that
      names the affected class, API, field, or workflow and the concrete result.
      Point out any missing reason, caller, or material change in behavior.
- [ ] Performance claims have relevant before/after evidence and clear
      measurement conditions. Use consistent Markdown tables for comparisons
      across cases; a single simple measurement can be prose. Reuse the
      established measurement format.

Propose the coherent split, fold, reorder, or message correction and its
motivation. Leave history edits, message-check execution, and any needed
intermediate-state verification to the parent.
