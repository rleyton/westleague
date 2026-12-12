"""
Unit tests for tools/src/readme_block.py — idempotent rendering and updating
of the README.md `#### Event #N` block by the results-generation CI workflow.
"""

import datetime
import json

import pytest

from tools.src.readme_block import (
    ReadmeBlockError,
    find_event_block,
    find_season_section,
    format_event_date,
    format_stamp,
    load_attendance,
    load_event_date,
    main,
    ordinal,
    update_readme,
)

README_FIXTURE = """# Results

## Provisional results

### 2026-27

#### Event #1

* [Event #1, Brediland Park, Foxbar, Paisley](https://results.westleague.org.uk/results/provisional/2026-27/1/html/): Saturday, 31st October 2026
  * Processed all team submissions that have been received by: **10pm, 3rd November**
    * U12 Boys results issue fixed.
    * U16 place recording transcription issue fixed.
  * [See list of teams missing](./results/provisional/2026-27/1/missingTeamSubmissions.csv) as of that time
  * Hosted by [Kilbarchan AAC](https://kilbarchanaac.org.uk/)
  * [Attendance: 358](./results/provisional/2026-27/1/meta.json)
  * [Thanks to the volunteers](./results/provisional/2026-27/1/markdown/volunteers.md)
  * Data variations: [CSV](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/1), [markdown](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/1/markdown/)

#### Event #2 (Future event)

* See [2026/27 Event #2: Calderglen Park](https://westleague.org.uk/events/2026-27-event-2/) on westleague.org.uk
* Provisionally 9th January 2027, Calderglen Park, East Kilbride: Calderglen Harriers

### Processing notes

- Results typically processed on the **SUNDAY** following the event

## Previous seasons
"""

COMMON = {
    "season": "2026-27",
    "processed_at": "10pm, 11th January",
}


def _update(text, event, attendance=412, date="09/01/2027"):
    return update_readme(
        text,
        event=event,
        attendance=attendance,
        event_date=format_event_date(date),
        **COMMON,
    )


class TestOrdinal:
    def test_suffixes(self):
        assert [ordinal(n) for n in (1, 2, 3, 4)] == ["1st", "2nd", "3rd", "4th"]
        assert [ordinal(n) for n in (11, 12, 13)] == ["11th", "12th", "13th"]
        assert [ordinal(n) for n in (21, 22, 23, 31)] == ["21st", "22nd", "23rd", "31st"]


class TestDateFormatting:
    def test_event_date(self):
        assert format_event_date("31/10/2026") == "Saturday, 31st October 2026"
        assert format_event_date("09/01/2027") == "Saturday, 9th January 2027"

    def test_event_date_rejects_rubbish(self):
        with pytest.raises(ReadmeBlockError, match="unrecognised"):
            format_event_date("2027-01-09")

    def test_stamp(self):
        moment = datetime.datetime(2027, 1, 11, 22, 30, tzinfo=datetime.timezone.utc)
        assert format_stamp(moment) == "10pm, 11th January"
        midnight = datetime.datetime(2027, 1, 12, 0, 5)
        assert format_stamp(midnight) == "12am, 12th January"


class TestFinders:
    def test_season_section(self):
        lines = README_FIXTURE.splitlines()
        start, end = find_season_section(lines, "2026-27")
        assert lines[start] == "### 2026-27"
        assert lines[end] == "### Processing notes"

    def test_missing_season(self):
        with pytest.raises(ReadmeBlockError, match="### 2099-00"):
            find_season_section(README_FIXTURE.splitlines(), "2099-00")

    def test_event_block(self):
        lines = README_FIXTURE.splitlines()
        section = find_season_section(lines, "2026-27")
        block = find_event_block(lines, "2", section)
        assert block is not None
        start, _end = block
        assert lines[start] == "#### Event #2 (Future event)"

    def test_event_block_absent(self):
        lines = README_FIXTURE.splitlines()
        section = find_season_section(lines, "2026-27")
        assert find_event_block(lines, "3", section) is None


