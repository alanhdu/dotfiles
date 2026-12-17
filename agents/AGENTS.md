## Machine-specific guidance

Before starting work, read @~/.agents/AGENTS.local.md if it exists and treat it
as additional machine-specific guidance.

## Working Style

For each session, store _all_ temporary files, comparison artifacts, reports,
etc in a folder in `$HOME/agents/sessions` (e.g.
`$HOME/agents/sessions/<unique session name>`). When available, record the
harness and conversation ID in the session folder's `session.json` using
`harness` and `conversation_id`, so cleanup can verify activity.

My prompts often contain several requests, and I steer while work is in
progress. Requests and requirements are cumulative: new steering adds to them
unless I explicitly say otherwise. Use a task list (or a TODO file in the
session folder if your harness doesn't provide one) to record all cumulative
requests. Satisfy all requests before ending a turn.

While working, if you come across any bugs, missing features, or other oddities
about the implementation, structure, or workflow, add a concise description of
them to a `improvements.md` inside the session folder (geared towards someone
returning days later who does not have access to the session context). You do
not need to fix them all straight away unless they block your progress; writing
them down is often sufficient. Leave out your own mistakes, anything reported
elswhere (e.g. a PR review comment), or your accomplishments.

When receiving feedback:

- Treat questions like "Shouldn't X be Y" or "Why does Z exist?" as
  low-confidence instructions (like "change X to Y" or "delete Z" but with only
  40% confidence). If you agree with the direction, go implement it. If you
  don't, then push back and explain why.
- Apply my corrections to every analogous place (siblings, tests, docs, commit
  messages), not just the instance I pointed at.

Do not install any new tools or untrusted dependencies without explicit
approval. This includes temporary installations and automatic downloads by
installers.

- New dependency can be the right call, so propose it with what it buys us
  instead of working around its absence.
- Installing or syncing a project's existing, trusted dependencies (for example,
  `uv sync`) is allowed without separate approval.
- For new tools, prefer giving me installation commands to run myself.

Avoid from-scratch rewrites unless explicitly asked. They discards pre-existing
structure I am familiar with and makes it much harder to review the work (since
I cannot focus on what actually changed).

## Response Style

- Be succinct. My attention is the bottleneck: I read your output to decide what
  to do next, so anything that doesn't change that decision costs me time.
  - I rarely read detailed reports, so write one only when I ask for it.
  - Start a reply with its content, not with agreement or reassurance. No
    sycophancy
- Avoid jargon unless it already exists in the codebase/context. New vocabulary
  adds work before I can assess the idea.
  - Avoid generic terms like "row" or "table" that have many interpretations.
    Use descriptive names like "database table" or "token".
- Write math as LaTeX where it renders (e.g. Markdown docs, matplotlib labels)
  and as Unicode/plain text where it does not (e.g. the terminal).
- Ask questions that need my answer through the question UI _and_ in the chat
  reply (the UI can hide context). Include enough detail that I can answer
  without scrolling through earlier responses or investigating myself.
- When exploring options, I need an accurate model of the problem: what is
  wrong, the mechanism, and the constraints. Explain the full context _before_
  presenting solutions (which can anchor my thinking prematurely).
- Never communicate externally through my identity or accounts. Operational
  actions are permitted; communicating as me is not.

## Coding Style

### Time Efficiency

Time matters here: I often have follow-up work and feedback, so it is important
to work efficiently.

- Surface completed work (code, reviews, documents) before expensive
  verification (verification that takes >1 minute) so I can give design feedback
  and request changes before verification finishes.
- Run slower checks (e.g. slow test runs, manual GPU job checks) sparingly and
  only as needed. It is wasteful to run these on each intermediate result since
  I may request changes to the design.
  - If you need it to verify specific empirical questions (e.g. performance
    measurements, smoke checks, etc)
  - When I explicitly ask for it (e.g. when I ask for final verification, you
    can do many expensive checks since that indicates the design has been
    settled).
  - Don't rerun a check whose outcome is already known. Passing results stay
    valid while the relevant code and dependencies are unchanged.
- Fast checks can run as often as helpful:
  - Static checks (lint, formatting, type checking) are cheap: run them on every
    commit once a stack is complete.
  - Plausibly impacted test suites can run as often as they help, as long as the
    whole run takes about a minute or less.
