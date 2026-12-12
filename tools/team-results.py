#!env python

import logging
import pathlib
from src.adapter_json import json_load
from src.adapter_format import export_results, get_html, dataframe_to_markdown
from src.adapter_html import render_page, render_table
from src.adapter_index import (
    build_standings_sections,
    render_index_html,
    render_index_markdown,
)
from src.utils_logging import init_logging, Step, exit_if_errors
from src.utils_consts import (
    GENDER_COMPETITION_MAP,
)
from src.utils_config import (
    GENDERS,
    YEAR_RESULTS,
    YEAR_RESULTS_OUTPUT,
    year as event_year,
)
from src.utils_consts import HTML_DIR, MARKDOWN_DIR
from src.utils_functions import fetch_events
from src.adapter_team_results import (
    load_club_results,
    extract_race_results,
    calculate_team_standings,
)
from src.adapter_clubs import load_clubs
import pandas as pd
import numpy as np

init_logging()
step = Step("Build league standings", YEAR_RESULTS.rstrip("/"))

teams = load_clubs()
genders = pd.read_csv(GENDERS, index_col="shortcode")

eventDirectories = fetch_events(dir=YEAR_RESULTS)

events = {}
event_meta = {}
# Load the club results from available events
for event in eventDirectories:
    eventNumber = int(event.split("/")[-1:][0])
    logging.debug(f"Loading results from {event}")
    events[eventNumber] = load_club_results(dir=event)
    event_meta[eventNumber] = json_load(filename=event + "/meta.json")

baseEvent = list(events.keys())[0]

theFiles = []
the_club_standings = {}
totalClubParticipations = None
for ageCat in dict(sorted(events[baseEvent].items())):
    if ageCat not in the_club_standings:
        the_club_standings[ageCat] = {}

    for gender in GENDER_COMPETITION_MAP:
        logging.debug(f"Processing {ageCat}/{gender}")
        raceResults = extract_race_results(
            allEvents=events,
            requiredAgeCat=ageCat,
            requiredGender=GENDER_COMPETITION_MAP[gender],
        )

        (teamStandings, clubParticipations) = calculate_team_standings(
            raceResults=raceResults,
            eventMeta=event_meta,
            ageCat=ageCat,
            gender=gender,
        )

        if ageCat not in ["OVERALL"]:
            if totalClubParticipations is None:
                totalClubParticipations = clubParticipations
            else:
                totalClubParticipations = pd.concat(
                    [totalClubParticipations, clubParticipations], axis=0
                )
        else:
            logging.debug(
                "Skipping OVERALL for club participations (combination of Senior and Masters)"
            )

        normalisedClubStandings = teamStandings.join(other=teams)
        event_columns = {
            str(col): f"Event {col}"
            for col in normalisedClubStandings.columns
            if str(col).isdigit()
        }

        resultPages = export_results(
            results=normalisedClubStandings,
            results_dir=YEAR_RESULTS_OUTPUT,
            base_file_name=f"{ageCat}_{gender}",
            suffix=".team.standings",
            description=(
                f"{ageCat} {GENDER_COMPETITION_MAP[gender]} league standings "
                "for the season. One column per event (points scored there) "
                "and a Total (points across the season) — lowest wins; "
                "ties are broken by club number, lower first."
            ),
            back_label="All standings",
            columns=event_columns,
        )

        theFiles.append(
            {
                "competition": ageCat,
                "gender": gender,
                "results": get_html(resultPages),
            }
        )

        # convenience reference for lookup, add a position column
        normalisedClubStandings["position"] = np.arange(len(normalisedClubStandings))
        the_club_standings[ageCat][gender] = normalisedClubStandings


def lookup_club_position(
    standings=None, club_number=None, ageCat=None, gender=None
):
    if ageCat in standings:
        if gender in standings[ageCat]:
            # the event isn't indexed, so fetch it, with a new index
            standings = standings[ageCat][gender]
            try:
                club_position = int(standings.loc[club_number, "position"]) + 1
            except KeyError:
                club_position = None

            return club_position


club_table = {}
for club_number in teams.index:
    club_results = {}
    for ageCat in dict(sorted(events[baseEvent].items())):
        for gender in GENDER_COMPETITION_MAP:
            key = f"{ageCat}:{gender}"

            position = lookup_club_position(
                standings=the_club_standings,
                ageCat=ageCat,
                gender=gender,
                club_number=club_number,
            )
            if position is not None:
                club_results[key] = int(position)

    if len(club_results) > 0:
        club_table[club_number] = club_results

