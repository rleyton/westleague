#!env python

# Resolve which Season/Event target(s) a results-generation CI run should
# process (dispatch inputs or pushed changes), honouring the ci-control.toml
# exclusion list. Logic lives in tools/src/ci_control.py; this is the thin
# entry point (`uv run python ./tools/ci-resolve-target.py --help`).

import sys

from src.ci_control import main
from src.utils_logging import init_logging

init_logging()

if __name__ == "__main__":
    sys.exit(main())
