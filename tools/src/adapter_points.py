import pandas as pd
import numpy as np
import logging
from .utils_consts import (
    PENALTY_POINTS,
    AgeCatCounterOverrides,
    DEFAULT_COUNTERS,
    GENDER_COMPETITIONS,
    NONBINARY,
    OVERALL,
)


def get_club_counters(ageCat):
    if ageCat in AgeCatCounterOverrides:
        return AgeCatCounterOverrides[ageCat]
    else:
        return DEFAULT_COUNTERS


def get_race_agecats(race):
    # from eg. U20-Senior-Masters_Combined
    # return a list of agecats in upper case
    if race is not None:
        agepart = race.upper().split("_")[0]

        if "-" in agepart:
            agecats = agepart.split("-")
        else:
            agecats = [agepart]

        # normalise filename MASTERS to MASTER to match the agecat
        if "MASTERS" in agecats:
            agecats.remove("MASTERS")
            agecats.append("MASTER")

        # we have a special case for seniors with the overall age category
        if "SENIOR" in agecats:
            agecats.append(OVERALL)

        return agecats
    else:
        raise Exception("get_race_agecats: race is None")


def extract_club_results(results, club):
    # we want a DataFrame back
    return results[results["clubnumber"] == club]


def extract_filtered_results(results=None, ageCat=None, gender=None):
    if results is None:
        raise Exception("Cannot filter empty result set")
    # get Age Category results
    if ageCat is not None:
        ageCatResults = results[results["AgeCat"] == ageCat]
    else:
        ageCatResults = results


    # extract the matching gender records
    if gender is not None:
        if gender == 'F':
            genderResults = ageCatResults[ageCatResults["gender"] == gender].reset_index()
        else:
            genderResults = ageCatResults[ageCatResults["gender"].isin(['M','A'])].reset_index()
    else:
        genderResults = ageCatResults.reset_index()

    # preserve the finish position column
    genderResults["finishPosition"] = genderResults["position"]

    genderResults["position"] = genderResults.index + 1

    return genderResults


def calculate_club_points(club, clubResults, maxCounters, penaltyPoints):
    # sum up the points for first N counters
    countingResults = clubResults.head(maxCounters)

    # how many results?
    clubCounters = len(countingResults)

    # what were the finisher positions
    clubFinishers = ",".join(
        clubResults.head(maxCounters)["position"].astype("string").values.tolist()
    )
    totalFinishers = len(clubResults)
    # base club points
    clubPoints = countingResults["position"].sum()

    clubPenalty = 0
    if clubCounters < maxCounters:
        # fewer than the maxCounters, so calculate penalty
        clubPenalty = (maxCounters - clubCounters) * penaltyPoints

    teamResult = {
        "team": club,
        "finisherPositions": clubFinishers,
        "teamPoints": clubPoints,
        "penaltyPoints": clubPenalty,
        "totalPoints": clubPoints + clubPenalty,
        "totalFinishers": totalFinishers,
    }
    # the dict keys above are committed-artefact column names (teamPoints &c.) —
    # they change only with the artefact-rename decision
    # return a tuple of total points, counters used, and penalty part
    # return (countingResults.sum()+clubPenalty, clubCounters, clubPenalty)
    df = pd.DataFrame(teamResult, index=[club])
    return df


