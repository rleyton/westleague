# Options: automated results generation in CI

**Status: options and recommendation only — nothing here is implemented.**
Produced in the December 2026 round-2 tidy-up (see
[DEC2026-TIDYUP2_PLAN.md](completed/DEC2026-TIDYUP2_PLAN.md)); updated 2026-12-11
against the current setup: the uv-based CI workflow, the `make` entry point,
the domain glossary (`GLOSSARY.md`), and CI best practices.

The owner asked to "identify options" for how GitHub CI can control and
automatically generate ACTUAL RESULTS as club **Submissions** arrive, with a
control mechanism so that only the intended Seasons/Events are ever processed
automatically. This page lists the options, the prerequisites and the
decision points; building any of it is a separate, later decision.

> **Terminology.** This document uses the glossary vocabulary: **Season**
> (e.g. 2026-27 — the config key is still `PROCESS_YEAR`, a code/glossary
> mismatch tracked as an issue, not renamed here), **Event**, **Submission**,
> **Adjustment**, **Provisional** and **Standings**. Automation changes none
> of the domain semantics: results generated in CI are **Provisional**, and
> remain so until every **Club**'s **Submission** has been received.

## Goal

When club Submissions (or Adjustments) land on a branch for an Event of the
current Season, CI regenerates the event results automatically — controlled
so previous Seasons are never re-processed in this way.

## Current state (verified 2026-12-11)

- **CI** (`.github/workflows/test.yml`) runs **tests only** on push/PR to
  `main`: a `test` job (pytest with the 85% coverage gate via `pytest.ini`;
  the byte-identical integration tests anchor the tracked 2026-27 event 1
  outputs) and a `test-quality` job (ruff, ty). Toolchain is uv
  (`astral-sh/setup-uv` pinned to a full version tag, `uv sync --frozen`),
  with `.env` synthesised from the example (`cp .env.example .env`). It does
  **not** generate results.
- **Single entry point** — `make` runs the whole pipeline in one command
  (`ingest → results → standings`), driven by `.env`
  (`PROCESS_YEAR`/`PROCESS_EVENT`). GNU make is preinstalled on GitHub's
  ubuntu runners, so a CI step is one line.
- **Committed artefacts** — the CI commit would span two trees:
  - `data/{season}/{event}/` — the ingested CSVs (`*.times.csv`,
    `*.places.csv`, `*.meta.csv`) and `club-parsed/` are tracked;
  - `results/provisional/{season}/{event}/` — CSV, markdown, HTML and
    `meta.json` are tracked.
  - `results/provisional/{season}/teamStandings/` is **generated but never
    committed** for a Provisional Season (0 tracked files across all seasons;
    only `results/confirmed/*/teamStandings/` is tracked once a Season is
    confirmed). `team-results.py` still runs for consistency, but its output
    is not part of the CI commit.
- **Publication is separate** — nothing in this repo publishes to
  results.westleague.org.uk; CI would change the committed artefacts only.
  Automated publication is a non-goal here.

## Prerequisites

