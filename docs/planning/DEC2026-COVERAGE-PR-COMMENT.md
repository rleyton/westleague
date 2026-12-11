# Coverage summary as a PR comment — options (DEC2026)

Status: **deferred** — researched 2026-12-10; a GitHub-native implementation was drafted
and then disposed of, pending an owner decision. This doc records the options so we can
pick one up later without re-researching.

## Context

`.github/workflows/test.yml` already:

- runs pytest with `--cov-report=xml`, producing a Cobertura `coverage.xml` at the repo root
- enforces the 85% gate via `--cov-fail-under=85` in `pytest.ini` addopts
- uploads `coverage.xml` to **Codecov** (`codecov/codecov-action@v7`)

Note: **Codecov itself posts a coverage comment on PRs by default** — check a recent PR
before adding anything; we may already have what we want.

The ask was for a coverage summary published as a PR comment, self-contained or at least
without extra churn. Options considered (researched 2026-12-10):

## Option 1: GitHub Code Quality — `actions/upload-code-coverage@v1` (official)

GitHub's native feature (public preview, announced 2026-05-26). Reads the Cobertura
`coverage.xml` we already generate; the `github-code-quality[bot]` posts the summary
straight onto the PR. No third party, no extra branch.

**Requirements**

- Code Quality enabled on the repo: Settings → Security → Code quality (preview — may not
  be available for all accounts/orgs yet)
- Job permissions: `contents: read`, `pull-requests: read` (PR resolution on `push` events),
  `code-quality: write`
- Upload step:

  ```yaml
  - name: Upload coverage to GitHub (PR comment)
    if: github.event_name != 'pull_request' || github.event.pull_request.head.repo.full_name == github.repository
    uses: actions/upload-code-coverage@v1
    with:
      file: coverage.xml
      language: Python
      label: code-coverage/pytest
  ```

**Caveats**

- Public preview; the upload step fails the job by default if Code Quality is not enabled
  or the upload errors (`fail-on-error: false` makes it best-effort)
- Fork PRs and merge-queue runs are skipped (the action exits gracefully)
- Needs a baseline: a successful upload from the default branch — our existing
  `push: branches: [main]` trigger covers this
- The action now validates the report is genuine Cobertura XML and fails fast otherwise
  (ours is, via pytest-cov)
- GitHub's docs position this as a *replacement* for third-party uploads — running it
  alongside Codecov means two coverage comment sources; pick one

**Disposition:** drafted in `test.yml` on 2026-12-10 (permissions block + upload step above),
then disposed of at the owner's request. The snippet is kept here so it can be reapplied
verbatim.

## Option 2: `py-cov-action/python-coverage-comment-action` (best third-party for Python)

Active and thorough (147★, MIT). On PRs it posts a detailed comment (old/new coverage per
file, coverage of new lines), a job summary, optional line annotations, and maintains a
README badge via a `python-coverage-comment-action-data` branch. Everything stays inside
GitHub — no third-party servers.

**Requirements**

- Reads the **`.coverage` data file**, not `coverage.xml` — so pytest must also emit it
  (pytest-cov does by default) and coverage config needs `relative_files = true`
- `pull-requests: write` + `contents: write` permissions on the job
- Creates and commits to the `python-coverage-comment-action-data` branch (must not be
  protected)

**Caveats**

- More setup than option 1; the data branch is a permanent artefact of the repo
- For untrusted fork PRs it recommends a two-workflow artifact dance (we have no external
  contributors, so the simple single-workflow form applies)

## Option 3: `MishaKav/pytest-coverage-comment` (simple, self-contained)

Parses our pytest coverage output (txt/xml) plus JUnit XML and posts a comment with a
badge and a collapsible HTML report; can be limited to changed files only. No data branch,
no external service.

**Requirements**

- pytest run with `--cov-report=xml` (have it) and optionally `--junitxml` (don't have it
  yet)
- `pull-requests: write` permission

**Caveats**

- Middle-ground effort; output is less analytical than option 2 (no new-lines-in-PR
  analysis)

## Option 4 (rejected): `5monkeys/cobertura-action`

Also reads `coverage.xml`, but the repo looks stale (few commits, no recent activity) and
it does not work for fork PRs. Skipped.

## Recommendation when revisiting

1. First check whether the existing Codecov comment is already sufficient — if so, do
   nothing.
2. If we want it in-repo with no third party: **Option 1**, once GitHub Code Quality is
   available/enabled for the repo; drop the Codecov step at the same time to avoid
   duplicate reporting.
3. If we want richer per-file analysis without the preview feature: **Option 2**.

## Decision log

- 2026-12-10: researched options; owner chose Option 1 for a trial; trial drafted in
  `test.yml` then disposed of — doc created for future consideration. Decision pending.