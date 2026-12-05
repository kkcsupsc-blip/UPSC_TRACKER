import json
import os
import tempfile
import threading
import unittest
from unittest import mock

TMP = tempfile.mkdtemp()
os.environ.setdefault("TRACKER_DATA_FILE", os.path.join(TMP, "tracker_data.json"))
os.environ.setdefault("TRACKER_USERNAME", "tester")
os.environ.setdefault("TRACKER_PASSWORD", "correct horse")

import app as tracker  # noqa: E402
import engine  # noqa: E402


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.path = tempfile.mktemp(dir=TMP, suffix=".json")
        self.patches = [mock.patch.object(tracker, "DATA_FILE", self.path),
                        mock.patch.object(tracker, "GITHUB_TOKEN", ""), mock.patch.object(tracker, "GITHUB_REPO", ""),
                        mock.patch.object(engine, "SUBJECT_BATCH_FILES", ()),
                        mock.patch.object(engine, "TOPIC_LINK_FILES", ())]
        for patch in self.patches:
            patch.start()
        tracker._first_load["pending"] = True
        tracker._sync.update(restoreError=None, error=None, retryAt=0.0)

    def tearDown(self):
        for patch in self.patches:
            patch.stop()

    def write(self, data):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)

    def read(self):
        with open(self.path, encoding="utf-8") as handle:
            return json.load(handle)

    def test_missing_store_initializes_defaults(self):
        data = tracker.load_data()
        self.assertEqual(data["version"], engine.DATA_VERSION)
        self.assertEqual(self.read()["version"], engine.DATA_VERSION)

    def test_malformed_store_raises_without_resetting(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{broken")
        with self.assertRaises(json.JSONDecodeError):
            tracker.load_data()
        with open(self.path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "{broken")

    def test_replace_failure_preserves_store_and_cleans_temp(self):
        self.write(engine.default_data())
        before = self.read()
        with mock.patch.object(tracker.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                tracker._atomic_write({"changed": True})
        self.assertEqual(self.read(), before)
        self.assertFalse([name for name in os.listdir(TMP) if name.startswith(".tracker-data-")])

    def test_serialization_failure_preserves_store(self):
        self.write(engine.default_data())
        before = self.read()
        with self.assertRaises(TypeError):
            tracker._atomic_write({"bad": object()})
        self.assertEqual(self.read(), before)

    def test_first_load_restores_github_once(self):
        self.write(engine.default_data())
        remote = engine.default_data()
        remote["subjects"] = [{"id": "polity", "name": "Polity", "topics": []}]
        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "_gh_fetch_data", return_value=remote) as fetch, \
                mock.patch.object(tracker, "_gh_push_async"):
            self.assertEqual(tracker.load_data()["subjects"][0]["id"], "polity")
            tracker.load_data()
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(self.read()["subjects"][0]["id"], "polity")

    def test_invalid_or_unavailable_github_keeps_local(self):
        local = engine.default_data()
        local["subjects"] = [{"id": "economy", "name": "Economy", "topics": []}]
        self.write(local)
        for remote in (None, [], {"subjects": []}):
            tracker._first_load["pending"] = True
            with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                    mock.patch.object(tracker, "_gh_fetch_data", return_value=remote), mock.patch.object(tracker, "_gh_push_async"):
                self.assertEqual(tracker.load_data()["subjects"][0]["id"], "economy")

    def test_unreachable_github_blocks_saves_until_restored(self):
        # After a redeploy the local file is old; if GitHub can't be read it must not overwrite the backup.
        stale = engine.default_data()
        stale["subjects"] = [{"id": "stale", "name": "Old copy", "topics": []}]
        self.write(stale)
        remote = engine.default_data()
        remote["subjects"] = [{"id": "real", "name": "Real data", "topics": []}]
        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "_gh_push_async") as push:
            with mock.patch.object(tracker, "_gh_fetch_data", side_effect=tracker.GithubUnavailable("HTTP 502")):
                data = tracker.load_data()
                self.assertEqual(data["subjects"][0]["id"], "stale")       # reads still work
                with self.assertRaises(tracker.ApiError) as raised:
                    tracker.save_data(data)
                self.assertEqual(raised.exception.status, 503)
                self.assertIn("backup", tracker.sync_status()["problem"])
            push.assert_not_called()
            tracker._sync["retryAt"] = 0.0
            with mock.patch.object(tracker, "_gh_fetch_data", return_value=remote):
                self.assertEqual(tracker.load_data()["subjects"][0]["id"], "real")
            tracker.save_data(tracker.load_data())
            self.assertIsNone(tracker.sync_status()["problem"])
        self.assertEqual(self.read()["subjects"][0]["id"], "real")

    def test_import_is_allowed_while_github_is_unreachable(self):
        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "_gh_push_async"), \
                mock.patch.object(tracker, "_gh_fetch_data", side_effect=tracker.GithubUnavailable("timeout")):
            tracker.load_data()
            tracker.save_data(engine.default_data(), restoring=True)
        self.assertEqual(self.read()["version"], engine.DATA_VERSION)

    def test_save_before_first_load_blocks_stale_restore(self):
        tracker.save_data(engine.default_data())
        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "_gh_fetch_data") as fetch, mock.patch.object(tracker, "_gh_push_async"):
            tracker.load_data()
        fetch.assert_not_called()

    def test_corrupt_local_is_not_overwritten_by_github(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("not json")
        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "_gh_fetch_data") as fetch:
            with self.assertRaises(json.JSONDecodeError):
                tracker.load_data()
        fetch.assert_not_called()

    def test_failed_migration_persists_nothing(self):
        self.write({"version": 3, "subjects": "not a list"})
        with self.assertRaises(Exception):
            tracker.load_data()
        self.assertEqual(self.read()["subjects"], "not a list")

    def test_concurrent_mutations_keep_both_updates(self):
        shutil_seed = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "upsc_subjects_seed.json")
        with open(shutil_seed, encoding="utf-8") as handle:
            self.write(json.load(handle))
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        errors = []

        def add(text):
            client = tracker.app.test_client()
            response = client.post("/api/ca", json={"text": text, "topicIds": []})
            if response.status_code != 200:
                errors.append(response.get_data(as_text=True))

        threads = [threading.Thread(target=add, args=(f"note {i}",)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.read()["caNotes"]), 8)


