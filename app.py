"""UPSC CSE Tracker — Flask backend.

All planning rules live in engine.py (see docs/STRATEGY_2028.md). This module handles
login, storage (local JSON + optional GitHub sync for Render), and the JSON API.

Login credentials come from environment variables, never from source:
    TRACKER_USERNAME        required
    TRACKER_PASSWORD_HASH   a werkzeug hash (preferred), or
    TRACKER_PASSWORD        plain password (hashed in memory at startup)
    FLASK_SECRET_KEY        optional; otherwise a local .flask_secret file is used
"""

import base64
import copy
import json
import os
import re
import secrets
import tempfile
import threading
import time
import atexit
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from flask import Flask, g, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import ca_inbox
import engine
import mains as mains_cards
import prelims as prelims_sheets
import pyq
import review

IST = engine.IST
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DATA_FILE = os.environ.get("TRACKER_DATA_FILE", os.path.join(DATA_DIR, "tracker_data.json"))
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {".html", ".htm"}
os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)

app = Flask(__name__)


# ── Secrets & login ─────────────────────────────────────────────────────────

def _secret_key():
    if os.environ.get("FLASK_SECRET_KEY"):
        return os.environ["FLASK_SECRET_KEY"]
    path = os.path.join(BASE_DIR, ".flask_secret")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    key = secrets.token_hex(32)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(key)
    return key


app.secret_key = _secret_key()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=timedelta(days=30))

AUTH_USERNAME = os.environ.get("TRACKER_USERNAME", "")
AUTH_PASSWORD_HASH = os.environ.get("TRACKER_PASSWORD_HASH") or (
    generate_password_hash(os.environ["TRACKER_PASSWORD"]) if os.environ.get("TRACKER_PASSWORD") else "")
LOGIN_CONFIGURED = bool(AUTH_USERNAME and AUTH_PASSWORD_HASH)
_failed_logins = {}


@app.before_request
def require_login():
    if request.path.startswith(("/login", "/static/")) or request.path == "/sw.js":
        return None
    if app.config.get("TESTING") and app.config.get("LOGIN_DISABLED"):
        return None
    if not session.get("logged_in"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not logged in"}), 401
        return redirect(url_for("login_page"))
    return None


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if not LOGIN_CONFIGURED:
        return render_template("login.html", error="Login is not configured on the server. Set TRACKER_USERNAME and "
                                                   "TRACKER_PASSWORD (or TRACKER_PASSWORD_HASH) environment variables."), 503
    error = None
    if request.method == "POST":
        client = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
        failures = [stamp for stamp in _failed_logins.get(client, []) if time.time() - stamp < 300]
        if len(failures) >= 5:
            return render_template("login.html", error="Too many attempts. Wait 5 minutes and try again."), 429
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if secrets.compare_digest(username, AUTH_USERNAME) and check_password_hash(AUTH_PASSWORD_HASH, password):
            _failed_logins.pop(client, None)
            session.clear()
            session.permanent = True
            session["logged_in"] = True
            return redirect(url_for("index"))
        failures.append(time.time())
        _failed_logins[client] = failures
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_page"))


# ── Storage ─────────────────────────────────────────────────────────────────

_data_lock = threading.RLock()


@app.before_request
def _lock_data_request():
    if request.path.startswith("/api/"):
        _data_lock.acquire()
        g._data_lock_held = True


@app.teardown_request
def _unlock_data_request(error=None):
    if g.pop("_data_lock_held", False):
        _data_lock.release()


# GitHub sync keeps progress across Render free-tier redeploys.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "data")
_GITHUB_FILE_PATH = "data/tracker_data.json"


class GithubUnavailable(Exception):
    """GitHub could not be reached or refused the request (not the same as "file not there")."""


def _gh_api(endpoint, method="GET", body=None, strict=False):
    """Call the GitHub REST API. Returns the JSON, or None on any failure.

    With strict=True a 404 still returns None ("not there") but any other failure raises
    GithubUnavailable, so callers can tell "no backup yet" from "backup unreachable".
    """
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    url = f"https://api.github.com/repos/{GITHUB_REPO}/{endpoint}"
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json",
               "User-Agent": "UPSC-Tracker"}
    payload = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        print(f"[GitHub Sync] API error ({method} {endpoint}): HTTP {error.code}")
        if strict and error.code != 404:
            raise GithubUnavailable(f"HTTP {error.code}") from None
        return None
    except Exception as error:  # network problems must never break the app
        print(f"[GitHub Sync] API error ({method} {endpoint}): {type(error).__name__}")
        if strict:
            raise GithubUnavailable(type(error).__name__) from None
        return None


def _gh_file(path, strict=False):
    """(json content, sha) of a file on the data branch, or (None, None) when it isn't there.

    The contents API leaves `content` empty for files over 1 MB, so those are read through the blobs API.
    """
    result = _gh_api(f"contents/{path}?ref={GITHUB_BRANCH}", strict=strict)
    if not result or "sha" not in result:
        return None, None
    raw = result.get("content") or ""
    if not raw or result.get("encoding") == "none":
        blob = _gh_api(f"git/blobs/{result['sha']}", strict=strict)
        raw = (blob or {}).get("content") or ""
        if not raw:
            if strict:
                raise GithubUnavailable("empty blob")
            return None, result["sha"]
    try:
        return json.loads(base64.b64decode(raw).decode("utf-8")), result["sha"]
    except ValueError:
        if strict:
            raise GithubUnavailable("unreadable backup") from None
        return None, result["sha"]


def _gh_fetch_data():
    """The backed-up tracker data, None when there is no backup yet. Raises GithubUnavailable on errors."""
    return _gh_file(_GITHUB_FILE_PATH, strict=True)[0]


def _gh_push_data(snapshot):
    """Write the snapshot to the data branch. Raises GithubUnavailable if GitHub didn't take it."""
    _, sha = _gh_file(_GITHUB_FILE_PATH, strict=True)
    body = {"message": f"Auto-sync tracker data ({datetime.now(IST).strftime('%Y-%m-%d %H:%M IST')})",
            "content": base64.b64encode(json.dumps(snapshot, indent=2, ensure_ascii=False).encode("utf-8")).decode("ascii"),
            "branch": GITHUB_BRANCH}
    if sha:
        body["sha"] = sha
    if not _gh_api(f"contents/{_GITHUB_FILE_PATH}", method="PUT", body=body, strict=True):
        raise GithubUnavailable("push not accepted")


_push_state = {"thread": None, "queued": None}
_push_lock = threading.Lock()
# What the UI shows about the backup: last good push, and the last problem if it isn't solved yet.
_sync = {"lastPushAt": None, "error": None, "restoreError": None, "retryAt": 0.0}
PUSH_RETRY_SECONDS = (5, 15, 60, 120, 300)


def _gh_push_worker():
    attempt = 0
    while True:
        with _push_lock:
            snapshot = _push_state["queued"]
            _push_state["queued"] = None
            if snapshot is None:
                _push_state["thread"] = None
                return
        try:
            _gh_push_data(snapshot)
            attempt = 0
            _sync.update(lastPushAt=datetime.now(IST).isoformat(timespec="seconds"), error=None)
        except Exception as error:
            print(f"[GitHub Sync] Background push failed ({type(error).__name__})")
            _sync["error"] = f"Backup to GitHub failed ({error}); retrying"
            with _push_lock:
                # Retry this snapshot unless a newer one is already waiting.
                if _push_state["queued"] is None:
                    _push_state["queued"] = snapshot
            time.sleep(PUSH_RETRY_SECONDS[min(attempt, len(PUSH_RETRY_SECONDS) - 1)])
            attempt += 1


def _gh_push_async(data):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return
    with _push_lock:
        _push_state["queued"] = copy.deepcopy(data)
        if _push_state["thread"] is None:
            _push_state["thread"] = threading.Thread(target=_gh_push_worker, daemon=True)
            _push_state["thread"].start()


@atexit.register
def _drain_push():
    thread = _push_state.get("thread")
    if thread and thread.is_alive():
        thread.join(timeout=20)


_first_load = {"pending": True}


def _atomic_write(data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=os.path.dirname(DATA_FILE),
                                         prefix=".tracker-data-", suffix=".tmp") as handle:
            temporary = handle.name
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, DATA_FILE)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


RESTORE_RETRY_SECONDS = 20


def load_data():
    with _data_lock:
        changed = False
        try:
            with open(DATA_FILE, encoding="utf-8") as handle:
                data = json.load(handle)
        except FileNotFoundError:
            data, changed = engine.default_data(), True
        if _first_load["pending"] and GITHUB_TOKEN and GITHUB_REPO and time.time() >= _sync["retryAt"]:
            try:
                remote = _gh_fetch_data()
            except GithubUnavailable as error:
                # Never fall back to the local copy for writing: after a redeploy it is an old file, and the
                # next save would push it over your real backup. Reads work; saves wait until GitHub answers.
                _sync.update(restoreError=f"Couldn't load your backup from GitHub ({error})", retryAt=time.time() + RESTORE_RETRY_SECONDS)
                engine.migrate(data)
                return data
            if isinstance(remote, dict) and remote.get("subjects"):
                data, changed = remote, True
                print("[GitHub Sync] Restored latest data from GitHub")
            _first_load["pending"] = False
            _sync.update(restoreError=None, retryAt=0.0)
        elif not (GITHUB_TOKEN and GITHUB_REPO):
            _first_load["pending"] = False
        if _sync["restoreError"] and _first_load["pending"]:
            engine.migrate(data)
            return data
        changed = engine.migrate(data) or changed
        changed = engine.add_subject_batches(data) or changed
        changed = engine.add_topic_links(data) or changed
        changed = engine.apply_content_updates(data) or changed
        changed = engine.apply_date_updates(data) or changed
        if changed:
            save_data(data)
        return data


def save_data(data, restoring=False):
    """Write locally and back up to GitHub. `restoring` = the user is replacing the data on purpose (import)."""
    with _data_lock:
        if _sync["restoreError"] and _first_load["pending"] and not restoring:
            raise ApiError("Not saved: the tracker couldn't load your backup from GitHub yet, so saving now could "
                           "overwrite it. Try again in a minute.", 503)
        _atomic_write(data)
        _first_load["pending"] = False
        _sync["restoreError"] = None
        _gh_push_async(data)


def sync_status():
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return {"enabled": False}
    with _push_lock:
        pending = _push_state["queued"] is not None or _push_state["thread"] is not None
    return {"enabled": True, "lastPushAt": _sync["lastPushAt"], "pending": pending,
            "problem": _sync["restoreError"] or _sync["error"]}


def today():
    override = app.config.get("TODAY")
    return override() if callable(override) else override or engine.today_ist()


def new_id():
    return engine._new_id()


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@app.errorhandler(ApiError)
def _api_error(error):
    return jsonify({"error": str(error)}), error.status


def body():
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ApiError("Expected a JSON object")
    return payload


def get_subject(data, subject_id):
    subject = next((s for s in data["subjects"] if s["id"] == subject_id), None)
    if not subject:
        raise ApiError("Subject not found", 404)
    return subject


def get_topic(data, topic_id):
    subject, topic = engine.find_topic(data, topic_id)
    if not topic:
        raise ApiError("Topic not found", 404)
    return subject, topic


def valid_date(value, label="Date", allow_future=False):
    try:
        parsed = engine.d(str(value))
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be YYYY-MM-DD") from None
    if not allow_future and parsed.isoformat() > today():
        raise ApiError(f"{label} cannot be in the future")
    return parsed.isoformat()


def number(value, label, minimum=0.0, maximum=1e6):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be a number") from None
    if result != result or not minimum <= result <= maximum:
        raise ApiError(f"{label} must be between {minimum:g} and {maximum:g}")
    return result


# ── Notifications ───────────────────────────────────────────────────────────

def send_ntfy(data, title, message, tags=None, topic=None):
    cfg = engine.settings_of(data)["ntfy"]
    target = topic or cfg.get("topic")
    if not cfg.get("enabled") or not target:
        return
    url = f"{cfg.get('server', 'https://ntfy.sh').rstrip('/')}/{target}"

    def send():
        try:
            headers = {"Title": title.encode("utf-8")}
            if tags:
                headers["Tags"] = ",".join(tags)
            urllib.request.urlopen(urllib.request.Request(url, data=message.encode("utf-8"), headers=headers,
                                                          method="POST"), timeout=10)
        except Exception as error:
            print(f"[ntfy] Failed: {type(error).__name__}")

    threading.Thread(target=send, daemon=True).start()


# ── Timer ───────────────────────────────────────────────────────────────────

