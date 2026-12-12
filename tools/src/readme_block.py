"""Render/update the ``README.md`` ``#### Event #N`` block for a processed Event.

The block convention is documented in AGENTS.md ("Adding a new event block").
The mechanical lines — the processed cut-off stamp, the missing-teams link,
the attendance figure, the volunteers link and the data-variation links —
are regenerated deterministically from the Event's committed outputs; the
title line of an already-processed block and any owner-written prose (eg.
fix notes) are carried over verbatim. A ``(Future event)`` block is
converted in place, carrying its venue/town/host wording across.

Idempotent: a re-run with unchanged inputs produces a byte-identical block,
and nothing outside the block is touched.

Plan: docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import logging
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

RESULTS_SITE = "https://results.westleague.org.uk/results/provisional"
GITHUB_TREE = "https://github.com/rleyton/westleague/tree/main/results/provisional"

_HEADING_RE = re.compile(r"^#{1,6}\s")
_SECTION_END_RE = re.compile(r"^#{1,3}\s")
_EVENT_HEADING_RE = re.compile(r"^\s*####\s+Event\s+#(?P<event>\d+)\b")

# Mechanical lines the renderer owns (regenerated rather than preserved).
_PROCESSED_RE = re.compile(
    r"^\s*\* Processed all team submissions that have been received by:"
)
_MISSING_RE = re.compile(r"^\s*\* \[See list of teams missing\]\(")
_HOSTED_RE = re.compile(r"^\s*\* Hosted by (?P<host>.*\S)\s*$")
_ATTENDANCE_RE = re.compile(r"^\s*\* \[Attendance: \d+\]\(")
_VOLUNTEERS_RE = re.compile(r"^\s*\* \[Thanks to the volunteers\]\(")
_VARIATIONS_RE = re.compile(r"^\s*\* Data variations: \[CSV\]\(")
_TITLE_RE = re.compile(
    r"^\s*\* \[Event #\d+[^\]]*\]\(https://results\.westleague\.org\.uk/results/provisional/"
)

# Future-block lines consumed by a conversion.
_FUTURE_SEE_RE = re.compile(r"^\s*\* See\b")
_FUTURE_PROVISIONAL_RE = re.compile(r"^\s*\* Provisionally (?P<detail>.*\S)\s*$")

_MECHANICAL_RES = (
    _PROCESSED_RE,
    _MISSING_RE,
    _HOSTED_RE,
    _ATTENDANCE_RE,
    _VOLUNTEERS_RE,
    _VARIATIONS_RE,
    _TITLE_RE,
    _FUTURE_SEE_RE,
    _FUTURE_PROVISIONAL_RE,
)

_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


class ReadmeBlockError(Exception):
    """README structure or event data is not as the renderer requires."""


def ordinal(day: int) -> str:
    """31 -> "31st", 1 -> "1st", 22 -> "22nd" (11th/12th/13th excepted)."""
    if 11 <= day % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def format_event_date(meta_date: str) -> str:
    """The event meta.csv date ("31/10/2026") as prose: "Saturday, 31st
    October 2026". Locale-independent (fixed weekday/month tables)."""
    try:
        day, month, year = (int(part) for part in meta_date.strip().split("/"))
        date = datetime.date(year, month, day)
    except (ValueError, TypeError) as exc:
        raise ReadmeBlockError(f"unrecognised event date: {meta_date!r}") from exc
    return f"{_WEEKDAYS[date.weekday()]}, {ordinal(date.day)} {_MONTHS[date.month - 1]} {date.year}"


def format_stamp(moment: datetime.datetime) -> str:
    """The processed cut-off stamp, matching the existing blocks' style:
    "10pm, 3rd November" (no year, 12-hour clock)."""
    hour = moment.hour % 12 or 12
    ampm = "am" if moment.hour < 12 else "pm"
    return f"{hour}{ampm}, {ordinal(moment.day)} {_MONTHS[moment.month - 1]}"


