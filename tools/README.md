# Tools

* [club-submissions-to-csv.py](club-submissions-to-csv.py) - Converts submitted spreadsheets (Excel) into CSV, which are written to [../data/2022-23/1/club-parsed](../data/.../club-parsed). 
* [event-to-csv.py](event-to-csv.py) - Reads the local event workbook (.xlsx) and writes tabulated timer, finish position, metadata and volunteer data into CSVs. Writes out to [../data/2022-23/1/](../data/.../event)
* [process-results.py](process-results.py) - Uses CSVs produced by previous steps to calculate event results, with reference to adjustments stored in [../data/adjustments/2022-23/1](../data/adjustments/...)
* [team-results.py](team-results.py) - Aggregates event results from the current league year, to produces league tables and summaries.

# Notes 

* Requires Python 3.14 — the only prerequisite is [uv](https://docs.astral.sh/uv/); `uv sync` provisions the interpreter and installs the dependencies
* Run: `uv run python ./tools/<script>.py`
* Single entry point: `make` (from the repo root) runs the whole pipeline; `make test` runs the test suite; `make help` lists the targets. The manual steps below are what `make` runs
* New to processing an event? Follow the step-by-step guide: [docs/PROCESSING-A-NEW-EVENT.md](../docs/PROCESSING-A-NEW-EVENT.md)
* Processing steps:
  * Create [.env](../.env.example) from the template if you don't have one (`cp .env.example .env`); it is not tracked by git. Set `PROCESS_YEAR`/`PROCESS_EVENT` there
  * Load event workbook: Run: `tools/event-to-csv.py`
    * Reads the event workbook at `data/{year}/{event}/club-submissions/event.xlsx` (or the `EVENT_WORKBOOK` override); no Google credentials or network access needed. Submission workbooks (`.xlsx`) live in the same `club-submissions/` directory and are tracked in git (2026-27 season; see `.gitignore`)
  * If staged club results available, run: `tools/club-submissions-to-csv.py`
  * Run: `tools/process-results.py` and review initial output
    * Add adjustments if required
    * Review initial errors, eg. Time sequence/transcription issues, correct and re-download/process
    * PDF outputs need a `wkhtmltopdf`-compatible executable (eg. PDFKiln on macOS); set `GENERATE_PDF=false` in `.env` to skip them where none exists (eg. CI, Windows)
    * Set `PDF_FOOTER_TIMESTAMP=false` in `.env` to drop the footer's updated-time stamp, so regenerated PDFs are byte-identical between runs

## For totals across season

* Run: `tools/team-results.py`

## Future direction

* Submission workbooks are now tracked, so a future initiative could run events incrementally on GitHub as club submissions arrive (a workflow triggered on changes under `data/*/*/club-submissions/`). Deliberately out of scope for now; today's layout is its prerequisite.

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

Log from a previous season (age groups used before 2026-27):

```
(westleague) ➜  westleague git:(main) tools/process-results.py 
DEBUG:root:Processing: U13_Boys
DEBUG:root:No adjustments for U13_Boys
DEBUG:root:Processing: U11_Boys
INFO:root:Added new time record at 7
DEBUG:root:Processing: U15_Combined
DEBUG:root:No adjustments for U15_Combined
DEBUG:root:Processing: U13_Girls
DEBUG:root:Adjustment of remove ignored
DEBUG:root:Processing: U11_Girls
INFO:root:Added new time record at 20
INFO:root:Added new time record at 20
INFO:root:Added new time record at 32
INFO:root:Added new time record at 38
DEBUG:root:Processing: U17_Combined
INFO:root:Changing recorded club for place 12 from 47M to 57M
DEBUG:root:Adjustment of 57 ignored
ERROR:root:Insufficient names for club 36 in event U17_Combined
DEBUG:root:Processing: U20-Senior-Masters_Combined
INFO:root:Changing recorded club for place 101 from 22M to 2M
DEBUG:root:Adjustment of 2 ignored
INFO:root:Remove finishing position 120
INFO:root:Finished
```