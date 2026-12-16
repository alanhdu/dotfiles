---
name: design-doc
description:
  Write or revise a design document for a change before it is implemented, in
  the user's format (motivation, RFC 2119 requirements, design, competitive
  alternatives). Use when the user asks for a design doc.
---

# Design doc

A design doc exists so the user can decide what to build. Argue the design, not
whether the project is worth doing. Exploring, choosing, and justifying are
your work: show enough of the design space that the user understands the
choices in it, then be opinionated about which option is best and why (and what
would change your mind).

Start each new design doc from [TEMPLATE.md](TEMPLATE.md).
Preserve the template's headings and their order when drafting or revising.
Omit a heading only when the template or the user explicitly allows it.
Scale the amount of prose to the decision.

## What the reader needs

The problems and requirements are the user's. Everything after them is
argued from them, so a problem whose meaning has drifted, or a requirement
the user never asked for, sends the whole design in the wrong direction
and costs a full rewrite to undo. Keep the user's meaning when you write
theirs down. When you think one is missing or should change, settle that
with them in chat first, before designing.

- **Why change anything.** How the code works today, what is wrong with it, and
  what that costs, grounded in the real code and use cases. A design can only
  be judged against its problems, so the motivation is the last place to cut.
  - State the problem the design exists to solve. Report anything else you
    notice in the code in the chat, and keep it out of the document.
  - Assume the reader has not read this part of the code. Introduce each
    existing class or function by what it does. Show the parts of its
    current signature needed to understand the problem.
- **What must hold.** Requirements separate what is needed from what merely
  exists. RFC 2119 keywords in upper case (MUST, SHOULD, MAY) force that
  distinction: which constraints are fixed, and which are preferences the
  design may trade away.
  - Do not infer requirements from existing code. Distinguish between
    what callers can do (capabilities) and how they do it (interfaces).
    - Interfaces can change freely as long as existing behavior remains
      achievable. Show how callers migrate with a before/after example.
      Weigh the cost of migration against the benefit of a simpler design.
    - Existing behavior is also negotiable. Actively look for
      simplifications that become possible if we change or remove
      capabilities. Explain what we would lose and what becomes simpler.
      Get the user's agreement before adopting such a change. Never
      infer that an existing capability is expendable from its age,
      apparent lack of use, or the complexity of preserving it.
- **What the interfaces are, and why each exists.** The user evaluates a design
  at its interfaces. For each new or changed one, give:
  - **Its justification.** Which problem or requirement it answers, what a
    caller cannot do without it, and why nothing simpler or already existing
    does the job. Cut anything that has no such answer. Before adding an
    interface, look for an existing one to reuse, change or delete, and name
    what you looked at.
  - **Its concrete form.** Give full typed signatures for new interfaces.
    For existing interfaces, show what changes, including relevant types,
    data shapes and calling examples. Include unchanged arguments only
    when they affect the decision.
  - **Its room for named future work.** Future work the user names should need
    only additions, not rework. Say what each would add, and add nothing for it
    now.
  - **Its fit with the whole codebase.** A concept should have one
    representation everywhere it appears, not only in the files the task
    touches.
- **What else was possible.** Alternatives expose the tensions in the design
  space, and give the user somewhere to go if they weigh the tradeoffs
  differently than you do. So each must be a choice someone could reasonably
  make: no strawmen, no variants that differ in a minor detail, and nothing
  another option beats on every count. Give each enough substance to be
  chosen: how it works and how it fares against each problem. Recommend one,
  and say why and at what risk.
  - A **Rejected** list follows the competitive alternatives: one or two lines
    each, saying what the option is and the fact that rules it out. It holds
    only options the reader would otherwise ask about: an earlier
    recommendation of this document, something the user suggested, or what
    others do that does not apply here (upstream documentation, common
    libraries). Nothing else belongs in it; it is not a place for options
    nobody would propose.
  - When you change the recommendation, the old one becomes a competitive
    alternative or a rejected option. It never just disappears. A second
    change of the same recommendation means a fact is unknown: name it and
    settle it in the code before proposing again.
  - When the user names a direction, work that one out in full first: they
    asked because they could not yet see its details, and a draft that
    recommends something else leaves their question unanswered. Recommend
    against it only on evidence you measured, and say so up front.
- When the end state is too large to land at once, describe intermediate
  milestones we can aim for that implement part (but not the whole) of the
  design to deliver value incrementally. A milestone is a part of this design
  that merges by itself; measurements, gates and future applications are not.

## Principles

- The user often reads the design doc days later, when the code, doc history,
  and conversation are out of context. Ensure the design doc makes sense
  stand-alone.
- Write the design, not the implementation. A competent agent will implement
  it with the code in front of them and will know more than you do now, so
  prescribing how to write it constrains them with guesses that go stale
  within days.
  - In the design: the interfaces the user controls (signatures, data shapes,
    which component owns which state or decision), the behavior a caller can
    observe, and constraints the code does not show. A new function other
    components call is such an interface even when it is not public API.
  - Not in the design: how it is tested or verified, what it logs, private
    helpers, and lists of files, call sites or lines to change. A guarantee
    the design must keep (cached scores differ from uncached ones only by
    floating-point rounding) is a requirement and stays; how it is tested
    does not.
  - Error behavior belongs only when a caller would design around it. State
    it as one line of behavior and follow the coding guidance.
- The user iterates on these documents over many turns. Report what changed in
  chat instead of pasting the document.
  - The document is one argument: these problems, therefore these changes.
    A changed decision should reach everything that relied on the old one,
    from the problem that motivated it down to a signature or a table cell.
    After a revision the document should read as if written in one pass
    for the current decision.
  - Passages the change does not affect should stay as they were, so the
    user's acceptance of them is not invalidated.
- Use the codebase's vocabulary, one noun per concept, and define each in the
  glossary: every new term is something the reader must learn before they can
  assess the idea. Avoid extremely generic words like "row" or "table" that
  cause confusion because of how ambiguous they are. Call a component only by
  its own name: never explain it as another component or by a role metaphor,
  because the reader takes every noun literally.
  - An inherited document is not exempt. On the first pass, list its terms that
    depart from the glossary and replace them everywhere.
- Split open questions by who can answer them. Empirical ones (how does X
  work, how fast is Y, what is the prior art) are yours: settle them before
  recommending to avoid wasting the user's time. Questions of values,
  priorities, and tradeoffs are the user's: surface them (in the chat) instead
  of guessing, and clarify an ambiguous request before designing around one
  reading of it. Ask only questions whose answer changes this design; how its
  consumers adapt is their business.
  - Every number and every "unclear" in the document is either measured or
    stated as unknowable with the reason. If a job of under an hour would
    settle it, run the job before handing the document over. Skip only
    measurements whose result would change nothing in the document.
- Work from the merged code and what the user gives you. Do not read their other
  design documents for content: some are stale, and some were deliberately
  abandoned or never implemented. Do not describe their in-progress
  implementation either: it changes as they iterate, so the document would be
  wrong within hours.