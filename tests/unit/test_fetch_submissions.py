"""Tests for tools/src/fetch_submissions.py — the fetch-and-stage tool."""

import json
import subprocess
from pathlib import Path

import pytest

from tools.src import fetch_submissions as fs


CLUBS_CSV = """Number,Club name,Website,Aliases
3,Bellahouston RR,https://www.bellahoustonroadrunners.co.uk/,bellahouston road runners|bella road runners
4,Inverclyde AC,https://www.inverclydeac.org.uk/,
7,Giffnock North AC,https://www.giffnocknorth.co.uk/,
9,Garscube Harriers,https://www.garscubeharriers.org.uk/,
17,Calderglen Harriers,https://example.org/17,
33,Irvine RC,https://example.org/33,irvine running club
36,Larkhall YMCA,https://larkhallymcaharriers.org,
48,Springburn Harriers,https://www.springburnharriers.co.uk/,
53,Troon Tortoises,https://example.org/53,
"""


def _club_upload(uploadid="abc123", uploadtime=1_800_000_000, filename="SomeClub.xlsx",
                 club_name="", email=""):
    return fs.Upload(uploadid=uploadid, uploadtime=uploadtime,
                     filename=filename, club_name=club_name, email=email)


@pytest.fixture
def clubs(tmp_path):
    path = tmp_path / "clubs.csv"
    path.write_text(CLUBS_CSV, encoding="utf-8")
    return fs.load_clubs(path)


@pytest.fixture
def ledger_path(tmp_path):
    return tmp_path / "ledger.json"


# ---------------------------------------------------------------- matching

class TestMatching:
    def test_exact_club_name_wins(self, clubs):
        m = fs.match_club(_club_upload(club_name="Calderglen Harriers"), clubs, {})
        assert m.club_number == 17
        assert m.score >= 0.95

    def test_substring_query_matches(self, clubs):
        m = fs.match_club(_club_upload(club_name="Garscube"), clubs, {})
        assert m.club_number == 9

    def test_club_name_is_prefix_of_query(self, clubs):
        m = fs.match_club(_club_upload(club_name="Larkhall YMCA Harriers"), clubs, {})
        assert m.club_number == 36

    def test_numeric_filename_prefix_is_a_strong_hint(self, clubs):
        m = fs.match_club(_club_upload(filename="3.bellahouston.xlsx", club_name=""), clubs, {})
        assert m.club_number == 3
        assert m.method == "numeric"

    def test_filename_signal_matches_without_userdata(self, clubs):
        m = fs.match_club(_club_upload(filename="Calderglen-Harriers-Paisley.xlsx"), clubs, {})
        assert m.club_number == 17
        assert m.verified is False

    def test_unmatched_is_not_guessed(self, clubs):
        m = fs.match_club(_club_upload(filename="???", club_name="Victoria Park City of Glasgow"),
                          clubs, {})
        assert m.club_number is None

    def test_alias_table_wins(self, clubs):
        aliases = {"bellahouston road runners": 3}
        m = fs.match_club(_club_upload(filename="WestDistrictLeagueTeamTemplate-BellaRoadRunners.xlsx",
                                       club_name="Bellahouston Road Runners"), clubs, aliases)
        assert m.club_number == 3
        assert m.method == "alias"

    def test_camelcase_filename_tokens_split(self, clubs):
        m = fs.match_club(_club_upload(filename="SpringburnHarriers-2026.xlsx", club_name=""), clubs, {})
        assert m.club_number == 48


class TestAliases:
    def test_aliases_read_from_clubs_csv_column(self, tmp_path):
        path = tmp_path / "clubs.csv"
        path.write_text(CLUBS_CSV, encoding="utf-8")
        aliases = fs.load_aliases(path)
        assert aliases["bellahouston road runners"] == 3
        assert aliases["bella road runners"] == 3
        assert aliases["irvine running club"] == 33

    def test_missing_file_gives_empty(self, tmp_path):
        assert fs.load_aliases(tmp_path / "nope.csv") == {}


