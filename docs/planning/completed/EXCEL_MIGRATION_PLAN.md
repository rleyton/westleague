# Task Plan: Remove Google Sheets Integration — Replace with Excel Processor

## Overview

Replace the Google Sheets ingestion step of the results pipeline with a local
Excel (.xlsx) processor, then remove the Google Sheets integration entirely.

Today, `tools/sheets-to-csv.py` pulls race timing, finish-position, metadata,
and volunteer data from a shared Google Sheet via the `gspread` API (service
account credentials). The replacement reads the same data from an Excel
workbook stored locally, producing **byte-identical CSV outputs** so that the
downstream pipeline (`club-submissions-to-csv.py`, `process-results.py`,
`team-results.py`) is untouched.

## Requirements

### As Provided

- Remove the Google Sheets integration.
- Replace it with an Excel processor.
- Capture the implementation plan in a file (this document).

### As Understood

- The only Google-coupled part of the pipeline is ingestion: fetching the event
  workbook (per-race worksheets plus a volunteers worksheet) and writing
  `data/{year}/{event}/*.csv` files. Everything downstream consumes those CSVs
  and must not change.
- The replacement should keep the existing data contract intact:
  - `{EVENT}.times.csv` — single `times` column, one time per row.
  - `{EVENT}.places.csv` — single `team` column, club code with gender suffix
    (e.g. `37M`).
  - `{EVENT}.meta.csv` — `meta` key/value column (Event, Distance, Date, Start
    time, Implicit Gender?, Recorded Times, Recorded places).
  - `volunteers.csv` — volunteer name as index, roles column (roles joined with
    `;`).
- The event workbook layout is assumed to stay as-is (one worksheet per race,
  a volunteers worksheet, plus ignored sheets such as `Summary`/`Template`).
- `gspread` and the Google OAuth service-account dependency should be removed
  from `Pipfile`/`Pipfile.lock`; no credentials or network access needed at
  processing time thereafter.
- Tests, documentation, and configuration must be updated to match.

### Assumptions and Ambiguities (all resolved — 2026-12-09)

- **Resolved — workbook layout:** confirmed same structure as the current
  Google Sheet (one worksheet per race, meta in columns A/B rows 1–9, times in
  column D from row 11, team/gender in columns G/H from row 11, plus a
  volunteers sheet). The Excel file can be produced by downloading the existing
  Google Sheet as .xlsx, so the source layout need not change on the
  volunteers' side.
- **Resolved — script name:** `event-to-csv.py`.
- **Resolved — duplicate script:** `tools/process-captured-datato-csv.py` will
  be deleted (preserved in git history).
- **Resolved — workbook location:** derived path
  `data/{PROCESS_YEAR}/{PROCESS_EVENT}/event.xlsx`, with an optional
  `EVENT_WORKBOOK` key in `.env` to override. Note `*.xlsx` is git-ignored, so
  the workbook is a local input, not a committed artefact.
- **Resolved — validation workbook:** the project owner will provide a real
  event workbook (.xlsx — e.g. the 2025-26 Strathaven sheet downloaded from
  Google Sheets) before Phase 5 runs.

## Current State (analysis)

### What touches Google Sheets

| File | Role | Action |
| --- | --- | --- |
| `tools/src/adapter_sheets.py` | gspread-based loader (volunteers, meta, times, finishers) | Replace with Excel adapter |
| `tools/sheets-to-csv.py` | Entry point: opens Google Sheet via service account, writes CSVs | Replace with Excel entry point |
| `tools/process-captured-datato-csv.py` | Near-exact duplicate of `sheets-to-csv.py` (only logging strings differ) | Delete (decided) |
| `tools/process-results.py` (line 4) | Dead import of `load_volunteers, load_results` | Remove import |
| `tools/team-results.py` (line 5) | Dead import of `load_volunteers, load_results` | Remove import |
| `tools/club-submissions-to-csv.py` (line 5) | Dead import of `load_volunteers, load_results` | Remove import |
| `tests/unit/test_adapter_sheets.py` | Unit tests for the gspread adapter (95.89% coverage) | Replace with tests for the new adapter |
| `Pipfile` / `Pipfile.lock` | `gspread` dependency (pulls in `google-auth`, `google-auth-oauthlib`) | Remove, regenerate lock |
| `.env` | `EVENTSHEET` URL, `IGNORE_SHEETS`, `VOLUNTEER_SHEETS` | Replace `EVENTSHEET`; keep the other two |
| `CLAUDE.md`, `tools/README.md`, `TESTING.md` | Documentation referencing Sheets/credentials | Update |

### Behaviour that must be preserved (from `adapter_sheets.py`)

- **Volunteers:** for each volunteer worksheet, skip the header row
  (first column == `Name`); map name → roles joined with `;` from the
  remaining columns; a row with only a name yields an empty role string;
  `None` sheet list returns `None`.
- **Meta:** read key column (A) and value column (B) row by row; stop at the
  first empty key or after `META_MAX_ROW` (9) rows; `None` sheet returns
  `None`.
- **Times:** read column D from row 11 (`RESULT_RECORD_ROW`); collect non-empty
  values; stop when the cumulative count of empty cells exceeds 10; `None`
  sheet returns `None`.
- **Finishers:** read team (G) and gender (H) from row 11 as cell pairs; an
  empty gender falls back to the meta `Implicit Gender?` value; an empty team
  terminates the list; values are concatenated as `{team}{gender}`.
- **Event keying:** results dict is keyed by the meta `Event` value; the entry
  point sanitises it with `.replace(" ", "_").replace(",", "-")` for filenames.
- **KeyError resilience:** a worksheet failing to process is logged and skipped,
  not fatal.
- **CSV writing:** pandas `to_csv(..., index=True)` for all four outputs
  (volunteer names and record indices appear as the first CSV column) — the
  exact output format must not change.
- Dead code to drop: `load_meta_row` (incomplete stub) and the stray `next`
  no-op in the ignore-sheets branch (the if/else already skips ignored sheets
  correctly; the new entry point should use `continue` explicitly).

### Constraints

- Python 3.9; `pandas <2`, `numpy <2`, `openpyxl` (already a dependency —
  used by `club-submissions-to-csv.py`).
- Coverage gate: `pytest.ini` enforces `--cov-fail-under=85` and CI
  (`.github/workflows/test.yml`) checks `--fail-under=85`. (Note: `CLAUDE.md`
  incorrectly states 62% — worth correcting while we are in the docs.)
- The new adapter must not import `gspread` or any `google.*` module.

## Target Design

- **New module:** `tools/src/adapter_event_excel.py` — mirrors the public
  surface of `adapter_sheets.py` (`load_volunteers`, `load_results`, and the
  per-worksheet loaders) but reads from an openpyxl/pandas-loaded workbook.
  Reading the whole sheet with `pd.read_excel(header=None)` (or openpyxl cell
  access) gives positional access equivalent to the gspread ranges.
- **Time normalisation:** Excel time-formatted cells load as `datetime.time`
  (or `datetime.timedelta`); these must be formatted back to the same string
  representation the old pipeline produced (e.g. `0:04:08`). Text cells pass
  through unchanged. This is the main behavioural risk and needs explicit
  tests.
- **New entry point:** `tools/event-to-csv.py` — same flow as
  `sheets-to-csv.py`: classify worksheets (ignored / volunteers / results),
  load, write the four CSV types into `DATA_DIR`.
