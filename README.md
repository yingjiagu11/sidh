# SIDH — Self-Improving Data Harness

SIDH is a research prototype that turns spreadsheet forum discussions into
source-grounded tasks, checks their instructions, and evaluates whether a Solver
can complete them correctly. It also implements an outer loop that proposes
changes to the task-generation harness and accepts them only after guarded
comparison with the current baseline.

**Research question:** Can we improve the quality of automatically constructed
spreadsheet tasks without sacrificing source faithfulness, task validity, or
evaluation reliability?

Here, a **harness** is the surrounding workflow: prompts, evidence checks, repair
rules, execution tools, and grading logic. “Self-improving” refers to proposed
changes to this workflow; it does not mean that we train model weights.

## Start here: reproduce the protocol

Requires **Python 3.10+ on macOS or Linux**. The offline demo and tests require
neither an API key nor LibreOffice.

```bash
git clone https://github.com/yingjiagu11/sidh.git
cd sidh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python -m sidh.cli demo --out runs/demo
```

The submitted code has **98 passing offline tests**. They cover source splitting,
validation, audit/repair interfaces, acceptance gates, budget handling, and
workbook grading helpers. They do not establish real-model accuracy.

The demo runs task generation, auditing, bounded repair, Solver trials, two
optimization rounds, and a final test comparison using deterministic synthetic
fixtures. Its report is labeled `SYNTHETIC_PROTOCOL_DEMO`. The scripted backend
is designed to exercise the protocol, so its scores and accepted edits are
**not empirical evidence of LLM improvement**.

Inspect these generated files after running it:

| File | What to inspect |
| --- | --- |
| `runs/demo/report.json` | Run status and final baseline/candidate comparison |
| `runs/demo/run-metadata.json` | Split sizes, input digest, and synthetic flag |
| `runs/demo/optimization/history.json` | Proposed edits, acceptance decisions, and gate results |
| `runs/demo/optimization/current-harness.json` | Harness configuration retained after optimization |
| `runs/demo/final-test/` | Per-source baseline/candidate results and judge decisions |

Use a new output directory for another run, such as `runs/demo-2`; the CLI
rejects a nonempty output directory to avoid mixing experiments.

## How the system works

### Base harness: construct and evaluate a task

```text
Forum source + spreadsheet context
                 |
                 v
       Curator / task construction
                 |
                 v
       Evidence checks and Auditor
                 |
        at most one repair
                 |
           admitted task
                 |
                 v
              Solver
                 |
                 v
       Executable grading + logs
```

1. **Curate:** select a usable task and express its instructions using evidence
   from the source. Reject unsupported or ambiguous tasks.
2. **Construct:** prepare the task's inputs, allowed outputs, and evaluation
   contract. The generic core uses a separate Builder; native-workbook pilots
   use prepared workbook fixtures and host-defined contracts.
3. **Audit and repair:** check grounding, completeness, output scope, and answer
   leakage. Allow one repair attempt with structured feedback.
4. **Solve:** give the admitted task and initial inputs to the Solver.
5. **Grade:** compare outputs against executable checks. Native-workbook paths
   additionally recalculate formulas with LibreOffice and check protected cells
   and task-specific cases.

The generic core supports literal-cell tasks. Native-workbook modules extend
this with formula evaluation; these are separate execution paths, not features
of the minimal CLI demo.

### Outer loop: propose and test a harness change

The optimizer uses training/development evidence to propose a prompt change.
The current baseline and candidate then process the same acceptance sources.
The generic core permits one role-prompt edit per round; the real-data outer
loop restricts proposals to the Curator prompt.

A candidate must satisfy all formal acceptance gates:

- No decrease in valid-task count.
- No decrease in the finite-sample “learnability” proxy: tasks solved on some,
  but not all, Solver trials.
- No increase in defective-task count or defective share among emitted tasks.
- A statistically significant win in blinded pairwise task-quality judgments,
  with at least 20 judged pairs.

The generic multi-round loop adjusts the significance threshold for the planned
round count. A failed proposal leaves the current harness unchanged. This is
prompt optimization with conservative acceptance criteria, **not RL training**;
the learnability proxy does not demonstrate downstream training gain.

## Implementation map

