# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project does not cut tagged releases, so sections are organised by dated
era (newest first) rather than by version number. Within each section, changes
are grouped under `Added`, `Changed`, `Fixed` and `Removed`.

This is a high-level summary. Routine per-event corrections, late club
submissions and README housekeeping are not listed individually; each season's
notes call out the significant ones. For full detail, see the git history and
the per-season READMEs (`README.*.md`).

## [Unreleased]

### Added
- `tools/fetch-submissions.py` recognises which uploader produced an upload (via the plugin's `pageid`): files from the timing-file page are reported separately and never staged as club submissions; `--stage-event-file` stages them as `event.xlsx` (never overwriting). Club matching now honours the submission form's `N - Club` dropdown declaration (score 0.99) and any `club`-/`email`-like userdata field label, not just the old literal `Club name`/`Contact email`. New tests throughout.
- `tools/clubs-dropdown.py` (+ `tools/src/clubs_dropdown.py`, unit tests): prints the club picklist for the WordPress submission-form dropdown — the `l:` item list (`N - Club Name`, plus an "Other - not listed" escape hatch) or the full `userdata`/`userdatalabel` shortcode fragment (`--attribute`), with validation that rejects separators the Iptanus uploader can't express. See `docs/planning/completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md`.
- Markdown twins for both results indexes (`markdown/index.md` next to each `index.html`), listing the same links with human-friendly labels, so the event and league-standings indexes render on GitHub like the per-page markdown tables; READMEs and guides now link generated artefacts at their markdown/CSV siblings (volunteers page, standings, indexes) instead of raw `.html` paths, and the CI-owned event block links the volunteers page as markdown.
- `docs/USING-AI-TOOLING.md` — the human companion to `AGENTS.md`: golden rules to enforce when delegating to AI coding agents, repo-specific traps, how to review agent work, and what never to delegate silently.
- `docs/adr/` convention stub (numbered ADRs, status headers) — the directory `docs/agents/domain.md` references.
- `docs/DEVELOPMENT.md`: "Reading the pipeline output" (annotated transcript, INFO/WARNING/ERROR, the no-`--help` trap) and "Publishing results (GitHub Pages)" sections.
- `docs/PROCESSING-FROM-BROWSER.md` + a "Branch naming" section in `docs/PROCESSING-A-NEW-EVENT.md`: a no-install, browser-only path for volunteers to process an event end to end (upload via GitHub's web UI to `event/<season>-event-<n>-initial`, CI regenerates and opens the PR, merge publishes), plus a documented branch convention for event results (`initial`/`-update[-N]`), documentation (`docs/<slug>`) and the workflow-reserved `results-automated/` namespace. Verified with a CI dry run (scratch branch, PR closed unmerged) and signposted from the developer guide, README and AGENTS.md.
- Markdown twins for the league-summary pages (`club_position_summary.md`, `by_*.md`) so the standings index renders on GitHub without 404s; club names in tables link to the club website (new tab) and the raw "Website" column is gone from rendered output; every generated page carries a one-line recap of what it shows; standings pages label the per-event points columns `Event N` (the committed CSV keeps raw event numbers) and the wide club-summary table fits the page width.

### Fixed
- `docs/PROCESSING-FROM-BROWSER.md` falsely claimed club workbooks could not be retrieved without server access: volunteers with WordPress admin access can download them from the uploader's **Uploaded Files** page in `wp-admin`. (PR #95 follow-up.)
- Consistency fixes: `meta.json` attendance counters are now computed from the finisher records and reconcile exactly with the reported attendance total; pages listing the affected finishers carry an explanatory footnote.

### Changed
- `main` is protected by a repository ruleset (see "How `main` is protected" in `docs/DEVELOPMENT.md`): no direct pushes or force-pushes, PRs require one approving review from a code owner (`.github/CODEOWNERS` — the maintainer owns everything; `data/**` may list volunteer reviewers who can then self-manage data-only PRs) plus green `test (3.14)` / `test-quality` checks on an up-to-date branch; the maintainer alone holds bypass.  Full record of the settings change (classic protection removed, ruleset created and revised, CODEOWNERS added), with rationale and known limitations, in `docs/REPOSITORY-SETTINGS.md`. Documented in the developer guide, `AGENTS.md`, the contribution docs and the browser-only runbook.
- `docs/PROCESSING-A-NEW-EVENT.md`: the race-day timing workbook now has a documented intake route — the password-protected "Timing file submission" page on the league site (uploads land on the web server; collect via wp-admin or SSH and commit as `event.xlsx`); email is now the fallback rather than the norm.
- Generated results HTML rebuilt on one shared, self-contained renderer (`tools/src/adapter_html.py`; `pretty_html_table` and the `pandas.Styler` `to_html` paths are gone): proper doctype/head/title, inline CSS, no JavaScript or external assets, deterministic bytes, print/PDF-friendly output (CI PDFs now render with print media CSS so tables fit A4 portrait). Event and standings index pages are grouped by race/competition with human-readable link text; every page carries the league header/footer and a link back to the index; the 2026-27 provisional artefacts were regenerated with the new renderer.
- Documentation restructured around its audiences: `README.md` is now the public front door (latest results, league standings link, submission signpost, short "how results work"), with the results explainer moved to a new `docs/RESULTS-EXPLAINED.md` and the publishing/CI notes folded into `docs/DEVELOPMENT.md`; `tools/README.md` is now a pure tool reference (stale TODO sections removed; the annotated run transcript moved to `docs/DEVELOPMENT.md`). Canonical homes for each fact are recorded in the developer guide.

## [2026-12-11] - Automated results and developer documentation

### Added
- `tools/fetch-submissions.py` (+ `tools/src/fetch_submissions.py`, unit tests): pulls new club Submission workbooks from the WordPress server over rsync/SSH, matches them to clubs (form userdata + filename tokens, alias list), stages them as `<club>.<stem>.xlsx` under `data/<season>/<event>/club-submissions/` and `git add`s them. Defaults to uploads since the last run (ledger-tracked); never commits or pushes. Run directly or via `make fetch` (`make fetch ARGS="--dry-run"`). Alias entries in `clubs.csv` are validated with actionable warnings (garbage/duplicate/clashing aliases are skipped, not silently mis-matched). See `docs/PROCESSING-A-NEW-EVENT.md` §3b and `docs/planning/completed/DEC2026-WEB-UPLOAD_PLAN.md`.
- `data/reference/clubs.csv` gained an `Aliases` column (pipe-separated, keyed by club row) for the fetch tool's matcher; `data/reference/clubs.byname.csv` regenerated accordingly; the results pipeline ignores the new column.
- `docs/DEVELOPMENT.md` — developer guide: setup from a fresh clone, how the pipeline fits together, configuration, the repository map, and where each document lives; linked from the README, `tools/README.md` and `AGENTS.md`.
- The automated results PR notes (body on first run, comment on re-runs) now link each Event's key results — the results directory tree and every `*.event.results.csv` race page (GitHub renders CSVs as tables) — as absolute URLs on the results branch, alongside attendance and the missing-submissions list.
- `docs/LINUX.md` — Linux (Ubuntu/Debian) setup guide covering local runs and GitHub CI runners, including `wkhtmltopdf` from apt with an `xvfb-run` headless note.
- `docs/MACOS.md` — macOS setup guide (the primary development platform, previously undocumented): uv, Xcode Command Line Tools, LF line endings, the PDFKiln Homebrew shim for PDFs, and the per-engine PDF determinism caveat; linked from `docs/DEVELOPMENT.md`, `docs/PROCESSING-A-NEW-EVENT.md`, `docs/WINDOWS.md`, `tools/README.md` and `AGENTS.md`, with the PDFKiln instructions consolidated there as their single home.
- Automated results generation in CI (see `docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md` for the plan, decisions and full dry-run evidence): the `Generate results` workflow regenerates an Event's results and updates the README event block when Submissions or Adjustments land, committing to the results branch and opening a PR to `main` (merging publishes via Pages). PDFs are generated in a pinned Ubuntu 22.04 job container from a SHA-256-verified patched-Qt wkhtmltox build — byte-stable, which Ubuntu's stock build is not (font-subset nondeterminism, found by the dry-run). `ci-control.toml` lists the Seasons/Events it never processes (permissive default); with the `tools/ci-resolve-target.py` target resolver and `tools/readme-event-block.py` README renderer (both tested, 100% coverage).
- `README.md` documents how results are published: GitHub Pages serves the repo from `main` via GitHub's built-in `pages build and deployment` workflow (custom domain via the root `CNAME`), and that CI does not generate results.
- `docs/LINUX.md` "Reproduce the CI job container locally": the exact workflow-matching container recipe (pinned distro, SHA-256-verified binaries, determinism gate by hand) for debugging CI locally.
- `AGENTS.md` documents how to maintain this changelog: update it in the same change as user- or maintainer-visible work, and how to cut a new dated era section.
- `make clean` removes the generated results for the configured event/season (`results/provisional/<year>/<event>/` and `teamStandings/`), refusing to delete anything with uncommitted changes.
- `LOG_LEVEL` setting for console output detail (`DEBUG` for per-record/per-file chatter; `INFO` default).
- `make hooks` installs pre-commit hooks (ruff and ty on every commit); the pytest suite runs in CI. AI agents must still run the full suite locally before committing (see `AGENTS.md`).

### Fixed
- CI passes the `CODECOV_TOKEN` secret to the coverage upload step (`codecov/codecov-action`), so uploads authenticate instead of relying on tokenless upload.
- The PDF footer-options unit test pins `PDF_FOOTER_TIMESTAMP` instead of reading the ambient `.env` (CI renders with the stamp off; found by the first in-CI suite run).
- `README.md` no longer describes `test.yml` as the only workflow in the repo (the `results.yml` results workflow exists too), and points readers at the developer guide.
- `docs/TESTING.md` refreshed: 376 tests across 19 modules (was 310/16), 99.62% coverage, full module list, corrected test-name example.
- `RESULTS.pdf` now honours `PDF_FOOTER_TIMESTAMP`; club submissions are processed in deterministic (numeric) order; a debug message printed a missing f-string literally; errors in the pipeline no longer exit 0.

### Changed
- Planning documents whose work is predominantly complete moved to `docs/planning/completed/` (the open options/decision documents remain in `docs/planning/`); `AGENTS.md` records the convention.
- Pipeline output is now brief and structured: `==>` step banners with elapsed time, per-step file counts and end-of-step summaries. Data findings (missing, insufficient or mismatched club submissions) are `WARNING`s that don't stop the run; `ERROR` means the tool itself failed and now exits non-zero, halting `make`.
- `RESULTS.pdf` no longer embeds a "last updated" stamp when `PDF_FOOTER_TIMESTAMP=false`; the whole PDF set then regenerates byte-identically.
- Missing-submission warnings name the clubs (number and name, e.g. `17 Calderglen Harriers`) so the chase list can be copied straight from the log.
- `AGENTS.md` pruned for accuracy and single-source-of-truth: duplicated quality/coverage/Python-3.14 notes removed (the Code quality section is now the one place they live), the CI results bullet points at its runbook, and a stale `dec2027` example fixed.

## [2026-12] - Toolchain and quality gates

### Added
- `make` single entry point running the full event pipeline (ingest → results → standings).
- ruff (lint) and ty (type checking) wired into `make` and CI as hard gates, with a baselined set of pre-existing diagnostics and a zero-new-findings policy.
- Integration tests covering the full pipeline, including self-contained fixtures; overall coverage raised to ~99%.
- `PDF_FOOTER_TIMESTAMP` option to omit the PDF footer timestamp; single-race PDFs are re-merged through pypdf to strip time-varying metadata.
- `GLOSSARY.md` domain glossary and agent working conventions (`AGENTS.md`, formerly `CLAUDE.md`).

### Changed
- Replaced Google Sheets ingestion with a local Excel processor: the event workbook and per-club submission workbooks now live under `data/{year}/{event}/club-submissions/`.
- Migrated from pipenv to uv; Python 3.14; pandas 2.3 and numpy 2.x.
- `.env` is no longer tracked; `.env.example` documents the configuration and CI creates `.env` from it.
- Deterministic outputs: output file order follows sorted listings, team-points ties break deterministically (club number ascending), and single-PDF output is byte-stable.
- Planning and migration documents moved under `docs/planning/`; processing documentation refreshed (Windows support notes, process-a-new-event guide).

### Fixed
- `int()` applied to a single-element Series in team results.
- Deterministic ordering of team-results output filenames.

### Removed
- pipenv/Pipfile tooling.
- The Google Sheets ingestion path.

## [2026-10 – 2026-11] - 2026-27 season kick-off

### Added
- 2026-27 season setup: age categories updated (U11→U12, U13→U14, U15→U16, U17→U18); Event #1 processed (Brediland Park, Paisley, 31 October 2026) with staged club-submission result sets.
- Queen's Park AC added to the club registry.

### Changed
- 2025-26 season archived as confirmed.

### Fixed
- Corrections absorbed as club submissions arrived: finish-position transcriptions, U12 boys team results, malformed submission workbooks, gender recording.

## [2026-01] - Test infrastructure and the 2025-26 season

### Added
- pytest test suite and GitHub Actions CI workflow; contributor notes (`CLAUDE.md`).
- 2025-26 Event #1 (Strathaven, January 2026, hosted by East Kilbride AC; attendance 409) results.

### Changed
- numpy pinned `<2` to stay compatible with pandas 1.5.3.
- 2024-25 season archived as confirmed.

## [2024-12 – 2025-01] - 2024-25 season

### Added
- 2024-25 season: Event #1, Linn Park (14 December 2024, hosted by Giffnock North AC; attendance 408).
- 2023-24 season archived as confirmed. Note: Event #2 (Strathaven, 25 January 2025) was cancelled due to an amber weather warning.

### Fixed
- Giffnock resubmission and Calderglen submissions processed (January 2025).

## [2024-01 – 2024-03] - 2023-24 season, part 2

### Added
- Event #2 (Bellahouston, 20 January 2024) and Event #3 (Erskine, 10 February 2024) results, with results refreshed as club submissions arrived.

### Changed
- 2023-24 team standings updated after Bellahouston and Erskine; final corrections applied (March 2024).

## [2023-09 – 2023-12] - 2023-24 season, part 1

### Added
- meta.json gains an attendance-by-gender breakout (September 2023).
- PDF results generation and publication (November 2023).
- Event #1, Kilmarnock (18 November 2023).
- 2022-23 season archived as confirmed (October 2023).

### Changed
- pandas pinned to v1.

## [2023-01 – 2023-04] - 2022-23 season, part 2

### Added
- Team standings published as HTML, with a site index and navigation (February 2023); results published on the GitHub Pages site.
- Event metadata (including geolocation) and a per-club participation breakout in meta.json (April 2023).
- Event #2 (Kilmarnock) and Event #3 (Bellahouston) results, and league standings after three events.

## [2022-11] - Initial release

### Added
- Initial commit (18 November 2022) and first end-to-end run for 2022 Event #1 (Strathaven): Google Sheets → CSV ingestion, results generation, team points with an OVERALL competition (4 counters), adjustments files for manual corrections, club registry and gender mapping.
- README with results explainer and submission instructions; LICENSE.

[Unreleased]: https://github.com/rleyton/westleague/commits/main
