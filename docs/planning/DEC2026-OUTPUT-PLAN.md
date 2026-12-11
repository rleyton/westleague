# Task Plan: DEC2026 — consistent, informative console output for a results run

## Overview

Review the console output of a full results run (`make`), catalogue where it is
verbose, inconsistent or misleading, and plan a focused clean-up so the log is
short, deterministic, actionable and consistent across the four tools.

Related completed work (same branch, `tidy/dec2026-make-clean`): `make clean`,
which removes the generated results for the current `.env` configuration.

## Requirements

### As Provided

> "I'd like to review the output generated for a results run. It is verbose and
> confusing/inconsistent. Review the output across a full run, and present a
> plan to make it consistent and informative."
>
> "Whilst working on this, add a 'make clean' which will remove generated
> results files for the current configuration."

### As Understood

- Deliverable 1: a written review of a full run's output, with evidence.
- Deliverable 2: this plan.
- Deliverable 3: `make clean`, scoped to the current `PROCESS_YEAR`/`PROCESS_EVENT`
  configuration. Owner decisions (this session): remove the **event results**
  (`results/provisional/<year>/<event>/`) and the **season standings**
  (`results/provisional/<year>/teamStandings/`); **refuse** to delete anything
  with uncommitted modifications or untracked files; inputs (workbook, club
  submissions, adjustments, `data/`, `club-parsed/`) are never touched.
- The plan itself is not yet implemented; implementation order is proposed
  in the phases below. Committed artefacts (file names, formats) must not churn.
- House rules apply: feature branch (done), plan lives in `docs/planning/`,
  British English, lint/typecheck gates stay green.

## Evidence: what a full run actually looks like

Full `make` run for `PROCESS_YEAR=2026-27`, `PROCESS_EVENT=1`, captured
2026-12-11 to a transient log file during analysis (counts below are the
evidence; the file itself is ephemeral):

- **443 lines** total: 4 make-echoed command lines, then 439 log records —
  392 INFO (89%), 34 DEBUG, 7 WARNING, 6 ERROR. **Exit code 0 despite 6 ERRORs.**
- **172 of 443 lines (39%)** are the `"<Club> holds position N in <COMPETITION>"`
  block from `tools/team-results.py:131` — one per club per competition.
- 32 × `Wrote: …html` — the only artefact-write lines logged; CSV, Markdown,
  `index.html`, `meta.json`, standings, missing-teams and volunteers outputs
  are written silently.
- 19 occurrences of the literal `"1 records"` (missing pluralisation).
- 34 DEBUG records are visible only because `process-results.py` and
  `team-results.py` call `basicConfig(level=logging.DEBUG)` while the other two
  tools use INFO — equivalent events are shown or hidden depending on the tool.
- Debug-class detail visible in a default run: `Processing M:U12 in U12_Boys`
  (INFO, ×20), `Recording results for …` (DEBUG, ×16), `Disposing empty
  results …` (DEBUG, ×4) — detail that belongs behind a DEBUG flag, not in a
  normal run.
- Two tools share none of each other's conventions; every step announces itself
  differently: `Processing worksheet:` / `Processing race:` / `Processing:` /
  `Processing year:` / `Loading …`.

### Defects and smells, by file

