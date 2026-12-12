#!env python
import logging
import datetime
from src.utils_consts import (
    EXT_TIMES,
    EXT_POSITIONS,
    EXT_META,
    EXT_ADJUSTMENTS,
    EXT_CSV,
    GENDER_COMPETITION_MAP,
    HTML_DIR,
    MARKDOWN_DIR,
    PDF_DIR,
)
from src.adapter_pdf import generate_pdf, combined_pdf, generate_single_pdf
from src.utils_functions import fetch_races_from_dir, fetch_volunteers_from_dir
from src.adapter_gender import gender_process, attendance_by_gender
from src.adapter_team import process_clubs, load_club_submissions
from src.adapter_results import (
    results_merge,
    tidy_results,
    merge_runners,
    get_missing_clubs,
)
from src.adapter_times import adjust_times
from src.adapter_positions import adjust_positions, process_final_results
from src.adapter_points import calculate_competition_points
from src.adapter_json import json_write
from src.adapter_format import export_results, get_html
from src.adapter_index import (
    build_event_sections,
    render_index_html,
    render_index_markdown,
)
from src.adapter_clubs import load_clubs
import pandas as pd
import pathlib
from src.utils_config import (
    DATA_DIR,
    ADJUSTMENTS_DIR,
    GENDERS,
    RESULTS_DIR,
    GENERATE_PDF,
    PDF_FOOTER_TIMESTAMP,
    year as event_year,
    event as event_number,
)
from src.utils_logging import init_logging, Step, exit_if_errors

init_logging()
step = Step("Process results", str(DATA_DIR))

pathlib.Path(RESULTS_DIR).mkdir(parents=True, exist_ok=True)
pathlib.Path(RESULTS_DIR + MARKDOWN_DIR).mkdir(parents=True, exist_ok=True)
pathlib.Path(RESULTS_DIR + HTML_DIR).mkdir(parents=True, exist_ok=True)
pathlib.Path(RESULTS_DIR + PDF_DIR).mkdir(parents=True, exist_ok=True)


teams = load_clubs()
genders = pd.read_csv(GENDERS, index_col="shortcode")


def club_label(clubs_df, club_number):
    """'17 Calderglen Harriers' for log lines; falls back to the bare number."""
    try:
        name = clubs_df.loc[club_number, "Club name"]
    except KeyError:
        return str(club_number)
    return f"{club_number} {name}"


results = {}
resultsHTML = {}
teamResults = {}
ageCatResults = {}
missingClubs = set()
eventMeta = {}
index = []
eventTotalParticipants = 0
# attendance by gender is computed from the raw merged results below
# (see attendance_by_gender) so it always reconciles with the attendance total
pdfs = []

