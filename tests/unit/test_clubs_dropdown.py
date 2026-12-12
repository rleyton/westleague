"""Tests for tools/src/clubs_dropdown.py — the submission-form picklist generator."""

import pytest

from tools.src import clubs_dropdown as cd

CLUBS_CSV = """Number,Club name,Website,Aliases
3,Bellahouston RR,https://example.org/3,bellahouston road runners
4,Inverclyde AC,https://example.org/4,
58,Queen's Park AC,https://example.org/58,
"""


@pytest.fixture
def clubs_file(tmp_path):
    path = tmp_path / "clubs.csv"
    path.write_text(CLUBS_CSV, encoding="utf-8")
    return path


def test_load_clubs_reads_number_and_name(clubs_file):
    assert cd.load_clubs(clubs_file) == [
        ("3", "Bellahouston RR"),
        ("4", "Inverclyde AC"),
        ("58", "Queen's Park AC"),
    ]


def test_build_item_list_uses_number_dash_name_and_appends_other():
    clubs = [("3", "Bellahouston RR"), ("58", "Queen's Park AC")]
    assert cd.build_item_list(clubs) == "3 - Bellahouston RR,58 - Queen's Park AC,Other - not listed"


def test_apostrophes_are_allowed():
    cd.validate_clubs([("58", "Queen's Park AC")])


@pytest.mark.parametrize("name", ["A,B", "A|B", "A/B"])
def test_forbidden_characters_rejected(name):
    with pytest.raises(cd.ClubsDropdownError):
        cd.validate_clubs([("1", name)])


def test_duplicate_numbers_rejected():
    with pytest.raises(cd.ClubsDropdownError):
        cd.validate_clubs([("1", "A"), ("1", "B")])


def test_non_numeric_number_rejected():
    with pytest.raises(cd.ClubsDropdownError):
        cd.validate_clubs([("one", "A")])


def test_empty_name_rejected():
    with pytest.raises(cd.ClubsDropdownError):
        cd.validate_clubs([("1", "")])


def test_main_default_prints_items(clubs_file, capsys):
    assert cd.main(["--clubs", str(clubs_file)]) == 0
    out = capsys.readouterr().out.strip()
    assert out.startswith("3 - Bellahouston RR,4 - Inverclyde AC,58 - Queen's Park AC")
    assert out.endswith("Other - not listed")


def test_main_check_ok(clubs_file, capsys):
    assert cd.main(["--clubs", str(clubs_file), "--check"]) == 0
    out = capsys.readouterr().out
    assert "3 clubs" in out
    assert "4 dropdown items" in out


def test_main_attribute_fragment(clubs_file, capsys):
    assert cd.main(["--clubs", str(clubs_file), "--attribute"]) == 0
    out = capsys.readouterr().out.strip()
    assert out.startswith('userdata="true" userdatalabel="Club (number - name)|t:dropdown|r:1|l:')
    assert out.endswith('"')
    assert "58 - Queen's Park AC" in out


def test_main_invalid_file_errors(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("Number,Club name,Website,Aliases\n1,A/B,https://x,\n", encoding="utf-8")
    assert cd.main(["--clubs", str(bad)]) == 2
    assert "forbidden" in capsys.readouterr().err
