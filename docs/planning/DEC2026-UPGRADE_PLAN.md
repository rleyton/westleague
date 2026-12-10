# Task Plan: Toolchain Upgrade — pandas 2, Python 3.14, uv

## Overview

Modernise the project's Python toolchain in one coordinated programme of work:

1. Upgrade **pandas from 1.5.3 to the 2.x line** (latest 2.x release: 2.3.3).
2. Upgrade **Python from 3.11 to 3.14** (the newest version available on this
   machine; 3.14.3 via pyenv, 3.14.11 via Homebrew).
3. Switch **package management from pipenv to uv** (pyproject.toml + uv.lock).

The three changes are staged so that each can be verified independently:
the package-manager switch first (isolating tooling churn from version churn),
then the pandas/numpy upgrade, then the Python bump, then cleanup and
documentation. Every phase ends with the test suite green.

## Requirements

### As Provided

- Update pandas to v2.
- Update Python to the newest available on this system (3.14).
- Switch to uv for package management.
- Review the project first; produce a planning document.
- Use available skills for best practices (planning-document,
  uv-package-manager).

### As Understood

- Target pandas is the **2.x line** (2.3.3 at time of writing), *not* pandas
  3.x — the request says "v2" explicitly. The plan caps the constraint at
  `>=2.3,<3` so a future pandas 3 upgrade remains a deliberate decision.
- "Newest available on this system" means Python **3.14** (3.14.3 is the
  default `python3` on this machine; Homebrew also carries 3.14.11). Python
  3.15 exists on the machine but is out of scope per the request.
- pipenv is retired entirely: Pipfile/Pipfile.lock are removed at the end, and
  every doc/CI/Makefile reference is rewritten for uv.
- The repo's standing rules still apply throughout:
  - Generated results files are committed artefacts and must not change
    between runs unless the underlying data changes (deterministic outputs).
  - Test coverage must stay at or above the 85% gate (currently 99.46%).
  - The 2026-27 season's club-submission workbooks and generated CSVs under
    `data/` and `results/provisional/` are git-tracked (128 + 201 files) and
    are the diff surface for the pandas upgrade.

## Current State (verified 2026-12-10)

| Item | Value |
| --- | --- |
| Python (project venv) | 3.11.15 (pipenv virtualenv) |
| pandas | 1.5.3 (`pandas = "<2"` in Pipfile) |
| numpy | 1.26.4 (`numpy = "<2"` in Pipfile) |
| Package manager | pipenv 2026.12.6 (Pipfile + tracked Pipfile.lock) |
| Test baseline | **316 passed, 73 warnings, 99.46% coverage** (`pipenv run pytest`) |
| Coverage gate | 85% (pytest.ini addopts) |
| CI | `.github/workflows/test.yml`: Python 3.11 matrix, pipenv install/cache, codecov + artifact steps gated on `'3.11'` |
| Entry point | `Makefile`: `PY = pipenv run python`; `make test` → `pipenv run pytest` |
| System Python | `python3` → 3.14.3 (pyenv); Homebrew python@3.14 = 3.14.11; uv 0.11.2 installed |
| pytest / pytest-cov / pytest-mock | 9.2.0 / 7.1.0 / 3.17.0 |
| black | 26.12.0 — currently a *main* dependency (odd for a formatter; moved to dev in this plan) |

The 73 warnings are all `np.find_common_type is deprecated` raised from inside
pandas 1.5.3 against numpy 1.25+; they disappear with the pandas upgrade and
are not a codebase issue.

### pandas 1.5.3 → 2.x API Audit (per-file)

Checked every pandas touchpoint in `tools/` and `tests/`:

| Pattern | Status |
| --- | --- |
| `DataFrame.append` (removed in 2.0) | **Not used** — all `.append(` hits are plain list appends |
| `inplace=True` | Not used |
| `fillna(method=...)` | Not used |
| `iteritems` | Not used |
| `to_datetime(..., errors='ignore')` | Not used |
| `iterrows` | Used (adapter_results, adapter_times, adapter_places, adapter_team_results, team-results) — still supported in 2.x |
| `Styler` + `to_html(table_uuid=...)` | Used (team-results.py, process-results.py) — supported since pandas 1.3, works in 2.x; the deterministic-uuid requirement is already satisfied |
| `pd.set_option("styler.format.precision", 0)` | Works in 2.x |
| `read_excel(sheet_name=...)` (openpyxl engine) | Works in 2.x |
| `to_csv(index=True)` / `read_csv(index_col=...)` round-trip | Verified byte-stable in smoke test (see below) |
| `replace(np.nan, ...)`, `astype`, `groupby(...).count()`, `concat`, `to_numeric` | All fine in 2.x |

