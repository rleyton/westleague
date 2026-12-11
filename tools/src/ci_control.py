"""CI control for automated results generation.

Reads ``ci-control.toml`` — the exclusion list of Seasons/Events that CI must
never auto-process — and resolves which {Season, Event} targets a workflow
run should process, either from manual-dispatch inputs or from the list of
files a push changed (Submissions under ``data/<season>/<event>/club-submissions/``
or Adjustments under ``data/adjustments/<season>/<event>/``).

The default is permissive: an Event is processed unless it is excluded. The
control file is the guard rail, so a missing or malformed file is a loud
failure (:class:`CiControlError`), never a silent "process everything".

Plan: docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONTROL_FILE = "ci-control.toml"

# Paths whose changes can trigger results generation. These mirror the
# workflow's `paths:` filter; anything else (results/, README.md, the
# ingested CSVs that live directly under data/<season>/<event>/) is ignored,
# which keeps a CI-generated results commit from resolving to a target even
# if it were ever fed back in.
_SUBMISSIONS_RE = re.compile(
    r"^data/(?P<season>[^/]+)/(?P<event>[^/]+)/club-submissions(?:/|$)"
)
_ADJUSTMENTS_RE = re.compile(
    r"^data/adjustments/(?P<season>[^/]+)/(?P<event>[^/]+)(?:/|$)"
)
_TARGET_PATH_RES = (_SUBMISSIONS_RE, _ADJUSTMENTS_RE)


class CiControlError(Exception):
    """Control file missing/malformed, or the requested inputs unusable."""


@dataclass(frozen=True)
class EventTarget:
    """A Season/Event pair that CI may process."""

    season: str
    event: str


def _sort_key(target: EventTarget) -> tuple[str, tuple[int, object]]:
    """Deterministic order: season, then event numerically when it looks
    like a number (so event 10 sorts after event 2)."""
    event = target.event
    numeric: tuple[int, object] = (0, int(event)) if event.isdigit() else (1, event)
    return (target.season, numeric)


def load_exclusions(path: str | Path = DEFAULT_CONTROL_FILE) -> dict[str, set[str] | None]:
    """Read the exclusion list from the control file.

    Returns a mapping of season -> None (the whole Season is excluded) or a
    set of event ids (only those Events are excluded). Unknown keys are
    ignored, so the format can grow without breaking older readers.

    Raises CiControlError if the file is missing or malformed — the file is
    the guard rail, so its absence is an error, not a green light.
    """
    control = Path(path)
    if not control.is_file():
        raise CiControlError(f"control file not found: {control}")
    try:
        with control.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise CiControlError(f"control file is not valid TOML: {control}: {exc}") from exc

    entries = data.get("exclude", [])
    if not isinstance(entries, list):
        raise CiControlError(f"control file {control}: 'exclude' must be an array of tables")

    exclusions: dict[str, set[str] | None] = {}
    for entry in entries:
        if not isinstance(entry, dict) or "season" not in entry:
            raise CiControlError(
                f"control file {control}: every [[exclude]] entry needs a 'season' key"
            )
        season = str(entry["season"])
        events = entry.get("events")
        if events is not None and not isinstance(events, list):
            raise CiControlError(
                f"control file {control}: 'events' for season {season} must be a list"
            )
        if events is None or season in exclusions and exclusions[season] is None:
            exclusions[season] = None  # whole Season excluded
        else:
            excluded_events = exclusions.get(season) or set()
            excluded_events |= {str(event) for event in events}
            exclusions[season] = excluded_events
    return exclusions


def is_excluded(
    exclusions: dict[str, set[str] | None], season: str, event: str
) -> bool:
    """True when the Season/Event must never be auto-processed."""
    if season not in exclusions:
        return False
    excluded_events = exclusions[season]
    return excluded_events is None or event in excluded_events


def targets_from_changed_files(changed_files: list[str]) -> list[EventTarget]:
    """Resolve {Season, Event} targets from changed file paths (one per
    line), ignoring anything outside the trigger paths. Deterministic
    sorted order."""
    targets: set[EventTarget] = set()
    for changed_file in changed_files:
        path = changed_file.strip()
        for pattern in _TARGET_PATH_RES:
            match = pattern.match(path)
            if match:
                targets.add(
                    EventTarget(season=match.group("season"), event=match.group("event"))
                )
                break
    return sorted(targets, key=_sort_key)


def resolve_targets(
    exclusions: dict[str, set[str] | None], candidates: list[EventTarget]
) -> list[EventTarget]:
    """Drop excluded targets; keep deterministic order."""
    resolved = [
        target
        for target in candidates
        if not is_excluded(exclusions, target.season, target.event)
    ]
    return sorted(resolved, key=_sort_key)


def github_output_lines(targets: list[EventTarget]) -> list[str]:
    """Step outputs for the workflow: a `skip` no-op marker, the resolved
    targets as JSON (for a matrix/loop), and single-target convenience keys."""
    lines = [f"skip={'true' if not targets else 'false'}", f"count={len(targets)}"]
    payload = [{"season": target.season, "event": target.event} for target in targets]
    lines.append("targets=" + json.dumps(payload, separators=(",", ":")))
    if len(targets) == 1:
        lines.append(f"season={targets[0].season}")
        lines.append(f"event={targets[0].event}")
    return lines


def _changed_files_from_git(before: str, after: str) -> list[str]:
    """The files a push changed, via git diff --name-only before..after."""
    result = subprocess.run(
        ["git", "diff", "--name-only", before, after],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise CiControlError(
            f"git diff {before}..{after} failed: {result.stderr.strip()}"
        )
    return result.stdout.splitlines()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Resolve which Season/Event target(s) a results-generation CI "
            "run should process, honouring the ci-control.toml exclusion "
            "list. Exits 0 with skip=true when nothing eligible remains."
        )
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--changed-files",
        metavar="PATH",
        help="file containing the changed paths, one per line",
    )
    source.add_argument(
        "--before",
        metavar="SHA",
        help="push 'before' SHA (requires --after); diffs via git",
    )
    parser.add_argument("--after", metavar="SHA", help="push 'after' SHA")
    parser.add_argument("--season", help="manual dispatch season (requires --event)")
    parser.add_argument("--event", help="manual dispatch event (requires --season)")
    parser.add_argument(
        "--control",
        default=DEFAULT_CONTROL_FILE,
        help=f"control file path (default: {DEFAULT_CONTROL_FILE})",
    )
    args = parser.parse_args(argv)

    try:
        exclusions = load_exclusions(args.control)

        if args.season or args.event:
            if not (args.season and args.event):
                raise CiControlError("--season and --event must be given together")
            candidates = [EventTarget(season=args.season, event=args.event)]
        elif args.before:
            if not args.after:
                raise CiControlError("--before requires --after")
            candidates = targets_from_changed_files(
                _changed_files_from_git(args.before, args.after)
            )
        else:
            if not args.changed_files:
                raise CiControlError(
                    "no input source: give --season/--event, "
                    "--before/--after, or --changed-files"
                )
            changed = Path(args.changed_files).read_text(encoding="utf-8").splitlines()
            candidates = targets_from_changed_files(changed)

        targets = resolve_targets(exclusions, candidates)
    except CiControlError as exc:
        logging.error("%s", exc)
        return 1
    except OSError as exc:
        logging.error("could not read inputs: %s", exc)
        return 1

    output_lines = github_output_lines(targets)
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            for line in output_lines:
                handle.write(line + "\n")

    if not targets:
        logging.info("no eligible targets (skip): nothing CI may process changed")
    else:
        for target in targets:
            logging.info("target: season=%s event=%s", target.season, target.event)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
