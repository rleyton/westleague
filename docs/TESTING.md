# Testing Guide

This document describes how to run and write tests for the West District XC League results processing project.

## Quick Start

### Install Test Dependencies

```bash
# The test suite imports configuration from .env at collection time;
# create it from the template first if you don't have one
cp .env.example .env

# Install dependencies — uv provisions Python 3.14 itself (it uses a
# suitable 3.14 it finds, or downloads a managed CPython 3.14), so the
# only prerequisite is uv: https://docs.astral.sh/uv/
uv sync
```

### Run All Tests

```bash
uv run pytest
```

### Run Tests with Coverage

```bash
uv run pytest --cov=tools/src --cov-report=html
```

Then open `htmlcov/index.html` in your browser to view the coverage report.

## Test Organization

```
tests/
├── conftest.py              # Shared fixtures and test configuration
├── unit/                    # Unit tests for individual modules
│   ├── test_adapter_clubs.py
│   ├── test_adapter_event_excel.py
│   ├── test_adapter_excel.py
│   ├── test_adapter_format.py
│   ├── test_adapter_gender.py
│   ├── test_adapter_json.py
│   ├── test_adapter_pdf.py
│   ├── test_adapter_places.py
│   ├── test_adapter_points.py
│   ├── test_adapter_positions.py
│   ├── test_adapter_results.py
│   ├── test_adapter_team.py
│   ├── test_adapter_team_results.py
│   ├── test_adapter_times.py
│   ├── test_ci_control.py
│   ├── test_readme_block.py
│   ├── test_utils_config.py
│   ├── test_utils_functions.py
│   └── test_utils_logging.py
└── integration/             # Integration tests: full pipeline in a scratch workbench
    ├── conftest.py          # Session-scoped workbench fixture
    ├── workbench.py         # Workbench builder / pipeline runner helpers
    └── test_pipeline.py     # End-to-end pipeline assertions
```

## Integration Tests

The integration suite runs the **full pipeline** (all four tools, in order)
against the tracked 2026-27 event 1 submissions:

- A session-scoped fixture builds a scratch **workbench** under `tmp_path` —
  a `.env` (with `GENERATE_PDF=false`, since CI has no
  wkhtmltopdf-compatible binary), `data/reference/` and
  `data/{year}/{event}/club-submissions/` copied from the repo — then runs
  the tools as subprocesses with `cwd=<workbench>`.
- The real `data/` and `results/` trees are checksummed before the run and
  verified unchanged after: the tests demonstrably never write to them.
- Assertions cover ingestion, club parsing, results, team standings,
  **byte-identical regression** vs the committed 2026-27 event 1 baseline,
  and determinism of a second run.
- If the submissions directory is absent (eg. a checkout without the
  tracked 2026-27 data), the suite **skips** with a clear message rather
  than failing.
- Expected run time: a few seconds locally (the full pipeline runs twice
  per session — once for the tests, once for the determinism check).

## Running Tests

### Command Line

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run specific test file
uv run pytest tests/unit/test_utils_functions.py

# Run a specific test class
uv run pytest tests/unit/test_utils_functions.py::TestFetchEvents

# Run specific test function
uv run pytest tests/unit/test_utils_functions.py::TestFetchEvents::test_returns_none_when_dir_is_none

# Run tests matching a pattern
uv run pytest -k "gender"

# Run with coverage report
uv run pytest --cov=tools/src --cov-report=term-missing
```

### VS Code Debugging

The project includes several VS Code debug configurations for running tests:

1. **pytest: Run All Tests** - Run the entire test suite
2. **pytest: Run All Tests with Coverage** - Run tests and generate coverage report
3. **pytest: Run Current Test File** - Debug the currently open test file
4. **pytest: Debug Current Test** - Debug a specific test (select test name first)
5. **pytest: Run Unit Tests Only** - Run only unit tests

To use:
1. Open the Run and Debug panel (Cmd+Shift+D / Ctrl+Shift+D)
2. Select the desired configuration from the dropdown
3. Press F5 or click the green play button

## Writing Tests

### Test Structure

Tests are organized using pytest classes and follow this pattern:

```python
import pytest
from tools.src.module_name import function_to_test

