import argparse,json,shlex
from pathlib import Path
from .core import BASE,CommandBackend,dump,optimize,compare,acceptance,run_source,summary,digest
from .data import inventory,prepare
from .demo import DemoBackend,sources


def read_rows(path):
    with open(path,encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]


def main():
    p=argparse.ArgumentParser(description='SIDH: guarded task generation research prototype')
    sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo'); d.add_argument('--out',default='runs/demo')
    i=sub.add_parser('inventory'); i.add_argument('archive'); i.add_argument('--out',default='runs/inventory.json'); i.add_argument('--limit',type=int,default=0)
    n=sub.add_parser('prepare'); n.add_argument('jsonl'); n.add_argument('--out',default='data/splits')
    r=sub.add_parser('run'); r.add_argument('--splits',required=True); r.add_argument('--adapter',required=True,help='Trusted executable command; stdin/stdout JSON protocol')
    r.add_argument('--out',required=True); r.add_argument('--rounds',type=int,default=2); r.add_argument('--trials',type=int,default=4)
    a=p.parse_args()
    if a.command=='inventory': print(json.dumps(inventory(a.archive,a.out,a.limit),indent=2)); return
    if a.command=='prepare': print(json.dumps(prepare(a.jsonl,a.out),indent=2)); return
    out=Path(a.out)
    if out.exists() and any(out.iterdir()): raise SystemExit('Output directory must be new/empty to avoid mixing runs')
    out.mkdir(parents=True,exist_ok=True)
    if a.command=='demo':
        data=out/'synthetic.jsonl'; data.write_text(''.join(json.dumps(s)+'\n' for s in sources()))
        prepare(data,out/'splits'); split=out/'splits'; backend=DemoBackend(); rounds=2; trials=4
    else:
        split=Path(a.splits); backend=CommandBackend(shlex.split(a.adapter)); rounds=a.rounds; trials=a.trials
    rows={k:read_rows(split/f'{k}.jsonl') for k in ('train','dev','acceptance','test')}
    # Recheck input separation even if user hands in manually edited split files.
    from .core import split_sources
    all_rows=sum(rows.values(),[])
    ids=[s['id'] for s in all_rows]
    if len(ids)!=len(set(ids)): raise ValueError('overlapping/duplicate source IDs')
    seen_threads={}; seen_text={}
    import re
    for key,ss in rows.items():
        for s in ss:
            for store,value in ((seen_threads,s['thread_id']),(seen_text,re.sub(r'\s+',' ',s['text']).strip().lower())):
                if value in store and store[value]!=key: raise ValueError('thread/text leakage across splits')
                store[value]=key
    dump(out/'run-metadata.json',{'synthetic':backend.synthetic,'rounds':rounds,'trials':trials,
                                 'input_digest':digest(rows),'split_counts':{k:len(v) for k,v in rows.items()},
                                 'solver_adapter': 'DEMO' if backend.synthetic else a.adapter})
    current,history=optimize(rows['train'],rows['dev'],rows['acceptance'],backend,out/'optimization',rounds,trials)
    # Test only after optimization is frozen, no feedback to optimizer.
    b,c,v=compare(rows['test'],BASE,current,backend,out/'final-test',trials)
    report={'status':'SYNTHETIC_PROTOCOL_DEMO' if backend.synthetic else 'EXPERIMENTAL_RUN_REQUIRES_HUMAN_AUDIT',
            'synthetic':backend.synthetic,'backend_calls':backend.calls,'accepted_edits':sum(x['accepted'] for x in history),
            'final_test':acceptance(b,c,v),'limitations':[
                'Learnability is a finite-sample proxy, not demonstrated RL training gain.',
                'Literal-cell tasks only; formulas, charts, formatting, macros and native attachment preservation are unsupported.',
                'Fixed verifier prompt protects the defect gate; independent human defect audit is still required before publication.',
                'Command adapters are trusted processes, not sandboxed agents. Use process/network isolation for deployment.',
                'Synthetic demo metrics do not measure real source quality or real model behavior.' if backend.synthetic else 'Verify model identity, randomness, costs and judge independence in adapter logs.']}
    dump(out/'report.json',report); print(json.dumps(report,indent=2))

if __name__=='__main__': main()
