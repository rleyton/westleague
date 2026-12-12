"""Generate the comma-separated picklist for the submission form's club dropdown.

The submission page on westleague.org.uk uses Iptanus File Upload's
``dropdown`` userdata field. Its ``l:`` option is a single comma-separated
list in which the submitted value IS the display text, so the entries are
``<number> - <Club name>`` — the leading number makes the submitted value
self-describing for the fetch tooling and for humans.

Constraints imposed by the plugin (see docs/planning/completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md):

* items must not contain ``,``, ``|`` or ``/`` (those are the field/item
  separators);
* parens are safe in the attribute (escaped as ``[/]`` internally).

Usage:
    uv run python tools/clubs-dropdown.py             # print just the items list
    uv run python tools/clubs-dropdown.py --attribute # print the userdatalabel fragment
    uv run python tools/clubs-dropdown.py --check     # validate only, print a summary
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLUBS_CSV = REPO_ROOT / "data" / "reference" / "clubs.csv"

OTHER_ITEM = "Other - not listed"
FIELD_LABEL = "Club (number - name)"
FORBIDDEN_CHARS = (",", "|", "/")


class ClubsDropdownError(ValueError):
    """Raised when clubs.csv cannot produce a safe dropdown list."""


def load_clubs(csv_path: Path) -> list[tuple[str, str]]:
    """Return [(number, name), ...] from the clubs reference CSV."""
    clubs: list[tuple[str, str]] = []
    with Path(csv_path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            number = (row.get("Number") or "").strip()
            name = (row.get("Club name") or "").strip()
            if number or name:
                clubs.append((number, name))
    return clubs


def validate_clubs(clubs: list[tuple[str, str]]) -> None:
    """Fail loudly on anything that would corrupt the comma-separated list."""
    problems: list[str] = []
    seen_numbers: set[str] = set()
    for number, name in clubs:
        if not number.isdigit():
            problems.append(f"club number {number!r} is not a bare integer")
        if number in seen_numbers:
            problems.append(f"duplicate club number {number!r}")
        seen_numbers.add(number)
        if not name:
            problems.append(f"club {number!r} has an empty name")
        bad = [c for c in FORBIDDEN_CHARS if c in name]
        if bad:
            problems.append(f"club {number!r} name {name!r} contains forbidden {bad}")
    if problems:
        raise ClubsDropdownError(
            "Cannot build the dropdown — fix data/reference/clubs.csv:\n  - " + "\n  - ".join(problems)
        )


def build_items(clubs: list[tuple[str, str]]) -> list[str]:
    """Return the dropdown items: ``N - Name`` in clubs.csv order, then the escape hatch."""
    return [f"{number} - {name}" for number, name in clubs] + [OTHER_ITEM]


def build_item_list(clubs: list[tuple[str, str]]) -> str:
    """Comma-separated items for the ``l:`` option of the userdata field."""
    return ",".join(build_items(clubs))


def build_userdata_attribute(clubs: list[tuple[str, str]]) -> str:
    """Full ``userdata=... userdatalabel=...`` fragment for the uploader shortcode."""
    return f'userdata="true" userdatalabel="{FIELD_LABEL}|t:dropdown|r:1|l:{build_item_list(clubs)}"'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clubs", type=Path, default=DEFAULT_CLUBS_CSV,
                        help="Path to clubs.csv (default: %(default)s)")
    parser.add_argument("--attribute", action="store_true",
                        help="print the full userdata/userdatalabel shortcode fragment")
    parser.add_argument("--check", action="store_true",
                        help="validate only; print a one-line summary")
    args = parser.parse_args(argv)

    try:
        clubs = load_clubs(args.clubs)
        validate_clubs(clubs)
    except (OSError, ClubsDropdownError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.check:
        print(f"OK: {len(clubs)} clubs + {OTHER_ITEM!r} — {len(build_items(clubs))} dropdown items")
        return 0
    if args.attribute:
        print(build_userdata_attribute(clubs))
    else:
        print(build_item_list(clubs))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
