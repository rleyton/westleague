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
| 9 | **`groupby().sum()` semantics change** (found during Phase 1): pandas 1.5.3 excludes string columns from a mixed-dtype groupby `.sum()` (`numeric_only` defaults to True, with a FutureWarning); pandas 2.x silently concatenates them instead (`numeric_only` defaults to False, no warning). Affects the three mixed-dtype breakouts in `team-results.py` (lines 194, 197, 200) — the rendered breakout HTML tables would gain concatenated garbage columns (or join-suffixed columns via `.join(other=teams)`). | Certain (occurred as predicted) | Medium (silent output change; the warning that flagged it in 1.5.3 disappears in 2.x) | **Addressed in Phase 2:** explicit `numeric_only=True` on the three `.sum()` calls; regenerated breakout HTML verified byte-identical. `team-results.py:205` and `adapter_team_results.py:80` were unaffected (group keys / purely numeric frames), as predicted. |
| 10 | **`astype(np.integer)` rejection** (found in Phase 2): numpy 2 refuses to convert the abstract scalar type `np.integer` to a dtype (`TypeError: Converting 'np.integer' ... is not allowed`); pandas 1.5.3 + numpy 1.26 accepted it. Crashed `calculate_team_standings`, taking out the unit test and every integration fixture. | Certain (occurred) | High until fixed (pipeline crash) | **Addressed in Phase 2:** `adapter_team_results.py` now casts to `"int64"` (the concrete default integer type the abstract request resolved to). |
| 11 | **Dict-constructor index ordering** (found in Phase 2): `pd.DataFrame({"meta": dict})` sorted the index in pandas 1.x but preserves the dict's insertion order in 2.x — the committed `*.meta.csv` files (workbook rows are not alphabetical) would have been rewritten in a new row order. | Certain (occurred) | Medium (committed CSVs would drift) | **Addressed in Phase 2:** `event-to-csv.py` now calls `.sort_index()` explicitly, with a comment; all meta CSVs regenerate byte-identical. List-of-dicts and nested-dict constructors were verified order-identical across versions, so no other call site is affected. |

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

### Phase 2: pandas 2 + numpy 2 (still Python 3.11) — ✅ Completed 2026-12-10

- [x] Edit `pyproject.toml`: `pandas>=2.3,<3`, drop the `numpy<2` pin
      (`numpy>=2.1`). Resolver picked **pandas 2.3.3 + numpy 2.4.6** — not
      2.5.5 as the plan parenthetical guessed, because numpy 2.5.x requires
      Python ≥3.12 and this phase is still on 3.11 (2.5.5 arrives in
      Phase 3, as validated in Phase 0).
- [x] `uv lock --upgrade-package pandas --upgrade-package numpy` then
      `uv sync`.
