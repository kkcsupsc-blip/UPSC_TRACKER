# Current-affairs tags for the PYQ database

Each question in `data/pyq/pyq.json` can carry four extra fields:

| Field | Values |
| --- | --- |
| `caLevel` | `static` (no news trigger), `static-in-news` (a static concept asked because of a recent event), `pure-ca` (needs knowledge of the event itself) |
| `hook` | The event in a few words |
| `hookYear` | Year of the event |
| `hookType` | One of `pyq.HOOK_TYPES` |

Specs live in `specs/*.txt`, one question per line: `<id> | <level> | <hook> | <hook year> | <hook type>`.
Apply them with `python tools/ca_tagging/apply_ca_tags.py . tools/ca_tagging/specs`.

The CA Trends page (`/api/pyq/ca`) and the review question plan read these tags. Until questions are tagged,
the page shows how many are done.

`specs/00-sample.txt` is the 50-question sample that was checked before the full run.