class TestConversion:
    """A (Future event) block converts in place, carrying its wording."""

    def test_future_block_becomes_processed(self):
        new_text, changed = _update(README_FIXTURE, event="2")
        assert changed
        section = new_text.split("### 2026-27")[1]
        block = section.split("#### Event #2")[1].split("### Processing notes")[0]
        assert "(Future event)" not in block
        # Carried venue/town/host from the provisional line; meta-provided date
        assert "#### Event #2\n\n* [Event #2, Calderglen Park, East Kilbride](https://results.westleague.org.uk/results/provisional/2026-27/2/html/): Saturday, 9th January 2027" in new_text
        assert "* Hosted by Calderglen Harriers" in block
        assert "**10pm, 11th January**" in block
        assert "[Attendance: 412](./results/provisional/2026-27/2/meta.json)" in block
        assert "./results/provisional/2026-27/2/missingTeamSubmissions.csv" in block
        assert "./results/provisional/2026-27/2/markdown/volunteers.md" in block
        assert "tree/main/results/provisional/2026-27/2)" in block

    def test_future_reference_link_is_consumed(self):
        new_text, _ = _update(README_FIXTURE, event="2")
        assert "2026-27-event-2" not in new_text.split("### 2026-27")[1]

    def test_event_1_block_untouched(self):
        new_text, _ = _update(README_FIXTURE, event="2")
        event_1 = new_text.split("#### Event #1")[1].split("#### Event #2")[0]
        original_1 = README_FIXTURE.split("#### Event #1")[1].split("#### Event #2")[0]
        assert event_1 == original_1


class TestUpdate:
    """An already-processed block updates its mechanical lines only."""

    def test_owner_prose_and_title_carried_verbatim(self):
        new_text, changed = _update(README_FIXTURE, event="1", attendance=400, date="31/10/2026")
        assert changed
        block = new_text.split("#### Event #1")[1].split("#### Event #2")[0]
        # Title preserved verbatim (owner may have improved wording)
        assert "* [Event #1, Brediland Park, Foxbar, Paisley](https://results.westleague.org.uk/results/provisional/2026-27/1/html/): Saturday, 31st October 2026" in block
        # Owner fix notes preserved
        assert "    * U12 Boys results issue fixed." in block
        assert "    * U16 place recording transcription issue fixed." in block
        # Linked host line carried unchanged
        assert "  * Hosted by [Kilbarchan AAC](https://kilbarchanaac.org.uk/)" in block
        # Mechanical fields updated
        assert "[Attendance: 400]" in block
        assert "**10pm, 11th January**" in block
        assert "**10pm, 3rd November**" not in block


class TestIdempotency:
    def test_second_run_is_byte_identical(self):
        once, changed_once = _update(README_FIXTURE, event="2")
        twice, changed_twice = _update(once, event="2")
        assert changed_once
        assert not changed_twice
        assert once == twice

    def test_neighbouring_blocks_not_clobbered(self):
        new_text, _ = _update(README_FIXTURE, event="1")
        assert "#### Event #2 (Future event)" in new_text
        assert "### Processing notes" in new_text
        assert "## Previous seasons" in new_text


class TestInsertion:
    def test_missing_event_block_appends_after_last_event_block(self):
        new_text, _ = _update(README_FIXTURE, event="3")
        section = new_text.split("### 2026-27")[1]
        assert section.index("#### Event #2 (Future event)") < section.index("#### Event #3\n")
        assert section.index("#### Event #3\n") < section.index("### Processing notes")
        # Nothing to carry: minimal title, no host line
        block = section.split("#### Event #3")[1].split("### Processing notes")[0]
        assert "* [Event #3](https://results.westleague.org.uk/results/provisional/2026-27/3/html/): Saturday, 9th January 2027" in block
        assert "Hosted by" not in block


class TestLayoutNormalisation:
    """Layouts the main fixture does not exercise: surplus blank lines are
    collapsed on update, and separators are created on insertion."""

    def test_surplus_blank_after_block_collapses_to_one(self):
        sloppy = README_FIXTURE.replace(
            "markdown/)\n\n#### Event #2", "markdown/)\n\n\n#### Event #2"
        )
        assert "\n\n\n#### Event #2" in sloppy  # fixture precondition
        new_text, _ = _update(sloppy, event="1")
        assert "\n\n\n" not in new_text
        assert "markdown/)\n\n#### Event #2" in new_text

    def test_insert_after_block_with_no_trailing_blank(self):
        tight = README_FIXTURE.replace(
            "Calderglen Harriers\n\n### Processing notes",
            "Calderglen Harriers\n### Processing notes",
        )
        assert tight != README_FIXTURE  # fixture precondition
        new_text, _ = _update(tight, event="3")
        assert "Calderglen Harriers\n\n#### Event #3\n\n" in new_text

    def test_insert_into_season_section_without_event_blocks(self):
        text = (
            "# Results\n\n## Provisional results\n\n### 2027-28\n\n"
            "### Processing notes\n\n- notes\n"
        )
        new_text, changed = update_readme(
            text,
            season="2027-28",
            event="1",
            attendance=412,
            event_date=format_event_date("09/01/2027"),
            processed_at="10pm, 11th January",
        )
        assert changed
        assert new_text.startswith(
            "# Results\n\n## Provisional results\n\n### 2027-28\n\n#### Event #1\n\n"
            "* [Event #1](https://results.westleague.org.uk/results/provisional/2027-28/1/html/): Saturday, 9th January 2027"
        )
        assert "\n\n### Processing notes" in new_text