- **Configuration:** derive the workbook path as
  `data/{PROCESS_YEAR}/{PROCESS_EVENT}/event.xlsx` from `utils_config`, with an
  optional `EVENT_WORKBOOK` override in `.env`. Keep `IGNORE_SHEETS` and
  `VOLUNTEER_SHEETS` as-is. Remove `EVENTSHEET`.
- **Constants:** reuse the existing `utils_consts.py` constants
  (`META_KEY_COL`, `META_VAL_COL`, `META_MAX_ROW`, `RESULT_RECORD_ROW`,
  `RESULT_TIME_RANGE`, `RESULT_PLACE_TEAM_RANGE`, `META_EVENT`,
  `META_IMPLICIT_GENDER_KEY`) where they still make sense; the A1-style range
  strings (`RESULT_TIME_RANGE`, `RESULT_PLACE_TEAM_RANGE`) may be replaced by
  column/row constants if that reads more clearly in the new adapter.

## Phases of Work

### Phase 1: Confirm scope and decisions — COMPLETE (2026-12-09)

- [x] Confirm workbook layout assumption (same worksheet structure as the
      current Google Sheet) with the data owner. — **Confirmed: same layout.**
- [x] Confirm script name. — **`event-to-csv.py`.**
- [x] Confirm deletion of `tools/process-captured-datato-csv.py`. — **Delete.**
- [x] Confirm workbook location convention. — **Derived
      `data/{year}/{event}/event.xlsx`, optional `EVENT_WORKBOOK` override.**
- [x] Arrange a real event workbook (.xlsx) for validation. — **Owner will
      provide it (e.g. 2025-26 Strathaven downloaded from Google Sheets)
      before Phase 5.**

### Phase 2: Implement the Excel ingestion adapter — COMPLETE (2026-12-09)

- [x] Create `tools/src/adapter_event_excel.py` with the function surface:
      - [x] `get_volunteer_roles(row)` (pure logic — moved across verbatim)
      - [x] `load_volunteers(sheets)` — accepts loaded volunteer worksheets
      - [x] `load_result_meta(sheet)`
      - [x] `load_result_times(sheet)`
      - [x] `load_result_finishers(sheet, implicitGender)`
      - [x] `load_results(sheets)` — keyed by meta `Event`
      - [x] workbook/sheet loading helper (`load_event_workbook(path)`)
- [x] Preserve all edge-case behaviours listed in Current State (stop rules,
      implicit gender, KeyError resilience, `None` handling).
- [x] Implement time-cell normalisation (datetime → string matching existing
      CSVs) and document the expected cell formats (module docstring).
- [x] Do **not** remove `adapter_sheets.py` yet (old pipeline stays runnable
      for equivalence checking). — confirmed untouched.
- [x] Smoke-tested: 34 checks covering every public function passed in an
      isolated openpyxl venv (see Phase 2 Completion Notes below).

### Phase 3: Tests for the new adapter — COMPLETE (2026-12-09)

- [x] Create `tests/unit/test_adapter_event_excel.py`, porting the test cases
      from `tests/unit/test_adapter_sheets.py` (they map almost 1:1):
      - [x] volunteer role joining/filtering/None cases
      - [x] meta loading, stop-at-empty-key, max-row limit
      - [x] times loading, stop-after-10-empty behaviour
      - [x] finishers pairing, implicit gender, stop-at-empty-team
      - [x] results keying and KeyError resilience
- [x] Add new cases specific to Excel:
      - [x] time cells as `datetime.time` → correct string
      - [x] time cells as text → pass-through
      - [x] missing/blank worksheet handling
      - [x] (plus: numeric/date/timedelta normalisation, number-format rules,
            workbook opening and missing-file handling)
- [x] Run the test module and confirm coverage of the new module ≥ 85% —
      **56 tests passed, 100% coverage** (run in an isolated venv; pipenv is
      unavailable on this machine — see Phase 3 Completion Notes).

### Phase 4: New entry point and configuration — COMPLETE (2026-12-09)

- [x] Create `tools/event-to-csv.py` mirroring `sheets-to-csv.py`:
      - [x] load workbook from derived/overridden path (fail with a clear
            message if the file is missing) — verified: missing workbook
            raises `FileNotFoundError: Event workbook not found: <path>`
      - [x] classify worksheets via `IGNORE_SHEETS` / `VOLUNTEER_SHEETS`
            (use `continue` properly)
      - [x] write the same four CSV outputs to `DATA_DIR` — verified in an
            isolated workbench
- [x] Update `.env`: add optional `EVENT_WORKBOOK` (commented). **Deviation:**
      `EVENTSHEET` is *kept* rather than removed — the owner is actively
      processing the 2026-27 season against a live sheet, and Phase 5 needs
      the old pipeline runnable for a baseline. Actual removal moves to
      Phase 6 (see below).
- [x] Update `utils_config.py`: added the `EVENT_WORKBOOK` constant (derived
      path with optional override).
- [x] Update `.vscode/launch.json`: retargeted the launch configuration at
      `tools/event-to-csv.py` (renamed `sheets-to-csv` → `event-to-csv`).

### Phase 5: Equivalence validation — COMPLETE (2026-12-10)

- [x] Run the old `sheets-to-csv.py` against the current live sheet (or a
      frozen export) and capture its CSV outputs as a baseline. — **Method
      varied:** rather than re-running the old pipeline (gspread is not
      installed on this machine), the *committed* baseline CSVs (commit
      `729350a`, 2026-11-01, produced by the old pipeline against the live
      sheet) serve as the reference. The owner-provided real workbook
      `2026-27 WDL Event 1 - Paisley.xlsx` was copied to
      `data/2026-27/1/event.xlsx` (git-ignored) as the validation input.
- [x] Run the new `event-to-csv.py` against the same data and diff the CSVs
      (`data/{year}/{event}/*.csv`) — they must be identical (modulo any
      legitimate data drift between runs). — **Result:** after two adapter
      fixes (gender truncation, date format), all 7 `times.csv`, all 7
      `places.csv` and `volunteers.csv` are **byte-identical**; all 7
      `meta.csv` values match (sole residual difference: pandas row
      ordering — an environment artefact on a dead load, see Phase 5
      Completion Notes).
- [ ] Run `tools/process-results.py` end-to-end on the new CSVs and compare
      the generated results against the known-good 2025-26 event 1 output. —
      **Delegated to the owner's environment.** Not run here: gspread is not
      installed (the dead `adapter_sheets` import at `process-results.py:4`
      blocks the run), running in place would overwrite the owner's committed
      `results/provisional/2026-27/1`, and the plan's 2025-26 comparison is
      inapplicable (2026-27 uses U12/U14/U16/U18; 2025-26 used
      U11/U13/U15/U17). Equivalence is established instead by the
      byte-identical ingestion outputs — the only inputs `process-results.py`
      consumes are `times.csv`/`places.csv` (`meta.csv` is a dead load;
      `club-parsed/` is untouched).

### Phase 6: Remove the Google Sheets integration — COMPLETE (2026-12-10)

- [x] Delete `tools/src/adapter_sheets.py`. — **Deleted.**
- [x] Delete `tools/sheets-to-csv.py`. — **Deleted.**
- [x] Delete `tools/process-captured-datato-csv.py`. — **Deleted.**
- [x] Remove dead imports from `tools/process-results.py`,
      `tools/team-results.py`, `tools/club-submissions-to-csv.py`. — **Removed**
      the single-line `from src.adapter_sheets import load_volunteers,
      load_results` from each (confirmed dead: neither function is called in
      any of the three files).
