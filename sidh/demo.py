"""Synthetic deterministic protocol fixture, NOT an LLM or research benchmark."""
from copy import deepcopy
from .core import BASE, digest


def sources(n=300):
    return [{'id':f'synthetic_{i}', 'thread_id':f'fixture_{i}', 'url':None,
             'synthetic':True,'text':f'SYNTHETIC FIXTURE {i}: Sheet1 A1={i+2}, A2={i+5}. Put their sum in B1.'}
            for i in range(n)]


class DemoBackend:
    synthetic=True
    def __init__(self): self.calls=0
    def call(self,role,payload,prompt=None):
        self.calls+=1
        if role=='curator':
            s=payload['source']; i=int(s['id'].split('_')[-1])
            return {'admit':True,'reason':'synthetic fixture',
                    'instruction':'Add A1 and A2 in Sheet1; put the result in B1.',
                    'evidence':[s['text']], 'initial':{'Sheet1':{'A1':i+2,'A2':i+5,'B1':None}},
                    'checks':[{'sheet':'Sheet1','cell':'B1','expected':2*i+7}]}
        if role=='builder':
            result={k:deepcopy(payload['spec'][k]) for k in ('instruction','evidence','initial','checks')}
            if 'STATE_OUTPUT_SCOPE' in (prompt or ''): result['instruction']+=' Leave other cells unchanged.'
            return result
        if role in ('auditor','verifier'): return {'valid':True,'defective':False,'issues':[]}
        if role=='solver':
            c=payload['initial']['Sheet1']; expected=c['A1']+c['A2']
            # Deliberately alternate to exercise learnability bookkeeping; not sampled policy behavior.
            return {'cells':{'Sheet1':{'B1':expected if payload['trial']%2==0 else -999}}}
        if role=='judge':
            a='Leave other cells unchanged.' in payload['A']['instruction']
            b='Leave other cells unchanged.' in payload['B']['instruction']
            return {'winner':'tie' if a==b else ('A' if a else 'B'),
                    'reason':'Synthetic fixture rule, not an independent quality judgment.'}
        if role=='optimizer':
            current=payload['current']['builder']
            return {'field':'builder','value':current+' STATE_OUTPUT_SCOPE',
                    'reason':'Synthetic edit exercises guard acceptance.'}
        raise ValueError(role)
