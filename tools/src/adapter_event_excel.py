"""Excel ingestion adapter for event workbooks.

Replaces the Google Sheets integration (adapter_sheets.py): reads the event
workbook (.xlsx) and produces the same in-memory structures the old pipeline
consumed, so the entry-point script can write identical CSVs.

Expected workbook layout (unchanged from the Google Sheet it replaces):

* One worksheet per race, titled e.g. "U11 Boys", "U20-Senior-Masters Combined".
* Race metadata as key/value pairs in columns A/B, rows 1-9 (META_MAX_ROW);
  reading stops at the first empty key.
* Times in column D from row 11 (RESULT_RECORD_ROW) downwards; scanning stops
  once more than 10 empty cells have been seen.
* Finish order in column G (team/club code) and column H (gender) from row 11;
  an empty gender falls back to the meta "Implicit Gender?" value, and an empty
  team ends the list.
* A volunteers worksheet: names in column A, roles in the following columns.

Cell values are normalised to the string forms the Google Sheets API used to
serve (see normalise_cell):

* Time cells are rendered according to their number format: formats containing
  "s" render H:MM:SS (race times, e.g. "0:04:08"), others render H:MM (e.g.
  the "Start time" meta value "11:45"). Text cells pass through unchanged.
* Whole-number floats render without a decimal point ("1200", not "1200.0").
* Dates render according to their number format: the league's event
  workbooks use a day-first format (D/M/YYYY -> "31/10/2026"); unrecognised
  formats (including "General") fall back to ISO ("2026-01-17").
"""

import datetime
import logging
import pathlib
import re

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.worksheet import Worksheet

from .utils_consts import (
    META_KEY_COL,
    META_VAL_COL,
    META_EVENT,
    META_MAX_ROW,
    META_IMPLICIT_GENDER_KEY,
    RESULT_RECORD_ROW,
    RESULT_TIME_COL,
    RESULT_CLUB_CODE_COL,
    RESULT_GENDER_COL,
)


def _format_includes_seconds(numberFormat: str | None = None):
    """Whether a time number format displays seconds.

    None (no format information available) defaults to including seconds,
    matching the race-time cells the old pipeline served.
    """
    if numberFormat is None:
        return True
    return "s" in numberFormat.lower()


def _format_time(hours, minutes, seconds, includeSeconds):
    if includeSeconds:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{hours}:{minutes:02d}"


def _format_date(value, numberFormat: str | None = None):
    """Render a date according to its Excel number format.

    The Google Sheets API served date cells using the sheet's display format;
    this league's event workbooks use a day-first numeric format, so e.g.
    31 October 2026 renders as "31/10/2026" (D/M/YYYY). Doubled tokens (DD,
    MM) indicate zero-padding and YY a two-digit year. Unrecognised formats
    (including the default "General") fall back to ISO ("2026-10-31").
    """
    fmt = (numberFormat or "").upper()
    fmt = re.sub(r"\[[^\]]*\]", "", fmt).strip()
    match = re.fullmatch(r"(D{1,2})(.)(M{1,2})\2(Y{2,4})", fmt)
    if match:
        dayToken, separator, monthToken, yearToken = match.groups()
        day = f"{value.day:02d}" if dayToken == "DD" else str(value.day)
        month = f"{value.month:02d}" if monthToken == "MM" else str(value.month)
        year = str(value.year) if yearToken == "YYYY" else f"{value.year % 100:02d}"
        return f"{day}{separator}{month}{separator}{year}"
    return value.isoformat()


