import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, unquote, urlparse

from beta.pipeline import SPORT
from beta.supabase_store import SupabaseCache, SupabaseStore
from beta.tests.test_pipeline import FakeClient
from beta.pipeline import index_references


class MemoryTransport:
    def __init__(self):
        self.jobs = []
        self.feedback = []
        self.embeddings = []
        self.buckets = {"references": {}, "uploads": {}}
        self.headers = []

    def __call__(self, method, url, headers, body=None, raw=False):
        self.headers.append(headers)
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        if parsed.path.startswith("/storage/v1/object/list/"):
            bucket = unquote(parsed.path.rsplit("/", 1)[-1])
            names = self.buckets.setdefault(bucket, {})
            return 200, [{"name": name, "id": name} for name in names]
        if parsed.path.startswith("/storage/v1/object/"):
            rest = parsed.path[len("/storage/v1/object/") :]
            bucket, _, name = rest.partition("/")
            bucket = unquote(bucket)
            name = unquote(name)
            store = self.buckets.setdefault(bucket, {})
            if method == "POST":
                store[name] = body if isinstance(body, bytes) else b""
                return 200, {"Key": name}
            if method == "DELETE":
                if name not in store:
                    return 404, None
                store.pop(name)
                return 200, None
            if name not in store:
                return 404, b"" if raw else None
            return 200, store[name]
        table = parsed.path[len("/rest/v1/") :]
        rows = {"jobs": self.jobs, "feedback": self.feedback, "reference_embeddings": self.embeddings}[table]
        if method == "POST" and table == "feedback":
            if any(row["job_id"] == body["job_id"] and row["invite_code"] == body["invite_code"] for row in rows):
                return 409, {"code": "23505"}
            rows.append(dict(body))
            return 201, None
        if method == "POST" and table == "reference_embeddings":
            incoming = body if isinstance(body, list) else [body]
            for item in incoming:
                rows[:] = [row for row in rows if row["sha256"] != item["sha256"]]
                rows.append(dict(item))
            return 201, None
        if method == "POST":
            rows.append(dict(body))
            return 201, None
        matched = [row for row in rows if _match(row, query)]
        if method == "DELETE":
            rows[:] = [row for row in rows if row not in matched]
            return 204, None
        if method == "PATCH":
            for row in matched:
                row.update(body)
            return 204, None
        order = query.get("order", [None])[0]
        if order:
            field, direction = order.split(".")
            matched.sort(key=lambda row: row.get(field) or "", reverse=direction == "desc")
        limit = query.get("limit", [None])[0]
        if limit:
            matched = matched[: int(limit)]
        return 200, matched


def _match(row, query):
    for key, values in query.items():
        if key in {"select", "order", "limit"}:
            continue
        raw = values[0]
        if raw.startswith("eq."):
            if str(row.get(key)) != raw[3:]:
                return False
        elif raw.startswith("gte."):
            if str(row.get(key)) < raw[4:]:
                return False
        elif raw.startswith("not.in."):
            inside = raw[len("not.in.") :].strip("()")
            banned = set(filter(None, inside.split(",")))
            if str(row.get(key)) in banned:
                return False
        elif raw.startswith("not.is."):
            continue
        else:
            raise AssertionError(raw)
    return True


