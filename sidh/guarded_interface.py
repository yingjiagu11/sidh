"""Guarded specification interface based on frozen round 013 audit-interface fixes on top of the round-011 multi-span harness (which stays frozen).

Round 011 showed two interface defects, not Curator ability limits:

1. Tooling conventions ("Use canonical Excel formula syntax with comma separators", "Write formulas
   only in the listed output cells", "preserve all input values") were split into audited requirements,
   so the Curator had to restate grader/Solver rules in the task text. They now go to the Solver prompt
   and the grader only, and are removed from the audited requirements and the auditor's private contract.
2. Repair saw bare ids like "unsatisfied:R4" without the requirement text or the auditor's reason.
   Repair now receives, for every unsatisfied requirement, its id, text and the auditor's reason.

Optional mode 'upfront' also gives the Curator the semantic host requirements before its first draft.
That is a diagnostic upper bound: it turns the Curator into a source-grounded rephraser of a given spec,
so it is not comparable to source-only task discovery.
"""
import json, re
from .semantic_guards import explicit_issues
from pathlib import Path
from .multi_span_harness import (CURATOR, AUDITOR, CAPABILITIES, segments, resolve_evidence,
                                 instruction_fragments, audit_issues)
from .openai_pilot import obj, STR, BOOL, REF, compact
from .pair_audit import snapshot
from .excelforum import save, sha

MODES = ('repair', 'upfront')
# Exact convention sentences used by every round-009 contract, plus a fallback pattern for new fixtures.
CONVENTION_SENTENCES = {'Write formulas only in the listed output cells;', 'preserve all input values.',
                        'Use canonical Excel formula syntax with comma separators.'}
CONVENTION_PATTERN = re.compile(r"canonical (excel )?formula syntax|comma[- ]separat|write formulas only|"
                                r"formulas only in the listed|preserve (all )?(the )?input values", re.I)
# The Solver prompt must already carry each convention; the offline check asserts these phrases.
SOLVER_CONVENTION_PHRASES = ('Do not change other cells', 'canonical comma-separated')

def split_contract(instruction):
    """Return (semantic requirement sentences, tooling-convention sentences)."""
    parts = [p for p in re.split(r'(?<=[.;])\s+', instruction.strip()) if p]
    conventions = [p for p in parts if p in CONVENTION_SENTENCES or CONVENTION_PATTERN.search(p)]
    return [p for p in parts if p not in conventions], conventions

def requirements(task):
    semantic, _ = split_contract(task['contract'])
    return [{'id': f'R{i + 1}', 'text': s} for i, s in enumerate(semantic)] + [
        {'id': 'OUTPUT_SCOPE', 'text': 'The instruction must explicitly specify these output cells or equivalent '
                                       'complete ranges: ' + json.dumps(task['output_cells'])}]

def repair_feedback(audit, issues, reqs):
    """Structured defects: each unsatisfied requirement with its text and the auditor's reason."""
    text = {r['id']: r['text'] for r in reqs}
    unsatisfied = [{'requirement_id': c['requirement_id'], 'requirement': text.get(c['requirement_id'], ''),
                    'auditor_reason': c.get('reason', '')}
                   for c in (audit or {}).get('checks', []) if not c.get('satisfied')]
    named = {u['requirement_id'] for u in unsatisfied}
    other = [i for i in issues if not (i.startswith('unsatisfied:') and i.split(':', 1)[1] in named)]
    return {'unsatisfied_requirements': unsatisfied, 'other_issues': other}

CURATOR_UPFRONT = (' host_requirements are host-normalized scope decisions for this bounded subtask, not source '
                   'quotes. State the meaning of every host requirement explicitly in your own words in the '
                   'instruction. Cite source segment IDs only for source-derived content.')
REPAIR = (' You have exactly one repair opportunity. audit_feedback lists each unsatisfied requirement with its '
          'text and the auditor\'s reason; address every one explicitly in the instruction without revealing a '
          'solution. These may be host-normalized domain or edge requirements; incorporate their semantics, but '
          'never copy solution formulas. If required source inputs are absent or semantics conflict, reject '
          'rather than invent. Only select existing source IDs.')

