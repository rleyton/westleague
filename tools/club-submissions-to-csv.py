#!env python

import logging
from src.utils_config import DATA_DIR, CLUB_SUBMISSIONS, CLUB_PARSED
from src.adapter_excel import fetch_clubs_from_dir, extract_range
from src.utils_functions import fetch_races_from_dir
from src.utils_logging import init_logging, Step, exit_if_errors
import pandas as pd
import pathlib

init_logging()
step = Step("Parse club submissions", f"{DATA_DIR}/{CLUB_SUBMISSIONS}")

pathlib.Path(DATA_DIR + "/" + CLUB_PARSED).mkdir(parents=True, exist_ok=True)

process_dir = f"{DATA_DIR}/{CLUB_SUBMISSIONS}"
clubSubmissions = fetch_clubs_from_dir(process_dir)

races = fetch_races_from_dir(DATA_DIR)
club_files = 0
submissions_written = 0
for club, filename in clubSubmissions:
    club_files += 1
    try:
        logging.debug(f"Processing club {club} from {filename}")
        sheet = pd.read_excel(
            io=DATA_DIR + "/" + CLUB_SUBMISSIONS + "/" + filename,
            sheet_name="Submission",
        )
        club_submissions = 0
        for race in races:
            clubData = extract_range(sheet, race)
            if clubData is not None:
                logging.debug(f"Club {club} {race}: {len(clubData)} records")
                clubData.to_csv(
                    DATA_DIR + "/" + CLUB_PARSED + "/" + club + "." + race + ".csv",
                    index=True,
                )
                club_submissions += 1
                submissions_written += 1
        if club_submissions == 0:
            logging.info(f"No submissions found in {filename}")
    except ValueError as e:
        logging.error(f"Error processing {filename} for club {club}: {e}")

logging.info(
    f"Parsed {club_files} club files, wrote {submissions_written} race submissions to "
    f"{DATA_DIR}/{CLUB_PARSED}"
)
step.done()
exit_if_errors()