class TestFunctionName:
    """Tests for function_to_test"""

    def test_basic_functionality(self):
        """Should do something when given valid input"""
        result = function_to_test(valid_input)
        assert result == expected_output

    def test_edge_case(self):
        """Should handle edge case correctly"""
        result = function_to_test(edge_case_input)
        assert result is not None
```

### Using Fixtures

Common test fixtures are defined in `tests/conftest.py`:

```python
def test_with_sample_data(sample_clubs_df):
    """Test using predefined sample clubs dataframe"""
    assert len(sample_clubs_df) == 3
    # Your test code here

def test_with_temp_directory(tmp_path):
    """Test using temporary directory (pytest built-in fixture)"""
    test_file = tmp_path / "test.csv"
    test_file.write_text("data")
    # Your test code here
```

Available fixtures:
- `sample_clubs_csv` - Temporary CSV file with sample clubs data
- `sample_clubs_df` - Pandas DataFrame with sample clubs
- `sample_results_df` - Sample results DataFrame
- `temp_data_dir` - Temporary data directory structure
- `temp_results_dir` - Temporary results directory
- `sample_meta_csv` - Sample event meta files
- `sample_team_results_csv` - Sample team results CSV
- `sample_volunteers_csv` - Sample volunteers CSV
- `mock_env_config` - Mocked `.env` configuration values
- `tmp_path` - Pytest built-in temporary directory
- `workbench` (integration only, session-scoped) - Scratch copy of the
  2026-27 event 1 environment with the full pipeline already run in it
  (see `tests/integration/conftest.py`)

### Mocking

Use `pytest-mock` or `unittest.mock` for mocking:

```python
from unittest.mock import patch

def test_with_mock():
    with patch('tools.src.adapter_clubs.pd.read_csv') as mock_read:
        mock_read.return_value = sample_dataframe
        result = load_clubs()
        mock_read.assert_called_once()
```

## Coverage

### Current Coverage

The project currently has (December 2026 — check the CI run for the live numbers):
- **99.62% overall coverage** (1,052 statements, 4 missed)
- **376 passing tests** across 19 test modules (18 unit + 1 integration)
- 100% coverage on every module except `adapter_results.py`
- The 4 missed lines in `adapter_results.py` (lines 79, 100–102) are unreachable dead code
  (a numpy bool identity check and an always-truthy `str.find` result);
  the current behaviour is pinned by tests, and fixing the dead branches
  would change behaviour for real submissions, so it is left as a
  deliberate owner decision

### Coverage Breakdown by Module

**Perfect Coverage (100%):**
- adapter_clubs.py
- adapter_event_excel.py
- adapter_excel.py
- adapter_format.py
- adapter_gender.py
- adapter_json.py
- adapter_pdf.py (pdfkit mocked — no wkhtmltopdf binary needed)
- adapter_places.py
- adapter_points.py
- adapter_positions.py
- adapter_html.py
- adapter_index.py
- adapter_team.py
- adapter_team_results.py
- adapter_times.py
- ci_control.py
- readme_block.py
- utils_config.py
- utils_consts.py
- utils_functions.py
- utils_logging.py

**Near-Perfect Coverage (96%):**
- adapter_results.py - 96.40% (only the 4 dead lines above)

### Viewing Coverage Reports

After running tests with coverage:

```bash
# Terminal report (shows missing lines)
uv run pytest --cov=tools/src --cov-report=term-missing

# HTML report (interactive)
uv run pytest --cov=tools/src --cov-report=html
open htmlcov/index.html

