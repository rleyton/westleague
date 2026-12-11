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
[docs/planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).

## Reproduce the CI job container locally

The results-generation workflow (`.github/workflows/results.yml`) runs in a
pinned `ubuntu:22.04` job container with two SHA-256-verified binaries
(the patched-Qt `wkhtmltox` deb and the `gh` CLI tarball). To debug a
container-level CI problem **locally** instead of pushing speculative
fixes, reproduce that job exactly:

```bash
# On Apple Silicon, force the runner's architecture — the pinned deb (and
# CI itself) is amd64; without this your probe proves nothing about CI:
docker run --rm -it --platform linux/amd64 ubuntu:22.04
```

Inside the container:

```bash
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y git ca-certificates
git clone -q https://github.com/rleyton/westleague.git /repo && cd /repo
git switch ci/dec2026-automated-results   # or the branch under test

# Python 3.14 — the base image has no python3 at all; setup-uv's job-CI
# equivalent is an explicit install:
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv python install 3.14 && uv sync --frozen

# The toolchain, exactly as the workflow's steps do it:
apt-get install -y jq make curl fonts-dejavu-core
curl -sfL -o /tmp/wkhtmltox.deb \
  https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.jammy_amd64.deb
echo "4f723b2691ad8638a9df960e0421d346d7315083e3583a334f33362280ddba15  /tmp/wkhtmltox.deb" | sha256sum -c -
apt-get install -y /tmp/wkhtmltox.deb
export PATH=/usr/local/bin:$PATH

# Configure and run the event pipeline like CI does:
printf 'PROCESS_YEAR="2026-27"\nPROCESS_EVENT=1\nIGNORE_SHEETS="Summary,Template"\nVOLUNTEER_SHEETS="Volunteers,Template"\nPDF_FOOTER_TIMESTAMP=false\n' > .env
make
uv run pytest   # the in-workflow verification record

# The determinism gate by hand (what the workflow asserts):
git add -A -- data/2026-27/1 results/provisional/2026-27/1
make
git diff --quiet -- data/2026-27/1 results/provisional/2026-27/1 \
  && ! git status --porcelain -- data/2026-27/1 results/provisional/2026-27/1 | grep -q '^??' \
  && echo "deterministic (PDFs included)"
```

Gotchas this recipe already bakes in (each cost a CI cycle to learn —
the full ledger is in the planning doc): job containers run steps as `sh`
unless told otherwise (use `bash -c` here), the workspace is host-uid-owned
in real CI (add `git config --global --add safe.directory "$PWD"` if you
mount a host repo with `-v` instead of cloning), and `PDF_FOOTER_TIMESTAMP`
must be off for byte-stable PDF regeneration.

## VS Code

`.vscode/settings.json` points the interpreter at the POSIX-shaped
`${workspaceFolder}/.venv/bin/python`, and `uv sync` creates `.venv` as a
real directory — on Linux this works as-is, no adjustments needed (unlike
Windows).