def settle_timer(data, topic, now=None):
    """Log a running stopwatch on the IST dates it was spent."""
    now = time.time() if now is None else now
    seconds = engine.timer_seconds(topic, now)
    cursor = now - seconds
    while cursor < now - 0.5:
        start = datetime.fromtimestamp(cursor, IST)
        midnight = (start + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        end = min(now, midnight)
        data["studyLogs"].append({"id": new_id(), "topicId": topic["id"], "date": start.date().isoformat(),
                                  "hours": round((end - cursor) / 3600, 6), "kind": "learning", "source": "timer"})
        cursor = end
    topic["learningSeconds"] = round(topic.get("learningSeconds", 0) + seconds, 3)
    topic["timerStartedAt"] = None


def settle_all_timers(data, except_id=None):
    now = time.time()
    for _, topic in engine.all_topics(data):
        if topic.get("timerStartedAt") and topic["id"] != except_id:
            settle_timer(data, topic, now)


# ── Derived views ───────────────────────────────────────────────────────────

def topic_view(data, subject, topic, hours, off, repairs_by_topic, day):
    state = engine.lifecycle(topic, off)
    open_repairs = repairs_by_topic.get(topic["id"], 0)
    view = {
        "id": topic["id"], "name": topic["name"], "examType": topic.get("examType", "both"),
        "status": topic.get("status", "not-started"), "code": topic.get("source", {}).get("code"),
        "layer": topic.get("source", {}).get("layerName"),
        "hours": round(engine.learning_hours(data, topic["id"], index=hours), 2),
        "timerRunning": bool(topic.get("timerStartedAt")), "timerStartedAt": topic.get("timerStartedAt"),
        "startDate": topic.get("startDate"), "completionDate": topic.get("completionDate"),
        "sheet": topic.get("sheet", {}), "blurtPct": topic.get("blurtPct"), "parkedReason": topic.get("parkedReason"),
        "retrievals": len(topic.get("retrievals", [])),
        "answers": sum(1 for r in topic.get("retrievals", []) if r.get("answer")),
        "health": engine.topic_health(topic, day, off, open_repairs), "openRepairs": open_repairs,
        "noteUrl": topic.get("noteUrl"), "mainsReady": topic.get("mainsReady"), "mainsLast": engine.mains_ticked(topic),
        "mainsRelevant": engine.mains_relevant(topic),
        "grip": engine.practice_summary(topic, day),
        "prerequisiteIds": topic.get("prerequisiteIds", []),
        "pyqWeight": pyq.weight_of(topic["id"], subject["id"]),
    }
    if state:
        task = engine.task_for(data, subject, topic, state["stage"], day)
        last = engine.last_retrieval_date(topic)
        view.update({"next": {"stage": state["stage"], "due": state["due"], "label": task["label"]},
                     "lastRetrieval": last, "staleDays": (engine.d(day) - engine.d(last)).days if last else None})
    return view


def _average(values):
    return round(sum(values) / len(values), 1) if values else None


def subjects_view(data, day):
    hours = engine.hours_index(data)
    off = frozenset(data.get("offDays", []))
    repairs = {}
    for repair in data.get("repairs", []):
        if not repair.get("done"):
            repairs[repair.get("topicId")] = repairs.get(repair.get("topicId"), 0) + 1
    result = []
    for subject in engine.ordered_subjects(data):
        topics = [topic_view(data, subject, topic, hours, off, repairs, day) for topic in subject.get("topics", [])]
        health = {key: sum(1 for t in topics if t["health"] == key) for key in ("green", "amber", "red", "none")}
        result.append({
            "id": subject["id"], "name": subject["name"], "stream": subject.get("stream", "gs"),
            "order": subject.get("order"), "color": subject.get("color", ""), "budgetHours": subject.get("budgetHours"),
            "paper": subject.get("paper"), "targetDate": subject.get("targetDate"), "mainsGate": subject.get("mainsGate", True),
            "guideHours": round(engine.guide_hours(subject), 2), "resources": subject.get("resources", []),
            "topics": topics, "health": health, "learned": sum(1 for t in topics if t["status"] == "learned"),
            "prelimsGrip": _average([t["grip"]["prelims"]["grip"] for t in topics if t["grip"]["prelims"]]),
            "mainsAverage": _average([t["grip"]["mains"]["recent"] for t in topics if t["grip"]["mains"]]),
            "mainsReady": sum(1 for t in topics if t["mainsReady"]),
            "mainsTopics": sum(1 for t in topics if t["mainsRelevant"]),
        })
    return result


def plan_for(data, day=None, until=None):
    return engine.build_plan(data, day or today(), until)


def active_topics(data):
    result = []
    hours = engine.hours_index(data)
    for subject, topic in engine.all_topics(data):
        if topic.get("status") == "learning":
            result.append({"id": topic["id"], "name": topic["name"], "subjectId": subject["id"],
                           "subjectName": subject["name"], "stream": subject.get("stream", "gs"),
                           "timerStartedAt": topic.get("timerStartedAt"),
                           "hours": round(engine.learning_hours(data, topic["id"], index=hours), 2),
                           "guideHours": round(engine.guide_hours(subject), 2),
                           "mainsRelevant": engine.mains_relevant(topic)})
    return result


# ── Pages ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html", cache_bust=int(time.time()))


@app.route("/sw.js")
def service_worker():
    return send_file(os.path.join(BASE_DIR, "static", "sw.js"), mimetype="application/javascript")


@app.route("/api/uploads", methods=["GET"])
def list_uploads():
    files = []
    for name in sorted(os.listdir(UPLOADS_DIR)):
        if os.path.splitext(name)[1].lower() in ALLOWED_EXTENSIONS:
            stat = os.stat(os.path.join(UPLOADS_DIR, name))
            files.append({"name": name, "size": stat.st_size, "url": f"/view/{name}",
                          "uploaded": datetime.fromtimestamp(stat.st_mtime, IST).strftime("%Y-%m-%d %H:%M")})
    return jsonify(files)


@app.route("/api/uploads", methods=["POST"])
def upload_html():
    saved = []
    for item in request.files.getlist("files"):
        name = secure_filename(item.filename or "")
        if name and os.path.splitext(name)[1].lower() in ALLOWED_EXTENSIONS:
            item.save(os.path.join(UPLOADS_DIR, name))
            saved.append(name)
    if not saved:
        return jsonify({"error": "No valid HTML files uploaded"}), 400
    return jsonify({"ok": True, "files": saved})


@app.route("/api/uploads/<filename>", methods=["DELETE"])
def delete_upload(filename):
    path = os.path.join(UPLOADS_DIR, secure_filename(filename))
    if not os.path.isfile(path):
        return jsonify({"error": "File not found"}), 404
    os.remove(path)
    return jsonify({"ok": True})


@app.route("/view/<filename>")
def view_upload(filename):
    path = os.path.join(UPLOADS_DIR, secure_filename(filename))
    if not os.path.isfile(path):
        return "File not found", 404
    return send_file(path, mimetype="text/html")


# ── Read APIs ───────────────────────────────────────────────────────────────

@app.route("/api/dashboard")
def api_dashboard():
    data = load_data_with_inbox()
    day = today()
    plan = plan_for(data, day)
    settings, kd = plan["settings"], plan["keyDates"]
    subjects = subjects_view(data, day)
    health = {key: sum(s["health"][key] for s in subjects) for key in ("green", "amber", "red", "none")}
    upcoming = [m for m in engine.admin_milestones(kd) if m["date"] >= day][:4]
    learned = {t["id"] for _, t in engine.all_topics(data) if t.get("status") == "learned"}
    focus = engine.focus_subject(data, day, settings)
    next_up = {}
    for stream in engine.STREAMS:
        for subject in engine.ordered_subjects(data, stream):
            topic = next((t for t in subject.get("topics", []) if t.get("status") == "not-started"
                          and all(p in learned for p in t.get("prerequisiteIds", []))), None)
            if topic:
                next_up[stream] = {"topicId": topic["id"], "topicName": topic["name"], "subjectName": subject["name"], "stream": stream}
                break
    return jsonify({
        "today": day, "phase": engine.phase_of(day, kd), "keyDates": kd,
        "examDatesProvisional": settings.get("examDatesProvisional", True),
        "countdown": {name: (engine.d(kd[name]) - engine.d(day)).days for name in ("prelims", "mains", "lock", "cutoff", "mainsGate")},
        "sync": sync_status(), "todayPlan": real_view(plan["days"][day]), "projection": plan["projection"], "answers": engine.answers_by_paper(data),
        "health": health, "subjects": [{k: s[k] for k in ("id", "name", "stream", "color", "health", "learned")} | {"topics": len(s["topics"])} for s in subjects],
        "active": active_topics(data), "milestones": upcoming, "nextUp": next_up,
        "focus": {"name": focus["name"], "stream": focus.get("stream", "gs"), "until": settings["focusUntil"]} if focus else None,
        "openRepairs": sum(1 for r in data.get("repairs", []) if not r.get("done")),
        "recentTests": [t | {"label": engine.TEST_KINDS.get(t.get("kind"), {}).get("label", t.get("kind"))}
                        for t in sorted(data.get("tests", []), key=lambda t: t.get("date", ""), reverse=True)[:8]],
    })


@app.route("/api/today")
def api_today():
    data = load_data_with_inbox()
    day = today()
    plan = plan_for(data, day, until=engine.add_days(day, 14))
    done_today = []
    for subject, topic in engine.all_topics(data):
        for record in topic.get("retrievals", []):
            if record.get("date") == day:
                done_today.append({"topicId": topic["id"], "topicName": topic["name"], "subjectName": subject["name"],
                                   "stage": record.get("stage"), "score": record.get("score"), "minutes": record.get("minutes"),
                                   "detail": retrieval_summary(topic, record)})
    repairs_done = [r for r in data.get("repairs", []) if r.get("done") and r.get("doneDate") == day]
    ca_counts = {}
    for note in data.get("caNotes", []):
        for topic_id in note.get("topicIds", []):
            ca_counts[topic_id] = ca_counts.get(topic_id, 0) + 1
    today_plan = real_view(plan["days"][day])
    ca_state = plan["projection"]["ca"]["state"]
    pending = inbox_pending_by_topic(data)
    for item in today_plan["items"] + today_plan.get("overdue", []):
        if item.get("topicId"):
            item["caCount"] = ca_counts.get(item["topicId"], 0)
            # UPSC Essentials suggestions: always on what you are learning (optional reading),
            # on revisions only once current affairs is open.
            if item.get("type") in ("learning", "start") or (item.get("type") == "retrieval" and ca_state != "locked"):
                item["ieCount"] = len(pending.get(item["topicId"], []))
            owner = engine.find_topic(data, item["topicId"])[1]
            item["noteUrl"] = owner.get("noteUrl") if owner else None
            item["pyq"] = pyq.brief_for_plan(item["topicId"])
    quiz = ie_quiz_extra(data, day)
    active = active_topics(data)
    for topic in active:
        topic["ieCount"] = len(pending.get(topic["id"], []))
    return jsonify({"today": day, "plan": today_plan, "active": active, "doneToday": done_today,
                    "extras": [quiz] if quiz else [],
                    "doneItems": _actual_day(data, day)["items"],
                    "ca": plan["projection"]["ca"],
                    "repairsDone": len(repairs_done), "keyDates": plan["keyDates"],
                    "week": [{"date": k, "mode": v["mode"], "budget": v["budget"],
                              "items": len([i for i in v["items"] if i["type"] in ("retrieval", "repair", "learning", "start")
                                            and not i.get("projected")])}
                             for k, v in list(plan["days"].items())[1:8]]})


def real_view(plan_day, suggestions=True):
    """Calendar/Today show only topics you actually started; forecast work becomes empty slots.

    The forecast still drives the Roadmap and the gates — it just isn't presented as scheduled work.
    """
    view = dict(plan_day)
    items, slots = [], {}
    for item in plan_day.get("items", []):
        suggestion = item.get("type") == "start" and not suggestions
        if not item.get("projected") and not suggestion:
            items.append(item)
        elif item.get("type") in ("learning", "start"):
            slot = slots.setdefault((item["lane"], item["stream"]), {"lane": item["lane"], "type": "slot", "stream": item["stream"], "minutes": 0,
                                                     "title": f"{engine.STREAM_LABELS[item['stream']]} learning slot",
                                                     "steps": ["Start a topic in this stream and it will show here"]})
            slot["minutes"] += item["minutes"]
    # Empty slots go after any real learning (or, without any, before the non-revision blocks).
    learning = [i for i, item in enumerate(items) if item.get("lane") == "learn"]
    learn_at = learning[-1] + 1 if learning else next((i for i, item in enumerate(items) if item.get("lane") != "rev"), len(items))
    items[learn_at:learn_at] = list(slots.values())
    view["items"] = items
    return view


def practice_text(entries):
    parts = []
    for entry in entries:
        if entry.get("kind") == "prelims":
            parts.append(f"Prelims {entry.get('correct', 0)}/{entry.get('attempted', 0)} (net {engine.prelims_net(entry.get('attempted', 0), entry.get('correct', 0), entry.get('wrong', 0)):g}%)")
        else:
            parts.append(f"Mains {entry.get('marks', 0):g}/{entry.get('maxMarks', 10):g}")
    return " · ".join(parts)


def retrieval_summary(topic, record):
    """What a revision recorded, in words: practice results, or 'recalled notes'."""
    by_id = {entry["id"]: entry for entry in topic.get("practice", []) if entry.get("id")}
    text = practice_text([by_id[i] for i in record.get("practiceIds", []) if i in by_id])
    if not text:
        text = "recalled notes" if record.get("scoreType") == "done" else f"score {record.get('score', 0):g}%"
    if isinstance(record.get("mainsCheck"), list):
        text += f" · Mains check {len(record['mainsCheck'])}/{len(engine.MAINS_CHECK)}"
    return text


def _actual_day(data, day):
    """Everything completed on a day: revisions (with what was logged), learning, practice, repairs, tests."""
    items = []
    off = frozenset(data.get("offDays", []))
    for subject, topic in engine.all_topics(data):
        records = [r for r in topic.get("retrievals", []) if r.get("date") == day]
        if records:
            state = engine.lifecycle(topic, off)
            due_of = {h.get("id"): h for h in (state["history"] if state else [])}
            for record in records:
                entry = due_of.get(record.get("id"), {})
                due = entry.get("due")
                timing = ""
                if due and due > day:
                    early = (engine.d(due) - engine.d(day)).days
                    timing = f"due {due} — done {early} day{'s' if early != 1 else ''} early"
                elif entry.get("late"):
                    timing = f"{entry['late']} day{'s' if entry['late'] != 1 else ''} late"
                items.append({"type": "done-retrieval", "title": f"✓ {entry.get('stage') or record.get('stage')} · {topic['name']}",
                              "topicId": topic["id"], "subjectName": subject["name"], "minutes": record.get("minutes", 0),
                              "detail": retrieval_summary(topic, record), "timing": timing, "due": due})
        loose = [e for e in topic.get("practice", []) if e.get("date") == day and not e.get("retrievalId")]
        if loose:
            items.append({"type": "done-practice", "title": f"✓ Practice · {topic['name']}", "topicId": topic["id"],
                          "subjectName": subject["name"], "minutes": 0, "detail": practice_text(loose)})
        for check in topic.get("mainsChecks", []):
            if check.get("date") == day:
                items.append({"type": "done-check", "title": f"✓ Mains check · {topic['name']}", "topicId": topic["id"],
                              "subjectName": subject["name"], "minutes": 0,
                              "detail": f"{len(check.get('ticked', []))}/{len(engine.MAINS_CHECK)} ticked" + (" — Mains-ready ✓" if check.get("ready") else "")})
        if topic.get("completionDate") == day:
            items.append({"type": "done-learning", "title": f"✓ Finished learning · {topic['name']}", "topicId": topic["id"],
                          "subjectName": subject["name"], "minutes": 0})
    learned = {}
    for log in data.get("studyLogs", []):
        if log.get("date") == day and log.get("kind", "learning") == "learning":
            learned[log.get("topicId")] = learned.get(log.get("topicId"), 0) + float(log.get("hours", 0))
    for topic_id, hours in learned.items():
        subject, topic = engine.find_topic(data, topic_id)
        if topic:
            items.append({"type": "done-log", "title": f"Learning · {topic['name']}", "subjectName": subject["name"],
                          "topicId": topic_id, "minutes": int(round(hours * 60))})
    for repair in data.get("repairs", []):
        if repair.get("done") and repair.get("doneDate") == day:
            owner = engine.find_topic(data, repair.get("topicId"))[1] if repair.get("topicId") else None
            items.append({"type": "done-repair", "title": f"✓ Repair · {repair.get('note') or repair.get('category', '')}",
                          "subjectName": owner["name"] if owner else "General", "minutes": 0})
    for test in data.get("tests", []):
        if test.get("date") == day:
            items.append({"type": "done-test", "title": engine.TEST_KINDS.get(test.get("kind"), {}).get("label", "Test"),
                          "minutes": test.get("minutes") or 0, "score": test.get("score"), "maxScore": test.get("maxScore")})
    names = {s["id"]: s["name"] for s in data.get("subjects", [])}
    for entry in data.get("consolidations", []):
        if entry.get("date") == day:
            what = f"Layer review · {str(entry.get('layer') or '').title()}" if entry.get("kind") == "layer" else "Subject test"
            items.append({"type": "done-consolidation", "title": f"✓ {what}", "subjectName": names.get(entry.get("subjectId"), ""),
                          "minutes": entry.get("minutes") or 0, "id": entry["id"],
                          "detail": practice_text([{"kind": k, **v} for k, v in (("prelims", entry.get("prelims")), ("mains", entry.get("mains"))) if v])})
    minutes = sum(float(log.get("hours", 0)) * 60 for log in data.get("studyLogs", []) if log.get("date") == day)
    return {"date": day, "mode": "past", "items": items, "loggedMinutes": int(round(minutes)),
            "off": day in data.get("offDays", [])}


@app.route("/api/calendar/<int:year>/<int:month>")
def api_calendar(year, month):
    data = load_data()
    day = today()
    first = f"{year:04d}-{month:02d}-01"
    last = engine.add_days(f"{year + (month == 12):04d}-{month % 12 + 1:02d}-01", -1)
    plan = plan_for(data, day, until=max(last, day)) if last >= day else None
    kd = engine.key_dates(engine.settings_of(data))
    days = []
    cursor = first
    while cursor <= last:
        if cursor < day:
            actual = _actual_day(data, cursor)
            days.append({"date": cursor, "past": True, "off": actual["off"], "loggedMinutes": actual["loggedMinutes"],
                         "count": len(actual["items"]), "phase": engine.phase_of(cursor, kd)["name"]})
        else:
            info = plan["days"].get(cursor) if plan else None
            if info:
                info = real_view(info, suggestions=False)
                tasks = [i for i in info["items"] if i["type"] in ("retrieval", "repair")]
                done = len(_actual_day(data, cursor)["items"]) if cursor == day else 0
                days.append({"date": cursor, "past": False, "mode": info["mode"], "phase": info["phase"]["name"], "done": done,
                             "budget": info["budget"], "retrievals": len(tasks),
                             "learning": [i["topicName"] if i["type"] != "slot" else i["title"]
                                          for i in info["items"] if i["type"] in ("learning", "start", "slot")][:2],
                             "test": next((i["title"] for i in info["items"] if i["lane"] in ("test", "mock")), None),
                             "guard": any(info.get("guard", {}).values()),
                             "reservedMinutes": info.get("reservedMinutes", 0),
                             "reservedLabel": next((review.CYCLE_LABELS[i["review"]] for i in info["items"]
                                                    if i["lane"] == "reserved" and i.get("review") and engine.d(cursor).weekday() == 5), None)})
        cursor = engine.add_days(cursor, 1)
    markers = {kd[k]: label for k, label in (("cutoff", "Learning cutoff"), ("lock", "Hard Lock"), ("prelims", "Prelims"),
                                             ("mains", "Mains"), ("mainsGate", "Mains-ready gate"), ("start", "Foundation starts"))}
    return jsonify({"days": days, "today": day, "markers": markers})


_REVIEW_INDEX_PATH = "reviews/index.json"
_review_index_cache = {"at": 0.0, "value": None}


def review_index():
    """Links to the question papers, written by the scheduled review run to the data branch.

    Only links live in git (the PDFs are in Google Drive). Cached for 10 minutes.
    """
    if time.time() - _review_index_cache["at"] < 600 and _review_index_cache["value"] is not None:
        return _review_index_cache["value"]
    value = {"papers": [], "folderUrl": None, "dateFolders": {}}
    result = _gh_api(f"contents/{_REVIEW_INDEX_PATH}?ref={GITHUB_BRANCH}")
    if result and "content" in result:
        try:
            value = parse_review_index(json.loads(base64.b64decode(result["content"]).decode("utf-8")))
        except (ValueError, AttributeError):
            pass
    _review_index_cache.update(at=time.time(), value=value)
    return value


def _https(url):
    url = str(url or "")
    return url if url.startswith("https://") else None


def parse_review_index(stored):
    """Clean reviews/index.json. Weekly and bi-weekly papers are split by subject and topic, so each entry may
    also carry group (full / topic / cross), subject, topic, topicIds and its Drive folder link."""
    value = {"papers": [], "folderUrl": _https(stored.get("folderUrl")), "dateFolders": {}}
    for day, url in (stored.get("dateFolders") or {}).items():
        if _https(url):
            value["dateFolders"][str(day)[:10]] = url
    for paper in stored.get("papers", []):
        url = _https(paper.get("url"))
        if not url or not paper.get("date"):
            continue
        entry = {"date": str(paper["date"])[:10], "cycle": paper.get("cycle"),
                 "title": str(paper.get("title") or "Paper")[:80], "url": url}
        if paper.get("group") in ("full", "topic", "cross"):
            entry["group"] = paper["group"]
            entry["subject"] = str(paper.get("subject") or "")[:80] or None
            entry["topic"] = str(paper.get("topic") or "")[:120] or None
            entry["topicIds"] = [str(t)[:60] for t in (paper.get("topicIds") or []) if t][:20]
            entry["folderUrl"] = _https(paper.get("folderUrl"))
        value["papers"].append(entry)
    return value


@app.route("/api/reviews")
def api_reviews():
    """Review snapshot: the requested review date, today's review, or a preview of the next one."""
    data = load_data()
    settings = engine.settings_of(data)
    day = today()
    upcoming = review.next_review(day, settings)
    past, cursor = [], engine.add_days(day, -1)
    for _ in range(120):
        if len(past) >= 12:
            break
        found = review.review_cycle(cursor, settings)
        if found:
            past.append({**found, "date": cursor, "label": review.CYCLE_LABELS[found["cycle"]]})
        cursor = engine.add_days(cursor, -1)
    requested = request.args.get("date")
    if requested:
        requested = valid_date(requested, allow_future=True)
    target = requested or (upcoming["date"] if upcoming else day)
    snap = review.snapshot(data, target, today=day)
    snap["preview"] = target > day or (target == day and not review.review_cycle(day, settings))
    if upcoming:
        upcoming["label"] = review.CYCLE_LABELS[upcoming["cycle"]]
    index = review_index()
    return jsonify({"today": day, "next": upcoming, "past": past, "snapshot": snap,
                    "papers": index["papers"], "folderUrl": index["folderUrl"] or settings.get("reviewsFolderUrl") or None,
                    "dateFolderUrl": index.get("dateFolders", {}).get(snap.get("date") or target),
                    "prelimsKey": next((k for k in review_key_ids() if k.startswith(snap.get("date") or target)), None),
                    "prelimsSheet": next(({"id": x["id"], "keyId": x.get("keyId")} for x in data.get("prelimsSheets", [])
                                          if x.get("date") == (snap.get("date") or target)), None)})


@app.route("/api/calendar/day/<day>")
def api_calendar_day(day):
    data = load_data()
    day = valid_date(day, allow_future=True)
    if day < today():
        return jsonify(_actual_day(data, day))
    plan = plan_for(data, today(), until=day)
    found = plan["days"].get(day)
    view = real_view(found, suggestions=False) if found else {"date": day, "items": [], "mode": "beyond"}
    if day == today():
        view["done"] = _actual_day(data, day)["items"]
    return jsonify(view)


@app.route("/api/roadmap")
def api_roadmap():
    data = load_data()
    day = today()
    plan = plan_for(data, day)
    kd = plan["keyDates"]
    phases = [
        {"id": "P0", "name": "Setup", "from": None, "to": engine.add_days(kd["start"], -1)},
        {"id": "P1", "name": "Foundation", "from": kd["start"], "to": kd["phase1End"]},
        {"id": "P2", "name": "Mains build", "from": engine.add_days(kd["phase1End"], 1), "to": kd["mainsGate"]},
        {"id": "P3", "name": "Prelims conversion", "from": engine.add_days(kd["mainsGate"], 1), "to": engine.add_days(kd["cutoff"], -1)},
        {"id": "P3", "name": "Static sweep", "from": kd["cutoff"], "to": engine.add_days(kd["lock"], -1)},
        {"id": "P4", "name": "Lock month", "from": kd["lock"], "to": kd["prelims"]},
        {"id": "P5", "name": "Mains sprint", "from": engine.add_days(kd["prelims"], 1), "to": kd["mains"]},
        {"id": "P6", "name": "Interview", "from": engine.add_days(kd["mains"], 1), "to": None},
    ]
    mains_topics = [t for _, t in engine.all_topics(data) if engine.mains_relevant(t)]
    mains_ready = {"ready": sum(1 for t in mains_topics if t.get("mainsReady")),
                   "learned": sum(1 for t in mains_topics if engine.is_learned(t)), "total": len(mains_topics)}
    return jsonify({"mainsReady": mains_ready, "today": day, "keyDates": kd, "phase": engine.phase_of(day, kd), "phases": phases,
                    "projection": plan["projection"], "answers": engine.answers_by_paper(data),
                    "milestones": engine.admin_milestones(kd), "settings": plan["settings"]})


@app.route("/api/subjects")
def api_subjects():
    data = load_data()
    return jsonify({"subjects": subjects_view(data, today()), "today": today(),
                    "keyDates": engine.key_dates(engine.settings_of(data))})


@app.route("/api/topics/<topic_id>")
def api_topic(topic_id):
    data = load_data_with_inbox()
    subject, topic = get_topic(data, topic_id)
    day = today()
    off = frozenset(data.get("offDays", []))
    state = engine.lifecycle(topic, off)
    hours = engine.hours_index(data)
    repairs = [r for r in data.get("repairs", []) if r.get("topicId") == topic_id]
    view = topic_view(data, subject, topic, hours, off, {topic_id: sum(1 for r in repairs if not r.get("done"))}, day)
    by_id = {t["id"]: t for _, t in engine.all_topics(data)}
    view.update({
        "subjectId": subject["id"], "subjectName": subject["name"], "subjectStream": subject.get("stream", "gs"),
        "guideHours": round(engine.guide_hours(subject), 2), "source": topic.get("source"), "notes": topic.get("notes", ""),
        "links": topic.get("links", []), "mainsRelevant": engine.mains_relevant(topic),
        "history": state["history"] if state else [],
        "task": engine.task_for(data, subject, topic, state["stage"], day) if state else None,
        "nextMinutes": engine.stage_minutes(state["stage"], engine.learning_hours(data, topic_id, index=hours) or
                                            engine.subject_pace(data, subject, hours)[0]) if state else None,
        "prerequisites": [{"id": p, "name": by_id[p]["name"], "status": by_id[p].get("status")} for p in topic.get("prerequisiteIds", []) if p in by_id],
        "related": related_view(data, topic),
        "repairs": repairs,
        "caNotes": [ca_note_view(n, series=inbox_series()) for n in sorted(data.get("caNotes", []), key=lambda n: n.get("date", ""), reverse=True)
                    if topic_id in n.get("topicIds", [])],
        "inbox": inbox_pending_by_topic(data).get(topic_id, [])[:30],
        "mainsCheckItems": [{"key": key, "label": label} for key, label in engine.MAINS_CHECK],
        "practiceEntries": sorted(reversed(topic.get("practice", [])), key=lambda e: e.get("date", ""), reverse=True),
        "logs": sorted([l for l in data.get("studyLogs", []) if l.get("topicId") == topic_id and l.get("kind", "learning") == "learning"],
                       key=lambda l: l.get("date", ""), reverse=True)[:40],
        "pyq": pyq.topic_summary(topic_id, subject["id"], limit=50),
    })
    return jsonify(view)


# ── PYQ database ────────────────────────────────────────────────────────────

@app.route("/api/pyq")
def api_pyq():
    """Trend map (topic × year) for every subject, plus database stats."""
    data = load_data()
    subjects = [{"id": s["id"], "name": s["name"], "topics": s.get("topics", [])} for s in engine.ordered_subjects(data)]
    return jsonify({"stats": pyq.stats(), "map": pyq.trend_map(subjects),
                    "source": pyq.load().get("source", "")})


@app.route("/api/pyq/ca")
def api_pyq_ca():
    """Current-affairs trend from the CA-tagged PYQs, with your CA notes per topic next to each topic's CA weight."""
    data = load_data_with_inbox()
    subjects = [{"id": s["id"], "name": s["name"], "topics": s.get("topics", [])} for s in engine.ordered_subjects(data)]
    notes = {}
    for note in data.get("caNotes", []):
        for topic_id in note.get("topicIds", []):
            notes[topic_id] = notes.get(topic_id, 0) + 1
    return jsonify(pyq.ca_trend(subjects, notes))


@app.route("/api/pyq/search")
def api_pyq_search():
    args = request.args
    exam = args.get("exam") or None
    if exam not in (None, "prelims", "mains"):
        raise ApiError("exam must be prelims or mains")
    year = args.get("year") or None
    if year is not None and not str(year).isdigit():
        raise ApiError("year must be a number")
    return jsonify(pyq.search(args.get("q", ""), args.get("subject") or None, exam, year, args.get("topic") or None))


DOCS = {"guide": ("Complete guide", "USER_GUIDE.md"), "strategy": ("Strategy", os.path.join("docs", "STRATEGY_2028.md")),
        "cheatsheets": ("Cheat sheets", os.path.join("docs", "CHEAT_SHEETS.md"))}


@app.route("/api/mains")
def api_mains():
    """Mains answers: streak, weekly trend per paper, rubric by month, latest score cards, topics weakest first."""
    week = request.args.get("week")
    if week:
        week = valid_date(week, allow_future=True)
    return jsonify(mains_cards.overview(load_data(), today(), week=week))


def _evaluation_from(payload):
    raw = payload.get("evaluation")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise ApiError("That isn't valid JSON — paste the whole …-tracker.json") from None
    try:
        return mains_cards.parse_evaluation(raw)
    except ValueError as error:
        raise ApiError(str(error)) from None


@app.route("/api/mains/parse", methods=["POST"])
def api_mains_parse():
    """Read an evaluator report and suggest the topic it belongs to (nothing is saved)."""
    data = load_data()
    entry, hints = _evaluation_from(body())
    suggestions = mains_cards.suggest_topics(data, hints["topic"], hints["paper"], entry["question"])
    if hints["topicId"] and engine.find_topic(data, hints["topicId"])[1]:
        subject, topic = engine.find_topic(data, hints["topicId"])
        suggestions = [{"topicId": topic["id"], "name": topic["name"], "subjectId": subject["id"],
                        "subjectName": subject["name"], "paper": subject.get("paper")}] + [
            s for s in suggestions if s["topicId"] != topic["id"]]
    return jsonify({"entry": entry, "hints": hints, "suggestions": suggestions,
                    "rubricKeys": [{"key": k, "label": l, "points": p} for k, l, p in mains_cards.RUBRIC]})


@app.route("/api/mains/import", methods=["POST"])
def api_mains_import():
    """Save an evaluator report as a score card on a topic (a Mains practice entry with the rubric)."""
    data = load_data()
    payload = body()
    entry, _ = _evaluation_from(payload)
    topic_id = str(payload.get("topicId") or "")
    if not topic_id:
        raise ApiError("Pick the topic this answer belongs to")
    subject, topic = get_topic(data, topic_id)
    report = mains_cards._url(payload.get("reportUrl"))
    if report:
        entry["card"]["reportUrl"] = report
    if not entry["card"]:
        entry.pop("card")
    day = valid_date(payload.get("date") or today())
    minutes = number(payload.get("minutes", 0) or 0, "Minutes", 0, 600)
    notes = log_practice(data, subject, topic, day, None, entry, minutes)
    save_data(data)
    return jsonify({"ok": True, "practice": engine.practice_summary(topic, today()), "repairs": [n for _, n in notes],
                    "streak": mains_cards.overview(data, today())["streak"]})


# ── Prelims answer sheets ───────────────────────────────────────────────────
# The scheduled review run commits each paper's answer key (answer-key.json from the renderer) to the data
# branch as reviews/keys/<date>-<cycle>.json. You mark your answers on the Prelims page; the sheet is
# stored in tracker_data.json under "prelimsSheets".

_REVIEW_KEYS_DIR = "reviews/keys"
_review_keys_cache = {"at": 0.0, "value": None, "files": {}}
_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")


def review_key_ids():
    """Answer keys on the data branch (or in REVIEW_KEYS_DIR without GitHub), newest first. Cached 10 minutes."""
    if time.time() - _review_keys_cache["at"] < 600 and _review_keys_cache["value"] is not None:
        return _review_keys_cache["value"]
    names = []
    if GITHUB_TOKEN and GITHUB_REPO:
        listing = _gh_api(f"contents/{_REVIEW_KEYS_DIR}?ref={GITHUB_BRANCH}")
        if isinstance(listing, list):
            names = [item.get("name", "") for item in listing if item.get("type") == "file"]
    elif os.environ.get("REVIEW_KEYS_DIR") and os.path.isdir(os.environ["REVIEW_KEYS_DIR"]):
        names = os.listdir(os.environ["REVIEW_KEYS_DIR"])
    ids = sorted({n[:-5] for n in names if n.endswith(".json") and _KEY_ID.match(n[:-5])}, reverse=True)
    _review_keys_cache.update(at=time.time(), value=ids)
    return ids


def review_key(key_id):
    """One answer key, cleaned. Raises ApiError if it is missing or unreadable."""
    if not _KEY_ID.match(str(key_id or "")):
        raise ApiError("Unknown answer key", 404)
    cached = _review_keys_cache["files"].get(key_id)
    if cached:
        return cached
    stored = None
    if GITHUB_TOKEN and GITHUB_REPO:
        stored = _gh_file(f"{_REVIEW_KEYS_DIR}/{key_id}.json")[0]
    elif os.environ.get("REVIEW_KEYS_DIR"):
        try:
            with open(os.path.join(os.environ["REVIEW_KEYS_DIR"], f"{key_id}.json"), encoding="utf-8") as handle:
                stored = json.load(handle)
        except (OSError, ValueError):
            stored = None
    if stored is None:
        raise ApiError("That answer key isn't there yet", 404)
    try:
        key = prelims_sheets.clean_key(stored)
    except ValueError as error:
        raise ApiError(f"The answer key can't be read: {error}") from None
    _review_keys_cache["files"][key_id] = key
    return key


def _key_for_grid(key, data):
    """The key without answers or traps (so the grid can't give anything away), with your topic names."""
    names = {t["id"]: t["name"] for _, t in engine.all_topics(data)}
    return {"date": key["date"], "cycle": key["cycle"], "title": key["title"],
            "questions": [{"n": q["n"], "format": q["format"], "formatLabel": prelims_sheets.FORMAT_LABELS.get(q["format"], q["format"]),
                           "topicIds": q["topicIds"], "topicNames": [names.get(t, q["topic"] or t) for t in q["topicIds"]],
                           "unknownTopics": [t for t in q["topicIds"] if t not in names],
                           "crossTopic": q["crossTopic"], "strengthen": q["strengthen"], "ca": q["ca"]}
                          for q in key["questions"]]}


def _key_from_paste(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise ApiError("That isn't valid JSON: paste the whole answer-key.json or paper.json") from None
    try:
        return prelims_sheets.clean_key(raw)
    except ValueError as error:
        raise ApiError(str(error)) from None


@app.route("/api/prelims")
def api_prelims():
    """The Prelims page: strengths and weaknesses from every marked sheet, and the keys still to mark."""
    data = load_data()
    view = prelims_sheets.overview(data, today())
    marked = {s.get("keyId") for s in data.get("prelimsSheets", []) if s.get("keyId")}
    view["keys"] = [{"id": k, "marked": k in marked} for k in review_key_ids()[:24]]
    return jsonify(view)


@app.route("/api/prelims/keys/<key_id>")
def api_prelims_key(key_id):
    data = load_data()
    view = _key_for_grid(review_key(key_id), data)
    view["id"] = key_id
    view["marked"] = any(s.get("keyId") == key_id for s in data.get("prelimsSheets", []))
    return jsonify(view)


@app.route("/api/prelims/parse", methods=["POST"])
def api_prelims_parse():
    """Read a pasted answer key and return the answer grid (nothing is saved)."""
    return jsonify(_key_for_grid(_key_from_paste(body().get("key")), load_data()))


@app.route("/api/prelims/sheets", methods=["POST"])
def api_prelims_sheet():
    """Score your marked answers against the key, save the sheet, and count each topic's result.

    A topic's single-topic questions become its Prelims result for the paper, exactly as if you had typed
    attempted / correct / wrong on the Reviews page (a revision due within 3 days is counted, otherwise it
    is saved as practice). Cross-topic questions only feed the strengths and weaknesses."""
    data = load_data()
    payload = body()
    key_id = payload.get("keyId")
    if key_id:
        key = review_key(key_id)
        if any(s.get("keyId") == key_id for s in data.get("prelimsSheets", [])):
            raise ApiError("You already marked this paper. Remove that sheet first to mark it again.", 409)
    else:
        key, key_id = _key_from_paste(payload.get("key")), None
    day = valid_date(payload.get("date") or key["date"] or today())
    try:
        questions = prelims_sheets.score_sheet(key, payload.get("marked"))
    except ValueError as error:
        raise ApiError(str(error)) from None
    known = {t["id"] for _, t in engine.all_topics(data)}
    for q in questions:
        q["topicIds"] = [t for t in q["topicIds"] if t in known]
    label = key["title"] if key["title"] != "Review paper" else review.CYCLE_LABELS.get(key["cycle"], "Review paper")
    rows = [{"topicId": tid, "prelims": result} for tid, result in prelims_sheets.topic_results(questions).items()]
    outcomes, effects = apply_review_results(data, day, label, rows) if rows else ([], [])
    marks, out_of = prelims_sheets.sheet_marks(questions)
    sheet = {"id": new_id(), "keyId": key_id, "date": day, "cycle": key["cycle"], "title": label,
             "questions": questions, "effects": effects, "saved": today()}
    data.setdefault("prelimsSheets", []).append(sheet)
    save_data(data)
    return jsonify({"ok": True, "id": sheet["id"], "marks": marks, "outOf": out_of, "results": outcomes,
                    "counted": sum(1 for o in outcomes if o["counted"]),
                    "correct": sum(1 for q in questions if q["result"] == "correct"),
                    "wrong": sum(1 for q in questions if q["result"] == "wrong"),
                    "skipped": sum(1 for q in questions if q["result"] == "skipped")})


@app.route("/api/prelims/sheets/<sheet_id>")
def api_prelims_sheet_view(sheet_id):
    """A saved sheet with the answers, so you can go through each question you got wrong."""
    data = load_data()
    sheet = next((s for s in data.get("prelimsSheets", []) if s.get("id") == sheet_id), None)
    if not sheet:
        raise ApiError("Sheet not found", 404)
    names = {t["id"]: t["name"] for _, t in engine.all_topics(data)}
    return jsonify({**{k: sheet.get(k) for k in ("id", "keyId", "date", "cycle", "title")},
                    "questions": [{**q, "formatLabel": prelims_sheets.FORMAT_LABELS.get(q["format"], q["format"]),
                                   "topicNames": [names.get(t, t) for t in q["topicIds"]]} for q in sheet["questions"]]})


@app.route("/api/prelims/sheets/<sheet_id>", methods=["DELETE"])
def api_prelims_sheet_delete(sheet_id):
    """Take a sheet back: its practice entries and repairs go, and a revision it counted is undone if it is
    still that topic's latest one."""
    data = load_data()
    sheet = next((s for s in data.get("prelimsSheets", []) if s.get("id") == sheet_id), None)
    if not sheet:
        raise ApiError("Sheet not found", 404)
    kept = []
    for effect in sheet.get("effects", []):
        found = engine.find_topic(data, effect.get("topicId"))
        topic = found[1] if found else None
        if not topic:
            continue
        rid = effect.get("retrievalId")
        if rid:
            retrievals = topic.get("retrievals", [])
            if retrievals and retrievals[-1].get("id") == rid:
                record = retrievals.pop()
                if record.get("setMainsReady"):
                    topic["mainsReady"] = None
                data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != rid]
                data["repairs"] = [r for r in data["repairs"] if r.get("source") != rid]
            else:
                kept.append(topic["name"])
                continue
        ids = set(effect.get("practiceIds") or [])
        topic["practice"] = [p for p in topic.get("practice", []) if p.get("id") not in ids]
        data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") not in ids]
        data["repairs"] = [r for r in data["repairs"] if r.get("source") not in ids]
    data["prelimsSheets"] = [s for s in data["prelimsSheets"] if s.get("id") != sheet_id]
    save_data(data)
    return jsonify({"ok": True, "keptRevisions": kept})


@app.route("/api/docs/<name>")
def api_docs(name):
    if name not in DOCS:
        raise ApiError("Unknown document", 404)
    title, path = DOCS[name]
    with open(os.path.join(BASE_DIR, path), encoding="utf-8") as handle:
        return jsonify({"name": name, "title": title, "markdown": handle.read(),
                        "documents": {key: value[0] for key, value in DOCS.items()}})


@app.route("/api/settings")
def api_get_settings():
    data = load_data()
    settings = engine.settings_of(data)
    return jsonify({"settings": settings, "keyDates": engine.key_dates(settings),
                    "subjects": [{k: s.get(k) for k in ("id", "name", "stream", "order", "budgetHours", "paper", "targetDate", "mainsGate", "color")}
                                 | {"topics": len(s.get("topics", []))} for s in engine.ordered_subjects(data)],
                    "testKinds": engine.TEST_KINDS, "errorCategories": engine.ERROR_CATEGORIES,
                    "loginConfigured": LOGIN_CONFIGURED, "githubSync": bool(GITHUB_TOKEN and GITHUB_REPO)})


@app.route("/api/tests")
def api_tests():
    data = load_data()
    return jsonify({"tests": sorted(data.get("tests", []), key=lambda t: t.get("date", ""), reverse=True),
                    "kinds": engine.TEST_KINDS, "answers": engine.answers_by_paper(data),
                    "repairs": sorted(data.get("repairs", []), key=lambda r: (r.get("done", False), r.get("due", ""))),
                    "errorCategories": engine.ERROR_CATEGORIES})


@app.route("/api/ca")
def api_ca():
    data = load_data_with_inbox()
    notes = data.get("caNotes", [])
    topic = request.args.get("topic")
    if topic:
        notes = [n for n in notes if topic in n.get("topicIds", [])]
    names = {t["id"]: t["name"] for _, t in engine.all_topics(data)}
    plan = plan_for(data)
    series = inbox_series()
    return jsonify({"notes": [ca_note_view(n, names, series)
                              for n in sorted(notes, key=lambda n: n.get("date", ""), reverse=True)],
                    "status": plan["projection"]["ca"], "today": today(),
                    "seriesGuide": [{"key": k, "label": ca_inbox.series_label(k), "hint": ca_inbox.series_hint(k)}
                                    for k in ("key", "nugget", "special", "mains-practice", "ethics", "ethics-practice",
                                              "art-culture", "beyond-trending", "issue-glance", "top20", "weekly-quiz", "quiz")]})


@app.route("/api/ca/months/<month>/toggle", methods=["POST"])
def api_toggle_ca_month(month):
    """Tick a monthly magazine as read (or untick it)."""
    data = load_data()
    if len(month) != 7 or month[4] != "-":
        raise ApiError("Month must be YYYY-MM")
    valid_date(f"{month}-01", "Month", allow_future=True)
    done = set(data.get("caMonthsDone", []))
    done.symmetric_difference_update({month})
    data["caMonthsDone"] = sorted(done)
    save_data(data)
    return jsonify({"ok": True, "done": month in done})


# ── UPSC Essentials inbox ───────────────────────────────────────────────────
# The Sunday scheduled run commits ca-inbox/index.json (titles, links, dates and suggested topics) to the
# data branch. Your decisions live in tracker_data.json under "caInbox": {article id: {"state", "date"}}.

_CA_INBOX_PATH = "ca-inbox/index.json"
_ca_inbox_cache = {"at": 0.0, "value": None}
IE_QUIZ_URL = "https://indianexpress.com/about/upsc-quiz/"
# weekday → (subject id, series, label): the quiz comes out the evening before (Polity Tue, Economy Thu).
IE_QUIZ_DAYS = {2: ("polity", "quiz-polity", "Polity"), 4: ("economy", "quiz-economy", "Economy")}


def ca_inbox_index():
    """The UPSC Essentials index from the data branch (or CA_INBOX_FILE without GitHub). Cached for 10 minutes."""
    if time.time() - _ca_inbox_cache["at"] < 600 and _ca_inbox_cache["value"] is not None:
        return _ca_inbox_cache["value"]
    if GITHUB_TOKEN and GITHUB_REPO:
        stored = _gh_file(_CA_INBOX_PATH)[0]
    else:
        path = os.environ.get("CA_INBOX_FILE")
        stored = ca_inbox.load_json(path) if path else None
    value = ca_inbox.clean_index(stored)
    _ca_inbox_cache.update(at=time.time(), value=value)
    return value


def inbox_view(data, index=None):
    """Index items with your decision, labels and topic names. Suggested topics you no longer have are dropped."""
    index = index or ca_inbox_index()
    names = {t["id"]: t["name"] for _, t in engine.all_topics(data)}
    decided = data.get("caInbox", {})
    items = []
    for item in index["items"]:
        decision = decided.get(item["id"]) or {}
        topics = [t for t in item["topicIds"] if t in names]
        items.append({**item, "topicIds": topics, "topicNames": [names[t] for t in topics],
                      "state": decision.get("state") if decision.get("state") in ("added", "dismissed") else "pending",
                      "seriesLabel": ca_inbox.series_label(item["series"]), "group": ca_inbox.series_group(item["series"])})
    return items


def auto_add_inbox(data, index=None):
    """With caAutoAdd on, every collected news article you haven't decided on becomes a CA link, dated the day it
    was published: on its suggested topics, or under Miscellaneous (no topic) when none fitted. Quizzes and Top 20
    stay in the inbox as links. Saves when anything was added; returns how many."""
    if not engine.settings_of(data).get("caAutoAdd", True):
        return 0
    index = index or ca_inbox_index()
    known = {t["id"] for _, t in engine.all_topics(data)}
    decided = data.setdefault("caInbox", {})
    linked = {n.get("inboxId") for n in data.get("caNotes", []) if n.get("inboxId")}
    added = 0
    for item in index["items"]:
        topics = [t for t in item["topicIds"] if t in known]
        if item["id"] in decided or item["id"] in linked:
            continue
        # News no topic fitted goes to Miscellaneous (a CA link with no topic); quizzes and Top 20 stay links.
        if not topics and not ca_inbox.taggable(item["series"]):
            continue
        note = {"id": new_id(), "date": item["published"], "url": item["url"], "topicIds": topics,
                "text": item["title"], "inboxId": item["id"], "auto": True}
        if not topics:
            note["misc"] = True
        data["caNotes"].append(note)
        decided[item["id"]] = {"state": "added", "date": today(), "auto": True}
        added += 1
    if added:
        try:
            save_data(data)
        except ApiError:
            pass        # the backup isn't loaded yet: try again on the next page load
    return added


def ca_note_view(note, names=None, series=None):
    """A CA note with its topic names, and its UPSC Essentials series (label and what it is) when it came from the inbox."""
    view = dict(note)
    if names is not None:
        view["topicNames"] = [names.get(t, t) for t in note.get("topicIds", [])]
    key = (series or {}).get(note.get("inboxId"))
    if key:
        view.update(series=key, seriesLabel=ca_inbox.series_label(key), seriesHint=ca_inbox.series_hint(key))
    return view


def inbox_series():
    return {i["id"]: i["series"] for i in ca_inbox_index()["items"]}


def load_data_with_inbox():
    data = load_data()
    auto_add_inbox(data)
    return data


def inbox_pending_by_topic(data, index=None):
    """Pending suggestions per topic id."""
    found = {}
    for item in inbox_view(data, index):
        if item["state"] == "pending":
            for topic_id in item["topicIds"]:
                found.setdefault(topic_id, []).append(item)
    return found


def ie_quiz_extra(data, day):
    """Today's optional Indian Express quiz (Wed: Polity, Fri: Economy), only for a subject you have started."""
    settings = engine.settings_of(data)
    pick = IE_QUIZ_DAYS.get(engine.d(day).weekday())
    if not settings.get("ieQuizzes", True) or not pick or day in set(data.get("offDays", [])):
        return None
    subject_id, series, label = pick
    subject = next((s for s in data.get("subjects", []) if s["id"] == subject_id), None)
    if not subject or not any(t.get("status") in ("learning", "learned", "parked") for t in subject.get("topics", [])):
        return None
    since = engine.add_days(day, -3)
    latest = next((i for i in ca_inbox_index()["items"] if i["series"] == series and since <= i["published"] < day), None)
    return {"type": "ie-quiz", "subjectId": subject_id, "minutes": 10,
            "title": f"Indian Express {label} quiz",
            "url": latest["url"] if latest else IE_QUIZ_URL,
            "steps": [f"5 MCQs from yesterday evening's {label} quiz, about 10 minutes",
                      "Answer before reading the explanations; note any fact you missed in the topic's notes",
                      "Skip it on a heavy day: it isn't part of the plan"]}


@app.route("/api/ca/inbox")
def api_ca_inbox():
    data = load_data_with_inbox()
    index = ca_inbox_index()
    items = inbox_view(data, index)
    months = {}
    for item in items:
        entry = months.setdefault(item["published"][:7], {"month": item["published"][:7], "total": 0, "pending": 0})
        entry["total"] += 1
        entry["pending"] += item["state"] == "pending" and item["group"] == "reading"
    month = request.args.get("month")
    if month:
        items = [i for i in items if i["published"].startswith(month)]
    return jsonify({"items": items, "months": sorted(months.values(), key=lambda m: m["month"], reverse=True),
                    "updatedAt": index.get("updatedAt"), "status": engine.ca_status(data, today()),
                    "autoAdd": bool(engine.settings_of(data).get("caAutoAdd", True))})


def _inbox_item(item_id):
    item = next((i for i in ca_inbox_index()["items"] if i["id"] == item_id), None)
    if not item:
        raise ApiError("That article is not in the UPSC Essentials inbox", 404)
    return item


@app.route("/api/ca/inbox/<item_id>/add", methods=["POST"])
def api_ca_inbox_add(item_id):
    """Turn a suggestion into a CA note (dated the day it was published) on the chosen or suggested topics."""
    data = load_data()
    item = _inbox_item(item_id)
    if (data["caInbox"].get(item_id) or {}).get("state") == "added":
        raise ApiError("Already added")
    payload = body()
    known = {t["id"] for _, t in engine.all_topics(data)}
    ids = payload.get("topicIds")
    ids = [t for t in item["topicIds"] if t in known] if ids is None else ids
    if not isinstance(ids, list) or not ids or any(i not in known for i in ids):
        raise ApiError("Choose at least one topic")
    text = str(payload.get("text") or "").strip()
    note = {"id": new_id(), "date": item["published"], "url": item["url"], "topicIds": list(dict.fromkeys(ids)),
            "text": (f"{text} — {item['title']}" if text else item["title"])[:2000], "inboxId": item_id}
    data["caNotes"].append(note)
    data["caInbox"][item_id] = {"state": "added", "date": today()}
    save_data(data)
    return jsonify({"ok": True, "id": note["id"]})


@app.route("/api/ca/inbox/<item_id>/dismiss", methods=["POST"])
def api_ca_inbox_dismiss(item_id):
    data = load_data()
    _inbox_item(item_id)
    if (data["caInbox"].get(item_id) or {}).get("state") == "added":
        raise ApiError("Already added: delete its CA note instead")
    data["caInbox"][item_id] = {"state": "dismissed", "date": today()}
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/ca/inbox/<item_id>/restore", methods=["POST"])
def api_ca_inbox_restore(item_id):
    """Undo a dismissal (an added article goes back to pending only when its CA note is deleted)."""
    data = load_data()
    if (data["caInbox"].get(item_id) or {}).get("state") == "dismissed":
        data["caInbox"].pop(item_id)
        save_data(data)
    return jsonify({"ok": True})


# ── Topic actions ───────────────────────────────────────────────────────────

@app.route("/api/topics/<topic_id>/start", methods=["POST"])
def api_start(topic_id):
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    if topic["status"] == "learned":
        raise ApiError("This topic is already learned", 409)
    stream = subject.get("stream", "gs")
    other = next(((s, t) for s, t in engine.all_topics(data)
                  if t["id"] != topic_id and t.get("status") == "learning" and s.get("stream", "gs") == stream), None)
    if other:
        raise ApiError(f"One active topic per stream: finish or park “{other[1]['name']}” first", 409)
    names = {t["id"]: t for _, t in engine.all_topics(data)}
    blocked = [names[p]["name"] for p in topic.get("prerequisiteIds", []) if p in names and names[p].get("status") != "learned"]
    if blocked:
        raise ApiError("Learn the prerequisites first: " + ", ".join(blocked), 409)
    kd = engine.key_dates(engine.settings_of(data))
    if today() >= kd["lock"]:
        raise ApiError("The Hard Lock has started — no new learning", 409)
    settle_all_timers(data, except_id=topic_id)
    if topic.get("status") != "learning":
        topic["status"] = "learning"
        topic["startDate"] = topic.get("startDate") or today()
        topic["parkedReason"] = None
    if not topic.get("timerStartedAt"):
        topic["timerStartedAt"] = datetime.now(timezone.utc).isoformat()
    save_data(data)
    send_ntfy(data, "Started learning", f"{topic['name']} · {subject['name']}", ["books"], subject.get("ntfyTopic"))
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/pause", methods=["POST"])
def api_pause(topic_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    hours = 0.0
    if topic.get("timerStartedAt"):
        hours = engine.timer_seconds(topic) / 3600
        settle_timer(data, topic)
        save_data(data)
    return jsonify({"ok": True, "sessionHours": round(hours, 2)})


@app.route("/api/study-logs/<log_id>", methods=["DELETE"])
def api_delete_log(log_id):
    """Remove a wrong learning entry (e.g. a stopwatch left running overnight)."""
    data = load_data()
    log = next((l for l in data["studyLogs"] if l.get("id") == log_id), None)
    if not log:
        raise ApiError("Log not found", 404)
    if log.get("kind", "learning") != "learning":
        raise ApiError("Only learning entries can be deleted here; undo the retrieval or delete the test instead", 409)
    data["studyLogs"].remove(log)
    _, topic = engine.find_topic(data, log.get("topicId"))
    if topic:
        topic["learningSeconds"] = max(0.0, round(topic.get("learningSeconds", 0) - float(log.get("hours", 0)) * 3600, 3))
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/finish", methods=["POST"])
def api_finish(topic_id):
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    payload = body()
    if topic.get("status") not in ("learning", "parked"):
        raise ApiError("Start the topic before finishing it", 409)
    blurt = number(payload.get("blurtPct"), "Blurt %", 0, 100)
    if not (payload.get("notesWritten") or payload.get("sheetFront")):
        raise ApiError("Write your OneNote page for this topic (after the blurt), then tick it")
    if topic.get("timerStartedAt"):
        settle_timer(data, topic)
    if engine.learning_hours(data, topic_id, include_timer=False) <= 0 and payload.get("hours") in (None, ""):
        raise ApiError("No learning time recorded — enter the hours you spent")
    if payload.get("hours") not in (None, ""):
        extra = number(payload["hours"], "Hours", 0, 200)
        if extra > 0:
            data["studyLogs"].append({"id": new_id(), "topicId": topic_id, "date": today(), "hours": extra,
                                      "kind": "learning", "source": "manual"})
    topic.update({"status": "learned", "completionDate": today(), "blurtPct": blurt, "parkedReason": None,
                  "sheet": {"front": True, "back": False}})
    topic.setdefault("retrievals", [])
    save_data(data)
    send_ntfy(data, "Topic learned", f"{topic['name']} · {subject['name']}\nR1 due tomorrow", ["white_check_mark"],
              subject.get("ntfyTopic"))
    return jsonify({"ok": True, "nextDue": engine.add_days(today(), 1)})


@app.route("/api/topics/<topic_id>/park", methods=["POST"])
def api_park(topic_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    reason = str(body().get("reason", "")).strip()
    if topic.get("status") != "learning":
        raise ApiError("Only an active topic can be parked", 409)
    if not reason:
        raise ApiError("Give a reason for parking")
    if topic.get("timerStartedAt"):
        settle_timer(data, topic)
    topic.update({"status": "parked", "parkedReason": reason[:300]})
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/reset", methods=["POST"])
def api_reset(topic_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    if topic.get("timerStartedAt"):
        topic["timerStartedAt"] = None
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("topicId") != topic_id]
    data["repairs"] = [r for r in data["repairs"] if r.get("topicId") != topic_id]
    for key in ("startDate", "completionDate"):
        topic.pop(key, None)
    topic.update({"status": "not-started", "retrievals": [], "blurtPct": None, "parkedReason": None,
                  "sheet": {"front": False, "back": False}, "learningSeconds": 0,
                  "practice": [], "mainsChecks": [], "mainsReady": None})
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/log", methods=["POST"])
def api_log_learning(topic_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    payload = body()
    hours = number(payload.get("hours"), "Hours", 0.05, 16)
    day = valid_date(payload.get("date") or today())
    if topic.get("status") == "not-started":
        raise ApiError("Start the topic first", 409)
    data["studyLogs"].append({"id": new_id(), "topicId": topic_id, "date": day, "hours": hours, "kind": "learning", "source": "manual"})
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/retrieval", methods=["POST"])
def api_retrieval(topic_id):
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    if not engine.is_learned(topic):
        raise ApiError("Finish learning the topic before revising it", 409)
    result = record_retrieval(data, subject, topic, body())
    save_data(data)
    return jsonify(result)


def record_retrieval(data, subject, topic, payload):
    """Log the revision that is due on a topic (scored from what was practised). Returns the API result."""
    topic_id = topic["id"]
    try:
        prelims, mains = engine.validate_practice(payload)
        mains = with_card(mains, payload)
    except ValueError as error:
        raise ApiError(str(error)) from None
    score, score_type = engine.practice_score(prelims, mains), "practice"
    if score is None:
        legacy = any(payload.get(k) not in (None, "") for k in ("percent", "correct", "rubric", "rating"))
        try:
            score, score_type = engine.normalize_score(payload) if legacy else (75.0, "done")
        except (TypeError, ValueError) as error:
            raise ApiError(str(error)) from None
    minutes = number(payload.get("minutes", 0) or 0, "Minutes", 0, 600)
    day = valid_date(payload.get("date") or today())
    if day < topic["completionDate"]:
        raise ApiError("A retrieval cannot be before the learning date")
    off = frozenset(data.get("offDays", []))
    state = engine.lifecycle(topic, off)
    task = engine.task_for(data, subject, topic, state["stage"], day)
    record = {"id": new_id(), "date": day, "stage": state["stage"], "minutes": minutes, "score": score,
              "scoreType": score_type, "answer": bool(task["answer"]), "paper": subject.get("paper") if task["answer"] else None,
              "note": str(payload.get("note", ""))[:500], "seq": len(topic.get("retrievals", []))}
    follow_ups = []
    record["practiceIds"] = [entry["id"] for entry in add_practice(topic, day, prelims, mains, record["id"])]
    if prelims and prelims["correct"] + prelims["wrong"] and prelims["wrong"] / (prelims["correct"] + prelims["wrong"]) > 0.3 and score >= 50:
        follow_ups.append(("misreading", f"{prelims['wrong']} wrong of {prelims['attempted']} — review each wrong question and add the trap to your notes"))
    if task.get("mainsCheck") and isinstance(payload.get("mainsCheck"), list):
        ticked = [key for key in engine.MAINS_CHECK_KEYS if key in payload["mainsCheck"]]
        record["mainsCheck"] = ticked
        missing = [label for key, label in engine.MAINS_CHECK if key not in ticked]
        if not missing:
            topic["mainsReady"] = day
            record["setMainsReady"] = True
        else:
            follow_ups.append(("structure", f"{engine.MAINS_REPAIR_PREFIX}: " + "; ".join(missing)))
    topic.setdefault("retrievals", []).append(record)
    if minutes:
        data["studyLogs"].append({"id": new_id(), "topicId": topic_id, "date": day, "hours": round(minutes / 60, 4),
                                  "kind": "retrieval", "source": record["id"]})
    new_state = engine.lifecycle(topic, off)
    repair = None
    if new_state["stage"] == "RC1" and state["stage"] != "RC1":
        resets = sum(1 for entry in new_state["history"] if entry.get("outcome") == "reset")
        note = (f"Second failure on this topic ({state['stage']}, {score:g}%) — re-read its section in the book, then fix your notes"
                if resets >= 2 else f"Score {score:g}% on {state['stage']} — fix the gaps in your notes")
        follow_ups.insert(0, (payload.get("category") or "memory", note))
    for category, note in follow_ups:
        repair = {"id": new_id(), "topicId": topic_id, "subjectId": subject["id"], "category": category, "note": note,
                  "created": day, "due": engine.add_days(day, 2), "done": False, "source": record["id"]}
        data["repairs"].append(repair)
    outcome = new_state["history"][-1].get("outcome")
    return {"ok": True, "stage": state["stage"], "score": score, "scoreType": score_type, "outcome": outcome,
            "next": {"stage": new_state["stage"], "due": new_state["due"]}, "repairCreated": bool(repair),
            "repairs": [note for _, note in follow_ups], "mainsReady": bool(record.get("setMainsReady")),
            "practice": engine.practice_summary(topic, day)}


@app.route("/api/topics/<topic_id>/mains-check", methods=["POST"])
def api_mains_check(topic_id):
    """Redo the Mains check any time (e.g. after fixing your notes) — no need to wait for the next answer."""
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    if not engine.mains_relevant(topic):
        raise ApiError("This topic is Prelims-only — no Mains check")
    if not engine.is_learned(topic):
        raise ApiError("Finish learning the topic first")
    raw = body().get("mainsCheck")
    if not isinstance(raw, list):
        raise ApiError("Send the ticked items")
    day = today()
    ticked = [key for key in engine.MAINS_CHECK_KEYS if key in raw]
    missing = [label for key, label in engine.MAINS_CHECK if key not in ticked]
    check = {"id": new_id(), "date": day, "ticked": ticked, "ready": not missing}
    topic.setdefault("mainsChecks", []).append(check)
    open_repairs = [r for r in data["repairs"] if r.get("topicId") == topic_id and not r.get("done") and engine.is_mains_repair(r.get("note"))]
    if not missing:
        topic["mainsReady"] = day
        for repair in open_repairs:
            repair.update({"done": True, "doneDate": day})
    else:
        topic["mainsReady"] = None
        note = f"{engine.MAINS_REPAIR_PREFIX}: " + "; ".join(missing)
        if open_repairs:
            open_repairs[0]["note"] = note
            for extra in open_repairs[1:]:
                extra.update({"done": True, "doneDate": day})
        else:
            data["repairs"].append({"id": new_id(), "topicId": topic_id, "subjectId": subject["id"], "category": "structure",
                                    "note": note, "created": day, "due": engine.add_days(day, 2), "done": False, "source": check["id"]})
    save_data(data)
    return jsonify({"ok": True, "mainsReady": not missing, "ticked": len(ticked), "total": len(engine.MAINS_CHECK), "missing": missing})


def add_practice(topic, day, prelims, mains, retrieval_id=None):
    """Store a prelims set and/or a mains answer on the topic."""
    added = []
    for kind, block in (("prelims", prelims), ("mains", mains)):
        if block:
            entry = {"id": new_id(), "date": day, "kind": kind, **block}
            if retrieval_id:
                entry["retrievalId"] = retrieval_id
            topic.setdefault("practice", []).append(entry)
            added.append(entry)
    return added


def with_card(mains, payload):
    """Attach the optional score card (evaluator rubric, gaps, report link) to a Mains entry."""
    block = (payload.get("mains") or {}).get("card") if isinstance(payload.get("mains"), dict) else None
    if mains and block:
        try:
            card = mains_cards.validate_card(block)
        except ValueError as error:
            raise ApiError(str(error)) from None
        if card:
            mains["card"] = card
    return mains


def log_practice(data, subject, topic, day, prelims, mains, minutes=0):
    """Store practice on the topic, log its minutes, and open repairs for weak results. Returns the repair notes."""
    entries = add_practice(topic, day, prelims, mains)
    if minutes:
        data["studyLogs"].append({"id": new_id(), "topicId": topic["id"], "date": day, "hours": round(minutes / 60, 4),
                                  "kind": "retrieval", "source": entries[0]["id"]})
    notes = []
    if prelims and engine.prelims_net(**prelims) < 35:
        notes.append(("concept", f"Weak practice ({prelims['correct']}/{prelims['attempted']} correct) — re-read the topic's section and fix your notes"))
    if mains and 100 * mains["marks"] / mains["maxMarks"] < 25:
        notes.append(("structure", "Low Mains marks — rebuild the answer from your notes: directive, structure, four angles, two examples"))
    weakest = (mains or {}).get("card", {}).get("weakest")
    if mains and weakest and 25 <= 100 * mains["marks"] / mains["maxMarks"] < 40:
        fix = ((mains.get("card") or {}).get("fixes") or [""])[0]
        notes.append(("structure", f"Mains {mains_cards.RUBRIC_LABEL[weakest].lower()} was the weakest line — "
                                   + (fix or "rewrite one paragraph of this answer fixing just that, then re-check")))
    for category, note in notes:
        data["repairs"].append({"id": new_id(), "topicId": topic["id"], "subjectId": subject["id"], "category": category,
                                "note": note[:500], "created": day, "due": engine.add_days(day, 2), "done": False,
                                "source": entries[0]["id"]})
    return notes


REVIEW_COUNT_WINDOW = 3   # a review result counts as the topic's revision if a stage is due within this many days


@app.route("/api/reviews/results", methods=["POST"])
def api_review_results():
    """Per-topic results of a review paper. A topic with a revision due within 3 days gets it counted;
    every other topic gets the result as practice (grip and repairs, no schedule change)."""
    data = load_data()
    payload = body()
    day = valid_date(payload.get("date") or today())
    rows = payload.get("results")
    if not isinstance(rows, list) or not rows:
        raise ApiError("Enter at least one topic's result")
    label = str(payload.get("label") or "Review paper")[:80]
    outcomes, _ = apply_review_results(data, day, label, rows)
    if not outcomes:
        raise ApiError("Enter at least one topic's result")
    save_data(data)
    return jsonify({"ok": True, "results": outcomes, "counted": sum(1 for o in outcomes if o["counted"])})


def apply_review_results(data, day, label, rows):
    """Count or log each topic's result (see api_review_results). Returns (outcomes, effects): effects lists
    what was written per topic (the revision's id if one was counted, and the practice entry ids), so an
    answer sheet can be taken back."""
    off = frozenset(data.get("offDays", []))
    outcomes, effects = [], []
    for row in rows:
        if not isinstance(row, dict):
            raise ApiError("Each result must be an object")
        subject, topic = get_topic(data, row.get("topicId"))
        try:
            prelims, mains = engine.validate_practice(row)
        except ValueError as error:
            raise ApiError(f"{topic['name']}: {error}") from None
        if not prelims and not mains:
            continue
        before = {p.get("id") for p in topic.get("practice", [])}
        state = engine.lifecycle(topic, off) if engine.is_learned(topic) else None
        already = any(r.get("date") == day for r in topic.get("retrievals", []))
        counts = (state and not already and state["stage"] not in ("RC1", "RC2")
                  and state["due"] <= engine.add_days(day, REVIEW_COUNT_WINDOW) and day >= topic["completionDate"])
        if counts:
            result = record_retrieval(data, subject, topic, {"prelims": prelims, "mains": mains, "date": day,
                                                              "note": f"Counted from {label}"})
            outcomes.append({"topicId": topic["id"], "topicName": topic["name"], "counted": True, "stage": result["stage"],
                             "next": result["next"], "repairs": result["repairs"]})
        else:
            notes = log_practice(data, subject, topic, day, prelims, mains)
            outcomes.append({"topicId": topic["id"], "topicName": topic["name"], "counted": False,
                             "repairs": [n for _, n in notes]})
        effects.append({"topicId": topic["id"],
                        "retrievalId": topic["retrievals"][-1]["id"] if counts else None,
                        "practiceIds": [p["id"] for p in topic.get("practice", []) if p.get("id") not in before]})
    return outcomes, effects


@app.route("/api/consolidations", methods=["POST"])
def api_add_consolidation():
    """Mark a layer review or subject test done, with an optional result."""
    data = load_data()
    payload = body()
    key = str(payload.get("key") or "")
    info = next((c for c in engine.consolidations_due(data) if c["key"] == key), None)
    if not info:
        raise ApiError("That layer review or subject test is not due")
    try:
        prelims, mains = engine.validate_practice(payload)
    except ValueError as error:
        raise ApiError(str(error)) from None
    day = valid_date(payload.get("date") or today())
    minutes = number(payload.get("minutes", 0) or 0, "Minutes", 0, 600)
    entry = {"id": new_id(), "key": key, "kind": info["kind"], "subjectId": info["subjectId"], "layer": info.get("layer"),
             "date": day, "minutes": minutes, "prelims": prelims, "mains": mains,
             "score": engine.practice_score(prelims, mains), "note": str(payload.get("note", ""))[:500]}
    data.setdefault("consolidations", []).append(entry)
    if minutes:
        data["studyLogs"].append({"id": new_id(), "topicId": None, "date": day, "hours": round(minutes / 60, 4),
                                  "kind": "retrieval", "source": entry["id"]})
    repair = None
    if entry["score"] is not None and entry["score"] < 50:
        what = f"the {info['layer'].title()} layer" if info["kind"] == "layer" else "this subject"
        repair = {"id": new_id(), "topicId": None, "subjectId": info["subjectId"], "category": "concept",
                  "note": f"Weak {info['kind']} result — find the topics behind the wrong answers in {what} and fix those notes first",
                  "created": day, "due": engine.add_days(day, 2), "done": False, "source": entry["id"]}
        data["repairs"].append(repair)
    save_data(data)
    return jsonify({"ok": True, "id": entry["id"], "score": entry["score"], "repairCreated": bool(repair)})


@app.route("/api/consolidations/<entry_id>", methods=["DELETE"])
def api_delete_consolidation(entry_id):
    data = load_data()
    data["consolidations"] = [c for c in data.get("consolidations", []) if c.get("id") != entry_id]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != entry_id]
    data["repairs"] = [r for r in data["repairs"] if r.get("source") != entry_id]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/practice", methods=["POST"])
def api_add_practice(topic_id):
    """Log practice any time (e.g. weekend PYQs or an answer) — updates the grip, not the revision schedule."""
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    payload = body()
    try:
        prelims, mains = engine.validate_practice(payload)
        mains = with_card(mains, payload)
    except ValueError as error:
        raise ApiError(str(error)) from None
    if not prelims and not mains:
        raise ApiError("Enter prelims questions (attempted / correct / wrong) or a Mains answer with its marks")
    day = valid_date(payload.get("date") or today())
    minutes = number(payload.get("minutes", 0) or 0, "Minutes", 0, 600)
    notes = log_practice(data, subject, topic, day, prelims, mains, minutes)
    save_data(data)
    return jsonify({"ok": True, "practice": engine.practice_summary(topic, today()), "repairs": [n for _, n in notes]})


@app.route("/api/topics/<topic_id>/practice/<entry_id>", methods=["DELETE"])
def api_delete_practice(topic_id, entry_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    before = len(topic.get("practice", []))
    topic["practice"] = [e for e in topic.get("practice", []) if e.get("id") != entry_id]
    if len(topic["practice"]) == before:
        raise ApiError("Entry not found", 404)
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != entry_id]
    data["repairs"] = [r for r in data["repairs"] if r.get("source") != entry_id]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>/retrieval/last", methods=["DELETE"])
def api_undo_retrieval(topic_id):
    data = load_data()
    _, topic = get_topic(data, topic_id)
    if not topic.get("retrievals"):
        raise ApiError("Nothing to undo", 409)
    record = topic["retrievals"].pop()
    if record.get("setMainsReady"):
        topic["mainsReady"] = None
    topic["practice"] = [e for e in topic.get("practice", []) if e.get("retrievalId") != record.get("id")]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != record.get("id")]
    data["repairs"] = [r for r in data["repairs"] if r.get("source") != record.get("id")]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/topics/<topic_id>", methods=["PUT"])
def api_edit_topic(topic_id):
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    payload = body()
    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise ApiError("Name is required")
        topic["name"] = name[:200]
    if "examType" in payload:
        if payload["examType"] not in ("both", "prelims", "mains"):
            raise ApiError("Exam type must be both, prelims or mains")
        topic["examType"] = payload["examType"]
    if "notes" in payload:
        topic["notes"] = str(payload["notes"])[:2000]
    if "prerequisiteIds" in payload:
        ids = payload["prerequisiteIds"]
        known = {t["id"] for _, t in engine.all_topics(data)}
        if not isinstance(ids, list) or any(i not in known or i == topic_id for i in ids):
            raise ApiError("Invalid prerequisites")
        graph = {t["id"]: list(t.get("prerequisiteIds", [])) for _, t in engine.all_topics(data)}
        graph[topic_id] = ids
        seen, stack = set(), list(ids)
        while stack:
            current = stack.pop()
            if current == topic_id:
                raise ApiError("That would create a circular prerequisite")
            if current not in seen:
                seen.add(current)
                stack.extend(graph.get(current, []))
        topic["prerequisiteIds"] = ids
    if "noteUrl" in payload:
        url = str(payload["noteUrl"] or "").strip()
        if url and not url.startswith(("https://", "http://", "onenote:")):
            raise ApiError("Paste the OneNote page link (it starts with onenote: or https://)")
        topic["noteUrl"] = url[:1500] or None
    if "link" in payload:
        url = str(payload["link"].get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            raise ApiError("Links must start with http:// or https://")
        topic.setdefault("links", []).append({"id": new_id(), "url": url[:500], "title": str(payload["link"].get("title", ""))[:200]})
    if "removeLink" in payload:
        topic["links"] = [l for l in topic.get("links", []) if l.get("id") != payload["removeLink"]]
    if "addRelated" in payload or "removeRelated" in payload:
        other_id = payload.get("addRelated") or payload.get("removeRelated")
        topics = {t["id"]: t for _, t in engine.all_topics(data)}
        if other_id not in topics or other_id == topic_id:
            raise ApiError("Pick another topic from your tracker")
        for a, b in ((topic, other_id), (topics[other_id], topic_id)):
            related = [r for r in a.get("relatedTopicIds", []) if r != b]
            a["relatedTopicIds"] = related + [b] if "addRelated" in payload else related
    save_data(data)
    return jsonify({"ok": True})


def related_view(data, topic):
    """The topic's related topics, other subjects first: [{id, name, subjectId, subjectName, status, why}]."""
    published = engine.load_topic_links()["links"].get(topic["id"], {})
    where = {t["id"]: (s, t) for s, t in engine.all_topics(data)}
    own = where.get(topic["id"], (None, None))[0]
    rows = []
    for other_id in topic.get("relatedTopicIds", []):
        if other_id not in where:
            continue
        subject, other = where[other_id]
        rows.append({"id": other_id, "name": other["name"], "subjectId": subject["id"], "subjectName": subject["name"],
                     "status": other.get("status"), "why": engine.link_reason(published.get(other_id)),
                     "crossSubject": own is not None and subject["id"] != own["id"]})
    order = {s["id"]: i for i, s in enumerate(data.get("subjects", []))}
    rows.sort(key=lambda r: (not r["crossSubject"], order.get(r["subjectId"], 99), r["id"]))
    return rows


@app.route("/api/links")
def api_links():
    """Eagle view of the topic links: subject × subject link counts, the cross-subject themes, and every topic's links."""
    data = load_data()
    subjects = [s for s in data.get("subjects", []) if s.get("topics")]
    where = {t["id"]: (s["id"], t) for s in subjects for t in s["topics"]}
    ids = [s["id"] for s in subjects]
    matrix = {a: {b: 0 for b in ids} for a in ids}
    pairs = set()
    for topic_id, (sid, topic) in where.items():
        for other in topic.get("relatedTopicIds", []):
            if other in where and (other, topic_id) not in pairs:
                pairs.add((topic_id, other))
                osid = where[other][0]
                matrix[sid][osid] += 1
                if osid != sid:
                    matrix[osid][sid] += 1
    brief = lambda tid: {"id": tid, "name": where[tid][1]["name"], "subjectId": where[tid][0], "status": where[tid][1].get("status")}
    themes = []
    for theme in engine.load_topic_links()["themes"]:
        members = [brief(t) for t in theme.get("topicIds", []) if t in where]
        if len(members) > 1:
            themes.append({"name": theme["name"], "topics": members, "subjects": sorted({m["subjectId"] for m in members}, key=ids.index)})
    topics = [dict(brief(tid), related=[o for o in t.get("relatedTopicIds", []) if o in where]) for tid, (_, t) in where.items()]
    return jsonify({"subjects": [{"id": s["id"], "name": s["name"], "topics": len(s["topics"])} for s in subjects],
                    "matrix": matrix, "pairs": len(pairs), "themes": themes, "topics": topics})


@app.route("/api/topics/<topic_id>", methods=["DELETE"])
def api_delete_topic(topic_id):
    data = load_data()
    subject, topic = get_topic(data, topic_id)
    subject["topics"] = [t for t in subject["topics"] if t["id"] != topic_id]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("topicId") != topic_id]
    data["repairs"] = [r for r in data["repairs"] if r.get("topicId") != topic_id]
    for _, other in engine.all_topics(data):
        other["prerequisiteIds"] = [p for p in other.get("prerequisiteIds", []) if p != topic_id]
        other["relatedTopicIds"] = [p for p in other.get("relatedTopicIds", []) if p != topic_id]
    save_data(data)
    return jsonify({"ok": True})


# ── Subjects ────────────────────────────────────────────────────────────────

def _apply_subject_fields(subject, payload):
    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise ApiError("Subject name is required")
        subject["name"] = name[:120]
    if "stream" in payload:
        if payload["stream"] not in engine.STREAMS:
            raise ApiError("Stream must be gs or s2")
        subject["stream"] = payload["stream"]
    if "budgetHours" in payload:
        subject["budgetHours"] = number(payload["budgetHours"], "Budget hours", 1, 2000)
    if "paper" in payload:
        if payload["paper"] not in (None, "", *engine.PAPERS):
            raise ApiError("Unknown paper")
        subject["paper"] = payload["paper"] or None
    if "targetDate" in payload:
        subject["targetDate"] = valid_date(payload["targetDate"], "Target date", allow_future=True) if payload["targetDate"] else None
    if "mainsGate" in payload:
        subject["mainsGate"] = bool(payload["mainsGate"])
    if "color" in payload:
        subject["color"] = str(payload["color"])[:20]
    if "ntfyTopic" in payload:
        subject["ntfyTopic"] = str(payload["ntfyTopic"]).strip()[:100]
    if "resources" in payload:
        resources = payload["resources"]
        if not isinstance(resources, list):
            raise ApiError("Resources must be a list")
        cleaned = []
        for item in resources[:20]:
            entry = item if isinstance(item, dict) else {"title": item}
            title = str(entry.get("title", "")).strip()
            if title:
                tier = entry.get("tier", "spine")
                cleaned.append({"tier": tier if tier in ("foundation", "spine", "depth") else "spine", "title": title[:200],
                                "scope": str(entry.get("scope", ""))[:300], "reason": str(entry.get("reason", ""))[:300]})
        subject["resources"] = cleaned


def _add_topics(data, subject, names, exam_type):
    if exam_type not in ("both", "prelims", "mains"):
        raise ApiError("Exam type must be both, prelims or mains")
    existing = {t["id"] for _, t in engine.all_topics(data)}
    added = 0
    for raw in names:
        name = str(raw).strip()
        if not name:
            continue
        base = f"{subject['id']}-{len(subject['topics']) + 1}"
        topic_id = base
        while topic_id in existing:
            topic_id = f"{base}-{new_id()[:4]}"
        existing.add(topic_id)
        topic = {"id": topic_id, "name": name[:200], "examType": exam_type, "createdAt": today(),
                 "source": {"code": str(len(subject["topics"]) + 1)}}
        engine._topic_shape(topic)
        subject["topics"].append(topic)
        added += 1
    return added


@app.route("/api/subjects", methods=["POST"])
def api_add_subject():
    data = load_data()
    payload = body()
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ApiError("Subject name is required")
    base = secure_filename(name.lower().replace(" ", "-")) or new_id()
    subject_id, n = base, 2
    while any(s["id"] == subject_id for s in data["subjects"]):
        subject_id, n = f"{base}-{n}", n + 1
    stream = payload.get("stream", "gs")
    subject = {"id": subject_id, "name": name, "stream": stream, "topics": [],
               "order": max([s.get("order", 0) for s in data["subjects"] if s.get("stream") == stream] or [0]) + 1}
    _apply_subject_fields(subject, {k: v for k, v in payload.items() if k != "topics"})
    lines = payload.get("topics", "")
    names = lines.splitlines() if isinstance(lines, str) else list(lines or [])
    _add_topics(data, subject, names, payload.get("examType", "both"))
    if "budgetHours" not in payload:
        subject["budgetHours"] = round(max(1, len(subject["topics"])) * engine.DEFAULT_GUIDE_HOURS)
    engine._subject_shape(subject, len(data["subjects"]))
    data["subjects"].append(subject)
    save_data(data)
    return jsonify({"ok": True, "id": subject_id})


@app.route("/api/subjects/<subject_id>", methods=["PUT"])
def api_edit_subject(subject_id):
    data = load_data()
    subject = get_subject(data, subject_id)
    payload = body()
    old_stream = subject.get("stream")
    _apply_subject_fields(subject, payload)
    if subject.get("stream") != old_stream:
        busy = [t for s, t in engine.all_topics(data) if t.get("status") == "learning" and s.get("stream") == subject["stream"] and s["id"] != subject_id]
        if busy and any(t.get("status") == "learning" for t in subject["topics"]):
            raise ApiError("Both streams would have two active topics; park one first", 409)
        subject["order"] = max([s.get("order", 0) for s in data["subjects"] if s.get("stream") == subject["stream"] and s["id"] != subject_id] or [0]) + 1
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/subjects/<subject_id>/move", methods=["POST"])
def api_move_subject(subject_id):
    data = load_data()
    subject = get_subject(data, subject_id)
    direction = body().get("direction")
    siblings = engine.ordered_subjects(data, subject.get("stream", "gs"))
    index = siblings.index(subject)
    swap = index - 1 if direction == "up" else index + 1
    if 0 <= swap < len(siblings):
        siblings[index], siblings[swap] = siblings[swap], siblings[index]
    for position, sibling in enumerate(siblings, 1):
        sibling["order"] = position
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/subjects/<subject_id>", methods=["DELETE"])
def api_delete_subject(subject_id):
    data = load_data()
    subject = get_subject(data, subject_id)
    ids = {t["id"] for t in subject["topics"]}
    data["subjects"] = [s for s in data["subjects"] if s["id"] != subject_id]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("topicId") not in ids]
    data["repairs"] = [r for r in data["repairs"] if r.get("topicId") not in ids]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/subjects/<subject_id>/topics", methods=["POST"])
def api_add_topics(subject_id):
    data = load_data()
    subject = get_subject(data, subject_id)
    payload = body()
    lines = payload.get("names", payload.get("topics", ""))
    names = lines.splitlines() if isinstance(lines, str) else list(lines or [])
    added = _add_topics(data, subject, names, payload.get("examType", "both"))
    if not added:
        raise ApiError("Enter at least one topic name")
    save_data(data)
    return jsonify({"ok": True, "added": added})


# ── Repairs, tests, CA, off days ────────────────────────────────────────────

def _make_repair(data, topic_id, category, note, day, source=None):
    subject_id = None
    if topic_id:
        subject, _ = get_topic(data, topic_id)
        subject_id = subject["id"]
    if category not in engine.ERROR_CATEGORIES:
        raise ApiError("Category must be concept, memory, misreading or structure")
    repair = {"id": new_id(), "topicId": topic_id or None, "subjectId": subject_id, "category": category,
              "note": str(note or "")[:300], "created": day, "due": engine.add_days(day, 2), "done": False}
    if source:
        repair["source"] = source
    data["repairs"].append(repair)
    return repair


@app.route("/api/repairs", methods=["POST"])
def api_add_repair():
    data = load_data()
    payload = body()
    repair = _make_repair(data, payload.get("topicId"), payload.get("category", "concept"), payload.get("note"), today())
    save_data(data)
    return jsonify({"ok": True, "id": repair["id"]})


@app.route("/api/repairs/<repair_id>/done", methods=["POST"])
def api_repair_done(repair_id):
    data = load_data()
    repair = next((r for r in data["repairs"] if r["id"] == repair_id), None)
    if not repair:
        raise ApiError("Repair not found", 404)
    minutes = number(body().get("minutes", engine.REPAIR_MINUTES) or 0, "Minutes", 0, 300)
    repair.update({"done": True, "doneDate": today()})
    if minutes and repair.get("topicId"):
        data["studyLogs"].append({"id": new_id(), "topicId": repair["topicId"], "date": today(), "hours": round(minutes / 60, 4),
                                  "kind": "repair", "source": repair_id})
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/repairs/<repair_id>", methods=["DELETE"])
def api_delete_repair(repair_id):
    data = load_data()
    data["repairs"] = [r for r in data["repairs"] if r["id"] != repair_id]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != repair_id]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/tests", methods=["POST"])
