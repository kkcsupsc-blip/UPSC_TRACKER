import re, json, glob
FILES = {"polity": "Polity", "economy": "Economy", "geography": "Geography", "environment": "Environment",
         "modern-history": "Modern_History", "sociology-1": "Sociology_Paper1", "sociology-2": "Sociology_Paper2"}
seed = json.load(open('/home/user/repo/data/upsc_subjects_seed.json'))
add = json.load(open('/home/user/repo/data/subject_additions_2026_12.json'))
names = {t['id']: t['name'] for s in seed['subjects'] + add['subjects'] for t in s['topics']}
ctx = {}
for sid, key in FILES.items():
    path = glob.glob(f'/tmp/arch/*{key}*.txt')[0]
    lines = open(path).read().split('\n')
    cur = None; buf = []; stop = False
    def flush():
        if cur:
            tid = f"{sid}-{cur.replace('.', '-')}"
            ctx[tid] = re.sub(r'\s+', ' ', ' '.join(buf)).strip()
    for ln in lines:
        m = re.match(r'^(\d{1,2}\.\d{1,2}) (\S.*)$', ln)
        if m and f"{sid}-{m.group(1).replace('.', '-')}" in names:
            flush(); cur = m.group(1); buf = []; stop = False; continue
        if cur and not stop:
            if re.search(r'L0 (Base|Spine)|L1 Spine|Reading Protocol', ln):
                stop = True; continue
            buf.append(ln[26:] if len(ln) > 26 else '')
    flush()
for f, sid in [('ir', 'international-relations'), ('amc', 'ancient-medieval-culture'), ('st', 'science-technology'),
               ('society_sj', 'society-social-justice'), ('ethics', 'ethics'), ('isdm', 'internal-security'),
               ('wpi', 'world-post-independence')]:
    d = json.load(open(f'/mnt/project-files/new-subjects/{f}_architecture.json'))
    for L in d['layers']:
        for t in L['topics']:
            ctx[f"{sid}-{t['code'].replace('.', '-')}"] = f"PRE: {t['pre']} INTER: {t['inter']}"
missing = [t for t in names if t not in ctx]
print(len(ctx), 'missing', missing)
json.dump({t: {'name': names[t], 'ctx': ctx.get(t, '')} for t in names}, open('/tmp/links/ctx.json', 'w'), ensure_ascii=False, indent=0)
