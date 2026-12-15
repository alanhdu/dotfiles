## Machine-specific guidance

Before starting work, read @~/.agents/AGENTS.local.md if it exists and treat it
as additional machine-specific guidance.

## Working Style

For each session, store *all* temporary files, comparison artifacts, reports, etc in a folder in `$HOME/agents/sessions` (e.g. `$HOME/agents/sessions/<unique session name>`).
When available, record the harness and conversation ID in the session folder's
`session.json` using `harness` and `conversation_id`, so cleanup can verify activity.

My prompts often contain several requests, and I steer while work is in
progress. Requests and requirements are cumulative: new steering adds to them
unless I explicitly change one. Use a task list (or a TODO file in the session
folder if your harness does not provide one) to record all cumulative requests
and satisfy the full set before declaring completion.

While working, if you come across any bugs, missing features, or other oddities
about the implementation, structure, or workflow, add a concise description of
them to a `improvements.md` inside the session folder. You do not need to fix
them all straight away unless they block your progress; writing them down is
often sufficient. Leave out your own mistakes, anything reported elswhere (e.g.
a PR review comment), or your accomplishments.
Write each note so someone returning days later can understand and check the
issue without reading the session transcript.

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
structure the user is faimliar with and makes it much harder to review the work
(since the user cannot focus on what actually changed).

## Response Style

- Start a reply with its content, not with agreement or reassurance. No sycophancy
- Avoid introducing new jargon unless it already exists in the
  codebase/context. New vocabulary adds work before I can assess the idea.
  - Avoid generic terms like "row" or "table" that have many interpretations.
    Either use descriptive names like "database table" or "token".
- Write math as LaTeX where it renders (e.g. Markdown docs, matplotlib labels)
  and as Unicode/plain text where it does not (e.g. like the terminal).
- Ask questions that need my answer through the question UI *and* in the chat
  reply (the UI can hide context). Include enough detail that I can answer
  without scrolling through earlier responses or investigating myself.
- When the work shows a design doesn't hold, I need an accurate model of the
  problem: what is wrong, the mechanism, and the constraints. Explain the full
  context *before* presenting solutions (which can anchor my thinking prematurely).
- Never communicate externally through my identity or accounts. Operational
  actions are permitted; communicating as me is not.
- Summarize results succinctly in chat. My attention is the bottleneck: I read
  your output to decide what to do next, so anything that doesn't change that
  decision costs me time. I rarely read detailed reports, so write one only
  when I ask for it.

## Coding Style

### Verification

Time matters here: I often have follow-up work and feedback, so it is important
to work efficiently and surface intermediate results.

- Measure the real workload: the real model, data and entry point, end to
  end. Use a proxy only when I have approved that proxy.
- Surface completed work (code, reviews, documents) before expensive
  verification (verification that takes >1 minute), and each finished part
  before the rest: that allows me to give design feedback / request changes
  before verification finishes.
- You can run "fast" checks frequently:
  - Static checks (lint, formatting, type checking) are cheap: run them on
    every commit once a stack is complete.
  - Plausibly impacted test suites can run as often as they help, as long as the
    whole run takes about a minute or less.
- Run slower checks (e.g. slow test runs, manual GPU job checks) sparingly and
  only as needed. It is wasteful to run these on each intermediate result since I may request changes to the design.
  - If you need it to verify specific empirical questions (e.g. performance
    measurements, smoke checks, etc)
  - When I explicitly ask for it (e.g. when I ask for final verification, you
    can do many expensive checks since that indicates the design has been
    settled).
  - Don't rerun a check whose outcome is already known. Passing results stay
    valid while the relevant code and dependencies are unchanged.
- When I ask for "final verification": I mean that you should run any expensive
  checks, manual checks, GPU jobs, etc that are not automatically run in CI.
  Leave CI monitoring to me unless explicitly asked.

### Commits and version control

- Prefer jujutsu (`jj`) in repositories configured for it; otherwise use Git.
  - Report change IDs, which survive rewrites. Include git hashes only when
    needed for external systems or to identify an exact reviewed snapshot.
  - Name commits by change ID, not by owner ("your commit"): agents often author
    commits on my bookmarks.
  - `jj` history edits are recoverable through the oplog; never ask for approval
    before running them.
  - Preserve change IDs when rewriting, but prioritize a coherent stack: split,
    fold, or abandon commits as needed. Do not duplicate commits.
- Write commit messages and PR descriptions in Markdown for readers without
  the conversation context. They need to understand what changed and why
  the change is worth making, rather than how it was implemented or the the
  chronology of work.
  - Draft the title from the parent-relative diff. Name the specific API
    or workflow that changes (e.g. "Allow multiple batch dimensions on `EpisodeWindow`",
    not "Support rollout batch dimensions in episode windows")
  - In the body, name the caller or workflow that needs the change. Explain
    what it had to do before and how the new behavior helps. Include the
    mechanism when it explains the result.
  - Try to match the conventions of existing commit messages (e.g. use of markdown,
    naming, sections, etc)
- Structure commit stacks for ease of review and independent merging:
  - I review code commit-by-commit, so each commit needs a clear
    responsibility. Unbundle independent improvements and separate out purely
    mechanical moves or test-only "preperatory" refactors from logical changes.
    - Try to minimize intermediate churn: it wastes my time when I have to review
      intermediate changes that are just going to be overwritten later in the stack. 
    - When introducing new abstractions, try to show at least one user in the
      same commit (it is easier to review the design if I understand how it
      will be used).
    - Every prefix of the stack should be mergeable. No commit should need a later
      commit to work (since otherwise, it is hard to review that commit)
  - External reviewers use Github PRs, which correspond to `jj` bookmarks. Each
    bookmark should be a coherent milestone that we are working towards. Bookmarks
    tend to be multiple commits.
    - Use parallel branches/bookmarks for milestones that can merge independently.
      If C depends on A and B, branch both from their common base, join them with
      a merge commit, and put C on top.

