# Related-topic map (Dec 2026)

`data/topic_links_2026_12.json` is built from three sources and merged once into each topic's
`relatedTopicIds` (see `engine.add_topic_links`):

1. **architecture**: topics named in the Pre-requisites / Inter-dependencies rows of each subject's
   topic-architecture PDF (`ctx.py` reads the PDFs, `resolve.py` turns "(2.2)", "Layer 3",
   "Modern History 9-2" into topic ids).
2. **pyq**: topics tagged together on one UPSC question (`data/pyq/pyq.json`).
3. **theme**: `themes.txt`, hand-built cross-subject themes; every pair inside a theme is linked.

`build.py` merges them (links are symmetric) and checks every topic has a cross-subject link.
The scripts read the architecture PDFs from a local copy, so re-running needs those files.
