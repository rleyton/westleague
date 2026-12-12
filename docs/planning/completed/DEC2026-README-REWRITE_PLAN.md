# Plan: README Rewrite + Documentation Health Pass

**Round:** December 2026
**Status:** Complete — implemented on branch `docs/dec2026-readme-rewrite`
**Scope:** Rewrite `README.md` and `tools/README.md`, add
`docs/RESULTS-EXPLAINED.md` and `docs/USING-AI-TOOLING.md`, and carry out the
documentation health pass.
**Merged with:** `DEC2026-README-REWRITE-ALT_PLAN.md` (a parallel agent's
plan, reviewed and reconciled 2026-12-12; that file is archived to
`completed/`).

## Overview

The repository serves two purposes at once: it is the public face of the
results site (GitHub Pages serves `README.md` at the site root) and the
working front door for everyone who processes or maintains the pipeline. The
current `README.md` serves audience 2 first, buries audience 1's results and
standings (standings are never linked at all), and devotes roughly 40% of its
length to developer-facing material. `tools/README.md` carries stale
self-criticism sections and duplicates steps documented elsewhere. This plan
restructures both documents around the audiences below, adds a human-facing
AI-tooling document, and completes a documentation health audit.

## Requirements

### As provided

- Present a plan to rewrite `tools/README.md` and `README.md`.
- Audiences, in rough order of importance:
  1. A parent or participant reviewing event results — needs quick, easy
     access to latest results and league standings; archive is secondary.
  2. A club looking to submit results — just needs signposting to the
     process, or to see their standings.
  3. Somebody wanting to understand how results processing works — the
     general flow.
  4. Somebody looking to help process results with the system (may be
     familiar with GitHub).
  5. Somebody looking to make changes to the system (should be familiar with
     GitHub).
- Add a "using-AI-tooling" document as part of the wider documentation.
- Check that the project documentation is in a good place, or present
  recommendations.

### Owner decisions (resolved 2026-12-12)

1. **README technical content:** move "Results explainer" (filename grammar)
   and "Results processing, technical notes" out of `README.md`: explainer
   material to a new `docs/RESULTS-EXPLAINED.md`; publishing/CI detail folds
   into `docs/DEVELOPMENT.md`. README keeps a short pointer.
2. **Standings prominence:** add a "League standings" section to `README.md`.
3. **AI-tooling doc:** `docs/USING-AI-TOOLING.md`.
4. **tools/README example transcript:** move to `docs/DEVELOPMENT.md`;
   tools/README.md becomes a pure reference.
5. **Planning research docs:** move the three `DEC2026-WEB-UPLOAD-RESEARCH-*`
   docs to `completed/` (this also makes DEC2026-WEB-UPLOAD_PLAN.md's
   "same directory" references accurate). `DEC2026-COVERAGE-PR-COMMENT.md`
   already carries a "deferred" status line — leave in place.
6. **AGENTS.md slimming:** deferred — separate round.
7. **Link style:** Markdown links throughout, relative for repo navigation —
   GitHub resolves them correctly both on the repo view and during Pages
   generation (owner decision; supersedes the ALT plan's absolute-URL
   recommendation). *Refined after review (2026-12-12):* links to the
   published `.html` pages (the league standings) are absolute
   `results.westleague.org.uk` URLs, so they render as pages on the GitHub
   blob view too — consistent with the CI-owned event-block title links,
   which must be absolute anyway.
8. **Two plans:** merged into this one; the ALT plan is archived.

## Hard constraints (verified 2026-12-12)

1. **CI event-block contract** — `tools/src/readme_block.py` (entry point
   `tools/readme-event-block.py`, called by `.github/workflows/results.yml`)
   requires:
   - an exact `### <season>` heading (eg. `### 2026-27`); the season section
     ends at the next `#`–`###` heading;
   - `#### Event #N` headings inside it;
   - mechanical lines matched by fixed patterns (`* Processed all team
     submissions…`, `* [See list of teams missing](`, `* Hosted by`,
     `* [Attendance: N](`, `* [Thanks to the volunteers](`,
     `* Data variations: [CSV](`);
   - a processed title line linking
     `https://results.westleague.org.uk/results/provisional/…` is carried
     over verbatim; owner-written prose is carried over verbatim;
   - `(Future event)` blocks are converted in place, consuming
     `* Provisionally <date>, <venue>, <town>: <host>` lines — keep that
     shape for future-event blocks.
   Everything outside the season section is free to change.