def audit_task(call, task, book, spec, folder):
    local = explicit_issues(task['contract'], spec['instruction'])
    if local:
        save(Path(folder) / 'semantic-guard.json', {'rejected': True, 'issues': local, 'model_called': False})
        return {}, local, requirements(task)
    if re.search(r'=\s*[A-Z][A-Z0-9._]*\s*\(', spec['instruction'], re.I):
        save(Path(folder) / 'local-audit-guard.json', {'rejected': True, 'issue': 'solution_formula_leakage', 'model_called': False})
        return {}, ['solution_formula_leakage'], requirements(task)
    reqs = requirements(task)
    parts = instruction_fragments(spec['instruction'])
    if not parts:
        return {}, ['empty_instruction'], reqs
    check = obj({'requirement_id': {'type': 'string', 'enum': [r['id'] for r in reqs]}, 'satisfied': BOOL,
                 'instruction_fragment_ids': {'type': 'array', 'items': {'type': 'string', 'enum': [p['id'] for p in parts]}},
                 'reason': STR})
    schema = obj({'source_aligned': BOOL, 'no_answer_leakage': BOOL, 'checks': {'type': 'array', 'items': check},
                  'critical_issues': {'type': 'array', 'items': STR}})
    semantic, _ = split_contract(task['contract'])
    result = call(folder, 'auditor', 'fragment_auditor',
                  {'source_text': task['source_text'], 'initial': compact(book), 'private_contract': ' '.join(semantic),
                   'requirements': reqs, 'task': spec, 'instruction_fragments': parts}, AUDITOR, schema)
    mapping = {p['id']: p for p in parts}
    save(Path(folder) / 'resolved-audit-evidence.json', {'checks': [
        {'requirement_id': c['requirement_id'], 'satisfied': c['satisfied'],
         'fragments': [mapping[x] for x in c['instruction_fragment_ids'] if x in mapping]} for c in result['checks']]})
    return result, audit_issues(result, spec, reqs), reqs

def evaluate(call, trial, task, root, out, soffice, mode='repair'):
    """call(folder, name, role, payload, instructions, schema); trial(task, root, folder, instruction, soffice)."""
    assert mode in MODES
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    book = snapshot(root / task['initial'])
    parts = segments(task['source_text'])
    schema = obj({'admit': BOOL, 'instruction': STR, 'reason': STR,
                  'evidence_ids': {'type': 'array', 'items': {'type': 'string', 'enum': [x['id'] for x in parts]}},
                  'output_cells': {'type': 'array', 'items': REF}})
    payload = {'source_segments': parts, 'initial': compact(book), 'scope_note': task['scope_note'],
               'required_output_cells': task['output_cells'], 'capabilities': CAPABILITIES}
    curator_prompt = CURATOR
    if mode == 'upfront':
        payload['host_requirements'] = [r for r in requirements(task) if r['id'] != 'OUTPUT_SCOPE']
        curator_prompt = CURATOR + CURATOR_UPFRONT
    fingerprint = sha(json.dumps([task, book, curator_prompt, AUDITOR, REPAIR, mode, 'guarded_interface_v1'], sort_keys=True).encode())
    if (out / 'result.json').exists():
        row = json.loads((out / 'result.json').read_text())
        if row.get('fingerprint') != fingerprint:
            raise ValueError('Stale result; use a new directory')
        return row
    spec = call(out, 'curator', 'interface_curator', payload, curator_prompt, schema)
    row = {'id': task['id'], 'mode': mode, 'curator_admitted': spec['admit'], 'evidence_passed': False, 'admitted': False,
           'valid_task': False, 'solved': False, 'human_approved': False, 'fingerprint': fingerprint, 'attempts': []}
    for attempt in range(2):
        issues, audit, reqs = [], {}, requirements(task)
        stage = out if attempt == 0 else out / 'repair'
        stage.mkdir(parents=True, exist_ok=True)
        row['curator_admitted'], row['evidence_passed'] = spec['admit'], False
        if spec['admit']:
            try:
                spec['evidence'] = resolve_evidence(spec['evidence_ids'], parts)
                row['evidence_passed'] = True
            except ValueError as e:
                issues.append(str(e))
            want = {(x['sheet'], x['cell']) for x in task['output_cells']}
            got = [(x['sheet'], x['cell']) for x in spec['output_cells']]
            if set(got) != want or len(got) != len(want):
                issues.append('output_scope_mismatch')
            if re.search(r'=\s*[A-Z][A-Z0-9._]*\s*\(', spec['instruction'], re.I):
                issues.append('solution_formula_leakage')
            save(stage / 'resolved-task.json', spec)
            if not issues:
                audit, found, reqs = audit_task(call, task, book, spec, stage)
                issues.extend(found)
                row['admitted'] = not found
        else:
            issues.append('curator_rejected: ' + spec['reason'])
        feedback = repair_feedback(audit, issues, reqs)
        row['attempts'].append({'attempt': attempt, 'admit': spec['admit'], 'evidence_passed': row['evidence_passed'],
                                'issues': list(issues), 'feedback': feedback})
        if row['admitted'] or not spec['admit'] or attempt == 1:
            break
        spec = call(out / 'repair', 'curator', 'interface_repair',
                    {**payload, 'previous_draft': spec, 'audit_feedback': feedback}, curator_prompt + REPAIR, schema)
    row['issues'] = issues
    save(out / 'final-task.json', spec)
    row['valid_task'] = row['admitted']
    if row['valid_task']:
        result = trial(task, root, out / 'trial', spec['instruction'], soffice)
        row.update(solved=result['solved'], executions=result['executions'], solver_edits_valid=result['edits_valid'])
        if not result['edits_valid']:
            issues.append('invalid_or_unsupported_solver_edits')
        elif not result['solved']:
            issues.append('wrong_formula_result_or_protected_edit')
    save(out / 'result.json', row)
    print(json.dumps({k: row[k] for k in ['id', 'evidence_passed', 'valid_task', 'solved', 'issues']}), flush=True)
    return row
