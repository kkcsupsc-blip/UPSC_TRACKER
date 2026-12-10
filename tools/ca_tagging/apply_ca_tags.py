"""Apply current-affairs tags to data/pyq/pyq.json.

Usage: python tools/ca_tagging/apply_ca_tags.py <repo> <specdir>

Each spec line:  <question id> | <level> | <hook> | <hook year> | <hook type>
level is static, static-in-news or pure-ca. A static line needs no hook:  P2016-003 | static
Lines starting with # are comments. Later files win over earlier ones (sorted by name).
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import pyq  # noqa: E402


def parse_line(line):
    parts = [p.strip() for p in line.split("|")]
    qid, level = parts[0], parts[1] if len(parts) > 1 else ""
    if level not in pyq.CA_LEVELS:
        raise ValueError(f"{qid}: unknown level {level!r}")
    tag = {"caLevel": level}
    if level != "static":
        hook = parts[2] if len(parts) > 2 else ""
        year = parts[3] if len(parts) > 3 else ""
        kind = parts[4] if len(parts) > 4 else ""
        if not hook:
            raise ValueError(f"{qid}: a {level} question needs a hook")
        if kind not in pyq.HOOK_TYPES:
            raise ValueError(f"{qid}: unknown hook type {kind!r}")
        tag.update(hook=hook[:160], hookYear=int(year) if year.isdigit() else None, hookType=kind)
    return qid, tag


def apply(repo, specdir):
    path = os.path.join(repo, "data", "pyq", "pyq.json")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    by_id = {q["id"]: q for q in data["questions"]}
    tags = {}
    for spec in sorted(glob.glob(os.path.join(specdir, "*.txt"))):
        for raw in open(spec, encoding="utf-8"):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            qid, tag = parse_line(line)
            if qid not in by_id:
                raise ValueError(f"{os.path.basename(spec)}: unknown question {qid}")
            tags[qid] = tag
    for qid, tag in tags.items():
        question = by_id[qid]
        for key in ("caLevel", "hook", "hookYear", "hookType"):
            question.pop(key, None)
        question.update(tag)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=0)
    return len(tags)


if __name__ == "__main__":
    print(f"tagged {apply(sys.argv[1], sys.argv[2])} questions")