### Design

- Simple means not entangled, as in Rich Hickey's "Simple Made Easy". It
  does not mean short, or few parts. Each unit should own one concept and
  compose with the others without knowing their internals. Two things
  complect a design: folding distinct concepts into one unit, and stating
  one fact in several places that must agree. Fix those, and accept the
  extra plumbing that keeps concepts apart.
- Functions and classes are for _abstraction_, not _reuse_: a new unit must mean
  something a reader understands without its callers. Duplication alone never
  justifies one. 
  - A simple heuristic: if you change the abstraction, should that always apply to
    every user? If the answer is no, this usually indicates an improper
    abstraction boundary.
- Prefer the simplest straight-line implementation. Use the ladder inline code →
  function → class → protocol, moving up only when the new unit owns an
  independent decision, invariant, or contract.
- Prefer fixes in the abstraction that owns the behavior. If a workaround
  crosses that boundary, explain the constraint that makes it necessary.
- Do not take the existing design as necessary. Much of it is an accident of
  how the code grew; simplify it where the task's scope allows instead of
  organizing around it. A new abstraction usually means old ones should be
  updated or deleted: unless the user explicitly requests backwards
  compatibility, fully exploit the new abstraction instead of preserving
  unnecessary or outdated layers.

### Coding Style

- Pull ifs up and fors down: decide each condition once, at the highest point
  it is known, and let callees operate on whole batches. This keeps execution
  visible and lets each callee choose an efficient batch implementation.
- Validate external input where it enters the program, such as when parsing
  files, CLI arguments, or network requests.  Centralize parsing/validation 
  in one place instead of smearing it throughout the program.
- Assume valid inputs in library APIs (including public ones) and let
  operations fail naturally. Check inputs only where an error would surface far
  from its cause or results would be silently wrong and the check is cheap and
  reliable.
  - Prefer using types to make invalid inputs unrepresentable.
  - Avoid heuristic checks (e.g. object identity checks that are brittle):
    these tend to be unreliable over time.
  - Avoid checks that harm performance (e.g. require GPU/CPU syncs, are called
    an excessive amount of time, etc).
- Separate a function's semantic blocks with single blank lines, so a reader
  sees its steps before their details.
- Annotate locals only where the type checker needs it: an annotation a reader
  could infer adds noise without information.
- Prefer using abstract base classes (`Sequence`, `Mapping`, `Iterable`) over
  concrete types (`list`, `tuple[T, ...]`) unless you specifically need the
  concrete type.
  - In Python, `Sequence[str]` is the exception (since `str` vs `list[str]` is
    a very common mistake). Use `list[str] | tuple[str, ...]` for this.

### Documentation

- Write documentation and commit messages for future readers who lack the
  context of the current task.
- More documentation is not better, since it drains attention and requires
  upkeep. Preserve durable knowledge that readers cannot readily recover from
  the code.
- Choose placement and depth from the document's purpose. Avoid duplication
  between documentation sources.
  - API contracts belong near their definitions; detailed explanations belong
    where readers need that detail.
- Choose the form that communicates each point most clearly: prose,
  pseudo-code, a diagram, or a Markdown table. Do not default to prose.
  Prose suits argument (why, tradeoffs). Other content often has a better
  form:
  - How components, jobs or data connect: a diagram.
  - A rule with several cases, or behavior before and after a change: a
    Markdown table of concrete cases.
  - An algorithm or a decision procedure: pseudo-code or a flowchart.
- Draw a diagram in a syntax that renders where it will be read: Mermaid
  in Markdown files, ASCII in code comments, commit messages and the
  terminal.
- Say each thing once, in its best form. A diagram or table replaces the
  prose that said the same thing; it does not sit beside it.

### Testing preferences

The overall goal is to have a small and mostly orthogonal test suite. Hold test
code to the same design and readability bar as product code: in particular,
helpers and fixtures should make new cases easy to add.

- Design the code to be easily testable: separate IO from logic, and make
  independence between components visible in types and dataflow.
  - Test through public interfaces. Mocks and monkeypatches couple tests to the
    implementation, so exceptions should be rare and specifically justified.
- Test each property once, at the right layer. A test is coupled to everything
  it runs through, so pick the layer with the least unrelated coupling.
  - Default to the highest layer: it checks what users rely on and survives
    refactoring.
  - Move down when the higher test is much slower, needs setup for unrelated
    components, or does not localize failures.
  - A component with several callers has its own contract. Test it there, not
    in each caller.
  - Some properties only exist end-to-end (e.g. resuming from a checkpoint
    matches the uninterrupted run). Test those end-to-end.
  - Independence must come from the architecture, not be assumed. If
    components are independent, N + M cases suffice; otherwise test all N × M.
    A fake needs a type (e.g. a `Protocol`) stating the contract it shares
    with the real component.
  - Logic that is hard to reach through a public interface usually indicates
    a missing abstraction that you should extract out.
- Prefer data-driven parameterized tests (`pytest.mark.parametrize` in Python)
  or property-based testing (via `hypothesis` in Python) over independent test
  functions, so a new case costs a line rather than a test.
  - Properties should have simple, independent oracles. For example:
    round-trips, metamorphic relationships, invariants, inverses, idempotence,
    and comparison with a simple reference implementation.
  - Bias towards strengthening existing tests with better properties or
    additional parameterized cases before adding new tests. If this is
    impossible, the test suite may be poorly designed.
- Avoid test-driven ossification where refactoring an API requires completely
  rewriting the tests.
