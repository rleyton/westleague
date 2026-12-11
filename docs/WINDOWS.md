# Running on Windows

How to run the results pipeline and test suite on a Windows machine, and
what (little) work is required to support it properly.

## Short answer

The pipeline and tests are portable today: the processing code builds paths
with forward slashes (which Windows accepts), and every dependency
(pandas, openpyxl, pypdf, pdfkit, pytest) installs from Windows wheels.
Two things need attention:

1. **Git line endings** — configure `core.autocrlf` before the first clone
   or checkout (step 2 below), or byte-identical regression checks will
   fail on CRLF-converted files.
2. **PDF generation** — needs a `wkhtmltopdf`-compatible executable, for
   which there is no Windows equivalent of the macOS PDFKiln shim (see
   [MACOS.md](MACOS.md)). Either
   set `GENERATE_PDF=false` (recommended) or install an archived
   wkhtmltopdf binary (see [PDFs](#pdfs)).

## Setup (PowerShell)

1. **uv** — the only prerequisite; it provisions Python itself:

   ```powershell
   winget install astral-sh.uv
   ```

   (or the PowerShell installer:
   `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`).
   Python 3.14 is required, but you do not install it by hand: `uv sync`
   (step 3) downloads a managed CPython 3.14 if the machine has no
   suitable one.

2. **Git line endings** — the repo's CSV/HTML artefacts must keep LF
   endings in the working tree, or the integration tests' byte-identical
   comparisons (and the determinism guarantee for committed outputs) break:

   ```powershell
   git config --global core.autocrlf input
   ```

   (`input` = commit LF, check out LF. Do this *before* cloning; if you
   have already cloned with the default settings, re-checkout the working
   tree after changing it.)

3. **Dependencies**:

   ```powershell
   uv sync
   ```

4. **Configuration**:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   Set `PROCESS_YEAR`/`PROCESS_EVENT` as usual, and — since there is no
   PDF shim on Windows — add `GENERATE_PDF=false` unless you have installed
   a wkhtmltopdf binary (below).

## Running

The `Makefile` gives a single entry point (`make` = the full pipeline;
`make test` = the suite), but Windows has no built-in `make` — install GNU
make (eg. via MSYS2 or Chocolatey) if you want to use it. Everything works
without it, using the same commands as elsewhere (from the repo root):

```powershell
uv run python ./tools/event-to-csv.py
uv run python ./tools/club-submissions-to-csv.py
uv run python ./tools/process-results.py
uv run python ./tools/team-results.py
```

and the test suite:

```powershell
uv run pytest
```

To run ruff and ty automatically on every commit, install the
pre-commit hooks once per clone (works fine from git-bash or PowerShell).
The test suite is not run locally on commit — it runs in CI:

```powershell
uv run pre-commit install
```

The integration tests work as-is: they copy the tracked 2026-27 event 1
submissions into a scratch workbench under the user temp directory and run
the pipeline there with `GENERATE_PDF=false`.

The tools print a compact log as they run: step banners with timings,
per-file counts, and any problems found. `WARNING` lines are data issues to
chase (usually clubs that haven't submitted yet); `ERROR` means the tool
itself failed and it exits non-zero. Set `LOG_LEVEL=DEBUG` (PowerShell:
`$env:LOG_LEVEL = "DEBUG"; uv run python ./tools/process-results.py`) for
per-record/per-file detail.

## PDFs

`process-results.py` generates PDFs via `pdfkit`, which shells out to a
`wkhtmltopdf` executable. The original project is discontinued; on macOS a
compatible shim is provided by
[PDFKiln](https://github.com/pdfkiln/pdfkiln) (Homebrew — macOS only; see
[MACOS.md](MACOS.md#pdfs)).

On Windows you have two options:

- **Skip PDFs (recommended):** `GENERATE_PDF=false` in `.env`. Everything
  else — CSVs, markdown, HTML, league tables — is generated exactly the
  same.
- **Install wkhtmltopdf anyway:** archived 0.12.6 installers are still
  distributed (the project's own SourceForge page is offline; several
  mirrors remain). Unofficial, discontinued software — use at your own
  risk. As long as a `wkhtmltopdf` binary is on your `PATH`, `pdfkit` will
  find it and PDFs will be generated normally.

## VS Code

`.vscode/settings.json` points the interpreter at
`${workspaceFolder}/.venv/bin/python` — a POSIX-shaped path. `uv sync`
creates `.venv` as a real directory (no symlink dance), but on Windows the
interpreter lives at `.venv\Scripts\python.exe`, so:

- The quick way: open the command palette (`Ctrl+Shift+P`) → *Python:
  Select Interpreter* → choose `.venv\Scripts\python.exe` (created by
  `uv sync`).
- Or edit `python.defaultInterpreterPath` per machine to
  `${workspaceFolder}/.venv/Scripts/python.exe`.

## What full support would require

Nothing blocks day-to-day use; proper first-class support would mean:

1. A `.gitattributes` pinning `* text=auto eol=lf` (or equivalent) so line
   endings no longer depend on each machine's git config.
2. A platform-aware interpreter path in `.vscode/settings.json` (VS Code
   settings are not conditional, so realistically: document both paths and
   let each machine pick).
3. A decision on the Windows PDF story: ship `GENERATE_PDF=false` as the
   documented default on Windows, or bless an archived wkhtmltopdf binary.