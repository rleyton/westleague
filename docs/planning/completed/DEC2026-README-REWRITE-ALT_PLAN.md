# Alternative plan: README rewrite, tools/README rewrite and documentation health pass

> **Archived 2026-12-12 — superseded.** This plan was merged into
> `DEC2026-README-REWRITE_PLAN.md` (same directory) and executed from there;
> the statuses below describe the plan as first written, before the owner
> decisions and the merge. Its author's investigation findings (the CI
> renderer contract, the Liquid-hazard grep, the standings-index and stray
> workbook checks) were adopted.

**Round:** December 2026
**Status:** Proposed — awaiting owner decisions (see "Open questions"). Companion/alternative to `DEC2026-README-REWRITE_PLAN.md`; the owner should pick one (or a merge) before any execution begins.
**Author:** separate working stream (produced read-only against the repo on 2026-12-12; no other files were read beyond these docs — see Notes).
**Scope:** Rewrite `README.md` and `tools/README.md`; add `docs/RESULTS-EXPLAINED.md` and `docs/USING-AI-TOOLING.md`; audit the wider documentation and record recommendations.

## Overview

The repository serves two purposes at once: it is the public face of the
results site (GitHub Pages serves `README.md` at the site root) and the
working front door for everyone who processes or maintains the pipeline. The
current `README.md` serves audience 2 first, buries audience 1's results and
standings, and devotes roughly 40% of its length to developer-facing material.
`tools/README.md` carries stale self-criticism sections. This plan restructures
both documents around the audiences below, adds a human-facing AI-tooling
document, and records a documentation health audit with recommendations.

## Requirements

### As provided (owner's brief)

- Present a plan to rewrite `tools/README.md` and `README.md`.
- Audiences, in rough order of importance:
  1. A parent or participant wishing to review results of events (needs quick and easy access to latest results and league standings; archive of secondary importance)
  2. A club looking to submit results (just needs signposting to process), or see their standings
  3. Somebody looking to understand how the results processing works (so they understand the general flow)
  4. Somebody looking to help process results with the processing system (may be familiar with GitHub)
  5. Somebody looking to make changes to the system (should be familiar with GitHub)
- Add a "using-AI-tooling" document as part of the wider documentation.
- Check that the documentation in the project is in a good place, or present recommendations.
- Keep work separate from the other agent currently working in the directory.

### As understood

- `README.md` is a public-facing page first (GitHub Pages serves it via
  Jekyll); it must lead with results access and league standings, not code.
- `tools/README.md` is for audiences 4 and 5 — processors and code
  contributors; it should be a tool reference, not a duplicate of
  `docs/PROCESSING-A-NEW-EVENT.md` (the step-by-step guide).
- "Using-AI-tooling" is for humans who work *alongside* AI coding agents in
  this repo: where the agent rules live, what agents may and may not do, and
  how to review and verify agent work.
- The rewrite must not break the CI `Generate results` workflow, which
  maintains the mechanical lines of the README event blocks idempotently
  (see `tools/readme-event-block.py` and `tools/src/readme_block.py`).
- All content in British English; planning docs live in `docs/planning/` and
  move to `docs/planning/completed/` when done.

## Verified facts from investigation (2026-12-12)

- Committed `.md` files are currently clean of Jekyll Liquid hazards (a
  `git grep` for double-brace, tag-pair and dollar-brace digraphs returns
  nothing). The only in-repo occurrences were in the (then-untracked)
  companion plan file and in the git-ignored `reference/wordpress/` mirror.
- `tools/src/readme_block.py` locates the `### <season>` section and the
  `#### Event #N` blocks in `README.md`, regenerates the mechanical lines
  (processed stamp, missing-teams link, attendance, volunteers, data-variations
  links, title line) deterministically, and carries owner-written prose
  through verbatim. The `### 2026-27` / `#### Event #N` headings and the
  `* Data variations: [CSV](…` marker must survive any rewrite.
- `results/provisional/2026-27/teamStandings/html/index.html` exists and is
  committed; the README never links it.
- `.github/workflows/results.yml` calls `tools/readme-event-block.py` and
  adds `README.md` to the automated commit; PRs opened by the workflow are
  reviewed by a human before merge (merge = publish via Pages).
- No file named or containing "using-AI-tooling" exists anywhere in the repo.
- `docs/DEVELOPMENT.md`, `docs/PROCESSING-A-NEW-EVENT.md`, `docs/TESTING.md`,
  the platform guides and `CHANGELOG.md` are in good shape and should be
  treated as canonical, not rewritten.
