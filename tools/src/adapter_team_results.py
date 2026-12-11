import pandas as pd
import numpy as np
from .utils_functions import fetch_results_filenames
import logging


def load_club_results(dir: str | None = None):
    # reads the per-race committed artefact files (".team.results.csv" stems)
    clubResultFiles = fetch_results_filenames(dir)
    eventResults = {}
    for race in clubResultFiles:
        logging.debug(f"Loading {race['filename']}")
        clubResult = pd.read_csv(race["filename"])
        if race["agecat"] not in eventResults:
            eventResults[race["agecat"]] = {}
        eventResults[race["agecat"]][race["gender"]] = clubResult

    return eventResults


def extract_race_results(
    allEvents: dict | None = None, requiredAgeCat: str | None = None, requiredGender: str | None = None
):
    """Fetch ALL of the relevant races from the structure, return as list"""
    results = {}
    for event in allEvents:
        try:
            results[event] = allEvents[event][requiredAgeCat][requiredGender]
        except KeyError:
            logging.warning(f"No results found for {requiredAgeCat}:{requiredGender}")
            
    return results


def calculate_team_standings(
    raceResults: dict | None = None,
    eventMeta: dict | None = None,
    ageCat: str | None = None,
    gender: str | None = None,
):
    """For the results we have, roll up the results"""
    table = {}
    for race in raceResults:
        for index, teamResult in raceResults[race].iterrows():
            team = teamResult["team"]
            teamPoints = int(teamResult["totalPoints"])
            if race not in table:
                table[race] = {}

            table[race][team] = teamPoints

    results = pd.DataFrame(table)

    results["Total"] = 0
    clubParticipationColumns = ["club", "participations"]
    clubParticipations = None
    for race in raceResults:
        raceMeta = eventMeta[race]["races"][ageCat][gender]

        participantMeta = pd.DataFrame(
            raceMeta["clubparticipation"].items(), columns=clubParticipationColumns
        )
        # cast to int
        participantMeta["club"] = participantMeta["club"].astype("int64")
        participantMeta.set_index("club")

        if clubParticipations is None:
            clubParticipations = participantMeta
        else:
            clubParticipations = pd.concat(
                [clubParticipations, participantMeta], axis=0
            )

        noParticipantsPenalty = raceMeta["penalty"] * raceMeta["counters"]
        results.iloc[:, race - 1] = (
            results.iloc[:, race - 1].replace(np.nan, noParticipantsPenalty).astype(int)
        )
        results["Total"] = results["Total"] + results.iloc[:, race - 1].astype(int)

    totalParticipations = clubParticipations.groupby(["club"], as_index=False).sum()
    # the "competition"/"gender" columns below are committed artefact column
    # names (published participation breakouts); the ageCat values they hold
    # change only with the artefact decision
    totalParticipations["competition"], totalParticipations["gender"] = [
        ageCat,
        gender,
    ]
    # Sort by total, breaking ties on club number (the index) so the row order
    # is a pure function of the data. Same unstable-quicksort tie problem as the
    # event team results (adapter_points); club number ascending is a PROVISIONAL
    # tie-break that NEEDS PROPER REVIEW (the league publishes no tie rule — see
    # the note in adapter_points). The temporary "_club" column is dropped again
    # so the output frame (columns and club-number index) is unchanged.
    results = (
        results.assign(_club=results.index)
        .sort_values(by=["Total", "_club"])
        .drop(columns="_club")
    )
    return (results, totalParticipations)
