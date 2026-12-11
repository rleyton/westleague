# Task Plan: Automated results generation in CI

## Overview

Implement the GitHub Actions workflow that regenerates an Event's results —
CSVs, markdown, HTML, **PDFs** and the README event block — whenever club
**Submissions** or **Adjustments** land for a non-excluded **Season**/**Event**,
committing to the results branch with an automatic PR to `main`; merging that
PR publishes via GitHub Pages. Companion deliverable: `docs/LINUX.md`
(Ubuntu/Debian + GitHub CI runners) alongside `docs/WINDOWS.md`.

This plan began life as an **options document** (December 2026 round-2
tidy-up, `completed/DEC2026-TIDYUP2_PLAN.md` → Phase 2). The owner reviewed
the options and gave direction on 2026-12-11; those decisions are recorded
under **Notes → Decision record** and are now load-bearing requirements. This
revision restructures the document into an executable plan; it is ready to
build once the owner signs it off.

> **Terminology.** Glossary vocabulary throughout: **Season** (e.g. 2026-27 —
> the config key is still `PROCESS_YEAR`, a code/glossary mismatch tracked as
> a `.scratch` issue, not renamed here), **Event**, **Submission**,
> **Adjustment**, **Provisional**, **Standings**. Automation changes none of
> the domain semantics: CI-generated results are **Provisional** until every
> **Club**'s **Submission** has been received.

## Requirements

### As Provided

Round-2 tidy-up item (verbatim from `completed/DEC2026-TIDYUP.md`):

> Identify options for how to 'control' how the github CI runs and generates
> ACTUAL RESULTS automatically (ie. on submission on a new-event results
> branch). Perhaps a control file for years to automatically process (so
> previous years/events aren't processed in this way)

Owner direction, 2026-12-11 (verbatim from review notes):

> - the control file should set season exclusions (thus, all previous seasons
>   prior to 2026-27) not inclusions. So default should be to process if not
>   listed.
> - add support for Linux in the project (Windows and Mac are documented
>   already; add one for Linux). This should cover running on ubuntu and
>   github CI runners
> - An automated run on CI should generate the PDFs, and should also add (or
>   update) the relevant README block with links
> - website publication is covered by github pages (see notes)

### As Understood

1. **Exclusion-based control file.** A tracked control file lists the
   Seasons/Events CI must *never* auto-process; an unlisted Event IS
   processed when its Submissions/Adjustments change. Initial content: the
   four closed Seasons (2022-23, 2023-24, 2024-25, 2025-26), all Events.
2. **PDFs are generated in CI.** No `GENERATE_PDF=false` fallback as the
   primary path; the runner installs `wkhtmltopdf` from apt.
3. **README automation.** The workflow adds/updates the `#### Event #N`
   block in `README.md` (AGENTS.md convention) with results links,
   attendance, missing-submissions and volunteers links — idempotently.
4. **Publication = merge.** GitHub Pages serves `main` via GitHub's built-in
   `pages build and deployment` workflow (custom domain via root `CNAME`);
   no publish step exists or is needed in the results workflow. The human
   merge is the publish decision.
5. **Linux documentation** — `docs/LINUX.md`, covering local Ubuntu/Debian
   runs and the GitHub CI runner environment (which IS Ubuntu).

### Assumptions and Clarifications

- **Control-file format:** plan specifies `ci-control.toml` (stdlib
  `tomllib`, zero new dependencies) rather than the earlier `ci-control.yaml`
  straw-man (no YAML parser in `pyproject.toml`). Flagged for owner veto in
  the decision record; the mechanics are identical either way.
- **Branch layout:** results are committed back onto the branch the
  Submissions landed on (one PR shows Submissions + results + README
  together); a sibling results branch was the alternative — the same-branch
  default stands unless the owner says otherwise.
- **wkhtmltopdf from apt:** `adapter_pdf.py` uses only text header/footer
  options (`header-center`/`footer-center`, margins, encoding) — none of the
  patched-Qt-only features — so the distro's unpatched-Qt build should
  suffice. Verified in Phase 4 before the workflow relies on it; the archived
  patched-Qt `.deb` is the recorded fallback.
- **README block fields:** attendance comes from `meta.json`
  (`attendance.total`); links follow fixed patterns. Venue/town/host/date
  lines are carried over from the existing block (the `(Future event)` block
  already holds them); if they are absent the renderer leaves owner-written
  prose alone rather than inventing it.
- **Bot PRs get no automatic checks** (GitHub does not trigger workflows from
  `GITHUB_TOKEN`-authored events), which is also exactly why the bot commit
  cannot re-trigger the workflow. Verification therefore runs *inside* the
  generation workflow and the green run is linked from the PR body.
- New Seasons onboard with **no control-file edit** — only the existing
  `.gitignore` workbook-tracking extension and the README Season section.

## Verified Current State (2026-12-11)

- **CI** (`.github/workflows/test.yml`) runs tests only, on push/PR to
  `main`: `test` job (pytest; 85% coverage gate in `pytest.ini`;
  byte-identical integration tests anchor 2026-27 event 1) and
  `test-quality` (ruff, ty). uv toolchain (`astral-sh/setup-uv@v10.4.2`
  pinned, `uv sync --frozen`), `.env` synthesised from the example.
- **`make`** runs the full pipeline (`ingest → results → standings`) from
  `.env` (`PROCESS_YEAR`/`PROCESS_EVENT`); GNU make is preinstalled on
  ubuntu runners.
- **Reproducible output, PDFs included:** tie-break fix (PR #65);
  `PDF_FOOTER_TIMESTAMP=false` drops the footer stamp; single-race PDFs are
  re-merged through pypdf, stripping time-varying metadata — the whole PDF
  set regenerates byte-identically (CHANGELOG, 2026-12 era).
- **Committed artefact scope:** `data/{season}/{event}/` (ingested CSVs +
  `club-parsed/`) and `results/provisional/{season}/{event}/` are tracked;
  `results/provisional/{season}/teamStandings/` is generated but never
  committed for a Provisional Season (only `results/confirmed/…` ones are).
- **Publication:** Pages serves `main` root, deploys on every push to
  `main`, domain via `CNAME`, HTTPS enforced (`README.md` → "Publishing
  results (GitHub Pages)"); no workflow file for it exists in the repo.
- **Repo rules this work must honour:** all work on this branch
  (`ci/dec2026-automated-results`), never `main`; `uv run pytest` must run
  before committing (hooks run ruff+ty only); ruff zero-findings and the ty
  baseline are hard gates, new code clean from day one; deterministic
  generated output (sorted globbing, no random uuids); CHANGELOG updated in
  the same change as visible work, Unreleased section only.
- **wkhtmltopdf today:** macOS uses the PDFKiln shim; Windows has none
  (`docs/WINDOWS.md`); Ubuntu packages 0.12.6 in `universe` (`apt-get
  install -y wkhtmltopdf`), `xvfb` is preinstalled on GitHub runners.

## Phases of Work

### Phase 0: Branch and this plan — ✅ Completed 2026-12-11

- [x] Branch `ci/dec2026-automated-results` off `main` (3e4ac33)
- [x] Options doc revised per owner direction, then restructured into this
      executable plan (renamed `DEC2026-CI-AUTOMATED-RESULTS_PLAN.md` per the
      `docs/planning/` naming convention; cross-references updated in the
      same change)
- [ ] Owner sign-off on this plan (execution go-ahead)

### Phase 1: `docs/LINUX.md` — Linux support documentation — ✅ Completed 2026-12-11

Independent of the workflow machinery; can land first.

- [x] Write `docs/LINUX.md` mirroring `docs/WINDOWS.md` structure: setup
      (uv via curl installer; `git config --global core.autocrlf input`;
      `sudo apt install make` if needed — preinstalled on GitHub runners;
      `uv sync`; `cp .env.example .env`), running (identical commands), PDFs
      (`apt-get install -y wkhtmltopdf`, `xvfb-run -a` headless note,
      `PDF_FOOTER_TIMESTAMP=false`, `GENERATE_PDF=false` escape hatch), CI
      runners (`ubuntu-latest` is this environment; point at `test.yml` as
      the working recipe and at this plan for results generation), VS Code
      (POSIX `.venv/bin/python` path works as-is)
- [x] Wire it in wherever `WINDOWS.md` is cited: `docs/PROCESSING-A-NEW-EVENT.md`
      (make + PDFs sections), `tools/README.md` (`GENERATE_PDF` note), and
      the `AGENTS.md` PDF bullet

### Phase 2: Control file + target resolver — ✅ Completed 2026-12-11

- [x] `ci-control.toml` at repo root, initial content the four closed
      Seasons (whole-Season entries; per-Event `events = [...]` supported
      for the future):

      ```toml
      [[exclude]]
      season = "2022-23"
      # … 2023-24, 2024-25, 2025-26
      ```

- [x] New thin tool `tools/ci-resolve-target.py` (kebab-case, matching the
      other tools; importable logic in `tools/src/ci_control.py`) that:
      - reads dispatch inputs (`--season`/`--event`) **or** resolves changed
        `{season, event}` pairs from `--changed-files <path>` or a git diff
        (`--before`/`--after`), matching `data/*/*/club-submissions/**` and
        `data/adjustments/**` paths (results/ingested-CSV paths ignored —
        loop avoidance at resolver level);
      - filters out excluded Seasons/Events from `ci-control.toml`
        (stdlib `tomllib`); a missing or malformed control file fails
        loudly — the file is the guard rail;
      - emits GitHub step outputs: `targets` (JSON list), `count`, `skip`
        (no-op marker when nothing eligible remains) and single-target
        `season`/`event` convenience keys;
      - supports multiple Events per run (sorted, deterministic — event 2
        before event 10).
- [x] Unit tests (`tests/unit/test_ci_control.py`, 27 tests): exclusion
      filtering (whole-Season, per-Event, permissive default), dispatch/diff/
      changed-files input paths, multi-Event order, malformed/missing control
      file fails loudly, GitHub-output writing.

### Phase 3: README event-block renderer — ✅ Completed 2026-12-11

- [x] New thin tool `tools/readme-event-block.py` (logic in
      `tools/src/readme_block.py`) that renders/updates the
      `#### Event #N` block per the AGENTS.md convention:
      - the processed cut-off line stamped with the workflow run time
        (`--processed-at`; default now, UTC); attendance from
        `meta.json` (`attendance.total`); the Event date from the race
        `meta.csv` files (sorted glob — deterministic), rendered like
        "Saturday, 9th January 2027" with locale-independent tables;
      - **carry-over, never invention:** an already-processed block keeps
        its title verbatim; owner prose (fix notes) and linked `Hosted by`
        lines carry across; a `(Future event)` block converts in place,
        carrying venue/town/host from its `Provisionally …` line; a missing
        block is appended after the last Event block of the Season section;
      - **idempotent**: second run is byte-identical (tested); GitHub step
        output `changed=true|false` so the workflow commits README.md only
        when it actually changed.
- [x] Unit tests (`tests/unit/test_readme_block.py`, 23 tests): date/ordinal
      formatting, section/block finding, future→processed conversion,
      owner-prose and title preservation, idempotency, neighbouring-block
      protection, insertion point, loaders, and `main()` end-to-end on a
      fixture README.

### Phase 4: The workflow — `.github/workflows/results.yml` — ✅ Completed 2026-12-11

- [x] Verify the apt `wkhtmltopdf` build against our usage — **verified in an
      `ubuntu:24.04` container: 0.12.6, exit 0 headless,
      `header-center`/`footer-center` text rendered into the PDF** (we use no
      patched-Qt-only features — see `adapter_pdf.py get_options()`).
      **Then the dry-run proved the runner itself unusable: `ubuntu-latest`
      is now a newer Ubuntu ("resolute") whose archive dropped wkhtmltopdf
      entirely** ("no installation candidate"). Resolution: the job runs in a
      pinned `container: ubuntu:24.04` — which also shields the workflow from
      future ubuntu-latest drift. System packages (`git jq gh curl
      ca-certificates wkhtmltopdf`) install pre-checkout (actions need git;
      the PR step needs gh — noble universe carries gh 2.45). No `xvfb-run`
      wrapper needed; a commented fallback line is in the workflow.
- [x] Determinism gate step: stage the committed paths
      (`data/{season}/{event}`, `results/provisional/{season}/{event}`),
      second `make`, then `git diff --quiet` (index vs worktree catches
      rewritten files) plus a residual `??` check (catches files that only
      appear on the second run) — PDFs included (pypdf re-merge makes them
      byte-stable).
- [x] Commit + push-back step: identity `github-actions[bot]`, message naming
      the Season/Event(s) and linking the run; one commit per Event;
      `README.md` rides in the Event's commit (the renderer is idempotent,
      so an unchanged block stages nothing). Results are never committed to
      `main` — a main-targeted run works on a deterministic
      `results-automated/<season>-event-<event>` branch instead.
- [x] PR step via `gh` CLI; body carries per-Event attendance +
      missing-teams count, the determinism/pytest verification record (the
      bot PR gets no checks — this run IS its verification record), the
      Provisional and tie-break caveats, and the merge-publishes reminder.
      Never auto-merge.
- [x] Pins: `actions/checkout@v7` and `astral-sh/setup-uv@v10.4.2`, matching
      `test.yml`; `permissions: {}` at workflow level with minimal per-job
      grants; concurrency group per branch/dispatch; `timeout-minutes: 20`;
      `fetch-depth: 0` (the resolver diffs the push's before..after SHAs).
- [x] `actionlint` clean (shellcheck-inclusive).

### Phase 5: End-to-end validation (dry run) — ✅ Completed 2026-12-11

`workflow_dispatch` requires the workflow file on the DEFAULT branch, so
pre-merge validation used **push triggers**: a scratch branch off this one
(`ci/dryrun-results-e2e`), plus a junk `dry-run-trigger.xlsx` under
`data/2026-27/1/club-submissions/` (the `.gitignore` exception only
un-ignores `*.xlsx`; the parser's numeric-prefix rule ignores the junk
file). The scratch branch never merged — deleted after validation.
Dispatch mode (and the excluded-target dispatch path) gets a post-merge
verification pass instead.

- [x] **2026-27 event 1 regeneration** — run 48784860724 fully green
      (twelve dry-run cycles total; ledger in Notes). Determinism gate
      passed **with PDFs** (the SHA-256-pinned patched-Qt build is
      byte-stable in CI). Bot commit `7fcaaa9`; PR #76 auto-opened with the
      designed body (attendance 358, missing-teams link + count,
      in-workflow verification record, Provisional/tie-break/merge
      caveats). **Commit diff vs baseline: exactly one README line (the
      cut-off stamp) + the 19 PDFs; every CSV/markdown/HTML/meta/club-parsed
      byte byte-identical.**
- [x] **PDF parity** (one-off): CI (jammy, patched-Qt, DejaVu) vs macOS
      (PDFKiln) — extracted text identical; only line *wrapping* differs
      (font metrics). Understood and recorded; CI↔CI is byte-stable, which
      is the property the gate enforces. Full engine parity is the
      WeasyPrint follow-up's to settle.
- [x] **Excluded-season no-op** — junk Adjustment under
      `data/adjustments/2025-26/1/`: run 48785611786 succeeded in seconds,
      "Nothing eligible to process", all heavy steps skipped; no commit,
      no PR.
- [x] **Loop avoidance** — the bot's push (12:43:44Z) triggered zero new
      runs (`GITHUB_TOKEN` rule); the run list shows only human pushes.
- [x] **Cleanup** — PR #76 closed unmerged with an evidence pointer; the
      scratch branch deleted (remote and local).

### Phase 6: Documentation, changelog and PR

- [ ] `README.md` — the "Publishing results" bullet that calls CI generation
      "not-yet-implemented" becomes a short description of the live
      automation (triggers, control file, human merge = publish).
- [ ] `docs/PROCESSING-A-NEW-EVENT.md` and `tools/README.md` — the
      "Future direction" notes become "automated in CI; see
      `docs/planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md` and
      `.github/workflows/results.yml`".
- [ ] `AGENTS.md` — Important Notes gains the automation bullet (control
      file = exclusions; new-Season onboarding needs only the `.gitignore`
      extension; offboarding a Season = add it to `ci-control.toml`), and the
      "Adding a new event block" section notes that the mechanical block
      fields are bot-maintained.
- [ ] `CHANGELOG.md` — Unreleased entries (Added: workflow, control file,
      README automation, `docs/LINUX.md`; Changed: CI now generates results
      including PDFs). The era-cut decision is the owner's.
- [ ] **Document the local CI-equivalent run for other agents** (owner
      request 2026-12-11): `docs/LINUX.md` gains a "Reproduce the CI job
      container locally" section — the corrected recipe discovered in
      Phase 5, matching the workflow as shipped: on Apple Silicon use
      `docker run --rm --platform linux/amd64 ubuntu:22.04` (runners are
      amd64; the pinned deb is amd64); inside, `apt-get update && apt-get
      install -y git ca-certificates`; uv via the curl installer plus
      `uv python install 3.14` (no system python3 in the base image);
      `apt-get install -y jq make curl ca-certificates fonts-dejavu-core`;
      the SHA-256-verified wkhtmltox deb and gh tarball exactly as the
      workflow's toolchain step does them; `.env` with the event plus
      `PDF_FOOTER_TIMESTAMP=false`; then the determinism gate by hand —
      `make`, `git add -A -- data/<season>/<event>
      results/provisional/<season>/<event>`, `make` again, then require
      `git diff --quiet -- <paths>` and no residual `??` — plus a
      copy-paste one-shot form. Purpose: container-level CI regressions get
      debugged locally, not by pushing poke commits (we burned many cycles
      finding this out; nobody else should have to).
- [ ] `uv run pytest` green locally before every commit (mandated); ruff/ty
      via hooks; push and open the PR with a summary against this plan.
- [ ] Update **Progress Tracking** and tick Completion Criteria; after merge,
      this file moves to `docs/planning/completed/` (cross-references
      updated in the same change).

## Progress Tracking

**Current Phase:** Phase 6 (documentation, changelog and PR) — Phases 0–5
complete
**Status:** In Progress
**Last Updated:** 2026-12-11 (Phase 5 dry-run validated end-to-end: run
48784860724 green, PR #76 evidence recorded, scratch branch cleaned up)

## Notes

- **Decision record**
  - *2026-12-10 (options round):* schedule trigger rejected (Events are
    Submission-driven); commit-straight-to-`main` rejected (generated
    artefacts must be reviewed); `GENERATE_PDF=false`-only CI superseded —
    see next entries.
  - *2026-12-11 (owner direction):* control file is exclusion-based
    (default: process); PDFs generated in CI; README event block automated;
    publication is GitHub Pages (merge = publish). Verification gates run
    inside the workflow because bot-authored commits/PRs receive no
    automatic checks (`GITHUB_TOKEN` rule) — and the same rule makes CI
    recursion impossible, so no `[skip ci]` machinery is strictly needed.
  - *2026-12-11 (this plan):* control-file format `ci-control.toml` via
    stdlib `tomllib` — avoids adding a YAML dependency; **owner may veto**
    and switch to `ci-control.yaml` (+ `pyyaml`) at implementation time.
    Same-branch commits chosen over a sibling results branch. Auto-merge
    stays **off** until the provisional tie-break rule (club number
    ascending) gets league review — merging publishes.
  - *2026-12-11 (dry-run findings):* (a) a branch-creation push has no
    `before` SHA (all zeros) — the resolver diffs from the main merge-base
    in that case; (b) `ubuntu-latest` no longer carries wkhtmltopdf (the
    rolling tag moved to a newer Ubuntu) — the job pins
    `container: ubuntu:24.04` rather than inheriting the runner's distro;
    (c) GitHub Pages Liquid-processes every Markdown file — expression
    syntax stays out of docs (hotfix PR #75);
    (d) job-container git commands see the host-owned workspace as
    "dubious ownership" and fail confusingly
    ("error: Could not access '<sha>'") — fixed with a
    `safe.directory` entry for $GITHUB_WORKSPACE (root cause reproduced in
    a container to prove it); (e) job containers default run steps to
    sh (dash) — bash pinned at job level;
    (f) setup-uv's `python-version` only *registers* a request — nothing is
    installed until `uv python install`, and a managed Python is not
    aliased as bare `python3` — the resolver resolves it via
    `uv python find` after an explicit install;
    (g) local container verification must match the runner's architecture:
    `--platform linux/amd64` on Apple Silicon (an amd64 deb installs
    silently-failed into an arm64 image — check `uname -m` expectations
    before believing a probe).
- **Dry-run ledger** (runs 1–10, scratch branch `ci/dryrun-results-e2e`,
  2026-12-11 — every failure and its fix, for future agents changing this
  workflow):

  | Run | Failure | Fix (commit on this branch) |
  |---|---|---|
  | 1 | `github.event.before` all zeros on branch-creation push | merge-base fallback (resolver step) |
  | 2 | `wkhtmltopdf` no install candidate on `ubuntu-latest` ("resolute") | first attempt: enable universe — insufficient |
  | 3 | resolute dropped the package entirely | job pins `container: ubuntu:24.04` → later jammy |
  | 4 | container `run:` steps default to sh (dash) | `shell: bash` at job level |
  | 5 | `error: Could not access '<sha>'` — host-owned workspace = git "dubious ownership" | `safe.directory $GITHUB_WORKSPACE` (cause container-reproduced) |
  | 6 | `make: command not found` in the bare image | `make` added to the toolchain apt line |
  | 7 | **determinism gate fired**: noble stock wkhtmltopdf nondeterministic run-to-run (font-subset flips; also reproduced locally on arm64) | verified patched-Qt jammy deb byte-stable → `container: ubuntu:22.04` + SHA-256-pinned deb |
  | 8 | `python3: command not found` (managed Python not aliased) | resolve interpreter via `uv python find` |
  | 9 | `uv python find`: nothing installed by setup-uv alone | explicit `uv python install 3.14` first |
  | 10 | `gh: command not found` — tar `--strip-components=2` dropped `bin/` when targeting `/usr/local` | extract with `-C /usr/local/bin` (container-probed) |
  | 11 | **determinism gate PASSED** (patched-Qt byte-stable in CI); suite failed instead: a footer-options test read ambient `.env` (CI renders with the stamp off) | test pins `PDF_FOOTER_TIMESTAMP` via monkeypatch; suite verified green under both `.env` states |
  | 12 | final config end-to-end | see Phase 5 evidence |

  Process lessons from the ledger: validate workflow changes against a
  scratch branch (never the real workflow); junk triggers under
  `club-submissions/` must be `*.xlsx` or `.gitignore` keeps them
  invisible to a commit; fix commits belong on the feature branch (two
  fixes were accidentally committed on the scratch branch this round and
  had to be cherry-picked back — check `git branch --show-current` before
  committing); every local probe matched the runner only after
  `--platform linux/amd64` was added.

- **Follow-ups (not in scope)**
  - Tie-break rule league review (carried from round 1) — gates any future
    auto-merge.
  - **PDF engine deprecation** (owner question, 2026-12-11): both layers of
    the PDF stack are unmaintained — `pdfkit` (v1.0.0, Nov 2021, dormant;
    but a nearly trivial subprocess wrapper, so it keeps working) and
    `wkhtmltopdf` beneath it (upstream archived 2023; engine frozen at
    0.12.6, 2020, Qt WebKit era). Practical exposure is low: we render our
    own static HTML, and distro packages keep the binary installable.
    The natural successor is **WeasyPrint** (pure-Python, actively
    maintained, paged-media CSS headers/footers) at the `adapter_pdf.py`
    seam; any migration must reproduce the PDF set and keep byte-stability
    (the pypdf re-merge applies regardless). Owner decision; not this round.
    **Forensics for whoever picks this up** (dry-run 2026-12-11):
    (i) Ubuntu noble's distro build (0.12.6-2build2) is nondeterministic
    *run-to-run* — per-run font-subset stream flips (single-byte token
    swaps like `N`↔`T` at mirrored offsets, 15-16 PDFs per pair of runs,
    reproduced on arm64 AND amd64) — which is why CI could not use it;
    (ii) the newest Ubuntu ("resolute") dropped the package outright;
    (iii) the archived patched-Qt deb
    `wkhtmltox_0.12.6.1-3.jammy_amd64.deb` (SHA-256 `4f723b26…ba15`,
    what this workflow pins) IS byte-stable across double runs, as is the
    macOS PDFKiln shim; (iv) jammy is the newest distro that deb installs
    on natively, and jammy's python3 is 3.10 (no stdlib tomllib — the
    resolver needs setup-uv's 3.14 first) and its apt `gh` is 2.4.0 (the
    workflow pins a CLI tarball instead); (v) WeasyPrint's header/footer
    equivalent is CSS `@page` margin boxes (`@top-center`/`@bottom-center`
    with `content:`), replacing `adapter_pdf.get_options()`'s wkhtmltopdf
    flags; visual parity and byte-stability (its pydyf writer) both need
    checking, and CI would no longer need a PDF binary at all (also fixes
    Windows).
  - **Pages + Liquid gotcha:** GitHub Pages runs Jekyll/Liquid over every
    Markdown file, so GitHub's expression syntax (dollar + double-brace)
    appearing verbatim in a Markdown sketch broke the site build
    (hotfix PR #75). Phase 6 adds an AGENTS.md Important-Notes bullet:
    keep expression syntax in workflow YAML, never in Markdown.
  - GitHub App token if bot PRs should ever carry normal CI checks.
  - Fork-PR handling — unneeded while the flow is owner-driven.
  - `PROCESS_YEAR` → Season naming mismatch: tracked in
    `.scratch/season-naming/issues/01-process-year-key.md` (not renamed
    here).
- **Dependencies**
  - Ubuntu `universe` continuing to carry `wkhtmltopdf`; fallback: archived
    0.12.6 patched-Qt `.deb` (pin the download SHA).
  - Pages settings unchanged (serve `main` root); no repo-side action.
  - The decoupled owner action item (previous-Season timing sheets +
    `.gitignore`) matters only if old Seasons should ever *become*
    processable — exclusion list stays either way.
- **Risks**
  - *Permissive-default misfire:* a missing/mistyped exclusion enables
    processing. Mitigations: nothing reaches `main` unreviewed (branch + PR);
    old Seasons cannot physically run in CI (no tracked `event.xlsx`) — the
    exclusion check turns that loud failure into a quiet no-op; the dry-run
    phase (Phase 5) exercises the no-op path explicitly.
  - *README block brittleness:* format drift breaks block detection.
    Mitigations: renderer replaces only between known headings, preserves
    owner prose lines, and has fixture tests incl. neighbouring-block
    protection; the human merge review catches residue.
  - *Qt/display quirks in the apt build:* handled by the Phase-4 check and
    the `xvfb-run` wrap; worst case is the archived-deb fallback.

## Completion Criteria

- [ ] `ci-control.toml` in place; exclusion no-op and permissive default both
      demonstrated (Phase 5 evidence).
- [ ] `.github/workflows/results.yml` merged: triggers on Submissions and
      Adjustments paths + manual dispatch; generates the full artefact set
      **including PDFs**; updates the README event block idempotently;
      commits to the results branch and opens/updates a PR; verification
      gates green inside the workflow.
- [ ] Determinism holds end-to-end: regenerated committed outputs (PDFs
      included) byte-identical to baseline when inputs are unchanged.
- [ ] `docs/LINUX.md` written and cross-referenced.
- [ ] Docs swept (`README.md`, `docs/PROCESSING-A-NEW-EVENT.md`,
      `tools/README.md`, `AGENTS.md`); CHANGELOG Unreleased entries added in
      the same change.
- [ ] Suite green (ruff zero, ty baseline unchanged-or-smaller, pytest with
      coverage ≥ 85%); new tools tested.
- [ ] PR reviewed and merged by the owner — merge publishes, and that stays
      a human act.
