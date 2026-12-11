import logging
import re
import datetime


def adjust_positions(positions, adjustments):
    if positions is not None and adjustments is not None:
        for index, row in adjustments.iterrows():
            # most commonly we're going to be inserting a time, based on another

            if row["dataset"] == "places":
                # adjustments reference the "places" dataset: the artefact name
                # for the positions data (committed .places.csv stems)

                if row["action"] == "change":
                    # records will be by position,  not 0 indexed, so subtract 1
                    recordNum = int(row["recordno"]) - 1
                    curTeam = positions.at[recordNum, "team"]
                    positions.at[recordNum, "team"] = re.sub(
                        r"\d+", str(row["adjustment"]), curTeam
                    )
                    newVal = positions.at[recordNum, "team"]
                    logging.info(
                        f"Changing recorded club code for position {recordNum} from {curTeam} to {newVal}"
                    )
                elif row["action"] == "remove":
                    logging.debug("Adjustment 'remove' for places is ignored")
                elif row["action"] in ["insert", "add"]:
                    logging.debug("Adjustment 'add' for places is ignored")
                else:
                    logging.debug(f"Adjustment of {row['adjustment']} ignored")

        return positions
    else:
        return positions


def check_time_sequence(results):
    previousTime = datetime.datetime.strptime("00:00:00", "%H:%M:%S")
    for index, row in results.iterrows():
        theTime = datetime.datetime.strptime(row["times"], "%H:%M:%S")
        if theTime < previousTime:
            raise Exception(f"Time sequence issue at position {row['position']}")
        else:
            previousTime = theTime

    return True


def check_gender_match(results):
    for index, row in results.iterrows():
        codeGender = str(row["team"][-1:]).upper()
        runnerGender = str(row["gender"]).upper()
        if runnerGender != codeGender:
            raise Exception(f"Gender does not match at: {row['position']}")

    return True


def process_final_results(results, adjustments):
    if results is not None and adjustments is not None:
        for index, row in adjustments.iterrows():
            # most commonly we're going to be inserting a time, based on another
            # logging.debug(f"Processing adjustment {index}")

            if row["dataset"] == "results":
                # get as vars for easier reference, ditto adjustment for zero index

                if row["action"] == "dnf":
                    # TODO: name match?
                    record = row["recordno"]

                    logging.info(f"Remove finishing position {record}")
                    # zero index adjustment
                    results = results.drop([record - 1])

                    results["position"] = results["position"].apply(
                        lambda x: x - 1 if x >= record else x
                    )

                else:
                    logging.debug(f"Adjustment of {row['adjustment']} ignored")

    check_time_sequence(results)
    check_gender_match(results)
    return results
