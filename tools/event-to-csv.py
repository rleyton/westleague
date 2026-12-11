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
from src.utils_logging import init_logging, Step, exit_if_errors
import pandas as pd
import pathlib

init_logging()
config = dotenv_values(".env")

step = Step("Ingest event workbook", str(EVENT_WORKBOOK))

workbook = load_event_workbook(EVENT_WORKBOOK)

results = []
volunteers = []

# Create output dir
pathlib.Path(DATA_DIR).mkdir(parents=True, exist_ok=True)

ignore_sheets = [s.strip() for s in (config.get("IGNORE_SHEETS") or "").split(",")]
volunteer_sheets = [s.strip() for s in (config.get("VOLUNTEER_SHEETS") or "").split(",")]

# Load the worksheets
for worksheet in workbook.worksheets:
    if worksheet.title in ignore_sheets:
        logging.debug("Ignoring worksheet %r (IGNORE_SHEETS)", worksheet.title)
        continue
    if worksheet.title in volunteer_sheets:
        logging.debug("Volunteer sheet: %r", worksheet.title)
        volunteers.append(worksheet)
    else:
        logging.debug("Results sheet: %r", worksheet.title)
        results.append(worksheet)

logging.debug("Loading volunteers")
volunteers = load_volunteers(volunteers)
logging.debug("Loading results")
race_results = load_results(results)

files_written = 0

# Process the event volunteers
volunteers = pd.DataFrame({"volunteers": volunteers})
volunteers.to_csv(DATA_DIR + "/" + "volunteers.csv", index=True)
files_written += 1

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
    files_written += 3

logging.info(f"Wrote {files_written} files to {DATA_DIR}")
step.done()
exit_if_errors()
