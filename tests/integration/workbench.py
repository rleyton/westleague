"""
Helpers for the integration tests: building and running the results
pipeline in a scratch workbench.

The workbench is a temporary directory mirroring the repo layout the
pipeline tools expect — they resolve every path relative to their working
directory (see tools/src/utils_config.py): a .env, the event's
club-submissions workbooks, data/reference/, and the tools themselves run
from the repo's tools/ directory. Running them with cwd=<workbench> keeps
the real data/ and results/ trees untouched.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
YEAR = "2026-27"
EVENT = "1"
SUBMISSIONS_DIR = REPO_ROOT / "data" / YEAR / EVENT / "club-submissions"
REFERENCE_DIR = REPO_ROOT / "data" / "reference"

# The pipeline entry points, in processing order
PIPELINE_TOOLS = (
    "event-to-csv.py",
    "club-submissions-to-csv.py",
    "process-results.py",
    "team-results.py",
)

# Races expected for 2026-27 event 1 (from the committed baseline)
EXPECTED_RACES = (
    "U12_Boys",
    "U12_Girls",
    "U14_Boys",
    "U14_Girls",
    "U16_Combined",
    "U18_Combined",
    "U20-Senior-Masters_Combined",
)


# OS-managed files that Finder/Spotlight rewrite whenever a folder is
# touched. They carry no data, so churning them must not fail the
# self-containment check (the pipeline never writes them either).
VOLATILE_OS_FILES = {".DS_Store", "Thumbs.db"}


def checksum_tree(root: Path) -> dict:
    """Map of path-relative-to-root -> sha256 hex digest for every stable file
    under root. Returns {} if root does not exist. Volatile OS metadata
    (.DS_Store etc.) is skipped."""
    checksums = {}
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.name in VOLATILE_OS_FILES or path.name.startswith("._"):
                continue
            if path.is_file():
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                checksums[str(path.relative_to(root))] = digest
    return checksums


def run_pipeline(workbench: Path) -> None:
    """Run the four pipeline tools in the workbench; fail on non-zero exit."""
    for tool in PIPELINE_TOOLS:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / tool)],
            cwd=workbench,
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert result.returncode == 0, (
            f"{tool} failed with exit code {result.returncode}\n"
            f"stdout tail:\n{result.stdout[-2000:]}\n"
            f"stderr tail:\n{result.stderr[-2000:]}"
        )