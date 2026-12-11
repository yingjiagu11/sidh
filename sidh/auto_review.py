"""Automatic substitute for per-item human review of forum workbook pairs.

Two independent signals, both conservative (they prefer dropping a good pair
over keeping a bad one):

1. OP confirmation: the thread starter's first post after the candidate
   attachment confirms it worked, contains no complaint/follow-up wording, and
   the confirmation is attributable to the candidate's author.
2. Execution consistency: the candidate's answer cells are formulas, the
   recalculation engine reproduces their cached values, and under mutated
   numeric inputs they recalculate without new errors and actually respond.

Neither signal proves semantic correctness on mutated inputs; OP confirmation
covers only the original input. Outputs are labelled AUTO_FILTER, never
human-approved.
"""
import argparse, csv, hashlib, json, posixpath, random, re, tarfile, zipfile
from pathlib import Path
from xml.etree import ElementTree as E
from .excelforum import save
from .pair_audit import NS, RID, snapshot, same_value

# ---------------------------------------------------------------- raw threads

def extract_threads(archive, root):
    """Copy raw thread.json (per-post authors and attachments) for pilot threads."""
    root = Path(root)
    wanted = {int(p.name) for p in (root / 'pilot').iterdir() if p.is_dir()}
    found = set()
    with tarfile.open(archive, 'r|gz') as tar:
        for m in tar:
            if not (m.isfile() and m.name.endswith('/thread.json')):
                continue
            tid = int(m.name.split('/')[-2])
            if tid in wanted:
                (root / 'pilot' / str(tid) / 'thread.json').write_bytes(tar.extractfile(m).read())
                found.add(tid)
                if found == wanted:
                    break
    return {'wanted': len(wanted), 'found': len(found), 'missing': sorted(wanted - found)}

# ------------------------------------------------------------ OP confirmation

# Positive requires the OP to say the answer actually worked; courtesy thanks alone is not
# evidence. Negative: an explicit failure, a partial fix, or "I'll try it" (not yet tested).
# Follow-up questions ("works! how would I also...") do not negate the confirmation.
WORKED = re.compile(r"\b(works?|worked|working|perfect(ly)?|did the trick|that did it|solved|spot on|"
                    r"exactly (what|as|right)|like a charm|like magic|sorts me|does the job|nailed it|bang on|"
                    r"calculating correctly|is correct|are correct)\b", re.I)
THANKS = re.compile(r"\b(thank\w*|thx|ty|cheers|brilliant|awesome|excellent|elegant|great|fantastic|legend|"
                    r"appreciated?|amazing|wonderful)\b", re.I)
NEGATIVE = re.compile(r"\b(doesn'?t|does not|didn'?t|did not|isn'?t|won'?t|can'?t|cannot|don'?t|do not|not)\s+(quite\s+)?(seem\s+to\s+)?"
                      r"(work|do|give|return|calculat|show|pick|count|match|correct|right|what|summari[sz]|know that)\w*"
                      r"|\bnot\s+working\b|\b(getting|get|gives?|giving|returns?|returning|shows?|showing)\b[^.!?]{0,20}\b(error|#)"
                      r"|#(VALUE|N/A|REF|NAME|DIV/0|NUM|SPILL)!?|\bwrong\s+(result|answer|value|number|total)s?\b"
                      r"|\bincorrect\b|\bshould\s*n?'?t?\s+be\b|\bthe\s+only\s+(bit|thing|problem|issue)\b|\bunfortunately\b"
                      r"|\bstill\s+(not|no|doesn|didn|get|getting|shows?|returns?|a)\b|\b(partly|partially|except)\b"
                      r"|\b(1st|first|one)\s+part\b|\bcorrection\b|\bneed it in\b"
                      r"|\b(will|i'?ll|going to|let me)\s+(try|test|take a look|look|get back|check)\b"
                      # Round 012 additions (misses found in the 500-pair screen):
                      r"|\b(couldn'?t|could not|wouldn'?t|would not|can'?t|cannot|unable to|failed to)\b[^.!?]{0,25}\bwork"
                      r"|\b(nearly|almost)\s+(there|perfect\w*|works?|working|right|correct|done)\b"
                      r"|\bshould\s*(not|n'?t)\b|\bhowever\b[^.!?]{0,100}\b(not|no|isn'?t|doesn'?t|error)\b"
                      r"|\bbut\b[^.!?]{0,15}\b(in|on|with)\s+my\s+(real\s+|actual\s+|original\s+|main\s+)?"
                      r"(case|data|file|sheet|workbook|spreadsheet)\b", re.I)