- **Reproducible output** — satisfied for the deterministic outputs (the
  tie-break fix, PR #65), and for PDFs via the `PDF_FOOTER_TIMESTAMP=false`
  footer-stamp switch. Caveat: `volunteers.pdf`/`missingTeams.pdf` still
  carry wkhtmltopdf `/CreationDate`/`/ModDate` metadata, and `RESULTS.pdf`
  embeds a minute-resolution "last updated" stamp — a pypdf re-merge is being
  evaluated as the fix (tracked in
  [DEC2026-TIDYUP2_PLAN.md](completed/DEC2026-TIDYUP2_PLAN.md) → Follow-ups). Until
  then, automated regeneration is not byte-stable for every PDF.
- **Tracked submission workbooks** — satisfied for 2026-27 (narrow
  `.gitignore` exception).
- **Owner action item** — previous-Season event timing sheets, plus relaxing
  the `.gitignore` rule so they can be processed: this decides which Seasons
  a control file could ever cover.
- **Single entry point** — satisfied (`make`).

## Triggers

| Option | How | Notes |
|---|---|---|
| A. Submissions push | `on: push` with a `paths:` filter on `data/*/*/club-submissions/**` **and `data/adjustments/**`** | Automatic — fires exactly when Submissions or Adjustments land. Unrestricted by branch: results branches are not `main`. |
| B. Manual dispatch | `on: workflow_dispatch` with `season`/`event` inputs | Owner-controlled; good for re-runs and testing the workflow. |
| C. Schedule | `on: schedule` | Considered and rejected — Events are Submission-driven, not calendar-driven. |

**Recommendation: A + B together** — automatic on Submissions and
Adjustments, with a manual escape hatch.

The Adjustments path is a deliberate extension over the original draft: an
Adjustment to a covered Event changes its results just as much as a late
Submission does, so the same automation applies. Stray changes to previous
Seasons are still stopped by the control file (below).

## Control mechanism

The owner's "control file for years" idea. Options:

- **A control file** (e.g. `ci-control.yaml`) listing the Seasons/Events to
  auto-process. Explicit, reviewable in whatever PR changes it, no secrets
  involved.
- A documented section of `.env.example`, or repo/environment variables —
  less visible, easier to drift out of date.

**Recommendation: a small control file** (`ci-control.yaml`) holding a list
of `{season, event}` entries. The workflow processes only listed Events and
exits cleanly (success, no-op) for anything else — so stray or old
Submissions/Adjustments never trigger a run. This file is effectively
mandatory in CI anyway: `.env` is untracked, so the control file is the only
tracked place that can state what CI may process.

Straw-man shape (illustrative, not decided):

```yaml
# Seasons/Events CI may auto-process. Anything not listed here is a no-op.
auto-process:
  - season: "2026-27"
    events: [1, 2, 3]
  # - season: "2022-23"   # previous Seasons stay commented/absent —
  #   events: [1]         # they are never re-processed automatically
```

## Branch strategy

- **Generate on a results branch and open a PR** (recommended): reviewable,
  matches the owner's "new-event results branch" phrasing, and keeps `main`
  protected until the byte-identical checks (and a human) sign off. Commit
  the regenerated artefacts back onto the same branch the Submissions landed
  on, so one PR shows Submissions + regenerated results together; open/update
  the PR to `main` from it.
- Commit straight to `main`: simpler, riskier — generated artefacts would
  land without review.

**Recommendation: branch + PR**, verified by the byte-identical integration
tests and the per-run determinism gate (below), with a human merging.

## Verification gates

Two layers, both run **inside the generation workflow** (see the loop-avoidance
caveat below for why the PR itself may not get checks):

1. **The test suite** (`uv run pytest`) — includes the byte-identical
   integration tests against the committed 2026-27 event 1 baseline, and the
   85% coverage gate comes along via `pytest.ini`. (The ruff/ty quality gates
   are not needed here: generation never touches source.)
2. **A per-run determinism gate** — run `make` twice and confirm the second
   run leaves the working tree unchanged under the committed paths
   (`git status --porcelain -- data/{season}/{event}
   results/provisional/{season}/{event}` empty). This catches any
   non-determinism in the new Event's outputs, not just the anchored event 1.

## Loop avoidance

A CI-generated commit must not re-trigger the workflow — and the converse
matters too:

- **GitHub blocks the loop by default**: events caused by `GITHUB_TOKEN`
  (pushes, PR creation) do not trigger new workflow runs. The results commit
  cannot re-trigger the results workflow.
- **Corollary (the gotcha)**: the bot-pushed commit and auto-opened PR get
  **no automatic CI checks either** — the PR will not show a green tick from
  `test.yml`. Hence the recommendation to run the verification gates *inside*
  the generation workflow and record the green run in the PR body. If normal
  PR checks on bot commits are ever wanted, the alternative is a GitHub App
  token — more moving parts, not recommended for a first iteration.
- **Belt-and-braces**: the trigger path filter already excludes `results/`
  and the ingested-CSV paths, so even a non-default-token push of the results
  commit doesn't match; `[skip ci]` in the commit message is optional
  insurance.

## Permissions and hardening

- **Explicit minimal `permissions:`** — `{}` at workflow level, then
  `contents: write` (push the results branch) and `pull-requests: write`
  (open the PR) on the job. No new secrets are needed; the stock
  `GITHUB_TOKEN` suffices.
- **Pinned action versions** — follow the existing convention
  (`setup-uv` pinned to a full tag like `v10.4.2`, `checkout@v7`); prefer
  full version tags or SHAs over floating majors for anything new.
- **Concurrency** — a `concurrency:` group keyed on Season/Event
  (`cancel-in-progress: false`) so rapid-fire Submission pushes serialise
  instead of racing on the same results branch.
- **Timeouts** — set `timeout-minutes` explicitly (~20 min is ample;
  the suite runs in minutes and uv caches dependencies).

## Straw-man workflow sketch

Illustrative shape of the recommendation — **a sketch to aid the decision,
not an implementation**:

```yaml
name: Generate results
on:
  push:
    paths: ["data/*/*/club-submissions/**", "data/adjustments/**"]
  workflow_dispatch:
    inputs: { season: { required: true }, event: { required: true } }

permissions: {}
concurrency:
  # One group per results branch / dispatch target (a GitHub expression —
  # written descriptively here because literal ${{ }} digraphs in a
  # Markdown file break the GitHub Pages (Jekyll/Liquid) build).
  group: results-<branch>-<season>-<event>
  cancel-in-progress: false

jobs:
  generate:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    permissions: { contents: write, pull-requests: write }
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
        with: { python-version: "3.14", enable-cache: true }
      # 1. Resolve {season, event} (dispatch inputs, or parse the pushed
      #    paths). Look up ci-control.yaml; unlisted -> exit 0 (no-op).
      # 2. Render .env: PROCESS_YEAR/PROCESS_EVENT from the entry,
      #    GENERATE_PDF=false, PDF_FOOTER_TIMESTAMP=false.
      # 3. uv sync --frozen
      # 4. make                      # full pipeline, one line
      # 5. Determinism gate: make again; committed paths must be clean.
      # 6. uv run pytest             # byte-identical anchors, coverage gate
      # 7. Commit data/{season}/{event} + results/provisional/{season}/{event};
      #    push back to the triggering branch; open/update the PR to main
      #    (gh CLI) with the attendance/missing-Submissions summary and the
      #    green-run link in the body. Never auto-merge.
```

## PDFs in CI

CI has no `wkhtmltopdf`-compatible binary (the macOS PDFKiln shim is
macOS-only). Options:

- Run with `GENERATE_PDF=false` — everything except PDFs (CSVs, markdown,
  HTML, Standings) is generated exactly the same. The owner regenerates PDFs
  locally when publishing. **Recommended for a first iteration.**
- Source a binary in CI (archived wkhtmltopdf installers still circulate) —
  unofficial, discontinued software; only worth it if published PDFs are a
  hard requirement.

## Recommendation and decision points

Recommended shape: **a workflow triggered on Submissions- and
Adjustments-path pushes (plus a manual dispatch variant), gated by a
`ci-control.yaml` listing the Seasons/Events to auto-process; results
committed back to the triggering results branch with an automatic PR to
`main`; verification gates (test suite + second-run determinism check) run
inside the workflow; `GENERATE_PDF=false`; stock `GITHUB_TOKEN` with a
minimal permissions block and a per-Event concurrency group.**

Decisions for the owner:

1. Which Seasons/Events the control file may cover — depends on the owner
   action item (previous-Season timing sheets + the relaxed `.gitignore`).
2. Whether automated PDFs are required (drives the CI binary decision).
3. Whether CI commits back onto the Submissions branch (recommended: one PR
   shows Submissions + results together) or onto a sibling results branch.
4. Whether results branches are deleted after merge, and whether the PR can
   ever auto-merge once checks are green. Until the provisional tie-break
   rule (club number ascending) gets proper league review, keep a human in
   the loop: branch + PR, no auto-merge.
5. Whether website publication should ever be driven by CI — out of scope
   here; publication stays a separate, manual process unless the owner asks.
