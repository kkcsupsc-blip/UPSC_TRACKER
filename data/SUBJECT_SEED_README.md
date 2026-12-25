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
- The seven remaining GS subjects (100 topics) live in [subject_additions_2026_12.json](subject_additions_2026_12.json),
  built from the Dec 2026 topic architecture PDFs. The app adds them **once** to an existing tracker the next time it
  loads (`engine.add_subject_batches`): subjects that already exist are never touched, progress is kept, and a subject
  you delete afterwards is not added back. CSAT and Essay stay as plan lanes, not subjects.

| Added subject (Dec 2026) | Topics | Stream | Budget | Paper |
| --- | ---: | --- | ---: | --- |
| International Relations | 15 | GS Core #6 | 40 h | GS 2 |
| Ancient, Medieval History and Art & Culture | 25 | GS Core #7 | 90 h | GS 1 |
| Science & Technology | 14 | GS Core #8 | 40 h | GS 3 |
| Indian Society and Social Justice | 11 | Stream 2 #3 | 35 h | GS 1 |
| Ethics, Integrity and Aptitude | 16 | Stream 2 #4 | 60 h | GS 4 |
| Internal Security and Disaster Management | 9 | Stream 2 #5 | 30 h | GS 3 |
| World History and Post-Independence India | 10 | Stream 2 #6 | 35 h | GS 1 |

## 2028 books and syllabus update

[alignment_2028.json](alignment_2028.json) brings the books in line with the final 2028 resource map, and the topics in
line with the corrected `_2028` topic architecture documents: new page numbers, 24 topics with added syllabus points and
145 topics with corrected facts. The app applies it **once** (`engine.apply_content_updates`), also after an old backup
or the seed is imported. The seed files keep the original books. Progress is never touched, and a book list or topic
note you edited yourself is kept. Topics, budgets, order and dates did not change.

## Rebuild

To reset an installation, use **Settings → Import backup** with `upsc_subjects_seed.json`, or
**Settings → Fresh start** to clear progress but keep your subjects.

To regenerate the seed from the PDFs (they are not committed to the repository):

```bash
pip install -r requirements-seed.txt
python subject_seed.py --output data/upsc_subjects_seed.json
```
