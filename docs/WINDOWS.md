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
   which there is no Windows equivalent of the macOS PDFKiln shim. Either
   set `GENERATE_PDF=false` (recommended) or install an archived
   wkhtmltopdf binary (see [PDFs](#pdfs)).

## Setup (PowerShell)

1. **Python 3.11** — install from [python.org](https://www.python.org/downloads/)
   and tick *Add python.exe to PATH* in the installer. (3.11 is required;
   other versions are not tested.)

2. **Git line endings** — the repo's CSV/HTML artefacts must keep LF
   endings in the working tree, or the integration tests' byte-identical
   comparisons (and the determinism guarantee for committed outputs) break:

   ```powershell
   git config --global core.autocrlf input
   ```

   (`input` = commit LF, check out LF. Do this *before* cloning; if you
   have already cloned with the default settings, re-checkout the working
   tree after changing it.)

3. **pipenv and dependencies**:

   ```powershell
   pip install pipenv
   pipenv install --dev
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
pipenv run python ./tools/event-to-csv.py
pipenv run python ./tools/club-submissions-to-csv.py
pipenv run python ./tools/process-results.py
pipenv run python ./tools/team-results.py
```

and the test suite:

```powershell
pipenv run pytest
```

The integration tests work as-is: they copy the tracked 2026-27 event 1
submissions into a scratch workbench under the user temp directory and run
the pipeline there with `GENERATE_PDF=false`.

## PDFs

`process-results.py` generates PDFs via `pdfkit`, which shells out to a
`wkhtmltopdf` executable. The original project is discontinued; on macOS a
compatible shim is provided by
[PDFKiln](https://github.com/pdfkiln/pdfkiln) (Homebrew — macOS only).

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
`${workspaceFolder}/.venv/bin/python`, and the setup docs suggest symlinking
pipenv's virtualenv to `.venv` (`ln -s "$(pipenv --venv)" .venv`) — both
are POSIX-shaped. On Windows:

- The quick way: open the command palette (`Ctrl+Shift+P`) → *Python:
  Select Interpreter* → choose the pipenv virtualenv (find its path with
  `pipenv --venv`).
- Or edit `python.defaultInterpreterPath` per machine, e.g.
  `${workspaceFolder}/.venv/Scripts/python.exe` after creating a junction:

  ```powershell
  cmd /c mklink /J .venv (pipenv --venv)
  ```

  (Note the interpreter is then `.venv\Scripts\python.exe`, not
  `.venv/bin/python`, so the committed setting still needs adjusting.)

## What full support would require

Nothing blocks day-to-day use; proper first-class support would mean:

1. A `.gitattributes` pinning `* text=auto eol=lf` (or equivalent) so line
   endings no longer depend on each machine's git config.
2. A platform-aware interpreter path in `.vscode/settings.json` (VS Code
   settings are not conditional, so realistically: document both paths and
   let each machine pick).
3. A decision on the Windows PDF story: ship `GENERATE_PDF=false` as the
   documented default on Windows, or bless an archived wkhtmltopdf binary.