def normalise_cell(value, numberFormat: str | None = None):
    """Normalise an Excel cell value to the string form gspread used to serve.

    numberFormat is the cell's Excel number format, used to decide how time
    values are rendered (see module docstring).
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, datetime.time):
        return _format_time(
            value.hour,
            value.minute,
            value.second,
            includeSeconds=_format_includes_seconds(numberFormat),
        )
    if isinstance(value, datetime.datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0:
            # Midnight: render as a date only (e.g. event Date meta values).
            return _format_date(value.date(), numberFormat)
        return (
            f"{_format_date(value.date(), numberFormat)} "
            f"{_format_time(value.hour, value.minute, value.second, includeSeconds=_format_includes_seconds(numberFormat))}"
        )
    if isinstance(value, datetime.date):
        return _format_date(value, numberFormat)
    if isinstance(value, datetime.timedelta):
        totalSeconds = int(value.total_seconds())
        return _format_time(
            totalSeconds // 3600,
            (totalSeconds % 3600) // 60,
            totalSeconds % 60,
            includeSeconds=True,
        )
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, int):
        return str(value)
    return str(value)


def get_volunteer_roles(row):
    if row is not None:
        roles = ";".join([x for x in row[1:] if len(x) > 0])
        return roles
    else:
        return "Volunteer"


def load_volunteers(sheets):
    returnVolunteers = None
    if sheets is not None:
        returnVolunteers = {}
        for sheet in sheets:
            for row in sheet.iter_rows(values_only=True):
                if not row:
                    continue
                values = [normalise_cell(value) for value in row]
                if values[0] != "Name":
                    returnVolunteers[values[0]] = get_volunteer_roles(row=values)

    return returnVolunteers


def load_result_meta(sheet: Worksheet | None = None):
    returnMeta = None
    if sheet is not None:
        returnMeta = {}

        for rowNum in range(1, META_MAX_ROW + 1):
            keyCell = sheet.cell(row=rowNum, column=META_KEY_COL)
            key = normalise_cell(keyCell.value)
            if len(key) == 0:
                break
            valueCell = sheet.cell(row=rowNum, column=META_VAL_COL)
            returnMeta[key] = normalise_cell(
                valueCell.value, numberFormat=valueCell.number_format
            )

    return returnMeta


def load_result_times(sheet: Worksheet | None = None):
    returnTimes = None
    if sheet is not None:
        returnTimes = []
        timeColumn = column_index_from_string(RESULT_TIME_COL)
        missingValues = 0
        for rowNum in range(RESULT_RECORD_ROW, sheet.max_row + 1):
            cell = sheet.cell(row=rowNum, column=timeColumn)
            value = normalise_cell(cell.value, numberFormat=cell.number_format)
            if len(value) == 0:
                missingValues += 1
            else:
                returnTimes.append(value)

            if missingValues > 10:
                break

    return returnTimes


def load_result_finishers(sheet: Worksheet | None = None, implicitGender: str | None = None):
    returnTimes = None
    if sheet is not None:
        returnTimes = []
        teamColumn = column_index_from_string(RESULT_CLUB_CODE_COL)
        genderColumn = column_index_from_string(RESULT_GENDER_COL)
        for rowNum in range(RESULT_RECORD_ROW, sheet.max_row + 1):
            team = normalise_cell(sheet.cell(row=rowNum, column=teamColumn).value)
            gender = normalise_cell(sheet.cell(row=rowNum, column=genderColumn).value)
            if len(gender) == 0:
                gender = implicitGender
            elif len(gender) > 1:
                # MALE->M, FEMALE->F, etc (matches the Google Sheets adapter)
                gender = gender[0]
            if len(team) == 0:
                # reached the end
                break
            else:
                returnTimes.append(f"{team}{gender}")
    return returnTimes


def load_results(sheets):
    returnResults = None
    if sheets is not None:
        returnResults = {}
        for sheet in sheets:
            try:
                raceMeta = load_result_meta(sheet)
                times = load_result_times(sheet)
                team = load_result_finishers(
                    sheet=sheet, implicitGender=raceMeta[META_IMPLICIT_GENDER_KEY]
                )
                race = (raceMeta, times, team)
                returnResults[raceMeta[META_EVENT]] = race
            except KeyError as e:
                logging.error(f"Error processing sheet {sheet.title}: {e}")

    return returnResults


def load_event_workbook(path):
    """Open the event workbook (.xlsx) and return the openpyxl Workbook.

    Formula cells resolve to their cached values (data_only=True), matching
    what the Google Sheets API used to serve. Raises FileNotFoundError if the
    workbook does not exist.
    """
    if not pathlib.Path(path).is_file():
        raise FileNotFoundError(f"Event workbook not found: {path}")
    return load_workbook(path, data_only=True)