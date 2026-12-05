import json, re, collections
ctx = json.load(open('/tmp/links/ctx.json')); sc = json.load(open('/tmp/links/scores.json'))
sim = collections.defaultdict(float)
for k, v in sc['sim'].items(): a, b = k.split('|'); sim[(a, b)] = sim[(b, a)] = v
co = collections.Counter()
for k, v in sc['co'].items(): a, b = k.split('|'); co[(a, b)] = co[(b, a)] = v
def subj(t):
    if t.startswith('sociology-'): return '-'.join(t.split('-')[:2])
    p = t.split('-')
    while p[-1].isdigit(): p.pop()
    return '-'.join(p)
bys = collections.defaultdict(list)
for t in ctx: bys[subj(t)].append(t)
ALIAS = [('polity', r'\bPolity\b|\bConstitution(al)? law\b|\bGS-?II polity'), ('economy', r'\bEconom(y|ics)\b'),
 ('geography', r'\bGeography\b'), ('environment', r'\bEnvironment\b|\bEcology\b'),
 ('modern-history', r'\bModern History\b|\bFreedom Struggle\b|\bNational Movement\b'),
 ('international-relations', r'\bInternational Relations\b|\bIR\b|\bForeign Policy\b'),
 ('ancient-medieval-culture', r'\bArt (&|and) Culture\b|\bAncient\b|\bMedieval\b'),
 ('science-technology', r'\bS&T\b|\bScience (&|and) Tech'), ('society-social-justice', r'\bSocial Justice\b|\bIndian Society\b|\bGS-?I (society|social)'),
 ('ethics', r'\bEthics\b|\bGS-?IV\b|\bGS4\b'), ('internal-security', r'\bInternal Security\b|\bDisaster Management\b|\bDM Act\b'),
 ('world-post-independence', r'\bWorld History\b|\bPost-Independence\b|\bWorld/Post'),
 ('sociology-1', r'\bSociology Paper 1\b|\bSociology P1\b'), ('sociology-2', r'\bSociology Paper 2\b|\bSociology P2\b|\bSociology optional\b|\bSociology\b')]
NAME2SID = {'polity':'polity','economy':'economy','geography':'geography','environment':'environment','modern history':'modern-history',
 'international relations':'international-relations','ir':'international-relations','art & culture':'ancient-medieval-culture','ancient':'ancient-medieval-culture',
 's&t':'science-technology','science & technology':'science-technology','society':'society-social-justice','social justice':'society-social-justice',
 'ethics':'ethics','internal security':'internal-security','dm':'internal-security','world history':'world-post-independence','post-independence':'world-post-independence',
 'world/post-independence history':'world-post-independence','paper 1':'sociology-1','paper 2':'sociology-2'}
def best(t, sid, n=1, exclude=()):
    c = sorted((x for x in bys[sid] if x != t and x not in exclude), key=lambda x: -sim[(t, x)])
    return c[:n]
out = {}
for t, v in ctx.items():
    s = subj(t); text = v['ctx']; links = collections.OrderedDict()
    if s in ('sociology-1', 'sociology-2'):
        other = 'sociology-1' if s == 'sociology-2' else 'sociology-2'
        # "Paper 1 Layer 2" / "Paper 1 thinkers"
        for m in re.finditer(r'Paper ([12])(?: Layer (\d+))?', text):
            sid = 'sociology-' + m.group(1)
            if sid == s and not m.group(2): continue
            pool = [x for x in bys[sid] if not m.group(2) or x.split('-')[2] == m.group(2)]
            pool = [x for x in pool if x != t]
            if pool: links[max(pool, key=lambda x: sim[(t, x)])] = 'ref'
    # explicit "<Subject> N.N" or "N-N"
    for m in re.finditer(r'(Polity|Economy|Geography|Environment|Modern History|IR|International Relations|Art & Culture|Ancient|S&T|Society|Ethics|Internal Security|World History|Post-Independence|World/Post-Independence History)[^\d;.]{0,25}?(\d{1,2})[.-](\d{1,2})\b', text):
        sid = NAME2SID.get(m.group(1).lower()); tid = f'{sid}-{m.group(2)}-{m.group(3)}'
        if tid in ctx and tid != t: links[tid] = 'ref'
    # same-subject codes and ranges
    for m in re.finditer(r'(?<![\d.\-])(\d{1,2})\.(\d{1,2})(?:\s*[-–]\s*(\d{1,2})\.(\d{1,2}))?(?![\d])', text):
        a1, a2 = int(m.group(1)), int(m.group(2))
        rng = [(a1, a2)]
        if m.group(3) and int(m.group(3)) == a1: rng = [(a1, k) for k in range(a2, int(m.group(4)) + 1)]
        for x, y in rng:
            tid = f'{s}-{x}-{y}'
            if tid in ctx and tid != t and tid not in links: links[tid] = 'same'
    for m in re.finditer(r'Layer (\d+)', text):
        if s.startswith('sociology') and re.search(r'Paper [12] Layer ' + m.group(1), text): continue
        pool = [x for x in bys[s] if x.split('-')[-2] == m.group(1) and x != t]
        if pool:
            b = max(pool, key=lambda x: sim[(t, x)])
            links.setdefault(b, 'same')
    # subject mentions -> best topic there
    for sid, rx in ALIAS:
        if sid == s: continue
        if re.search(rx, text) and not any(subj(x) == sid for x in links):
            links[best(t, sid)[0]] = 'mention'
    for (a, b), c in co.items():
        if a == t and b not in links: links[b] = 'pyq'
    out[t] = links
json.dump(out, open('/tmp/links/resolved.json', 'w'), indent=0)
cnt = collections.Counter(k for l in out.values() for k in l.values())
print(cnt, sum(1 for l in out.values() if not l))
for t in ['polity-2-1', 'geography-6-1', 'international-relations-1-1', 'sociology-2-3-1', 'ethics-6-2', 'economy-8-1']:
    print(t, ctx[t]['name'][:40], '->', [(x, k) for x, k in out[t].items()])
