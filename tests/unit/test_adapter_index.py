"""Unit tests for tools/src/adapter_index.py"""

from tools.src.adapter_index import (
    build_event_sections,
    build_standings_sections,
    page_title,
    render_index_html,
    render_index_markdown,
)

EVENT_ENTRIES = [
    {"event": "U12_Boys", "competition": "n/a", "gender": "all",
     "results": "U12_Boys.event.results.html"},
    {"event": "U12_Boys", "competition": "U12", "gender": "M",
     "results": "U12_Boys.U12.male.agecat.results.html"},
    {"event": "U12_Boys", "competition": "U12", "gender": "M",
     "results": "U12_Boys.U12.male.team.results.html"},
    {"event": "n/a", "competition": "n/a", "gender": "n/a",
     "results": "missingTeamSubmissions.html"},
    {"event": "n/a", "competition": "n/a", "gender": "n/a",
     "results": "volunteers.html"},
]

STANDINGS_ENTRIES = [
    {"competition": "OVERALL", "gender": "M", "results": "OVERALL_M.team.standings.html"},
    {"competition": "U12", "gender": "M", "results": "U12_M.team.standings.html"},
    {"competition": "U12", "gender": "F", "results": "U12_F.team.standings.html"},
    {"competition": "SENIOR", "gender": "F", "results": "SENIOR_F.team.standings.html"},
]

SUMMARY_FILES = ["club_position_summary.html", "by_club.html"]


class TestPageTitle:
    def test_event_results(self):
        assert page_title("U12_Boys.event.results.html") == (
            "U12 Boys — event results"
        )

    def test_agecat_results(self):
        assert page_title("U12_Boys.U12.male.agecat.results.html") == (
            "U12 Boys — U12 Male age category"
        )

    def test_team_results(self):
        assert page_title("U20-Senior-Masters_Combined.U20.female.team.results.html") == (
            "U20-Senior-Masters Combined — U20 Female team results"
        )

    def test_standings(self):
        assert page_title("U12_M.team.standings.html") == "U12 Male — league standings"

    def test_known_extras(self):
        assert page_title("volunteers.html") == "Volunteers"
        assert page_title("missingTeamSubmissions.html") == "Teams yet to submit"
        assert page_title("club_position_summary.html") == "Club position summary"


class TestBuildEventSections:
    def test_groups_by_race_with_other_last(self):
        sections = build_event_sections(EVENT_ENTRIES)
        assert [s.heading for s in sections] == ["U12 Boys", "Other"]
        labels = [label for _, label in sections[0].links]
        assert labels == ["All results", "U12 Male — age category", "U12 Male — team results"]

    def test_other_section_holds_nans(self):
        sections = build_event_sections(EVENT_ENTRIES)
        other = sections[-1]
        assert [f for f, _ in other.links] == [
            "missingTeamSubmissions.html",
            "volunteers.html",
        ]


class TestBuildStandingsSections:
    def test_competitions_in_racing_order(self):
        sections = build_standings_sections(STANDINGS_ENTRIES, [])
        assert [s.heading for s in sections] == ["U12", "SENIOR", "OVERALL"]

    def test_summary_files_form_final_section(self):
        sections = build_standings_sections(STANDINGS_ENTRIES, SUMMARY_FILES)
        assert sections[-1].heading == "Summaries"
        assert [f for f, _ in sections[-1].links] == SUMMARY_FILES

    def test_gender_labels(self):
        sections = build_standings_sections(STANDINGS_ENTRIES, [])
        assert [label for _, label in sections[0].links] == [
            "Male standings",
            "Female standings",
        ]


class TestRenderIndexHtml:
    def test_deterministic_and_complete(self):
        sections = build_event_sections(EVENT_ENTRIES)
        html = render_index_html(
            title="Event #1 results — 2026-27", lede="Lede.", sections=sections
        )
        assert "<!doctype html>" in html
        assert "<h1>Event #1 results — 2026-27</h1>" in html
        assert 'href="U12_Boys.event.results.html"' in html
        assert 'href="volunteers.html"' in html
        assert html == render_index_html(
            title="Event #1 results — 2026-27", lede="Lede.", sections=sections
        )


class TestRenderIndexMarkdown:
    def test_links_are_relative_markdown(self):
        sections = build_event_sections(EVENT_ENTRIES)
        md = render_index_markdown(
            title="Event #1 results — 2026-27",
            lede="Lede.",
            sections=sections,
            site_url="https://results.westleague.org.uk/x/",
        )
        assert md.startswith("# Event #1 results — 2026-27\n")
        assert "- [All results](U12_Boys.event.results.md)" in md
        assert "- [Volunteers](volunteers.md)" in md
        assert "[https://results.westleague.org.uk/x/]" in md
        # no raw HTML in markdown
        assert "<" not in md
