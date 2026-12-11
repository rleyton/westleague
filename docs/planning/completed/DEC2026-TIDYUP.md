Must haves:
- All submissions for an event (ie. excel files from clubs (clubnum-something.xlsx), and the main event.xlsx) should be processed from the club-submissions subdirectory (eg./Users/richard/dev/westleague/data/2026-27/1/club-submissions)
- Integration tests are created and run. Use the data from the 2026-27 event 1 submissions for this. These should be self-contained (ie. not overwrite any data)
- Unit Test suite runs locally, and on github, with >=85% code coverage. Fix remaining coverage tests.

Nice to haves:
- simple guide document for processing a new event (eg. event #2 in 2026-27)
- Documentation is up to date


Next:
- Create a single-entry-point for processing an event (eg. Makefile?) rather than the pipeline as now (ie. pipenv run python ....). should be easy! — done 2026-12-10: `make` (see Makefile, docs/PROCESSING-A-NEW-EVENT.md)
- Identify options for how to 'control' how the github CI runs and generates ACTUAL RESULTS automatically (ie. on submission on a new-event results branch). Perhaps a control file for years to automatically process (so previous years/events aren't processed in this way) — done 2026-12-10: options in docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md (revised 2026-12-11 into the execution plan after owner decisions)
- Review the README.md and the per-event summary (see also README.2025-26.md, README.2024-25.md). Ensure it is detailed and comprehensive. Add a note in AGENTS.md for how to add a new block when a new event is added, and also how to 'archive' the current season for when we start 2027-28. — done 2026-12-10: READMEs reviewed/fixed; AGENTS.md "Season documentation" notes added


Owner to action:
- event timing sheets from previous seasons, and relax the github rule so they can be processed
