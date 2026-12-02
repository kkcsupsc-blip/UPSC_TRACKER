# Subject Dataset

[tracker_data.json](tracker_data.json) is the active data (it changes as you study and, on Render,
is synced to the `data` branch). [upsc_subjects_seed.json](upsc_subjects_seed.json) is the clean,
progress-free copy of the same subjects.

| Subject | Topics | Exam | Stream | Budget | Mains paper |
| --- | ---: | --- | --- | ---: | --- |
| Polity and Governance | 57 | Prelims + Mains | GS Core #1 | 120 h | GS 2 |
| Economy | 37 | Prelims + Mains | GS Core #2 | 110 h | GS 3 |
| Geography | 35 | Prelims + Mains | GS Core #3 | 110 h | GS 1 |
| Environment and Ecology | 21 | Prelims + Mains | GS Core #4 | 60 h | GS 3 |
| Modern History | 22 | Prelims + Mains | GS Core #5 | 65 h | GS 1 |
| Sociology Paper I | 18 | Mains | Stream 2 #1 | 150 h | Optional I |
| Sociology Paper II | 21 | Mains | Stream 2 #2 | 120 h | Optional II |
| **Total** | **211** | | | **735 h** | |

- Main numbered topics only, in source-document order, with original codes, layer names and PDF page references.
- Each subject keeps its bounded sources (foundation / spine / depth) from the PDFs.
- Streams, order, budgets, target dates and papers follow [docs/STRATEGY_2028.md](../docs/STRATEGY_2028.md) §3; all are editable in the app.
- No progress: every topic is `not-started`; logs, repairs, tests and notes are empty.
- The topic list follows the PDF architecture; it is not a verified audit of the official syllabus.
  Subjects without a source document (Ancient/Medieval/Art & Culture, S&T, IR, Society, Ethics,
  Security, World/Post-Independence History, CSAT, Essay) are added in the app with **Subjects → Add subject**.

## Rebuild

To reset an installation, use **Settings → Import backup** with `upsc_subjects_seed.json`, or
**Settings → Fresh start** to clear progress but keep your subjects.

To regenerate the seed from the PDFs (they are not committed to the repository):

```bash
pip install -r requirements-seed.txt
python subject_seed.py --output data/upsc_subjects_seed.json
```
