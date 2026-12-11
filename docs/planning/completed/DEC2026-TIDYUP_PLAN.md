# Task Plan: December 2026 Tidy-Up (DEC2026-TIDYUP)

## Overview

Bring the submissions intake, testing and documentation in line with the
requirements in `docs/planning/completed/DEC2026-TIDYUP.md`: make `club-submissions/` the single
processing point for everything an event receives, add self-contained
integration tests built on the real 2026-27 event 1 data, close the remaining
test-coverage gaps, and refresh the documentation (including a simple
process-a-new-event guide).

## Requirements

### As Provided

From `docs/planning/completed/DEC2026-TIDYUP.md` (verbatim):

Must haves:

1. All submissions for an event (ie. excel files from clubs
   (clubnum-something.xlsx), and the main event.xlsx) should be processed
   from the club-submissions subdirectory (eg.
   `/Users/richard/dev/westleague/data/2026-27/1/club-submissions`)
2. Integration tests are created and run. Use the data from the 2026-27
   event 1 submissions for this. These should be self-contained (ie. not
   overwrite any data)
3. Unit Test suite runs locally, and on github, with >=85% code coverage.
   Fix remaining coverage tests.

Nice to haves:

4. simple guide document for processing a new event (eg. event #2 in
   2026-27)
5. Documentation is up to date

Additional owner direction given during planning (2026-12-10):

- The submissions directory for an event should contain **everything** —
  `event.xlsx` plus each club's finishing-order workbook.
- **Submission workbooks (`.xlsx`) must be tracked by git** — future events
  cannot be processed on GitHub if the files cannot be added.
- In future, new events should be contained in one place and run
  **incrementally on GitHub** as club submissions are received. This is
  recorded as a future direction (see Notes); it is not built in this
  tidy-up, but current decisions should not block it.
- The stray `senior/` subdirectory has been removed.
- All PRs are merged: pull and update `main`, then create a new branch for
  this work.
- `clubnum-something.xlsx` is an example only — club filenames vary (eg.
  `3.brr.xlsx`, `3.bellaroadrunners.xls` for club 3); the leading club
  number is the stable convention.

### As Understood

1. **Single intake point.** Club workbooks are already processed from
   `data/{year}/{event}/club-submissions/`; the event workbook is not — it
   currently lives at `data/{year}/{event}/event.xlsx` and is read via the
   `EVENT_WORKBOOK` default. The tidy-up moves `event.xlsx` into
   `club-submissions/`, retargets the default, and makes club-submission
   parsing ignore the event workbook (and any other stray file) so it is not
   mistaken for a club submission.
2. **Integration tests.** A full-pipeline test (ingestion → club parsing →
   results → league tables) driven by the tracked 2026-27 event 1
   submissions, executed in a temporary workbench so it can never touch
   `data/` or `results/`. Runs locally and in CI.
3. **Coverage.** The suite already passes locally (273 tests, 89.01%) and in
   CI (green on `main`); "fix remaining coverage tests" means closing the
   known gaps — `adapter_pdf.py` (0%), `adapter_results.py` (77%) and a
   handful of one-line branches — to give the suite comfortable headroom
   above the 85% gate.