display_order = [
    "Club name",
    "U12:M",
    "U12:F",
    "U14:M",
    "U14:F",
    "U16:M",
    "U16:F",
    "U18:M",
    "U18:F",
    "U20:M",
    "U20:F",
    "SENIOR:M",
    "SENIOR:F",
    "MASTER:M",
    "MASTER:F",
    "OVERALL:M",
    "OVERALL:F",
]
def write_summary_page(stem, title, lede, df, *, index=False, index_label=None,
                       na_value="", link=None):
    """Write an HTML page and its GitHub-renderable markdown twin."""
    pathlib.Path(f"{YEAR_RESULTS_OUTPUT}/html").mkdir(parents=True, exist_ok=True)
    pathlib.Path(f"{YEAR_RESULTS_OUTPUT}/markdown").mkdir(
        parents=True, exist_ok=True
    )
    pathlib.Path(f"{YEAR_RESULTS_OUTPUT}/html/{stem}.html").write_text(
        render_page(
            title=title,
            lede=lede,
            body=render_table(
                df,
                index=index,
                index_label=index_label,
                na_value=na_value,
                link=link,
            ),
            back_label="All standings",
        ),
        encoding="utf-8",
    )
    pathlib.Path(f"{YEAR_RESULTS_OUTPUT}/markdown/{stem}.md").write_text(
        dataframe_to_markdown(
            df,
            index=index,
            index_label=index_label,
            na_value=na_value,
            link=link,
        ),
        encoding="utf-8",
    )


competition_cols = [c for c in display_order if c != "Club name"]
club_position_summary_df = (
    pd.DataFrame.from_dict(club_table, orient="index")
    .join(other=teams[["Club name", "Website"]])[
        ["Club name", *competition_cols, "Website"]
    ]
    .sort_index()
)
write_summary_page(
    "club_position_summary",
    "Club position summary",
    (
        "One row per club. Each column is a competition (U12:M = U12 male, "
        "U20:F, SENIOR:M, OVERALL:M, and so on); the number is the club's "
        "league position there — 1 is best. n/a means the club did not "
        "score in that competition. Club names link to the club website "
        "where known."
    ),
    club_position_summary_df,
    index=True,
    index_label="Club no.",
    na_value="n/a",
    link=("Club name", "Website"),
)


# summaries

# numeric_only=True is explicit because pandas 2 changed the default for
# groupby aggregations on mixed-dtype frames: 1.x summed numeric columns only
# (dropping strings, with a FutureWarning), 2.x concatenates the string
# columns instead. The breakouts below carry string columns (competition,
# gender) alongside the numeric ones, so the flag preserves the 1.5.3 output.
# NOTE: "competition" is the committed artefact column holding the Age Category.
breakouts = {
    "by_club": totalClubParticipations.groupby(["club"], as_index=True)
    .sum(numeric_only=True)
    .join(other=teams),
    "by_gender": totalClubParticipations.groupby(["gender"], as_index=False)
    .sum(numeric_only=True)
    .drop(columns="club"),
    "by_competition": totalClubParticipations.groupby(["competition"], as_index=False)
    .sum(numeric_only=True)
    .drop(columns="club"),
    "by_competition_gender": totalClubParticipations.groupby(
        ["competition", "gender"], as_index=False
    )
    .sum()
    .drop(columns="club"),
}
breakout_pages = {
    "by_club": (
        "Participation by club",
        "How many athletes each club entered across every competition "
        "this season (OVERALL is not double-counted).",
        True,
        ("Club name", "Website"),
    ),
    "by_gender": (
        "Participation by gender",
        "Entries by competition gender. Non-binary athletes compete in "
        "the male competition.",
        False,
        None,
    ),
    "by_competition": (
        "Participation by competition",
        "Entries by competition (age category).",
        False,
        None,
    ),
    "by_competition_gender": (
        "Participation by competition and gender",
        "Entries by competition (age category) and gender.",
        False,
        None,
    ),
}
for breakout, (title, lede, is_club, link) in breakout_pages.items():
    write_summary_page(
        breakout,
        title,
        lede,
        breakouts[breakout],
        index=is_club,
        index_label="Club no." if is_club else None,
        link=link,
    )


# League standings index: HTML for the site, markdown for GitHub
summary_files = [
    "club_position_summary.html",
    "by_club.html",
    "by_gender.html",
    "by_competition.html",
    "by_competition_gender.html",
]
index_sections = build_standings_sections(theFiles, summary_files)
index_title = f"League standings — {event_year}"
index_lede = (
    f"Team standings for the {event_year} season, by competition and gender, "
    "plus club and participation summaries."
)
index_site_url = (
    f"https://results.westleague.org.uk/results/provisional/"
    f"{event_year}/teamStandings/html/"
)
pathlib.Path(YEAR_RESULTS_OUTPUT + HTML_DIR + "/index.html").write_text(
    render_index_html(title=index_title, lede=index_lede, sections=index_sections),
    encoding="utf-8",
)
pathlib.Path(YEAR_RESULTS_OUTPUT + MARKDOWN_DIR + "/index.md").write_text(
    render_index_markdown(
        title=index_title,
        lede=index_lede,
        sections=index_sections,
        site_url=index_site_url,
    ),
    encoding="utf-8",
)


competitions = sum(len(g) for g in the_club_standings.values())
logging.info(
    f"Wrote standings for {competitions} competitions, club position summary "
    f"and {len(breakouts)} breakouts to {YEAR_RESULTS_OUTPUT}"
)
step.done(f"{len(eventDirectories)} event(s), {competitions} competitions")
exit_if_errors()