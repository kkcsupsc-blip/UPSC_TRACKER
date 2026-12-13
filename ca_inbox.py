"""UPSC Essentials link inbox: the week's Indian Express UPSC articles, collected from the section's public RSS feed.

Only titles, links and dates are kept (the feed carries no article text). A Sunday job reads the feed, suggests
topics for each article and commits `ca-inbox/index.json` to the data branch. The app reads that file and shows
the links as *suggestions*: on the Current Affairs page (by month, for the magazine catch-up), on topic pages and,
once current affairs is open, on revision items. A suggestion becomes a CA note only when you add it.
"""
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FEED_URL = "https://indianexpress.com/section/upsc-current-affairs/feed/"
ARTICLE_PREFIX = "https://indianexpress.com/article/upsc-current-affairs/"
IST = timezone(timedelta(hours=5, minutes=30))
MAX_TOPICS = 5
INDEX_VERSION = 1

# key: (label, group, gets topic suggestions)
SERIES = {
    "key": ("UPSC Key", "reading", True),
    "nugget": ("Knowledge Nugget", "reading", True),
    "special": ("UPSC Specials", "reading", True),
    "ethics": ("Ethics", "reading", True),
    "art-culture": ("Art and Culture", "reading", True),
    "beyond-trending": ("Beyond Trending", "reading", True),
    "issue-glance": ("Issue at a Glance", "reading", True),
    "top20": ("Top 20 Pointers", "weekly", False),
    "weekly-quiz": ("Weekly CA Quiz", "weekly", False),
    "mains-practice": ("Mains Answer Practice", "practice", True),
    "ethics-practice": ("Ethics Answer Practice", "practice", True),
    "quiz-polity": ("Polity quiz", "practice", False),
    "quiz-economy": ("Economy quiz", "practice", False),
    "quiz-st": ("S&T quiz", "practice", False),
    "quiz-envgeo": ("Environment & Geography quiz", "practice", False),
    "quiz-ir": ("IR quiz", "practice", False),
    "quiz-history": ("History quiz", "practice", False),
    "quiz": ("Subject quiz", "practice", False),
}
# What each series is, in one line (shown next to the links in the tracker).
_QUIZ_HINT = "5 Prelims-style MCQs on one subject, with answers explained. Try them before reading the explanations."
HINTS = {
    "key": "Daily. The day's main news stories, each mapped to the UPSC syllabus with background and practice questions. The one daily read.",
    "nugget": "A short explainer on one thing in the news (a species, scheme, index or place). Mostly static background: good for Prelims facts.",
    "special": "A longer explainer on a theme (policy, history, society). Good material for Mains answers.",
    "ethics": "A news event used as an ethics lesson. Useful examples for GS4 answers and case studies.",
    "art-culture": "Devdutt Pattanaik's column on art, culture and mythology. Optional background for Art and Culture.",
    "beyond-trending": "Explains the concept behind a trending debate. Optional, useful for essays.",
    "issue-glance": "A one-page roundup of a big issue. Quick revision.",
    "top20": "Every Monday: the past week's 20 key facts in one list. Quick weekly revision.",
    "weekly-quiz": "Every Saturday: 10 questions on the week's news, with answers.",
    "mains-practice": "Two Mains questions with points for a model answer. Practise writing or outlining one.",
    "ethics-practice": "A GS4 question and case study to practise.",
    "quiz-polity": _QUIZ_HINT, "quiz-economy": _QUIZ_HINT, "quiz-st": _QUIZ_HINT, "quiz-envgeo": _QUIZ_HINT,
    "quiz-ir": _QUIZ_HINT, "quiz-history": _QUIZ_HINT, "quiz": _QUIZ_HINT,
}


def series_hint(key):
    return HINTS.get(key, HINTS["special"])


QUIZ_SUBJECTS = (("polity", "quiz-polity"), ("economy", "quiz-economy"), ("science and technology", "quiz-st"),
                 ("environment and geography", "quiz-envgeo"), ("international relations", "quiz-ir"),
                 ("history", "quiz-history"))


def series_of(title, url=""):
    """The UPSC Essentials series an article belongs to, from its headline and link."""
    t = (title or "").lower()
    u = (url or "").lower()
    if "upsc key" in t or "/upsc-key" in u:
        return "key"
    if "nugget" in t:
        return "nugget"
    if "weekly current affairs quiz" in t:
        return "weekly-quiz"
    if "top 20" in t:
        return "top20"
    if "mains answer practice" in t:
        return "mains-practice"
    if "ethics answer practice" in t:
        return "ethics-practice"
    if "quiz" in t:
        for word, key in QUIZ_SUBJECTS:
            if word in t:
                return key
        return "quiz"
    if "devdutt" in t or "art and culture with" in t:
        return "art-culture"
    if "beyond trending" in t:
        return "beyond-trending"
    if "issue at a glance" in t:
        return "issue-glance"
    if "ethic" in t or "case study" in t:
        return "ethics"
    return "special"