def api_add_test():
    data = load_data()
    payload = body()
    kind = payload.get("kind")
    if kind not in engine.TEST_KINDS:
        raise ApiError("Choose a test type")
    meta = engine.TEST_KINDS[kind]
    day = valid_date(payload.get("date") or today())
    paper = payload.get("paper") or meta["paper"]
    if paper not in (None, *engine.PAPERS):
        raise ApiError("Unknown paper")
    test = {"id": new_id(), "date": day, "kind": kind, "paper": paper,
            "score": number(payload["score"], "Score", -1000, 10000) if payload.get("score") not in (None, "") else None,
            "maxScore": number(payload["maxScore"], "Max score", 0, 10000) if payload.get("maxScore") not in (None, "") else None,
            "minutes": number(payload.get("minutes") or 0, "Minutes", 0, 600),
            "answers": int(number(payload.get("answers", meta["answers"]) or 0, "Answers", 0, 100)),
            "notes": str(payload.get("notes", ""))[:2000], "errors": []}
    errors = payload.get("errors", [])
    if not isinstance(errors, list):
        raise ApiError("Errors must be a list")
    for error in errors:
        repair = _make_repair(data, error.get("topicId") or None, error.get("category", "concept"), error.get("note"), day, source=test["id"])
        test["errors"].append({"repairId": repair["id"], "category": repair["category"], "topicId": repair["topicId"], "note": repair["note"]})
    if test["minutes"]:
        data["studyLogs"].append({"id": new_id(), "topicId": None, "date": day, "hours": round(test["minutes"] / 60, 4),
                                  "kind": "test", "source": test["id"]})
    data["tests"].append(test)
    save_data(data)
    return jsonify({"ok": True, "id": test["id"], "repairs": len(test["errors"])})