# for each race we have files for
for race in sorted(fetch_races_from_dir(DATA_DIR)):
    logging.debug(f"Processing: {race}")

    clubSubmissions = None

    record = {}

    # Check if we have adjustments
    try:
        record["adjustments"] = pd.read_csv(
            ADJUSTMENTS_DIR + "/" + race + EXT_ADJUSTMENTS + EXT_CSV
        )
    except FileNotFoundError:
        record["adjustments"] = None
        logging.debug(f"No adjustments for {race}")

    # apply the adjustments
    record["times"] = adjust_times(
        pd.read_csv(DATA_DIR + "/" + race + EXT_TIMES + EXT_CSV),
        adjustments=record["adjustments"],
    )

    # read the csv, and build a finish-order DataFrame (the "places" artefact)
    record["places"] = process_clubs(
        adjust_positions(
            gender_process(
                pd.read_csv(DATA_DIR + "/" + race + EXT_POSITIONS + EXT_CSV),
                genderdf=genders,
            ),
            adjustments=record["adjustments"],
        ),
        clubdf=teams,
    )

    # Load the meta record
    record["meta"] = pd.read_csv(DATA_DIR + "/" + race + EXT_META + EXT_CSV)

    # Build the club submissions (finish order, per club) DataFrame
    clubSubmissions = load_club_submissions(race=race)

    if clubSubmissions is None:
        logging.error(f"No club submissions for {race}")

    # Do the main results processing:
    #  * Join the times to the finish order
    #  * Apply the club names to the resulting data frame
    #  * do some tidy-up
    try:
        results[race] = process_final_results(
            tidy_results(
                merge_runners(
                    results_merge(times=record["times"], places=record["places"]),
                    clubSubmissions=clubSubmissions,
                    race=race,
                )
            ),
            adjustments=record["adjustments"],
        )
    except Exception as e:
        raise Exception(f"Problem processing race {race}: {e}")

    raceMissingClubs = set(
        get_missing_clubs(results=results[race], submissions=clubSubmissions)
    )
    if len(raceMissingClubs) > 0:
        club_list = ", ".join(f"{club_label(teams, n)}" for n in sorted(raceMissingClubs))
        logging.warning(
            f"Race {race}: no club submission received for: {club_list} "
            f"(results recorded without club data)"
        )
        missingClubs = missingClubs.union(raceMissingClubs)

    pretty_race = race.replace("_", " ")

    # Now we have a results DataFrame, so process the competition results
    (racemeta, teamResults[race], ageCatResults[race]) = calculate_competition_points(
        results=results[race], teams=teams, race=race
    )

    # Produce the CSV outputs

    # core results (the "event results" artefact suffix is unchanged)
    if results[race] is not None:
        resultsPages = export_results(
            results=results[race],
            base_file_name=race,
            suffix=".event.results",
            description=(
                f"Every finisher in {pretty_race} at Event #{event_number}, in "
                "finishing order, with club and age category."
            ),
        )
        # the index keys below ("event", "competition") are the published column
        # names of results index.html — unchanged artefacts
        index.append(
            {
                "event": race,
                "competition": "n/a",
                "gender": "all",
                "results": get_html(resultsPages),
            }
        )
    else:
        raise Exception(f"Unexpectedly no merged results for race {race}")

    eventTotalParticipants += racemeta["totals"]["participants"]

    # ageCategory specific results
    if ageCatResults[race] is not None:
        for gender in ageCatResults[race]:
            resultsHTML[gender] = {}
            for ageCat in ageCatResults[race][gender]:
                # only write files if any data
                if len(ageCatResults[race][gender][ageCat]) > 0:
                    baseFileName = (
                        race + "." + ageCat + "." + GENDER_COMPETITION_MAP[gender]
                    )
                    ageCatResultsPage = export_results(
                        results=ageCatResults[race][gender][ageCat],
                        base_file_name=baseFileName,
                        suffix=".agecat.results",
                        description=(
                            f"{ageCat} {GENDER_COMPETITION_MAP[gender]} "
                            f"placings for {pretty_race} — positions within the "
                            "age category."
                        ),
                    )
                    resultsHTML[gender][ageCat] = (
                        RESULTS_DIR + "/html/" + get_html(ageCatResultsPage)
                    )

                    index.append(
                        {
                            "event": race,
                            "competition": ageCat,
                            "gender": gender,
                            "results": get_html(ageCatResultsPage),
                        }
                    )

                    # index.html row is added here; the per-file write itself
                    # is logged in export_results at DEBUG level

    # team results
    if teamResults[race] is not None:
        for gender in teamResults[race]:
            for ageCat in teamResults[race][gender]:
                if ageCat not in eventMeta:
                    eventMeta[ageCat] = {}

                eventMeta[ageCat][gender] = racemeta[ageCat][gender]

                baseFileName = (
                    race + "." + ageCat + "." + GENDER_COMPETITION_MAP[gender]
                )

                resultPages = export_results(
                    results=teamResults[race][gender][ageCat],
                    base_file_name=baseFileName,
                    suffix=".team.results",
                    description=(
                        f"{ageCat} {GENDER_COMPETITION_MAP[gender]} team scores "
                        f"for {pretty_race} — clubs ranked by total points (lowest wins)."
                    ),
                )

                if GENERATE_PDF:
                    pdfs.append(
                        generate_pdf(
                            ageCat=ageCat,
                            gender=gender,
                            resultshtml=resultsHTML[gender][ageCat],
                            teamhtml=RESULTS_DIR + "/html/" + get_html(resultPages),
                            prefix=f"{event_year}, Event #{event_number} ",
                        )
                    )

                index.append(
                    {
                        "event": race,
                        "competition": ageCat,
                        "gender": gender,
                        "results": get_html(resultPages),
                    }
                )
    else:
        raise Exception(
            f"Unexpectedly no merged results for team results in race {race}"
        )

# Attendance by gender: raw finisher counts (M/F/A/unknown). Non-binary
# runners are counted under "A"; sums to attendance.total.
totalGenderParticipants = attendance_by_gender(results)

# TODO: This all needs refactoring/tidying up
json_write(
    object={
        "races": eventMeta,
        "attendance": {
            "total": eventTotalParticipants,
            "gender": totalGenderParticipants,
        },
    },
    filename=RESULTS_DIR + "/" + "meta.json",
)