class TestNormalise:
    def test_camel_and_punct(self):
        assert fs.normalise("WestDistrictLeague-Team_Template") == "west district league team template"

    def test_accents_stripped(self):
        assert fs.normalise("Rutherglen \u00e9ire") == "rutherglen eire"


class TestTargetName:
    def test_sanitises_stem(self, tmp_path):
        m = fs.Match(_club_upload(filename="My File (final)!.xlsx"), 3, "x", 1.0, 0.0, "t", True)
        dest = fs.target_path(tmp_path, m)
        assert dest.name.startswith("3.My-File-final")

    def test_collision_gets_suffix(self, tmp_path):
        m = fs.Match(_club_upload(filename="Team.xlsx"), 3, "x", 1.0, 0.0, "t", True)
        first = fs.target_path(tmp_path, m)
        first.touch()
        second = fs.target_path(tmp_path, m)
        assert second.name == "3.Team-2.xlsx"


# ------------------------------------------------------------- ledger/runs

class TestLedger:
    def test_roundtrip(self, ledger_path):
        ledger = {"version": 1, "last_uploadtime": 123, "processed": {"a": {}}, "pending": ["b"]}
        fs.save_ledger(ledger_path, ledger)
        loaded = fs.load_ledger(ledger_path)
        assert loaded["last_uploadtime"] == 123
        assert loaded["pending"] == ["b"]

    def test_missing_file_gives_defaults(self, tmp_path):
        loaded = fs.load_ledger(tmp_path / "nope.json")
        assert loaded == {"version": 1, "last_uploadtime": None, "processed": {}, "pending": [], "skipped": {}}


class TestRowParsing:
    def test_plain_row(self):
        assert fs._parse_row("id1\t1720000000\tfile.xlsx\tACME\ta@b.c") == (
            "id1", "1720000000", "file.xlsx", "ACME", "a@b.c", 0)

    def test_tabs_inside_club_name_absorbed(self):
        row = fs._parse_row("id2\t1720000001\tf.xlsx\tGiffnock\tNorth\ta@b.c")
        assert row[3] == "Giffnock\tNorth"
        assert row[4] == "a@b.c"

    def test_garbage_rejected(self):
        assert fs._parse_row("") is None
        assert fs._parse_row("a\tb") is None


class TestFetchSql:
    def test_query_since_uses_marker(self, monkeypatch, tmp_path):
        captured = {}

        def fake_run(argv, **kw):
            captured["argv"] = argv
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        fs.fetch_uploads(cfg, marker=1_700_000_000, pending_ids=[], since=None)
        sql = next(a for a in captured["argv"] if "wp_west_wfu_log" in a)
        assert "uploadtime > 1700000000" in sql

    def test_query_since_flag_overrides_marker(self, monkeypatch, tmp_path):
        captured = {}

        def fake_run(argv, **kw):
            captured["argv"] = argv
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        fs.fetch_uploads(cfg, marker=None, pending_ids=["abc123"], since=1_700_000_000)
        sql = next(a for a in captured["argv"] if "wp_west_wfu_log" in a)
        assert "uploadtime >= 1700000000" in sql
        assert "IN (" in sql and "abc123" in sql


def _ns(tmp_path, **overrides):
    import argparse
    base = dict(
        season="2026-27", event="99", since=None, all=False, dry_run=False,
        no_add=True, no_userdata=False, mappings=[],
        host=None, wp_root=None, remote_dir=None, php=None, wpcli=None,
        table_prefix=None, ledger=str(tmp_path / "ledger.json"),
        staging_dir=str(tmp_path / "staging"), target_root=str(tmp_path),
        event_page=1376, event_remote="fake-remote/events", stage_event_file=False,
    )
    base.update(overrides)
    return argparse.Namespace(**base)


