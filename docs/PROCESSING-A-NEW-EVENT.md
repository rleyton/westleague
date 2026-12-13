# Processing Results

How a league event goes from "clubs upload their spreadsheets" to published
results, and where you (the human in the loop) act along the way.

This walkthrough uses **event #1 of 2026-27** (Brediland Park, Foxbar,
Paisley, Saturday 31st October 2026) as a case study. It was the first
event processed with this tooling. Every path, file and warning quoted
here is real, and it is all in this repository. You can follow along
against the actual data. The same steps apply to any season and any event.

> **What has changed since event 1:** event 1 was processed manually, across
> a series of branches (the `2027-paisley-result-set-*` history). Today the
> regeneration step is automated in CI — pushing submissions triggers the
> [`Generate results` workflow](../.github/workflows/results.yml), which
> rebuilds the results and opens a PR to `main`. The human steps — collect,
> commit, review, merge — are unchanged; where this guide's steps are now
> automated, it says so.

To read the published results themselves — filenames, result types, points
and standings — see [RESULTS-EXPLAINED.md](RESULTS-EXPLAINED.md).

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

> **No development environment?** You can do the whole job from a browser on
> GitHub — see [Processing an event from your browser](PROCESSING-FROM-BROWSER.md).

## Branch naming

Every pull request has a name that says what it is. One branch per PR; every
branch is cut from an up-to-date `main` and reaches it only through a
reviewed PR — never commit directly to `main`, which is enforced by a
repository ruleset: only the owner can push to or merge `main`, and anyone
else's PR needs one approving review plus green CI.

| Pull request for | Branch | Example |
| --- | --- | --- |
| Initial results for an event | `event/<season>-event-<n>-initial` | `event/2026-27-event-2-initial` |
| Amendments before that PR merges | the same `-initial` branch | — |
| Amendments after it has merged | `event/<season>-event-<n>-update`, then `-update-2`, `-update-3`, … | `event/2026-27-event-2-update` |
| Documentation | `docs/<slug>` | `docs/readme-clarity` |

Rules:

- `<season>` is the data directory name (`2026-27`); `<n>` is the event
  number from the events page (`2` in `event/2026-27-event-2-initial`).
- Lowercase with hyphens; no spaces, capitals or venue names — the venue
  goes in the PR title ("Submissions: 2026-27 event 2 — Calderglen Park").
- The `-initial` branch is the single home for everything the event needs
  before its PR merges: first submissions, late arrivals and any Adjustment
  files. CI commits the regenerated results back to whatever branch you
  push, and keeps one PR open — amendments ride the same branch rather
  than spawning one per fix.
- Post-merge amendments branch from the merged `main`, so they contain only
  the amendment on top of the published results.
- `docs/<slug>` is for standalone documentation PRs; add a round prefix
  (`docs/dec2026-…`) when the change belongs to a planning round (see
  [planning/](planning/)). Documentation that ships *with* an event
  (README block links, etc.) rides the event branch.
- `results-automated/<season>-event-<n>` is reserved for the workflow —
  never create or use it by hand.
- The pre-automation names in the history (`2023-24-erskine-update-3`,
  `2027-paisley-result-set-4`, `linn-park-first-pass`) mixed venues with
  round numbers and gave no hint of purpose; don't reuse them.

Committing the submissions straight to `main` is tempting. Do not. Nor should
the workflow push its results commit to `main`. Everything reaches `main`
through a reviewed PR — the same gate the automated results use. Start each
event on its own branch, and let the merge publish:

```bash
git switch -c event/2026-27-event-2-initial   # from an up-to-date main
# ... fetch, stage, review, commit ...
git push -u origin event/2026-27-event-2-initial
```

Pushing the branch triggers the `Generate results` workflow, which commits the
regenerated results (HTML/markdown/PDF/CSVs + README block) back onto the
branch and opens/updates a PR to `main`. Review it — that's the review of the
*results*, not just this repo's diff — and merge when happy; merging publishes
the results to results.westleague.org.uk. Keeping `main` PR-only means every
published result has a review attached, and `main` never holds unreviewed
data.

