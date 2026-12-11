# Tools

*New to the repo? See [docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md) for setup and how the pipeline fits together.*

* [club-submissions-to-csv.py](club-submissions-to-csv.py) - Converts submitted spreadsheets (Excel) into CSV, which are written to `data/<season>/<event>/club-parsed/`.
* [event-to-csv.py](event-to-csv.py) - Reads the local event workbook (.xlsx) and writes tabulated timer, finish position, metadata and volunteer data into CSVs. Writes out to `data/<season>/<event>/`
* [process-results.py](process-results.py) - Uses CSVs produced by previous steps to calculate event results, with reference to adjustments stored in `data/adjustments/<season>/<event>/`
* [team-results.py](team-results.py) - Aggregates event results from the current league year, to produces league tables and summaries.

# Notes 

* Requires Python 3.14 — the only prerequisite is [uv](https://docs.astral.sh/uv/); `uv sync` provisions the interpreter and installs the dependencies
* Run: `uv run python ./tools/<script>.py`
* Single entry point: `make` (from the repo root) runs the whole pipeline; `make test` runs the test suite; `make clean` removes the generated results for the configured event/season (it refuses if any of them have uncommitted changes); `make help` lists the targets. The manual steps below are what `make` runs
* New to processing an event? Follow the step-by-step guide: [docs/PROCESSING-A-NEW-EVENT.md](../docs/PROCESSING-A-NEW-EVENT.md)
* [fetch-submissions.py](fetch-submissions.py) - Also runnable as `make fetch`. Pulls newly-uploaded club submission workbooks from the league website (rsync over SSH), matches each to a club (form userdata + filename vs `data/reference/clubs.csv`), stages them as `<club>.<stem>.xlsx` under `data/{year}/{event}/club-submissions/` and `git add`s them. Fetches only uploads since its last run by default. Never commits/pushes. See the guide's §3b
* Processing steps:
  * Create [.env](../.env.example) from the template if you don't have one (`cp .env.example .env`); it is not tracked by git. Set `PROCESS_YEAR`/`PROCESS_EVENT` there
  * Load event workbook: Run: `tools/event-to-csv.py`
    * Reads the event workbook at `data/{year}/{event}/club-submissions/event.xlsx` (or the `EVENT_WORKBOOK` override); no Google credentials or network access needed. Submission workbooks (`.xlsx`) live in the same `club-submissions/` directory and are tracked in git (2026-27 season; see `.gitignore`)
  * If staged club results available, run: `tools/club-submissions-to-csv.py`
  * Run: `tools/process-results.py` and review initial output
    * Add adjustments if required
    * Review initial errors, eg. Time sequence/transcription issues, correct and re-download/process
    * PDF outputs need a `wkhtmltopdf`-compatible executable (on macOS the PDFKiln shim — see [docs/MACOS.md](../docs/MACOS.md); on Linux install it from the distro — see [docs/LINUX.md](../docs/LINUX.md); on Windows there is no shim — see [docs/WINDOWS.md](../docs/WINDOWS.md)); set `GENERATE_PDF=false` in `.env` to skip them where none exists
    * Set `PDF_FOOTER_TIMESTAMP=false` in `.env` to drop the footer's updated-time stamp, so regenerated PDFs are byte-identical between runs

## For totals across season

* Run: `tools/team-results.py`

## Automated in CI

* The `Generate results` workflow ([`.github/workflows/results.yml`](../.github/workflows/results.yml)) regenerates an event's results (PDFs included) and the README event block when submissions (`data/*/*/club-submissions/`) or adjustments land on a branch, commits them back to the branch and opens a PR to `main` (merge = publish via Pages). Controlled by exclusion via [`ci-control.toml`](../ci-control.toml) — anything unlisted is processed. Plan and evidence: [docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](../docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md)

# Outline intent

* See [top-level README](../README.md) for overall approach

# Coding apologies/TODO

* This is an early first draft; it needs some reflection and tidying. 
* Started with a loose hexagonal architecture intent, but it fell apart in order to get things turned around. 
* There's a few overlapping constants and variables
* The pandas logic is generally creating copies of Dataframes for clarity. This could be improved.

# Still to do

* Graphs! Statistic! Prettyness
 * [@bazzargh](https://github.com/bazzargh/) suggested looking at [Datasette](https://datasette.io/), which does seem quite tasty

# Example run

A full `make` run prints a compact transcript — step banners, per-step file
counts, warnings/errors, and elapsed time (roughly 30 lines):

```
INFO: ==> Ingest event workbook (data/2026-27/1/club-submissions/event.xlsx)
INFO: Processing race: U12_Girls
...
INFO: Wrote 22 files to data/2026-27/1
INFO: ==> Ingest event workbook done in 0.2s
INFO: ==> Parse club submissions (data/2026-27/1/club-submissions)
INFO: No submissions found in 17.calderglen.xlsx
INFO: Parsed 23 club files, wrote 82 race submissions to data/2026-27/1/club-parsed
INFO: ==> Process results (data/2026-27/1)
WARNING: Race U12_Boys: no club submission received for: 17 Calderglen Harriers, 34 Kilbarchan AAC, 37 Law & District AAC, 40 Motherwell AC
...
INFO: ==> Process results done in 11.1s — 7 races
INFO: ==> Build league standings (results/provisional/2026-27)
INFO: Wrote standings for 16 competitions, club position summary and 4 breakouts to results/provisional/2026-27/teamStandings
INFO: ==> Build league standings done in 0.1s — 1 event(s), 16 competitions
```

How to read it:

- **INFO** lines are progress and counts — a healthy run is just these.
- **WARNING** lines are problems with the *data*: usually a club that has not
  submitted yet, or whose submission needs attention (too many submissions,
  insufficient names, a mismatched gender). They do not stop the run — chase
  the clubs, then re-run.
- **ERROR** means the tool itself failed (unreadable workbook or submission
  file, unexpected error). The tool exits non-zero and `make` stops, so the
  later steps do not produce stale output.
- Set `LOG_LEVEL=DEBUG` in the environment for per-record, per-file detail,
  eg. `LOG_LEVEL=DEBUG uv run python ./tools/process-results.py`
  (default: `INFO`).
