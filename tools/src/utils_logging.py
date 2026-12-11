"""Shared logging setup for the pipeline tools.

Every tool calls init_logging() exactly once, at start-up, before doing any
work. One format, one level decision (LOG_LEVEL env var, default INFO), and an
error counter so tools can exit non-zero when something was logged at ERROR
(see the D1 decision in docs/planning/completed/DEC2026-OUTPUT-PLAN.md).

Levels:
    DEBUG    per-record/per-file detail (adjustment application, per-age-category
             iteration, every artefact file written)
    INFO     step banners (``==> ...``), one line per artefact class, milestones
    WARNING  actionable anomalies that do not stop processing
    ERROR    something failed; processing continues where possible, but the
             tool exits non-zero
"""

import logging
import os
import sys
import time

_FORMAT = "%(levelname)s: %(message)s"


class _ErrorCounter(logging.Handler):
    """Counts ERROR (and above) records so a tool can fail loudly at the end."""

    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.errors = 0

    def emit(self, record):
        self.errors += 1


_error_counter = _ErrorCounter()


def init_logging() -> None:
    """Configure the root logger: one handler, one format, LOG_LEVEL wins."""
    level = os.environ.get("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler()  # stderr, matching previous behaviour
    handler.setFormatter(logging.Formatter(_FORMAT))
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)
    root.addHandler(_error_counter)


def error_count() -> int:
    """Number of ERROR-or-worse records emitted since start-up."""
    return _error_counter.errors


def exit_if_errors() -> None:
    """Exit(1) if anything was logged at ERROR; call at the end of a tool."""
    if _error_counter.errors:
        sys.exit(1)


class Step:
    """Logs a step banner and times it; call .done() to close the step."""

    def __init__(self, description: str, detail: str | None = None):
        self._start = time.monotonic()
        self._description = description
        suffix = f" ({detail})" if detail else ""
        logging.info("==> %s%s", description, suffix)

    def done(self, summary: str | None = None) -> None:
        elapsed = time.monotonic() - self._start
        suffix = f" — {summary}" if summary else ""
        logging.info("==> %s done in %.1fs%s", self._description, elapsed, suffix)