### Python 3.11 → 3.14 Audit

- No removed-stdlib usage anywhere (`imp`, `cgi`, `telnetlib`, `distutils`
  etc. — none; the only grep hits were substring matches inside athlete names
  such as "Macgilp").
- No `datetime.utcnow` deprecation exposure.
- All third-party dependencies have Python 3.14 support (verified by resolution
  and smoke test below). pdfkit's external `wkhtmltopdf`-compatible shim
  (PDFKiln) is unaffected by the Python change.

## Pre-Migration Validation (completed 2026-12-10)

The target stack was validated *before* writing this plan, in a scratch
directory outside the repo:

1. **Resolution dry run** — a throwaway `pyproject.toml` with the proposed
   target constraints resolved cleanly under uv 0.11.2:
   - `pandas>=2.3,<3` + `numpy>=2.1` + all other deps + dev group
   - `requires-python = ">=3.14"`, CPython 3.14.3
   - **33 packages resolved in 424 ms**: pandas 2.3.3, numpy 2.5.5,
     pytest 9.2.0, black 26.12.0, etc.
2. **Runtime smoke test** on pandas 2.3.3 / numpy 2.5.5 / Python 3.14.3,
   exercising the project's actual patterns against real project data
   (`data/2026-27/1/U12_Boys.times.csv`):
   - `read_csv(index_col=0)` ✓
   - `Styler.format(precision=0).to_html(table_uuid=...)` ✓
   - `pretty_html_table.build_table` ✓ (the small third-party table renderer
     used by `adapter_pretty_html.py`)
   - `openpyxl.load_workbook` import path ✓
   - `astype("string")`, `groupby(...).count()`, `concat` ✓
   - CSV write → read round-trip equality ✓

Conclusion: no blockers. The upgrade is a configuration change, not a code
rewrite. The only genuine unknown is cosmetic drift in regenerated HTML/PDF
artefacts (see Risks).

## Target State

- **Python 3.14**, pinned via a committed `.python-version` file.
- **uv** as the package manager: `pyproject.toml` + committed `uv.lock`;
  `uv run` replaces `pipenv run` everywhere; `.venv` is a real uv-managed
  directory (the `ln -s "$(pipenv --venv)" .venv` workaround disappears).
- **pandas `>=2.3,<3`**, **numpy `>=2.1`** (resolver currently picks 2.5.5).
- pipenv fully retired: Pipfile/Pipfile.lock deleted, CI rewritten, all docs
  updated.

### Proposed `pyproject.toml`

```toml
[project]
name = "westleague"
version = "0.0.0"
description = "Tooling for processing West District XC League results"
requires-python = ">=3.14"
dependencies = [
    "pandas>=2.3,<3",
    "numpy>=2.1",
    "python-dotenv",
    "openpyxl",
    "tabulate",
    "pretty-html-table",
    "jinja2",
    "markdown",
    "pdfkit",
    "pypdf",
]

[dependency-groups]
dev = [
    "black",
    "autopep8",
    "pytest",
    "pytest-cov",
    "pytest-mock",
]

[tool.uv]
package = false
```

Notes:

- `[tool.uv] package = false` is essential: the repo is a scripts-and-adapters
  project, not an installable package. Without it uv would try to build and
  install the project itself.
- `black` moves from the Pipfile's main `[packages]` into the dev group —
  it is a formatter, not a runtime dependency. Same for keeping `autopep8`
  in dev (as now).
- `requires-python` is relaxed to `>=3.11` during Phase 1 (isolating the
  tooling switch) and tightened to `>=3.14` in Phase 3.
- `pytest.ini` stays as-is (pytest discovers it from the repo root regardless
  of the package manager). Migrating it into `[tool.pytest.ini_options]` is an
  optional later tidy-up, not part of this plan.

## Risk Assessment

| # | Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- | --- |
| 1 | **Regenerated artefacts drift.** 128 CSVs under `data/2026-27/` and 201 files under `results/provisional/` are git-tracked; pandas 2.x may render Styler HTML slightly differently from 1.5.3 (CSS/markup), and PDF/CSV output may shift cosmetically. | Medium | Low–Medium (provisional artefacts; diffs must be reviewed, not blindly committed) | Phase 2 includes a full `make` regeneration + `git diff` review. Accept reviewed diffs as the new baseline, or pin behaviour if a diff is unwanted. |
| 2 | Styler `table_uuid` determinism regresses. | Low | Medium (would silently reintroduce the old uuid trap) | Already mitigated in code; smoke test confirms `table_uuid` works on 2.3.3. Re-verify by running `make` twice and confirming byte-identical output. |
| 3 | `pretty-html-table` incompatibility with pandas 2. | Low | Low | Smoke-tested ✓; unit tests cover `adapter_pretty_html` at 100%. |
| 4 | uv attempts to build/install the project (missing `package = false`). | High if forgotten | Low (loud failure) | Flagged explicitly in the pyproject notes above. |
| 5 | CI cache keys / codecov gates still reference `'3.11'` and `Pipfile.lock`. | Certain if missed | Medium (CI stays on the old stack) | Phase 3 rewrites the workflow; Phase 4 greps for residual `pipenv`/`3.11` references. |
| 6 | The existing `.venv` is a *symlink* to the pipenv virtualenv; uv expects a real directory. | Certain | Low | Remove the symlink before the first `uv sync` (Phase 1 step). |
| 7 | Python 3.14 stdlib removals break a tool. | Verified absent | — | Audit above: no removed-stdlib usage; no `utcnow`. |
| 8 | PDF output changes (pdfkit + wkhtmltopdf shim). | Medium | Low | PDFs are regenerated artefacts; footer stamp is controlled by `PDF_FOOTER_TIMESTAMP`. Review in the Phase 2 diff; no code change expected. |
| 9 | **`groupby().sum()` semantics change** (found during Phase 1): pandas 1.5.3 excludes string columns from a mixed-dtype groupby `.sum()` (`numeric_only` defaults to True, with a FutureWarning); pandas 2.x silently concatenates them instead (`numeric_only` defaults to False, no warning). Affects the three mixed-dtype breakouts in `team-results.py` (lines 194, 197, 200) — the rendered breakout HTML tables would gain concatenated garbage columns (or join-suffixed columns via `.join(other=teams)`). | **Certain** | Medium (silent output change; the warning that flagged it in 1.5.3 disappears in 2.x) | Phase 2 must add explicit `numeric_only=True` to those three `.sum()` calls to preserve the committed output, then verify via the regeneration diff. `team-results.py:205` and `adapter_team_results.py:80` are unaffected (group keys / purely numeric frames). |

## Phases of Work

### Phase 0: Pre-migration validation — ✅ Completed

- [x] Review project structure, dependency pins, CI, Makefile, docs.
- [x] Audit pandas API usage against 1.x → 2.x breaking changes.
- [x] Audit Python 3.11 → 3.14 stdlib exposure.
- [x] Record test baseline: 316 passed, 99.46% coverage, 73 warnings.
- [x] Dry-run uv resolution of the target stack on Python 3.14 (33 packages).
- [x] Runtime smoke test of pandas 2.3.3 / numpy 2.5.5 / Python 3.14.3
      against real project data patterns.

### Phase 1: Introduce uv (versions unchanged) — ✅ Completed 2026-12-10

Isolate the package-manager switch from the version churn: keep Python 3.11
and pandas `<2` so any test delta is unambiguously attributable.

- [x] Remove the `.venv` symlink: `rm .venv` (git-ignored; safe).
- [x] Create `pyproject.toml` as above, with `requires-python = ">=3.11"`,
      `pandas<2`, `numpy<2`, and the dev group (black, autopep8, pytest,
      pytest-cov, pytest-mock).
- [x] Add `[tool.uv] package = false`.
- [x] `uv python pin 3.11` (uv fetched a managed CPython 3.11.15, matching
      the pyenv version the project previously used).
- [x] `uv sync` — created a real uv-managed `.venv`;
      `.venv/bin/python --version` is 3.11.15; pandas 1.5.3 / numpy 1.26.4
      / pytest 9.2.0 match the old Pipfile.lock exactly.