class SupabaseStoreTests(unittest.TestCase):
    def setUp(self):
        self.transport = MemoryTransport()
        self.store = SupabaseStore("https://db.example", "service-role-test", self.transport)

    def test_jobs_feedback_and_reference_cache(self):
        job_id = self.store.create_job("coachme-beta", "jab", "clip.mp4")
        self.transport.jobs[0]["created_at"] = "2000-01-01T00:00:00+00:00"
        self.assertEqual(self.store.analyses_today("coachme-beta"), 0)
        self.transport.jobs[0]["created_at"] = datetime.now(timezone.utc).isoformat()
        self.assertEqual(self.store.analyses_today("coachme-beta"), 1)
        later = self.store.create_job("coachme-beta", "guard", "second.mp4")
        self.transport.jobs[1]["created_at"] = "2099-01-01T00:00:00+00:00"
        self.assertEqual(self.store.latest_job("coachme-beta")["id"], later)

        self.store.update_job(job_id, report_json='{"label": "Your clip"}', internal_json="secret", status="done")
        row = self.store.get_job(job_id)
        self.assertEqual(row["report_json"], {"label": "Your clip"})
        self.assertNotIn("internal_json", row)
        self.assertEqual(row["status"], "done")

        self.store.add_feedback(job_id, "coachme-beta", 5, "Clear")
        with self.assertRaises(ValueError):
            self.store.add_feedback(job_id, "coachme-beta", 4, "Again")
        self.store.delete_job(job_id)
        self.assertIsNone(self.store.get_job(job_id))

        self.store.save_reference_cache(
            {
                "sport": SPORT,
                "index_id": "idx",
                "references": [
                    {"filename": "pro_jab.mp4", "sha256": "abc", "size": 3, "tl_video_id": "vid", "embedding": [1, 0]},
                    {"filename": "old.mp4", "sha256": "gone", "embedding": [0, 1]},
                ],
            }
        )
        self.store.save_reference_cache(
            {
                "index_id": "idx",
                "references": [
                    {"filename": "pro_jab.mp4", "sha256": "abc", "size": 3, "tl_video_id": "vid", "embedding": [1, 0]}
                ],
            }
        )
        loaded = self.store.load_reference_cache()
        self.assertEqual(loaded["index_id"], "idx")
        self.assertEqual([item["sha256"] for item in loaded["references"]], ["abc"])

    def test_publish_reference_files_uploads_videos_only(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "jab_reference.mp4").write_bytes(b"jab")
            (root / "notes.txt").write_bytes(b"skip")
            uploaded = self.store.publish_reference_files(root)
        self.assertEqual(uploaded, ["jab_reference.mp4"])
        self.assertEqual(self.transport.buckets["references"]["jab_reference.mp4"], b"jab")

    def test_storage_round_trip_and_errors_hide_the_key(self):
        self.transport.buckets["references"]["pro jab.mp4"] = b"frames"
        with TemporaryDirectory() as tmp:
            written = self.store.materialize_references(Path(tmp))
            self.assertEqual(written, 1)
            self.assertEqual((Path(tmp) / "pro jab.mp4").read_bytes(), b"frames")
        self.store.upload_object("uploads", "job.mp4", b"clip", "video/mp4")
        self.assertEqual(self.transport.buckets["uploads"]["job.mp4"], b"clip")
        self.store.delete_object("uploads", "job.mp4")
        self.store.delete_object("uploads", "missing.mp4")
        self.assertEqual(self.transport.buckets["uploads"], {})
        self.assertTrue(all(header["Authorization"] == "Bearer service-role-test" for header in self.transport.headers))

        def broken(method, url, headers, body=None, raw=False):
            return 500, {"message": headers["Authorization"]}

        store = SupabaseStore("https://db.example", "service-role-test", broken)
        with self.assertRaises(RuntimeError) as caught:
            store.get_job("job")
        self.assertNotIn("service-role-test", str(caught.exception))

    def test_index_references_can_persist_in_supabase(self):
        with TemporaryDirectory() as tmp:
            refs = Path(tmp) / "reference"
            refs.mkdir()
            (refs / "pro_jab.mp4").write_bytes(b"jab-clip")
            missing = Path(tmp) / "missing.json"
            index_references(refs, missing, FakeClient(), cache_backend=SupabaseCache(self.store))
            loaded = self.store.load_reference_cache()
            self.assertEqual(len(loaded["references"]), 1)
            self.assertEqual(len(loaded["references"][0]["embedding"]), 512)
            self.assertEqual(loaded["index_id"], "idx-boxing")
            self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