missing = pd.DataFrame({"team": list(missingClubs)})


theMissingTeams = missing.join(
    other=teams, on="team", lsuffix="missing", rsuffix="teamDetails"
)

missing_teams = export_results(
    results=theMissingTeams,
    base_file_name="",
    suffix="missingTeamSubmissions",
    description=(
        f"Clubs that had not submitted results for Event #{event_number} "
        "when these pages were generated — results are provisional until "
        "every club is in."
    ),
)

index.append(
    {
        "event": "n/a",
        "competition": "n/a",
        "gender": "n/a",
        "results": get_html(missing_teams),
    }
)

volunteersFile = fetch_volunteers_from_dir(dir=DATA_DIR)
if volunteersFile:
    volunteers = pd.read_csv(volunteersFile)

    volunteers.columns = ["Name", "Role"]

    vols = export_results(
        results=volunteers,
        base_file_name="",
        suffix="volunteers",
        description=(
            f"Everyone who helped make Event #{event_number} happen. Thank you!"
        ),
    )

    index.append(
        {
            "event": "n/a",
            "competition": "n/a",
            "gender": "n/a",
            "results": get_html(vols),
        }
    )
    if GENERATE_PDF:
        pdfs.append(
            generate_single_pdf(
                html=RESULTS_DIR + HTML_DIR + "/" + get_html(vols),
                filename="volunteers",
                summary="Volunteers",
            )
        )

if GENERATE_PDF:
    pdfs.insert(
        0,
        generate_single_pdf(
            html=RESULTS_DIR + HTML_DIR + "/" + get_html(missing_teams),
            filename="missingTeams",
            summary="Team submissions still pending",
        ),
    )

# Render the results index (HTML for the site, markdown for GitHub)

index_sections = build_event_sections(index)
index_title = f"Event #{event_number} results — {event_year}"
index_lede = (
    f"All results for Event #{event_number} of the {event_year} season, "
    "by race, age category and competition."
)
index_site_url = (
    f"https://results.westleague.org.uk/results/provisional/"
    f"{event_year}/{event_number}/html/"
)
pathlib.Path(RESULTS_DIR + HTML_DIR + "/index.html").write_text(
    render_index_html(title=index_title, lede=index_lede, sections=index_sections),
    encoding="utf-8",
)
pathlib.Path(RESULTS_DIR + MARKDOWN_DIR + "/index.md").write_text(
    render_index_markdown(
        title=index_title, lede=index_lede, sections=index_sections,
        site_url=index_site_url,
    ),
    encoding="utf-8",
)

summary = f"""
<h1>Summary</h1>
<p>Combined results PDF. Please see <a href="https://westleague.org.uk">westleague.org.uk</a></p>
<p>Latest results/status at <a href="https://results.westleague.org.uk">results.westleague.org.uk</a></p>
<p>Note results are provisional until all team results received.</p>
<h1>Results</h1>
<p>Results for all races at Event #{event_number} for season {event_year}.</p>
<p>The are presented in the following order:<p>
<ul>
<li>Still pending team submissions</li>
<li>U12: Male, Male Teams, Female, Female Teams</li>
<li>U14: Male, Male Teams, Female, Female Teams</li>
<li>U16: Male, Male Teams, Female, Female Teams</li>
<li>U18: Male, Male Teams, Female, Female Teams</li>
<li>U20: Male, Male Teams, Female, Female Teams</li>
<li>Senior: Male, Male Teams, Female, Female Teams</li>
<li>Master: Male, Male Teams, Female, Female Teams</li>
<li>Overall: Male, Male Teams, Female, Female Teams</li>
<li>Volunteers
</ul>
<p>
"""
if PDF_FOOTER_TIMESTAMP:
    datestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    summary += f"""<h1>Last updated</h1>
<p>This file was last updated at: {datestamp}</p>
"""
if GENERATE_PDF:
    combined_pdf(
        pdf_list=pdfs, target=RESULTS_DIR + PDF_DIR + "/RESULTS.pdf", summary=summary
    )

logging.info(
    f"Result artefacts in {RESULTS_DIR}: per-race event/agecat/team results "
    f"(csv, markdown, html), index.html, meta.json, missingTeamSubmissions.*, "
    f"volunteers.*" + (", PDFs" if GENERATE_PDF else "")
)
step.done(f"{len(results)} races")
exit_if_errors()