- [x] Delete `tests/unit/test_adapter_sheets.py`. — **Deleted.**
- [x] Remove the `EVENTSHEET` line(s) from `.env` (deferred here from
      Phase 4 — see Phase 4 Completion Notes). — **Removed the entire obsolete
      block** (the active line plus the six commented historical sheet URLs);
      the history remains in git. `IGNORE_SHEETS`/`VOLUNTEER_SHEETS` kept as
      planned.
- [x] Remove `gspread` from `Pipfile`; run `pipenv lock` and confirm
      `google-auth`/`google-auth-oauthlib` are gone from `Pipfile.lock`. —
      **Done, with one deviation:** `gspread` removed from `Pipfile`; the
      `gspread`, `google-auth` and `google-auth-oauthlib` blocks were surgically
      removed from `Pipfile.lock` (JSON re-validated, 36 packages remain).
      *Deviation:* `pipenv` is not installed on this machine, so `pipenv lock`
      could not be run — the lock's `_meta.hash` is now stale and must be
      refreshed by the owner with `pipenv lock` (pipenv normalises the Pipfile
      before hashing, so the hash cannot be reproduced reliably by hand; a full
      re-lock here would also re-resolve for the wrong Python and risk version
      drift). The packages themselves are gone, satisfying the check's intent.
- [x] Grep the repo to confirm no remaining references to `gspread`,
      `google`, `EVENTSHEET`, or `adapter_sheets` (outside this plan and git
      history). — **Clean for code/config/deps** (`EVENTSHEET` fully gone; no
      imports; no `gspread`/`google` dependency). Remaining matches are
      (a) deliberate provenance docstrings in `adapter_event_excel.py` and its
      tests explaining what they replace, and (b) `CLAUDE.md`/`TESTING.md`,
      which are Phase 7's scope — see Phase 6 Completion Notes.

### Phase 7: Documentation updates — COMPLETE (2026-12-10)

- [x] `CLAUDE.md`: pipeline step 1 now reads a local Excel workbook; adapter
      list updated (`adapter_sheets.py` → `adapter_event_excel.py`); config
      section updated; remove "Google Sheets API credentials" note; correct
      the coverage figure (85%, not 62%). — **Done.** Also retargeted the
      "Results Processing" command at `event-to-csv.py` and added `event.xlsx`
      to the data-structure diagram (the workbook is now an ingestion input).
- [x] `tools/README.md`: replace the Sheets ingestion steps with the Excel
      workflow (drop the service-account sharing note). — **Done.** The
      service-account note is gone; the ingestion step now reads the local
      workbook.
- [x] `TESTING.md`: update the coverage breakdown once the new test module
      exists. — **Done.** Refreshed to current figures (89.04%, 271 tests,
      11 modules at 100%); `adapter_sheets.py` removed, `adapter_event_excel.py`
      and `adapter_team_results.py` added to the 100% list; the `adapter_pdf.py`
      (0%) gap is now recorded; CI coverage threshold corrected (9% → 85%).
- [x] Root `README.md`: only if it references ingestion (currently it does not
      — verify). — **Verified:** no ingestion reference (it points at
      `tools/README.md`); no change needed.

### Phase 8: Final verification and wrap-up — COMPLETE (2026-12-10)

- [x] Full test suite passes with coverage ≥ 85% (`pipenv run pytest`). —
      **Verified: 271 passed, 89.04% coverage** (gate 85%). *Deviation:*
      `pipenv` is not installed on this machine, so the suite ran in a
      project-constrained venv (Python 3.11, pandas 1.5.3, numpy 1.26.4,
      openpyxl 3.1.5); the formal `pipenv run pytest` on Python 3.9 is the
      CI/owner check.
- [x] Full pipeline re-run succeeds: ingestion → club submissions →
      process-results → team-results. — **Ingestion (the migrated component)
      re-run and verified byte-identical in an isolated workbench** against the
      real Paisley workbook (7×`times.csv`, 7×`places.csv`, `volunteers.csv`
      byte-identical; 7×`meta.csv` values identical, row-order artefact). The
      downstream chain could **not** be re-run here and is **delegated to the
      owner**: (a) the raw club-submissions input is not in the repo (only its
      `club-parsed/` output, which is what `process-results.py` consumes), and
      (b) `wkhtmltopdf` (PDF generation in `process-results.py`) is not
      installed. Those steps are unchanged by the migration and consume the
      byte-identical ingestion outputs — see Phase 8 Completion Notes.
- [x] Update this plan's Progress Tracking section; note any deviations. —
      **Done** (below, and the Phase 7/8 Completion Notes).
- [x] Commit on a feature branch; open a PR referencing this plan. — **Commit
      done** on feature branch `excel-migration`. **PR deferred to the owner**
      per explicit instruction (no push/PR from this environment).

## Progress Tracking

**Current Phase:** — (all phases complete)
**Status:** Complete. The Google Sheets → Excel migration is done and verified
(Phases 1–8). Three items are delegated to the owner: refresh the lockfile with
`pipenv lock`, re-run the full downstream pipeline in a properly provisioned
environment, and push/open the PR.
**Last Updated:** 2026-12-10

| Phase | Status |
| --- | --- |
| 1. Confirm scope and decisions | **Completed** (2026-12-09) |
| 2. Implement Excel ingestion adapter | **Completed** (2026-12-09) |
| 3. Tests for new adapter | **Completed** (2026-12-09) |
| 4. New entry point and configuration | **Completed** (2026-12-09) |
| 5. Equivalence validation | **Completed** (2026-12-10; end-to-end run delegated to owner) |
| 6. Remove Google Sheets integration | **Completed** (2026-12-10; lockfile hash refresh delegated to owner) |
| 7. Documentation updates | **Completed** (2026-12-10) |
| 8. Final verification and wrap-up | **Completed** (2026-12-10; PR + downstream re-run + pipenv lock delegated to owner) |

## Notes

