#!env python

# Fetch club Submission workbooks from the league website over rsync/SSH.
# See docs/planning/completed/DEC2026-WEB-UPLOAD_PLAN.md and docs/PROCESSING-A-NEW-EVENT.md.

import sys

from src.fetch_submissions import main
from src.utils_logging import init_logging

init_logging()

if __name__ == "__main__":
    sys.exit(main())
