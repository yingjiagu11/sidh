"""Round 015: specification-assisted first-draft generation with deterministic semantic guards.

Same 20 previously exposed development tasks, model, Solver prompt, function list, single Solver attempt and
grader as round 011; semantic host requirements are supplied before the first draft. This is a diagnostic, not
held-out validation, and no optimizer call is made. Run from the project root.
"""
import argparse, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sidh import guarded_interface as harness
from sidh.openai_backend import Client, MODEL, APIError, BudgetExceeded
from sidh.excelforum import save
from run_pipeline011 import call_cached, trial, build_tasks, SOLVER_PROMPT, FUNCTIONS

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--key', required=True)
    p.add_argument('--ledger', required=True)
    p.add_argument('--soffice', required=True)
    p.add_argument('--mode', choices=['upfront'], default='upfront')
    a = p.parse_args()
    root, out = Path('runs/dev-tasks-009'), Path('runs/full-pipeline-015-guarded')
    out.mkdir(parents=True, exist_ok=True)
    for path, digest in json.loads((root / 'manifest.json').read_text())['files'].items():
        if sha(path) != digest:
            raise ValueError('Changed fixture ' + path)
    for phrase in harness.SOLVER_CONVENTION_PHRASES:
        assert phrase in SOLVER_PROMPT, phrase  # conventions removed from the audit must still reach the Solver
    tasks = build_tasks(root)
    frozen = [Path(__file__), Path('scripts/run_pipeline011.py'), Path('sidh/guarded_interface.py'), Path('sidh/semantic_guards.py'),
              Path('sidh/multi_span_harness.py'), Path('sidh/openai_backend.py'), Path('sidh/batch_native.py'),
              Path('sidh/task009_oracles.py'), Path('scripts/grade_task009.py'), root / 'tasks.json', root / 'manifest.json']
    protocol = {'stage': 'before first model call', 'model': MODEL, 'mode': a.mode, 'curator': harness.CURATOR,
                'curator_upfront_addendum': harness.CURATOR_UPFRONT if a.mode == 'upfront' else None,
                'repair_addendum': harness.REPAIR, 'auditor': harness.AUDITOR, 'solver': SOLVER_PROMPT,
                'functions': sorted(FUNCTIONS), 'curator_repairs_max': 1, 'solver_attempts': 1, 'optimizer': None,
                'split': 'dev', 'previous_solver_exposure': True, 'compared_with': 'runs/full-pipeline-014-upfront',
                'independent_human_review': False, 'promotion_allowed': False,
                'files': {str(x): sha(x) for x in frozen}}
    if (out / 'protocol.json').exists() and json.loads((out / 'protocol.json').read_text()) != protocol:
        raise ValueError('Protocol changed; refuse resume')
    save(out / 'protocol.json', protocol)
    client = Client(a.key, a.ledger, 5.0)
    ledger = lambda: json.loads(Path(a.ledger).read_text())
    if not (out / 'budget-before.json').exists():
        save(out / 'budget-before.json', ledger())
    call = lambda folder, name, role, payload, instructions, schema: call_cached(client, folder, name, role, payload, instructions, schema)
    run_trial = lambda task, root_, folder, instruction, soffice: trial(client, task, root_, folder, instruction, soffice)
    rows, stop = [], None
    for task in tasks:
        try:
            rows.append(harness.evaluate(call, run_trial, task, root, out / task['id'], a.soffice, a.mode))
        except (APIError, BudgetExceeded) as e:
            stop = {'id': task['id'], 'reason': str(e), 'type': type(e).__name__}
            break
        save(out / 'progress.json', rows)
    before, state = json.loads((out / 'budget-before.json').read_text()), ledger()
    save(out / 'budget-after.json', state)
    calls = state['calls'][len(before['calls']):]
    old = {r['id']: r for r in json.loads(Path('runs/full-pipeline-014-upfront/summary.json').read_text())['per_task']}
    summary = {'mode': a.mode, 'planned': len(tasks), 'completed': len(rows),
               'first_pass_audit_approved': sum(bool(r['attempts']) and not r['attempts'][0]['issues'] for r in rows),
               'repairs_used': sum(len(r['attempts']) > 1 for r in rows), 'audit_admitted': sum(r['admitted'] for r in rows),
               'solved': sum(r['solved'] for r in rows),
               'round014_same_tasks': {'audit_admitted': sum(old[r['id']]['solved'] for r in rows),
                                       'solved': sum(old[r['id']]['solved'] for r in rows)},
               'per_task': [{'id': r['id'], 'round014_solved': old[r['id']]['solved'], 'solved': r['solved'],
                             'issues': r['issues']} for r in rows],
               'stop': stop, 'api_calls': len(calls), 'run_estimated_usd': sum(c['accounted_usd'] for c in calls),
               'cumulative_accounted_usd': sum(c['accounted_usd'] for c in state['calls']), 'budget_usd': 5,
               'scope': 'Specification-assisted diagnostic on 20 reused development tasks; not autonomous source discovery or held-out validation.'}
    save(out / 'summary.json', summary)
    print(json.dumps({k: v for k, v in summary.items() if k != 'per_task'}, ensure_ascii=False), flush=True)

if __name__ == '__main__':
    main()
