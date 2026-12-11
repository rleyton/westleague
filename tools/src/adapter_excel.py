import pandas as pd
import os
import glob
import re
from .utils_consts import (
    SheetColumns,
    SheetType,
    DataStart,
    NAMES_GENDER_AGECAT,
    NAMES_GENDER,
)

# Club submissions are named "<clubnumber>.<anything>.xlsx" (eg. 3.brr.xlsx,
# 42.newton.xlsx); the leading club number is the only stable naming
# convention. This pattern keeps the event workbook (event.xlsx) and other
# stray files in the submissions directory out of club processing.
CLUB_FILE_RE = re.compile(r"^\d+\.")


def fetch_clubs_from_dir(dir: str | None = None):
    clubs = None
    if dir is not None:
        clubs = []
        for event in glob.glob(dir + "/*.xlsx"):
            filename = os.path.basename(event)
            if not CLUB_FILE_RE.match(filename):
                continue
            club = filename.split(".")[0]
            clubs.append((club, filename))
        # deterministic processing order: ascending club number (the leading
        # digits of the filename), then filename for a stable tie-break
        clubs.sort(key=lambda item: (int(item[0]), item[1]))
    return clubs


def extract_range(sheet, race):
    if sheet is not None and race is not None:
        columnsWide = SheetType[race]
        columnStart = SheetColumns[race]

        # TODO: better rule?
        dataSlice = sheet.loc[DataStart - 1 :]

        dataRange = (
            dataSlice[dataSlice.columns[columnStart - 1 : columnStart + columnsWide]]
            .dropna(how="all")
            .reset_index()
        )

        # check if it's all NaN
        if dataRange.iloc[:, 0].isnull().values.sum() >= len(dataRange):
            return None
        else:
            returnRange = pd.DataFrame()

            returnRange["names"] = dataRange[dataRange.columns[1]]

            if columnsWide >= NAMES_GENDER:
                returnRange["gender"] = dataRange[dataRange.columns[2]]

            if columnsWide >= NAMES_GENDER_AGECAT:
                returnRange["agecat"] = dataRange[dataRange.columns[3]]

            # reindex so it's zero indexed, don't care about previous index
            return returnRange.reset_index(drop="index")