# XML report (for CI systems)
uv run pytest --cov=tools/src --cov-report=xml
```

## Continuous Integration

Tests run automatically on GitHub Actions for:
- Every push to `main` branch
- Every pull request to `main` branch

The CI pipeline:
1. Runs tests on Python 3.14 via uv (`astral-sh/setup-uv`, deps installed
   with `uv sync --frozen` from the committed lockfile)
2. Generates coverage reports
3. Uploads coverage to Codecov
4. Fails if tests fail or coverage drops below threshold (85%) — the gate
   lives in `pytest.ini` `addopts` (`--cov-fail-under=85`), so the pytest
   step itself enforces it
5. Runs ruff (linting) and ty (type checking) as hard gates in the
   `test-quality` job — see [Linting and type checking](#linting-and-type-checking)

View test results in the "Actions" tab on GitHub.

## Linting and Type Checking

```bash
make lint       # ruff check — configured in pyproject.toml
make typecheck  # ty check — baselined in ty-baseline.json
```

Both are hard gates in CI (`test-quality` job) and must be run before
committing. The bar is **at least as good as it is now — new code is clean
from day one**:

- **ruff** runs a curated rule set (`F`, `E4`, `E7`, `E9`, `W6`): zero
  findings is the bar. Do not add `# noqa` suppressions or narrow the
  selection without an owner decision; enabling further rule families
  (isort, logging, error-handling, refactor hints) is a deliberate, recorded
  decision — candidates are listed in the `pyproject.toml` comment.
- **ty** checks against a baseline of 60 pre-existing diagnostics (pandas
  inference limits and `= None` defaults whose bodies require real values);
  `ty check` fails on any NEW diagnostic. The baseline is a ceiling: never
  regenerate it to absorb new findings — that is a regression. Regenerate
  only when a diagnostic has genuinely been fixed (the baseline then shrinks —
  do it in the same commit) or ty changes its output format (review the diff).
- **New code carries no legacy debt:** proper `X | None = None` annotations
  (never a lying `x: str = None`), no unused imports or variables, no bare
  `except:`.

## Test Markers

Tests under `tests/unit/` and `tests/integration/` are **automatically marked** by
`tests/conftest.py` (a `pytest_collection_modifyitems` hook), so you don't need to
add markers by hand:

```bash
uv run pytest -m unit          # selects all unit tests
uv run pytest -m integration   # selects the integration tests
```

Additional markers (`slow`, `requires_api`) can still be applied manually:

```python
@pytest.mark.slow
def test_long_running():
    pass

@pytest.mark.requires_api
def test_with_external_api():
    pass
```

Run specific markers:
```bash
uv run pytest -m unit
uv run pytest -m "not slow"
```

## Troubleshooting

### Missing `.env` (`KeyError: 'PROCESS_YEAR'`)

`tools/src/utils_config.py` reads `.env` at import time, so test collection fails
with `KeyError: 'PROCESS_YEAR'` if the file is absent (e.g. after switching to a
branch that still tracked it, or on a fresh clone). Recreate it from the template:

```bash
cp .env.example .env
```

### Integration tests skipped

If the integration tests report as *skipped*, the tracked 2026-27 event 1
submissions are not present (`data/2026-27/1/club-submissions/`) — e.g. a
checkout without the tracked season data. The skip message says so; unit tests
are unaffected.

### Import Errors

If you get import errors, ensure:
1. You're running tests via `uv run pytest` (not just `pytest`)
2. All dependencies are installed: `uv sync`
3. You're in the project root directory

### Pandas/NumPy Version Conflicts

If you see numpy dtype size errors:
```bash
uv sync --reinstall-package pandas
```

## Best Practices

1. **Write tests first** - Consider TDD for new features
2. **Test behavior, not implementation** - Focus on what the function does, not how
3. **Use descriptive test names** - `test_returns_none_when_dir_is_none` not `test_1`
4. **One assertion per test** - Makes failures easier to debug
5. **Use fixtures** - Share common setup code
6. **Mock external dependencies** - Don't make real API calls or read real files (except in integration tests)
7. **Keep tests fast** - Unit tests should run in milliseconds

## Next Steps

The known coverage gaps are closed (see [Coverage](#coverage) above). What
remains is optional:

1. **Dead-code decisions** — the 4 unreachable lines in
   `adapter_results.py` (documented above) could be fixed, which would
   change behaviour for real submissions; that needs an owner decision, not
   a coverage tweak.
2. **More integration scenarios** — e.g. multi-event team standings from
   several events, once more 2026-27 events have submissions to use.

## Additional Resources

- [pytest documentation](https://docs.pytest.org/)
- [pytest-cov documentation](https://pytest-cov.readthedocs.io/)
- [pytest-mock documentation](https://pytest-mock.readthedocs.io/)