4. **Guide.** A short, task-shaped document walking through processing a
   fresh event (worked example: event #2, 2026-27), reflecting the new
   submissions layout.
5. **Docs.** `README.md`, `tools/README.md`, `AGENTS.md`, `docs/TESTING.md`,
   `.env.example` and the plan/review artefacts brought up to date.

### Assumptions and Clarifications

- **All submission workbooks are tracked by git** (owner decision,
  2026-12-10): `event.xlsx` *and* every club `.xlsx` under
  `data/{year}/{event}/club-submissions/` must be committable, because
  future events are processed on GitHub. Scope for this tidy-up is
  **narrow: 2026-27 only** (owner decision) — the `.gitignore` pattern
  must be revisited when the 2027-28 season starts. Non-workbook clutter
  (`.numbers` exports, the 76 MB `FINISH TIME or PLACE.pdf`, `.DS_Store`)
  stays ignored.
- `clubnum-something.xlsx` is only an example of a club filename: names
  vary (eg. `3.brr.xlsx`, `3.bellaroadrunners.xls`). The only stable
  convention is the leading club number followed by a dot; the submission
  filter keys on that, not on a fixed suffix. Whether ingestion should also
  accept other formats (eg. legacy `.xls`) is an open question — today the
  glob is `.xlsx`-only.
- "Fix remaining coverage tests" is read as "add tests for the uncovered
  lines", not "repair failing tests" (nothing is failing).
- The future "incremental runs on GitHub" idea is out of scope here, but
  tracking the workbooks is exactly its main prerequisite, so today's work
  lays the groundwork.
- The stray `senior/` subdirectory has been removed by the owner
  (2026-12-10); no action needed. The 76 MB PDF remains as local-only
  clutter (stays untracked).

## Verified Current State (2026-12-10)

- Pipeline: `event-to-csv.py` reads `EVENT_WORKBOOK` (default
  `data/{year}/{event}/event.xlsx`); `club-submissions-to-csv.py` already
  reads `data/{year}/{event}/club-submissions/*.xlsx` via
  `fetch_clubs_from_dir()` (non-recursive glob; the stray `senior/`
  directory has been removed).
- `fetch_clubs_from_dir()` would treat a moved `event.xlsx` as club
  submission "event" — a filter is required as part of requirement 1.
- `tests/integration/` contains only `__init__.py`; unit suite: 273 passed,
  89.01% coverage (gate: 85%). CI ("Run Tests") is green on `main`.
- Coverage gaps: `adapter_pdf.py` 0% (49 stmts), `adapter_results.py`
  77.06% (25 lines: 79-80, 101-103, 139, 141, 162-167, 175-177, 185-199),
  `adapter_excel.py:52`, `adapter_places.py:32,83`, `adapter_points.py:159`,
  `adapter_times.py:22`.
- `event.xlsx` is the only tracked `.xlsx`; the root-level
  `2026-27 WDL Event 1 - Paisley.xlsx` (original download) is untracked and
  stays so — its canonical copy becomes the tracked
  `club-submissions/event.xlsx`.
- No adjustments exist for 2026-27 event 1 (`process-results.py` handles the
  missing file gracefully). `data/reference/` CSVs are tracked and needed by
  the pipeline.
- `process-results.py` calls `pdfkit` (needs a `wkhtmltopdf`-compatible
  binary — present locally via PDFKiln, **absent in CI**), so the pipeline
  cannot run end-to-end in CI without a skip mechanism.
- All PRs are merged (incl. `docs/refresh` via #63); `main` should be pulled
  and updated, and a new branch created for this work (owner, 2026-12-10).

## Phases of Work

### Phase 0: Branch and baseline

- [x] Fetch `origin`; check out `main` and pull (all PRs are merged, incl.
      `docs/refresh` via #63); create branch `tidy/dec2027-submissions`.
- [x] Record baseline: full suite result + coverage (`pipenv run pytest`),
      and a checksum listing of `data/2026-27/1/` committed CSVs (used by
      the integration regression checks later). *(273 passed, 89.01%;
      checksums in the session scratch dir.)*

### Phase 1: Single intake point (requirement 1)

- [x] `tools/src/adapter_excel.py` — `fetch_clubs_from_dir()`: only accept
      workbooks whose filename begins with a club number followed by a dot
      (`<number>.…` — the one stable naming convention; suffixes vary, eg.
      `3.brr.xlsx`, `3.bellaroadrunners.xls`). `event.xlsx` and other stray
      files are therefore never parsed as submissions. Keep existing
      behaviour for real club files.
- [x] `tools/src/utils_config.py` — default `EVENT_WORKBOOK` becomes
      `f"{DATA_DIR}/{CLUB_SUBMISSIONS}/event.xlsx"` (the `.env` override
      still wins).
- [x] `.gitignore` — narrow exception (owner decision, 2026-12-10): track
      `*.xlsx` under `data/2026-27/*/club-submissions/` only; older seasons
      stay ignored. **REVISIT the pattern when 2027-28 starts.** Verified
      with `git check-ignore -v`.
- [x] Move the workbook: `data/2026-27/1/event.xlsx` →
      `data/2026-27/1/club-submissions/event.xlsx`.
- [x] Track the submission workbooks: staged the moved `event.xlsx` and the
      23 existing club `.xlsx` files (2026-27 event 1); confirmed the
      `.numbers` exports and the 76 MB PDF remain untracked.
- [x] Update `.env.example` (and the commented line in local `.env`) to the
      new default path.
- [x] Unit tests: cases for the `fetch_clubs_from_dir()` filter (club files
      accepted, `event.xlsx` and strays rejected) and for the new
      `EVENT_WORKBOOK` default (new `test_utils_config.py`; 277 passed).
- [x] Verify locally: ran `event-to-csv.py` and
      `club-submissions-to-csv.py` in an isolated workbench; **all outputs
      byte-identical** to the committed baseline (times, places, meta,
      volunteers, club-parsed) and no "club: event" entries appear.
- [ ] (Owner, optional) Manual tidy of remaining `club-submissions/`
      clutter: duplicate `7.giffnock-2.xlsx`, 76 MB `FINISH TIME or PLACE.pdf`
      (stays untracked regardless). `senior/` already removed. Noted in the
      new guide.

### Phase 2: Integration tests (requirement 2)

- [x] No separate fixture copies needed: after Phase 1 the 2026-27 event 1
      submissions (`event.xlsx` + 23 club `.xlsx` files) are tracked in
      `data/2026-27/1/club-submissions/`, so the tests read them directly
      from there (read-only) and skip gracefully with a clear message if
      the directory is absent. *(Supersedes the earlier fixture-copy idea —
      see Notes.)*
- [x] `GENERATE_PDF` config switch: `utils_config.py` reads
      `GENERATE_PDF` from `.env` (default enabled; `false`/`0`/`no` disable,
      case-insensitive); `process-results.py` guards its `adapter_pdf`
      calls with it. Unit tests for the parsing; the disabled path is
      covered end-to-end by the integration tests.
- [x] `tests/integration/conftest.py` + `workbench.py`: session-scoped
      workbench fixture that builds a scratch tree under `tmp_path` —
      `.env` (with `GENERATE_PDF=false`), `data/reference/` (copied from the
      repo), and `data/{year}/{event}/club-submissions/` (workbooks copied
      from the tracked real submissions) — then runs
      the four tools as subprocesses with `cwd=<workbench>`, in pipeline
      order, failing fast on non-zero exit. *(Deviation: the empty
      `data/adjustments/` directory is not created — the pipeline handles
      its absence gracefully, verified.)*
- [x] Test modules under `tests/integration/` (`test_pipeline.py`, 10 tests):
  - [x] Ingestion produces the expected 7 races × {times, places, meta}
        plus `volunteers.csv`; race set matches the 2026-27 event 1 baseline.
  - [x] Club parsing produces `club-parsed/{club}.{race}.csv` for the
        expected clubs/races.
  - [x] `process-results.py` produces event/agecat/team result files,
        `meta.json` (attendance) and the HTML index; no PDFs when disabled.
  - [x] `team-results.py` produces the 16 team standings tables + summary
        pages.
  - [x] Regression vs committed baseline: **stricter than planned** — all
        data CSVs, results CSVs, markdown and HTML are byte-identical to
        the committed trees (meta.csv included; no row-order artefact in
        this environment).
  - [x] Determinism: a second pipeline run yields identical outputs.
  - [x] Self-containment guard: real `data/` and `results/` trees checksummed
        before the run and verified unchanged after.
- [x] Suite runs clean locally: 290 passed (10 integration), 89.09%
      coverage. CI check pending in Phase 5.

### Phase 3: Coverage (requirement 3)

- [x] `tests/unit/test_adapter_pdf.py` (new): mocks `pdfkit` throughout
      (no wkhtmltopdf binary needed); covers `get_options`,
      `do_html_to_pdf` (str and file-like inputs), `generate_pdf`
      (with/without prefix), `generate_single_pdf`, `combined_pdf`
      (with/without summary); monkeypatches `RESULTS_DIR` to `tmp_path`.
      Reached **100%** (target was ≥ 90%).
- [x] `adapter_results.py` gaps: `normalise_gender_record` (NaN — see dead
      code note below), `normalise_agecat_record` (V40/M40 → MASTER
      covered; S… → SENIOR and unexpected-category `raise` are **unreachable
      dead code**, see Notes), `merge_runners` (gender-mismatch logging,
      agecat branch, over-submission check via `caplog`), `get_missing_teams`
      (all branches). Module now at 96.33% — the only misses are the 4 dead
      lines (80, 101–103).
- [x] One-line gaps all covered: `adapter_excel.py` (agecat column width —
      line 61 after the Phase 1 edit; plan said 52),
      `adapter_places.py:32,83` (unrecognised-action branches in
      `adjust_places` / `process_final_results`),
      `adapter_points.py:159` (OVERALL branch of
      `calculate_competition_points`, exercised with a real
      `U20-Senior-Masters_Combined` event),
      `adapter_times.py:22` (`=` time-copy adjustment; verified empirically
      that the row-tuple assignment needs a ≥ 2-column times frame).
- [x] Re-run locally: **99.45%** overall (from 89.01%; target was ≥ 95%);
      the 85% gate in `pytest.ini` passes with wide margin. Remaining misses
      are the 4 dead lines above — unreachable without behaviour changes,
      deliberately left alone (see Notes).
- [x] (Optional) Tidy `.github/workflows/test.yml`: removed the separate
      `coverage report --fail-under=85` step — redundant with the
      `--cov-fail-under=85` in `pytest.ini` `addopts` (the pytest step
      already fails below the threshold); left a comment in its place.

### Phase 4: Guide and documentation (requirements 4–5)

- [x] New `docs/PROCESSING-A-NEW-EVENT.md`: worked example for event #2 of
      2026-27 — set `PROCESS_YEAR`/`PROCESS_EVENT` in `.env`; place
      `event.xlsx` and club workbooks in `data/2026-27/2/club-submissions/`;
      run the four tools in order; review outputs; add adjustments; note the
      provisional-until-all-submissions caveat and what *not* to commit
      (`.numbers`, large PDFs). Plus PDF/`GENERATE_PDF` and testing
      pointers, and the future-direction note.
- [x] Update `tools/README.md`: new workbook location, link to the guide,
      `GENERATE_PDF` note, future-direction note.
- [x] Update `AGENTS.md`: data-structure diagram (`event.xlsx` under
      `club-submissions/`), configuration section (sheet names,
      `EVENT_WORKBOOK` default, `GENERATE_PDF`), integration-test notes,
      workbook-tracking note, PDF note.
- [x] Update `docs/TESTING.md`: integration section no longer "empty"
      (dedicated section: workbench, skip behaviour, run time); coverage
      figures refreshed (310 tests, 99.45%); fixtures list completed; CI
      gate note; Next Steps rewritten; skip troubleshooting entry.
- [x] Update `.env.example`: `EVENT_WORKBOOK` default comment; document
      `GENERATE_PDF`. *(Done during Phases 1–2.)*
- [x] Decide the fate of the two untracked artefacts
      (`docs/planning/completed/DEC2026-TIDYUP.md`, `docs/planning/completed/EXCEL_MIGRATION_REVIEW.md`): **owner decided
      (2026-12-10) — keep all three untracked** (requirements, plan and
      review all stay local working documents; nothing added to the PR).
- [x] Add a "Future direction" note (this plan + `tools/README.md`):
      incremental runs on GitHub as submissions arrive — workbooks are now
      tracked (Phase 1), so what remains is a workflow triggered on changes
      under `data/*/*/club-submissions/` and per-event incremental runs;
      explicitly marked out of scope.
- [x] Added by owner: `docs/WINDOWS.md` — running locally on Windows:
      setup (Python 3.11, pipenv, **git line endings**), pipeline/test
      commands, the PDF story (`GENERATE_PDF=false` recommended; archived
      wkhtmltopdf as the alternative), VS Code interpreter notes, and what
      full support would require (`.gitattributes`, platform-aware
      interpreter path, PDF decision).

### Phase 5: Verification and hand-off

- [x] Full local run of the real pipeline with the relocated
      `club-submissions/event.xlsx` (all four tools); outputs unchanged vs
      the Phase 0 baseline (deterministic). *(All four tools exit 0; **no
      tracked file changed**. Run with a temporary `GENERATE_PDF=false`
      because the PDF footer embeds a generation timestamp — regenerating
      would rewrite the 19 committed PDFs; the disabled path is covered by
      the integration tests and the enabled path is unchanged behind the
      guard. The run also produced `results/provisional/2026-27/
      teamStandings/`, which has never been committed for any season
      (standings are committed under `results/confirmed/` at season end);
      removed again to restore the pre-run tree. `.env` restored
      afterwards.)*
- [x] Full suite green locally with coverage ≥ 85%. *(310 passed, 99.45%.)*
- [x] Push branch, open PR against `main`; confirm the "Run Tests" workflow
      is green (unit + integration, coverage gate). *(PR #64
      <https://github.com/rleyton/westleague/pull/64>; CI green: 310 passed
      — all 10 integration tests PASSED (not skipped) — 99.45% coverage,
      both jobs successful.)*
- [x] Update this plan's Progress Tracking and Completion Criteria; tick
      off `docs/planning/completed/DEC2026-TIDYUP.md` items only when their verification is done.
      *(Done — the requirements file is a verbatim bullet list with no
      checkboxes, so it is left as the owner's record; all criteria below
      are ticked except the merge itself, which is the owner's call.)*

## Progress Tracking

**Current Phase:** Complete (Phase 5 — awaiting PR #64 merge, owner's call)
**Status:** Done
**Last Updated:** 2026-12-10 (all phases complete; CI green on PR #64)

## Notes

- **Decisions**
  - **Submission workbooks are tracked** (owner, 2026-12-10): workbooks
    must be committable, so future events can be processed on GitHub.
    Scope (owner, 2026-12-10): **narrow pattern — 2026-27 only**; older
    seasons stay ignored for now. **REVISIT the `.gitignore` pattern when
    the 2027-28 season starts.** Non-workbook clutter (`.numbers`, the
    76 MB PDF, `.DS_Store`) stays ignored. This supersedes the earlier
    "club workbooks stay ignored" assumption.
  - Integration tests therefore read the **real tracked 2026-27 event 1
    submissions** directly (copied into a temporary workbench), instead of
    committed fixture copies — single source of truth, and the workbench
    keeps the "never overwrite data" guarantee.
  - `GENERATE_PDF` switch added because CI has no `wkhtmltopdf`-compatible
    binary; default stays enabled so local behaviour is unchanged.
- **Dead-code findings (Phase 3):** four lines in `adapter_results.py` are
  unreachable without behaviour changes — left alone deliberately, pinned
  by tests where applicable:
  - `normalise_gender_record` line 80 (`return ""`): the guard
    `np.isnan(gender) is True` can never hold — `np.isnan()` returns a
    numpy `bool_`, and `np.True_ is True` is `False` — so a NaN gender
    falls through and the function returns `None`, not `""`. A test pins
    the current behaviour; if the guard is fixed (`== True` or drop the
    comparison), update that test deliberately.
  - `normalise_agecat_record` lines 101–103 (S… → SENIOR, unexpected →
    `raise`): the preceding condition `agecat.lower().find("v")` is
    truthy for `-1` (no "v" present), so the `if` always holds and every
    unmatched U20-event agecat becomes MASTER. Fixing it would change
    behaviour for real submissions (and the `raise` could break
    processing), so it needs an owner decision, not a coverage tweak.
- **Future direction (out of scope):** run events incrementally on GitHub as
  club submissions are received. Phase 1 removes the main prerequisite
  (workbooks are tracked, so CI can see them); what remains for a future
  initiative is the trigger itself — a workflow that runs the pipeline when
  submissions change under `data/*/*/club-submissions/` — plus repo-size
  hygiene (the 76 MB PDF must never be committed).
- **Risks**
  - Byte-identical regression checks depend on the locked pandas/openpyxl
    versions; if environment artefacts appear (cf. the meta.csv row-order
    note in `docs/planning/completed/EXCEL_MIGRATION_REVIEW.md`), fall back to sorted-value
    comparison rather than loosening the checks silently.
  - The `fetch_clubs_from_dir()` filter must not break existing unit tests
    (they use `clubnum-…` filenames); run the suite after the change.
- **Blockers:** none known.

## Follow-ups (post-tidy-up, 2026-12-10)

### Team-points tie-break is provisional — needs proper review

**The problem.** The merge CI for PR #64 failed on the byte-identical
regression test: `U16_Combined.U16.male.team.results.csv` came out with the
two tied clubs (Kilbarchan AAC and Cambuslang Harriers, both 34 points) in a
different order than the committed baseline. Root cause: the team-results
sort used pandas' default **unstable quicksort** with no tie-break
(`adapter_points.py` `.sort_values(by="totalPoints")`, and the same pattern
in `adapter_team_results.py` `.sort_values(by=["Total"])`). When clubs tie,
their row order is an arbitrary, environment-dependent artefact — so the
committed results were not reliably reproducible, and the integration test
correctly caught it.

**The provisional fix (this branch, `fix/team-results-tie-order`).** Ties are
now broken on **club number ascending** in both sort sites, making the output
a pure function of the data. Regenerating event 1 changed exactly the 4 tied
files whose old order did *not* already match club-number-ascending (12 files
across CSV/HTML/markdown; the other 3 tied files already coincidentally
matched). A new integration test, `TestTieBreakOrder`, pins the rule itself
(tied clubs in ascending club-number order), so any future change to the rule
is a conscious act.

**What needs proper review (owner decision — the league publishes no tie
rule).** Club-number-ascending is a deterministic *placeholder*, not a
considered league rule:

- Decide the actual rule for clubs that tie on league points — e.g. a
  countback (more counting runners ranks higher), head-to-head, or tied clubs
  sharing a position — and document it on the
  [results-and-points page](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/).
- If the rule differs from club-number-ascending, the affected published files
  will need regenerating (the tie-break and `TestTieBreakOrder` change
  together).
- Audit for any other un-stable sorts feeding committed output (the same
  `sort_values`-without-tie-break pattern).

## Completion Criteria

- [x] `event.xlsx` and all club workbooks are processed from, and tracked
      in git under, `data/{year}/{event}/club-submissions/`; the event
      workbook is not mistaken for a club submission.
- [x] Integration tests exist, run locally and in CI, use the 2026-27 event
      1 submissions, and demonstrably never write to `data/` or `results/`.
- [x] Unit suite passes locally and on GitHub with ≥ 85% coverage; the known
      coverage gaps (adapter_pdf, adapter_results, one-line branches) are
      closed. *(99.45% both locally and in CI; the only misses are the 4
      documented dead lines in `adapter_results.py`.)*
- [x] `docs/PROCESSING-A-NEW-EVENT.md` exists and reflects the new layout.
- [x] `README.md`, `tools/README.md`, `AGENTS.md`, `docs/TESTING.md`,
      `.env.example` are consistent with the implemented state.
- [ ] PR merged with CI green; this plan ticked off. *(CI green on PR #64;
      merge is the owner's call.)*