def series_label(key):
    return SERIES.get(key, SERIES["special"])[0]


def series_group(key):
    return SERIES.get(key, SERIES["special"])[1]


def taggable(key):
    return SERIES.get(key, SERIES["special"])[2]


def clean_url(url):
    """The canonical article link, or None when it isn't a UPSC section article on indianexpress.com."""
    url = str(url or "").strip().split("?")[0].split("#")[0]
    if not url.startswith(ARTICLE_PREFIX) or len(url) > 400:
        return None
    return url if url.endswith("/") else url + "/"


def post_id(url):
    found = re.search(r"-(\d{5,})/?$", url or "")
    return found.group(1) if found else None


def ist_date(pub_date):
    """'Fri, 11 Dec 2026 11:30:26 +0000' → '2026-12-11' (the date in India)."""
    try:
        moment = parsedate_to_datetime(pub_date)
    except (TypeError, ValueError, IndexError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(IST).strftime("%Y-%m-%d")


def parse_feed(xml_text):
    """Articles in a WordPress RSS feed: [{id, url, title, series, published}], newest first, unusable ones dropped."""
    root = ET.fromstring(xml_text)
    items = []
    for node in root.iter("item"):
        url = clean_url(node.findtext("link"))
        title = re.sub(r"\s+", " ", node.findtext("title") or "").strip()
        published = ist_date(node.findtext("pubDate"))
        pid = None
        for child in node:
            if child.tag.endswith("post-id") and (child.text or "").strip().isdigit():
                pid = child.text.strip()
        pid = pid or post_id(url)
        if not (url and title and published and pid):
            continue
        items.append({"id": pid, "url": url, "title": title[:300], "series": series_of(title, url), "published": published})
    items.sort(key=lambda i: (i["published"], int(i["id"])), reverse=True)
    return items


def fetch_feed(url=FEED_URL, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "UPSC-Tracker/1.0 (personal RSS reader)",
                                               "Accept": "application/rss+xml, application/xml;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def empty_index():
    return {"version": INDEX_VERSION, "source": FEED_URL, "updatedAt": None, "items": []}


def clean_index(stored, known_topics=None):
    """Validate a stored index (it comes from git, so trust nothing). Unknown topic ids are dropped when
    known_topics is given."""
    value = empty_index()
    if not isinstance(stored, dict):
        return value
    value["updatedAt"] = str(stored.get("updatedAt") or "")[:40] or None
    seen = set()
    for item in stored.get("items") or []:
        if not isinstance(item, dict):
            continue
        url = clean_url(item.get("url"))
        pid = str(item.get("id") or post_id(url) or "")
        published = str(item.get("published") or "")[:10]
        title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()[:300]
        if not (url and pid.isdigit() and title and re.fullmatch(r"\d{4}-\d{2}-\d{2}", published)) or pid in seen:
            continue
        seen.add(pid)
        topics = [str(t)[:80] for t in (item.get("topicIds") or []) if isinstance(t, str) and t]
        if known_topics is not None:
            topics = [t for t in topics if t in known_topics]
        series = item.get("series") if item.get("series") in SERIES else series_of(title, url)
        value["items"].append({"id": pid, "url": url, "title": title, "series": series, "published": published,
                               "topicIds": list(dict.fromkeys(topics))[:MAX_TOPICS]})
    value["items"].sort(key=lambda i: (i["published"], int(i["id"])), reverse=True)
    return value


def new_items(feed_items, index):
    """Feed articles not yet in the index."""
    have = {i["id"] for i in index.get("items", [])}
    return [i for i in feed_items if i["id"] not in have]


def merge(index, items, suggestions, known_topics, now=None):
    """Add new items to the index with their suggested topics (validated). Existing entries are kept as they are."""
    merged = clean_index(index, known_topics)
    have = {i["id"] for i in merged["items"]}
    added = 0
    for item in items:
        if item["id"] in have:
            continue
        topics = suggestions.get(item["id"], []) if taggable(item["series"]) else []
        topics = [t for t in topics if isinstance(t, str) and t in known_topics]
        merged["items"].append({**{k: item[k] for k in ("id", "url", "title", "series", "published")},
                                "topicIds": list(dict.fromkeys(topics))[:MAX_TOPICS]})
        have.add(item["id"])
        added += 1
    merged["items"].sort(key=lambda i: (i["published"], int(i["id"])), reverse=True)
    merged["updatedAt"] = (now or datetime.now(IST)).isoformat(timespec="seconds")
    return merged, added


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default
