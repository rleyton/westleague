# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Project Overview

This repository contains tooling for processing results for the [West District XC League](https://westleague.org.uk/). The system processes cross-country race results from multiple events per season, handling timing data, finish positions, team submissions, and generating league standings across different age categories and genders.

Humans contributing to the codebase should start with [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (setup, pipeline, repository map); this file is the operational contract for AI coding agents.

## Essential Commands

### Setup
```bash
# The only prerequisite is uv (https://docs.astral.sh/uv/):
#   macOS/Linux: curl -LsSf https://astral.sh/uv/install.sh | sh
#   Windows:     winget install astral-sh.uv (see docs/WINDOWS.md)

# Create local configuration from the template (then adjust as needed)
cp .env.example .env

# Install dependencies — this also provisions Python 3.14: uv uses a
# suitable 3.14 it finds (pyenv/Homebrew) or downloads a managed CPython
# 3.14. pyenv is optional, not required.
uv sync
```

`uv sync` creates `.venv` directly (git-ignored) — exactly what `.vscode/settings.json` points at, so no symlink step is needed.

### Testing
```bash
# Run all tests with coverage
uv run pytest

# Run specific test markers (tests are auto-marked by directory:
# tests/unit -> unit, tests/integration -> integration; see tests/conftest.py)
uv run pytest -m unit
uv run pytest -m integration

# Run tests for a specific file
uv run pytest tests/unit/test_adapter_clubs.py

# Run a single test
uv run pytest tests/unit/test_adapter_clubs.py::test_function_name

# Coverage requirement: 85% minimum (configured in pytest.ini)
# Full testing guide: docs/TESTING.md
```

Integration tests (`tests/integration/`) run the full pipeline against the
tracked 2026-27 event 1 submissions in a scratch workbench under
`tmp_path` — they never write to the real `data/` or `results/` trees, and
skip with a clear message if the submissions directory is absent.

### Code quality

```bash
make lint       # ruff — curated F/E4/E7/E9/W6 rule set (configured in pyproject.toml)
make typecheck  # ty — pre-existing diagnostics are baselined in ty-baseline.json
```

**AI agents must always run the test suite (`uv run pytest`) before committing.**
The pre-commit hooks intentionally run only ruff and ty (ruff+ty are the local
fast gate); the suite runs in CI, but agents must not push a commit whose
tests have not been run locally — "the hook will catch it" is not acceptable.

Both run in CI (`test-quality` job) as hard gates, and both must be run
before committing. The bar is **at least as good as it is now — new code is
clean from day one**; neither gate may be weakened without an owner decision:

- **ruff: zero findings is the bar.** Do not silence a finding with `# noqa`
  and do not narrow the `select` list without an owner decision. Enabling a
  further rule family (isort, logging, …) is a deliberate, recorded decision —
  the candidates are listed in the `pyproject.toml` comment.
- **ty: the baseline is a ceiling, not a floor.** `ty-baseline.json` records
  the 60 pre-existing diagnostics (pandas-inference limits and `= None`
  defaults whose bodies require real values); `ty check` fails on any NEW
  diagnostic. Never regenerate the baseline to absorb new findings — that is
  a regression. Regenerate only when a diagnostic has genuinely been fixed (so
  the baseline shrinks — do it in the same commit) or ty changes its output
  format (review the diff).
- **New code carries no legacy debt:** proper `X | None = None` annotations
  (never a lying `x: str = None`), no unused imports or variables, no bare
  `except:`.

### Results Processing

Processing is driven by `.env` (`PROCESS_YEAR`, `PROCESS_EVENT` — see `.env.example`); set the season/event there. A single entry point (`Makefile`) then runs the whole pipeline:

```bash
make            # full pipeline: ingest -> results -> standings
make test       # test suite (deliberately NOT part of the default target)
make lint       # ruff (linting)
make typecheck  # ty (type checking; pre-existing diagnostics are baselined)
make clean      # remove generated results for this config (results/provisional/<year>/<event> and teamStandings); refuses if they have uncommitted changes
make hooks      # install the pre-commit hooks (ruff, ty run on every commit)
make help       # list targets
```

The individual steps (what `make` runs, in order):

```bash
uv run python ./tools/event-to-csv.py
uv run python ./tools/club-submissions-to-csv.py
uv run python ./tools/process-results.py
uv run python ./tools/team-results.py
```

## Architecture

### Data Flow Pipeline

The results processing follows a sequential pipeline:

1. **Data Ingestion**: `event-to-csv.py` reads the local event workbook (`.xlsx`) and writes timing, finish position, metadata and volunteer data into CSV files
2. **Club Submissions**: `club-submissions-to-csv.py` converts Excel spreadsheets submitted by clubs into normalized CSV format
3. **Results Processing**: `process-results.py` merges timing data with finish positions, applies adjustments, and calculates competition points
4. **League Aggregation**: `team-results.py` aggregates event results across the season to produce league standings

### Adapter Pattern

The codebase uses an adapter-based architecture where each `adapter_*.py` module handles a specific concern:

- **adapter_event_excel.py**: Excel workbook ingestion (event data)
- **adapter_excel.py**: Excel file parsing for club submissions
- **adapter_gender.py**: Gender classification and competition assignment
- **adapter_team.py**: Team/club data management
- **adapter_times.py**: Time adjustment and validation
- **adapter_places.py**: Finish position adjustment and processing
- **adapter_results.py**: Core results merging and runner data management
- **adapter_points.py**: Competition points calculation
- **adapter_format.py**: Multi-format output generation (CSV, Markdown, HTML)
- **adapter_pdf.py**: PDF generation and combination
- **adapter_team_results.py**: League table generation
- **adapter_json.py**: JSON output for metadata

### Configuration System

Configuration is managed through:
- `.env` file: Defines `PROCESS_YEAR`, `PROCESS_EVENT`, worksheet names (`IGNORE_SHEETS`, `VOLUNTEER_SHEETS`), the event workbook location (`EVENT_WORKBOOK`, optional — defaults to `data/{year}/{event}/club-submissions/event.xlsx`), the PDF switch (`GENERATE_PDF`, optional — enabled unless set to `false`/`0`/`no`) and the PDF footer-stamp switch (`PDF_FOOTER_TIMESTAMP`, optional — the footer's "updated: <time>" stamp is on unless set to `false`/`0`/`no`; off makes regenerated PDFs byte-identical)
- `.env.example`: Template documenting all configuration keys — copy to `.env`
- `utils_config.py`: Reads `.env` and constructs data directory paths
- `utils_consts.py`: Constants for competition structure, scoring rules, file naming conventions

### Data Structure

```
data/
  {YEAR}/
    {EVENT}/
      club-submissions/       # Everything the event receives (tracked in git, 2026-27 season)
        event.xlsx            # Source event workbook (ingestion input)
        {CLUB_ID}.xlsx        # Club submission workbooks (<club number>.<anything>.xlsx)
      {RACE}.times.csv        # Timing data
      {RACE}.places.csv       # Finish positions
      {RACE}.meta.csv         # Event metadata
      club-parsed/            # Parsed club submissions
        {CLUB_ID}.{RACE}.csv
  adjustments/
    {YEAR}/{EVENT}/
      {RACE}.adjustments.csv  # Manual corrections
  reference/
    clubs.csv                 # Club registry
    genders.csv               # Gender mapping

results/
  provisional/{YEAR}/{EVENT}/
    html/                     # HTML results
    markdown/                 # Markdown results
    pdf/                      # PDF results
    meta.json                 # Event statistics
  provisional/{YEAR}/teamStandings/
                              # Season league tables
```

### Race Types and Competition Structure

- **Age-specific races**: U12, U14 (separate by gender)
- **Combined races**: U16, U18, U20-Senior-Masters (mixed gender, separated in results)
- **Gender competitions**: Male (M) and Female (F) - non-binary participants compete in male category
- **Age categories**: U12, U14, U16, U18, U20, SENIOR, MASTER, OVERALL

Age groups changed from 2026-27: previous seasons used U11/U13 (age-specific) and U15/U17/U20-Senior-Masters (combined).

Scoring uses top N counters per team (typically 3, but 4 for SENIOR/OVERALL) with lowest total winning. Each missing counter incurs a penalty calculated per race: the number of participants in that competition plus ten points.

### Key Processing Concepts

**Adjustments**: Manual corrections stored in `data/adjustments/{year}/{event}/` to fix timing errors, gender misclassifications, or position corrections. Applied via `adjust_times()` and `adjust_places()`.

**Club Submissions**: Clubs submit Excel spreadsheets with their runners in finish order. These are parsed to match timing data with runner identities.

**Results Merging**: The core process joins timing data (times.csv) with finish positions (places.csv) and club submissions to produce complete results with runner names, clubs, times, and positions.

**Points Calculation**: Team points are calculated by summing positions of top N counters. Lower total wins. Managed in `adapter_points.py`.

**Deterministic outputs**: Generated results files (HTML/PDF/CSV) are committed artefacts and must not change between runs unless the underlying data changes. HTML is produced by `tools/src/adapter_html.py` (no uuids, no timestamps — keep it that way; the old `pandas.Styler` output embedded a random `table_uuid`, which is why it was replaced). PDF byte-stability is environment-scoped: within the same wkhtmltopdf engine (patched-Qt wkhtmltox in CI) PDFs are stable, but they differ across engines (font metrics) — see the PDF notes in `docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md`. Any file listing that feeds output order must be sorted.
- **Doc links to generated artefacts**: point at the GitHub-renderable sibling — `…/markdown/<name>.md` or a CSV `tree/` URL — never at raw `.html` paths (GitHub shows HTML source, not the page). The styled pages remain at [results.westleague.org.uk](https://results.westleague.org.uk/); the CI-owned event block links the volunteers page as markdown for this reason.

## Season documentation

### Adding a new event block

When a new event is processed, add a `#### Event #N` block to the current-season section of `README.md` (under `### {YEAR}`), following the existing Event #1 pattern:

- Title line: `* [Event #N, {venue}, {town}](https://results.westleague.org.uk/results/provisional/{YEAR}/{N}/html/): {date}`
- Sub-bullets: the submission cut-off used ("Processed all team submissions that have been received by: ..."), any known fixes, the missing-teams list link, the host club, attendance, the volunteers link, and data-variation links (CSV/markdown on GitHub).
- Take the attendance figure from `results/provisional/{YEAR}/{N}/meta.json` (`attendance.total`) once the event is processed — do not leave it TBC.

When an event processes in CI, the results workflow maintains the mechanical fields of the block (the processed cut-off stamp, the attendance figure, and the standard links) — owner-written lines (venue wording, host, fix notes) are preserved. When processing locally and editing the block by hand, keep to the same shape so the renderer's updates stay idempotent.

### Archiving a season

When a new season starts (eg. 2027-28):

1. Move the finished season's section (eg. `### 2026-27`) out of `README.md` into a new `README.{year}.md`, following the structure of `README.2025-26.md` (season overview, per-event blocks, processing notes).
2. Point `README.md` at the new season and add the archived season to `PREVIOUS_SEASONS.md` — a `## {year}` heading whose link text names the right season (a copy-paste trap we have hit before).
3. Revisit the `.gitignore` workbook-tracking exception (currently `!data/2026-27/*/club-submissions/**/*.xlsx`, 2026-27 only): extend it to the new season or drop it, per the owner's decision.

## Changelog

`CHANGELOG.md` at the repository root summarises notable changes over time. It uses [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) conventions — entries grouped under `Added` / `Changed` / `Fixed` / `Removed` — but this project does not tag releases, so sections are dated eras (newest first), not versions. Keep it current:

- **Update it in the same change** that lands user- or maintainer-visible work — features, fixes, tooling/infrastructure, behaviour changes. Add or amend bullets under `## [Unreleased]`, one high-level line per change.
- **Do not list** routine per-event results corrections, late club submissions or README housekeeping — the changelog is a high-level summary, not a commit digest. When in doubt, ask whether a reader of the changelog would care.
- **Cut a new era section** when a natural boundary closes (e.g. a season starts or ends, or a significant engineering round lands): rename `## [Unreleased]` to `## [YYYY-MM] - <Title>` (or `## [YYYY-MM – YYYY-MM] - <Title>` for a multi-month era), keep sections newest first, and leave a fresh `## [Unreleased]` above the new section.
- **Only committed work goes in** — never list uncommitted or unmerged branch work.
- Trace every entry back to the git history, keep entries high level, and use British English.

## Important Notes

- `uv run pre-commit install` (or `make hooks`) installs the pre-commit hooks: ruff and ty run on every commit, using the exact versions in `uv.lock` (the pytest suite runs in CI, not on every commit). Skip a hook for one commit with `SKIP=ruff git commit ...` (or `SKIP=ty`, `SKIP=all`). This is not enforced on fresh clones until you run the install once.
- Never commit directly to `main` — all work (including agent work) goes on a feature branch (e.g. `tidy/dec2026-entry-point`, `upgrade/dec2026-toolchain`) and reaches `main` via a pull request. `main` is protected by a repository ruleset: no direct pushes, no force-pushes/deletion; PRs need one approving review from a code owner of the changed files plus green `test (3.14)` and `test-quality` on an up-to-date branch. `.github/CODEOWNERS` routes approvals: the maintainer owns everything, `data/**` may additionally list volunteer reviewers (see `docs/DEVELOPMENT.md` "How `main` is protected"; full settings record: `docs/REPOSITORY-SETTINGS.md`). Agents must never push, merge or force-push `main`, or work around the ruleset
- Branch naming for results work: event PRs use `event/<season>-event-<n>-initial` (amendments before merge ride the same branch; after merge, `event/<season>-event-<n>-update`, then `-update-2`, …); documentation PRs use `docs/<slug>`; `results-automated/<season>-event-<n>` belongs to the results workflow alone. See `docs/PROCESSING-A-NEW-EVENT.md#branch-naming`
- The pipeline prints a compact log: step banners with timings, counts, and `WARNING`s for data issues (missing/extra/mismatched submissions — chase the clubs, then re-run). `ERROR` means the tool itself failed and it exits non-zero, so `make` stops. `LOG_LEVEL=DEBUG` shows per-record/per-file detail (default `INFO`). Logging is configured once in `tools/src/utils_logging.py` (`init_logging()` at start-up) with data-quality findings as warnings and tool failures as errors — keep log lines terse, at the right level, and on the shared logger
- The event workbook (`.xlsx`) is a local input at `data/{year}/{event}/club-submissions/event.xlsx`, alongside the club submission workbooks — no external credentials or network access needed
- Submission workbooks (event.xlsx + club `<club number>.….xlsx` files under `club-submissions/`) are tracked in git for the **2026-27 season only** (narrow `.gitignore` exception — revisit the pattern when 2027-28 starts); non-workbook clutter (`.numbers`, large PDFs, `.DS_Store`) stays ignored
- The `.env` file must be configured with `PROCESS_YEAR` and `PROCESS_EVENT` before running processing scripts; it is no longer tracked by git, so if it goes missing (e.g. after switching branches that still tracked it) recreate it with `cp .env.example .env`
- Results are provisional until all club submissions are received
- The codebase acknowledges it started with hexagonal architecture intent but evolved pragmatically for delivery speed
- PDF generation (`adapter_pdf.py` via `pdfkit`) requires a `wkhtmltopdf` executable. The original is discontinued; macOS uses the PDFKiln Homebrew shim — see `docs/MACOS.md`; on Linux (and CI runners) `wkhtmltopdf` installs from the distro via apt — see `docs/LINUX.md`; Windows has no such shim — see `docs/WINDOWS.md`. Set `GENERATE_PDF=false` in `.env` to skip PDF generation entirely where no binary is available
- CI generates results automatically: the `Generate results` workflow (`.github/workflows/results.yml`) fires when submissions (`data/*/*/club-submissions/**`) or adjustments (`data/adjustments/**`) land on a branch (and via manual dispatch once the workflow is on `main`), regenerates results and the README event block, commits back to the branch and opens a PR to `main` — merging publishes via GitHub Pages, so review the diff before merging. Seasons/Events not excluded in `ci-control.toml` are processed (unlisted means processed); onboard a season by tracking its workbooks, offboard one by adding it. Runbook: `tools/README.md`; plan and dry-run evidence: `docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md`
- GitHub Pages runs Jekyll/Liquid over **every Markdown file**: GitHub-expression digraphs (dollar + double-brace) and Liquid tag pairs must never appear literally in `.md` files — they break the site build (PR #75 hotfix; see `docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md`). Keep that syntax in workflow YAML only
- Planning documents (task plans, migration plans and their reviews, options docs) live in `docs/planning/` — not the repo root and not elsewhere under `docs/`. Name them after the month/year of the round they cover (e.g. `DEC2026-TIDYUP3_PLAN.md`), and keep cross-references between them pointing at `docs/planning/`. Documents whose work is predominantly complete are moved to `docs/planning/completed/` rather than deleted; cross-references to a moved document must be updated to its new path in the same change. Documents still awaiting an owner decision (e.g. options/recommendation docs) stay in `docs/planning/` proper.

## Agent skills

Humans working alongside agents have their own guide —
[docs/USING-AI-TOOLING.md](docs/USING-AI-TOOLING.md) — recording these rules
from the delegating-and-reviewing side. Keep the two consistent; this file
remains the authority for agents.

### Issue tracker

Issues are markdown files under `.scratch/<feature>/` in this repo (local-only, git-ignored). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary, used as-is (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the repo root plus `docs/adr/`. Use the glossary's terms, not `_Avoid_` synonyms; code/glossary mismatches are always filed as issues. See `docs/agents/domain.md`.
