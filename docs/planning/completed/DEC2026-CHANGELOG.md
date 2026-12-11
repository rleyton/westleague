# Task Plan: Changelog

## Overview

Create a `CHANGELOG.md` at the repository root that presents a high-level summary of the changes to the repository over time, from the initial commit (2022-11-18) to the present (2026-12-11). The format follows the Keep a Changelog conventions (<https://keepachangelog.com/en/1.1.0/>), applied at high level — individual bug-fix commits and per-event data corrections are collapsed into summary lines, not listed one by one.

## Requirements

### As Provided
- "I'd like to create a changelog file, which presents a high level summary of the changes to the repository over time."
- "Use a planning skill to draw up a plan to do this."
- "Use the current branch." (`tidy/dec2026-make-clean`)
- "DO NOT COMMIT ANYTHING."

### As Understood
- A single new file, `CHANGELOG.md`, at the repository root (the standard Keep a Changelog location).
- Full history is covered (2022 through 2026), at high level — not an exhaustive commit dump.
- Keep a Changelog style: an `## [Unreleased]` section plus dated sections, each using the standard subsection headings (`Added` / `Changed` / `Fixed` / `Removed`, only where applicable).
- The project has no tags or releases (confirmed: `git tag` is empty), so sections are dated eras/periods rather than version numbers. Section dates should reflect the period each body of work landed.
- Work happens on the current branch `tidy/dec2026-make-clean`; nothing is committed, staged or pushed.
- This planning document lives in `docs/planning/` per AGENTS.md convention, and both files are left as uncommitted changes.

### Assumptions and Decisions
- **Format: Keep a Changelog.** Chosen by the user (over a season-based narrative and a monthly timeline).
- **Coverage: full history, high level.** Chosen by the user.
- **Granularity: one section per era**, derived from the git history's natural phases (season build-outs and engineering rounds), not one section per month or per PR. Candidate eras to be confirmed during research:
  - 2022-11 — Initial tooling and first event (2022-23 season)
  - 2023-01 – 2023-04 — 2022-23 season rounds and fixes
  - 2023-09 – 2023-12 — 2023-24 season
  - 2024-01 – 2024-03 — 2024 events
  - 2024-12 – 2025-01 — 2024-25 season
  - 2026-01 — 2025-26 season / early 2026 work (to confirm)
  - 2026-10 – 2026-12 — Excel-ingestion migration, 2026-27 season, toolchain modernisation (uv, Python 3.14, pandas 2.3, ruff/ty gates), docs/glossary work
- **No version numbers invented.** Sections use dates (e.g. `## [2026-12]`), since the project does not tag releases.
- **High level means outcomes, not diffs.** E.g. "Replaced Google Sheets ingestion with a local Excel processor" — not a list of 40 commits. Per-event data corrections roll up into lines such as "results corrections for the N events processed this season".
- The changelog must be backed by the git history — every claim traceable to `git log` output. Do not invent dates or changes.
- British English throughout the changelog and this document.

## Phases of Work

### Phase 1: Research the history
- [x] Build the era map from `git log --date=short`: commit counts per month, merge-PR titles per era, and the README season archive files (`README.md`, `README.2022-23.md` … `README.2025-26.md`) for season boundaries and event context.
- [x] Extract the significant engineering milestones per era (e.g. Google Sheets → local Excel ingestion, `make` entry point, uv/Python 3.14/pandas 2.3 migration, ruff + ty gates, PDF determinism work, glossary/domain conventions).
- [x] Note user-facing/operational changes per season (new season tooling, age-group changes for 2026-27, race type changes) vs. internal-only maintenance.
- [x] Identify ambiguities and resolve them from the log (e.g. the 2022-23 season: Event #1 Strathaven Nov 2022, Event #2 Kilmarnock Jan 2023, Event #3 Bellahouston Feb 2023; the `2026-01` work is the test-infrastructure push plus the 2025-26 Strathaven event).

### Phase 2: Draft CHANGELOG.md
- [x] Create `CHANGELOG.md` at the repository root with a Keep a Changelog header, a note that the project does not tag releases and sections are dated eras, and an `## [Unreleased]` section (kept minimal — the uncommitted branch work is not listed, as it is not part of any release or history).
- [x] Write one dated section per era (eight eras, 2022-11 through 2026-12), newest first, using `Added` / `Changed` / `Fixed` / `Removed` subsections only where each applies.
- [x] Keep each line outcome-focused and high level; per-event corrections collapsed into single summarising bullets per season.
- [x] Cross-check every bullet against the git log as written; British English; consistent era labels.

### Phase 3: Verify
- [x] Re-read the changelog against `git log` era by era — no invented changes, no missing headline milestones, dates correct.
- [x] Check internal consistency (section order, heading levels, markdown renders).
- [x] Confirm no other files were modified (the branch already carries pre-existing staged/unstaged changes from other work — these were left untouched; note `make clean` was deliberately excluded as it is uncommitted work on this branch).
- [x] Confirm nothing was committed: `git status` shows `CHANGELOG.md` and `docs/planning/completed/DEC2026-CHANGELOG.md` as untracked additions only.

### Phase 4: Wrap up
- [x] Update this plan's Progress Tracking section; note any decisions taken during drafting.
- [x] Report summary of the changelog structure and where judgement calls were made. Do not commit.

## Progress Tracking

**Current Phase:** Complete
**Status:** Completed
**Last Updated:** 2026-12-11

### Decisions taken during drafting
- Era sections use bracketed era labels (e.g. `[2026-10 – 2026-11]`) rather than versions, since the project has no tags or releases.
- `[Unreleased]` is kept minimal; this branch's uncommitted changes (e.g. `make clean`) are deliberately excluded because they are not part of any release or the git history.
- A single `[Unreleased]: .../commits/main` reference link is included; per-era sections carry no links because there are no tags to link to.
- The changelog covers committed history only (`main`); the staged rename of `docs/CI-AUTOMATED-RESULTS.md` and other working-tree changes on this branch are not changelog material.
- Follow-up (same day, uncommitted): AGENTS.md gained a `## Changelog` section requiring the changelog to be updated in the same change as user-/maintainer-visible work, and a corresponding `[Unreleased]` entry was added. A fresh `## [Unreleased]` is left in place for future work.

## Notes
- The current branch (`tidy/dec2026-make-clean`) contains pre-existing uncommitted changes (staged rename of `docs/CI-AUTOMATED-RESULTS.md`, modified docs/Makefile/.vscode files, untracked planning docs and `tools/src/utils_logging.py`). These are not part of this task and must not be touched, staged or committed.
- Planning document location and naming follow AGENTS.md (`docs/planning/`, month/year prefix) rather than the repo root.
- `git tag` is empty; there are no releases. Keep a Changelog's "versions" are therefore expressed as dated era sections, which is a deliberate, documented deviation from the letter of the format, not an oversight.
- ~500 commits across 2022-11 to 2026-12, 70 merged PRs, Conventional-Commit-style prefixes used mainly in recent work (2026).

## Completion Criteria
- [x] `CHANGELOG.md` exists at the repository root, in Keep a Changelog style, covering 2022 through present at high level
- [x] Every entry traceable to the git history
- [x] British English throughout
- [x] No files committed; branch `tidy/dec2026-make-clean` otherwise untouched
- [x] This plan updated to reflect completed status