@app.route("/api/tests/<test_id>", methods=["DELETE"])
def api_delete_test(test_id):
    data = load_data()
    data["tests"] = [t for t in data["tests"] if t["id"] != test_id]
    data["repairs"] = [r for r in data["repairs"] if r.get("source") != test_id]
    data["studyLogs"] = [l for l in data["studyLogs"] if l.get("source") != test_id]
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/ca", methods=["POST"])
def api_add_ca():
    data = load_data()
    payload = body()
    text = str(payload.get("text", "")).strip()
    url = str(payload.get("url", "")).strip()
    if url and not url.startswith(("http://", "https://")):
        raise ApiError("Links must start with http:// or https://")
    if not text and not url:
        raise ApiError("Paste a link or write a note")
    ids = payload.get("topicIds", [])
    known = {t["id"] for _, t in engine.all_topics(data)}
    if not isinstance(ids, list) or any(i not in known for i in ids):
        raise ApiError("Unknown topic in tags")
    note = {"id": new_id(), "date": valid_date(payload.get("date") or today()), "text": text[:2000], "url": url[:600],
            "topicIds": ids}
    inbox_id = str(payload.get("inboxId") or "")
    if inbox_id.isdigit() and any(i["id"] == inbox_id for i in ca_inbox_index()["items"]):
        note["inboxId"] = inbox_id
        data["caInbox"][inbox_id] = {"state": "added", "date": today()}
    data["caNotes"].append(note)
    save_data(data)
    return jsonify({"ok": True, "id": note["id"]})


