"""Print the real UPSC questions (PYQs) tagged to one or more tracker topics, as JSON.

Usage: python tools/pyq_lookup.py <topic-id> [<topic-id> ...] [--limit 50]
Example: python tools/pyq_lookup.py polity-3-5 economy-2-1 --limit 20

For each topic: its PYQ weight, counts by year, themes and the latest Prelims and Mains questions
(pyq.topic_summary). A topic whose subject is not tagged yet, or an unknown id, prints null.
Used by the scheduled question-framer run, so it is a plain script the repository settings can allow.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pyq  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("topic_ids", nargs="+")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    result = {topic_id: pyq.topic_summary(topic_id, limit=max(1, args.limit)) for topic_id in args.topic_ids}
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
