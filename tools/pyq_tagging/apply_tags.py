"""Apply PYQ tag specs to data/pyq/pyq.json. Usage: python apply_tags.py <repo> <specdir>"""
import json, os, sys, glob, collections
PFX = {"geo": "geography", "env": "environment", "mh": "modern-history", "s2": "sociology-2",
       "ir": "international-relations", "amc": "ancient-medieval-culture", "st": "science-technology",
       "ssj": "society-social-justice", "eth": "ethics", "is": "internal-security",
       "wpi": "world-post-independence"}
INHERIT = {"gs4.txt"}
repo, specdir = sys.argv[1], sys.argv[2]
valid = set()
for path in ("data/upsc_subjects_seed.json", "data/subject_additions_2026_12.json"):
    p = os.path.join(repo, path)
    if os.path.exists(p):
        doc = json.load(open(p))
        for s in doc.get("subjects", []):
            for t in s.get("topics", []):
                valid.add(t["id"])
pyq_path = os.path.join(repo, "data/pyq/pyq.json")
data = json.load(open(pyq_path))
qs = {q["id"]: q for q in data["questions"]}
order = [q["id"] for q in data["questions"]]

def parse(tagstr):
    out = []
    for part in tagstr.split("|"):
        pfx, codes = part.split(":")
        for c in codes.split(","):
            tid = PFX[pfx] + "-" + c.strip().replace(".", "-")
            if tid not in valid:
                raise SystemExit(f"unknown topic {tid}")
            out.append(tid)
    return out

spec = {}
for f in sorted(glob.glob(os.path.join(specdir, "*.txt"))):
    name = os.path.basename(f)
    listed = {}
    for line in open(f):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        qid, tag = line.split(None, 1)
        if qid not in qs:
            raise SystemExit(f"{name}: unknown question {qid}")
        listed[qid] = tag.strip()
    if name in INHERIT:
        # fill unlisted untagged ids of the same paper/year from the previous listed id
        prev = None
        for qid in order:
            q = qs[qid]
            if q.get("paper") != "GS4" or q.get("topicIds"):
                continue
            key = (q["year"], q["paper"])
            if qid in listed:
                prev = (key, listed[qid])
            elif prev and prev[0] == key:
                listed[qid] = prev[1]
    for qid, tag in listed.items():
        if qid in spec:
            raise SystemExit(f"duplicate {qid}")
        spec[qid] = tag

counts = collections.Counter()
skipped = collections.Counter()
for qid, tag in spec.items():
    q = qs[qid]
    if q.get("topicIds"):
        raise SystemExit(f"{qid} already tagged")
    if tag in ("X", "-"):
        skipped[tag] += 1
        continue
    tids = list(dict.fromkeys(parse(tag)))
    q["topicIds"] = tids
    first = tids[0]
    q["subjectId"] = next(s for s in sorted(PFX.values(), key=len, reverse=True) if first.startswith(s + "-"))
    counts[q["subjectId"]] += 1
for s in PFX.values():
    if s not in data["subjectsTagged"]:
        data["subjectsTagged"].append(s)
json.dump(data, open(pyq_path, "w"), ensure_ascii=False, indent=0)
print(dict(counts), dict(skipped), "total", sum(counts.values()))
