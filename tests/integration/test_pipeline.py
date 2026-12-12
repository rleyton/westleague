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
import csv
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


def _assert_markdown_links_resolve(markdown_dir):
    """Every relative link in the generated markdown index must exist on disk"""
    import re

    index = markdown_dir / "index.md"
    links = re.findall(r"\]\((?!https?://)([^)#]+)\)", index.read_text())
    assert links, "expected relative links in index.md"
    for link in links:
        target = markdown_dir / link
        assert target.is_file(), f"{link} linked from {index} but not found"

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
        assert (results_dir / "markdown" / "index.md").is_file()
        _assert_markdown_links_resolve(results_dir / "markdown")
        assert (results_dir / "missingTeamSubmissions.csv").is_file()
        assert (results_dir / "html" / "volunteers.html").is_file()

    def test_meta_json_attendance(self, workbench):
        """meta.json records the event attendance, reconciling exactly"""
        meta_file = (
            workbench["path"] / "results" / "provisional" / YEAR / EVENT / "meta.json"
        )
        meta = json.loads(meta_file.read_text())
        attendance = meta["attendance"]
        assert attendance["total"] > 0
        # gender breakdown (always includes A) must add back up to the total
        assert set(attendance["gender"]) >= {"M", "F", "A"}
        assert sum(attendance["gender"].values()) == attendance["total"]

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
        assert (standings / "markdown" / "index.md").is_file()
        for stem in (
            "club_position_summary",
            "by_club",
            "by_gender",
            "by_competition",
            "by_competition_gender",
        ):
            assert (standings / "markdown" / f"{stem}.md").is_file()
        _assert_markdown_links_resolve(standings / "markdown")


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
        they were disabled in the workbench; .DS_Store excepted: macOS Finder
        junk that is git-ignored and not pipeline output)"""
        committed = sorted(
            p
            for p in RESULTS_EVENT_DIR.rglob("*")
            if p.is_file() and p.name != ".DS_Store"
        )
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


class TestTieBreakOrder:
    """Clubs that tie on points must be ordered by club number ascending.

    This pins the (provisional) tie-break rule itself, independently of the
    byte-identical regression anchor above: the league publishes no rule for
    ties, so club number ascending was chosen purely to make the output a
    deterministic function of the data. If the rule is ever revised, this test
    and the sort in adapter_points/adapter_team_results must change together —
    deliberately, not as a side-effect of an unstable sort.
    """

    def test_tied_clubs_ordered_by_club_number(self, workbench):
        results_dir = workbench["path"] / "results" / "provisional" / YEAR / EVENT
        files = sorted(results_dir.rglob("*.team.results.csv"))
        assert files, "no team results found in the workbench"

        tied_groups = 0
        for path in files:
            with path.open(newline="") as fh:
                rows = list(csv.DictReader(fh))
            i = 0
            while i < len(rows):
                j = i
                while (
                    j + 1 < len(rows)
                    and rows[j + 1]["totalPoints"] == rows[i]["totalPoints"]
                ):
                    j += 1
                if j > i:  # a run of clubs tied on totalPoints
                    tied_groups += 1
                    clubs = [int(rows[k]["team"]) for k in range(i, j + 1)]
                    assert clubs == sorted(clubs) and len(set(clubs)) == len(clubs), (
                        f"{path.name}: tied clubs are not in ascending club-number "
                        f"order: {clubs}"
                    )
                i = j + 1

        # Guard against the check passing vacuously if the data ever changes
        # shape and no longer contains ties.
        assert tied_groups > 0, "no tied groups found - the tie-break check is vacuous"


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