def load_attendance(meta_path: str | Path) -> int:
    """`attendance.total` from the Event's meta.json."""
    path = Path(meta_path)
    if not path.is_file():
        raise ReadmeBlockError(f"meta.json not found: {path}")
    try:
        with path.open(encoding="utf-8") as handle:
            attendance = json.load(handle)["attendance"]["total"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ReadmeBlockError(f"attendance.total not found in {path}") from exc
    return int(attendance)


def load_event_date(data_dir: str | Path) -> str:
    """The Event date from the first race meta.csv that carries one
    (files globbed in sorted order — deterministic)."""
    directory = Path(data_dir)
    for meta_csv in sorted(directory.glob("*.meta.csv")):
        with meta_csv.open(encoding="utf-8", newline="") as handle:
            for row in csv.reader(handle):
                if row and row[0].strip() == "Date" and len(row) > 1 and row[1].strip():
                    return row[1].strip()
    raise ReadmeBlockError(f"no Date row found in any meta.csv under {directory}")


def find_season_section(lines: Sequence[str], season: str) -> tuple[int, int]:
    """The [start, end) span of the `### <season>` section.

    Raises ReadmeBlockError if the Season has no section.
    """

    def _is_season_heading(line: str) -> bool:
        return line.strip() == f"### {season}"

    start = next((i for i, line in enumerate(lines) if _is_season_heading(line)), None)
    if start is None:
        raise ReadmeBlockError(f"no '### {season}' section heading found")
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if _SECTION_END_RE.match(lines[i])
        ),
        len(lines),
    )
    return (start, end)


def find_event_block(
    lines: Sequence[str], event: str, section: tuple[int, int]
) -> tuple[int, int] | None:
    """The [start, end) span of the `#### Event #<event>` block within the
    Season section, or None when the Event has no block yet."""
    start, section_end = section
    for i in range(start + 1, section_end):
        match = _EVENT_HEADING_RE.match(lines[i])
        if match and match.group("event") == event:
            end = next(
                (
                    j
                    for j in range(i + 1, section_end)
                    if _HEADING_RE.match(lines[j])
                ),
                section_end,
            )
            return (i, end)
    return None


def _parse_carried(block_lines: Sequence[str]) -> dict[str, str | None]:
    """Carry-over from an existing block: the processed title line, the
    hosted-by text, venue/town/host from a provisional line, and any
    owner-written prose lines (returned in the `prose` marker as a
    newline-joined string, None when empty)."""
    carried: dict[str, str | None] = {
        "title": None,
        "hosted": None,
        "venue": None,
        "town": None,
        "host": None,
        "prose": None,
    }
    prose: list[str] = []
    for line in block_lines:
        if not line.strip():
            continue
        if _TITLE_RE.match(line):
            carried["title"] = line.strip()
        elif hosted := _HOSTED_RE.match(line):
            carried["hosted"] = hosted.group("host")
        elif provisional := _FUTURE_PROVISIONAL_RE.match(line):
            detail = provisional.group("detail")
            # "… <date>, <venue>, <town>: <host>" — venue/town are the last
            # two comma-separated parts before the final colon.
            lead, _, host = detail.rpartition(": ")
            if host:
                carried["host"] = host.strip()
            parts = [part.strip() for part in lead.split(",") if part.strip()]
            if len(parts) >= 2:
                carried["venue"], carried["town"] = parts[-2], parts[-1]
        elif any(pattern.match(line) for pattern in _MECHANICAL_RES):
            continue
        else:
            prose.append(line.rstrip())
    if prose:
        carried["prose"] = "\n".join(prose)
    return carried


def render_block(
    *,
    season: str,
    event: str,
    attendance: int,
    event_date: str,
    processed_at: str,
    carried: dict[str, str | None],
) -> list[str]:
    """The full replacement block (heading line included)."""
    venue, town = carried["venue"], carried["town"]
    if carried["title"]:
        title = carried["title"]
    else:
        where = f", {venue}, {town}" if venue and town else (f", {venue or town}" if venue or town else "")
        title = f"* [Event #{event}{where}]({RESULTS_SITE}/{season}/{event}/html/): {event_date}"

    block = [
        f"#### Event #{event}",
        "",
        title,
        f"  * Processed all team submissions that have been received by: **{processed_at}**",
    ]
    if carried["prose"]:
        block.extend(carried["prose"].splitlines())
    block.append(
        f"  * [See list of teams missing](./results/provisional/{season}/{event}/missingTeamSubmissions.csv) as of that time"
    )
    if carried["hosted"]:
        block.append(f"  * Hosted by {carried['hosted']}")
    elif carried["host"]:
        block.append(f"  * Hosted by {carried['host']}")
    block.extend(
        [
            f"  * [Attendance: {attendance}](./results/provisional/{season}/{event}/meta.json)",
            f"  * [Thanks to the volunteers](./results/provisional/{season}/{event}/markdown/volunteers.md)",
            f"  * Data variations: [CSV]({GITHUB_TREE}/{season}/{event}), [markdown]({GITHUB_TREE}/{season}/{event}/markdown/)",
        ]
    )
    return block