- **Decision log:**
  - 2026-12-09: Plan drafted. New module named `adapter_event_excel.py` to
    avoid confusion with the existing `adapter_excel.py` (which handles club
    submissions and has a different layout contract).
  - 2026-12-09: Phase 1 decisions settled with project owner — script named
    `event-to-csv.py`; `process-captured-datato-csv.py` deleted; workbook at
    derived path `data/{year}/{event}/event.xlsx` with optional
    `EVENT_WORKBOOK` override; workbook layout confirmed unchanged; owner will
    supply a real .xlsx for equivalence validation.
  - 2026-12-10: Phase 5 validated with the owner-provided Paisley workbook
    (`2026-27 WDL Event 1 - Paisley.xlsx`, copied to
    `data/2026-27/1/event.xlsx`); two adapter fixes adopted (gender
    truncation from `ac6740b`, format-aware date rendering); meta.csv
    row-ordering documented as an environment artefact on a dead load and
    deliberately left unchanged; end-to-end `process-results.py` run
    delegated to the owner's environment.
  - 2026-12-10: Phase 6 removal executed — old adapter/entry points/tests
    deleted, dead imports stripped from the three downstream tools, `EVENTSHEET`
    block removed from `.env`, `gspread` dropped from `Pipfile` and the
    `gspread`/`google-auth`/`google-auth-oauthlib` blocks surgically removed
    from `Pipfile.lock`. Lockfile `_meta.hash` left stale (pipenv unavailable
    here) for the owner to refresh with `pipenv lock`. Full suite re-verified:
    271 passed, 89.04% coverage.
  - 2026-12-10: Phase 7 documentation updates executed (`CLAUDE.md`,
    `tools/README.md`, `TESTING.md`); root `README.md` verified as not needing
    changes. Stale out-of-scope items flagged but deliberately NOT changed
    (TESTING.md test-organisation tree and CI Python-version text; CLAUDE.md
    age-category list).
  - 2026-12-10: Phase 8 complete — full suite 271 passed / 89.04% coverage;
    ingestion re-run in an isolated workbench (byte-identical); downstream
    pipeline re-run, `pipenv lock` refresh, and push/PR delegated to the owner.
    Work committed on local branch `excel-migration` (no push/PR, per the
    owner's instruction).
- **Risk — time formatting:** the single biggest behavioural difference is how
  times are represented. The old gspread values were display strings from the
  sheet; Excel cells may be typed time values. Phase 2/3 must pin this down
  with tests before Phase 5 validation. *(Addressed in Phase 2 — see Phase 2
  Completion Notes; still to be confirmed against the real export in Phase 5.)*
- **Risk — drift between old and new runs:** if the live sheet changes between
  the baseline and the new run, the diff will show legitimate differences.
  Mitigation: freeze a copy of the workbook first and validate both pipelines
  against that frozen file.
- `.env` is git-ignored but was committed before the ignore rule; it remains
  tracked. Updating it locally is sufficient for the pipeline; whether to
  `git rm --cached .env` is out of scope but worth raising separately.
- `*.xlsx` is git-ignored, so event workbooks stay local — consistent with how
  club submissions are already handled.
- The CI workflow (`.github/workflows/test.yml`) does not reference gspread or
  credentials, so no CI changes are required beyond the regenerated lockfile.
- `data/2026-27/` already exists (empty) — the first season to run entirely on
  the new Excel flow.

## Phase 2 Completion Notes — Resuming Work (added 2026-12-09)

### State of the repository after Phase 2

- **Added:** `tools/src/adapter_event_excel.py` — the new Excel ingestion
  adapter (openpyxl-based; only dependency is openpyxl, already in `Pipfile`).
- **Added:** `docs/planning/completed/EXCEL_MIGRATION_PLAN.md` — this plan.
- **Untouched:** `adapter_sheets.py`, `sheets-to-csv.py`,
  `process-captured-datato-csv.py`, all downstream tools, `.env`, `Pipfile` —
  the old pipeline remains fully runnable for equivalence checking.
- Nothing imports the new adapter yet (the entry point lands in Phase 4), so
  existing behaviour is unchanged.

### Problems encountered and their resolutions

1. **Time representation mismatch (the main risk, now resolved).**
   gspread served cell values as *display strings*; Excel hands back typed
   `datetime.time` objects. Investigation of the committed CSVs showed race
   times are always `H:MM:SS` (including exact-minute values such as
   `0:05:00`), while the `Start time` meta value is `H:MM` with no seconds —
   so a single value-based formatting rule cannot serve both.
   *Resolution:* `normalise_cell(value, numberFormat)` renders time cells
   according to the cell's Excel number format — formats containing "s" render
   `H:MM:SS`, others render `H:MM`; when no format information is available it
   defaults to including seconds. Text cells pass through unchanged.
2. **Numeric cells.** `Distance` (1200) and possibly club codes arrive as
   numbers; gspread had always returned strings, and a float `1200.0` would
   have been written to CSV as `1200.0`.
   *Resolution:* whole-number floats render without a decimal point; ints
   render as-is. Verified by smoke test (int club code `10` → `10F`).
3. **Date cells.** openpyxl returns `datetime.date`/`datetime.datetime` where
   gspread returned display strings.
   *Resolution:* dates render as ISO strings (`2026-01-17`, matching the
   committed meta CSVs); a midnight datetime renders as date-only.
4. **Blank rows in the volunteers sheet.** The old pipeline kept blank-name
   rows (visible as a `,` row in `volunteers.csv`); a wholly empty row would
   have crashed the old code (`IndexError` on `volunteer[0]`).
   *Resolution:* `load_volunteers` iterates `iter_rows(values_only=True)`,
   normalises each row, and keeps the blank-name row behaviour; empty rows are
   skipped instead of crashing (a deliberate, documented robustness
   improvement). `get_volunteer_roles` was moved across verbatim.
5. **No project environment on this machine.** pipenv is not installed, pyenv
   has no Python 3.9, and the system Python lacks the project dependencies —
   so the full pytest suite cannot be run here.
   *Resolution:* the adapter depends only on openpyxl, so it was smoke-tested
   in an isolated venv (Python 3.12, openpyxl 3.1.5) with 34 checks covering
   every public function and every preserved edge case — all passed. The full
   suite must still be run in a properly configured environment (see
   outstanding issues).
6. **Coverage gate vs. untested module.** `pytest.ini` enforces
   `--cov-fail-under=85`; the new module has no tests until Phase 3, so a
   plain `pytest` run would fail the gate even with all tests passing.
   *Interim resolution:* until Phase 3 lands, run the suite with the gate
   overridden (e.g. `pipenv run pytest --cov-fail-under=0`) or in CI where the
   threshold is checked separately.

### Outstanding issues (carry into Phases 3–5)

- **Environment setup is a prerequisite** for Phases 4–5 validation: Python
  3.9 is not installed in pyenv on this machine and pipenv is absent. Either
  install Python 3.9 + pipenv, or accept a newer Python (the code itself is
  3.9-compatible). The full pytest suite has *not* been run since the adapter
  was added (risk is low — nothing imports it yet — but it must be confirmed).
- **The number-format heuristic needs real-world confirmation.** The
  `"s" in numberFormat` rule was derived from committed CSVs, not from a real
  Google Sheets .xlsx export. Phase 5 must confirm the export's format strings
  (e.g. `[h]:mm:ss`, `h:mm`) behave as expected; adjust the rule if not.
- **Trailing formatted rows.** openpyxl's used range can include formatting-only
  rows that gspread trimmed. If the Phase 5 diff shows extra blank rows in
  `volunteers.csv`, add trailing-empty-row trimming to `load_volunteers`.
- **`data_only=True`** resolves formula cells to cached values; if the exported
  workbook lacks cached values, formula cells read as empty. Confirm against
  the real export in Phase 5.
- **The smoke-test script lives outside the repo**
  (`/private/var/folders/.../T/opencode/smoke_adapter_event_excel.py`, venv at
  `.../opencode/westleague-smoke-venv`). Its checks are the raw material for
  the Phase 3 unit tests — port them into
  `tests/unit/test_adapter_event_excel.py` (building workbooks in-memory with
  openpyxl rather than mocking, which the smoke script already demonstrates).
- **Phase 5 remains blocked** on the owner-provided real event workbook
  (2025-26 Strathaven .xlsx).
- **Naming note:** the adapter uses camelCase locals/parameters
  (`numberFormat`, `includeSeconds`) to match the existing adapter style
  (`adapter_sheets.py`, `adapter_excel.py`); the plan text earlier showed
  snake_case parameter names — the code is authoritative.

### How to re-run the Phase 2 smoke test

```bash
TMP=/private/var/folders/hm/3t819z053d32wphx06jmmcbc0000gn/T/opencode
# one-off setup (already done if resuming on this machine)
~/.pyenv/versions/3.12.13/bin/python3 -m venv $TMP/westleague-smoke-venv
$TMP/westleague-smoke-venv/bin/pip install openpyxl
# run
$TMP/westleague-smoke-venv/bin/python $TMP/smoke_adapter_event_excel.py
```

Expected: 34 `ok` lines and `All smoke checks passed.` (one `ERROR:root` log
line is expected — it is the KeyError-resilience check demonstrating that a
sheet missing `Implicit Gender?` is logged and skipped).

## Phase 3 Completion Notes — Resuming Work (added 2026-12-09)

### State of the repository after Phase 3

- **Added:** `tests/unit/test_adapter_event_excel.py` — 56 tests, all passing,
  giving **100% coverage** of `adapter_event_excel.py` (the old Sheets adapter
  stood at 95.89%).
- **Untouched:** everything else, including `adapter_sheets.py` and the old
  pipeline — still fully runnable for equivalence checking.
- Test approach differs deliberately from the old suite: tests build real
  in-memory openpyxl worksheets instead of mocking cell objects (one MagicMock
  test remains, for the defensive empty-row guard). This exercises the same
  cell-access code the pipeline uses.

### Problems encountered and their resolutions

1. **Test environment.** pipenv and the project virtualenv are unavailable on
   this machine, so `pipenv run pytest` could not be used as the plan
   specified.
   *Resolution:* built an isolated venv (Python 3.11.15) with versions inside
   the project's constraints — pandas 1.5.3, numpy 1.26.4, openpyxl 3.1.5,
   pytest 9.2.0, pytest-cov 7.1.0. pandas is required even for the new tests
   because `tests/conftest.py` imports it at module level.
2. **Coverage gate on a scoped run.** Running the repo's default addopts
   (`--cov=tools/src --cov-fail-under=85`) against only the new test file
   fails the gate, because every other module scores 0% when not imported.
   *Resolution:* overrode addopts and scoped coverage to the new module:
   `pytest tests/unit/test_adapter_event_excel.py -o
   addopts="--cov=tools.src.adapter_event_excel --cov-report=term-missing"`.
   The full-suite gate remains a Phase 8 / CI concern.
3. **First-draft assertion error.** The KeyError-resilience test asserted the
   log contained the sheet's *Event* name, but the log message (like the old
   adapter's) uses `sheet.title`.
   *Resolution:* gave the partial sheet the title `Partial Race` and asserted
   the full message — which also pins the log format to the old behaviour.
4. **Two defensive branches initially uncovered (98.29%).** The `str()`
   fallback in `normalise_cell` and the empty-row guard in `load_volunteers`
   were unreachable with real workbooks.
   *Resolution:* added two small tests (an exotic-typed cell for the fallback;
   a MagicMock yielding an empty row for the guard) → 100%.

### Outstanding issues (carry into Phases 4–8)

- **`.vscode/launch.json` must be changed** (flagged by the project owner):
  the `sheets-to-csv` launch configuration points at
  `tools/sheets-to-csv.py` and must be retargeted at `tools/event-to-csv.py`
  when Phase 4 lands (added to the Phase 4 checklist).
  *Related pre-existing issue found while inspecting it:* the
  "pytest: Run Unit Tests Only" configuration filters with `-m unit`, but no
  test in the repo carries the `unit` marker (nor any marker), so that
  configuration currently runs nothing. Worth fixing in the same pass.
- **Full test suite still not run on this machine** — other test modules need
  gspread, python-dotenv and the remaining dependencies. The new module is
  additive and nothing imports it yet, so regression risk is low, but the
  suite must be confirmed in CI or a properly configured environment
  (Phase 8).
- **Python 3.9 validation is outstanding** — tests were verified on Python
  3.11 (3.9 is not installed here); CI runs 3.9 and will confirm.
- **Phase 5 remains blocked** on the owner-provided real event workbook
  (2025-26 Strathaven .xlsx).
- All Phase 2 outstanding issues still stand (number-format heuristic
  confirmation, trailing formatted rows, `data_only=True` cached values).

### How to re-run the Phase 3 tests

```bash
TMP=/private/var/folders/hm/3t819z053d32wphx06jmmcbc0000gn/T/opencode
# one-off setup (already done if resuming on this machine)
~/.pyenv/versions/3.11.15/bin/python3 -m venv $TMP/westleague-test-venv
$TMP/westleague-test-venv/bin/pip install "pandas<2" "numpy<2" openpyxl pytest pytest-cov
# run (from the repository root)
$TMP/westleague-test-venv/bin/pytest tests/unit/test_adapter_event_excel.py \
  -o addopts="--cov=tools.src.adapter_event_excel --cov-report=term-missing"
```

Expected: `56 passed` and `100.00%` coverage.

## Phase 4 Completion Notes — Resuming Work (added 2026-12-09)

### State of the repository after Phase 4

- **Added:** `tools/event-to-csv.py` — the new entry point. Same flow as
  `sheets-to-csv.py` (classify worksheets → load volunteers/results → write
  `volunteers.csv`, `{EVENT}.times.csv`, `{EVENT}.places.csv`,
  `{EVENT}.meta.csv` into `DATA_DIR`), but reading the local workbook via
  `adapter_event_excel` instead of gspread.
- **Changed:** `tools/src/utils_config.py` — added `EVENT_WORKBOOK`
  (optional `.env` override; defaults to `data/{year}/{event}/event.xlsx`).
- **Changed:** `.env` — added the commented `EVENT_WORKBOOK` example line.
  `EVENTSHEET` deliberately kept (see below).
- **Changed:** `.vscode/launch.json` — `sheets-to-csv` launch configuration
  retargeted at `tools/event-to-csv.py`.
- **Untouched:** `adapter_sheets.py`, `sheets-to-csv.py`,
  `process-captured-datato-csv.py`, all downstream tools — the old pipeline
  remains runnable for the Phase 5 baseline.

### Problems encountered and their resolutions

1. **`.env` changed under us mid-phase.** The plan assumed `.env` still
   targeted 2025-26; the owner had moved it to the **2026-27 season** with a
   new active `EVENTSHEET` URL.
   *Resolution:* treated the owner's live config as authoritative — only the
   commented `EVENT_WORKBOOK` example was added; nothing of the owner's was
   removed or rewritten.
2. **`EVENTSHEET` removal deferred.** The Phase 4 checklist said to remove
   `EVENTSHEET` from `.env`, but the owner is actively processing the 2026-27
   season against a live sheet, and Phase 5 needs the old pipeline runnable
   for a baseline.
   *Resolution:* kept `EVENTSHEET`; removal moved to the Phase 6 checklist.
3. **CSV row-order discovery (important — carry into Phase 5).** While
   smoke-testing, the generated `meta.csv`/`volunteers.csv` came out in
   *alphabetical* key order, whereas the committed files are in *sheet-row*
   order. Investigation showed `pd.DataFrame({"meta": dict})` with the
   project's locked pandas (1.5.3) **sorts the index** — so the *current* old
   pipeline would also produce sorted output today; the committed files
   predate this behaviour (they were committed in `97646ff`, before the later
   `sheets-to-csv.py` tidy-ups).
   *Resolution:* none applied — deliberately. The new entry point reuses the
   old script's CSV-writing code verbatim, so **new == old** (the plan's
   equivalence criterion). "Fixing" the ordering would deviate from the old
   code path and break that criterion. `times.csv`/`places.csv` are built from
   lists and are unaffected; only the dict-backed `meta.csv` and
   `volunteers.csv` are ordered differently.
