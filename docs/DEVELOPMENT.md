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
docs/             this guide, PROCESSING-A-NEW-EVENT, TESTING, MACOS/LINUX/WINDOWS, planning/
.github/workflows/test.yml      suite + lint/type gates on push/PR to main
.github/workflows/results.yml   automated results generation (see AGENTS.md)
Makefile          single entry point
ci-control.toml   seasons/events the results workflow must not touch
GLOSSARY.md       domain language
AGENTS.md         working agreement for AI agents (and the agents-oriented detail)
```

## Making changes

- **Branch from `main`; never commit directly to it.** Open a pull request;
  `main` is what GitHub Pages serves.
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

## Where to next

| You want to… | Go to |
| --- | --- |
| Process an event end to end | [PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md) |
| Write or run tests | [TESTING.md](TESTING.md) |
| Set up on macOS, Linux or Windows | [MACOS.md](MACOS.md) · [LINUX.md](LINUX.md) · [WINDOWS.md](WINDOWS.md) |
| Look up what a term means | [GLOSSARY.md](../GLOSSARY.md) |
| See what a tool does | [tools/README.md](../tools/README.md) |
| Know how results reach the website | [README.md](../README.md) — "Results processing, technical notes" |
| See how the CI automation works | [AGENTS.md](../AGENTS.md) and [docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md) |