2. **Jekyll/Liquid:** no Liquid digraphs — double-brace pairs, tag pairs,
   or dollar-brace pairs — in any committed `.md` file (Pages runs Liquid
   over every Markdown file; PR #75 hotfix). Verified clean as of
   2026-12-12; re-verify after the rewrite with a `git grep` for those
   digraphs (describe them as words in docs — writing them literally is
   itself the hazard).
3. **Determination/ownership:** documentation-only round; no generated file
   is hand-edited. (Trap observed during this round: the pipeline scripts
   ignore `--help` and *run* — a probe re-run re-stamped every PDF footer.
   Restored with `git restore`. Guidance goes in the docs; a `--help` guard
   is filed as a follow-up issue, not fixed in this round.)
4. **House rules:** branch off `main`; `uv run pytest` before commit; ruff
   and ty green; CHANGELOG `## [Unreleased]` entry in the same change;
   British English; PR opened but **not merged by the author** — the README
   is the Pages homepage, so the rendered result is part of the review.

## Audience → document map

| # | Audience | Lands on | Content |
| --- | --- | --- | --- |
| 1 | Parent / participant | `README.md` (Pages root) | Latest results + standings above the fold; archive pointer |
| 2 | Club (submit / standings) | `README.md` signpost | One clear link to the submission page + standings link |
| 3 | Flow-understander | `docs/RESULTS-EXPLAINED.md` (new) | Five-minute read: workbook + submissions → merge → points → published |
| 4 | Results helper | `docs/PROCESSING-A-NEW-EVENT.md` + `tools/README.md` | Guide (exists, canonical) + tool reference |
| 5 | Contributor | `docs/DEVELOPMENT.md` + `AGENTS.md` + `GLOSSARY.md` + `docs/USING-AI-TOOLING.md` (new) | Dev guide, agent contract, domain language, AI-tooling guide |

Rule: each page has one primary audience; everything else is a link out.
Canonical homes: pipeline steps live in `docs/PROCESSING-A-NEW-EVENT.md`;
setup/code in `docs/DEVELOPMENT.md`; agent rules in `AGENTS.md`; domain
language in `GLOSSARY.md`. Everything else signposts.

## Phases of work

### Phase 0: Audit and owner decisions — DONE

- [x] CI renderer contract inspected (`tools/src/readme_block.py`).
- [x] Owner decisions recorded (above).
- [x] Jekyll-hazard grep clean; standings index confirmed to exist;
      stray root workbook confirmed byte-identical to the tracked
      `event.xlsx`.

### Phase 1: Rewrite `README.md` (public front door)

- [x] Title + one-line description.
- [x] **Latest results** — `### 2026-27` with the CI-maintained event blocks
      preserved (byte-compatible; verified by renderer re-run).
- [x] **Processing notes** — kept (Sunday processing, provisional caveat,
      contact).
- [x] **League standings** — link to
      `./results/provisional/2026-27/teamStandings/html/index.html` with the
      provisional caveat.
- [x] **Submitting results** — signpost to the league website + "where do we
      stand?" standings link.
- [x] **How results work** — ~5 lines, pointer to `docs/RESULTS-EXPLAINED.md`
      and the league website points page.
- [x] **Previous seasons** — `PREVIOUS_SEASONS.md` pointer (unchanged).
- [x] **Want to help?** — process an event → PROCESSING guide; change the
      tooling → DEVELOPMENT.md (+ USING-AI-TOOLING.md).
- [x] **Reference data / See also** — kept, compressed.
- [x] Markdown links throughout (owner decision 7, as refined: relative for
      repo navigation; absolute `results.westleague.org.uk` URLs for the
      published `.html` pages so they render on the GitHub blob view too).

### Phase 2: New `docs/RESULTS-EXPLAINED.md`

- [x] The pipeline in a few sentences + diagram (as DEVELOPMENT.md uses).
- [x] What "provisional" means; who to contact for corrections.
- [x] Filename grammar moved from README, including the 2026-27 age-group
      change note and the `A` gender code.
- [x] Result-file types explained (`missingTeamSubmissions`, `volunteers`,
      `agecat`/`team`/`event` results).
- [x] Points in one sentence + league website link; standings section.
- [x] Reciprocal links: README ↔ this doc; link from PROCESSING guide.

### Phase 3: Rewrite `tools/README.md` (pure tool reference)

- [x] Two-line intro + pointers (PROCESSING guide; DEVELOPMENT.md).
- [x] Tool table: every entry point — `event-to-csv.py`,
      `club-submissions-to-csv.py`, `process-results.py`, `team-results.py`,
      `fetch-submissions.py`, `readme-event-block.py` — reads / writes /
      when to run. Warn that the four pipeline scripts have no `--help` and
      run immediately (observed trap).
- [x] Running the pipeline: `make`; the four manual commands; `.env`
      pointer; uv prerequisite.
- [x] Automated in CI: short pointer paragraph (`results.yml`,
      `ci-control.toml`); no duplication.
- [x] Remove "Coding apologies/TODO", "Still to do" (Datasette idea filed as
      a `.scratch/` issue) and "Outline intent".

### Phase 4: New `docs/USING-AI-TOOLING.md`

Scoped as the **human companion** to AGENTS.md (which stays the authority
for agents; this doc must not contradict it). Author with
writing-for-agents discipline. Sections:

- [x] Who this is for; AGENTS.md is the authority for agents.
- [x] Golden rules a human must enforce when delegating: branch off `main`;
      `uv run pytest` before commit; ruff/ty gates; never `# noqa` to
      silence; never regenerate `ty-baseline.json` to absorb findings; never
      hand-edit generated files; determinism is a feature.
- [x] Repo-specific traps to brief an agent (and check in review): Jekyll
      Liquid hazards; event-block idempotency; sorted file listings; the
      `--help` probe trap (PDF footer re-stamp); untracked `.env`;
      submissions tracked for 2026-27 only; CHANGELOG discipline.
- [x] How to review agent work: read the diff, not the prose; run the suite;
      the CHANGELOG must gain an entry if anything user-visible changed;
      merging the PR *is* the release.
- [x] What never to delegate silently: merging, `ci-control.toml`,
      `.gitignore` workbook exceptions, season archiving,
      `data/adjustments/` judgement calls.
- [x] When an agent goes wrong: revert, re-open; feed systemic failure modes
      back into AGENTS.md or GLOSSARY.md.
- [x] Cross-linked from DEVELOPMENT.md and README.md.

### Phase 5: Documentation health pass

- [x] **DEVELOPMENT.md:** add the "Reading the pipeline output" section
      (transcript moved from tools/README.md); add a Publishing section
      (folded from README technical notes); extend "Where to next" with
      RESULTS-EXPLAINED.md and USING-AI-TOOLING.md; record the canonical-homes
      rule. No separate `docs/README.md` index (one home per fact).
- [x] **`docs/adr/README.md` stub** stating the convention (numbered files,
      status header); no retroactive ADRs.
- [x] Move the three `DEC2026-WEB-UPLOAD-RESEARCH-*` docs to `completed/`.
- [x] Delete the stray root `2026-27 WDL Event 1 - Paisley.xlsx` (verified
      byte-identical to the tracked `data/2026-27/1/club-submissions/event.xlsx`).
- [x] File follow-up issues in `.scratch/`: pipeline scripts ignore
      `--help` and run (guard suggestion); optional CI link-check (lychee).
- [x] `reference/wordpress/` (~500 MB, git-ignored): leave as-is; one line
      in DEVELOPMENT.md.
- [x] Spot-check PREVIOUS_SEASONS.md archive links resolve.
- [x] Update cross-references to moved content (DEVELOPMENT.md table row
      pointing at README "technical notes"; anything linking the research
      docs).
- [x] CHANGELOG entry under `## [Unreleased]`.

### Phase 6: Verification and close-out

- [x] The Liquid-digraph `git grep` (double-brace / tag-pair / dollar-brace
      sequences — see Hard constraint 2) returns nothing across committed
      `.md` files.
- [x] Renderer idempotency: `uv run python ./tools/readme-event-block.py
      --season 2026-27 --event 1 --processed-at "10pm, 3rd November"` reports
      "already up to date" and `git diff --exit-code README.md` passes.
- [x] Every internal link in changed files resolves (scripted sweep);
      relative links work on both GitHub and Pages by construction.
- [x] `uv run pytest`, `make lint`, `make typecheck` all green.
- [x] This plan moved to `docs/planning/completed/`; cross-references updated.
- [x] PR opened; owner merges.

## Progress tracking

**Current Phase:** Done
**Status:** Completed
**Last updated:** 2026-12-12

## Notes

- British English throughout.
- Skills in play: `planning-document` (this plan), `writing-for-agents`
  (Phase 4), `perfect-docs` lens for the health audit (one home per fact;
  rigorous cross-links).
- Reconciliation with the ALT plan: adopted its renderer-contract findings,
  explicit RESULTS-EXPLAINED phase, human-companion scoping of the AI doc,
  adr-stub recommendation, no-separate-index recommendation, health-table
  format, and the PR-not-merged-by-author rule. Rejected its absolute-URL
  link strategy (owner: relative Markdown links; GitHub manages resolution
  during Pages generation). Its Phase 0 questions are all resolved by the
  owner decisions above.

## Completion criteria

- [x] `README.md` rewritten for audiences 1–3; standings linked; event blocks
      byte-compatible with the CI renderer.
- [x] `docs/RESULTS-EXPLAINED.md` added; README explainer material relocated.
- [x] `tools/README.md` rewritten as a pure tool reference.
- [x] `docs/USING-AI-TOOLING.md` added and cross-linked.
- [x] Phase 5 health items done or filed as issues.
- [x] Phase 6 verification green; CHANGELOG updated; plan in `completed/`;
      PR opened for owner review.