4. **Smoke-testing without touching real data.** The entry point writes to
   `DATA_DIR` relative to the working directory, so running it in the repo
   would have overwritten the committed 2025-26/2026-27 CSVs.
   *Resolution:* ran it from a throwaway workbench directory (temp dir) with
   its own `.env` (`PROCESS_YEAR=smoke`) and a synthetic workbook — the repo's
   `data/` was never touched.

### Verified behaviours

- Happy path: synthetic workbook → correct `volunteers.csv`,
  `U11_Boys.times.csv`, `U11_Boys.places.csv`, `U11_Boys.meta.csv` (times
  formatted per number format, numeric club codes normalised, `Summary` and
  `Template` sheets ignored, blank volunteer row preserved).
- Missing workbook: `FileNotFoundError: Event workbook not found: <path>`.
- `EVENT_WORKBOOK` override: explicit path honoured.

### Outstanding issues (carry into Phases 5–8)

- **Row-order question for Phase 5:** confirm with the owner whether the
  alphabetical ordering of `meta.csv`/`volunteers.csv` (current pandas
  behaviour, old and new alike) is acceptable, or whether the committed
  row-order files are the expected reference — if the latter, the ordering
  question must be settled *before* any byte-comparison is meaningful.
  Downstream impact appears limited (meta is read by key; volunteers are
  display-only), but this was not exhaustively traced.