def calculate_competition_points(results, teams, race):
    competitionAgeCats = get_race_agecats(race)

    competitionPoints = {}
    # reference = { 'penalty':{}, 'participants':{}, 'counters':{}}
    reference = {}
    reference["totals"] = {}
    reference["totals"]["participants"] = len(results)
    reference["totals"]["gender"] = {}
    competitionResults = {}
    # for each gender competition
    for gender in GENDER_COMPETITIONS:
        competitionPoints[gender] = {}
        competitionResults[gender] = {}
        reference["totals"]["gender"][gender] = 0

        # reference['penalty'][gender] = {}
        # reference['participants'][gender] = {}
        # for each age category in each set of results
        for ageCat in competitionAgeCats:
            logging.debug(f"Processing {gender}:{ageCat} in {race}")

            if ageCat not in reference:
                reference[ageCat] = {}

            reference[ageCat][gender] = {}

            maxCounters = get_club_counters(ageCat=ageCat)

            competitionPoints[gender][ageCat] = None

            if ageCat == OVERALL:
                # For overall competition, don't filter on ageCat
                ageCatResults = extract_filtered_results(results=results, gender=gender)
            else:
                # get the results for that age category
                ageCatResults = extract_filtered_results(
                    results=results, ageCat=ageCat, gender=gender
                )

            competitionResults[gender][ageCat] = ageCatResults.drop(["index"], axis=1)

            # how many took part
            totalParticipants = len(ageCatResults)

            # what the penalty points are
            penaltyPoints = totalParticipants + PENALTY_POINTS

            # build reference structure
            reference[ageCat][gender]["penalty"] = penaltyPoints
            reference[ageCat][gender]["participants"] = totalParticipants
            reference["totals"]["gender"][gender] += totalParticipants
            reference["totals"]["gender"][NONBINARY] = len(results["gender"][results["gender"]==NONBINARY])
            reference[ageCat][gender]["counters"] = maxCounters
            reference[ageCat][gender]["clubparticipation"] = (
                ageCatResults.groupby("clubnumber").count()["position"].to_dict()
            )

            # Work through all the clubs we know about
            for club in teams.index:
                # get their results
                clubResults = extract_club_results(ageCatResults, club)

                # work out their points, and how many constituted
                clubResult = calculate_club_points(
                    club=club,
                    clubResults=clubResults,
                    maxCounters=maxCounters,
                    penaltyPoints=penaltyPoints,
                )

                # note the gender of the final results so it appears in final
                # (the "team"-keyed dict below holds artefact column names)
                teamResult = clubResult
                teamResult["gender"] = gender

                if competitionPoints[gender][ageCat] is None:
                    competitionPoints[gender][ageCat] = teamResult
                else:
                    competitionPoints[gender][ageCat] = pd.concat(
                        [competitionPoints[gender][ageCat], teamResult], ignore_index=0
                    )

            # Sort by total points, breaking ties on club number (the "team"
            # column) so the row order is a pure function of the data. Previously
            # this sorted on
            # "totalPoints" alone with pandas' unstable quicksort, so tied clubs
            # came out in an arbitrary, environment-dependent order (this made the
            # committed results non-reproducible and broke the regression test in
            # CI). PROVISIONAL tie-break — the league publishes no rule for ties,
            # so club number ascending is a deterministic placeholder that NEEDS
            # PROPER REVIEW: agree the real rule (e.g. a countback, head-to-head,
            # or tied clubs sharing a position), document it, and regenerate the
            # affected results if it differs.
            points = tidy_points(
                competitionPoints[gender][ageCat]
                .sort_values(by=["totalPoints", "team"])
                .join(other=teams, on="team")
            )

            # is there a points table
            if points is not None:
                logging.debug(f"Recording results for {gender}:{ageCat}")
                competitionPoints[gender][ageCat] = points
            else:
                logging.debug(f"Disposing empty results for {gender}:{ageCat}")
                # remove the working data
                del competitionPoints[gender][ageCat]

    return (reference, competitionPoints, competitionResults)


def get_all_possible_columns(results):
    idealCols = [
        "Club name",
        "team",
        "gender",
        "finisherPositions",
        "teamPoints",
        "penaltyPoints",
        "totalPoints",
        "totalFinishers",
        "Website",
    ]
    columns = []
    for col in idealCols:
        if col in results:
            columns.append(col)
    return columns


def tidy_points(results=None):
    if results is not None:
        # check if there are no results in the data set
        if results["totalFinishers"].sum() == 0:
            return None
        availCols = get_all_possible_columns(results)
        provisionalResults = results[availCols]
        provisionalResults.insert(
            loc=0, column="position", value=np.arange(len(results)) + 1
        )
        returnResults = provisionalResults[provisionalResults["totalFinishers"] > 0]
        return returnResults
    else:
        return None
