# Running on Linux

How to run the results pipeline and test suite on a Linux machine (Debian /
Ubuntu examples), and on GitHub's CI runners — `ubuntu-latest` is exactly
this environment, so Linux is the CI reference platform.

## Short answer

Everything runs natively on Linux: the pipeline, the tests and PDF
generation. The only setup of note is keeping git's line endings on LF
(step 2) and — for PDF output only — installing `wkhtmltopdf` from the
distro (see [PDFs](#pdfs)); it is available in the Ubuntu repositories, so
CI runners can install it the same way.

## Setup

1. **uv** — the only prerequisite; it provisions Python itself:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Python 3.14 is required, but you do not install it by hand: `uv sync`
   (step 3) downloads a managed CPython 3.14 if the machine has no
   suitable one.

2. **Git line endings** — the repo's CSV/HTML artefacts must keep LF
   endings in the working tree, or the integration tests' byte-identical
   comparisons (and the determinism guarantee for committed outputs) break:

   ```bash
   git config --global core.autocrlf input
   ```

   (`input` = commit LF, check out LF — the Linux default, but set it
   explicitly if this machine's git config has been shared with another
   platform.)

3. **GNU make** — preinstalled on GitHub's ubuntu runners and most dev
   distributions; otherwise:

   ```bash
   sudo apt install make        # or: build-essential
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
scratch workbench under the system temp directory and run the pipeline there
with `GENERATE_PDF=false`; the real `data/` and `results/` trees are never
written to.

## PDFs

`process-results.py` generates PDFs via `pdfkit`, which shells out to a
`wkhtmltopdf` executable. The upstream project is discontinued, but
Debian/Ubuntu still carry 0.12.6:

```bash
sudo apt-get update && sudo apt-get install -y wkhtmltopdf
```

Notes:

- The pipeline uses only text header/footer options
  (`adapter_pdf.py get_options()`), so the distro's unpatched-Qt build
  suffices. If that build ever demands a display, wrap the run:
  `xvfb-run -a make` (install `xvfb` via apt; it is preinstalled on GitHub
  runners).
- Set `PDF_FOOTER_TIMESTAMP=false` in `.env` to drop the footer's
  updated-time stamp, so regenerated PDFs are byte-identical between runs.
- To skip PDF output entirely, set `GENERATE_PDF=false` — everything else
  (CSVs, markdown, HTML, Standings) is generated exactly the same.

## GitHub CI runners

`ubuntu-latest` is exactly this environment. The existing workflow
(`.github/workflows/test.yml`) shows the recipe: checkout, uv via the
version-pinned `astral-sh/setup-uv` action, `uv sync --frozen`,
`cp .env.example .env`, then pytest/ruff/ty. `make` and `xvfb` are
preinstalled; `wkhtmltopdf` installs via apt as above. The automated
results-generation workflow builds on this — see
[docs/planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).

## VS Code

`.vscode/settings.json` points the interpreter at the POSIX-shaped
`${workspaceFolder}/.venv/bin/python`, and `uv sync` creates `.venv` as a
real directory — on Linux this works as-is, no adjustments needed (unlike
Windows).
