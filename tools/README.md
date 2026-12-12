# Tools

The pipeline entry-point scripts and their supporting tools. To process an
event end to end, follow
[docs/PROCESSING-A-NEW-EVENT.md](../docs/PROCESSING-A-NEW-EVENT.md); to
understand or change the code, see
[docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md).

## The tools

| Script | What it does | Reads | Writes |
| --- | --- | --- | --- |
| [event-to-csv.py](event-to-csv.py) | Ingests the event workbook (transcribed on race day) | `data/<season>/<event>/club-submissions/event.xlsx` (or `EVENT_WORKBOOK`) | timing, finish-position, metadata and volunteer CSVs in `data/<season>/<event>/` |
| [club-submissions-to-csv.py](club-submissions-to-csv.py) | Parses the club submission workbooks | `data/<season>/<event>/club-submissions/*.xlsx` | normalised CSVs in `data/<season>/<event>/club-parsed/` |
| [process-results.py](process-results.py) | Merges timing with submissions, applies adjustments, calculates points | the CSVs above + `data/adjustments/<season>/<event>/` | `results/provisional/<season>/<event>/` (CSV, markdown, HTML, PDF) |
| [team-results.py](team-results.py) | Aggregates the season's event results into league tables | `results/provisional/<season>/*/` | `results/provisional/<season>/teamStandings/` |
| [fetch-submissions.py](fetch-submissions.py) | Pulls newly-uploaded club workbooks from the league website (rsync over SSH), matches each to a club and stages it under `club-submissions/`; never commits or pushes. Club uploads carrying the `N - Club` dropdown userdata field are matched on that declared number; uploads from the Timing file submission page (`FETCH_SUBMISSIONS_EVENT_PAGE`, default 1376) are reported separately and staged as `event.xlsx` only with `--stage-event-file` (never overwrites). Run directly or via `make fetch` (see the [guide's §3b](../docs/PROCESSING-A-NEW-EVENT.md#3-collect-the-submissions)) | the WordPress upload log + `data/reference/clubs.csv` | staged `<club>.<stem>.xlsx` (+ optionally `event.xlsx`) files, `git add`ed |
| [clubs-dropdown.py](clubs-dropdown.py) | Prints the club picklist for the WordPress submission form's dropdown (or the full `userdata` shortcode fragment with `--attribute`); validates `data/reference/clubs.csv` for characters the Iptanus uploader can't express | `data/reference/clubs.csv` | stdout |
| [readme-event-block.py](readme-event-block.py) | Adds or updates the README's `#### Event #N` block for a processed event (idempotent); used by the CI results workflow, not usually run by hand | the event's `meta.json` and `*.meta.csv` | the `README.md` event block |

The logic behind these entry points lives in `tools/src/` (`adapter_*.py`
per concern, `utils_*.py` for config, logging and helpers).

> **Note:** the four pipeline scripts take no options and run immediately
> against the event configured in `.env` — they do **not** support `--help`.
> Only `fetch-submissions.py`, `readme-event-block.py` and `clubs-dropdown.py` accept `--help`.
> Re-running the pipeline is safe but re-stamps PDF footers unless
> `PDF_FOOTER_TIMESTAMP=false` is set in `.env`.

## Running the pipeline

The only prerequisite is [uv](https://docs.astral.sh/uv/) — it provisions
Python 3.14 itself (`uv sync`). Platform notes:
[MACOS.md](../docs/MACOS.md) · [LINUX.md](../docs/LINUX.md) ·
[WINDOWS.md](../docs/WINDOWS.md).

```bash
cp .env.example .env   # if you don't have one; set PROCESS_YEAR/PROCESS_EVENT
make                   # the whole pipeline for the configured event
```

`make` runs, in order:

```bash
uv run python ./tools/event-to-csv.py
uv run python ./tools/club-submissions-to-csv.py
uv run python ./tools/process-results.py
uv run python ./tools/team-results.py
```

Other targets: `make test` (test suite), `make lint`, `make typecheck`,
`make fetch`, `make clean` (removes generated results for the configured
event; refuses if they have uncommitted changes), `make help`.

Configuration is a single `.env` file — see
[.env.example](../.env.example) for every key and
[docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md#configuration) for the ones
you will touch. PDF outputs need a `wkhtmltopdf`-compatible executable (see
the platform guides above); set `GENERATE_PDF=false` to skip them.

## Reading the output

A full run prints a compact transcript — step banners, per-step counts,
warnings and elapsed time. See
[docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md#reading-the-pipeline-output)
for an annotated example and what INFO/WARNING/ERROR mean.

## Automated in CI

The [`Generate results` workflow](../.github/workflows/results.yml)
regenerates an event's results and its README event block whenever
submissions or adjustments land on a branch, commits them back and opens a
PR to `main` (merging publishes via GitHub Pages). Seasons and events it
must never touch are excluded in
[`ci-control.toml`](../ci-control.toml). Plan and dry-run evidence:
[docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](../docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).
