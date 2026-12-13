# Using AI tooling

How to work with AI coding agents (Claude, OpenCode, and similar) in this
repository. This is the human's guide; the agent-facing contract is
[AGENTS.md](../AGENTS.md), which is the authority for what agents do here.
This document must never contradict it.

## Who this is for

Anyone who asks an AI agent to process-support or change work in this repo —
including owners delegating small tasks. You do not need to write code, but
you do need to know what to check before anything reaches
[results.westleague.org.uk](https://results.westleague.org.uk/): **merging a
pull request is the release**. There is no staging environment; once a PR is
merged to `main`, GitHub Pages publishes it.

## Where the rules live

| File | What it is |
| --- | --- |
| [AGENTS.md](../AGENTS.md) | The operational contract for agents: commands, quality gates, determinism rules, season documentation, changelog discipline |
| [docs/agents/](agents/) | Issue tracker conventions, triage labels, domain-doc workflow |
| [GLOSSARY.md](../GLOSSARY.md) | The domain language — agents are expected to use these terms |
| [docs/DEVELOPMENT.md](DEVELOPMENT.md) | How the project works; the right starting point for any change |

A good agent session starts by pointing the agent at `AGENTS.md` and
`docs/DEVELOPMENT.md`. Most agents read `AGENTS.md` automatically.

## Golden rules to enforce when delegating

These are non-negotiable; check them in review, and re-state them in the
prompt if an agent drifts:

1. **Never commit to `main`.** All work happens on a branch and reaches
   `main` through a reviewed pull request. This is enforced by a repository
   ruleset: only the owner can push to or merge `main`; anyone else's PR needs
   one approving review plus green `test (3.14)` and `test-quality` checks. Agents
   must never attempt to merge to `main`, push to it, or work around the
   ruleset.
2. **The suite runs before committing.** `uv run pytest` must pass locally —
   "the hook will catch it" is not acceptable (the pre-commit hooks run only
   ruff and ty).
3. **Quality gates are hard.** `make lint` (ruff) and `make typecheck` (ty)
   must pass; new code is clean from day one. No `# noqa` silencing, no
   weakened rule sets, and `ty-baseline.json` is a ceiling — never
   regenerate it to absorb new diagnostics.
4. **Never hand-edit generated files** (`results/**`, `data/**` CSVs, PDFs).
   Change the inputs or the code and re-run.
5. **Determinism is a feature.** Re-running on unchanged inputs must
   produce byte-identical output. If a diff appears in `results/` without an
   input change, something is wrong — stop and investigate.
6. **CHANGELOG discipline.** User- or maintainer-visible work adds a bullet
   under `## [Unreleased]` in [CHANGELOG.md](../CHANGELOG.md) in the same
   change.

## Repo-specific traps

These have bitten before; brief an agent on them and check for them in
review:

- **Jekyll/Liquid hazards.** GitHub Pages runs Liquid over *every* Markdown
  file. GitHub-expression digraphs (dollar + double-brace) and Liquid tag
  pairs must never appear literally in a committed `.md` file — they break
  the site build (see [AGENTS.md](../AGENTS.md)). Keep such syntax in
  workflow YAML only, and describe it in words in docs.
- **README event blocks are CI-maintained.** The `### <season>` /
  `#### Event #N` structure and the mechanical lines in `README.md` are
  read and rewritten by `tools/readme-event-block.py`. Owner-written prose
  is preserved; changing the block shape breaks the automation.
- **The pipeline scripts have no `--help`.** `event-to-csv.py`,
  `club-submissions-to-csv.py`, `process-results.py` and `team-results.py`
  ignore arguments and *run* — a `--help` probe regenerates results and
  re-stamps PDF footers. Check `git status` after any exploratory run and
  `git restore` stray output.
- **Sorted listings and seeded randomness.** Any file listing that feeds
  output order must be sorted; pandas `Styler.to_html()` needs a
  deterministic `table_uuid`. Generated output must not depend on
  filesystem order or unseeded randomness.
- **`.env` is not tracked.** A fresh clone (or an agent's scratch
  environment) needs `cp .env.example .env` before anything runs, even
  read-only tooling.
- **Submission workbooks are tracked for 2026-27 only** (a narrow
  `.gitignore` exception). Non-workbook clutter (`.numbers`, large PDFs,
  `.DS_Store`) stays ignored.

## How to review agent work

- **Read the diff, not the agent's prose.** The summary is marketing; the
  diff is the work.
- **Run the suite yourself** where practical: `uv run pytest`, plus
  `make lint` and `make typecheck`.
- **`git diff --stat` should show no hand-edited generated files** unless an
  input genuinely changed; if `results/` churned, ask why.
- **Check the CHANGELOG** gained an entry if anything user-visible changed.
- **Render the result.** For README or docs changes, view the rendered
  Markdown (and the Pages preview if available) — the site build is part of
  the acceptance test.
- **You merge.** The agent opens the PR; a human reviews and merges.

## What never to delegate silently

Decisions that stay with a human: merging PRs; editing `ci-control.toml`
(which events CI processes); `.gitignore` workbook-tracking exceptions;
season archiving; `data/adjustments/` judgement calls (they change
published results); weakening any quality gate.

## When an agent goes wrong

1. Stop. Do not merge its PR.
2. Revert or `git restore` any stray working-tree changes; close the branch.
3. If the failure mode is systemic (a trap it will hit again), record it —
   in [AGENTS.md](../AGENTS.md), [GLOSSARY.md](../GLOSSARY.md) or this
   document — so the next session starts smarter.
