#!env python

from dotenv import dotenv_values
import logging
from src.adapter_event_excel import (
    load_event_workbook,
    load_volunteers,
    load_results,
)
from src.utils_consts import META_EVENT
from src.utils_config import DATA_DIR, EVENT_WORKBOOK
import pandas as pd
import pathlib

logging.basicConfig(level=logging.INFO)
config = dotenv_values(".env")

workbook = load_event_workbook(EVENT_WORKBOOK)

results = []
volunteers = []

# Create output dir
pathlib.Path(DATA_DIR).mkdir(parents=True, exist_ok=True)

# Load the worksheets
for worksheet in workbook.worksheets:
    logging.info(f"Processing worksheet: {worksheet.title}")
    if worksheet.title in config["IGNORE_SHEETS"].split(","):
        logging.debug("Ignoring as in IGNORE_SHEETS")
        continue
    if worksheet.title in config["VOLUNTEER_SHEETS"]:
        logging.debug("Volunteer sheet")
        volunteers.append(worksheet)
    else:
        logging.debug("Results sheet")
        results.append(worksheet)

logging.info("Loading volunteers")
# Wrangle the worksheets
volunteers = load_volunteers(volunteers)
logging.info("Loading results")
race_results = load_results(results)

# Process the event volunteers
volunteers = pd.DataFrame({"volunteers": volunteers})
volunteers.to_csv(DATA_DIR + "/" + "volunteers.csv", index=True)
logging.info("Processing volunteers")

# Wrangle each of the race data sets
for race in race_results:
    (meta, times, club_codes) = race_results[race]

    race_name = meta[META_EVENT].replace(" ", "_").replace(",", "-")
    logging.info(f"Processing race: {race_name}")

    times = pd.DataFrame({"times": times})
    # TODO: Sanity check time sequence
    times.to_csv(DATA_DIR + "/" + race_name + ".times.csv", index=True)

    # the "team" column holds Club Codes (committed artefact column name)
    places = pd.DataFrame({"team": club_codes})
    places.to_csv(DATA_DIR + "/" + race_name + ".places.csv", index=True)

    # pandas 1.x sorted the index when a DataFrame column was built from a
    # dict; pandas 2 preserves the dict's insertion order instead. The
    # committed meta CSVs were generated with the sorted order, so make the
    # sort explicit to keep regenerated output byte-identical.
    meta = pd.DataFrame({"meta": meta}).sort_index()
    meta.to_csv(DATA_DIR + "/" + race_name + ".meta.csv", index=True)


logging.info("Finished")