#!env python

# Add or update the README.md event block for a processed Event (idempotent);
# used by the results-generation CI workflow. Logic lives in
# tools/src/readme_block.py (`uv run python ./tools/readme-event-block.py --help`).

import sys

from src.readme_block import main
from src.utils_logging import init_logging

init_logging()

if __name__ == "__main__":
    sys.exit(main())