def update_readme(
    text: str,
    *,
    season: str,
    event: str,
    attendance: int,
    event_date: str,
    processed_at: str,
) -> tuple[str, bool]:
    """Add or update the Event block in README text. Returns the new text
    and whether anything changed."""
    lines = text.splitlines()
    section = find_season_section(lines, season)
    block_span = find_event_block(lines, event, section)

    if block_span is not None:
        start, end = block_span
        carried = _parse_carried(lines[start + 1 : end])
        new_block = render_block(
            season=season,
            event=event,
            attendance=attendance,
            event_date=event_date,
            processed_at=processed_at,
            carried=carried,
        )
        # The block span may include trailing blank lines; they are
        # normalised to exactly one blank line after the block.
        replacement = new_block + [""]
        new_lines = lines[:start] + replacement + _drop_blank(lines[end:])
    else:
        carried = _parse_carried([])
        new_block = render_block(
            season=season,
            event=event,
            attendance=attendance,
            event_date=event_date,
            processed_at=processed_at,
            carried=carried,
        )
        insert_at = _event_block_insert_point(lines, section)
        new_lines = (
            lines[:insert_at]
            + _ensure_blank_before(lines[:insert_at], new_block)
            + _drop_blank(lines[insert_at : section[1]])
            + lines[section[1] :]
        )

    new_text = "\n".join(new_lines) + "\n"
    return new_text, new_text != text


def _drop_blank(lines: Sequence[str]) -> list[str]:
    """Leading blank lines removed (block ends are normalised by caller)."""
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    return list(lines[i:])


def _event_block_insert_point(lines: Sequence[str], section: tuple[int, int]) -> int:
    """Where a missing Event block goes: just after the Season heading when
    the section has no Event blocks yet, otherwise immediately after the
    last Event block in the section."""
    start, section_end = section
    last_event_end: int | None = None
    i = start + 1
    while i < section_end:
        match = _EVENT_HEADING_RE.match(lines[i])
        if match:
            i = next(
                (j for j in range(i + 1, section_end) if _HEADING_RE.match(lines[j])),
                section_end,
            )
            last_event_end = i
        else:
            i += 1
    return last_event_end if last_event_end is not None else start + 1


def _ensure_blank_before(before: Sequence[str], block: list[str]) -> list[str]:
    """The block lines preceded by exactly one blank line unless the
    insertion point is at the very start or the previous line is blank."""
    if before and before[-1].strip():
        return [""] + block + [""]
    return block + [""]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Add or update the README.md event block for a processed Event "
            "(idempotent); used by the results-generation CI workflow."
        )
    )
    parser.add_argument("--season", required=True, help='eg. "2026-27"')
    parser.add_argument("--event", required=True, help='eg. "2"')
    parser.add_argument("--readme", default="README.md")
    parser.add_argument("--meta", help="meta.json path (default: results/provisional/<season>/<event>/meta.json)")
    parser.add_argument("--data-dir", help="event data dir (default: data/<season>/<event>)")
    parser.add_argument(
        "--processed-at",
        help='the cut-off stamp to write (default: now, UTC) — eg. "10pm, 3rd November"',
    )
    args = parser.parse_args(argv)

    meta = args.meta or f"results/provisional/{args.season}/{args.event}/meta.json"
    data_dir = args.data_dir or f"data/{args.season}/{args.event}"
    processed_at = args.processed_at or format_stamp(
        datetime.datetime.now(datetime.timezone.utc)
    )
    readme = Path(args.readme)

    try:
        attendance = load_attendance(meta)
        meta_date = load_event_date(data_dir)
        event_date = format_event_date(meta_date)
        new_text, changed = update_readme(
            readme.read_text(encoding="utf-8"),
            season=args.season,
            event=args.event,
            attendance=attendance,
            event_date=event_date,
            processed_at=processed_at,
        )
    except (ReadmeBlockError, OSError) as exc:
        logging.error("%s", exc)
        return 1

    if changed:
        readme.write_text(new_text, encoding="utf-8")
    logging.info(
        "README event block for %s event %s: %s",
        args.season,
        args.event,
        "updated" if changed else "already up to date",
    )

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"changed={'true' if changed else 'false'}\n")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