class TestLoaders:
    def test_attendance(self, tmp_path):
        meta = tmp_path / "meta.json"
        meta.write_text(json.dumps({"attendance": {"total": 358}}), encoding="utf-8")
        assert load_attendance(meta) == 358

    def test_attendance_missing(self, tmp_path):
        meta = tmp_path / "meta.json"
        meta.write_text(json.dumps({"attendance": {}}), encoding="utf-8")
        with pytest.raises(ReadmeBlockError, match="attendance.total"):
            load_attendance(meta)

    def test_attendance_file_missing(self, tmp_path):
        with pytest.raises(ReadmeBlockError, match="not found"):
            load_attendance(tmp_path / "meta.json")

    def test_event_date_from_meta_csv(self, tmp_path):
        (tmp_path / "U14_Girls.meta.csv").write_text(",meta\nDate,13/02/2027\n", encoding="utf-8")
        (tmp_path / "U12_Boys.meta.csv").write_text(",meta\nDate,09/01/2027\n", encoding="utf-8")
        # Sorted glob: U12_Boys first — deterministic regardless of FS order
        assert load_event_date(tmp_path) == "09/01/2027"

    def test_event_date_absent(self, tmp_path):
        (tmp_path / "U12_Boys.meta.csv").write_text(",meta\nEvent,U12 Boys\n", encoding="utf-8")
        with pytest.raises(ReadmeBlockError, match="no Date row"):
            load_event_date(tmp_path)


class TestMain:
    def _meta_files(self, tmp_path):
        meta = tmp_path / "meta.json"
        meta.write_text(json.dumps({"attendance": {"total": 300, "gender": {}}}), encoding="utf-8")
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "U12_Boys.meta.csv").write_text(",meta\nDate,09/01/2027\n", encoding="utf-8")
        return meta, data_dir

    def test_updates_readme_and_reports_changed(self, tmp_path, monkeypatch):
        readme = tmp_path / "README.md"
        readme.write_text(README_FIXTURE, encoding="utf-8")
        meta, data_dir = self._meta_files(tmp_path)
        output = tmp_path / "github_output"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))

        rc = main(
            [
                "--season", "2026-27",
                "--event", "2",
                "--readme", str(readme),
                "--meta", str(meta),
                "--data-dir", str(data_dir),
                "--processed-at", "10pm, 11th January",
            ]
        )
        assert rc == 0
        written = readme.read_text(encoding="utf-8")
        assert "#### Event #2\n\n* [Event #2, Calderglen Park, East Kilbride]" in written
        assert "changed=true" in output.read_text(encoding="utf-8")

    def test_second_run_reports_unchanged(self, tmp_path):
        readme = tmp_path / "README.md"
        readme.write_text(README_FIXTURE, encoding="utf-8")
        meta, data_dir = self._meta_files(tmp_path)
        argv = [
            "--season", "2026-27",
            "--event", "2",
            "--readme", str(readme),
            "--meta", str(meta),
            "--data-dir", str(data_dir),
            "--processed-at", "10pm, 11th January",
        ]
        assert main(argv) == 0
        assert main(argv) == 0
        assert main(argv) == 0  # stays put

    def test_missing_meta_json_fails_loudly(self, tmp_path, caplog):
        readme = tmp_path / "README.md"
        readme.write_text(README_FIXTURE, encoding="utf-8")
        rc = main(
            [
                "--season", "2026-27",
                "--event", "2",
                "--readme", str(readme),
                "--meta", str(tmp_path / "absent.json"),
                "--data-dir", str(tmp_path),
            ]
        )
        assert rc == 1
        assert "not found" in caplog.text
