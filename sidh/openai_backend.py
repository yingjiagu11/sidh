"""Budgeted OpenAI Responses adapter; standard-library HTTP, no automatic retries."""
import fcntl,hashlib,json,os,urllib.request,urllib.error
from pathlib import Path
MODEL='gpt-5.4-mini-2026-03-17'
INPUT_RATE=.75/1_000_000
OUTPUT_RATE=4.5/1_000_000
class BudgetExceeded(RuntimeError):pass
class APIError(RuntimeError):pass

def bound_cost(body):
    # UTF-8 bytes overbound normal text tokenization; extra allowance covers framing.
    return (len(json.dumps(body,ensure_ascii=False).encode())+4096)*INPUT_RATE+body['max_output_tokens']*OUTPUT_RATE

def parse_response(response):
    if response.get('status')!='completed':raise APIError('Response incomplete; usage recorded, no automatic retry')
    parts=[c['text'] for x in response.get('output',[]) for c in x.get('content',[]) if c.get('type')=='output_text']
    if not parts:raise APIError('No output text (possible refusal); usage recorded')
    return json.loads(''.join(parts))

class Client:
    def __init__(self,key_file,ledger,budget=1.0):
        self.key_file=Path(key_file);self.ledger=Path(ledger);self.budget=budget
        self.ledger.parent.mkdir(parents=True,exist_ok=True)
    def call(self,role,payload,instructions,schema,max_output_tokens=5000):
        body={'model':MODEL,'store':False,'service_tier':'default','reasoning':{'effort':'low'},
              'max_output_tokens':max_output_tokens,'instructions':instructions,
              'input':json.dumps(payload,ensure_ascii=False),
              'text':{'format':{'type':'json_schema','name':'sidh_'+role,'strict':True,'schema':schema}}}
        reserved=bound_cost(body)
        if reserved>.15:raise BudgetExceeded('Single request bound exceeds $0.15; shrink payload')
        with self.ledger.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            state=json.loads(self.ledger.read_text()) if self.ledger.exists() else {'budget_usd':self.budget,'calls':[]}
            if state['budget_usd']!=self.budget:raise BudgetExceeded('Budget cannot change within a ledger')
            charged=sum(c['accounted_usd'] for c in state['calls'])
            # Keep a 20% margin below the user limit. Unknown/failing requests keep full reservation.
            if charged+reserved>self.budget*.8:raise BudgetExceeded('Next request would exceed conservative budget cap')
            entry={'role':role,'model':MODEL,'request_sha256':hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),
                   'reserved_usd':reserved,'accounted_usd':reserved,'state':'reserved'}
            state['calls'].append(entry);self.ledger.write_text(json.dumps(state,indent=2))
            key=self.key_file.read_text().strip()
            req=urllib.request.Request('https://api.openai.com/v1/responses',data=json.dumps(body).encode(),
                headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
            try:
                with urllib.request.urlopen(req,timeout=150) as r:response=json.load(r)
            except urllib.error.HTTPError as exc:
                entry.update(state='http_error',http_status=exc.code)
                # Do not print response bodies, headers, credentials, or tracebacks.
                self.ledger.write_text(json.dumps(state,indent=2))
                raise APIError(f'OpenAI HTTP {exc.code}; stopped without retry') from None
            except (OSError,ValueError):
                entry['state']='network_or_decode_error';self.ledger.write_text(json.dumps(state,indent=2))
                raise APIError('Network/response failure; full reservation retained, no retry') from None
            usage=response.get('usage');entry.update(response_id=response.get('id'),response_status=response.get('status'))
            if usage and 'input_tokens' in usage and 'output_tokens' in usage:
                cost=usage['input_tokens']*INPUT_RATE+usage['output_tokens']*OUTPUT_RATE
                entry.update(usage=usage,estimated_usd=cost,accounted_usd=cost,state='received')
            self.ledger.write_text(json.dumps(state,indent=2))
            if entry['accounted_usd']>reserved:raise BudgetExceeded('Unexpected usage above reservation; stop and review')
            return parse_response(response)