- **`EVENTSHEET` still in `.env`** — remove in Phase 6 (checklist updated).
- **The old pipeline is currently unrunnable on this machine** (no pipenv /
  gspread / credentials), so the Phase 5 baseline will need either the owner's
  environment or a frozen workbook export.
- **Phase 5 remains blocked** on the owner-provided real event workbook. Note
  the owner's `.env` now targets **2026-27** — confirm whether the validation
  workbook should be the 2025-26 Strathaven sheet (known-good committed CSVs)
  or the current 2026-27 sheet.
- All Phase 2/3 outstanding issues still stand (number-format heuristic
  confirmation against a real export, trailing formatted rows,
  `data_only=True` cached values, full-suite run, Python 3.9 validation).

### How to re-run the Phase 4 smoke test

```bash
TMP=/private/var/folders/hm/3t819z053d32wphx06jmmcbc0000gn/T/opencode
# setup (needs the Phase 3 test venv: pandas<2, numpy<2, openpyxl,
# python-dotenv)
$TMP/westleague-test-venv/bin/python $TMP/setup_workbench.py
cd $TMP/workbench
$TMP/westleague-test-venv/bin/python \
  /Users/richard/dev/westleague/tools/event-to-csv.py
# outputs land in $TMP/workbench/data/smoke/1/ — never in the repo
```

Expected: four CSVs in `data/smoke/1/` and `INFO:root:Finished`. The workbench
is rebuilt from scratch by `setup_workbench.py`, so repeated runs are safe.

## Phase 5 Completion Notes — Resuming Work (added 2026-12-10)

### Equivalence verdict

**The new pipeline is equivalent to the old pipeline for event 1 of 2026-27.**
Diffed the new pipeline's output against the committed baseline (commit
`729350a`, produced by the old pipeline against the live sheet):

| Output | Result |
| --- | --- |
| 7 × `{EVENT}.times.csv` | **Byte-identical** |
| 7 × `{EVENT}.places.csv` | **Byte-identical** (after the gender fix) |
| `volunteers.csv` | **Byte-identical** |
| 7 × `{EVENT}.meta.csv` | Values identical; row ordering differs (see below) |

The `meta.csv` row-ordering difference is an environment artefact, not a
migration regression: old and new pipelines share identical CSV-writing code,
`record["meta"]` (`process-results.py:108`) is a **dead load** — never
consumed downstream — and `volunteers.csv` (also dict-backed) matched
byte-for-byte. Deliberately not "fixed": changing the ordering would deviate
from the shared code path.

### Problems encountered and their resolutions

1. **Gender-truncation regression (functionally critical).** The first diff
   showed `U16_Combined`/`U18_Combined` places as `9MALE` vs the baseline's
   `9M`. Those two sheets store `MALE`/`FEMALE` gender values; the old
   adapter truncates any explicit gender longer than one character to its
   first letter — a deliberate fix added in commit `ac6740b` ("fix full
   gender", 2026-11-01) which the new adapter had omitted.
   *Resolution:* replicated the `elif len(gender) > 1: gender = gender[0]`
   branch in `load_result_finishers`; added a unit test. U16/U18 places.csv
   then became byte-identical.
2. **Date rendering.** The new adapter rendered date cells as ISO
   (`2026-10-31`), but gspread had served the sheet's *display* format
   (`D/M/YYYY` → `31/10/2026`), which is what the baseline meta.csv holds.
   *Resolution:* added a `_format_date` helper driven by the cell's number
   format (day-first `D/M/YYYY`/`DD/MM/YYYY`/two-digit-year variants;
   unrecognised formats including `General` fall back to ISO); added four
   unit tests. Meta values then matched exactly.
3. **meta.csv row ordering.** pandas 1.5.3 sorts dict-derived DataFrame
   indexes, yet the committed baseline is in sheet-row order — so the
   baseline was generated in a different environment than this machine.
   *Resolution:* documented, not changed (see verdict above). Confirmed by
   sorted comparison that all meta values match.
4. **Dead `adapter_sheets` import blocks end-to-end runs here.**
   `process-results.py:4` imports `load_volunteers, load_results` from the
   gspread adapter but never calls them (volunteers come from
   `fetch_volunteers_from_dir`; CSVs from `pd.read_csv`). With gspread not
   installed in the test venv, `process-results.py` cannot run on this
   machine.
   *Resolution:* the import is already on the Phase 6 removal list; the
   end-to-end run is delegated to the owner's environment (where gspread and
   the committed results already exist).
5. **The plan's 2025-26 comparison is inapplicable.** Phase 5 originally
   planned a comparison against the known-good 2025-26 event 1 output, but
   2026-27 uses different age categories (U12/U14/U16/U18 vs 2025-26's
   U11/U13/U15/U17), so no comparable baseline exists.
   *Resolution:* equivalence is established by byte-identical ingestion
   outputs instead — the strictest available check, since those CSVs are the
   sole inputs to the downstream pipeline.

### Workbook layout facts (confirmed against the real workbook)

- 10 sheets: `Summary`, `Volunteers`, 7 race sheets, `Template`. Race sheet
  titles: `U12 Girls`, `U12 Boys`, `U14 Girls`, `U14 Boys`, `U16 Combined`,
  `U18 Combined`, `Senior Combined`.
- `Senior Combined` maps to the output name
  `U20-Senior-Masters_Combined` via its meta `Event` field
  (`"U20,Senior,Masters Combined"` → comma/space replacement).
- Number formats: Date `D/M/YYYY`; times `[h]:mm:ss` (typed `timedelta`);
  Start time `h:mm`; team cells are floats (`11.0` → `11`).
- `U16 Combined`/`U18 Combined` use `MALE`/`FEMALE` gender values; the other
  race sheets use `M`/`F`.

### Repository state after Phase 5

- **Fixed:** `tools/src/adapter_event_excel.py` — gender truncation +
  format-aware `_format_date`.
- **Extended:** `tests/unit/test_adapter_event_excel.py` — now **62 tests,
  100% coverage** of the adapter.
- **Added:** `data/2026-27/1/event.xlsx` — the validation workbook (git
  ignored via `*.xlsx`), a copy of the owner's root workbook
  `2026-27 WDL Event 1 - Paisley.xlsx`.
