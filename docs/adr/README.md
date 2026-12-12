# Architecture Decision Records

Conventions for this directory (referenced by [docs/agents/domain.md](../agents/domain.md)):

- One file per decision: `NNNN-short-slug.md`, numbered from `0001`, never
  renumbered.
- Each ADR carries a `Status:` line (`proposed` / `accepted` / `superseded by
  NNNN`) near the top, and records the context, the decision, and the
  consequences.
- ADRs are written when a decision is actually made and is worth outliving
  the conversation that made it — not proactively, and never retroactively
  invented for decisions already baked into the code.
- ADRs are append-only: supersede with a new ADR rather than rewriting
  history.

No ADRs have been recorded yet; the directory exists so the convention (and
the agent workflow that reads it) has a home.
