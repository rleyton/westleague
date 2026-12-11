# Running on macOS

How to run the results pipeline and test suite on a Mac (Apple Silicon or
Intel). macOS is the primary development platform for this project — the
quick start in [DEVELOPMENT.md](DEVELOPMENT.md) works as-is — and this page
collects the few platform specifics in one place.

## Short answer

Everything runs natively on macOS: the pipeline, the tests and PDF
generation. The only setup of note is the Xcode Command Line Tools (for
`git` and `make`) and — for PDF output only — the PDFKiln Homebrew shim for
`wkhtmltopdf` (see [PDFs](#pdfs)).

## Setup

1. **uv** — the only prerequisite; it provisions Python itself:

   ```bash
   brew install uv
   ```

   (or the installer: `curl -LsSf https://astral.sh/uv/install.sh | sh`)

   Python 3.14 is required, but you do not install it by hand: `uv sync`
   (step 3) downloads a managed CPython 3.14 if the machine has no
   suitable one. A Homebrew or pyenv 3.14 is picked up if present, but
   neither is required.

2. **Xcode Command Line Tools** — provides `git` and `make`:

   ```bash
   xcode-select --install
   ```

   Skip this if `git --version` and `make --version` already work. macOS
   ships GNU make 3.81, which is sufficient for this project's Makefile.

3. **Git line endings** — the repo's CSV/HTML artefacts must keep LF
   endings in the working tree, or the integration tests' byte-identical
   comparisons (and the determinism guarantee for committed outputs) break.
   The macOS default (`core.autocrlf=false`) is fine; set `input` only if
   your git config is shared with a Windows machine:

   ```bash
   git config --global core.autocrlf input
   ```

4. **Dependencies**:

   ```bash
   uv sync
   ```

5. **Configuration**:

   ```bash
   cp .env.example .env
   ```

   Set `PROCESS_YEAR`/`PROCESS_EVENT` as usual.

## Running

Identical to everywhere else (from the repo root):

```bash
make            # the whole pipeline
make test       # or: uv run pytest
```

The integration tests copy the tracked 2026-27 event 1 submissions into a
scratch workbench under the system temp directory and run the pipeline
there with `GENERATE_PDF=false`; the real `data/` and `results/` trees are
never written to.

## PDFs

`process-results.py` generates PDFs via `pdfkit`, which shells out to a
`wkhtmltopdf` executable. The upstream project is discontinued and no
longer installs from Homebrew; on macOS a compatible shim is provided by
[PDFKiln](https://github.com/pdfkiln/pdfkiln):

```bash
brew tap pdfkiln/tap && brew trust pdfkiln/tap && brew install pdfkiln/tap/pdfkiln
```

Notes:

- The pipeline uses only text header/footer options
  (`adapter_pdf.py get_options()`), so the shim is sufficient.
- Set `PDF_FOOTER_TIMESTAMP=false` in `.env` to drop the footer's
  updated-time stamp, so regenerated PDFs are byte-identical between runs.
- To skip PDF output entirely, set `GENERATE_PDF=false` — everything else
  (CSVs, markdown, HTML, standings) is generated exactly the same.
- Determinism is per-engine: PDFs generated on macOS (PDFKiln) and in CI
  (Linux, patched-Qt wkhtmltox) are **not** byte-identical to each other
  (font metrics differ; extracted text matches, line wrapping does not).
  Each is stable within its own environment. See
  [LINUX.md](LINUX.md) for the CI environment and how to reproduce the CI
  job container locally (including on Apple Silicon, via
  `--platform linux/amd64`).

## VS Code

`.vscode/settings.json` points the interpreter at
`${workspaceFolder}/.venv/bin/python` — the correct POSIX path on macOS —
and `uv sync` creates `.venv` as a real directory, so no adjustments are
needed.