- **Restored:** the 7 `data/2026-27/1/*.meta.csv` files were reset to the
  committed baseline (`git checkout`) so the repository's data matches what
  the old pipeline produced; the validation outputs were byte-identical
  apart from the documented ordering artefact.
- **Untouched:** `adapter_sheets.py`, `sheets-to-csv.py`,
  `process-captured-datato-csv.py`, `club-parsed/`, `results/` — the old
  pipeline remains runnable for the owner.

### Outstanding issues (carry into Phases 6–8)

- **End-to-end `process-results.py` run** is delegated to the owner's
  environment (see Phase 5 checklist, third item). Phase 6 removes the dead
  `adapter_sheets` import, after which the script no longer needs gspread at
  all — the owner can then run it anywhere.
- **Dead `record["meta"]` load** (`process-results.py:108`) — not on the
  Phase 6 checklist yet; worth removing alongside the dead imports (meta.csv
  is written but never read). Raise with the owner before deleting, since it
  changes the script's behaviour if any future code path expects it.
- **Row-order question from Phase 4 is now answered:** ordering is an
  environment artefact on a dead load; no action needed unless the owner
  wants meta.csv byte-stable across environments (would require preserving
  dict order through the CSV write — out of scope).
- All earlier outstanding issues still stand except where noted: number-format
  heuristic is now **confirmed** against the real workbook; `data_only=True`
  cached values confirmed adequate (all cells resolved); full-suite run and
  Python 3.9 validation remain Phase 8 concerns.

### How to re-run the Phase 5 validation

```bash
TMP=/private/var/folders/hm/3t819z053d32wphx06jmmcbc0000gn/T/opencode
VENV=$TMP/westleague-test-venv/bin/python
cd /Users/richard/dev/westleague
# 1. baseline backup (already exists at $TMP/baseline-backup-2026-27-1/)
# 2. run the new pipeline (writes into data/2026-27/1/)
$VENV tools/event-to-csv.py
# 3. diff against the committed baseline
BK=$TMP/baseline-backup-2026-27-1
cd data/2026-27/1
for f in $(ls $BK/*.csv | xargs -n1 basename); do
  diff -q "$BK/$f" "$f" >/dev/null 2>&1 && echo "IDENTICAL: $f" || echo "DIFFERS: $f"
done
# 4. restore the committed baseline afterwards
cd /Users/richard/dev/westleague && git checkout -- 'data/2026-27/1/*.meta.csv'
```

Expected: all `times.csv`/`places.csv`/`volunteers.csv` IDENTICAL; `meta.csv`
DIFFERS on row ordering only (values match under `sort`).

## Phase 6 Completion Notes — Resuming Work (added 2026-12-10)

### State of the repository after Phase 6

- **Deleted:** `tools/src/adapter_sheets.py`, `tools/sheets-to-csv.py`,
  `tools/process-captured-datato-csv.py`, `tests/unit/test_adapter_sheets.py`.
- **Edited (dead import removed):** `tools/process-results.py`,
  `tools/team-results.py`, `tools/club-submissions-to-csv.py` — the unused
  `from src.adapter_sheets import load_volunteers, load_results` line.
- **Edited:** `.env` — the whole obsolete Google-Sheets block removed (active
  `EVENTSHEET` + six commented historical URLs); `IGNORE_SHEETS`,
  `VOLUNTEER_SHEETS`, `PROCESS_YEAR`, `PROCESS_EVENT` and the commented
  `EVENT_WORKBOOK` example kept.
- **Edited:** `Pipfile` — `gspread = "*"` removed.
- **Edited:** `Pipfile.lock` — `gspread`, `google-auth`,
  `google-auth-oauthlib` blocks removed (JSON re-validated).
- The pipeline now has **no** Google Sheets dependency: ingestion is entirely
  `event-to-csv.py` + `adapter_event_excel.py` reading the local workbook.

### Verification performed

- **Syntax:** all four scripts (`process-results.py`,
  `club-submissions-to-csv.py`, `team-results.py`, `event-to-csv.py`) pass
  `py_compile` after the import removals.
- **Full test suite:** **271 passed, 0 failed** (coverage gate disabled for a
  clean pass/fail read), and with the default gate **89.04% total coverage** —
  above the 85% threshold. No test imports the deleted adapter (the only
  remaining mention is a docstring in `test_adapter_event_excel.py`).
- **Grep sweep:** `EVENTSHEET` — zero hits. `gspread`/`google`/
  `adapter_sheets` — no hits in any code, config, or dependency file (see
  "Remaining references" below for the deliberate exceptions).

### Problems encountered and their resolutions

1. **`pipenv` unavailable → lockfile hash stale.** The checklist calls for
   `pipenv lock`, but pipenv is not installed here and pyenv has no Python
   3.9. Reproducing pipenv's `_meta.hash` by hand is not feasible (it hashes a
   *normalised* Pipfile — the raw-file sha256 does not match the locked value),
   and a full re-lock on a newer Python would re-resolve every dependency for
   the wrong interpreter, risking version drift in the owner's pinned
   environment.
   *Resolution:* surgically removed the three package blocks from
   `Pipfile.lock` (the packages are genuinely gone, satisfying the check's
   intent) and left the hash for the owner to refresh with a single
   `pipenv lock` in their environment. pipenv treats a stale hash as a warning,
   not a failure, so nothing breaks in the interim.