@app.route("/api/ca/<note_id>/read", methods=["POST"])
def api_ca_read(note_id):
    """Tick a CA link as read ({"read": true}, the default) or untick it."""
    data = load_data()
    note = next((n for n in data["caNotes"] if n["id"] == note_id), None)
    if not note:
        raise ApiError("That CA link is gone", 404)
    if body().get("read", True):
        note["read"] = note.get("read") or today()
    else:
        note.pop("read", None)
    save_data(data)
    return jsonify({"ok": True, "read": note.get("read")})


@app.route("/api/ca/<note_id>", methods=["DELETE"])
def api_delete_ca(note_id):
    data = load_data()
    gone = [n for n in data["caNotes"] if n["id"] == note_id]
    data["caNotes"] = [n for n in data["caNotes"] if n["id"] != note_id]
    for note in gone:
        # A note made from the UPSC Essentials inbox goes back to being a suggestion; with auto-add on it is
        # dismissed instead, so it isn't added again.
        if note.get("inboxId") and not any(n.get("inboxId") == note["inboxId"] for n in data["caNotes"]):
            if engine.settings_of(data).get("caAutoAdd", True):
                data.setdefault("caInbox", {})[note["inboxId"]] = {"state": "dismissed", "date": today()}
            else:
                data.get("caInbox", {}).pop(note["inboxId"], None)
    save_data(data)
    return jsonify({"ok": True})