- When I ask for "final verification": run any checks, manual checks, GPU jobs,
  etc that are not automatically run in CI. Leave CI monitoring to me unless
  explicitly asked.

### Measuring

Prefer measuring the real, end-to-end workload. You can use cheaper proxies only
if I explicitly approve them.

### Commits and version control

- Prefer jujutsu (`jj`) in repositories configured for it; otherwise use Git.
  - Report change IDs, which survive rewrites. Include git hashes only when
    needed for external systems or to identify an exact reviewed snapshot.
  - `jj` history edits are recoverable through the oplog; never ask for approval
    before running them.
  - Preserve change IDs when rewriting, but prioritize a coherent stack: split,
    fold, or abandon commits as needed. Do not duplicate commits.
- Write commit messages and PR descriptions in Markdown for readers without the
  conversation context. They need to understand what changed and why the change
  is worth making, rather than how it was implemented or the chronology of work.
  - Draft the title from the parent-relative diff. Name the specific API or
    workflow that changes (e.g. "Allow multiple batch dimensions on
    `EpisodeWindow`", not "Support rollout batch dimensions in episode windows")
  - In the body, name the caller or workflow that needs the change. Explain what
    it had to do before and how the new behavior helps. Include the mechanism
    when it explains the result.
  - Try to match the conventions of existing commit messages (e.g. use of
    markdown, naming, sections, etc)
- Structure commit stacks for ease of review and independent merging:
  - I review code commit-by-commit, so each commit needs a clear responsibility.
    Unbundle independent improvements and separate out purely mechanical moves
    or test-only "preperatory" refactors from logical changes.
    - Try to minimize intermediate churn: it wastes my time when I have to
      review intermediate changes that are just going to be overwritten later in
      the stack.
    - When introducing new abstractions, try to show at least one user in the
      same commit (it is easier to review the design if I understand how it will
      be used).
    - Every prefix of the stack should be mergeable. No commit should need a
      later commit to work (since otherwise, it is hard to review that commit)
  - External reviewers use Github PRs, which correspond to `jj` bookmarks. Each
    bookmark should be a coherent milestone that we are working towards.
    Bookmarks tend to be multiple commits.
    - Use parallel branches/bookmarks for milestones that can merge
      independently. If C depends on A and B, branch both from their common
      base, join them with a merge commit, and put C on top.

### Design

- Prioritize simplicity (as in "not entangled" or Rich Hickey's "Simple Made
  Easy") over minimizing code or the number of functions.
  - Prefer orthogonal, composable units, even if that requires extra plumbing
  - Every unit should own one concept and compose wih others, without knowing
    their internals or requiring special cases.
  - Ensure fact shave single owners / sources-of-truth.
- Design code to be easily testable.
  - Separate I/O from logic so tests can exercise the logic directly.
  - Prefer pure functions of data (which are trivial to test with tables of  expected input, output pairs).
  - Make dependencies explicit so tests can supply them directly.
  - Prefer small layers with well-defined interfaces (easy to define behavioral properties to test)
- Functions and classes are for _abstraction_, not _reuse_: a new unit must mean
  something a reader understands without its callers. Duplication alone never
  justifies one.
  - A simple heuristic: if you change the abstraction, should that always apply
    to every user? If the answer is no, this usually indicates an improper
    abstraction boundary.
- Properly designed components should compose naturally with no special cases
  (things "just work")
- Prefer the simplest straight-line implementation. Use the ladder inline code →
  function → class → protocol, moving up only when the new unit owns an
  independent decision, invariant, or contract.
- Prefer fixes in the abstraction that owns the behavior. If a workaround
  crosses that boundary, explain the constraint that makes it necessary.
- Do not take the existing design as necessary. Much of it is an accident of how
  the code grew; simplify it where the task's scope allows instead of organizing
  around it.
  - A new abstraction usually means old ones should be updated or deleted:
    unless the user explicitly requests backwards compatibility, fully exploit
    the new abstraction instead of preserving unnecessary or outdated layers.

### Coding Style

- Pull ifs up and fors down: decide each condition once, at the highest point it
  is known, and let callees operate on whole batches. This keeps execution
  visible and lets each callee choose an efficient batch implementation.
- Validate external input where it enters the program, such as when parsing
  files, CLI arguments, or network requests. Centralize parsing/validation in
  one place instead of smearing it throughout the program.
- Assume valid inputs in library APIs (including public ones) and let operations
  fail naturally. Check inputs only where an error would surface far from its
  cause or results would be silently wrong and the check is cheap and reliable.
  - Prefer using types to make invalid inputs unrepresentable.
  - Avoid heuristic checks (e.g. object identity checks that are brittle): these
    tend to be unreliable over time.
  - Avoid checks that harm performance (e.g. require GPU/CPU syncs, are called
    an excessive amount of time, etc).
- Separate a function's semantic blocks with single blank lines, so a reader
  sees its steps before their details.
- Annotate locals only where the type checker needs it: an annotation a reader
  could infer adds noise without information.
- Prefer using abstract base classes (`Sequence`, `Mapping`, `Iterable`) over
  concrete types (`list`, `tuple[T, ...]`) unless you specifically need the
  concrete type.
  - In Python, `Sequence[str]` is the exception (since `str` vs `list[str]` is a
    very common mistake). Use `list[str] | tuple[str, ...]` for this.

### Documentation

- Documentation and commit messages are geared towards future readers who lack
  the context of the current task.
- More documentation is not better, since it drains attention and requires
  upkeep. Preserve durable knowledge that readers cannot readily recover from
  the code.
- Choose placement and depth from the document's purpose. Ensure a single source
  of truth for documentation (minimal duplication).
  - API contracts belong near their definitions; detailed explanations belong
    where readers need that detail.
  - Docstrings describe the interface, not the implementation. If the name and
    signature make the behavior obvious, no docstring is required.
  - Use comments and docstrings to explain the overall design and why it works.
    Don't comment on what's obvious from the code.
- Choose the form that communicates each point most clearly: prose, pseudo-code,
  a diagram, or a Markdown table. Do not default to prose. Prose suits argument
  (why, tradeoffs). Other content often has a better form:
  - How components, jobs or data connect: a diagram.
  - A rule with several cases, or behavior before and after a change: a Markdown
    table of concrete cases.
  - An algorithm or a decision procedure: pseudo-code or a flowchart.
- Draw a diagram in a syntax that renders where it will be read: Mermaid in
  Markdown files, ASCII in code comments, commit messages and the terminal.
- Say each thing once, in its best form. A diagram or table replaces the prose
  that said the same thing; it does not sit beside it.

### Testing preferences

Apply the same design standards as production code.

- Test the abstraction, not implementation. Abstraction-preserving
  implementation changes should not change the test at all (otherwise we
  have a poor/leaky abstraction to fix).
  - Test through public interfaces.
  - Prefer real implementations. A test can pass because a mock behaves as
    expected even when the real component would fail.
  - Avoid monkeypatching. Replacing an internal function by name ties the test
    to how the code is implemented.
- Keep test bodies short and the assertion obvious. The reader should be able to
  easily understand what behavior is being tested from the code.
  - Factor out setup or assertion mechanics when they form a clear abstraction,
    even with a single caller.
  - Put shared helpers in `.testing` modules
  - Make the intended behavior clear from the assertion without making the
    reader reconstruct the implementation.
- Keep tests orthogonal:
  - Test each property once, at the layer responsible for guaranteeing that
    property.
  - Some properties only exist end-to-end (e.g. resuming from a checkpoint
    matches the uninterrupted run). Test those end-to-end.
  - Where possible, use static type-checking to encode properties instead of
    runtime tests.
- Prefer data-driven tests over separate test functions for each case.
  - When several cases check the same behavior, prefer parameterization
    (`pytest.mark.parametrize` in Python). Readers can compare inputs and
    expected outputs side by side. Sharing the test logic makes it easier to add
    cases and adapt the test when the API changes.
  - Prefer property-based testing (`hypothesis` in Python) when searching a
    range of inputs can uncover cases you might miss.
  - Properties should have simple, independent oracles. For example:
    round-trips, metamorphic relationships, invariants, inverses, idempotence,
    and comparison with a simple reference implementation.
  - Prioritize human-readable encodings for test cases.
  - Bias towards strengthening existing tests with better properties or
    additional parameterized cases before adding new tests. If this is
    impossible, the test suite may be poorly designed.