- [x] Update `Makefile`: `PY = uv run python`; `test:` target →
      `uv run pytest`; header comment refreshed.
- [x] `make test` — **316 passed, 73 warnings, 99.46% coverage**: identical
      to the pipenv baseline.
- [x] Sanity-check the tools under `uv run` from the repo root: full pipeline
      (`make ingest`, `make results`, `make standings`) ran cleanly; all CSVs,
      HTML, markdown and meta.json regenerated byte-identical; only the 19
      PDFs churned (footer timestamp stamp, `PDF_FOOTER_TIMESTAMP` unset) and
      were reverted. `src.*` imports work unchanged. Side finding: the
      `groupby().sum()` semantics change (risk #9) surfaced as a
      FutureWarning during `make standings`.
- [x] Commit: pyproject.toml, uv.lock, .python-version, Makefile.
      Pipfile/Pipfile.lock and CI deliberately untouched.

### Phase 2: pandas 2 + numpy 2 (still Python 3.11)

- [ ] Edit `pyproject.toml`: `pandas>=2.3,<3`, drop the `numpy<2` pin
      (`numpy>=2.1`; resolver picks 2.5.5).
- [ ] `uv lock --upgrade-package pandas --upgrade-package numpy` then
      `uv sync`.
- [ ] Fix the `groupby().sum()` semantics change (risk #9): add explicit
      `numeric_only=True` to the three mixed-dtype breakouts in
      `team-results.py` (lines ~194, ~197, ~200) so the 1.5.3 output is
      preserved. Verify each fix by diffing the regenerated breakout HTML
      against the committed version.
- [ ] `make test` — expect 316 passed; the 73 `np.find_common_type`
      warnings should disappear. Investigate any new warning rather than
      suppressing it.
- [ ] Regenerate artefacts: run the full pipeline (`make`, driven by the
      current `.env` season/event).
- [ ] Review `git diff` over `data/` and `results/`:
      - CSVs: expect little or no change (round-trip verified in smoke test).
      - HTML: Styler markup may differ from pandas 1.5.3 — inspect and decide
        per diff whether to accept.
      - PDFs: check whether regeneration is stable; remember
        `PDF_FOOTER_TIMESTAMP=false` makes them byte-identical.
      - Determinism check: run `make` a second time and confirm the second
        regeneration produces no further diff (guards against the old
        uuid/glob traps re-emerging).
- [ ] Commit the reviewed artefact diffs together with uv.lock changes.

### Phase 3: Python 3.14

- [ ] `uv python pin 3.14` (system has 3.14.3 via pyenv and 3.14.11 via
      Homebrew; uv may also fetch its own managed 3.14 — any is fine, the
      lockfile is what makes installs reproducible).
- [ ] `pyproject.toml`: `requires-python = ">=3.14"`.
- [ ] `uv sync` (re-locks against 3.14; the resolution was already validated
      in Phase 0 — expect pandas 2.3.3, numpy 2.5.5).
- [ ] `make test` — expect 316 passed, ≥85% coverage.
- [ ] Regenerate artefacts once more and confirm the diff versus Phase 2 is
      empty (Python version alone should not move output).
- [ ] Rewrite `.github/workflows/test.yml`:
      - [ ] Replace the pipenv install/cache steps with
            `astral-sh/setup-uv` (check the current major-version tag at
            implementation time) with caching enabled.
      - [ ] Python matrix `['3.11']` → `['3.14']`; the `test-quality` job's
            hardcoded 3.11 likewise.
      - [ ] Dependency step → `uv sync --frozen` (installs exactly the
            lockfile; no re-resolution in CI).
      - [ ] Test step → `uv run pytest -v --tb=short --cov=tools/src
            --cov-report=xml --cov-report=term-missing`.
      - [ ] Update the codecov/upload-artifact `if:` conditions from
            `matrix.python-version == '3.11'` to `'3.14'`.
      - [ ] Cache key reference `Pipfile.lock` → `uv.lock` (or drop it —
            setup-uv caches natively).
- [ ] Push to a branch and let CI confirm before merging.

### Phase 4: Cleanup and documentation

- [ ] Delete `Pipfile` and `Pipfile.lock`.
- [ ] `.gitignore`: remove the stale pipenv/poetry/pdm comment block; ensure
      `uv.lock` and `.python-version` are tracked (they are not ignored);
      keep `.venv` ignored. The 2026-27 workbook exception is untouched.
- [ ] Update docs (grep for `pipenv`, `Pipfile`, `3.11` to catch stragglers):
      - [ ] `AGENTS.md`: Essential Commands (`uv sync`, `uv run pytest`,
            `uv run python ...`), "Python 3.11 is required" → 3.14, remove
            the `ln -s "$(pipenv --venv)" .venv` instruction (uv creates
            `.venv` directly; VS Code's `.venv/bin/python` path now works
            with no symlink).
      - [ ] `docs/TESTING.md`: all `pipenv run ...` commands → `uv run ...`;
            `pipenv install --dev` → `uv sync`; CI section (Python version,
            pipenv references).
      - [ ] `docs/WINDOWS.md`: pipenv steps → uv (`winget install
            astral-sh.uv` or the PowerShell installer); drop the pipenv-venv
            symlink guidance.
      - [ ] `docs/PROCESSING-A-NEW-EVENT.md`: prerequisites (Python 3.11 +
            pipenv → Python 3.14 + uv).
      - [ ] `tools/README.md`: "Requires Python 3.11" → 3.14.
- [ ] Final verification: `make test` green, `make` runs end-to-end,
      `git status` shows only intended changes.
- [ ] Commit and update this document's progress section.

## Progress Tracking

**Current Phase:** Phase 1 complete; Phase 2 not started
**Status:** In progress
**Last Updated:** 2026-12-10

| Phase | Status |
| --- | --- |
| 0 — Pre-migration validation | ✅ Completed 2026-12-10 |
| 1 — Introduce uv | ✅ Completed 2026-12-10 |
| 2 — pandas 2 + numpy 2 | ☐ Not started |
| 3 — Python 3.14 | ☐ Not started |
| 4 — Cleanup and documentation | ☐ Not started |

## Notes and Decisions

- **Why staged rather than one-shot?** Each phase is independently
  revertable and bisectable: if tests fail after Phase 2, the cause is
  pandas/numpy, not uv or Python. The cost is one extra verification cycle;
  given the small dependency surface, Phases 1–2 could be merged if speed is
  preferred — the Phase 0 validation makes the combined jump low-risk too.
- **Why cap pandas at `<3`?** The request says "v2". pandas 3.x exists
  (3.1.2) and brings further breaking changes (copy-on-write defaults,
  string-dtype defaults). Keeping `<3` keeps this upgrade's blast radius
  predictable; a pandas 3 migration can be a future, separate plan.
- **Why keep `numpy` explicit?** The code imports numpy directly
  (`adapter_gender`, `adapter_points`, `adapter_results`,
  `adapter_team_results`, `adapter_times`, `adapter_places`,
  `adapter_excel`, `team-results`), so it is a first-class dependency even
  though pandas would pull it in transitively.
- **Why `package = false`?** The repo has no importable distribution — the
  tools are scripts and `tools/src` is reached via the script directory on
  `sys.path`. uv must not try to build/install it.
- **Determinism contract preserved:** the deterministic `table_uuid` pattern
  is already in place and confirmed working on pandas 2.3.3; the plan adds an
  explicit "run twice, diff once" check so any new nondeterminism is caught
  before committing artefacts.
- **Out of scope:** pandas 3 migration; migrating `pytest.ini` into
  `pyproject.toml`; enabling `black --check` in CI as a real gate (the
  `test-quality` job is currently a stub — worth doing separately); any
  change to the `.env`-driven pipeline logic.

## Completion Criteria

- [ ] All phases completed.
- [ ] `uv run pytest` (and `make test`) green on Python 3.14 with coverage
      ≥ 85% (baseline was 99.46%).
- [ ] `pandas>=2.3,<3` and `numpy>=2.1` resolved in a committed `uv.lock`.
- [ ] Regenerated 2026-27 event artefacts reviewed; diffs accepted or
      explained; second regeneration is byte-identical to the first.
- [ ] CI runs on Python 3.14 via uv and is green.
- [ ] No `pipenv`/`Pipfile` references remain in code, CI, or docs.
- [ ] All affected docs updated (AGENTS.md, TESTING.md, WINDOWS.md,
      PROCESSING-A-NEW-EVENT.md, tools/README.md).