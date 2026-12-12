# Processing Results

How a league event goes from "clubs upload their spreadsheets" to published
results, and where you (the human in the loop) act along the way.

Using **event #2 of 2026-27** (Calderglen Park, East Kilbride) as the running
example; the same steps apply to any season/event. To read the published
results — filenames, result types, points and standings — see
[RESULTS-EXPLAINED.md](RESULTS-EXPLAINED.md).

## The end-to-end picture

```text
Club captain            You (or a league admin)            GitHub / CI
─────────────           ────────────────────────           ───────────
fill in workbook   ─┐
upload via the        │  3. fetch + stage the uploaded
submission form ──────┤  ──▶ files into data/<season>/<event>/club-submissions/
on westleague.org.uk  │  4. git add + commit + push
                      │                                        ├─ results.yml regenerates
event transcriber ─────┘  (event.xlsx, transcribed from the manual      │  results (CSV/MD/HTML/PDF),
                                                                │  commits them to the branch
                                                                └─ opens/updates PR to main
                                                                     │
                                                    you review the PR and merge
                                                                     │
                                                          GitHub Pages publishes
                                                          results.westleague.org.uk
```

The only manual steps are: fetching the uploaded files (`tools/fetch-submissions.py` —
see [step 3](#3-collect-the-submissions); or download by hand),
checking the staged files, committing/pushing, and merging the PR. Everything
else is automated.

## Work on a branch, not on `main`

Committing the submissions (and letting the workflow push its results commit)
straight onto `main` is easy, but don't: everything should reach `main` through
a reviewed PR — that's the same gate the automated results use. Start each
event on its own branch and let the merge publish:

```bash
git switch -c submissions/2026-27-event-2   # from an up-to-date main
# ... fetch, stage, review, commit ...
git push -u origin submissions/2026-27-event-2
```

Pushing the branch triggers the `Generate results` workflow, which commits the
regenerated results (HTML/markdown/PDF/CSVs + README block) back onto the
branch and opens/updates a PR to `main`. Review it — that's the review of the
*results*, not just this repo's diff — and merge when happy; merging publishes
the results to results.westleague.org.uk. Keeping `main` PR-only means every
published result has a review attached, and `main` never holds unreviewed
data.

## What you need

- [uv](https://docs.astral.sh/uv/) — the only prerequisite; `uv sync`
  provisions Python 3.14 itself
- Access to the submitted files:
  - `uv run python tools/fetch-submissions.py` (see [step 3](#3-collect-the-submissions)),
    or manually via the WordPress admin / SFTP (the pre-tool route — still valid)
- The event's `event.xlsx` — transcribed by a race-day volunteer from the
  manual recording sheets; it reaches the repo out-of-band (usually by email)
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

## 2. Point of contact: the submission form

Clubs submit via the "Results Submission" page on the league website
(<https://westleague.org.uk/results/submission/>, WordPress page ID 470).
Files are stored on the web server under
`wp-content/uploads/wdl-results/470/` (path on
`jones.mythic-beasts.com`, relative to the WordPress base
`www/www.westleague.org.uk/wordpress/`), uploaded via the Iptanus File
Upload plugin. Alongside each file the form captures freeform **club name**
and **contact email** fields (typo-prone — expect anything).

Filenames are **not** reliable: clubs upload whatever their file manager
hands them. Club identity has to be matched from the form fields (and
filename clues) against `data/reference/clubs.csv`.

## 3. Collect the submissions

Everything an event receives lives in **one directory**:

```
data/2026-27/2/club-submissions/
  event.xlsx                  # the main event workbook (transcribed from the manual sheets)
  3.brr.xlsx                  # club submissions — one workbook per club
  42.newton.xlsx
  ...
```

- `event.xlsx` is the main event workbook: recorded times, finish places,
  event metadata and volunteer names.
- Club workbooks are named `<clubnumber>.<anything>.xlsx` (e.g.
  `3.brr.xlsx`, `3.bellaroadrunners.xls`); the leading club number followed
  by a dot is the only stable naming convention. The pipeline parses any
  `.xlsx` whose filename starts with a club number, and ignores everything
  else in the directory.

### 3a. Today: download by hand

1. Sign in to the WordPress admin (or use SFTP to
   `jones.mythic-beasts.com`, base path `www/www.westleague.org.uk/wordpress`,
   uploads under `wp-content/uploads/wdl-results/470/`).
2. Download each new file.
3. Rename each to `<club number>.<something>.xlsx` using the club name from
   the form entry (see `data/reference/clubs.csv` for numbers). If a name is
   ambiguous, use the filename as a clue; if still stuck, email the club
   using the contact email from the form.
4. Copy the renamed files into `data/<season>/<event>/club-submissions/`.
5. Note the contact details somewhere ephemeral (not in the repo) if you need
   to chase anyone; do not commit them.

### 3b. Fetching uploads from the server: `tools/fetch-submissions.py`

When submissions are received via the website form, `tools/fetch-submissions.py`
([tools README](../tools/README.md)) pulls the new uploads from the web server
and stages them for you:

```bash
# First ever run: say which date to fetch uploads from
make fetch ARGS="--since 2026-10-01"   # or: uv run python ./tools/fetch-submissions.py --since 2026-10-01

# After that, plain runs fetch only what was uploaded since the last run
make fetch                             # or: uv run python ./tools/fetch-submissions.py

# See what it would do without touching anything
make fetch ARGS="--dry-run"
```

It connects over SSH (host `jones.mythic-beasts.com`; requires key-based SSH
access — the `rleyton` user) and reads the plugin's upload log + club-name /
contact-email fields over `wp-cli`, then:

1. matches each file to a club — filename tokens + the free-text "Club name"
   field from the form, fuzzy-matched against `data/reference/clubs.csv`
   (aliases live in the `Aliases` column of `data/reference/clubs.csv`); anything ambiguous is left
   **unmatched** and printed for manual `--map` resolution, never guessed;
2. copies matched files to `data/<season>/<event>/club-submissions/<club>.<name>.xlsx`;
3. `git add`s them (skip with `--no-add`).

The default fetch is **only uploads made since the last successful run**
(tracked in a git-ignored `.fetch-submissions-ledger.json`); the historical
back catalogue is never pulled unless you ask (`--since` / `--all`). The tool
never commits or pushes — review `git status`, commit, and push as usual.
Files whose type the pipeline can't read (`.ods`, `.numbers`) are reported and
skipped; contact the club and ask for `.xlsx`.

Host, path and credentials are configurable (`.env`: `FETCH_SUBMISSIONS_HOST`,
`FETCH_SUBMISSIONS_WP_ROOT`, `FETCH_SUBMISSIONS_REMOTE`, … — see
[.env.example](../.env.example)). Design and decisions:
[planning/completed/DEC2026-WEB-UPLOAD_PLAN.md](planning/completed/DEC2026-WEB-UPLOAD_PLAN.md).

Either way, check the directory before committing:

```bash
ls data/2026-27/2/club-submissions/
```

…and skim that every club you expect is present (missing ones mean chasing, not processing).

## 4. Commit the workbooks

On your event branch (see [Work on a branch](#work-on-a-branch-not-on-main)):

```bash
git add data/2026-27/2/club-submissions/*.xlsx
git commit -m "Add 2026-27 event 2 submissions"
git push -u origin submissions/2026-27-event-2
```

(Choose whichever branch you use for the event; CI opens/updates a PR to
`main` from whatever branch you push.)

Do **not** commit non-workbook clutter: `.numbers` exports, large PDFs (e.g.
the 76 MB `FINISH TIME or PLACE.pdf` kept from event 1), `.DS_Store`. These
stay git-ignored. Submission workbooks themselves are tracked (currently
2026-27 only — revisit the `.gitignore` exception when 2027-28 starts).

## 5. Let CI (or your machine) build the results

Pushing the workbooks triggers the `Generate results` workflow
([`.github/workflows/results.yml`](../.github/workflows/results.yml)), which
regenerates the event's results — CSVs, markdown, HTML and PDFs — plus the
README event block, commits them back to your branch and opens (or updates) a
PR to `main`. Merging that PR publishes via GitHub Pages.

To run the same pipeline locally instead (or to iterate on adjustments):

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
[docs/LINUX.md](LINUX.md)); on macOS it ships with the Xcode Command Line
Tools (see [docs/MACOS.md](MACOS.md)); on Windows see
[docs/WINDOWS.md](WINDOWS.md) — the four commands work everywhere without it.)

## 6. Review the outputs

- `results/provisional/2026-27/2/html/index.html` — the event results hub
- `results/provisional/2026-27/2/missingTeamSubmissions.csv` — clubs with
  missing names for a race they took part in
- `results/provisional/2026-27/2/meta.json` — event statistics, including
  attendance

Results are **provisional until all club submissions are received** — team
positions and points will change as later submissions arrive.

## 7. Adjustments (if needed)

Manual corrections — transcription errors, gender fixes, position changes,
DNFs — go in `data/adjustments/2026-27/2/{RACE}.adjustments.csv`. See
[data/adjustments/README.md](../data/adjustments/README.md) for the types of
adjustment and the file formats, with worked examples from earlier seasons
under `data/adjustments/`.

Commit the adjustment, push, and either let CI regenerate (preferred) or
re-run `make` locally. Re-runs are deterministic: unchanged inputs produce
byte-identical outputs, so any diff reflects a real change.

## 8. Publish

Merging the CI-generated PR publishes the results via GitHub Pages
(results.westleague.org.uk). Publishing is always a deliberate human merge;
nothing goes live automatically. The Seasons/Events CI will process are
controlled by exclusion in [`ci-control.toml`](../ci-control.toml): previous
seasons are excluded; anything unlisted is processed.

## PDFs

PDF generation needs a `wkhtmltopdf`-compatible executable. The original
project is discontinued. On macOS, install the
[PDFKiln](https://github.com/pdfkiln/pdfkiln) shim — see
[docs/MACOS.md](MACOS.md#pdfs). On Linux (and CI runners) install
`wkhtmltopdf` from the distro — see [docs/LINUX.md](LINUX.md). On Windows
there is no such shim — see [docs/WINDOWS.md](WINDOWS.md). If no binary is
available, set `GENERATE_PDF=false` in `.env` to skip PDF outputs;
everything else is unchanged.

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

## The event workbook (`event.xlsx`)

The event workbook is transcribed by a race-day volunteer from the manual
recording sheets. It is not submitted through the web form; it is handed over
directly (usually by email) and committed by hand into
`data/<season>/<event>/club-submissions/event.xlsx`. It is rich in personal
data and should not go anywhere near the public submission form; treat it as
mail until committed.