- [x] Fix the `groupby().sum()` semantics change (risk #9): added explicit
      `numeric_only=True` to the three mixed-dtype breakouts in
      `team-results.py` (by_club, by_gender, by_competition), with a comment
      explaining the 1.x/2.x default difference. Verified: regenerated
      breakout HTML byte-identical to the committed version.
- [x] `make test` — **316 passed, 0 warnings** (down from 73: the
      `np.find_common_type` warnings were pandas-1.5.3-internal). Three
      further pandas-2/numpy-2 incompatibilities surfaced and were fixed
      (see Notes): the abstract `astype(np.integer)` rejection, the
      string-into-float-column FutureWarning, and the dict-constructor index
      ordering change. The pre-existing `'\d+'` invalid-escape warning in
      `adapter_places.py` was fixed too (raw string; zero behaviour change).
- [x] Regenerate artefacts: full pipeline (`make`) run twice.
- [x] `git diff` review:
      - `data/`: **zero changes** — every committed CSV reproduced
        byte-identical (the integration regression gate proves this too).
      - HTML/markdown/CSV results + meta.json: **zero changes** — pandas
        2.3.3 reproduces the pandas 1.5.3 Styler output byte-for-byte.
      - PDFs: 14 of 19 differ only by the footer timestamp; the other 5
        (U16-M, U18-M, MASTER-F, OVERALL-F, RESULTS) carry the
        deterministic tie-break ordering from PR #65, which had regenerated
        the CSV/HTML/markdown but not the PDFs — the PDFs were stale and are
        now in sync. Verified by text comparison with the stamps stripped.
      - Determinism check: `test_pipeline_is_deterministic` (full pipeline
        twice in the workbench) passes; run-to-run PDF comparison confirmed
        both stamp formats (`updated: …` footer and `This file was last
        updated at: …` header) are the only run-to-run variation.
- [x] Commit the reviewed artefact diffs together with the uv.lock changes.

### Phase 3: Python 3.14 — ✅ Completed 2026-12-10

- [x] `uv python pin 3.14` — uv selected the pyenv **3.14.3** interpreter
      (the system default `python3`); the lockfile makes installs
      reproducible regardless.
- [x] `pyproject.toml`: `requires-python = ">=3.14"`.
- [x] `uv sync` — re-locked against 3.14 exactly as Phase 0 predicted:
      **pandas 2.3.3, numpy 2.5.5**.
- [x] `make test` — **316 passed, 0 warnings, 99.46% coverage** on Python
      3.14.3.
- [x] Regenerated artefacts: every CSV/HTML/markdown file byte-identical;
      the 19 PDFs differed only by the footer timestamp (19/19 verified
      identical to HEAD apart from the stamps) and the churn was reverted —
      the Python bump alone moves no output.
- [x] Rewrite `.github/workflows/test.yml`:
      - [x] pipenv steps replaced with `astral-sh/setup-uv@v10.4.2` (setup-uv
            publishes no major-version tags, so the full version is pinned;
            inputs verified against the action's own `action.yml`) with
            `enable-cache: true`.
      - [x] Python matrix `['3.11']` → `['3.14']`; the `test-quality` job's
            hardcoded 3.11 likewise.
      - [x] Dependency step → `uv sync --frozen` (installs exactly the
            lockfile; no re-resolution in CI).
      - [x] Test step → `uv run pytest -v --tb=short --cov=tools/src
            --cov-report=xml --cov-report=term-missing`.
      - [x] codecov/upload-artifact `if:` conditions `'3.11'` → `'3.14'`.
      - [x] The pipenv `actions/cache` step was dropped — setup-uv caches
            natively (its default cache glob already keys on `uv.lock`).
- [ ] Push to the branch and let CI confirm before merging — the PR run of
      the new uv-based workflow is the check.

### Phase 4: Cleanup and documentation — ✅ Completed 2026-12-10

- [x] Delete `Pipfile` and `Pipfile.lock` (`git rm`).
- [x] `.gitignore`: removed the stale pyenv/pipenv/poetry/pdm comment
      block (replaced with a two-line uv note); verified `uv.lock` and
      `.python-version` are tracked (not ignored) and `.venv` is ignored;
      the 2026-27 workbook exception is untouched.
- [x] Update docs (grep for `pipenv`, `Pipfile`, `3.11` to catch
      stragglers — the only remaining hits are the historical
      `docs/planning/completed/EXCEL_MIGRATION_*` records, left as-is):
      - [x] `AGENTS.md`: Essential Commands (`uv sync`, `uv run pytest`,
            `uv run python ...`), "Python 3.11 is required" → 3.14, the
            `ln -s "$(pipenv --venv)" .venv` instruction removed (uv
            creates `.venv` directly; VS Code's `.venv/bin/python` path
            now works with no symlink).
      - [x] Developer setup story (Richard, 2026-12-10): with uv, **pyenv is
            no longer a prerequisite** — `uv sync` provisions the interpreter
            itself (observed in this upgrade: Phase 1 downloaded a managed
            CPython 3.11.15 when none was recognised; Phase 3 used the pyenv
            3.14.3 found on PATH). Stated in AGENTS.md's Setup section: the
            only prerequisite is uv; Python 3.14 is required and uv either
            uses a suitable 3.14 it finds (pyenv/Homebrew) or downloads a
            managed CPython 3.14; pyenv is optional. Same note in
            `docs/WINDOWS.md` (step 1) and `docs/TESTING.md` (Quick Start).
      - [x] `docs/TESTING.md`: all `pipenv run ...` commands → `uv run ...`;
            `pipenv install --dev` → `uv sync`; CI section updated (Python
            3.14 via uv, `uv sync --frozen`); troubleshooting updated
            (`uv sync --reinstall-package pandas`).
      - [x] `docs/WINDOWS.md`: pipenv steps → uv (`winget install
            astral-sh.uv` or the PowerShell installer); Python is no longer
            installed by hand (uv provisions it); the pipenv-venv symlink /
            junction guidance dropped in favour of the uv-created `.venv`.
      - [x] `docs/PROCESSING-A-NEW-EVENT.md`: prerequisites (Python 3.11 +
            pipenv → uv, which provisions Python 3.14); `uv run python`
            commands.
      - [x] `tools/README.md`: "Requires Python 3.11" → 3.14 via uv.
- [x] Final verification: `make test` green (316 passed, 99.46%);
      `make` runs end-to-end (artefacts byte-identical apart from the PDF
      footer stamps — 19/19 verified, churn reverted); `git status` shows
      only intended changes.
- [x] Committed on `upgrade/dec2026-python314` (same branch/PR as Phase 3,
      per Richard's call) — PR #69 covers phases 3 + 4.

## Progress Tracking

**Current Phase:** All phases complete; PR #69 (phases 3 + 4) awaiting review
**Status:** Complete
**Last Updated:** 2026-12-10

| Phase | Status |
| --- | --- |
| 0 — Pre-migration validation | ✅ Completed 2026-12-10 |
| 1 — Introduce uv | ✅ Completed 2026-12-10 |
| 2 — pandas 2 + numpy 2 | ✅ Completed 2026-12-10 |
| 3 — Python 3.14 | ✅ Completed 2026-12-10 (PR #69, CI green) |
| 4 — Cleanup and documentation | ✅ Completed 2026-12-10 |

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
  before committing artefacts. Phase 2 delivered on this: `data/` and every
  HTML/markdown/CSV artefact regenerated byte-identical; the only PDF changes
  are the timestamp stamp plus the PR #65 tie-break ordering finally reaching
  the (previously stale) PDFs.
- **pandas 3 head-start:** two Phase 2 fixes also remove pandas-3 time
  bombs — the string-into-float-column assignment in `adapter_results.py`
  (FutureWarning now; a hard error in pandas 3) is fixed by casting the
  Name/Gender/AgeCat columns to object up front, and the explicit
  `numeric_only=True` keeps the groupby aggregations stable when the
  pandas-3 defaults land.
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