| Component | Main files |
| --- | --- |
| Generic base harness and outer loop | [`sidh/core.py`](sidh/core.py) |
| CLI and deterministic demo | [`sidh/cli.py`](sidh/cli.py), [`sidh/demo.py`](sidh/demo.py) |
| Source ingestion and split preparation | [`sidh/data.py`](sidh/data.py), [`sidh/excelforum.py`](sidh/excelforum.py) |
| Grounded audit and bounded repair | [`sidh/grounded_harness.py`](sidh/grounded_harness.py), [`sidh/interface_harness.py`](sidh/interface_harness.py) |
| Multi-fragment evidence and semantic guards | [`sidh/multi_span_harness.py`](sidh/multi_span_harness.py), [`sidh/guarded_interface.py`](sidh/guarded_interface.py), [`sidh/semantic_guards.py`](sidh/semantic_guards.py) |
| Workbook evaluation | [`sidh/native_eval.py`](sidh/native_eval.py), [`sidh/batch_native.py`](sidh/batch_native.py), task-specific `*_oracles.py` |
| Real-data outer-loop comparison | [`sidh/real_outer.py`](sidh/real_outer.py) |
| OpenAI client and budget ledger | [`sidh/openai_backend.py`](sidh/openai_backend.py) |
| Historical experiment entry points | [`scripts/`](scripts/) |
| Self-contained regression tests | [`tests/`](tests/) |

## Running with your own API key and data

### Configure a local key

From the project directory, with the virtual environment activated:

```bash
python configure_key.py --key-file "$HOME/.config/sidh/openai_api_key"
```

Paste your OpenAI API key at the hidden prompt and press Enter. The script saves
it with owner-only file permissions; it does not print the key or make an API
request. Keep this file outside the repository.

API experiment entry points read a **key file**, not the `OPENAI_API_KEY`
environment variable. Most take `--key-file`; later pipeline scripts, including
`run_pipeline017.py`, take `--key`. Use the selected script's `--help` to check
its arguments.

### Supply experiment inputs

This is a **code-only submission**. Raw forum data, workbook fixtures, task
manifests, model transcripts, reports, and historical run outputs are excluded.
Consequently, adding a key alone does not reproduce the historical experiments.

For native-workbook experiments, you must supply the input files and manifests
expected by the selected script under `runs/`, install LibreOffice, and pass its
executable through `--soffice`. Verification scripts that use an environment
setting accept `SIDH_SOFFICE`, otherwise they look for `soffice` on PATH.

API runs also require a persistent budget ledger via `--ledger`. The client
creates a missing ledger, records calls, and reserves a 20% margin below the
configured limit. Scripts use different cumulative limits; inspect the selected
entry point before running it and preserve its ledger between runs. The model
identifier and estimated pricing are configured in `sidh/openai_backend.py`;
check them against your account before a paid experiment.

The generic CLI separately supports normalized JSONL ingestion and a custom
model adapter; see `python -m sidh.cli --help`. Its `--adapter` accepts a trusted
executable using a JSON stdin/stdout protocol defined in `CommandBackend`.
The OpenAI client is used by the experiment modules and is not a ready-made
command adapter for this CLI.

Optional `.mjs` workbook builders require Node.js and `@oai/artifact-tool` from
the original authoring environment. They are not required for tests or the demo.

## Validation overfitting and evaluation limits

**Overtuning remains a concern.** Repeatedly inspecting development failures can
bias prompts, task selection, and evaluation design. Historical development
pilots, including newly introduced sources, should not be described as an
untouched final test set.

The generic protocol implements several mitigations:

- Group sources by thread and exact normalized text before splitting; reject
  cross-split thread/text overlap when running the CLI.
- Expose only training/development evidence to the optimizer.
- Use a fresh acceptance shard for each optimization round.
- Keep the Solver, judge, verifier, grading rules, and acceptance gates outside
  the optimizer's editable prompt fields.
- Evaluate the final test split only after optimization is frozen.

These controls reduce leakage within a run; they do not prevent a researcher
from reusing a test set across separate runs. Exact-text grouping also does not
catch every near-duplicate. Independent split governance, near-duplicate review,
and a locked final evaluation are still needed for stronger claims.

Some native-workbook pilots provide host-defined requirements to the Curator
up front. This evaluates specification-assisted task construction, not fully
automatic discovery from raw forum text. Model-based audits can also be wrong;
executable grading and independent human review remain important.

### Baselines and remaining research work

Implemented comparisons include current-harness versus candidate-harness
assessment and audit/repair variants. A broader matched baseline study is still
needed before claiming superiority. Useful comparisons are:

| Proposed comparison | Question it tests |
| --- | --- |
| Fixed prompt, no outer optimization | Does optimization improve on a static harness? |
| Task construction without audit/repair | What does the audit stage contribute? |
| Audit without repair versus one repair | Does feedback recover valid tasks? |
| Source-only versus specification-assisted construction | How much benefit comes from host-provided requirements? |
| Alternative task-generation methods | How does SIDH compare with other approaches? |

These comparisons should use the same sources, model access, information,
Solver attempts, and cost budgets, with uncertainty reported on an untouched
test set. The repository demonstrates an implemented, testable protocol; it
does not by itself establish held-out generalization, a statistically validated
real-data improvement, or downstream model-training gains.