class GithubFileTests(unittest.TestCase):
    def test_large_file_is_read_through_the_blobs_api(self):
        import base64
        content = base64.b64encode(json.dumps({"subjects": [1]}).encode()).decode()
        calls = []

        def api(endpoint, method="GET", body=None, strict=False):
            calls.append(endpoint)
            if endpoint.startswith("contents/"):
                return {"sha": "abc", "content": "", "encoding": "none", "size": 2_000_000}
            return {"content": content, "encoding": "base64"}

        with mock.patch.object(tracker, "_gh_api", side_effect=api):
            self.assertEqual(tracker._gh_fetch_data(), {"subjects": [1]})
        self.assertEqual(calls[1], "git/blobs/abc")

    def test_missing_file_is_not_an_error(self):
        with mock.patch.object(tracker, "_gh_api", return_value=None):
            self.assertIsNone(tracker._gh_fetch_data())

    def test_refused_push_raises(self):
        with mock.patch.object(tracker, "_gh_file", return_value=(None, "sha1")), \
                mock.patch.object(tracker, "_gh_api", return_value=None):
            with self.assertRaises(tracker.GithubUnavailable):
                tracker._gh_push_data({"a": 1})


class GithubWorkerTests(unittest.TestCase):
    def test_failed_push_is_retried(self):
        pushed = []

        def push(snapshot):
            pushed.append(snapshot["n"])
            if len(pushed) == 1:
                raise tracker.GithubUnavailable("HTTP 409")

        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "PUSH_RETRY_SECONDS", (0,)), \
                mock.patch.object(tracker, "_gh_push_data", side_effect=push):
            tracker._gh_push_async({"n": 7})
            thread = tracker._push_state["thread"]
            if thread:
                thread.join(5)
        self.assertEqual(pushed, [7, 7])
        self.assertIsNone(tracker._sync["error"])
        self.assertIsNotNone(tracker._sync["lastPushAt"])

    def test_disabled_sync_starts_no_thread(self):
        with mock.patch.object(tracker, "GITHUB_TOKEN", ""), mock.patch.object(tracker.threading, "Thread") as thread:
            tracker._gh_push_async({"a": 1})
        thread.assert_not_called()

    def test_worker_coalesces_to_latest_snapshot_and_survives_errors(self):
        pushed, started, release = [], threading.Event(), threading.Event()

        def push(snapshot):
            pushed.append(snapshot["n"])
            if snapshot["n"] == 1:
                started.set()
                release.wait(2)
                raise RuntimeError("network")

        with mock.patch.object(tracker, "GITHUB_TOKEN", "t"), mock.patch.object(tracker, "GITHUB_REPO", "o/r"), \
                mock.patch.object(tracker, "PUSH_RETRY_SECONDS", (0,)), \
                mock.patch.object(tracker, "_gh_push_data", side_effect=push):
            data = {"n": 1}
            tracker._gh_push_async(data)
            self.assertTrue(started.wait(2))
            data["n"] = 99  # caller mutation must not leak into the queued snapshot
            tracker._gh_push_async({"n": 2})
            tracker._gh_push_async({"n": 3})
            release.set()
            thread = tracker._push_state["thread"]
            if thread:
                thread.join(5)
        self.assertEqual(pushed, [1, 3])


if __name__ == "__main__":
    unittest.main()
