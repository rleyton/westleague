#!env python

# Print the comma-separated club picklist for the submission form dropdown
# (see docs/planning/completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md).
# Usage: uv run python tools/clubs-dropdown.py [--attribute|--check]

import sys

from src.clubs_dropdown import main

if __name__ == "__main__":
    sys.exit(main())
