"""
Integration tests for the full results pipeline.

Everything runs against the tracked 2026-27 event 1 submissions in a
scratch workbench (see conftest.py and workbench.py); the real data/ and
results/ trees are never written to.

The byte-identical comparisons against the committed baseline are the
regression anchor: data/2026-27/1/ and results/provisional/2026-27/1/ in
this repo are known-good outputs for these submissions. If the submissions
or the committed baseline legitimately change, refresh these tests
deliberately — do not loosen the comparisons silently.
"""
import json
import re

from tests.integration.workbench import (
    EVENT,
    EXPECTED_RACES,
    REPO_ROOT,
    YEAR,
    checksum_tree,
    run_pipeline,
)

DATA_EVENT_DIR = REPO_ROOT / "data" / YEAR / EVENT
RESULTS_EVENT_DIR = REPO_ROOT / "results" / "provisional" / YEAR / EVENT

# Team standings produced by team-results.py for 2026-27 (sorted)
EXPECTED_STANDINGS = sorted(
    [
        "U12_M.team.standings.csv",
        "U12_F.team.standings.csv",
        "U14_M.team.standings.csv",
        "U14_F.team.standings.csv",
        "U16_M.team.standings.csv",
        "U16_F.team.standings.csv",
        "U18_M.team.standings.csv",
        "U18_F.team.standings.csv",
        "U20_M.team.standings.csv",
        "U20_F.team.standings.csv",
        "SENIOR_M.team.standings.csv",
        "SENIOR_F.team.standings.csv",
        "MASTER_M.team.standings.csv",
        "MASTER_F.team.standings.csv",
        "OVERALL_M.team.standings.csv",
        "OVERALL_F.team.standings.csv",
    ]
)


class TestIngestion:
    """event-to-csv.py outputs in the workbench"""

    def test_race_csvs_and_volunteers(self, workbench):
        """Every expected race gets times/places/meta, plus volunteers"""
        event_dir = workbench["path"] / "data" / YEAR / EVENT
        for race in EXPECTED_RACES:
            for ext in ("times", "places", "meta"):
                assert (event_dir / f"{race}.{ext}.csv").is_file(), (
                    f"missing {race}.{ext}.csv"
                )
        assert (event_dir / "volunteers.csv").is_file()


class TestClubParsing:
    """club-submissions-to-csv.py outputs in the workbench"""

    def test_parsed_submissions_naming(self, workbench):
        """club-parsed files are named {club}.{race}.csv for known races"""
        club_parsed = workbench["path"] / "data" / YEAR / EVENT / "club-parsed"
        names = sorted(path.name for path in club_parsed.glob("*.csv"))
        assert names, "no club-parsed files were produced"
        pattern = re.compile(
            r"^\d+\.(?:" + "|".join(EXPECTED_RACES) + r")\.csv$"
        )
        for name in names:
            assert pattern.match(name), f"unexpected club-parsed name: {name}"


class TestProcessResults:
    """process-results.py outputs in the workbench"""

    def test_results_files(self, workbench):
        """Event, team and agecat results plus index and meta are produced"""
        results_dir = workbench["path"] / "results" / "provisional" / YEAR / EVENT
        for race in EXPECTED_RACES:
            assert (results_dir / f"{race}.event.results.csv").is_file()
            assert (results_dir / "html" / f"{race}.event.results.html").is_file()
        assert sorted(results_dir.glob("*.team.results.csv"))
        assert sorted(results_dir.glob("*.agecat.results.csv"))
        assert (results_dir / "html" / "index.html").is_file()
        assert (results_dir / "missingTeamSubmissions.csv").is_file()
        assert (results_dir / "html" / "volunteers.html").is_file()

    def test_meta_json_attendance(self, workbench):
        """meta.json records the event attendance"""
        meta_file = (
            workbench["path"] / "results" / "provisional" / YEAR / EVENT / "meta.json"
        )
        meta = json.loads(meta_file.read_text())
        assert meta["attendance"]["total"] > 0

    def test_no_pdfs_when_disabled(self, workbench):
        """GENERATE_PDF=false in the workbench .env means no PDF outputs"""
        pdf_dir = (
            workbench["path"] / "results" / "provisional" / YEAR / EVENT / "pdf"
        )
        assert not list(pdf_dir.glob("*.pdf"))


class TestTeamStandings:
    """team-results.py outputs in the workbench"""

    def test_standings_files(self, workbench):
        """One standings table per competition x gender, plus summaries"""
        standings = (
            workbench["path"] / "results" / "provisional" / YEAR / "teamStandings"
        )
        produced = sorted(path.name for path in standings.glob("*.team.standings.csv"))
        assert produced == EXPECTED_STANDINGS
        assert (standings / "html" / "club_position_summary.html").is_file()
        assert (standings / "html" / "index.html").is_file()


class TestRegressionVsCommittedBaseline:
    """The workbench outputs must be byte-identical to the committed ones"""

    def test_data_csvs(self, workbench):
        """times/places/meta/volunteers/club-parsed match the committed data"""
        committed = sorted(DATA_EVENT_DIR.rglob("*.csv"))
        assert committed, "committed baseline CSVs not found"
        for path in committed:
            rel = path.relative_to(DATA_EVENT_DIR)
            regenerated = workbench["path"] / "data" / YEAR / EVENT / rel
            assert regenerated.is_file(), f"missing regenerated {rel}"
            assert regenerated.read_bytes() == path.read_bytes(), (
                f"{rel} differs from the committed baseline"
            )

    def test_results_csvs_markdown_html(self, workbench):
        """results CSVs/markdown/HTML match the committed ones (PDFs excepted:
        they were disabled in the workbench)"""
        committed = sorted(p for p in RESULTS_EVENT_DIR.rglob("*") if p.is_file())
        assert committed, "committed baseline results not found"
        for path in committed:
            rel = path.relative_to(RESULTS_EVENT_DIR)
            if rel.parts[0] == "pdf":
                continue
            regenerated = (
                workbench["path"] / "results" / "provisional" / YEAR / EVENT / rel
            )
            assert regenerated.is_file(), f"missing regenerated {rel}"
            assert regenerated.read_bytes() == path.read_bytes(), (
                f"{rel} differs from the committed baseline"
            )


class TestSelfContainment:
    """The pipeline must never touch the real data/ or results/ trees"""

    def test_real_trees_untouched(self, workbench):
        """Real trees still match the checksums taken before the run"""
        assert (
            checksum_tree(REPO_ROOT / "data" / YEAR / EVENT)
            == workbench["real_data_checksums"]
        )
        assert (
            checksum_tree(REPO_ROOT / "results" / "provisional" / YEAR)
            == workbench["real_results_checksums"]
        )

    def test_pipeline_is_deterministic(self, workbench):
        """A second run in the same workbench yields identical outputs"""
        wb_path = workbench["path"]
        data_before = checksum_tree(wb_path / "data")
        results_before = checksum_tree(wb_path / "results")
        run_pipeline(wb_path)
        assert checksum_tree(wb_path / "data") == data_before
        assert checksum_tree(wb_path / "results") == results_before