@app.route("/api/offdays/toggle", methods=["POST"])
def api_toggle_offday():
    data = load_data()
    day = valid_date(body().get("date"), allow_future=True)
    days = set(data.get("offDays", []))
    days.symmetric_difference_update({day})
    data["offDays"] = sorted(days)
    save_data(data)
    return jsonify({"ok": True, "off": day in days})


# ── Settings, backup ────────────────────────────────────────────────────────

@app.route("/api/settings", methods=["PUT"])
def api_save_settings():
    data = load_data()
    payload = body()
    settings = data["settings"]
    if "weekdayHours" in payload:
        settings["weekdayHours"] = number(payload["weekdayHours"], "Weekday hours", 0, 16)
    if "weekendHours" in payload:
        settings["weekendHours"] = number(payload["weekendHours"], "Weekend hours", 0, 16)
    if "sundayReservedHours" in payload:
        settings["sundayReservedHours"] = number(payload["sundayReservedHours"], "Sunday reserved hours", 0, 16)
    if "saturdayReservedHours" in payload:
        settings["saturdayReservedHours"] = number(payload["saturdayReservedHours"], "Saturday reserved hours", 0, 16)
    if "extraGsHours" in payload:
        settings["extraGsHours"] = number(payload["extraGsHours"] or 0, "Extra GS Core hours", 0, 8)
    if "focusSubject" in payload:
        focus = str(payload["focusSubject"] or "")
        if focus and focus not in {s["id"] for s in data["subjects"]}:
            raise ApiError("Choose the one-subject period from your subjects")
        settings["focusSubject"] = focus
    if "dailyPracticeMinutes" in payload:
        settings["dailyPracticeMinutes"] = int(number(payload["dailyPracticeMinutes"] or 0, "Daily practice minutes", 0, 120))
    for key, label in (("extraGsFrom", "Extra GS Core start date"), ("dailyPracticeFrom", "Daily practice start date"),
                       ("focusUntil", "One-subject period end date")):
        if key in payload:
            settings[key] = valid_date(payload[key], label, allow_future=True) if payload[key] else ""
    if "monthlyReviewHours" in payload:
        settings["monthlyReviewHours"] = number(payload["monthlyReviewHours"], "Monthly review hours (Saturday)", 0, 16)
    if "quarterlyReviewHours" in payload:
        settings["quarterlyReviewHours"] = number(payload["quarterlyReviewHours"], "Quarterly review hours (Saturday)", 0, 16)
    if "reviewsFolderUrl" in payload:
        url = str(payload["reviewsFolderUrl"] or "").strip()
        if url and not url.startswith("https://"):
            raise ApiError("The reviews folder link must start with https://")
        settings["reviewsFolderUrl"] = url[:500]
    if "examDates" in payload:
        exams = payload["examDates"]
        prelims = valid_date(exams.get("prelims"), "Prelims date", allow_future=True)
        mains = valid_date(exams.get("mains"), "Mains date", allow_future=True)
        if mains <= prelims:
            raise ApiError("Mains must be after Prelims")
        settings["examDates"] = {"prelims": prelims, "mains": mains}
    if "caCapDate" in payload:
        settings["caCapDate"] = valid_date(payload["caCapDate"], "Current-affairs cap date", allow_future=True)
    if "caMagazineHours" in payload:
        settings["caMagazineHours"] = number(payload["caMagazineHours"], "Hours per monthly magazine", 0.5, 12)
    if "ieQuizzes" in payload:
        settings["ieQuizzes"] = bool(payload["ieQuizzes"])
    if "caAutoAdd" in payload:
        settings["caAutoAdd"] = bool(payload["caAutoAdd"])
    if "caGateSubjects" in payload:
        ids = payload["caGateSubjects"]
        known = {s["id"] for s in data["subjects"]}
        if not isinstance(ids, list) or any(i not in known for i in ids):
            raise ApiError("Choose gate subjects from your subjects")
        settings["caGateSubjects"] = ids
    for key in ("startDate", "phase1End", "mainsGateDate", "splitSwitchDate"):
        if key in payload:
            settings[key] = valid_date(payload[key], key, allow_future=True)
    for key, low, high in (("resetEvery", 0, 52), ("lockDays", 14, 90), ("cutoffDays", 0, 90), ("guardDays", 1, 30)):
        if key in payload:
            settings[key] = int(number(payload[key], key, low, high))
    if "examDatesProvisional" in payload:
        settings["examDatesProvisional"] = bool(payload["examDatesProvisional"])
    if "paperALanguage" in payload:
        settings["paperALanguage"] = str(payload["paperALanguage"]).strip()[:60]
    if "ntfy" in payload and isinstance(payload["ntfy"], dict):
        settings["ntfy"] = {"enabled": bool(payload["ntfy"].get("enabled")),
                            "topic": str(payload["ntfy"].get("topic", "")).strip()[:100],
                            "server": str(payload["ntfy"].get("server") or "https://ntfy.sh").strip()[:200]}
    kd = engine.key_dates(engine.settings_of(data))
    if not kd["start"] < kd["phase1End"] < kd["mainsGate"] < kd["cutoff"] < kd["lock"] < kd["prelims"]:
        raise ApiError("Dates must run in order: start < phase 1 end < Mains-ready gate < cutoff < lock < Prelims")
    save_data(data)
    return jsonify({"ok": True, "keyDates": kd})


