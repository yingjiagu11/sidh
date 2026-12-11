"""Bounded streaming inventory and strict normalized JSONL import.
Never extracts or executes archive members. Unknown scraper layouts require mapping.
"""
import collections, json, re, tarfile
from pathlib import PurePosixPath
from .core import digest, dump, split_sources


def inventory(path,out,limit=0):
    extensions=collections.Counter(); members=[]; unsafe=[]; total=0; count=0
    with tarfile.open(path,'r|gz') as archive:
        for item in archive:
            count+=1; total+=item.size
            p=PurePosixPath(item.name)
            if p.is_absolute() or '..' in p.parts or item.issym() or item.islnk(): unsafe.append(item.name)
            extensions[p.suffix.lower()]+=1
            if len(members)<100: members.append({'name':item.name,'size':item.size,'regular':item.isfile()})
            if limit and count>=limit: break
    report={'members_scanned':count,'partial':bool(limit and count>=limit),
            'uncompressed_bytes_scanned':total,'extensions':dict(extensions),
            'first_100_members':members,'unsafe_members':unsafe,
            'note':'Inventory only; no files extracted. Map actual scraper fields before import.'}
    dump(out,report); return report


def prepare(path,out,seed=42):
    sources=[]; seen=set()
    with open(path,encoding='utf-8') as stream:
        for line_no,line in enumerate(stream,1):
            if not line.strip(): continue
            if len(line)>2_000_000: raise ValueError(f'line {line_no}: source too large')
            s=json.loads(line)
            for key in ('id','thread_id','text'):
                if not isinstance(s.get(key),str) or not s[key].strip(): raise ValueError(f'line {line_no}: missing {key}')
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',s['id']): raise ValueError('unsafe source ID')
            if s['id'] in seen: raise ValueError('duplicate source ID')
            seen.add(s['id']); sources.append(s)
    splits=split_sources(sources,seed)
    manifest={'seed':seed,'source_count':len(sources),'input_sha256':digest(sources),
              'split_counts':{k:len(v) for k,v in splits.items()},
              'limitations':['Exact duplicate and thread grouping only; near-duplicates require additional review.']}
    from pathlib import Path
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    for key,rows in splits.items():
        (out/f'{key}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    dump(out/'manifest.json',manifest)
    return manifest
