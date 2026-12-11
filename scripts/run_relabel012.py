"""Round 012: re-screen the round-008 pairs with the corrected OP-confirmation rules.

Round 008 stays frozen (its files and outputs are only read). Execution results do not
depend on the reply classifier, so an engine verdict from round 008 is reused; pairs that
become OP-confirmed without a prior engine run are recalculated here. No API calls.
"""
import argparse, collections, csv, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sidh.auto_review import op_confirmation, execution_check
from sidh.excelforum import save, sha

ENGINE_VERDICTS = {'pass', 'reject'}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--soffice', required=True)
    a = p.parse_args()
    src, out = Path('runs/auto-expanded-008'), Path('runs/auto-relabel-012')
    code_hash = sha(Path('sidh/auto_review.py').read_bytes())
    manifest = json.loads((src / 'source-hashes.json').read_text())
    selection = json.loads((src / 'selection.json').read_text())
    rows, changes, start = [], [], time.time()
    for folder in sorted(f for f in (src / 'pilot').iterdir() if f.is_dir()):
        tid = folder.name
        for name, h in manifest[tid].items():
            assert sha((folder / name).read_bytes()) == h, (tid, name)
        old = json.loads((src / 'auto-review' / f'{tid}.json').read_text())
        source = json.loads((folder / 'source.json').read_text())
        op = op_confirmation(json.loads((folder / 'thread.json').read_text()), source['candidate_pair']['candidate'])
        if op['label'] != 'confirmed':
            ex = {**old['execution'], 'verdict': 'skipped_op_not_confirmed'} if old['execution']['verdict'] in ENGINE_VERDICTS \
                else old['execution']
            origin = 'round008_not_needed'
        elif old['execution']['verdict'] in ENGINE_VERDICTS:
            ex, origin = old['execution'], 'reused_round008'
        else:
            ex, origin = execution_check(folder, a.soffice, work_root=out / 'work'), 'recalculated_round012'
        status = 'auto_keep' if op['label'] == 'confirmed' and ex['verdict'] == 'pass' else 'auto_drop'
        row = {'thread_id': tid, 'title': old['title'], 'url': old['url'], 'status': status, 'op_confirmation': op,
               'execution': ex, 'execution_origin': origin, 'label_kind': 'AUTO_FILTER_NOT_HUMAN_APPROVED',
               'auto_review_sha256': code_hash}
        save(out / 'auto-review' / f'{tid}.json', row)
        rows.append(row)
        if (old['op_confirmation']['label'], old['status']) != (op['label'], status):
            changes.append({'thread_id': tid, 'old_op': old['op_confirmation']['label'], 'new_op': op['label'],
                            'old_status': old['status'], 'new_status': status, 'cue': op.get('cue'),
                            'execution_origin': origin, 'execution_reasons': ex.get('reasons', []),
                            'op_reply_excerpt': ' '.join((op.get('op_reply_excerpt') or '').split())[:200]})

    def counts(rs):
        return {'sample_size': len(rs), 'status': dict(collections.Counter(r['status'] for r in rs)),
                'op_label': dict(collections.Counter(r['op_confirmation']['label'] for r in rs)),
                'execution_origin': dict(collections.Counter(r['execution_origin'] for r in rs))}
    dev009 = {t['source_id'] if 'source_id' in t else t['id'] for t in json.loads(Path('runs/dev-tasks-009/tasks.json').read_text())}
    summary = {**counts(rows), 'round008_status': json.loads((src / 'auto-review' / 'summary.json').read_text())['status'],
               'regression120': counts([r for r in rows if r['thread_id'] in selection['regression_ids']]),
               'changed': len(changes),
               'dev009_tasks_now_dropped': sorted(c['thread_id'] for c in changes
                                                  if c['new_status'] == 'auto_drop' and c['thread_id'] in dev009),
               'auto_review_sha256': code_hash, 'api_calls': 0, 'human_approved': False,
               'elapsed_seconds': round(time.time() - start, 1),
               'limitations': ['Keyword OP rules remain heuristic; rule changes were driven by misses seen in round 008 '
                               'replies, so these 500 pairs are not an unbiased estimate of rule accuracy.',
                               'Execution checks do not prove semantic correctness on mutated inputs.']}
    save(out / 'label-changes.json', changes)
    save(out / 'summary.json', summary)
    with (out / 'auto-review.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['thread_id', 'title', 'status', 'op_label', 'op_cue', 'reply_excerpt', 'execution', 'execution_origin', 'reasons', 'flags'])
        for r in rows:
            o, x = r['op_confirmation'], r['execution']
            w.writerow([r['thread_id'], r['title'], r['status'], o['label'], o.get('cue') or '',
                        ' '.join((o.get('op_reply_excerpt') or '').split())[:200], x['verdict'], r['execution_origin'],
                        ';'.join(x.get('reasons', [])), ';'.join(x.get('flags', []))])
    print(json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main()