# Normalize typographic apostrophes and detect negated success before positive cues.
# This remains a heuristic filter, not proof of an accepted answer.
NEGATED_SUCCESS = re.compile(
    r"\b(?:never|not|hasn't|haven't|hadn't|isn't|wasn't|weren't|aren't|didn't|doesn't|don't|won't|can't|cannot"
    r"|couldn't|wouldn't|shouldn't)"
    r"(?:\s+(?:really|actually|quite|fully|ever|been|yet|at\s+all)){0,4}\s+"
    r"(?:work\w*|solved|correct\w*|perfect\w*|right|exactly)\b", re.I)
# "I would have never solved this" is praise for the answer, not a failure report.
COUNTERFACTUAL = re.compile(r"\b(would|could|'d)\s+(have\s+|'ve\s+)?$", re.I)

def classify_reply(text):
    text = (text or '').replace('\u2019', "'").replace('\u2018', "'")
    for negated in NEGATED_SUCCESS.finditer(text):
        if not COUNTERFACTUAL.search(text[:negated.start()]):
            return 'negative', negated.group(0)
    for kind, pattern in (('negative', NEGATIVE), ('positive', WORKED), ('thanks_only', THANKS)):
        m = pattern.search(text)
        if m:
            return kind, m.group(0)
    return 'neutral', None

def op_confirmation(thread, candidate_id):
    posts = sorted(thread['posts'], key=lambda p: p['n'])
    op_id = posts[0]['author_id']
    cpost = next((p for p in posts if any(a['attachment_id'] == candidate_id for a in p.get('attachments', []))), None)
    out = {'candidate_post': None if cpost is None else cpost['n'],
           'candidate_author': None if cpost is None else cpost['author']}
    if cpost is None:
        return {**out, 'label': 'candidate_post_missing'}
    if cpost['author_id'] == op_id:
        return {**out, 'label': 'op_is_candidate_author'}
    later = [p for p in posts if p['n'] > cpost['n']]
    reply = next((p for p in later if p['author_id'] == op_id), None)
    if reply is None:
        return {**out, 'label': 'no_op_reply'}
    kind, cue = classify_reply(reply.get('text', ''))
    between = [p for p in later if p['n'] < reply['n']]
    credited = cpost['author'].lower() in (reply.get('text') or '').lower()
    out.update(op_reply_post=reply['n'], cue=cue, credited_by_name=credited,
               intervening_posts=[p['n'] for p in between],
               intervening_attachments=sum(len(p.get('attachments', [])) for p in between),
               op_reply_excerpt=(reply.get('text') or '')[:300])
    if kind != 'positive':
        return {**out, 'label': 'op_' + kind}
    # The thanks may refer to someone else's later answer unless it names the candidate's author.
    attributable = credited or not between
    return {**out, 'label': 'confirmed' if attributable else 'unattributed'}

# ------------------------------------------------------- formula dependencies

STRING = re.compile(r'"(?:[^"]|"")*"')
SHEET = r"(?:(?:'((?:[^']|'')+)'|([A-Za-z_][\w.]*))!)?"
CELL = re.compile(r"(?<![\w.\]\[])" + SHEET + r"\$?([A-Z]{1,3})\$?([0-9]{1,7})(?::\$?([A-Z]{1,3})\$?([0-9]{1,7}))?(?![\w(\[])")
COLUMN = re.compile(r"(?<![\w.\]\[])" + SHEET + r"\$?([A-Z]{1,3}):\$?([A-Z]{1,3})(?![\w(\[])")
TABLE = re.compile(r"(?<![\w.])([A-Za-z_][\w.]*)?\[((?:[^\[\]]|\[[^\[\]]*\])*)\]")
MAX_CELLS = 20000

def col_num(s):
    n = 0
    for ch in s:
        n = n * 26 + ord(ch) - 64
    return n

