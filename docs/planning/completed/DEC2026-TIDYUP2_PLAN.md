# Task Plan: December 2026 Tidy-Up — Round 2 (the "Next" items)

## Overview

A follow-up plan for the **"Next"** section of `docs/planning/completed/DEC2026-TIDYUP.md` (round 1 —
the Must/Nice haves — is complete and merged via PR #64). This round covers
three pieces of work the owner listed as "Next", plus the owner's own action
item as context:

1. A **single entry point** for processing an event (eg. a `Makefile`) rather
   than running the four pipeline tools by hand.
2. **Identify options** for how GitHub CI can *control* and automatically
   generate ACTUAL RESULTS as submissions arrive — with a mechanism (eg. a
   control file) so only the intended years/events are processed automatically.
3. **Review `README.md` and the per-event/per-season summaries** for detail and
   accuracy, and add `AGENTS.md` notes on adding a new event block and on
   "archiving" the current season when 2027-28 starts.

This is a **planning** document. It does not write application code; the
implementation phases below are scoped for a later branch.

## Requirements

### As Provided (verbatim from `docs/planning/completed/DEC2026-TIDYUP.md`)

> Next:
> - Create a single-entry-point for processing an event (eg. Makefile?) rather
>   than the pipeline as now (ie. pipenv run python ....). should be easy!
> - Identify options for how to 'control' how the github CI runs and generates
>   ACTUAL RESULTS automatically (ie. on submission on a new-event results
>   branch). Perhaps a control file for years to automatically process (so
>   previous years/events aren't processed in this way)
> - Review the README.md and the per-event summary (see also README.2025-26.md,
>   README.2024-25.md). Ensure it is detailed and comprehensive. Add a note in
>   AGENTS.md for how to add a new block when a new event is added, and also how
>   to 'archive' the current season for when we start 2027-28.

> Owner to action:
> - event timing sheets from previous seasons, and relax the github rule so they
>   can be processed

### As Understood

1. **Single entry point.** Replace the four manual
   `pipenv run python ./tools/<tool>.py` commands with one command (eg.
   `make process` / `make all`) that runs the pipeline in order, driven by
   `.env`. The owner expects this to be simple.
2. **CI control (options only).** Investigate and recommend — *not necessarily
   implement* — how GitHub CI can automatically generate results when club
   submissions land, with a control mechanism (eg. a control file listing the
   years/events to auto-process) so previous seasons are never re-processed.
   The owner explicitly said "identify options"; building it is a separate
   decision.
3. **README review + AGENTS.md notes.** Make `README.md` and the per-season
   summaries detailed, comprehensive and *accurate*; add `AGENTS.md` guidance
   for (a) adding a new event block and (b) archiving the current season when
   2027-28 begins.

### Assumptions and Clarifications

- Item 2 is an **options/recommendation** deliverable; implementation is a
  later, separate owner decision.
- Item 2 has a hard prerequisite that round 1 only just satisfied: **reproducible
  output**. Automated CI results are only safe if regeneration is byte-identical
  — which was *not* reliably true until the tie-break fix (PR #65, see below).
- The owner's action item (previous-season timing sheets + relaxing the
  `.gitignore` rule) determines **which years** the item-2 control file could
  ever cover, so it is a dependency, not a parallel task.
- "on submission on a new-event results branch" suggests the workflow would
  generate results **on a branch** (and possibly open a PR) rather than commit
  straight to `main` — to be confirmed in the options work.

## Verified Current State (2026-12-10)

- **PR #64 merged** (`main` at `65ffb6b`). Its **merge CI failed** on the
  byte-identical regression test. Root cause: the team-results sort used
  pandas' **unstable quicksort with no tie-break**, so tied clubs came out in an
  arbitrary, environment-dependent order — the committed results were not
  reliably reproducible. **Fixed in PR #65** (branch
  `fix/team-results-tie-order`, CI green: 311 passed, 99.45%) with a
  **provisional club-number-ascending tie-break** at both sort sites
  (`adapter_points.py`, `adapter_team_results.py`) plus a `TestTieBreakOrder`
  integration test. The league publishes **no tie rule**, so this **needs
  proper review** — flagged in the code comments and in
  `docs/planning/completed/DEC2026-TIDYUP_PLAN.md` → "Follow-ups".
- **No `Makefile`/task runner** exists. The pipeline is four tools run in order
  (`event-to-csv` → `club-submissions-to-csv` → `process-results` →
  `team-results`), driven by `.env` (`PROCESS_YEAR`/`PROCESS_EVENT`).
- **CI** (`.github/workflows/test.yml`) runs **tests only** (unit + integration)
  on push/PR to `main`, uploads coverage to Codecov; it does **not** generate
  results.
- **Submission workbooks are tracked** (2026-27 only — narrow `.gitignore`
  exception; REVISIT when 2027-28 starts).
- **READMEs:** `README.md` carries the 2026-27 section (Event #1 done; #2/#3
  future) plus a results explainer; per-season files `README.2022-23.md` …
  `README.2025-26.md` and `PREVIOUS_SEASONS.md` index them.
- **README inconsistencies found while reviewing** (to fix/verify in Phase 3):
  - `README.md`: under 2026-27 Event #1, the volunteers "Attendance" link points
    at `results/provisional/2025-26/1/meta.json` — wrong season (copy-paste);
    should be 2026-27/1 or dropped (it duplicates the attendance link above).
  - `README.md`: "Attendance: TBC" for Event #1 — `meta.json` now holds the
    figure (358); can be filled in (or left TBC deliberately).
  - `PREVIOUS_SEASONS.md`: the "## 2025-26" entry's link text reads "…for the
    **2024-25** season" — copy-paste; should be 2025-26.
  - `README.2025-26.md`: "processed to … 6pm, **20th Jan 2025**" — for the
    2025-26 season this date looks wrong (Jan 2025 belongs to 2024-25); verify
    (likely 2026).
  - `README.2022-23.md`: "See main page for results … from **2023-24** season" —
    stale cross-reference (the main page now covers 2026-27).
  - `README.2023-24.md`: the "Future events" section still lists Event #3
    (Erskine) as future (it happened); "Known results issues" uses an `##`
    heading where the rest of the file uses `###`/`####` (inconsistent depth).

## Phases of Work

### Phase 0: Preconditions and branch

- [x] Merge **PR #65** (tie-break fix) and confirm `main` is green — this is the
      reproducibility prerequisite for item 2. (Merged as `3a62e80`; CI green.)
- [ ] (Owner) Provide the **previous-season event timing sheets** and relax the
      `.gitignore` rule so they can be processed (the owner action item). This
      decides which years the item-2 control file could cover. — **still
      outstanding; owner's call.**
- [x] Create a branch off the updated `main` for this round (the existing
      `tidy/dec2027-next` branch may be reused or recreated). (Recreated as
      `tidy/dec2027-entry-point`.)

### Phase 1: Single entry point for processing (Next item 1)

- [x] Decide the mechanism — **Makefile** (owner direction: a simple `make`
      entry point; no Python runner needed). Windows is covered by
      `docs/WINDOWS.md`: `make` is not built in there, but the four underlying
      commands work everywhere.
- [x] Implement the entry point so one command runs the four tools **in order**,
      reading `.env` (`PROCESS_YEAR`/`PROCESS_EVENT`); fail clearly if
      misconfigured. Targets: `process` (default; full pipeline),
      `ingest`/`results`/`standings` individually, `test` (suite — deliberately
      NOT part of the default), `check-env`, `help`.
- [x] Keep it simple — the owner expects this to be easy; do not over-engineer.
- [x] Update docs: `tools/README.md`, `docs/PROCESSING-A-NEW-EVENT.md`,
      `AGENTS.md`, `docs/WINDOWS.md`.
- [x] Verify: the entry point reproduces the **byte-identical** outputs of the
      current manual four-command sequence. `make` reproduces every committed
      CSV/HTML/markdown/meta output exactly. The PDF footer stamp was the
      remaining gap — closed by the new `PDF_FOOTER_TIMESTAMP=false` switch.
      Remaining caveat (pre-existing, not make-specific): `volunteers.pdf`/
      `missingTeams.pdf` carry wkhtmltopdf `/CreationDate`/`/ModDate`, and
      `RESULTS.pdf` embeds a minute-resolution "last updated" stamp — pypdf
      re-merge being evaluated (see Notes → Follow-ups).

### Phase 2: Options for controlling automated CI results (Next item 2)

- [x] Produce an **options document** — written as [docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](DEC2026-CI-AUTOMATED-RESULTS_PLAN.md) (since revised into the execution plan) — covering:
  - **Triggers:** `push`/`pull_request` with a `paths` filter on
    `data/*/*/club-submissions/**`; and/or `workflow_dispatch` with year/event
    inputs; (schedule was considered and rejected — events are
    submission-driven).
  - **Control mechanism:** a control file (eg. `ci-control.yaml` or a documented
    section of `.env.example`) listing the **years/events to auto-process**, so
    previous seasons are never re-processed — the owner's "control file for
    years" idea.
  - **Branch strategy:** generate on a **results branch** and open a PR
    (reviewable, matches "new-event results branch") vs commit straight to
    `main` (simpler, riskier). Recommend the former.
  - **Loop avoidance:** a CI-generated commit must not re-trigger the workflow
    (`paths-ignore`, `[skip ci]`, or triggering only on the submissions path).
  - **Permissions:** `GITHUB_TOKEN` with `contents: write` to push.
  - **PDFs in CI:** no `wkhtmltopdf`-compatible binary — run with
    `GENERATE_PDF=false` (results without PDFs) vs sourcing a binary; note the
    trade-off.
- [x] State the **prerequisites** explicitly: reproducible output (satisfied by
      PR #65), tracked workbooks (satisfied), and the owner's action item
      (timing sheets + relaxed rules) for scope.
- [x] Give a **recommendation + decision points** for the owner. Implementation
      is a separate, later decision (the owner asked to "identify options").

### Phase 3: README review and AGENTS.md season notes (Next item 3)

- [x] Review `README.md`, `README.2022-23.md` … `README.2025-26.md` and
      `PREVIOUS_SEASONS.md` for accuracy, detail and comprehensiveness; fix the
      inconsistencies listed under "Verified Current State" above (verify each
      date/season reference against `meta.json`/the results trees before
      changing). (All six verified and fixed; the 2025-26 date was confirmed as
      2026 from the event data's `Date,2026-01-17`.)
- [x] Add an `AGENTS.md` note: **how to add a new event block** to `README.md`
      when a new event is added (the `#### Event #N` pattern, links, attendance,
      host, data-variation links).
- [x] Add an `AGENTS.md` note: **how to "archive" the current season** when
      2027-28 starts — move the season's section out of `README.md` into
      `README.{year}.md`, add it to `PREVIOUS_SEASONS.md`, and revisit the
      `.gitignore` workbook-tracking pattern (currently 2026-27 only).
- [x] Ensure all committed docs are consistent with the implemented state.

### Phase 4: Verification and hand-off

- [x] Full suite green locally (315 passed, 99.45% coverage); CI runs on the
      PR push.
- [x] Update this plan's Progress Tracking and Completion Criteria; tick off the
      `docs/planning/completed/DEC2026-TIDYUP.md` "Next" items only when their verification is done.

## Progress Tracking

**Current Phase:** Phase 4 — verification and hand-off
**Status:** Implementation complete; PR pending (merge is the owner's call)
**Last Updated:** 2026-12-10 (round 2 implemented on `tidy/dec2027-entry-point`:
Makefile entry point, `PDF_FOOTER_TIMESTAMP` switch, CI options doc, README
fixes + AGENTS.md season notes)

## Notes

- **Decision record**
  - **Tie-break (round 1 follow-up):** team-points ties are now broken on club
    number ascending — a **provisional, deterministic placeholder**, not a
    league rule (the league publishes none). It **needs proper review**: agree
    the real rule (countback / head-to-head / shared position), document it, and
    regenerate if it differs. Tracked in `docs/planning/completed/DEC2026-TIDYUP_PLAN.md` → "Follow-ups"
    and in the code comments at both sort sites.
  - Item 2 is deliberately **options-only** for now (owner: "identify options").
  - **Entry point (round 2):** Makefile chosen by owner direction — `make` runs the full pipeline; the test suite is a separate target. A Python runner was considered and not needed.
  - **PDF footer stamp (round 2):** the footer's `updated: <time>` stamp broke PDF reproducibility; the new `PDF_FOOTER_TIMESTAMP=false` `.env` switch drops it (the footer keeps the static site link). Default keeps the stamp.
  - **Provisional team standings are untracked by convention:** `results/provisional/*/teamStandings/` is generated by `make` but never committed (0 tracked files across all seasons; only `results/confirmed/*/teamStandings/` is tracked). The generated 2026-27 directory is expected output, not a gap.
- **Follow-ups**
  - **PDF re-merge evaluation:** `volunteers.pdf`/`missingTeams.pdf` carry wkhtmltopdf `/CreationDate`/`/ModDate` metadata, and `RESULTS.pdf` embeds a minute-resolution "last updated" stamp (`process-results.py`). Evaluate a null/empty pypdf re-merge to strip the metadata; the RESULTS.pdf stamp needs an owner decision (visible output).
  - **Tie-break rule review** (carried from round 1): the provisional club-number-ascending rule needs proper league review before automated CI results are merged without a human in the loop.
- **Dependencies**
  - Item 2 (automated CI results) depends on **reproducible output** — satisfied
    by PR #65 — and on the **owner's action item** (previous-season timing
    sheets + relaxed `.gitignore` rule) for scope.
  - Phase 1 (entry point) is independent and can proceed first; it also makes
    any future CI run simpler (one command).
- **Risks**
  - Automated CI results would commit generated files; until the tie-break rule
    is properly reviewed, a regenerated season could reorder tied clubs vs the
    committed baseline. Keep CI runs on a **branch + PR** (not `main`) until the
    rule is settled.
  - README date/season references must be verified against `meta.json`/the
    results trees before "fixing" — some may be correct as-is.
- **Blockers:** none for planning; Phase 2 implementation awaits the owner's
  decision and the owner action item.

## Completion Criteria

- [x] A single command runs the event pipeline (mechanism chosen and recorded);
      outputs byte-identical to the manual sequence (PDF caveat recorded above).
- [x] An options document for controlling automated CI results exists, with a
      recommendation and explicit prerequisites/decision points.
- [x] `README.md` and the per-season summaries reviewed; the inconsistencies
      listed above fixed or verified correct.
- [x] `AGENTS.md` documents adding a new event block and archiving a season.
- [ ] Suite green locally and in CI; this plan ticked off (implementation PR
      merged, owner's call).