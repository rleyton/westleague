"""
Integration test fixtures.

The session-scoped `workbench` fixture builds a scratch copy of the
2026-27 event 1 environment from the tracked club-submissions and runs
the full pipeline in it once. The real data/ and results/ trees are
checksummed before the run so tests can prove they were never written to.
"""
import shutil

import pytest

from tests.integration.workbench import (
    EVENT,
    REPO_ROOT,
    REFERENCE_DIR,
    SUBMISSIONS_DIR,
    YEAR,
    checksum_tree,
    run_pipeline,
)


@pytest.fixture(scope="session")
def workbench(tmp_path_factory):
    """Scratch workbench with the full 2026-27 event 1 pipeline run in it.

    Returns a dict with:
      path                   - the workbench directory
      real_data_checksums    - data/{YEAR}/{EVENT} checksums, before the run
      real_results_checksums - results/provisional/{YEAR} checksums, before
                               the run
    """
    if not SUBMISSIONS_DIR.is_dir():
        pytest.skip(
            f"club-submissions not present: {SUBMISSIONS_DIR} "
            "(checkout without the tracked 2026-27 event 1 data)"
        )

    wb = tmp_path_factory.mktemp("workbench")

    # .env as the pipeline tools expect it (PDF generation off: CI has no
    # wkhtmltopdf-compatible binary)
    (wb / ".env").write_text(
        f'PROCESS_YEAR="{YEAR}"\n'
        f"PROCESS_EVENT={EVENT}\n"
        'IGNORE_SHEETS="Summary,Template"\n'
        'VOLUNTEER_SHEETS="Volunteers,Template"\n'
        "GENERATE_PDF=false\n"
    )

    # Submissions: workbooks only (skip .numbers exports, PDFs, .DS_Store)
    submissions = wb / "data" / YEAR / EVENT / "club-submissions"
    submissions.mkdir(parents=True)
    for workbook in sorted(SUBMISSIONS_DIR.glob("*.xlsx")):
        shutil.copy(workbook, submissions / workbook.name)

    # Reference data the pipeline reads
    reference = wb / "data" / "reference"
    reference.mkdir(parents=True)
    for name in ("clubs.csv", "genders.csv"):
        shutil.copy(REFERENCE_DIR / name, reference / name)

    # Checksum the real trees BEFORE the run, for the self-containment guard
    real_data = checksum_tree(REPO_ROOT / "data" / YEAR / EVENT)
    real_results = checksum_tree(REPO_ROOT / "results" / "provisional" / YEAR)

    run_pipeline(wb)

    return {
        "path": wb,
        "real_data_checksums": real_data,
        "real_results_checksums": real_results,
    }