TSV = (
    "upld001\t1800000000\tWestDistrictLeagueTeamTemplate-2026-Garscube.xlsx\tGarscube\tx@y.example\n"
    "upld002\t1800000100\tCalderglen-Harriers-Paisley.xlsx\tCalderglen Harriers\tclub@example.org\n"
    "upld003\t1800000200\tplan.ods\tSomebody Unknown\tx@y.example\n"
    "upld004\t1800000300\tMysteryUpload.xlsx\tZxq Nobody Club\tq@w.example\n"
)


class TestEndToEnd:
    def _fake_run_factory(self, uploads_tsv, fixture_files, monkeypatch, record):
        def fake_run(argv, **kwargs):
            record.append(list(argv))
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout=uploads_tsv, stderr="")
            if argv[0] == "rsync":
                staging = Path(argv[-1])
                for name, content in fixture_files.items():
                    (staging / name).write_bytes(content)
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            raise AssertionError(f"unexpected argv {argv}")
        return fake_run

    def test_run_stages_matches_and_updates_ledger(self, tmp_path, monkeypatch, clubs):
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        fixture = {
            "WestDistrictLeagueTeamTemplate-2026-Garscube.xlsx": b"xlsx-garbage-1",
            "Calderglen-Harriers-Paisley.xlsx": b"xlsx-garbage-2",
            "plan.ods": b"ods",
            "MysteryUpload.xlsx": b"xlsx-garbage-4",
        }
        record = []
        monkeypatch.setattr(fs, "_run", self._fake_run_factory(TSV, fixture, monkeypatch, record))
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        monkeypatch.setattr(fs, "DEFAULT_STAGING", tmp_path / "staging")

        argv = [
            "--season", "2026-27", "--event", "99",
            "--since", "2027-01-01",
            "--target-root", str(tmp_path),
            "--staging-dir", str(tmp_path / "staging"),
            "--ledger", str(tmp_path / "ledger.json"),
        ]
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        from tools.src import fetch_submissions  # ensure same module object
        code = fetch_submissions.main(argv)
        assert code == 2  # one unmatched (upld004)

        staged = sorted(p.name for p in (tmp_path / "data" / "2026-27" / "99" / "club-submissions").iterdir())
        assert "9.West-District-League-Team-Template-2026-Garscube.xlsx" in staged
        assert "17.Calderglen-Harriers-Paisley.xlsx" in staged
        # .ods skipped; mystery club unmatched
        assert len(staged) == 2

        ledger = json.loads((tmp_path / "ledger.json").read_text())
        assert ledger["last_uploadtime"] == 1800000300 - 100  # terminal uploads: upld001..003
        assert ledger["pending"] == ["upld004"]
        assert set(ledger["processed"]) == {"upld001", "upld002"}
        assert ledger.get("skipped", {}).get("upld003", {}).get("reason") == "unsupported file type"
        assert ledger["pending"] == ["upld004"]

    def test_first_run_requires_since_or_all(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        argv = [
            "--season", "2026-27", "--event", "99",
            "--target-root", str(tmp_path),
            "--staging-dir", str(tmp_path / "staging"),
            "--ledger", str(tmp_path / "ledger.json"),
        ]
        with pytest.raises(SystemExit):
            fs.main(argv)

    def test_dry_run_stages_nothing(self, tmp_path, monkeypatch):
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        record = []
        fixture = {"Calderglen-Harriers-Paisley.xlsx": b"x"}
        tsv = "upld009\t1800000999\tCalderglen-Harriers-Paisley.xlsx\tCalderglen Harriers\tc@d.e\n"
        monkeypatch.setattr(fs, "_run", self._fake_run_factory(tsv, fixture, monkeypatch, record))
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        argv = [
            "--season", "2026-27", "--event", "99", "--since", "2027-01-01",
            "--dry-run",
            "--target-root", str(tmp_path),
            "--staging-dir", str(tmp_path / "staging"),
            "--ledger", str(tmp_path / "ledger.json"),
        ]
        assert fs.main(argv) == 0
        assert not (tmp_path / "data").exists()
        assert not any(a[0] == "rsync" for a in record)


class TestConfigAndEnv:
    def test_process_env_beats_env_file(self, tmp_path, monkeypatch):
        monkeypatch.setenv("FETCH_SUBMISSIONS_HOST", "from-env.example.com")
        cfg = fs.load_config(_ns(tmp_path), env_file={"FETCH_SUBMISSIONS_HOST": "from-file.example.com"})
        assert cfg["host"] == "from-env.example.com"

    def test_env_file_used_when_no_process_env(self, tmp_path, monkeypatch):
        monkeypatch.delenv("FETCH_SUBMISSIONS_HOST", raising=False)
        cfg = fs.load_config(_ns(tmp_path), env_file={"FETCH_SUBMISSIONS_HOST": "from-file.example.com"})
        assert cfg["host"] == "from-file.example.com"

    def test_missing_season_and_event_is_a_clear_error(self, tmp_path, monkeypatch):
        monkeypatch.delenv("PROCESS_YEAR", raising=False)
        monkeypatch.delenv("PROCESS_EVENT", raising=False)
        with pytest.raises(SystemExit):
            fs.load_config(_ns(tmp_path, season=None, event=None), env_file={})

    def test_remote_dir_default_derived_from_wp_root(self, tmp_path, monkeypatch):
        monkeypatch.delenv("FETCH_SUBMISSIONS_REMOTE", raising=False)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        assert cfg["remote_dir"] == (
            "www/www.westleague.org.uk/wordpress/wp-content/uploads/wdl-results/470"
        )


class TestRunWrapper:
    def test_run_captures_output(self):
        proc = fs._run(["/bin/echo", "hello"])
        assert proc.returncode == 0
        assert proc.stdout.strip() == "hello"


class TestFetchErrors:
    def test_wpcli_failure_raises(self, tmp_path, monkeypatch):
        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 2, stdout="", stderr="db gone")
        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        with pytest.raises(RuntimeError, match="wp-cli query failed"):
            fs.fetch_uploads(cfg, marker=None, pending_ids=[], since=1_700_000_000)

    def test_no_userdata_mode_omits_join(self, tmp_path, monkeypatch):
        captured = {}

        def fake_run(argv, **kw):
            captured["argv"] = argv
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        fs.fetch_uploads(cfg, marker=None, pending_ids=[], since=1_700_000_000, use_userdata=False)
        sql = next(a for a in captured["argv"] if "wp_west_wfu_log" in a)
        assert "LEFT JOIN" not in sql
        assert "Club name" not in sql

    def test_garbage_lines_are_skipped_with_warning(self, tmp_path, monkeypatch, caplog):
        tsv = "not-a-row\n\nSuccess: Query succeeded. Rows affected: -1\n"

        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 0, stdout=tsv, stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        with caplog.at_level("WARNING"):
            uploads = fs.fetch_uploads(cfg, marker=None, pending_ids=[], since=1_700_000_000)
        assert uploads == []
        assert any("skipping unparseable" in r.message for r in caplog.records)

    def test_bad_uploadtime_is_skipped(self, tmp_path, monkeypatch, caplog):
        tsv = "id1\tnotanumber\tf.xlsx\tClub\tc@d.e\n"

        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 0, stdout=tsv, stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        with caplog.at_level("WARNING"):
            assert fs.fetch_uploads(cfg, marker=None, pending_ids=[], since=1_700_000_000) == []
        assert any("bad uploadtime" in r.message for r in caplog.records)

    def test_suspicious_filename_is_skipped(self, tmp_path, monkeypatch, caplog):
        tsv = "id1\t1800000000\tbad/name.xlsx\tClub\tc@d.e\n"

        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 0, stdout=tsv, stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        with caplog.at_level("WARNING"):
            assert fs.fetch_uploads(cfg, marker=None, pending_ids=[], since=1_700_000_000) == []
        assert any("suspicious filename" in r.message for r in caplog.records)