| # | Location | Issue |
|---|----------|-------|
| 1 | all four tools | Each calls `logging.basicConfig` itself with different levels; no shared format, no timestamps, no module names; nothing aggregates warnings/errors |
| 2 | `tools/club-submissions-to-csv.py:36` | `logging.debug("No submissions for race {race}")` — missing f-string prefix; prints literally |
| 3 | `tools/club-submissions-to-csv.py:15-25`, `src/adapter_excel.py:20-30`, `src/utils_functions.py:5-13` | `glob` results unsorted — club processing order (`49, 6, 27, 11, …`) is filesystem-dependent; violates the repo's sorted-output rule |
| 4 | `tools/event-to-csv.py:28` | `Processing worksheet: Summary` / `Template` logged at INFO, then silently skipped (the DEBUG "Ignoring…" line is invisible at INFO) |
| 5 | `tools/process-results.py:190,242` | `Wrote:` logged only for HTML outputs; CSV/MD/index/meta.json unlogged |
| 6 | `tools/team-results.py:131` | 172-line "holds position" block; content already published in `html/club_position_summary.html` |
| 7 | `tools/team-results.py:74-76` | "Skipping OVERALL event …" logged twice (once per gender), sentence-case slip |
| 8 | `tools/team-results.py:227` | Log path built from `YEAR_RESULTS` (trailing slash) → `results/provisional/2026-27//teamStandings` double slash |
| 9 | `tools/process-results.py:133` | Missing-submissions list printed as a raw set (`{40, 17, 34, 37}`): unsorted, unexplained (does not say these clubs submitted nothing but have results) |
| 10 | `tools/adapter_results.py:186` | ERROR text ends in "…recording issue?" — a question mark in an error message |
| 11 | `tools/club-submissions-to-csv.py` | Club `17.calderglen.xlsx` processed with zero log lines — silent no-op |
| 12 | `tools/process-results.py`, `tools/team-results.py` | Six ERRORs (too many submissions ×4, insufficient names, mismatched gender) yet exit code 0; nothing summarises them at the end |
| 13 | throughout | Gender tokens drift: `M:U12` vs `MASTER:male` vs `U12:M`; "Loading" vs "Processing" for the same action; `Finished` / `Finished processing:` / `Finished processing year:` |
| 14 | `Makefile` | Recipe lines are echoed (`uv run python …`) with no `@`; no step banners, no per-step timing |
| 15 | `tools/team-results.py` | No file-write logging at all for standings/index/breakouts |
| 16 | `tools/process-results.py:335` | `RESULTS.pdf` embeds an unconditional "This file was last updated at: …" datestamp in its summary page, so it differs byte-wise on every regeneration regardless of `PDF_FOOTER_TIMESTAMP` (the other PDFs are byte-stable with the stamp off — pypdf re-merges strip wkhtmltopdf's volatile metadata; verified 2026-12-11). Committed PDFs also currently carry the "updated:" footer stamp, so the first stamp-off regeneration diffs once |
| 17 | `tools/team-results.py:38` | "Processing: {event}" uses full path; fine but inconsistent with `process-results.py`'s `Processing: {DATA_DIR}` |

Not in scope of the review (observed, not acted on): `.vscode/settings.json`
modified and two untracked `club-submissions/` files predate this review —
untouched.

## Phases of Work

### Phase 1 — `make clean` (DONE, 2026-12-11)

- [x] `clean` target in `Makefile`: resolves `PROCESS_YEAR`/`PROCESS_EVENT` from
      `.env` via python-dotenv; refuses unless run inside a git working tree
- [x] Refuses if any path under `results/provisional/<year>/<event>/` or
      `results/provisional/<year>/teamStandings/` has uncommitted modifications
      or untracked files (`git status --porcelain`, deletions ignored); reports
      the offending paths and exits non-zero
- [x] Deletes only those two directories; prints per-target file counts; removes
      the emptied year directory if possible; never touches inputs or
      `data/`; `make`/`help`/`.PHONY`/AGENTS.md updated
- [x] Tested: untracked-file refusal, modified-file refusal, happy path,
      restoration via `git checkout -- results/`

Note: `make clean` permanently removes git-ignored files inside the target
directories (e.g. `.DS_Store`) — they cannot be restored. Tracked artefacts
are unaffected.

### Phase 2 — Logging foundation (DONE, 2026-12-11)

- [x] New `tools/src/utils_logging.py`: `init_logging()` — single place setting
      format (`%(levelname)s: %(message)s`) and level from `LOG_LEVEL`
      (default `INFO`); a counting handler records ERROR+ records; `Step`
      banner helper with elapsed time; `exit_if_errors()` for D1
- [x] Deleted the four divergent `basicConfig` calls; every tool calls
      `init_logging()` once at start-up
- [x] Level discipline applied (DEBUG per-record, INFO milestones, WARNING
      actionable anomalies, ERROR tool failure)
- [x] `LOG_LEVEL` documented in `.env.example`
- [x] Unit tests for `utils_logging.py` (7 tests; module at 100% coverage)
- Note: `tools/src` modules were left on plain `logging.<level>` (root logger)
  rather than per-module `getLogger(__name__)` — with a fixed one-line format
  the extra noise bought nothing; revisit if per-module filtering is ever
  needed

### Phase 3 — Structure and signal (DONE, 2026-12-11)

- [x] Step banners from the tools (`==> …`, with elapsed time on completion);
      `@`-prefix on the make recipes so banners are the headers
- [x] "holds position" block deleted (D2); one summary line per tool instead
- [x] One summary block at the end of each tool (counts, output directory);
      final artefact summary line in `process-results`
- [x] Per-(club, race) `Processed:` lines and per-file `Loading …` lines
      demoted to DEBUG; per-file artefact writes logged at DEBUG
      (`export_results`, PDF writers); INFO now carries only banners,
      milestones and summaries (~30 lines for a full run)
- [x] D3 implemented as per-class line(s) at INFO, per-file at DEBUG

### Phase 4 — Determinism (DONE, 2026-12-11)

- [x] `sorted()` club iteration (numeric prefix) in `fetch_clubs_from_dir`;
      `fetch_races_from_dir` returns sorted races
- [x] Missing-submissions list now `sorted()` and self-describing
      (`no club submission received for: 17 Calderglen Harriers, 34 Kilbarchan AAC, …`)
- [x] Verified: two independent `make clean && make` runs produce
      byte-identical trees (all 2,662 files hashed); all non-PDF artefacts
      are also byte-identical to the committed baseline. PDFs regenerate
      byte-identically run-to-run with `PDF_FOOTER_TIMESTAMP=false`
      (RESULTS.pdf included, per D4)

### Phase 5 — Message hygiene (DONE, 2026-12-11)

- [x] `{race}` f-string bug fixed; `"1 records"` gone (summary uses counts);
      ERROR "…recording issue?" → warning without the "?"; gender tokens
      unified to the M/F style; end-of-tool messages standardised
- [x] `YEAR_RESULTS_OUTPUT` no longer double-slashes; single OVERALL skip
      line (DEBUG); ignored worksheets logged at DEBUG with reason
- [x] `17.calderglen.xlsx`-style no-ops now logged at INFO
      (`No submissions found in <file>`)
- [x] Tests updated (`test_adapter_results.py` now captures WARNING);
      integration tests unchanged (all four tools still exit 0 on the
      2026-27 baseline fixture)

### Related decisions taken during implementation (2026-12-11)

- Data-quality findings (too many/insufficient/mismatched club submissions,
  races with no submissions yet, age/gender mismatches) are **WARNING**, not
  ERROR: they are recurring conditions of real events, and elevating them
  would make `make` fail on every real run. ERROR is reserved for the tool
  failing to do its job (unreadable workbook/club file, unexpected exception).
  This was confirmed with the owner (see D1 note).
- `.env.example` documents `LOG_LEVEL` and the expanded `PDF_FOOTER_TIMESTAMP`
  (it now also gates the RESULTS.pdf "Last updated" line, per D4).

### Phase 6 — Errors and exit codes (DONE, 2026-12-11)

- [x] Every tool exits non-zero if anything was logged at ERROR
      (`exit_if_errors()` in `utils_logging.py`). Data-quality findings are
      WARNING (see Phase 5 note); ERRORs are tool failures. Integration tests
      confirm the 2026-27 baseline run exits 0 on all four steps.
- [x] Final summary printed by each tool (counts + output location)

### Phase 7 — Verify and document (DONE, 2026-12-11)

- [x] Full `make` run captured post-change: **33 lines** (was 443), zero
      misleading lines, byte-identical regeneration verified (Phase 4)
- [x] `pytest` 315 passed; `ruff` clean; `ty` clean (no new diagnostics)
- [x] `.env.example` documents `LOG_LEVEL` and the expanded `PDF_FOOTER_TIMESTAMP`
- [x] Docs updated: `tools/README.md` (rewritten example run + how to read
      the log + `make clean`), `docs/WINDOWS.md` (`LOG_LEVEL` note),
      `AGENTS.md` (logging contract for agents), `.env.example`
      (`LOG_LEVEL`, expanded `PDF_FOOTER_TIMESTAMP`). Top-level README keeps
      its pointer to `tools/README.md`. CHANGELOG entry belongs to the commit
      that lands this work — this doc is part of that commit

## Open decisions (owner input needed)

- **D1 — Exit codes. DECIDED 2026-12-11: yes.** Any logged ERROR fails the
  step with a non-zero exit. Consequence: `make` halts at the failing step
  (e.g. `results` failing means `standings` never runs) — publishing becomes
  all-or-error-free.
- **D2 — "holds position" block. DECIDED 2026-12-11: delete entirely.** The
  data remains in `club_position_summary.html`.
- **D3 — Artefact log granularity. DECIDED 2026-12-11: unsure → resolved by
  default:** one line per artefact *class* per step at INFO
  (~4–6 lines for `process-results.py`, ~3 for `team-results.py`), one line per
  *file* at DEBUG (visible with `LOG_LEVEL=DEBUG`). Revisit if the summary
  lines feel too coarse in practice.
- **D4 — `RESULTS.pdf` datestamp. DECIDED 2026-12-11: gate on
  `PDF_FOOTER_TIMESTAMP`.** The "Last updated" line prints only when the footer
  stamp is enabled, so `PDF_FOOTER_TIMESTAMP=false` yields a fully
  byte-stable PDF set. (Verified: the pypdf re-merge already strips all other
  volatile metadata; the datestamp line was the only residual drift.)
- **D5 — Timestamps. DECIDED 2026-12-11: elapsed time on step banners only**
  (no per-line `%(asctime)s`).

## Progress Tracking

**Current Phase:** Complete
**Status:** All phases done and verified 2026-12-11
**Last Updated:** 2026-12-11

## Notes

- The run used `PDF_FOOTER_TIMESTAMP=false` temporarily to minimise diff noise;
  restored `.env` afterwards. The 21 tracked PDFs reported modified because the
  committed copies carry the "updated:" footer stamp (page content) and the
  review ran with the stamp off; all were `git checkout --`-restored, and the
  tree matches `main` except `Makefile`, `AGENTS.md` and this document.
- `make clean` was verified against a dirty/untracked fixture and a happy path;
  no tracked file was lost. The `.DS_Store` files inside the target dirs were
  permanently removed by the test (they were already git-ignored).
- Tests: `uv run pytest` (315 passed), `ruff` clean, `ty` clean after
  implementation; the two clean-regeneration runs were byte-identical.
- The 443 → 33 line reduction comes from: banners + per-step summaries
  (Phase 3), removal of the 172-line holds-position block, demotion of the
  per-file lines to DEBUG, and WARNING-only data findings. 33 lines include
  the 13 data-finding WARNINGs the 2026-27 event-1 submissions genuinely
  produce — those are the signal, not noise.
- Plan self-review (2026-12-11, pre-implementation): corrected a level mislabel
  in the evidence list (`Recording results` is DEBUG, not INFO); added explicit
  demotion of the `Processed:`/`Loading` lines (the ≤150-line target is
  otherwise unreachable); added the two log-text-asserting unit tests to
  Phase 5 scope; added unit-test requirement for `utils_logging.py` (coverage
  gate measures `tools/src`); noted the D1 consequence that `make` halts at the
  failing step; corrected the PDF-drift claim after inspecting the artefacts
  (volatile metadata is already stripped via pypdf re-merge — the observed diff
  was the committed PDFs' "updated:" footer stamp minus my stamp-off run; the
  only genuine residual drift is `RESULTS.pdf`'s own "Last updated" line, D4).

## Completion Criteria

- [x] `make` output fits the agreed summary format: banners, per-step counts,
      zero unexplained lines — 33 lines for the reference event
- [x] Output identical on repeated runs (same order, same wording) — verified by
      two byte-identical clean regenerations
- [x] All four tools share one logging configuration; `LOG_LEVEL=DEBUG` shows
      the old noise under a flag
- [x] Every written artefact type appears in the log; ERRORs now fail the tool;
      data findings are WARNINGs counted in the step output
- [x] No committed artefact changes except none needed; `RESULTS.pdf` gated on
      `PDF_FOOTER_TIMESTAMP` per D4
- [x] Tests pass (315), coverage ≥ 85%, `ruff` clean, `ty` clean
- [x] Docs updated (this plan current)

**Status: complete 2026-12-11** — implemented, verified end-to-end, documented.
Only the CHANGELOG entry remains, and it belongs to the commit that lands
this work (see `AGENTS.md` → Changelog).