(Event 1 predates this automation and was merged branch-by-branch; the
principle is the same, the mechanics are kinder now.)

## What you need

- [uv](https://docs.astral.sh/uv/) — the only prerequisite; `uv sync`
  provisions Python 3.14 itself
- Access to the submitted files:
  - `uv run python tools/fetch-submissions.py` (see [step 3](#3-collect-the-submissions)),
    or by hand — the WordPress admin panel, the plugin's notification-email
    attachments, or SFTP (the pre-tool routes — still valid)
- The event's `event.xlsx` — transcribed by a race-day volunteer from the
  manual recording sheets, then either emailed to you as an attachment by the
  transcriber/league admin, or uploaded to the password-protected
  [timing-file submission page](https://westleague.org.uk/results/timing-file-submission/)
- For PDF outputs only: a `wkhtmltopdf`-compatible executable
  ([PDFs](#pdfs))

## 1. Point `.env` at the event

If you don't have a `.env` yet, create one from the template (it is not
tracked by git):

```bash
cp .env.example .env
```

Then set the season and event. For our case study, event 1:

```dotenv
PROCESS_YEAR="2026-27"
PROCESS_EVENT=1
```

Everything else (workbook location, sheet names, the PDF switch) has
sensible defaults — see [.env.example](../.env.example) for the full list.

## 2. Point of contact: the submission form

Clubs submit via the "Results Submission" page on the league website
(<https://westleague.org.uk/results/submission/>, WordPress page ID 470).
Files are stored on the web server under
`wp-content/uploads/wdl-results/470/` (relative to the WordPress base
`www/www.westleague.org.uk/wordpress/`; the server's host is configured in
`.env` — `FETCH_SUBMISSIONS_HOST`, see [.env.example](../.env.example)),
uploaded via the Iptanus File Upload plugin. Alongside each file the form
captures freeform **club name** and **contact email** fields (typo-prone —
expect anything).

Filenames are **not** reliable: clubs upload whatever their file manager
hands them. Club identity has to be matched from the form fields (and
filename clues) against `data/reference/clubs.csv`. The plugin also emails a
notification per submission with the file attached — one of the ways to
collect files by hand (see [step 3a](#3a-by-hand-wordpress-admin-notification-emails-or-sftp)).

## 3. Collect the submissions

Everything an event receives lives in **one directory**. For event 1, that's
[`data/2026-27/1/club-submissions/`](../data/2026-27/1/club-submissions/) —
look at it: `event.xlsx` plus 23 club workbooks, named the messy-but-workable
way clubs actually name things:

```
data/2026-27/1/club-submissions/
  event.xlsx                            # the event workbook (transcribed from the manual sheets)
  1.WestDistrictLeagueTeam-RESULTS-12026.xlsx
  3.brr.xlsx
  17.calderglen.xlsx
  ...
```

- `event.xlsx` is the main event workbook: recorded times, finish places,
  event metadata and volunteer names.
- Club workbooks are named `<clubnumber>.<anything>.xlsx` (e.g.
  `3.brr.xlsx`); the leading club number followed by a dot is the only
  stable naming convention. The pipeline parses any `.xlsx` whose filename
  starts with a club number, and ignores everything else in the directory.

Not every club that raced submits: for event 1, four clubs never got their
names in (Calderglen Harriers, Kilbarchan AAC, Law & District AAC and
Motherwell AC for at least one race — Calderglen's uploaded workbook was
even empty, "No submissions found in 17.calderglen.xlsx"). Missing
submissions are *chased, not blocked*: the pipeline processes what it has and
reports the gaps (see [step 6](#6-review-the-outputs)).

### 3a. By hand: WordPress admin, notification emails, or SFTP

Three manual routes, all still valid:

- **WordPress admin panel** — sign in and download the uploaded files.
- **The plugin's notification emails** — the upload plugin emails a
  notification for each submission with the file attached; save the
  attachment from the email.
- **SFTP** — the league's web server (host: `FETCH_SUBMISSIONS_HOST` in
  `.env`), base path `www/www.westleague.org.uk/wordpress`, uploads under
  `wp-content/uploads/wdl-results/470/`.

Whichever route you use:

1. Download each new file.
2. Rename each to `<club number>.<something>.xlsx` using the club name from
   the form entry (see `data/reference/clubs.csv` for numbers). If a name is
   ambiguous, use the filename as a clue; if still stuck, email the club
   using the contact email from the form.
3. Copy the renamed files into `data/<season>/<event>/club-submissions/`.
4. Note the contact details somewhere ephemeral (not in the repo) if you need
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

It connects over SSH (host and remote user from `FETCH_SUBMISSIONS_HOST` /
`FETCH_SUBMISSIONS_REMOTE` in `.env` — see
[.env.example](../.env.example); requires key-based SSH access) and reads the
plugin's upload log + club-name /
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
ls data/2026-27/1/club-submissions/
```

…and skim that every club you expect is present (missing ones mean chasing, not processing).

## 4. Commit the workbooks

On your event branch (see [Branch naming](#branch-naming)):

```bash
git add data/2026-27/1/club-submissions/*.xlsx
git commit -m "Add 2026-27 event 1 submissions"
git push -u origin event/2026-27-event-1-initial
```

(Choose whichever branch you use for the event; CI opens/updates a PR to
`main` from whatever branch you push.)

Do **not** commit non-workbook clutter: `.numbers` exports, large PDFs (e.g.
the 76 MB `FINISH TIME or PLACE.pdf` kept from event 1), `.DS_Store`. These
stay git-ignored. Submission workbooks themselves are tracked (currently
2026-27 only — revisit the `.gitignore` exception when 2027-28 starts).

## 5. Let CI (or your machine) build the results

**Today:** pushing the workbooks triggers the `Generate results` workflow
([`.github/workflows/results.yml`](../.github/workflows/results.yml)), which
regenerates the event's results — CSVs, markdown, HTML and PDFs — plus the
README event block, commits them back to your branch and opens (or updates) a
PR to `main`. Merging that PR publishes via GitHub Pages. Seasons/Events CI
will process are controlled by exclusion in
[`ci-control.toml`](../ci-control.toml) — anything unlisted is processed, so
only commit data for events that have actually taken place.

**At event 1** (before the automation) this step was manual, and it still is
if you want to iterate locally — for example while working through
adjustments:

```bash
make
```

Under the hood that is the four tools below, in order (each reads `.env`
and writes relative to the root):

```bash
uv run python ./tools/event-to-csv.py             # workbook -> times/places/meta/volunteers CSVs
uv run python ./tools/club-submissions-to-csv.py  # club workbooks -> club-parsed CSVs
uv run python ./tools/process-results.py          # merge + points -> results/provisional/2026-27/1/
uv run python ./tools/team-results.py             # season tables -> results/provisional/2026-27/teamStandings/
```

(`make` needs GNU make — preinstalled on Linux and GitHub runners (see
[docs/LINUX.md](LINUX.md)); on macOS it ships with the Xcode Command Line
Tools (see [docs/MACOS.md](MACOS.md)); on Windows see
[docs/WINDOWS.md](WINDOWS.md) — the four commands work everywhere without it.)

Event 1 processed seven races: `U12_Boys`, `U12_Girls`, `U14_Boys`,
`U14_Girls`, `U16_Combined`, `U18_Combined` and
`U20-Senior-Masters_Combined`. A run against the committed event-1 data
reports, among other things:

```
INFO: No submissions found in 17.calderglen.xlsx
WARNING: Race U12_Boys: club number 8 has too many submissions - position recording issue?
WARNING: Race U12_Boys: no club submission received for: 17 Calderglen Harriers, 34 Kilbarchan AAC, 37 Law & District AAC, 40 Motherwell AC (results recorded without club data)
```

Warnings are data problems to chase, not tool failures — see
[docs/DEVELOPMENT.md](DEVELOPMENT.md#reading-the-pipeline-output) for how to
read a run.

## 6. Review the outputs

For event 1, the real outputs are in
[`results/provisional/2026-27/1/`](../results/provisional/2026-27/1/):

- `html/index.html` — the event results hub
- `missingTeamSubmissions.csv` — clubs with missing names for a race they
  took part in (the chase-list; for event 1 it lists the four clubs above)
- `meta.json` — event statistics, including attendance (358 for event 1)

Results are **provisional until all club submissions are received** — team
positions and points will change as later submissions arrive.

## 7. Adjustments (if needed)

Manual corrections — transcription errors, gender fixes, position changes,
DNFs — go in `data/adjustments/<season>/<event>/{RACE}.adjustments.csv`. The
types of adjustment and the file formats are documented in
[data/adjustments/README.md](../data/adjustments/README.md), with worked
examples from earlier seasons under `data/adjustments/2022-23/` and
`data/adjustments/2023-24/`.

Event 1's corrections are recorded in its
[README block](../README.md#event-1): a U12 Boys results issue, a U16 place
recording transcription issue, and a Seniors place fix (P80, 43→42). Note
how they were made: **no 2026-27 adjustment files were ever committed**.
Event 1 predates the adjustments mechanism's current role — its fixes were
applied by hand-editing the ingested places CSVs and regenerating (visible
in the `2027-paisley-result-set-*` history, eg. the "U12Boys team results
provisional fix" commit). That approach is exactly what the adjustments
mechanism exists to replace: corrections now live in
`data/adjustments/<season>/<event>/` as data, leaving generated files alone
(hand-editing generated files is forbidden — see
[AGENTS.md](../AGENTS.md), "Deterministic outputs"). Use the adjustments
files — formats in [data/adjustments/README.md](../data/adjustments/README.md),
worked examples in `data/adjustments/2022-23/` and `2023-24/` — and record
what you fixed in the README block either way.

Commit the change, push, and either let CI regenerate (preferred) or re-run
`make` locally. Re-runs are deterministic: unchanged inputs produce
byte-identical outputs, so any diff reflects a real change.

Which branch to commit to depends on whether the event PR has merged: before
it merges, commit to the same `-initial` branch; afterwards, cut a fresh
`event/<season>-event-<n>-update` branch from `main` (next round:
`-update-2`, and so on). See [Branch naming](#branch-naming).

## 8. Publish

Merging the CI-generated PR publishes the results via GitHub Pages
(results.westleague.org.uk). Publishing is always a deliberate human merge;
nothing goes live automatically. Event 1's published block in
[`README.md`](../README.md) — processed cut-off, missing-teams link,
attendance, volunteers, data-variation links — is the shape every event's
block takes; the CI workflow maintains its mechanical lines.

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
recording sheets. It is **not** submitted through the public submission form.
It goes through its own password-protected page — **Timing file submission**
(`https://westleague.org.uk/results/timing-file-submission/`). The page
accepts a single `.xlsx` and stores it on the web server, not in this repo.
The page is not linked from the site navigation; the transcribers get the link
and password directly from the league. The transcriber may also email the
file to you directly; an email attachment is just as good — save it and use
it exactly as if you had downloaded it.

To collect it, use one of these:

- Ask the league admin to download it from wp-admin (**Uploaded Files**,
  Iptanus File Upload).
- Fetch it yourself over SSH/SFTP from `wp-content/uploads/wdl-results/1376/`.
- Or let the tool do it: `fetch-submissions.py --stage-event-file` stores it
  as `data/<season>/<event>/club-submissions/event.xlsx`. It never overwrites
  an existing file. Add `--dry-run` to see what would happen first. Without
  `--stage-event-file` the file is reported and left alone; the tool never
  treats it as a club submission.
Event 1's committed copy lives in
[`data/2026-27/1/club-submissions/event.xlsx`](../data/2026-27/1/club-submissions/event.xlsx).
If the transcriber says they've uploaded but nothing shows up, check that
folder first.

Two cautions: the file becomes directly addressable by URL once uploaded
(password gates the upload *form*, not the stored file), so don't reuse
predictable filenames, and delete the server copy once it is committed to the
repo. It is rich in personal data — treat it as mail until committed.