class TestRsync:
    def test_rsync_failure_raises(self, tmp_path, monkeypatch):
        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 23, stdout="", stderr="rsync: link error")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        uploads = [_club_upload()]
        with pytest.raises(RuntimeError, match="rsync failed"):
            fs.rsync_pull(cfg, uploads)

    def test_missing_remote_files_are_reported_not_fatal(self, tmp_path, monkeypatch, caplog):
        uploads = [_club_upload(filename="gone.xlsx")]

        def fake_run(argv, **kw):
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        cfg = fs.load_config(_ns(tmp_path), env_file={})
        with caplog.at_level("WARNING"):
            staged = fs.rsync_pull(cfg, uploads)
        assert staged == []
        assert any("vanished" in r.message for r in caplog.records)


class TestCoverageFunction:
    def test_empty_needles(self):
        assert fs._coverage([], ["anything"]) == 0.0


class TestEmailHint:
    def test_email_token_contributes(self):
        up = _club_upload(filename="zzz.xlsx", club_name="", email="shettleston@shettlestonharriers.org")
        assert fs.score_against_club("Shettleston Harriers", 10, up, ["zzz"]) >= 0.75


class TestParseSince:
    def test_date_only(self):
        assert fs._parse_since("2026-11-01") == int(__import__("datetime").datetime(2026, 11, 1).timestamp())

    def test_datetime(self):
        assert fs._parse_since("2026-11-01T10:00:00") == int(__import__("datetime").datetime(2026, 11, 1, 10).timestamp())

    def test_invalid(self):
        with pytest.raises(Exception):
            fs._parse_since("next tuesday")