- `docs/adr/` is referenced by `docs/agents/domain.md` but does not exist.
- `docs/planning/` holds three `DEC2026-WEB-UPLOAD-RESEARCH-*.md` files and
  `DEC2026-COVERAGE-PR-COMMENT.md` (explicitly "deferred — pending owner
  decision") alongside `completed/`.
- A stray untracked `2026-27 WDL Event 1 - Paisley.xlsx` sits in the repo
  root (matched by the `*.xlsx` ignore rule).
- `reference/wordpress/` (~500 MB) is a local, git-ignored WordPress mirror.

## Hard constraints

1. **Jekyll/Liquid:** no double-brace, tag-pair or dollar-brace digraphs in
   any committed `.md` file. Pages runs Liquid over every Markdown file
   (PR #75 hotfix).
2. **CI event-block contract:** keep `### 2026-27`, `#### Event #N` headings
   and the mechanical-line patterns exactly as the renderer matches them.
3. **Dual rendering context:** `README.md` renders both as the GitHub repo
   landing page and as the Pages site root. Audience-1 links (results,
   standings) should use absolute `https://results.westleague.org.uk/…` URLs;
   repo-internal navigation can use relative links.
4. **Determinism and ownership:** no generated files are hand-edited; the
   rewrite is documentation-only.
5. **House rules:** branch off `main` (never commit to `main`), `uv run
   pytest` before commit, `make lint` and `make typecheck` green, CHANGELOG
   `## [Unreleased]` entry in the same change, British English.
6. **Single source of truth:** the pipeline steps are currently documented in
   four places (AGENTS.md, DEVELOPMENT.md, PROCESSING-A-NEW-EVENT.md,
   tools/README.md). This round nominates canonical homes and makes the rest
   signposts.

## Audience → destination map

| # | Audience | Lands on | Content |
|---|---|---|---|
| 1 | Parent / participant | `README.md` (Pages root) | Latest results + standings above the fold; archive pointer |
| 2 | Club (submit / standings) | `README.md` signpost | One clear link to westleague.org.uk submission page + standings link |
| 3 | Flow-understander | `docs/RESULTS-EXPLAINED.md` (new) | Five-minute read: workbook + submissions → merge → points → published |
| 4 | Results helper | `docs/PROCESSING-A-NEW-EVENT.md` + `tools/README.md` | Guide (exists) + tool reference |
| 5 | Contributor | `docs/DEVELOPMENT.md` + `AGENTS.md` + `GLOSSARY.md` + `docs/USING-AI-TOOLING.md` (new) | Dev guide, agent contract, domain language, AI-tooling guide |

Rule: each page has one primary audience; everything else is a link out, one
line deep.

## Phase 0 — Owner decisions (blocking)

1. **Destination for the README's "Results explainer" material** (filename
   grammar) and "Results processing, technical notes" (publishing/CI): move to
   `docs/RESULTS-EXPLAINED.md` and a one-line pointer, keeping the README lean.
   (Recommended: yes.)
2. **Standings prominence:** add a "League standings" block to the README
   linking `https://results.westleague.org.uk/results/provisional/2026-27/teamStandings/html/index.html`
   with the provisional caveat. (Recommended: yes — the link is currently
   absent everywhere in the README.)
3. **using-AI-tooling name and location:** `docs/USING-AI-TOOLING.md`
   (recommended) vs root-level file vs section inside AGENTS.md.
4. **`tools/README.md` example transcript:** keep a trimmed version (it
   teaches INFO/WARNING/ERROR better than prose) vs move it into
   DEVELOPMENT.md and keep the tools page as a pure reference.
5. **Planning-folder disposition:** move the three `DEC2026-WEB-UPLOAD-RESEARCH-*.md`
   files to `completed/` (work landed) and leave `DEC2026-COVERAGE-PR-COMMENT.md`
   in place with a one-line status note — or leave all four. Owner call.
6. **Stray root workbook** `2026-27 WDL Event 1 - Paisley.xlsx`: relocate to
   `data/2026-27/1/club-submissions/` or delete. Owner call; do not act alone.
7. **Two plans, one repo:** adopt this plan, the companion plan, or a merge.
   The loser is archived to `completed/` or discarded. Decide before execution.

## Phase 1 — Rewrite `README.md` (audiences 1 and 2, gateway to 3–5)

Target structure, in order:

```text
# West District XC League — Results        (one line: what this repository is)

## Latest results                        ← audience 1, above the fold
  ### 2026-27 — CI-maintained event blocks, headings preserved exactly
  (optional one-line pointer: "All results: <results index URL>")

## League standings                      ← audience 1 and 2 (new)
  Absolute link to teamStandings/html/index.html
  "Provisional until all club submissions are received"

## Submitting results                    ← audience 2
  Teams/clubs → https://westleague.org.uk/results/submission/
  "Where do we stand?" → standings link; queries → contact@westleague.org.uk

## How results work                      ← audience 3, ~5 lines
  event.xlsx + club submissions → merge + adjustments → points → published
  Link to docs/RESULTS-EXPLAINED.md and the league website points page

## Previous seasons                      ← unchanged pointer to PREVIOUS_SEASONS.md

## Want to help?                         ← audiences 4 and 5
  Process an event → docs/PROCESSING-A-NEW-EVENT.md
  Change the tooling → docs/DEVELOPMENT.md (+ docs/USING-AI-TOOLING.md)

## Reference data / See also             ← kept, compressed
```

Tasks:

- [ ] Remove the `## Results explainer` filename grammar (moves to Phase 3 doc)
- [ ] Remove/compress `### Results processing, technical notes` and the
      GitHub Pages publishing notes — replace with a two-line pointer to
      `docs/DEVELOPMENT.md` (it duplicates that guide)
- [ ] Insert the standings block (absolute URL) with the provisional caveat
- [ ] Keep the 2026-27 event blocks byte-compatible with the CI renderer
      (verify per Phase 6)
- [ ] Verify every link resolves on GitHub blob view and on the Pages site
- [ ] Keep `PREVIOUS_SEASONS.md` pointer intact

## Phase 2 — Rewrite `tools/README.md` (audiences 4 and 5)

Target structure:

```text
# Tools                       2 lines: what this is; guide → PROCESSING-A-NEW-EVENT.md;
                              code → DEVELOPMENT.md
## The tools (table)          one row per entry point: event-to-csv, club-submissions-to-csv,
                              process-results, team-results, fetch-submissions, readme-event-block
                              — reads / writes / when to run
## Running the pipeline       make; the four commands; .env pointer; uv prerequisite
## Reading the output         trimmed annotated transcript; INFO vs WARNING vs ERROR;
                              LOG_LEVEL=DEBUG (kept per Phase 0.4 decision)
## Automated in CI            one short paragraph → .github/workflows/results.yml +
                              ci-control.toml + the plan link; no duplication
```

Tasks:

- [ ] Delete `## Coding apologies/TODO` (history lives in git/CHANGELOG)
- [ ] Delete `## Still to do` — file the Datasette idea as a one-line issue in
      the local `.scratch/` tracker or drop it; do not keep it in the README
- [ ] Delete `## Outline intent`
- [ ] Tool table verified against `--help` output of each entry point
- [ ] Keep the publishing/CI paragraph to a pointer; details live in
      DEVELOPMENT.md

## Phase 3 — New `docs/RESULTS-EXPLAINED.md` (audience 3, plus 1–2 reference)

- [ ] The pipeline in five sentences + ASCII diagram (as DEVELOPMENT.md uses)
- [ ] What "provisional" means; who to contact for corrections
- [ ] Filename grammar moved from README (`RACE.AGECAT.GENDER.TYPE.results.FILETYPE`),
      including the 2026-27 age-group change note and the `A` gender code
- [ ] Points in one sentence + link to the league website points page
      (top N counters, lowest total wins; 4 for SENIOR/OVERALL)
- [ ] Standings section: age-category × gender, lowest total wins
- [ ] `missingTeamSubmissions` and `volunteers` explained
- [ ] Reciprocal links: README ↔ this doc; link from PROCESSING-A-NEW-EVENT.md

## Phase 4 — New `docs/USING-AI-TOOLING.md` (humans working with agents)

Author with the writing-for-agents discipline (short, instruction-shaped),
even though the audience is human. AGENTS.md stays the agent-facing contract;
this document is the human companion and must not contradict it.

Sections:

- [ ] Who this is for; which agents are in play; AGENTS.md is the authority for agents
- [ ] The golden rules a human must enforce when delegating: branch off `main`;
      `uv run pytest` before commit; ruff/ty gates; never `# noqa` to silence;
      never regenerate `ty-baseline.json` to absorb findings; never hand-edit
      `results/` or anything generated; determinism is a feature
- [ ] Repo-specific traps to brief an agent (and check in review): Jekyll
      Liquid hazards; `readme-event-block.py` event-block idempotency; sorted
      file listings; untracked `.env`; submissions tracked for 2026-27 only;
      CHANGELOG discipline; no commits to `main`
- [ ] How to review agent work: read the diff, not the prose; run the suite;
      `git diff --stat` must not show hand-edited generated files; check the
      CHANGELOG gained an entry if anything user-visible changed; merging the
      PR *is* the release — review accordingly
- [ ] What never to delegate silently: merging, `ci-control.toml`,
      `.gitignore` workbook exceptions, season archiving, `data/adjustments/`
      judgement calls
- [ ] When an agent goes wrong: revert, re-open, and if the failure mode is
      systemic, feed it back into AGENTS.md or GLOSSARY.md
- [ ] Cross-linked from DEVELOPMENT.md ("Where to next"), README.md (audience 5
      bullet) and AGENTS.md (one line)

## Phase 5 — Documentation health pass

Audit complete; each finding becomes "fix in this round" or "recommend/file".

| # | Finding | Recommendation |
|---|---|---|
| 1 | README layered wrong; explainer material dominates | Fixed by Phases 1 and 3 |
| 2 | tools/README.md stale; duplicates the PROCESSING guide | Fixed by Phase 2 |
| 3 | No `docs/adr/` though `docs/agents/domain.md` references it | Add `docs/adr/README.md` stub stating the convention (numbered files, status header); do not invent retroactive ADRs |
| 4 | Planning folder: research trio + COVERAGE-PR-COMMENT disposition | Owner decision (Phase 0.5) |
| 5 | Untracked `docs/planning/DEC2026-README-REWRITE_PLAN.md` (parallel work) | Owner arbitrates (Phase 0.7) |
| 6 | No documentation index | Extend DEVELOPMENT.md "Where to next" rather than add `docs/README.md` — one home per fact (recommended) |
| 7 | AGENTS.md is 256 lines and accreting | Out of scope; recommend a separate slimming round with owner sign-off (load-bearing file) |
| 8 | Stray root workbook (untracked) | Owner decision (Phase 0.6) |
| 9 | `reference/wordpress/` (~500 MB, git-ignored) | Leave as-is; optional one line in DEVELOPMENT.md; nothing to commit |
| 10 | No automated link checking | Optional: lychee (or similar) in CI for `*.md`; owner call — not required for this round |
| 11 | `README.2022-23…2025-26.md` archives | Leave untouched; spot-check PREVIOUS_SEASONS.md links resolve |
| 12 | `docs/agents/` and `GLOSSARY.md` | Healthy; no action |

Also: canonical-homes rule recorded explicitly in DEVELOPMENT.md — pipeline
steps live once in PROCESSING-A-NEW-EVENT.md; everything else signposts.

## Phase 6 — Verification and close-out

- [ ] The Liquid-digraph `git grep` (see Hard constraint 1) returns nothing
- [ ] Every internal link in changed files resolves (scripted sweep or
      documented manual checklist); note any links that only work on one of
      GitHub/Pages and justify
- [ ] `uv run python ./tools/readme-event-block.py --help` runs; a re-run
      leaves `README.md` unchanged (`git diff --exit-code README.md`)
- [ ] `uv run pytest`, `make lint`, `make typecheck` all green (docs-only,
      but the house rule holds)
- [ ] CHANGELOG `## [Unreleased]` entry (one high-level line)
- [ ] This plan moved to `docs/planning/completed/`; cross-references updated
- [ ] PR opened; **not merged by the author** — owner merges (README is the
      Pages homepage; the rendered result is part of review)

## Progress tracking

**Current phase:** Phase 0 — awaiting owner decisions
**Status:** Not started (plan only; no files changed)
**Last updated:** 2026-12-12

## Notes

- British English throughout (planning-document convention).
- This plan was written without modifying any existing file; the only file
  created is this document. The companion plan (`DEC2026-README-REWRITE_PLAN.md`,
  untracked at the time of writing) was read for context, not adopted.
- Deliberate differences from the companion plan, offered for comparison:
  dual-context (GitHub vs Pages) link strategy with absolute URLs for
  audience 1; the CI renderer idempotency re-check as an explicit gate in
  Phase 6; an explicit `docs/adr/` stub recommendation; an explicit
  reconciliation step for the two competing plans; using-AI-tooling scoped as
  the human companion to AGENTS.md rather than a superset; and a rule against
  adding a separate `docs/README.md` index in favour of extending
  DEVELOPMENT.md's "Where to next" table.
- Skills in play for execution: `planning-document` (this plan),
  `writing-for-agents` (Phase 4), `perfect-docs` lens for the Phase 5 audit
  (one home per fact; rigorous cross-links), `tdd` not applicable
  (documentation-only).
- The rewrite is documentation-only; the determinism guarantees of the
  pipeline are unaffected. Jekyll safety and event-block idempotency are the
  two traps that matter, both covered in Phase 6.

## Completion criteria

- [ ] Phase 0 decisions recorded (in this file or the decision log)
- [ ] `README.md` rewritten for audiences 1–3; standings linked; event blocks intact
- [ ] `tools/README.md` rewritten as a tool reference
- [ ] `docs/RESULTS-EXPLAINED.md` added; README filename grammar relocated
- [ ] `docs/USING-AI-TOOLING.md` added and cross-linked
- [ ] Phase 5 recommendations implemented or explicitly declined by owner
- [ ] Phase 6 verification green; CHANGELOG updated; this file in `completed/`
