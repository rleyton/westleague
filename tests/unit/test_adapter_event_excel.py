"""
Unit tests for tools/src/adapter_event_excel.py

Test cases are ported from tests/unit/test_adapter_sheets.py (the Google
Sheets adapter this module replaces), with additional cases covering the
Excel-specific behaviour: typed cell values (times, dates, numbers) and
number-format-driven rendering.

Unlike the old adapter's tests, these build real in-memory openpyxl
workbooks rather than mocking cell objects, so the tests exercise the same
cell-access code the pipeline uses.
"""
import datetime
import logging
from unittest.mock import MagicMock

import pytest
from openpyxl import Workbook

from tools.src.adapter_event_excel import (
    get_volunteer_roles,
    load_event_workbook,
    load_result_finishers,
    load_result_meta,
    load_result_times,
    load_results,
    load_volunteers,
    normalise_cell,
)


def make_sheet(title="Race"):
    """Create a new in-memory workbook and return its active worksheet."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    return sheet


def volunteers_sheet(rows):
    """Build a volunteers worksheet from a list of row value lists."""
    sheet = make_sheet("Volunteers")
    for rowIndex, row in enumerate(rows, start=1):
        for columnIndex, value in enumerate(row, start=1):
            sheet.cell(row=rowIndex, column=columnIndex).value = value
    return sheet


def meta_sheet(metaRows):
    """Build a worksheet with key/value metadata in columns A/B from row 1."""
    sheet = make_sheet()
    for rowIndex, (key, value) in enumerate(metaRows, start=1):
        sheet.cell(row=rowIndex, column=1).value = key
        sheet.cell(row=rowIndex, column=2).value = value
    return sheet


def race_sheet(event="U11 Boys", implicitGender="M", times=None, places=None):
    """Build a race worksheet: meta from row 1, times in column D and
    team/gender in columns G/H from row 11 (the pipeline layout)."""
    sheet = make_sheet(event)
    metaRows = [("Event", event), ("Implicit Gender?", implicitGender)]
    for rowIndex, (key, value) in enumerate(metaRows, start=1):
        sheet.cell(row=rowIndex, column=1).value = key
        sheet.cell(row=rowIndex, column=2).value = value
    for offset, value in enumerate(times or []):
        cell = sheet.cell(row=11 + offset, column=4)
        cell.value = value
        if isinstance(value, datetime.time):
            cell.number_format = "h:mm:ss"
    for offset, (team, gender) in enumerate(places or []):
        sheet.cell(row=11 + offset, column=7).value = team
        sheet.cell(row=11 + offset, column=8).value = gender
    return sheet


class TestGetVolunteerRoles:
    """Tests for get_volunteer_roles function (ported verbatim from the
    Google Sheets adapter's tests)"""

    def test_joins_roles_with_semicolon(self):
        """Should join non-empty roles with semicolon"""
        row = ["John Doe", "Timekeeper", "Marshal", ""]

        result = get_volunteer_roles(row)

        assert result == "Timekeeper;Marshal"

    def test_filters_empty_roles(self):
        """Should filter out empty string roles"""
        row = ["Jane Smith", "Registration", "", "Setup", ""]

        result = get_volunteer_roles(row)

        assert result == "Registration;Setup"

    def test_returns_default_for_none_row(self):
        """Should return 'Volunteer' when row is None"""
        result = get_volunteer_roles(None)

        assert result == "Volunteer"

    def test_handles_single_role(self):
        """Should handle single role correctly"""
        row = ["Bob", "Timekeeper"]

        result = get_volunteer_roles(row)

        assert result == "Timekeeper"

    def test_handles_name_only(self):
        """Should handle row with only name (no roles)"""
        row = ["Alice"]

        result = get_volunteer_roles(row)

        assert result == ""


class TestLoadVolunteers:
    """Tests for load_volunteers function"""

    def test_returns_none_when_sheets_is_none(self):
        """Should return None when sheets is None"""
        result = load_volunteers(None)

        assert result is None

    def test_loads_volunteers_from_sheets(self):
        """Should load volunteers from multiple sheets"""
        sheet1 = volunteers_sheet(
            [
                ["Name", "Role1", "Role2"],
                ["John Doe", "Timekeeper", ""],
                ["Jane Smith", "Marshal", "Setup"],
            ]
        )
        sheet2 = volunteers_sheet(
            [
                ["Name", "Role1"],
                ["Bob Jones", "Registration"],
            ]
        )

        result = load_volunteers([sheet1, sheet2])

        assert "John Doe" in result
        assert "Jane Smith" in result
        assert "Bob Jones" in result

    def test_skips_header_row(self):
        """Should skip rows where first column is 'Name'"""
        sheet = volunteers_sheet(
            [
                ["Name", "Role"],
                ["Alice", "Timekeeper"],
            ]
        )

        result = load_volunteers([sheet])

        assert "Name" not in result
        assert "Alice" in result

    def test_combines_roles_correctly(self):
        """Should combine roles using get_volunteer_roles"""
        sheet = volunteers_sheet(
            [
                ["Name", "Role1", "Role2"],
                ["John", "Time", "Marshal"],
            ]
        )

        result = load_volunteers([sheet])

        assert result["John"] == "Time;Marshal"

    def test_handles_empty_sheets_list(self):
        """Should handle empty sheets list"""
        result = load_volunteers([])

        assert result == {}

    def test_keeps_blank_name_rows(self):
        """Should keep blank rows as empty-name keys, matching the old
        pipeline's volunteers.csv output (a row with an empty name and no
        roles)"""
        sheet = volunteers_sheet(
            [
                ["Name", "Role"],
                ["John", "Timekeeper"],
                [None, None],
                ["Alice", "Marshal"],
            ]
        )

        result = load_volunteers([sheet])

        assert result == {
            "John": "Timekeeper",
            "": "",
            "Alice": "Marshal",
        }

    def test_name_only_row_gets_empty_roles(self):
        """Should map a row with only a name to an empty role string"""
        sheet = volunteers_sheet(
            [
                ["Name", "Role"],
                ["Alice"],
            ]
        )

        result = load_volunteers([sheet])

        assert result["Alice"] == ""

    def test_normalises_non_string_cells(self):
        """Should normalise numeric/empty cells to strings before mapping"""
        sheet = volunteers_sheet(
            [
                ["Name", "Role"],
                [12, "Timekeeper"],
                [None, None],
            ]
        )

        result = load_volunteers([sheet])

        assert result["12"] == "Timekeeper"
        assert result[""] == ""

    def test_skips_rows_that_yield_no_values(self):
        """Should skip empty rows defensively (the old pipeline would have
        raised IndexError on such a row)"""
        sheet = MagicMock()
        sheet.iter_rows.return_value = [(), ["Alice", "Timekeeper"]]

        result = load_volunteers([sheet])

        assert result == {"Alice": "Timekeeper"}


class TestLoadResultMeta:
    """Tests for load_result_meta function"""

    def test_returns_none_when_sheet_is_none(self):
        """Should return None when sheet is None"""
        result = load_result_meta(None)

        assert result is None

    def test_loads_metadata_from_sheet(self):
        """Should load metadata key-value pairs from the sheet"""
        sheet = meta_sheet(
            [
                ("Event", "U11 Boys"),
                ("Distance", 1200),
                ("Date", datetime.date(2026, 1, 17)),
                ("Implicit Gender?", "M"),
            ]
        )

        result = load_result_meta(sheet)

        assert result == {
            "Event": "U11 Boys",
            "Distance": "1200",
            "Date": "2026-01-17",
            "Implicit Gender?": "M",
        }

    def test_stops_at_empty_key(self):
        """Should stop loading when encountering an empty key"""
        sheet = meta_sheet(
            [
                ("Event", "U11 Boys"),
                ("Distance", 1200),
                ("", "should not load"),
                ("Extra", "should not load"),
            ]
        )

        result = load_result_meta(sheet)

        assert "Event" in result
        assert "Distance" in result
        assert "Extra" not in result

    def test_respects_max_row_limit(self):
        """Should not read beyond META_MAX_ROW (9) rows"""
        sheet = meta_sheet(
            [(f"key{i}", f"val{i}") for i in range(1, 11)]
        )

        result = load_result_meta(sheet)

        assert len(result) == 9
        assert "key10" not in result

    def test_returns_empty_dict_for_blank_sheet(self):
        """Should return an empty dict when the sheet has no keys"""
        result = load_result_meta(make_sheet())

        assert result == {}

    def test_normalises_whole_number_floats(self):
        """Should render whole-number floats without a decimal point"""
        sheet = meta_sheet([("Distance", 3200.0)])

        result = load_result_meta(sheet)

        assert result["Distance"] == "3200"

    def test_normalises_start_time_cell(self):
        """Should render a time-formatted Start time cell per its number
        format (h:mm has no seconds)"""
        sheet = meta_sheet([("Start time", datetime.time(11, 45))])
        sheet.cell(row=1, column=2).number_format = "h:mm"

        result = load_result_meta(sheet)

        assert result["Start time"] == "11:45"

    def test_normalises_midnight_datetime_to_date(self):
        """Should render a midnight datetime with no number format as a
        date-only ISO string (the fallback)"""
        sheet = meta_sheet(
            [("Date", datetime.datetime(2026, 1, 17, 0, 0))]
        )

        result = load_result_meta(sheet)

        assert result["Date"] == "2026-01-17"

    def test_normalises_non_midnight_datetime_with_time(self):
        """Should render a datetime with a time component as
        'YYYY-MM-DD HH:MM:SS' (no number format -> seconds included)"""
        sheet = meta_sheet(
            [("Start time", datetime.datetime(2026, 1, 17, 11, 45))]
        )

        result = load_result_meta(sheet)

        assert result["Start time"] == "2026-01-17 11:45:00"

    def test_normalises_date_cell_with_day_first_format(self):
        """Should render a Date meta cell with the league's day-first number
        format (D/M/YYYY) as D/M/YYYY, matching the pre-migration CSVs"""
        sheet = meta_sheet([("Date", datetime.datetime(2026, 10, 31, 0, 0))])
        sheet.cell(row=1, column=2).number_format = "D/M/YYYY"

        result = load_result_meta(sheet)

        assert result["Date"] == "31/10/2026"


class TestLoadResultTimes:
    """Tests for load_result_times function"""

    def test_returns_none_when_sheet_is_none(self):
        """Should return None when sheet is None"""
        result = load_result_times(None)

        assert result is None

    def test_loads_times_from_column_d(self):
        """Should load times from column D starting at row 11"""
        sheet = race_sheet(times=["0:04:08", "0:04:09", "0:04:10"])

        result = load_result_times(sheet)

        assert result == ["0:04:08", "0:04:09", "0:04:10"]

    def test_stops_after_more_than_10_empty_values(self):
        """Should stop once more than 10 empty cells have been seen"""
        sheet = race_sheet(times=["0:04:08", "0:04:09", "0:04:10"])
        # create 12 empty cells below the times to extend the used range
        for rowIndex in range(14, 26):
            sheet.cell(row=rowIndex, column=4)

        result = load_result_times(sheet)

        assert result == ["0:04:08", "0:04:09", "0:04:10"]

    def test_formats_time_cells_with_seconds_format(self):
        """Should render a time cell whose number format includes seconds
        as H:MM:SS"""
        sheet = race_sheet(times=[datetime.time(0, 4, 8)])

        result = load_result_times(sheet)

        assert result == ["0:04:08"]

    def test_formats_timedelta_cells_as_h_mm_ss(self):
        """Should render [h]:mm:ss duration cells as H:MM:SS — the real
        workbook stores race times as timedeltas, not time objects"""
        sheet = race_sheet(
            times=[datetime.timedelta(hours=1, minutes=2, seconds=3)]
        )
        sheet.cell(row=11, column=4).number_format = "[h]:mm:ss"

        result = load_result_times(sheet)

        assert result == ["1:02:03"]

    def test_formats_zero_second_times(self):
        """Should keep seconds in the output for exact-minute times"""
        sheet = race_sheet(times=[datetime.time(0, 5, 0)])

        result = load_result_times(sheet)

        assert result == ["0:05:00"]

    def test_text_times_pass_through_unchanged(self):
        """Should pass text time values through unchanged"""
        sheet = race_sheet(times=["0:04:30"])

        result = load_result_times(sheet)

        assert result == ["0:04:30"]

    def test_returns_empty_list_for_sheet_without_times(self):
        """Should return an empty list when column D has no values"""
        sheet = meta_sheet([("Event", "U11 Boys")])

        result = load_result_times(sheet)

        assert result == []


class TestLoadResultFinishers:
    """Tests for load_result_finishers function"""

    def test_returns_none_when_sheet_is_none(self):
        """Should return None when sheet is None"""
        result = load_result_finishers(None, "M")

        assert result is None

    def test_loads_team_and_gender_pairs(self):
        """Should load team-gender pairs from columns G/H"""
        sheet = race_sheet(places=[("37", "M"), ("8", "F"), ("7", "M")])

        result = load_result_finishers(sheet, None)

        assert result == ["37M", "8F", "7M"]

    def test_uses_implicit_gender_when_gender_empty(self):
        """Should use implicit gender when the gender cell is empty"""
        sheet = race_sheet(places=[("5", ""), ("6", "M")])

        result = load_result_finishers(sheet, implicitGender="F")

        assert result == ["5F", "6M"]

    def test_stops_at_empty_team(self):
        """Should stop when the team cell is empty"""
        sheet = race_sheet(places=[("1", "M"), (None, None), ("3", "M")])

        result = load_result_finishers(sheet, None)

        assert result == ["1M"]

    def test_normalises_numeric_club_codes(self):
        """Should render numeric club codes without a decimal point"""
        sheet = race_sheet(places=[(10, "F"), (37.0, "M")])

        result = load_result_finishers(sheet, None)

        assert result == ["10F", "37M"]

    def test_truncates_full_gender_words(self):
        """Should truncate MALE/FEMALE to M/F, matching the Google Sheets
        adapter's 'fix full gender' behaviour (commit ac6740b)"""
        sheet = race_sheet(places=[("9", "MALE"), ("7", "FEMALE"), ("40", "M")])

        result = load_result_finishers(sheet, None)

        assert result == ["9M", "7F", "40M"]

    def test_returns_empty_list_for_sheet_without_finishers(self):
        """Should return an empty list when columns G/H have no values"""
        sheet = meta_sheet([("Event", "U11 Boys")])

        result = load_result_finishers(sheet, "M")

        assert result == []


class TestNormaliseCell:
    """Tests for normalise_cell function (Excel-specific)"""

    def test_none_becomes_empty_string(self):
        """Should render None as an empty string"""
        assert normalise_cell(None) == ""

    def test_text_passes_through(self):
        """Should return text values unchanged"""
        assert normalise_cell("0:04:08") == "0:04:08"

    def test_time_with_seconds_format(self):
        """Should render time cells with seconds in the format as H:MM:SS"""
        assert normalise_cell(datetime.time(0, 4, 8), "h:mm:ss") == "0:04:08"

    def test_time_without_seconds_format(self):
        """Should render time cells without seconds in the format as H:MM"""
        assert normalise_cell(datetime.time(11, 45), "h:mm") == "11:45"

    def test_time_format_check_is_case_insensitive(self):
        """Should detect seconds in upper-case format codes too"""
        assert normalise_cell(datetime.time(0, 4, 8), "H:MM:SS") == "0:04:08"

    def test_time_with_no_format_info_includes_seconds(self):
        """Should default to including seconds when no format is given"""
        assert normalise_cell(datetime.time(0, 4, 8)) == "0:04:08"

    def test_int(self):
        """Should render ints as strings"""
        assert normalise_cell(1200) == "1200"

    def test_whole_number_float(self):
        """Should render whole-number floats without a decimal point"""
        assert normalise_cell(1200.0) == "1200"

    def test_fractional_float(self):
        """Should keep the decimal point for fractional floats"""
        assert normalise_cell(4.5) == "4.5"

    def test_date_is_iso(self):
        """Should render a date with no number format as ISO (the fallback)"""
        assert normalise_cell(datetime.date(2026, 1, 17)) == "2026-01-17"

    def test_midnight_datetime_is_date_only(self):
        """Should render a midnight datetime with no number format as a
        date-only ISO string"""
        assert (
            normalise_cell(datetime.datetime(2026, 1, 17, 0, 0))
            == "2026-01-17"
        )

    def test_date_day_first_format(self):
        """Should render a date with the league's day-first number format
        (D/M/YYYY) as D/M/YYYY, e.g. the event Date meta value"""
        assert normalise_cell(datetime.date(2026, 10, 31), "D/M/YYYY") == "31/10/2026"

    def test_midnight_datetime_day_first_format(self):
        """Should render a midnight datetime with a day-first format as
        D/M/YYYY (the format the event workbooks use)"""
        assert (
            normalise_cell(datetime.datetime(2026, 10, 31, 0, 0), "D/M/YYYY")
            == "31/10/2026"
        )

    def test_date_padded_day_first_format(self):
        """Should zero-pad day and month when the format uses doubled tokens
        (DD/MM/YYYY)"""
        assert (
            normalise_cell(datetime.date(2026, 10, 5), "DD/MM/YYYY") == "05/10/2026"
        )

    def test_date_unrecognised_format_falls_back_to_iso(self):
        """Should fall back to ISO for unrecognised number formats such as
        General"""
        assert (
            normalise_cell(datetime.date(2026, 10, 31), "General") == "2026-10-31"
        )

    def test_datetime_with_time_component(self):
        """Should render a datetime with a time component as date and time"""
        assert (
            normalise_cell(datetime.datetime(2026, 1, 17, 11, 45))
            == "2026-01-17 11:45:00"
        )

    def test_timedelta(self):
        """Should render timedeltas as H:MM:SS"""
        assert (
            normalise_cell(datetime.timedelta(minutes=4, seconds=8))
            == "0:04:08"
        )

    def test_bool(self):
        """Should render bools as strings"""
        assert normalise_cell(True) == "True"

    def test_unknown_types_stringify(self):
        """Should fall back to str() for unexpected cell types"""

        class Exotic:
            def __str__(self):
                return "exotic"

        assert normalise_cell(Exotic()) == "exotic"


class TestLoadResults:
    """Tests for load_results function"""

    def test_returns_none_when_sheets_is_none(self):
        """Should return None when sheets is None"""
        result = load_results(None)

        assert result is None

    def test_loads_results_from_sheets(self):
        """Should load results from multiple sheets, keyed by Event"""
        sheet1 = race_sheet(
            event="U11 Boys",
            implicitGender="M",
            times=[datetime.time(0, 4, 8)],
            places=[("37", "M")],
        )
        sheet2 = race_sheet(
            event="U11 Girls",
            implicitGender="F",
            times=["0:05:01"],
            places=[("8", "F")],
        )

        result = load_results([sheet1, sheet2])

        assert sorted(result.keys()) == ["U11 Boys", "U11 Girls"]
        (meta, times, team) = result["U11 Boys"]
        assert meta["Event"] == "U11 Boys"
        assert times == ["0:04:08"]
        assert team == ["37M"]

    def test_handles_keyerror_gracefully(self, caplog):
        """Should log and skip a sheet missing required metadata, continuing
        with the rest"""
        valid = race_sheet(event="U11 Boys")
        partial = meta_sheet([("Event", "Partial Race")])  # no Implicit Gender?
        partial.title = "Partial Race"

        with caplog.at_level(logging.ERROR):
            result = load_results([valid, partial])

        assert "U11 Boys" in result
        assert "Partial Race" not in result
        assert "Error processing sheet Partial Race" in caplog.text

    def test_handles_empty_sheets_list(self):
        """Should handle empty sheets list"""
        result = load_results([])

        assert result == {}


class TestLoadEventWorkbook:
    """Tests for load_event_workbook function (Excel-specific)"""

    def test_opens_workbook_from_path(self, tmp_path):
        """Should open a saved workbook and its worksheets"""
        workbookPath = tmp_path / "event.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "U11 Boys"
        sheet["A1"] = "Event"
        sheet["B1"] = "U11 Boys"
        workbook.save(workbookPath)

        workbook = load_event_workbook(str(workbookPath))

        assert "U11 Boys" in workbook.sheetnames
        assert load_result_meta(workbook["U11 Boys"])["Event"] == "U11 Boys"

    def test_raises_for_missing_file(self, tmp_path):
        """Should raise FileNotFoundError for a missing workbook"""
        missingPath = tmp_path / "does-not-exist.xlsx"

        with pytest.raises(FileNotFoundError):
            load_event_workbook(str(missingPath))