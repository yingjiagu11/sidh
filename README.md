# SIDH

Self-Improving Data Harness: a research prototype for converting spreadsheet
forum discussions into grounded tasks, auditing generated instructions, and
evaluating Solver outputs with executable checks.

This repository contains source code and self-contained tests. Datasets,
workbooks, API transcripts, experiment outputs, reports, credentials and local
environments are intentionally excluded.

## Quick start

Requires Python 3.10 or later on macOS or Linux.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python -m sidh.cli demo --out runs/demo
```

The demo uses synthetic data and a scripted backend; it requires no API key
and does not measure real-model performance.

## Code layout

- `sidh/`: base harness, source ingestion, auditing, native workbook evaluation,
  budgeted model adapter, guarded optimization, and independent answer oracles.
- `scripts/`: historical experiment and fixture-preparation entry points.
- `tests/`: offline unit tests with synthetic inputs generated at runtime.
- `configure_key.py`: saves a credential locally without printing it.

## Real-data experiments

Historical scripts expect externally prepared inputs under `runs/`. They are
retained as research code, not turnkey experiments in a code-only checkout.
Supply the required source files, task definitions and manifests before running
them. The JSONL ingestion and archive-inspection commands are available through
`python -m sidh.cli --help`.

Native formula evaluation requires LibreOffice. Scripts with `--soffice` accept
its executable path. For the verification scripts that use an environment
setting, set `SIDH_SOFFICE`; otherwise they look for `soffice` on PATH.
The optional `.mjs` workbook builders require Node.js and `@oai/artifact-tool`,
provided by the original authoring environment; they are not required for unit
tests or the synthetic demo.

API entry points accept an explicit private key-file path and a cumulative
budget ledger. Keep credentials outside the repository and preserve the ledger
across runs. Never reset the ledger to bypass a spending limit. Historical
scripts encode different budget limits, so inspect the selected entry point
before use. No network calls are made by the unit tests.

## Evaluation limits

This is a research prototype. Development diagnostics do not establish
held-out generalization or superiority over baselines. Some experimental paths
supply a complete host specification before generation. Formal comparisons
require matched information and budgets, independent source splits, and an
untouched final test set. No RL training implementation is included.
