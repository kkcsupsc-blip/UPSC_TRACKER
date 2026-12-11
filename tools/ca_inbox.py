"""Weekly UPSC Essentials link inbox, used by the Sunday scheduled run.

  python tools/ca_inbox.py new --out /home/user/ca/new.json
      Read the UPSC section's RSS feed and list the articles not yet in ca-inbox/index.json on the data branch.
      Also writes the topic list (id | subject | topic) next to it as topics.txt, for the topic suggestions.
  python tools/ca_inbox.py merge --new /home/user/ca/new.json --suggestions /home/user/ca/suggestions.json --out /home/user/ca/index.out.json
      Add the new articles with their suggested topics (unknown topic ids are dropped) to the index.

suggestions.json maps an article id to a list of topic ids: {"11001070": ["science-technology-3-2"], ...}.
Only titles, links and dates are stored. Exit code 2 means the feed could not be read (nothing is written).
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import ca_inbox  # noqa: E402
import engine  # noqa: E402

INDEX_REF = "origin/data:ca-inbox/index.json"
DATA_REF = "origin/data:data/tracker_data.json"


def git_json(ref):
    """A JSON file from git, or None when it isn't there yet."""
    try:
        out = subprocess.run(["git", "show", ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return json.loads(out)
    except (subprocess.CalledProcessError, ValueError):
        return None


def tracker_topics(data_path=None):
    data = ca_inbox.load_json(data_path) if data_path else git_json(DATA_REF)
    if not data:
        sys.exit(f"Could not read the tracker data ({data_path or DATA_REF})")
    engine.migrate(data)
    return [(subject["name"], topic) for subject in data.get("subjects", []) for topic in subject.get("topics", [])]


def cmd_new(args):
    try:
        xml_text = open(args.feed_file, encoding="utf-8").read() if args.feed_file else ca_inbox.fetch_feed()
        feed = ca_inbox.parse_feed(xml_text)
    except Exception as error:  # network refusal, HTTP error, bad XML: report and write nothing
        print(f"FEED UNREADABLE: {type(error).__name__}: {error}")
        sys.exit(2)
    index = ca_inbox.load_json(args.index) if args.index else git_json(INDEX_REF)
    fresh = ca_inbox.new_items(feed, ca_inbox.clean_index(index))
    for item in fresh:
        item["needsTopics"] = ca_inbox.taggable(item["series"])
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(fresh, handle, indent=2, ensure_ascii=False)
    topics_path = os.path.join(os.path.dirname(os.path.abspath(args.out)), "topics.txt")
    with open(topics_path, "w", encoding="utf-8") as handle:
        for subject, topic in tracker_topics(args.data):
            handle.write(f"{topic['id']} | {subject} | {topic['name']}\n")
    oldest = feed[-1]["published"] if feed else None
    print(f"Feed: {len(feed)} articles back to {oldest}. New: {len(fresh)}, "
          f"{sum(1 for i in fresh if i['needsTopics'])} need topic suggestions. Topics list: {topics_path}")
    have = ca_inbox.clean_index(index)["items"]
    if have and oldest and have[0]["published"] < oldest:
        print(f"WARNING: gap. The index ends on {have[0]['published']} but the feed only goes back to {oldest}; "
              "articles in between are missing.")
    for item in fresh:
        flag = "*" if item["needsTopics"] else " "
        print(f"{flag} {item['id']} {item['published']} [{item['series']}] {item['title']}")


def cmd_merge(args):
    items = ca_inbox.load_json(args.new, [])
    suggestions = ca_inbox.load_json(args.suggestions, {}) if args.suggestions else {}
    if not isinstance(items, list) or not isinstance(suggestions, dict):
        sys.exit("new.json must be a list and suggestions.json an object")
    known = {topic["id"] for _, topic in tracker_topics(args.data)}
    unknown = sorted({t for ts in suggestions.values() if isinstance(ts, list) for t in ts if t not in known})
    index = ca_inbox.load_json(args.index) if args.index else git_json(INDEX_REF)
    merged, added = ca_inbox.merge(index or ca_inbox.empty_index(), items, suggestions, known)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(merged, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    new_ids = {str(x.get("id")) for x in items if isinstance(x, dict)}
    tagged = sum(1 for i in merged["items"] if i["id"] in new_ids and i["topicIds"])
    print(f"Added {added} articles ({tagged} with topics). Index now holds {len(merged['items'])}. Written to {args.out}")
    if unknown:
        print(f"Dropped unknown topic ids: {', '.join(unknown)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new")
    new.add_argument("--out", required=True)
    new.add_argument("--feed-file", help="read the feed from a file instead of the web (tests)")
    new.add_argument("--index", help=f"index file (default: {INDEX_REF})")
    new.add_argument("--data", help=f"tracker data file (default: {DATA_REF})")
    new.set_defaults(func=cmd_new)
    merge = sub.add_parser("merge")
    merge.add_argument("--new", required=True)
    merge.add_argument("--suggestions")
    merge.add_argument("--out", required=True)
    merge.add_argument("--index", help=f"index file (default: {INDEX_REF})")
    merge.add_argument("--data", help=f"tracker data file (default: {DATA_REF})")
    merge.set_defaults(func=cmd_merge)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
