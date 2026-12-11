# Makefile — single entry point for processing a West District XC League event.
#
# Everything is driven by .env (PROCESS_YEAR, PROCESS_EVENT); see
# .env.example for the template. Run the targets from the repo root:
#
#   make          # do everything: run the full processing pipeline
#   make test     # run the test suite
#   make lint | typecheck   # ruff linting / ty type checking
#   make ingest | results | standings   # individual steps
#   make fetch  # fetch new club submissions from the website (ARGS="--dry-run")
#   make clean    # remove generated results for this .env configuration
#   make hooks    # install the pre-commit hooks (ruff, ty)
#
# Windows: `make` is not built in — install GNU make via chocolatey or
# msys2, or run the tools directly (see docs/WINDOWS.md).

# Run the pipeline tools through uv so the project virtualenv is used.
PY = uv run python

# Do everything: run the full processing pipeline (ingest, results, standings).
# This is the default target, so `make` on its own runs it. The test suite is
# a separate target (`make test`) and is deliberately NOT part of the default.
process: ingest results standings

# Ingest the event workbook and the club submissions into CSVs.
ingest: check-env
	@$(PY) ./tools/event-to-csv.py
	@$(PY) ./tools/club-submissions-to-csv.py

# Fetch new club Submission workbooks from the website (rsync over SSH; reads
# the upload log + form userdata). Defaults to uploads since the last run —
# pass --since to backfill, --dry-run to preview, --help for all flags:
#   make fetch ARGS="--dry-run"   make fetch ARGS="--since 2026-11-01"
fetch:
	$(PY) ./tools/fetch-submissions.py $(ARGS)

# Merge timing data, finish places and club submissions into event results.
results: check-env
	@$(PY) ./tools/process-results.py

# Aggregate the season's events into the league standings.
standings: check-env
	@$(PY) ./tools/team-results.py

# Remove the generated results for the current .env configuration: the event
# outputs (results/provisional/<year>/<event>/) and the season standings
# (results/provisional/<year>/teamStandings/). The inputs — event workbook,
# club submissions, adjustments and the ingested CSV/club-parsed data — are
# never touched.
#
# The generated files are committed artefacts, so clean refuses to remove
# anything with uncommitted modifications or untracked files; commit, stash or
# remove those first. Afterwards, `make` regenerates the outputs, or
# `git checkout -- results` restores them.
clean: check-env
	@if ! command -v git >/dev/null 2>&1 || ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then \
		echo "error: clean requires a git working tree (to protect uncommitted changes)"; \
		exit 1; \
	fi
	@set -- $$($(PY) -c "from dotenv import dotenv_values; v = dotenv_values('.env'); print(v['PROCESS_YEAR'], v['PROCESS_EVENT'])"); \
	year=$$1; event=$$2; \
	if [ -z "$$year" ] || [ -z "$$event" ]; then \
		echo "error: could not read PROCESS_YEAR/PROCESS_EVENT from .env"; \
		exit 1; \
	fi; \
	targets="results/provisional/$$year/$$event results/provisional/$$year/teamStandings"; \
	dirty=$$(git status --porcelain -- $$targets | grep -vE '^ ?D' || true); \
	if [ -n "$$dirty" ]; then \
		echo "error: refusing to remove generated files with uncommitted changes or untracked files:"; \
		echo "$$dirty"; \
		echo "commit, stash or remove them first"; \
		exit 1; \
	fi; \
	for t in $$targets; do \
		if [ -d "$$t" ]; then \
			count=$$(find "$$t" -type f | wc -l | tr -d ' '); \
			rm -rf "$$t"; \
			echo "removed $$t ($$count files)"; \
		else \
			echo "nothing to remove: $$t"; \
		fi; \
	done; \
	rmdir "results/provisional/$$year" 2>/dev/null || true

# Install the pre-commit hooks into .git/hooks (ruff, ty on every
# commit). Run once per clone; hooks themselves come from uv.lock.
hooks:
	uv run pre-commit install

# Run the test suite.
test:
	uv run pytest

# Run the linter (ruff) and the type checker (ty). Both are configured in
# pyproject.toml; ty's pre-existing diagnostics are baselined in
# ty-baseline.json, so these fail only on NEW findings.
lint:
	uv run ruff check .

typecheck:
	uv run ty check

# Fail clearly if .env is missing or the season/event are not set. The tools
# read these from .env (see tools/src/utils_config.py).
check-env:
	@test -f .env || { echo "error: no .env file - create it with: cp .env.example .env"; exit 1; }
	@grep -Eq '^[[:space:]]*(export[[:space:]]+)?PROCESS_YEAR[[:space:]]*=' .env || { echo "error: PROCESS_YEAR is not set in .env"; exit 1; }
	@grep -Eq '^[[:space:]]*(export[[:space:]]+)?PROCESS_EVENT[[:space:]]*=' .env || { echo "error: PROCESS_EVENT is not set in .env"; exit 1; }

# Show the available targets.
help:
	@echo "West District XC League - results pipeline"
	@echo ""
	@echo "Targets (run from the repo root):"
	@echo "  make            do everything: run the full processing pipeline"
	@echo "  make ingest     event workbook + club submissions -> CSVs"
	@echo "  make results    merge -> event results"
	@echo "  make standings  aggregate -> league standings"
	@echo "  make fetch      fetch new club submissions from the website (ARGS=...)"
	@echo "  make clean      remove generated results for this configuration"
	@echo "  make hooks      install the pre-commit hooks (ruff, ty)"
	@echo "  make test       run the test suite"
	@echo "  make lint       run ruff (linting)"
	@echo "  make typecheck  run ty (type checking)"
	@echo ""
	@echo "Driven by .env (PROCESS_YEAR, PROCESS_EVENT); see .env.example."

.PHONY: process ingest results standings fetch clean test lint typecheck check-env help hooks

# The pipeline steps have a strict order; never run them in parallel.
.NOTPARALLEL: