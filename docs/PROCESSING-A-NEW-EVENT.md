# Processing a New Event

A worked guide for processing a fresh league event, using **event #2 of
2026-27** (provisionally Calderglen Park, East Kilbride) as the running
example. The same steps apply to any season/event.

## What you need

- [uv](https://docs.astral.sh/uv/) — the only prerequisite; `uv sync`
  provisions Python 3.14 itself
- The event's submissions, all in one directory (step 2)
- For PDF outputs only: a `wkhtmltopdf`-compatible executable
  ([PDFs](#pdfs))

## 1. Point `.env` at the event

If you don't have a `.env` yet, create one from the template (it is not
tracked by git):

```bash
cp .env.example .env
```

Then set the season and event:

```dotenv
PROCESS_YEAR="2026-27"
PROCESS_EVENT=2
```

Everything else (workbook location, sheet names, the PDF switch) has
sensible defaults — see [.env.example](../.env.example) for the full list.

## 2. Collect the submissions

Everything an event receives lives in **one directory**:

```
data/2026-27/2/club-submissions/
  event.xlsx                  # the main event workbook
  3.brr.xlsx                  # club submissions — one workbook per club
  42.newton.xlsx
  ...
```

- `event.xlsx` is the main event workbook: recorded times, finish places,
  event metadata and volunteer names.
- Club workbooks are named `<clubnumber>.<anything>.xlsx` (eg.
  `3.brr.xlsx`, `3.bellaroadrunners.xls`); the leading club number followed
  by a dot is the only stable naming convention. The pipeline parses any
  `.xlsx` whose filename starts with a club number, and ignores everything
  else in the directory.

## 3. Commit the workbooks

Submission workbooks are tracked in git so events can be processed (and
re-processed) anywhere, including on GitHub. The exception is narrow —
**2026-27 only** (revisit the `.gitignore` pattern when 2027-28 starts):

```bash
git add data/2026-27/2/club-submissions/*.xlsx
git commit -m "Add 2026-27 event 2 submissions"
```

Do **not** commit non-workbook clutter: `.numbers` exports, large PDFs (eg.
the 76 MB `FINISH TIME or PLACE.pdf` kept from event 1), `.DS_Store`. These
stay git-ignored.

## 4. Run the pipeline

From the repo root, one command runs the whole sequence:

```bash
make
```

Under the hood that is the four tools below, in order (each reads `.env`
and writes relative to the root):

```bash
uv run python ./tools/event-to-csv.py             # workbook -> times/places/meta/volunteers CSVs
uv run python ./tools/club-submissions-to-csv.py  # club workbooks -> club-parsed CSVs
uv run python ./tools/process-results.py          # merge + points -> results/provisional/2026-27/2/
uv run python ./tools/team-results.py             # season tables -> results/provisional/2026-27/teamStandings/
```

(`make` needs GNU make — preinstalled on Linux and GitHub runners (see
[docs/LINUX.md](LINUX.md)); on Windows see [docs/WINDOWS.md](WINDOWS.md) —
the four commands work everywhere without it.)

## 5. Review the outputs

- `results/provisional/2026-27/2/html/index.html` — the event results hub
- `results/provisional/2026-27/2/missingTeamSubmissions.csv` — clubs with
  missing names for a race they took part in
- `results/provisional/2026-27/2/meta.json` — event statistics, including
  attendance

Results are **provisional until all club submissions are received** — team
positions and points will change as later submissions arrive.

## 6. Adjustments (if needed)

Manual corrections — transcription errors, gender fixes, position changes,
DNFs — go in `data/adjustments/2026-27/2/{RACE}.adjustments.csv`. See
[data/adjustments/README.md](../data/adjustments/README.md) for the types of
adjustment and the file formats, with worked examples from earlier seasons
under `data/adjustments/`.

Re-run `process-results.py` (and `team-results.py`) after editing. Outputs
are deterministic: a re-run with no input changes produces byte-identical
files, so any diff you see reflects a real data change.

## PDFs

PDF generation needs a `wkhtmltopdf`-compatible executable. The original
project is discontinued; on macOS this machine provides a compatible shim
via [PDFKiln](https://github.com/pdfkiln/pdfkiln):

```bash
brew tap pdfkiln/tap && brew trust pdfkiln/tap && brew install pdfkiln/tap/pdfkiln
```

On Linux (and CI runners) install `wkhtmltopdf` from the distro — see
[docs/LINUX.md](LINUX.md). On Windows there is no such shim — see
[docs/WINDOWS.md](WINDOWS.md). If no binary is available, set
`GENERATE_PDF=false` in `.env` to skip PDF outputs; everything else is
unchanged.

Set `PDF_FOOTER_TIMESTAMP=false` to drop the footer's updated-time stamp, so
regenerated PDFs are byte-identical between runs.

## Checking your work

```bash
make test        # or: uv run pytest
```

The integration tests run the full pipeline against the tracked 2026-27
event 1 submissions in a scratch workbench (they never write to `data/` or
`results/`) and check the regenerated outputs are byte-identical to the
committed baseline. A green suite means your environment reproduces the
known-good results. See [docs/TESTING.md](TESTING.md) for details.

## Automated in CI

This pipeline also runs on GitHub: the `Generate results` workflow
([`.github/workflows/results.yml`](../.github/workflows/results.yml)) fires
when club submissions (the `club-submissions/` directory above) or
adjustments change on a branch, regenerates the event's results — CSVs,
markdown, HTML and **PDFs** — plus the README event block, commits them back
to the branch, and opens (or updates) a PR to `main`. Merging that PR
publishes via GitHub Pages. The Seasons/Events it may process are controlled
by exclusion in [`ci-control.toml`](../ci-control.toml): previous seasons
are excluded; anything unlisted is processed. Plan and dry-run evidence:
[docs/planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).