@app.route("/api/ntfy/test", methods=["POST"])
def api_ntfy_test():
    data = load_data()
    cfg = engine.settings_of(data)["ntfy"]
    if not cfg.get("enabled") or not cfg.get("topic"):
        raise ApiError("Enable notifications and set a topic first")
    send_ntfy(data, "UPSC Tracker", "Test notification — notifications are working.", ["bell"])
    return jsonify({"ok": True})


@app.route("/api/export")
def api_export():
    data = load_data()
    payload = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
    from io import BytesIO
    return send_file(BytesIO(payload), mimetype="application/json", as_attachment=True,
                     download_name=f"upsc_tracker_backup_{today()}.json")


@app.route("/api/import", methods=["POST"])
def api_import():
    payload = body()
    if not isinstance(payload.get("subjects"), list):
        raise ApiError("Not a tracker backup (no subjects)")
    try:
        engine.migrate(payload)
    except (TypeError, ValueError, KeyError) as error:
        raise ApiError(f"Backup could not be read: {error}") from None
    save_data(payload, restoring=True)
    return jsonify({"ok": True, "subjects": len(payload["subjects"])})


@app.route("/api/fresh-start", methods=["POST"])
def api_fresh_start():
    """Clear all progress but keep subjects, topics, budgets and settings."""
    if body().get("confirm") != "FRESH START":
        raise ApiError("Type FRESH START to confirm")
    data = load_data()
    for _, topic in engine.all_topics(data):
        for key in ("startDate", "completionDate"):
            topic.pop(key, None)
        topic.update({"status": "not-started", "retrievals": [], "blurtPct": None, "parkedReason": None,
                      "sheet": {"front": False, "back": False}, "learningSeconds": 0, "timerStartedAt": None,
                      "practice": [], "mainsChecks": [], "mainsReady": None})
    data.update({"studyLogs": [], "repairs": [], "tests": [], "caNotes": [], "offDays": [], "caMonthsDone": [],
                 "consolidations": [], "caInbox": {}, "prelimsSheets": []})
    save_data(data)
    return jsonify({"ok": True})


if __name__ == "__main__":
    # 0.0.0.0 so Render (and your phone on the same Wi-Fi) can reach it; never run with debug=True.
    if not LOGIN_CONFIGURED:
        print("WARNING: set TRACKER_USERNAME and TRACKER_PASSWORD (or TRACKER_PASSWORD_HASH); login is disabled until then.")
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", 5000)), debug=False)
