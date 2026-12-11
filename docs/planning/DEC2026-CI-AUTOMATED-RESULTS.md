# Options: automated results generation in CI

**Status: options and recommendation only — nothing here is implemented.**
The owner asked to "identify options" for how GitHub CI can control and
automatically generate ACTUAL RESULTS as club submissions arrive, with a
control mechanism so that only the intended years/events are ever processed
automatically. This page lists the options, the prerequisites and the
decision points; building any of it is a separate, later decision.

## Goal

When club submissions land (on a new-event results branch), CI generates the
event results automatically — controlled so previous seasons are never
re-processed in this way.

## Prerequisites

- **Reproducible output** — satisfied for the deterministic outputs (the
  tie-break fix, PR #65), and for PDFs via the `PDF_FOOTER_TIMESTAMP=false`
  footer-stamp switch. Caveat: `volunteers.pdf`/`missingTeams.pdf` still
  carry wkhtmltopdf `/CreationDate`/`/ModDate` metadata, and `RESULTS.pdf`
  embeds a minute-resolution "last updated" stamp — a pypdf re-merge is being
  evaluated as the fix (tracked in `docs/planning/completed/DEC2026-TIDYUP2_PLAN.md`). Until then,
  automated regeneration is not byte-stable for every PDF.
- **Tracked submission workbooks** — satisfied for 2026-27 (narrow
  `.gitignore` exception).
- **Owner action item** — previous-season event timing sheets, plus relaxing
  the `.gitignore` rule so they can be processed: this decides which years a
  control file could ever cover.
- **Single entry point** — `make` runs the whole pipeline in one command, so
  a CI step is one line.

## Triggers

| Option | How | Notes |
|---|---|---|
| A. Submissions push/PR | `on: push` / `pull_request` with a `paths:` filter on `data/*/*/club-submissions/**` | Automatic — fires exactly when submissions land. |
| B. Manual dispatch | `on: workflow_dispatch` with `year`/`event` inputs | Owner-controlled; good for re-runs and testing the workflow. |
| C. Schedule | `on: schedule` | Considered and rejected — events are submission-driven, not calendar-driven. |

**Recommendation: A + B together** — automatic on submissions, with a manual
escape hatch.

## Control mechanism

The owner's "control file for years" idea. Options:

- **A control file** (eg. `ci-control.yaml`) listing the years/events to
  auto-process. Explicit, reviewable in whatever PR changes it, no secrets
  involved.
- A documented section of `.env.example`, or repo/environment variables —
  less visible, easier to drift out of date.

**Recommendation: a small control file** (`ci-control.yaml`) holding a list
of `{year, event}` entries. The workflow processes only listed events and
exits cleanly (without failing) for anything else — so stray or old
submissions never trigger a run.

## Branch strategy

- **Generate on a results branch and open a PR** (recommended): reviewable,
  matches the owner's "new-event results branch" phrasing, and keeps `main`
  protected until the byte-identical checks (and a human) sign off.
- Commit straight to `main`: simpler, riskier — generated artefacts would
  land without review.

**Recommendation: branch + PR**, gated on the existing byte-identical
integration tests passing.

## Loop avoidance

A CI-generated commit must not re-trigger the workflow:

- Triggering only on the submissions path (`data/*/*/club-submissions/**`)
  already avoids the loop when CI commits under `results/` — the results
  commit does not match the filter.
- Belt-and-braces: a `paths-ignore` on the results paths, or `[skip ci]` in
  the generated commit message.

## Permissions

`GITHUB_TOKEN` with `contents: write` (push the results branch) and
`pull-requests: write` (open the PR). No new secrets are needed.

## PDFs in CI

CI has no `wkhtmltopdf`-compatible binary (the macOS PDFKiln shim is
macOS-only). Options:

- Run with `GENERATE_PDF=false` — everything except PDFs (CSVs, markdown,
  HTML, league tables) is generated exactly the same. **Recommended for a
  first iteration.**
- Source a binary in CI (archived wkhtmltopdf installers still circulate) —
  unofficial, discontinued software; only worth it if published PDFs are a
  hard requirement.

## Recommendation and decision points

Recommended shape: **a workflow triggered on submissions-path changes (plus a
manual dispatch variant), a `ci-control.yaml` control file for the
years/events to auto-process, generation on a results branch with an
automatic PR, gated on the byte-identical test suite, and
`GENERATE_PDF=false` for now.**

Decisions for the owner:

1. Which years/events the control file may cover — depends on the owner
   action item (previous-season timing sheets + the relaxed `.gitignore`).
2. Whether automated PDFs are required (drives the CI binary decision).
3. Whether results branches are deleted after merge, and whether the PR can
   auto-merge once tests are green. Until the provisional tie-break rule
   (club number ascending) gets proper league review, keep a human in the
   loop: branch + PR, no auto-merge.