class TestMapArg:
    def test_bad_format(self):
        with pytest.raises(SystemExit):
            fs._parse_mappings(["noequalsign"])

    def test_non_numeric_club(self):
        with pytest.raises(SystemExit):
            fs._parse_mappings(["file.xlsx=three"])

    def test_unknown_club(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        with pytest.raises(SystemExit):
            fs.main(["--season", "2026-27", "--event", "99", "--since", "2027-01-01",
                     "--map", "x.xlsx=999",
                     "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                     "--target-root", str(tmp_path)])


class TestMainFlows:
    def test_all_flag_ignores_marker_and_reports_nothing_new(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        monkeypatch.setattr(fs, "fetch_uploads", lambda *a, **k: [])
        argv = ["--season", "2026-27", "--event", "99", "--all",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 0
        assert "Nothing new to fetch." in capsys.readouterr().out

    def test_dry_run_lists_unsupported_and_unmatched(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        uploads = [
            _club_upload("u1", 1_800_000_000, "odd.ods", "Someone", "o@x.y"),
            _club_upload("u2", 1_800_000_100, "Mystery.xlsx", "Zxq Nobody", "z@x.y"),
        ]
        monkeypatch.setattr(fs, "fetch_uploads", lambda *a, **k: uploads)
        argv = ["--season", "2026-27", "--event", "99", "--all", "--dry-run",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 0
        out = capsys.readouterr().out
        assert "skip (unsupported type)" in out
        assert "UNMATCHED" in out

    def test_dry_run_with_map_override(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        uploads = [_club_upload("u9", 1_800_000_000, "Mystery.xlsx", "Zxq Nobody", "z@x.y")]
        monkeypatch.setattr(fs, "fetch_uploads", lambda *a, **k: uploads)
        argv = ["--season", "2026-27", "--event", "99", "--all", "--dry-run",
                "--map", "Mystery.xlsx=17",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 0
        out = capsys.readouterr().out
        assert "club 17" in out

    def test_missing_remote_file_is_skipped_not_fatal(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)

        def fake_run(argv, **kw):
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout="u1\t1800000000\tVanished.xlsx\tCalderglen Harriers\tc@d.e\n", stderr="")
            if argv[0] == "rsync":
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        argv = ["--season", "2026-27", "--event", "99", "--all",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 0
        ledger = json.loads((tmp_path / "l.json").read_text())
        assert "u1" in ledger["skipped"]

    def test_git_add_failure_returns_1(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        tsv = "u1\t1800000000\tCalderglen-Harriers-Paisley.xlsx\tCalderglen Harriers\tc@d.e\n"

        def fake_run(argv, **kw):
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout=tsv, stderr="")
            if argv[0] == "rsync":
                staging = Path(argv[-1])
                (staging / "Calderglen-Harriers-Paisley.xlsx").write_bytes(b"xlsx")
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 128, stdout="", stderr="fatal: index.lock")
            raise AssertionError(argv)

        monkeypatch.setattr(fs, "_run", fake_run)
        argv = ["--season", "2026-27", "--event", "99", "--all",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 1

    def test_map_forces_match_in_real_run(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        tsv = "u1\t1800000000\tMystery.xlsx\tZxq Nobody\tz@x.y\n"

        def fake_run(argv, **kw):
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout=tsv, stderr="")
            if argv[0] == "rsync":
                staging = Path(argv[-1])
                (staging / "Mystery.xlsx").write_bytes(b"xlsx")
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            raise AssertionError(argv)

        monkeypatch.setattr(fs, "_run", fake_run)
        argv = ["--season", "2026-27", "--event", "99", "--all",
                "--map", "Mystery.xlsx=17",
                "--ledger", str(tmp_path / "l.json"), "--staging-dir", str(tmp_path / "s"),
                "--target-root", str(tmp_path)]
        assert fs.main(argv) == 0
        staged = list((tmp_path / "data" / "2026-27" / "99" / "club-submissions").iterdir())
        assert [p.name for p in staged] == ["17.Mystery.xlsx"]


def _write_clubs(tmp_path, rows):
    path = tmp_path / "clubs.csv"
    path.write_text("Number,Club name,Website,Aliases\n" + "".join(r + "\n" for r in rows),
                    encoding="utf-8")
    return path


class TestAliasValidation:
    def test_missing_file_warns(self, tmp_path, caplog):
        with caplog.at_level("WARNING"):
            assert fs.load_aliases(tmp_path / "nope.csv") == {}
        assert any("not found" in r.message for r in caplog.records)

    def test_empty_alias_segment_is_tolerated_silently(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["3,Bellahouston RR,http://x,valid-alias||also-valid|"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {"valid alias": 3, "also valid": 3}
        assert not any("alias" in r.message.lower() for r in caplog.records)

    def test_empty_aliases_cell_is_normal(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["3,Bellahouston RR,http://x,"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {}
        assert caplog.records == []

    def test_garbage_alias_normalises_to_nothing(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["3,Bellahouston RR,http://x,!!!"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {}
        assert any("normalises to nothing" in r.message for r in caplog.records)

    def test_non_numeric_club_number_warns(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["three,Bellahouston RR,http://x,some alias"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {}
        assert any("non-numeric club" in r.message for r in caplog.records)

    def test_short_alias_warns_but_is_kept(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["3,Bellahouston RR,http://x,rr"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {"rr": 3}
        assert any("very short" in r.message for r in caplog.records)

    def test_alias_colliding_with_another_clubs_name_is_rejected(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, [
            "3,Bellahouston RR,http://x,calderglen harriers",
            "17,Calderglen Harriers,http://y,",
        ])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {}
        assert any("collides with the canonical name" in r.message for r in caplog.records)

    def test_duplicate_alias_across_clubs_first_wins_and_warns(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, [
            "3,Bellahouston RR,http://x,harbour runners",
            "9,Garscube Harriers,http://y,harbour runners",
        ])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {"harbour runners": 3}
        assert any("already maps to club 3" in r.message for r in caplog.records)

    def test_problem_summary_line_is_logged(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, [
            "xx,Broken Row,http://x,some alias",
            "3,Bellahouston RR,http://x,",
        ])
        with caplog.at_level("WARNING"):
            fs.load_aliases(path)
        assert any("alias problem(s)" in r.message for r in caplog.records)

    def test_club_aliases_equal_to_own_name_are_fine(self, tmp_path, caplog):
        path = _write_clubs(tmp_path, ["3,Bellahouston RR,http://x,Bellahouston RR"])
        with caplog.at_level("WARNING"):
            aliases = fs.load_aliases(path)
        assert aliases == {"bellahouston rr": 3}
        assert not any("alias" in r.message for r in caplog.records)


class TestDropdownDeclaration:
    def test_declared_club_number_wins(self, clubs):
        m = fs.match_club(_club_upload(club_name="9 - Garscube Harriers"), clubs, {})
        assert m.club_number == 9
        assert m.method == "dropdown"
        assert m.score == 0.99
        assert m.verified is True

    def test_declared_number_with_other_text_falls_back_to_fuzzy(self, clubs):
        m = fs.match_club(_club_upload(club_name="99 - Garscube Harriers"), clubs, {})
        assert m.club_number == 9  # 99 is not a known club; fuzzy match on the remainder
        assert m.method != "dropdown"

    def test_other_not_listed_is_not_declared(self, clubs):
        m = fs.match_club(_club_upload(filename="???", club_name="Other - not listed"), clubs, {})
        assert m.club_number is None


class TestParseRowWithPageId:
    def test_six_column_row(self):
        row = fs._parse_row("u\t1800000000\tf.xlsx\tGarscube\tx@y.example\t470")
        assert row == ("u", "1800000000", "f.xlsx", "Garscube", "x@y.example", 470)

    def test_six_column_row_with_tab_in_club_name(self):
        row = fs._parse_row("u\t1800000000\tf.xlsx\tGiffnock\tNorth\tg@y.example\t470")
        assert row[3] == "Giffnock\tNorth"
        assert row[4] == "g@y.example"
        assert row[5] == 470

    def test_five_column_legacy_row_gets_pageid_zero(self):
        row = fs._parse_row("u\t1800000000\tf.xlsx\tGarscube\tg@y.example")
        assert row[5] == 0


TSV_WITH_EVENT = (
    "upld010\t1800000000\tCalderglen-Harriers-Paisley.xlsx\t17 - Calderglen Harriers\tclub@example.org\t470\n"
    "upld011\t1800000100\tWDL-2026-Strathaven.xlsx\t\t\t1376\n"
)


class TestEventUploadSeparation:
    def _run(self, tmp_path, monkeypatch, argv_extra):
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)
        fixture = {
            "Calderglen-Harriers-Paisley.xlsx": b"xlsx-club",
            "WDL-2026-Strathaven.xlsx": b"xlsx-event",
        }

        def fake_run(argv, **kwargs):
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout=TSV_WITH_EVENT, stderr="")
            if argv[0] == "rsync":
                staging = Path(argv[-1])
                for name, content in fixture.items():
                    (staging / name).write_bytes(content)
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            raise AssertionError(f"unexpected argv {argv}")

        monkeypatch.setattr(fs, "_run", fake_run)
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        argv = [
            "--season", "2026-27", "--event", "99",
            "--since", "2027-01-01",
            "--target-root", str(tmp_path),
            "--staging-dir", str(tmp_path / "staging"),
            "--ledger", str(tmp_path / "ledger.json"),
            "--no-add",
        ] + argv_extra
        return fs.main(argv)

    def test_timing_file_is_not_a_club_submission(self, tmp_path, monkeypatch, capsys):
        code = self._run(tmp_path, monkeypatch, [])
        assert code == 0  # timing-file upload does not count as unmatched
        target = tmp_path / "data" / "2026-27" / "99" / "club-submissions"
        assert [p.name for p in target.iterdir()] == ["17.Calderglen-Harriers-Paisley.xlsx"]
        out = capsys.readouterr().out
        assert "timing-file upload not staged" in out
        ledger = json.loads((tmp_path / "ledger.json").read_text())
        assert "upld011" in ledger["pending"]

    def test_stage_event_file_flag_stages_as_event_xlsx(self, tmp_path, monkeypatch, capsys):
        code = self._run(tmp_path, monkeypatch, ["--stage-event-file"])
        assert code == 0
        target = tmp_path / "data" / "2026-27" / "99" / "club-submissions"
        assert (target / "event.xlsx").read_bytes() == b"xlsx-event"
        assert (target / "17.Calderglen-Harriers-Paisley.xlsx").exists()
        ledger = json.loads((tmp_path / "ledger.json").read_text())
        assert ledger["processed"]["upld011"]["staged_as"].endswith("event.xlsx")

    def test_stage_event_file_never_overwrites(self, tmp_path, monkeypatch):
        target = tmp_path / "data" / "2026-27" / "99" / "club-submissions"
        target.mkdir(parents=True)
        (target / "event.xlsx").write_bytes(b"pre-existing")
        code = self._run(tmp_path, monkeypatch, ["--stage-event-file"])
        assert code == 0
        assert (target / "event.xlsx").read_bytes() == b"pre-existing"
        assert (target / "event-2.xlsx").read_bytes() == b"xlsx-event"

class TestEventUploadDryRunAndVanished:
    def _argv(self, tmp_path):
        return [
            "--season", "2026-27", "--event", "99",
            "--since", "2027-01-01", "--dry-run",
            "--target-root", str(tmp_path),
            "--staging-dir", str(tmp_path / "staging"),
            "--ledger", str(tmp_path / "ledger.json"),
            "--no-add",
        ]

    def test_dry_run_reports_event_upload_without_staging(self, tmp_path, monkeypatch, capsys):
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)

        def fake_run(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, stdout=TSV_WITH_EVENT, stderr="")

        monkeypatch.setattr(fs, "_run", fake_run)
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        code = fs.main(self._argv(tmp_path))
        out = capsys.readouterr().out
        assert code == 0
        assert "timing-file upload" in out
        assert "--stage-event-file" in out
        assert not (tmp_path / "data").exists()

    def test_event_file_vanishing_from_remote_is_not_staged(self, tmp_path, monkeypatch):
        club_csv = tmp_path / "clubs.csv"
        club_csv.write_text(CLUBS_CSV, encoding="utf-8")
        monkeypatch.setattr(fs, "DEFAULT_CLUBS_CSV", club_csv)

        def fake_run(argv, **kwargs):
            if argv[0] == "ssh":
                return subprocess.CompletedProcess(argv, 0, stdout=TSV_WITH_EVENT, stderr="")
            if argv[0] == "rsync":
                if "fake-remote/events" in argv:
                    return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")  # nothing copied
                staging = Path(argv[-1])
                (staging / "Calderglen-Harriers-Paisley.xlsx").write_bytes(b"xlsx-club")
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
            raise AssertionError(f"unexpected argv {argv}")

        monkeypatch.setattr(fs, "_run", fake_run)
        monkeypatch.setattr(fs, "dotenv_values", lambda *a, **k: {})
        argv = [a for a in self._argv(tmp_path) if a != "--dry-run"] + ["--stage-event-file"]
        code = fs.main(argv)
        assert code == 0
        ledger = json.loads((tmp_path / "ledger.json").read_text())
        assert "upld011" in ledger["pending"]          # stayed pending, not silently dropped
        assert "upld011" not in ledger["processed"]
        assert not (tmp_path / "data" / "2026-27" / "99" / "club-submissions" / "event.xlsx").exists()
