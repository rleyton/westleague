# Reference data

* [clubs.csv](clubs.csv) - clubs in allocated club number order. The `Aliases` column holds pipe-separated alternative names (eg. `Bellahouston RR` ← `bellahouston road runners|bella road runners`); used by `tools/fetch-submissions.py` to match club submissions to clubs when the uploaded filename / form entry doesn't match the canonical name. Append new aliases to the row for the club as they are identified.
* [clubs.byname.csv](clubs.byname.csv) - clubs in name order, for convenience, produced via: `xsv sort -s "Club name" clubs.csv > clubs.byname.csv`
* [genders.csv](genders.csv) - the genders processed by the results
