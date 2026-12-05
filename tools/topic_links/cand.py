import json, re, math, collections, itertools, sys
sys.path.insert(0, '/home/user/repo')
ctx = json.load(open('/tmp/links/ctx.json'))
pyqd = json.load(open('/home/user/repo/data/pyq/pyq.json'))
subs = {}
for f, sid in [('ir','international-relations'),('amc','ancient-medieval-culture'),('st','science-technology'),('society_sj','society-social-justice'),('ethics','ethics'),('isdm','internal-security'),('wpi','world-post-independence')]:
    for L in json.load(open(f'/mnt/project-files/new-subjects/{f}_architecture.json'))['layers']:
        for t in L['topics']: subs[f"{sid}-{t['code'].replace('.','-')}"] = ' '.join(t['subs'])
def subj(t):
    p = t.split('-')
    while p[-1].isdigit(): p.pop()
    return '-'.join(p) if not t.startswith('sociology-') else '-'.join(t.split('-')[:2])
qtext = collections.defaultdict(list); co = collections.Counter()
for q in pyqd['questions']:
    ts = q.get('topicIds', [])
    for t in ts: qtext[t].append(q['text'])
    for a, b in itertools.combinations(sorted(set(ts)), 2): co[(a, b)] += 1
STOP = set("the of and in to a is for on with which following as by be are its an or from at that this what how it india indian their these has have was were not can its discuss consider statements correct examine above given select using code answer".split())
def toks(s): return [w for w in re.findall(r'[a-z]{3,}', s.lower()) if w not in STOP]
docs = {t: toks((v['name'] + ' ') * 3 + v['ctx'] + ' ' + subs.get(t, '') + ' ' + ' '.join(qtext[t])) for t, v in ctx.items()}
df = collections.Counter(w for d in docs.values() for w in set(d)); N = len(docs)
vec = {}
for t, d in docs.items():
    tf = collections.Counter(d); v = {w: (1 + math.log(c)) * math.log(N / df[w]) for w, c in tf.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1; vec[t] = {w: x / n for w, x in v.items()}
def cos(a, b):
    va, vb = vec[a], vec[b]
    if len(va) > len(vb): va, vb = vb, va
    return sum(x * vb.get(w, 0) for w, x in va.items())
ids = list(ctx)
sim = {}
for a, b in itertools.combinations(ids, 2):
    s = cos(a, b); sim[(a, b)] = sim[(b, a)] = s
json.dump({'sim': {f'{a}|{b}': round(s, 3) for (a, b), s in sim.items() if a < b and s > 0.05},
           'co': {f'{a}|{b}': c for (a, b), c in co.items()}}, open('/tmp/links/scores.json', 'w'))
print('ok', len(sim))
