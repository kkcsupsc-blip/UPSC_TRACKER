# PYQ tagging specs (Dec 2026)

Tags for every subject other than Polity, Economy and Sociology-1 (tagged earlier).
Already applied to `data/pyq/pyq.json`; the script refuses to re-tag a tagged question.

Spec line: `ID prefix:code,code|prefix:code`. Topic id = subject id + "-" + code with "." → "-".
`X` = OCR fragment, `-` = off-syllabus (sports, awards, CSAT-style cases) — both left untagged.
In `gs4.txt` an unlisted id inherits the previous listed id of the same paper (parts of one case study).
Essay questions are not tagged.

    python tools/pyq_tagging/apply_tags.py . tools/pyq_tagging/specs