def col_name(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s

def split_addr(addr):
    m = re.fullmatch(r'([A-Z]+)([0-9]+)', addr)
    return col_num(m[1]), int(m[2])

def read_tables(path):
    """Structured-table definitions: {lowercase name: {sheet, ref, columns, header}}."""
    tables = {}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        rels = {e.attrib['Id']: e.attrib['Target'] for e in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sheet in E.fromstring(z.read('xl/workbook.xml')).find('m:sheets', NS):
            t = rels[sheet.attrib[RID]]
            part = t.lstrip('/') if t.startswith('/') else posixpath.normpath('xl/' + t)
            rel_part = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
            if rel_part not in names:
                continue
            for e in E.fromstring(z.read(rel_part)):
                if not e.attrib.get('Type', '').endswith('/table'):
                    continue
                tp = posixpath.normpath(posixpath.join(posixpath.dirname(part), e.attrib['Target']))
                if tp not in names:
                    continue
                x = E.fromstring(z.read(tp))
                tables[(x.attrib.get('displayName') or x.attrib.get('name')).lower()] = {
                    'sheet': sheet.attrib['name'], 'ref': x.attrib['ref'],
                    'header': int(x.attrib.get('headerRowCount', '1')),
                    'totals': int(x.attrib.get('totalsRowCount', '0')),
                    'columns': [c.attrib['name'] for c in x.find('m:tableColumns', NS)]}
    return tables

def table_cells(t, inner):
    a, b = t['ref'].split(':')
    (c1, r1), (c2, r2) = split_addr(a), split_addr(b)
    r1 += t['header']
    r2 -= t['totals']
    names = [n.strip().lstrip('@') for n in re.findall(r'\[([^\[\]]*)\]', inner)] or [inner.strip().lstrip('@')]
    lower = [c.lower() for c in t['columns']]
    idx = [lower.index(n.lower()) for n in names if n and not n.startswith('#') and n.lower() in lower]
    if ':' in inner and len(idx) == 2:
        idx = list(range(min(idx), max(idx) + 1))
    cols = [c1 + i for i in idx] or list(range(c1, c2 + 1))
    return [(t['sheet'], f'{col_name(c)}{r}') for c in cols for r in range(r1, r2 + 1)]

def references(formula, sheet, snap, tables, host_table=None):
    """Cells a formula reads. Returns (cells, unresolved_names)."""
    text = STRING.sub('""', formula or '')
    cells, unresolved = [], []
    def sheet_of(m):
        return (m.group(1) or '').replace("''", "'") or m.group(2) or sheet
    for m in TABLE.finditer(text):
        name = (m.group(1) or host_table or '').lower()
        if name in tables:
            cells += table_cells(tables[name], m.group(2))
        else:
            unresolved.append(m.group(0))
    text = TABLE.sub(' ', text)
    for m in COLUMN.finditer(text):
        s = sheet_of(m)
        lo, hi = sorted((col_num(m.group(3)), col_num(m.group(4))))
        cells += [(s, a) for a in snap['sheets'].get(s, {}) if lo <= split_addr(a)[0] <= hi]
    text = COLUMN.sub(' ', text)
    for m in CELL.finditer(text):
        s = sheet_of(m)
        c1, r1 = col_num(m.group(3)), int(m.group(4))
        c2, r2 = (col_num(m.group(5)), int(m.group(6))) if m.group(5) else (c1, r1)
        if (abs(c2 - c1) + 1) * (abs(r2 - r1) + 1) > MAX_CELLS:
            unresolved.append(m.group(0))
            continue
        cells += [(s, f'{col_name(c)}{r}') for c in range(min(c1, c2), max(c1, c2) + 1) for r in range(min(r1, r2), max(r1, r2) + 1)]
    return cells, unresolved

def host_table(tables, sheet, addr):
    c, r = split_addr(addr)
    for name, t in tables.items():
        a, b = t['ref'].split(':')
        (c1, r1), (c2, r2) = split_addr(a), split_addr(b)
        if t['sheet'] == sheet and c1 <= c <= c2 and r1 <= r <= r2:
            return name
    return None

def numeric_inputs(snap, outputs, tables):
    """Transitive constant numeric precedents of the output cells."""
    seen, inputs, unresolved = set(), [], []
    stack = list(outputs)
    while stack and len(seen) < MAX_CELLS:
        key = stack.pop()
        if key in seen:
            continue
        seen.add(key)
        cell = snap['sheets'].get(key[0], {}).get(key[1])
        if cell is None:
            continue
        if cell.get('formula'):
            refs, bad = references(cell['formula'].get('text'), key[0], snap, tables, host_table(tables, *key))
            unresolved += bad
            stack += [r for r in refs if r not in seen]
        elif key not in outputs and cell['type'] == 'n' and isinstance(cell['value'], float):
            inputs.append(key)
    return sorted(set(inputs)), sorted(set(unresolved))

# ------------------------------------------------------- execution consistency

LOCALE = 'en-US'  # forum workbooks are overwhelmingly English-locale; TEXT(date,"mmm") depends on it

def mutation_plan(snap, inputs, seed, variants=3):
    rng = random.Random(seed)
    plans = []
    for _ in range(variants):
        chosen = rng.sample(inputs, min(len(inputs), max(1, round(len(inputs) * 0.3)), 200))
        edits = {}
        for s, a in chosen:
            v = snap['sheets'][s][a]['value']
            if v == int(v):
                # Large integers are usually years, date serials or IDs: shift them modestly, never by decades.
                # Date serials move one month so month/period groupings actually change.
                new = (v + 1 if 1900 <= v <= 2100 else v + 31 if abs(v) >= 1000
                       else v + max(1, round(abs(v) * 0.25)))
            else:
                new = v * 1.25 if v else 1.0
            edits.setdefault(s, {})[a] = int(new) if new == int(new) else new
        plans.append(edits)
    return plans

def judge(outputs, shipped, original, variants, value_edits, unresolved):
    """Pure verdict over snapshots. original/variants are recalculated snapshots (or None if unavailable)."""
    cell = lambda snap, k: snap['sheets'].get(k[0], {}).get(k[1])
    reasons, flags = [], []
    if not outputs:
        return {'verdict': 'reject', 'reasons': ['no_formula_outputs'], 'flags': flags}
    if value_edits:
        flags.append('constant_value_edits')
    if unresolved:
        flags.append('unresolved_references')
    if original is None:
        return {'verdict': 'needs_engine', 'reasons': reasons, 'flags': flags}
    if any((cell(original, k) or {}).get('type') == 'e' for k in outputs):
        reasons.append('original_output_errors')
    mismatch = [k for k in outputs if not same_value(cell(shipped, k), cell(original, k))]
    if mismatch:
        reasons.append('reproduce_mismatch')
    if variants is None:
        reasons.append('no_numeric_inputs')
    else:
        # Mutating a lookup key can legitimately produce #N/A; reject only if every variant breaks.
        erring = [any((cell(v, k) or {}).get('type') == 'e' and (cell(original, k) or {}).get('type') != 'e' for k in outputs)
                  for v in variants]
        if all(erring):
            reasons.append('mutation_new_errors')
        elif any(erring):
            flags.append('mutation_errors_some_variants')
        # An error is not evidence of a successful response to changed inputs.
        # Require a complete, error-free output vector before using a variant.
        clean = [v for v in variants if all(
            cell(v, k) is not None and cell(v, k).get('type') != 'e'
            and cell(v, k).get('cache_present') for k in outputs)]
        responsive = [k for k in outputs if any(not same_value(cell(original, k), cell(v, k)) for v in clean)]
        if not responsive:
            reasons.append('insensitive_to_inputs')
        elif len(responsive) < len(outputs):
            flags.append('partially_insensitive')
    return {'verdict': 'reject' if reasons else 'pass', 'reasons': reasons, 'flags': flags,
            'reproduce_mismatch_cells': [list(k) for k in mismatch],
            'error_free_variants': len(clean) if variants is not None else 0}

def execution_check(folder, soffice=None, variants=3, work_root=None):
    """work_root: where recalculated copies go (default: <round>/auto-review/work, beside the pilot folder)."""
    folder = Path(folder)
    source = json.loads((folder / 'source.json').read_text())
    audit = json.loads((folder / 'pair-audit.json').read_text())
    cand = folder / f"{source['candidate_pair']['candidate']}.xlsx"
    shipped = snapshot(cand)
    tables = read_tables(cand)
    outputs = sorted({(c['sheet'], c['cell']) for c in audit['changes'] if (c.get('candidate') or {}).get('formula')})
    value_edits = [[c['sheet'], c['cell']] for c in audit['changes']
                   if c.get('candidate') and not c['candidate'].get('formula') and c['value_changed']]
    inputs, unresolved = numeric_inputs(shipped, outputs, tables)
    report = {'outputs': [list(k) for k in outputs], 'numeric_inputs': len(inputs), 'value_edits': value_edits,
              'unresolved_references': unresolved[:20]}
    if not outputs or not soffice:
        return {**report, **judge(outputs, shipped, None, None, value_edits, unresolved)}
    from .batch_native import patch, recalculate  # needs openpyxl; only imported when an engine is used
    work = Path(work_root or folder.parent.parent / 'auto-review' / 'work') / folder.name
    try:
        original = snapshot(recalculate(cand, work / 'original', soffice, LOCALE)[0])
        snaps = None
        if inputs:
            seed = int(hashlib.sha256(folder.name.encode()).hexdigest()[:8], 16)
            plans = mutation_plan(shipped, inputs, seed, variants)
            snaps = []
            for i, edits in enumerate(plans):
                staged = work / f'mutated-{i}' / 'input' / cand.name
                patch(cand, staged, edits)
                snaps.append(snapshot(recalculate(staged, work / f'mutated-{i}' / 'calculated', soffice, LOCALE)[0]))
            report['mutations'] = [{s: dict(sorted(v.items())[:10]) for s, v in p.items()} for p in plans]
    except Exception as e:  # engine failures are a reject, not a silent skip
        return {**report, 'verdict': 'reject', 'reasons': ['recalc_failed'], 'flags': [], 'error': str(e)[:300]}
    return {**report, **judge(outputs, shipped, original, snaps, value_edits, unresolved)}

# --------------------------------------------------------------------- driver

def run(root, soffice=None, engine_scope='confirmed'):
    root = Path(root)
    out_dir = root / 'auto-review'
    rows = []
    for folder in sorted(p for p in (root / 'pilot').iterdir() if p.is_dir()):
        source = json.loads((folder / 'source.json').read_text())
        raw = folder / 'thread.json'
        op = (op_confirmation(json.loads(raw.read_text()), source['candidate_pair']['candidate'])
              if raw.exists() else {'label': 'thread_json_missing'})
        use_engine = soffice if engine_scope == 'all' or op['label'] == 'confirmed' else None
        try:
            ex = execution_check(folder, use_engine)
        except Exception as e:
            ex = {'verdict': 'reject', 'reasons': ['read_failed'], 'flags': [], 'error': str(e)[:300]}
        keep = op['label'] == 'confirmed' and ex['verdict'] == 'pass'
        status = 'auto_keep' if keep else ('needs_engine' if op['label'] == 'confirmed' and ex['verdict'] == 'needs_engine' else 'auto_drop')
        if not use_engine and ex['verdict'] == 'needs_engine' and op['label'] != 'confirmed':
            ex['verdict'] = 'skipped_op_not_confirmed'
        item = {'thread_id': folder.name, 'url': source['url'], 'title': source['title'], 'status': status,
                'op_confirmation': op, 'execution': ex,
                'label_kind': 'AUTO_FILTER_NOT_HUMAN_APPROVED'}
        save(out_dir / f'{folder.name}.json', item)
        rows.append(item)
    count = lambda f: dict(sorted(__import__('collections').Counter(map(f, rows)).items()))
    summary = {'sample_size': len(rows), 'engine': bool(soffice),
               'status': count(lambda r: r['status']),
               'op_label': count(lambda r: r['op_confirmation']['label']),
               'execution_verdict': count(lambda r: r['execution']['verdict']),
               'execution_reasons': count(lambda r: ','.join(r['execution'].get('reasons', [])) or '-'),
               'limitations': ['OP confirmation is keyword-based and covers only the original input.',
                               'Mutation checks show formulas run and respond to inputs, not that mutated outputs are semantically correct.',
                               'Auto-kept pairs still need checked-cell scope and solver instruction before use as tasks.']}
    save(out_dir / 'summary.json', summary)
    with open(out_dir / 'auto-review.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['thread_id', 'status', 'op_label', 'op_cue', 'op_reply_excerpt', 'execution_verdict', 'reasons', 'flags',
                    'outputs', 'numeric_inputs', 'url'])
        for r in rows:
            o, x = r['op_confirmation'], r['execution']
            w.writerow([r['thread_id'], r['status'], o['label'], o.get('cue') or '', ' '.join((o.get('op_reply_excerpt') or '').split())[:200],
                        x['verdict'], ';'.join(x.get('reasons', [])), ';'.join(x.get('flags', [])),
                        len(x.get('outputs', [])), x.get('numeric_inputs', ''), r['url']])
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('extract-threads')
    e.add_argument('archive')
    e.add_argument('root')
    r = sub.add_parser('run')
    r.add_argument('root')
    r.add_argument('--soffice')
    r.add_argument('--engine-scope', choices=['confirmed', 'all'], default='confirmed',
                   help='recalculate only OP-confirmed pairs (default) or every pair')
    a = p.parse_args()
    print(json.dumps(extract_threads(a.archive, a.root)) if a.cmd == 'extract-threads' else '', end='')
    if a.cmd == 'run':
        run(a.root, a.soffice, a.engine_scope)

if __name__ == '__main__':
    main()