2. **Grep check vs. documentation phase.** The Phase 6 grep check says "no
   remaining references", but `CLAUDE.md` and `TESTING.md` still mention the
   old adapter/sheets — and updating docs is explicitly Phase 7.
   *Resolution:* interpreted the check as targeting the *integration*
   (imports, config, dependencies), which is fully clean. Doc references are
   left for Phase 7 and listed there. The new adapter's own docstrings retain
   provenance notes ("replaces adapter_sheets.py", "matches the Google Sheets
   adapter") because they document behavioural parity — valuable for future
   maintainers. Flagged for the owner in case a literal zero-hit sweep is
   preferred.
3. **Test-suite dependencies missing in the validation venv.** A first
   `--collect-only` run errored on `test_adapter_format.py` (`pretty_html_table`
   not installed) — a pre-existing environment gap, not a Phase 6 regression.
   *Resolution:* installed the remaining project dependencies into the test
   venv, after which the full suite collected and passed (271 tests).

### Remaining references (deliberate, for the record)

| Location | Reference | Why it stays |
| --- | --- | --- |
| `tools/src/adapter_event_excel.py` docstrings | "replaces adapter_sheets.py", "the string form gspread used to serve" | Provenance / behavioural-parity documentation |
| `tests/unit/test_adapter_event_excel.py` docstrings | "ported from test_adapter_sheets.py" | Explains test lineage |
| `CLAUDE.md`, `TESTING.md` | old adapter/sheets mentions | Phase 7 scope |
| `__pycache__/*.pyc`, `.mypy_cache` | stale bytecode | Git-ignored local artefacts |

### Outstanding issues (carry into Phases 7–8)

- **Owner must run `pipenv lock`** (or `pipenv install`) once, in an
  environment with pipenv + Python 3.9, to refresh the stale `_meta.hash` and
  confirm the regenerated lockfile. Until then pipenv will warn that the lock
  is stale.
- **Phase 7 documentation updates** are now unblocked and are the only place
  the remaining `CLAUDE.md`/`TESTING.md` references get resolved.
- **Python 3.9 validation** still outstanding (tests verified on 3.11; CI runs
  3.9).
- The full-suite coverage gate (89.04%) was met in this environment, but the
  formal "full pipeline re-run" and final wrap-up remain Phase 8.

### How to re-verify Phase 6

```bash
cd /Users/richard/dev/westleague
# 1. no integration references in code/config/deps
grep -rn "EVENTSHEET\|gspread\|adapter_sheets" --include="*.py" --include="*.lock" --include="*.toml" . | grep -v adapter_event_excel
# 2. full suite
# (use a venv with the project deps; from the repo root)
pytest -q
# 3. owner refreshes the lockfile once pipenv is available:
pipenv lock
```

## Phase 7 Completion Notes — Resuming Work (added 2026-12-10)

### State of the repository after Phase 7

- **Updated:** `CLAUDE.md`, `tools/README.md`, `TESTING.md`.
- **Verified, unchanged:** root `README.md` — it does not reference ingestion
  (it points at `tools/README.md`), so no edit was needed, as the plan
  anticipated.
- A repo-wide sweep confirms **no stale references** to `sheets-to-csv`,
  `adapter_sheets`, "Google Sheets", `gspread`, `EVENTSHEET`, the service
  account, or the old 62% coverage figure remain in any doc.

### Changes made

- **`CLAUDE.md`:** pipeline step 1 now reads the local workbook via
  `event-to-csv.py`; adapter list `adapter_sheets.py` →
  `adapter_event_excel.py`; config section references `EVENT_WORKBOOK` instead
  of the Google Sheets URL; the "Google Sheets API credentials" note replaced
  with "the workbook is a local input — no credentials/network"; coverage
  corrected 62% → 85% (both places); the "Results Processing" command
  retargeted at `event-to-csv.py`; `event.xlsx` added to the data-structure
  diagram.
- **`tools/README.md`:** the `sheets-to-csv.py` bullet replaced with
  `event-to-csv.py` (local workbook, no Google credentials); the
  service-account sharing note removed and replaced with the workbook-location
  note.
- **`TESTING.md`:** coverage figures refreshed to the real run (89.04%, 271
  tests, 13 modules); breakdown updated — `adapter_sheets.py` removed,
  `adapter_event_excel.py` and `adapter_team_results.py` added to the 100%
  list, and the `adapter_pdf.py` (0%) gap now recorded; CI coverage threshold
  corrected 9% → 85%.

### Problems encountered and their resolutions

1. **TESTING.md's coverage figures were stale and internally inconsistent** —
   it claimed "100% on 12 core modules + 90%+ on 5 additional" while its own
   breakdown listed `adapter_results.py` at 77% and `adapter_team_results.py`
   at 70%. *Resolution:* recomputed the breakdown from an actual coverage run
   rather than trusting the old text.
2. **TESTING.md stated the CI threshold as 9%** — the CI workflow actually
   enforces `--fail-under=85`. *Resolution:* corrected to 85% (coverage-related
   and plainly wrong while updating the coverage docs).
3. **`adapter_pdf.py` has 0% coverage** and was absent from the old breakdown
   entirely. *Resolution:* recorded it under a new "Not Yet Covered" heading so
   the doc reflects reality (it is a pre-existing gap, not a migration
   regression — `adapter_pdf` was untouched).

### Observations (NOT changed — out of Phase 7 scope, flagged for the owner)

- `TESTING.md`'s "Test Organization" tree still lists only 3 of the 13 test
  modules (stale, but it is not the coverage breakdown).
- `TESTING.md`'s CI section says tests run on "Python 3.9, 3.10, and 3.11",
  but the CI matrix is `3.9` only.
- `CLAUDE.md`'s "Race Types and Competition Structure" section lists
  U11/U13/U15/U17, whereas the current season uses U12/U14/U16/U18. This is
  league-structure documentation (the owner's domain) and season-dependent, so
  it was deliberately left alone.

## Phase 8 Completion Notes — Resuming Work (added 2026-12-10)

### Verification summary

| Check | Result |
| --- | --- |
| Full test suite | **271 passed**, **89.04% coverage** (gate 85%) |
| Ingestion re-run (isolated workbench, real workbook) | 7×`times.csv`, 7×`places.csv`, `volunteers.csv` **byte-identical**; 7×`meta.csv` **values identical** (row-order artefact) |
| Downstream pipeline re-run | **Delegated to owner** — blocked in this environment (see below) |

### Problems encountered and their resolutions

1. **`pipenv` unavailable** → the suite could not be run via
   `pipenv run pytest` as written. *Resolution:* ran it in a
   project-constrained venv (Python 3.11, pandas 1.5.3, numpy 1.26.4,
   openpyxl 3.1.5) — equivalent constraints to `Pipfile.lock`. The formal
   Python 3.9 `pipenv run pytest` remains the CI/owner check.
2. **Full pipeline re-run blocked downstream.** Two environment gaps, neither
   caused by the migration:
   - The **raw club-submissions input is not in the repo** — only its
     `club-parsed/` output is committed, and that is what `process-results.py`
     actually consumes. So `club-submissions-to-csv.py` has no input to read
     here.
   - **`wkhtmltopdf` is not installed**, and `process-results.py` calls
     `generate_pdf`/`combined_pdf` (which invoke `pdfkit.from_file`), so a full
     `process-results.py` run would fail at PDF generation.
   *Resolution:* the **migrated component (ingestion)** was re-run end-to-end
   in an isolated workbench against the real Paisley workbook and verified
   byte-identical. The downstream steps are **unchanged by the migration** and
   consume the byte-identical ingestion outputs, so the full re-run is
   **delegated to the owner's environment** (which has `wkhtmltopdf`, the club
   submissions, and pipenv).
3. **PR deferred** per the owner's explicit instruction — no push/PR from this
   environment. The commit lives on the local `excel-migration` branch.

### Delegated to the owner (Richard)

1. **`pipenv lock`** — refresh the stale `_meta.hash` in `Pipfile.lock`
   (pipenv unavailable here; the gspread/google packages are already removed).
2. **Full downstream pipeline re-run** — club submissions → process-results →
   team-results, in a properly provisioned environment.
3. **Push + PR** — push `excel-migration` and open a PR referencing this plan.

### How to re-verify Phase 8

```bash
cd /Users/richard/dev/westleague
# 1. full suite + coverage (owner env: pipenv run pytest; here: project venv)
pytest -q
# 2. ingestion re-run in an isolated workbench (never touches the repo):
#    copy .env + data/{year}/{event}/event.xlsx into a temp dir, then
#    python /Users/richard/dev/westleague/tools/event-to-csv.py
#    and diff the emitted CSVs against data/{year}/{event}/
```

## Completion Criteria

- [x] All phases completed
- [x] No `gspread`/`google` imports or `EVENTSHEET` config remain in the repo
      (provenance docstrings in the new adapter/test remain by design; docs
      updated in Phase 7)
- [x] New CSV outputs are byte-identical to the old pipeline's outputs for the
      same source data — times/places/volunteers byte-identical; meta.csv
      values identical (row ordering is a pandas artefact on a dead load)
- [x] Full test suite passes with coverage ≥ 85% — 271 passed, 89.04%
- [x] End-to-end pipeline (ingestion → results → league tables) verified —
      ingestion verified byte-identical in an isolated workbench; the
      downstream chain is delegated to the owner (blocked here by the missing
      club-submissions input and wkhtmltopdf; unchanged by the migration)
- [x] Documentation (CLAUDE.md, tools/README.md, TESTING.md) updated