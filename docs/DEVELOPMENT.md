# Developer guide

How this project works and how to get from a fresh clone to a working
environment. It is the starting point for anyone changing the tooling.

If your task is to *process an event* rather than change the code, go
straight to [PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md). If you
are an AI coding agent, read this page and then [AGENTS.md](../AGENTS.md),
which records the operational rules for agents.

## What this is

This repository holds the tooling, inputs and outputs for the
[West District XC League](https://westleague.org.uk/) results: a Python
pipeline that turns race timing sheets and club submissions into published
results (CSV, Markdown, HTML, PDF) and season standings, served via GitHub
Pages from `main`.

The code uses the domain language defined in [GLOSSARY.md](../GLOSSARY.md)
(**Submission**, **Points Competition**, **Standings**, …). Read it before
your first change — code, tests and docs all use those terms.

## How it fits together

Inputs are committed to the repo; outputs are committed artefacts:

```text
data/<season>/<event>/club-submissions/   (input workbooks — event.xlsx + one per club)
        │  tools/event-to-csv.py            timing / positions / metadata / volunteers
        │  tools/club-submissions-to-csv.py club submissions → CSV
        ▼
data/<season>/<event>/*.csv  and  club-parsed/
        │  tools/process-results.py         merge, adjustments, points
        ▼
results/provisional/<season>/<event>/      per-event results (html/markdown/csv/pdf)
        │  tools/team-results.py            aggregate across the season
        ▼
results/provisional/<season>/teamStandings/   league tables
```

- `tools/` holds the entry-point scripts; the logic lives in `tools/src/`
  (`adapter_*.py` per concern, `utils_*.py` for config, logging and helpers).
- Submissions arrive via the league website's upload form; `tools/fetch-submissions.py`
  pulls new ones from the server into `club-submissions/` (see `tools/README.md`);
  reviewing, committing and pushing is still a human step.
- `make` runs the four steps in order (`make help` lists everything).
- Everything is driven by one `.env` file — see [Configuration](#configuration).
- Outputs are deterministic: re-running on unchanged inputs produces
  byte-identical files, so diffs in `results/` always reflect a real input or
  code change. Never hand-edit generated files; change the inputs or the code
  and re-run.
- **Canonical homes** (one home per fact; everything else signposts):
  pipeline steps live in [PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md);
  setup and code structure in this guide; agent rules in
  [AGENTS.md](../AGENTS.md); domain language in
  [GLOSSARY.md](../GLOSSARY.md); how the published results read in
  [RESULTS-EXPLAINED.md](RESULTS-EXPLAINED.md).

## Quick start

The only prerequisite is [uv](https://docs.astral.sh/uv/) — it provisions
Python 3.14 itself. Platform notes: [MACOS.md](MACOS.md) ·
[LINUX.md](LINUX.md) · [WINDOWS.md](WINDOWS.md).

```bash
git clone https://github.com/rleyton/westleague.git
cd westleague
cp .env.example .env   # defaults point at 2026-27 event 1, whose data is tracked
make test              # uv sync happens implicitly; run the suite
make                   # run the whole pipeline for the configured event
```

The integration tests run the full pipeline in a scratch copy of the tracked
2026-27 event 1 data, so a green `make test` means your environment
reproduces the committed results.

PDF generation needs a `wkhtmltopdf`-compatible executable (see
[MACOS.md](MACOS.md) / [LINUX.md](LINUX.md) / [WINDOWS.md](WINDOWS.md)). Without one, set
`GENERATE_PDF=false` in `.env` — everything else is generated exactly the
same.

## Reading the pipeline output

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

One trap worth knowing: the four pipeline scripts take no options and run
immediately against the configured event — they do **not** support `--help`.
An exploratory `--help` run regenerates the event's results and re-stamps PDF
footers (unless `PDF_FOOTER_TIMESTAMP=false`); check `git status` afterwards
and `git restore` any stray output.

## Publishing results (GitHub Pages)

The results are served from this repository via
[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages)
at [results.westleague.org.uk](https://results.westleague.org.uk/):

- Pages is enabled in the repository settings (Settings → Pages), serving the
  `main` branch root ("deploy from a branch"), with the custom domain set via
  the `CNAME` file at the repo root. HTTPS is enforced.
- Publishing happens via GitHub's built-in **`pages build and deployment`**
  workflow (`dynamic/pages/pages-build-deployment`), which runs automatically
  on every push to `main`. It is managed by GitHub, not defined as a workflow
  file in this repository. (The workflow files here are
  `.github/workflows/test.yml`, which runs the test suite and the lint/type
  gates, and `.github/workflows/results.yml`, which regenerates results.)
- The site content is whatever is committed to `main`: the built-in workflow
  runs Jekyll over the repo (`404.html` at the repo root carries Jekyll front
  matter) and deploys the result. Jekyll runs Liquid over **every Markdown
  file** — see [AGENTS.md](../AGENTS.md) for the digraph ban that keeps the
  site build working.
- The generated results under `results/provisional/**` are committed
  artefacts: once pushed to `main`, they are live on the site. Results pages
  are self-contained HTML (inline CSS, no external assets) generated by
  `tools/src/adapter_html.py`; each HTML page sits next to a markdown twin in
  `markdown/`. Doc links to results point at the markdown/CSV siblings
  (GitHub renders them); the styled pages are what
  [results.westleague.org.uk](https://results.westleague.org.uk/) serves.
- Automating results *generation* in CI is the
  [`Generate results` workflow](../.github/workflows/results.yml): when
  submissions (or adjustments) land on a branch, it regenerates the event's
  results — CSVs, markdown, HTML and PDFs — and the README event block,
  commits them back to the branch, and opens a PR to `main`; merging that PR
  publishes via Pages. Seasons/Events it must never touch are excluded in
  [`ci-control.toml`](../ci-control.toml) (anything unlisted *is* processed —
  previous seasons are listed). Plan and dry-run evidence:
  [planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).

## Configuration

`.env` (not tracked by git) drives everything; [.env.example](../.env.example)
is the annotated list of every key. The ones you will touch:

| Key | Purpose |
| --- | --- |
| `PROCESS_YEAR` / `PROCESS_EVENT` | Which season/event under `data/` to process (required) |
| `EVENT_WORKBOOK` | Override the event workbook path (rarely needed; defaults to `data/{year}/{event}/club-submissions/event.xlsx`) |
| `IGNORE_SHEETS` / `VOLUNTEER_SHEETS` | Which workbook sheets to skip / treat as volunteers |
| `GENERATE_PDF` | `false` skips PDF generation |
| `PDF_FOOTER_TIMESTAMP` | `false` drops the footer's "updated" stamp so PDFs regenerate byte-identically |
| `LOG_LEVEL` | `DEBUG` for per-record detail; `INFO` (default) for banners and warnings |

`tools/src/utils_config.py` reads `.env` at import time — the tools and the
test suite both need it present, even for read-only runs.

## Repository map

```text
tools/            pipeline entry points + tools/src/ (adapters, utils)
tests/            pytest: tests/unit/ and tests/integration/ (full pipeline in a scratch workbench)
data/<season>/<event>/club-submissions/   input workbooks (tracked; 2026-27 only)
data/<season>/<event>/                    ingested CSVs (generated, committed)
data/adjustments/ manual corrections applied at process time — see data/adjustments/README.md
data/reference/   clubs.csv, genders.csv — the club registry
results/          generated, committed outputs (provisional/ and confirmed/)
docs/             this guide, PROCESSING-A-NEW-EVENT, RESULTS-EXPLAINED,
                  USING-AI-TOOLING, TESTING, MACOS/LINUX/WINDOWS, agents/, planning/
reference/        local-only, git-ignored (eg. reference/wordpress/ — a mirror of
                  the league website used for the fetch-submissions research)
.github/workflows/test.yml      suite + lint/type gates on push/PR to main
.github/workflows/results.yml   automated results generation (see AGENTS.md)
Makefile          single entry point
ci-control.toml   seasons/events the results workflow must not touch
GLOSSARY.md       domain language
AGENTS.md         working agreement for AI agents (and the agents-oriented detail)
```

## Making changes

- **Branch naming:** event results PRs use `event/<season>-event-<n>-initial` (pre-merge amendments ride the same branch; post-merge amendments use `-update`, then `-update-2`, …); documentation PRs use `docs/<slug>`. See [PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md#branch-naming). No development environment (plain browser, no local tooling)? See [PROCESSING-FROM-BROWSER.md](PROCESSING-FROM-BROWSER.md).
- **Branch from `main`; never commit directly to it.** `main` is protected
  by a repository ruleset ("Protect main"): no direct pushes, no force-pushes,
  no deletion, and changes land only via PRs with one approving review from
  a code owner of the changed files plus green `test (3.14)` / `test-quality`
  checks on an up-to-date branch. The owner holds a permanent bypass.
  Who may merge what is governed by `.github/CODEOWNERS` — see
  [How `main` is protected](#how-main-is-protected). `main` is what GitHub
  Pages serves.
- **Before committing:** `make lint` (ruff) and `make typecheck` (ty) must
  pass — both are hard gates in CI. Run `make hooks` once per clone to run
  them automatically on every commit. New code carries no new findings — see
  [TESTING.md](TESTING.md#linting-and-type-checking).
- **Tests:** keep the suite green; coverage must stay above the 85% gate in
  `pytest.ini`. See [TESTING.md](TESTING.md).
- **Changelog:** user- or maintainer-visible work goes under
  `## [Unreleased]` in [CHANGELOG.md](../CHANGELOG.md) in the same change.
- **Deterministic outputs:** generated files must not change between runs on
  the same inputs (sorted listings, no unseeded randomness, timestamps only
  via `PDF_FOOTER_TIMESTAMP`). Details in [AGENTS.md](../AGENTS.md) — see
  "Deterministic outputs".
- **Planning documents** live in `docs/planning/` and move to
  `docs/planning/completed/` when the work is done.

### How `main` is protected

The full record of the repository settings — what was changed, when, why,
and the known limitations — lives in [REPOSITORY-SETTINGS.md](REPOSITORY-SETTINGS.md).

`.github/CODEOWNERS` decides who may approve which paths, and the
repository ruleset enforces approvals:

| Area | Required approver(s) |
| --- | --- |
| Everything except `data/` | the maintainer (`@rleyton`) |
| `data/**` (event data) | the maintainer, plus any volunteers listed on the `/data/` line |

- Direct pushes and force-pushes to `main` are rejected for everyone;
  deleting `main` is blocked. The owner holds the only bypass.
- A merge needs: one approving review from a code owner of the changed
  files (stale approvals are dismissed on new pushes) and green `test (3.14)`
  and `test-quality` checks on an up-to-date branch.
- **Volunteers** added as collaborators (Write access) can open PRs for
  anything, and can approve and merge PRs that touch **only `data/`** once
  they are listed on the `/data/` line in `CODEOWNERS`. PRs touching
  anything outside `data/` always need the maintainer's approval.
- Note the limit: GitHub cannot block *pushes* to arbitrary paths on a
  public personal repository (push rulesets with file-path restrictions are
  a Team/org feature). Enforcement here is by approval requirement —
  unwanted code changes can be pushed to a *branch*, but cannot reach
  `main` without the maintainer's approval.

Onboarding a volunteer:

1. They create a GitHub account and tell you their username.
2. Add them as a repository collaborator with **Write** access.
3. Add their handle to the `/data/` line in `CODEOWNERS` (without `@rleyton`
   dropped — keep both).
4. They follow [PROCESSING-FROM-BROWSER.md](PROCESSING-FROM-BROWSER.md);
   their data-only PRs become mergeable once anyone listed as a code owner
   of `data/` approves (the maintainer or another listed volunteer — never
   the PR author's own approval) and CI is green.

Offboarding is the reverse: remove them from the collaborators list and
from the `CODEOWNERS` line; nothing else needs to change.

## Where to next

| You want to… | Go to |
| --- | --- |
| Process an event end to end | [PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md) |
| Process an event with no local tooling (browser only) | [PROCESSING-FROM-BROWSER.md](PROCESSING-FROM-BROWSER.md) |
| Write or run tests | [TESTING.md](TESTING.md) |
| Set up on macOS, Linux or Windows | [MACOS.md](MACOS.md) · [LINUX.md](LINUX.md) · [WINDOWS.md](WINDOWS.md) |
| Look up what a term means | [GLOSSARY.md](../GLOSSARY.md) |
| See what a tool does | [tools/README.md](../tools/README.md) |
| Read how the published results work | [RESULTS-EXPLAINED.md](RESULTS-EXPLAINED.md) |
| Know how results reach the website | this guide — [Publishing results](#publishing-results-github-pages) |
| See how the CI automation works | [AGENTS.md](../AGENTS.md) and [docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md) |
| Work with AI coding agents on this repo | [USING-AI-TOOLING.md](USING-AI-TOOLING.md) (humans) and [AGENTS.md](../AGENTS.md) (agents) |
