import json, collections, re
P = {"pol":"polity","eco":"economy","geo":"geography","env":"environment","mh":"modern-history","s1":"sociology-1","s2":"sociology-2",
     "ir":"international-relations","amc":"ancient-medieval-culture","st":"science-technology","ssj":"society-social-justice",
     "eth":"ethics","is":"internal-security","wpi":"world-post-independence"}
ctx = json.load(open('/tmp/links/ctx.json')); res = json.load(open('/tmp/links/resolved.json'))
def tid(tok):
    p, c = tok.split(':'); t = P[p] + '-' + c.replace('.', '-')
    assert t in ctx, tok; return t
themes = []
for ln in open('/tmp/links/themes.txt'):
    ln = ln.strip()
    if not ln or ln.startswith('#'): continue
    name, toks = ln.split(':', 1)
    ids = list(dict.fromkeys(tid(x) for x in toks.split()))
    themes.append({"name": name.strip(), "topicIds": ids})
why = collections.defaultdict(dict)   # why[a][b] = reason
def add(a, b, r):
    if a == b: return
    for x, y in ((a, b), (b, a)):
        if y not in why[x]: why[x][y] = r
for t, links in res.items():
    for o, k in links.items():
        if k == 'ref': add(t, o, 'architecture')
for th in themes:
    for a in th['topicIds']:
        for b in th['topicIds']: add(a, b, 'theme:' + th['name'])
for t, links in res.items():
    for o, k in links.items():
        if k == 'same': add(t, o, 'architecture')
        elif k == 'pyq': add(t, o, 'pyq')
def subj(t):
    if t.startswith('sociology-'): return '-'.join(t.split('-')[:2])
    p = t.split('-')
    while p[-1].isdigit(): p.pop()
    return '-'.join(p)
nothemes = [t for t in ctx if not any(t in th['topicIds'] for th in themes)]
nocross = [t for t in ctx if not any(subj(o) != subj(t) for o in why[t])]
print('themes', len(themes), 'not in theme', nothemes, 'no cross', nocross)
deg = [len(why[t]) for t in ctx]; cross = [sum(1 for o in why[t] if subj(o) != subj(t)) for t in ctx]
print('links per topic min/avg/max', min(deg), sum(deg)/len(deg), max(deg), 'cross avg', sum(cross)/len(cross), 'pairs', sum(deg)//2)
json.dump({"themes": themes, "why": why}, open('/tmp/links/built.json', 'w'), indent=0)
