import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from beta.app import create_app
from beta.clips import ClipRejected, probe_duration
from beta.pipeline import ensure_reference_index, save_cache


CLIPS = Path("/tmp/coachme-beta-clips")


def _ffmpeg(args):
    subprocess.check_call(["ffmpeg", "-y", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_clips():
    CLIPS.mkdir(parents=True, exist_ok=True)
    short = CLIPS / "short.mp4"
    long = CLIPS / "long.mp4"
    mov = CLIPS / "short.mov"
    if not short.exists():
        _ffmpeg(["-f", "lavfi", "-i", "color=c=black:s=160x120:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(short)])
    if not long.exists():
        _ffmpeg(["-f", "lavfi", "-i", "color=c=black:s=160x120:d=21", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(long)])
    if not mov.exists():
        _ffmpeg(["-i", str(short), "-c", "copy", str(mov)])
    return short, long, mov


class FakePipeline:
    def __init__(self):
        self.deleted = []
        self.paths = []

    def analyze(self, path, focus, on_stage=None):
        self.paths.append(path)
        if not os.path.isfile(path):
            raise RuntimeError("clip missing before analysis")
        if on_stage:
            on_stage("indexing")
            on_stage("coachcheck")
        return {
            "report": {
                "sport": "boxing",
                "focus": focus,
                "focus_label": "jab technique" if focus == "jab" else focus,
                "athlete_filename": "stored-name",
                "average_similarity": 68.1,
                "references": [{"filename": "pro_jab.mp4", "similarity_pct": 74.2}],
                "technique_score": 7.4,
                "strengths": [{"timestamp": "0:04", "text": "Hands come home"}],
                "fixes": [{"timestamp": "0:07", "text": "Elbow opens"}],
                "drills": ["Mirror jab for three rounds"],
                "coaching_text": "coaching",
                "coachcheck": {
                    "grounding_score": 80.0,
                    "hallucinations_flagged": 1,
                    "claims": [
                        {
                            "original_claim": "Elbow opens",
                            "timestamp": "0:07",
                            "is_grounded": False,
                            "verification_response": "The elbow stays in",
                        }
                    ],
                    "corrections": [{"claim": "Elbow opens", "correction": "The elbow stays in"}],
                },
                "label": "Your clip",
            },
            "internal": {"index_id": "idx", "video_id": "vid-athlete"},
        }

    def delete_remote(self, internal):
        self.deleted.append(internal)


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.short, cls.long, cls.mov = build_clips()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.pipeline = FakePipeline()
        os.environ["INVITE_CODES"] = "coachme-beta,second-code"
        os.environ["SESSION_SECRET"] = "test-secret"
        save_cache(
            self.data / "reference_cache.json",
            {
                "sport": "boxing",
                "index_id": "idx",
                "references": [{"filename": "pro_jab.mp4", "sha256": "abc", "embedding": [1.0, 0.0]}],
            },
        )
        self.app = create_app(
            {
                "testing": True,
                "secret": "test-secret",
                "data_dir": self.data,
                "cache_path": self.data / "reference_cache.json",
                "upload_dir": self.data / "uploads",
                "pipeline": self.pipeline,
                "inline_jobs": True,
                "index_on_startup": False,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def login(self, client=None, code="coachme-beta"):
        client = client or self.client
        response = client.post("/api/invite", json={"code": code})
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def upload(self, path, focus="jab", name=None, client=None):
        client = client or self.client
        filename = name or Path(path).name
        with open(path, "rb") as handle:
            return client.post(
                "/api/analyze",
                data={"focus": focus, "clip": (handle, filename)},
            )

    def test_pages_and_invite_gate(self):
        with self.client.get("/") as page:
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Your clip", page.data)
            self.assertIn(b'src="/config.js"', page.data)
            self.assertLess(page.data.find(b"/config.js"), page.data.find(b"/static/beta.js"))
            self.assertNotIn(b"Sample session", page.data)
            self.assertIn(b"See a finished report", page.data)
        with self.client.get("/static/beta.css") as css:
            self.assertEqual(css.status_code, 200)
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_example_report_is_public_and_does_not_use_a_daily_slot(self):
        example = self.client.get("/api/example")
        self.assertEqual(example.status_code, 200)
        body = example.get_json()
        self.assertTrue(body["example"])
        self.assertEqual(body["id"], "example-jab")
        self.assertEqual(body["status"], "done")
        self.assertEqual(body["report"]["average_similarity"], 80.5)
        self.assertEqual(body["report"]["technique_score"], 6.0)
        self.assertEqual(body["report"]["references"][0]["similarity_pct"], 100.0)
        self.assertEqual(body["report"]["coachcheck"]["grounding_score"], 100.0)
        self.assertNotIn("video_id", json.dumps(body))
        self.login()
        self.assertEqual(self.client.get("/api/me").get_json()["remaining"], 2)
        feedback = self.client.post(
            "/api/jobs/example-jab/feedback",
            json={"rating": 5, "comment": "clear"},
        )
        self.assertEqual(feedback.status_code, 404)

    def test_health_stays_up_when_supabase_cannot_be_read(self):
        class BrokenLibrary:
            def load_reference_cache(self):
                raise RuntimeError("relation public.reference_embeddings does not exist")

            def materialize_references(self, dest):
                return 0

        app = create_app(
            {
                "testing": True,
                "secret": "test-secret",
                "data_dir": self.data / "broken",
                "cache_path": self.data / "missing-cache.json",
                "upload_dir": self.data / "broken-uploads",
                "inline_jobs": True,
                "index_on_startup": False,
                "supabase": BrokenLibrary(),
            }
        )
        health = app.test_client().get("/health")
        self.assertEqual(health.status_code, 200)
        body = health.get_json()
        self.assertFalse(body["ready"])
        self.assertEqual(body["index_status"], "error")
        self.assertIn("schema.sql", body["detail"])
        bad = self.client.post("/api/invite", json={"code": "nope"})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.client.post("/api/analyze", data={"focus": "jab"}).status_code, 401)
        self.login()
        me = self.client.get("/api/me")
        self.assertEqual(me.get_json()["remaining"], 2)

    def test_rejects_clips_before_analysis_and_keeps_the_daily_slot(self):
        self.login()
        text = self.upload(self.short, name="notes.txt")
        self.assertEqual(text.status_code, 400)
        long = self.upload(self.long, name="too-long.mp4")
        self.assertEqual(long.status_code, 400)
        self.assertIn(b"20 seconds", long.data)
        self.assertEqual(self.client.get("/api/me").get_json()["remaining"], 2)
        self.assertEqual(self.pipeline.paths, [])
        self.assertEqual(list(Path(self.app.config["UPLOAD_DIR"]).glob("*")), [])

    def test_report_feedback_and_deletion(self):
        self.login()
        mov = self.upload(self.mov, focus="guard", name="my_guard.mov")
        self.assertEqual(mov.status_code, 202, mov.data)
        body = mov.get_json()
        self.assertEqual(body["status"], "done")
        self.assertEqual(body["report"]["label"], "Your clip")
        self.assertEqual(body["report"]["athlete_filename"], "my_guard.mov")
        self.assertEqual(body["report"]["average_similarity"], 68.1)
        self.assertEqual(body["report"]["technique_score"], 7.4)
        self.assertNotIn("video_id", json.dumps(body["report"]))
        self.assertEqual(list(Path(self.app.config["UPLOAD_DIR"]).glob("*")), [])
        self.assertEqual(self.pipeline.deleted, [{"index_id": "idx", "video_id": "vid-athlete"}])
        self.assertTrue(self.pipeline.paths)
        self.assertFalse(os.path.exists(self.pipeline.paths[0]))

        saved = self.client.post(f"/api/jobs/{body['id']}/feedback", json={"rating": 5, "comment": "Clear drills"})
        self.assertEqual(saved.status_code, 200)
        again = self.client.post(f"/api/jobs/{body['id']}/feedback", json={"rating": 4, "comment": "again"})
        self.assertEqual(again.status_code, 409)
        from beta.app import feedback_count

        self.assertEqual(feedback_count(self.app.config["STORE"], body["id"]), 1)

        other = self.app.test_client()
        self.login(other, "second-code")
        hidden = other.get(f"/api/jobs/{body['id']}")
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(other.post(f"/api/jobs/{body['id']}/feedback", json={"rating": 1}).status_code, 404)

    def test_daily_limit(self):
        self.login()
        first = self.upload(self.short, name="one.mp4")
        second = self.upload(self.short, name="two.mp4")
        third = self.upload(self.short, name="three.mp4")
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(third.status_code, 429)
        self.assertEqual(self.client.get("/api/me").get_json()["remaining"], 0)

    def test_library_missing_does_not_call_the_pipeline(self):
        save_cache(self.data / "reference_cache.json", {"sport": "boxing", "index_id": None, "references": []})
        self.login()
        response = self.upload(self.short)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.pipeline.paths, [])

    def test_startup_uses_cached_references_without_a_new_index(self):
        app = create_app(
            {
                "testing": False,
                "index_on_startup": True,
                "secret": "test-secret",
                "data_dir": self.data / "boot",
                "cache_path": self.data / "reference_cache.json",
                "environment": "development",
            }
        )
        self.assertEqual(app.config["INDEX_STATUS"]["status"], "cached")
        self.assertEqual(app.config["INDEX_STATUS"]["count"], 1)

    def test_startup_indexes_when_the_cache_is_empty(self):
        refs = self.data / "refs"
        refs.mkdir()
        (refs / "pro_jab.mp4").write_bytes(b"reference-bytes")
        calls = {"n": 0}

        def factory():
            calls["n"] += 1
            from beta.tests.test_pipeline import FakeClient

            return FakeClient()

        cache = self.data / "empty-cache.json"
        app = create_app(
            {
                "testing": False,
                "index_on_startup": True,
                "secret": "test-secret",
                "data_dir": self.data / "boot2",
                "cache_path": cache,
                "refs_dir": refs,
                "client_factory": factory,
                "environment": "development",
            }
        )
        deadline = time.time() + 5
        while time.time() < deadline and app.config["INDEX_STATUS"]["status"] == "starting":
            time.sleep(0.05)
        self.assertEqual(app.config["INDEX_STATUS"]["status"], "indexed")
        self.assertEqual(app.config["INDEX_STATUS"]["count"], 1)
        self.assertEqual(calls["n"], 1)
        second = ensure_reference_index(refs, cache, factory)
        self.assertEqual(second["status"], "cached")
        self.assertEqual(calls["n"], 1)

    def test_duration_ignores_ffprobe_warnings_on_stderr(self):
        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stdout=b"21.0\n", stderr=b"library warning\n")

        with patch("beta.clips.subprocess.run", fake_run):
            with self.assertRaises(ClipRejected) as caught:
                probe_duration("clip.mp4")
        self.assertIn("20 seconds", str(caught.exception))

    def test_production_refuses_to_boot_without_server_settings(self):
        saved = {}
        for key in (
            "TWELVELABS_API_KEY",
            "INVITE_CODES",
            "SESSION_SECRET",
            "SUPABASE_URL",
            "SUPABASE_SERVICE_ROLE_KEY",
        ):
            saved[key] = os.environ.pop(key, None)
        try:
            with self.assertRaises(RuntimeError) as caught:
                create_app({"environment": "production", "testing": False, "index_on_startup": False})
            self.assertIn("SUPABASE_URL", str(caught.exception))
        finally:
            for key, value in saved.items():
                if value is not None:
                    os.environ[key] = value

    def test_config_script_and_cors(self):
        script = self.client.get("/config.js")
        self.assertEqual(script.status_code, 200)
        self.assertEqual(script.mimetype, "application/javascript")
        self.assertEqual(script.data, b'window.COACHME_WORKER="";\n')
        self.assertIn("no-store", script.headers["Cache-Control"])

        app = create_app(
            {
                "testing": True,
                "secret": "test-secret",
                "data_dir": self.data / "cors",
                "cache_path": self.data / "reference_cache.json",
                "upload_dir": self.data / "cors-uploads",
                "inline_jobs": True,
                "index_on_startup": False,
                "app_origin": "https://coachme.example",
                "public_worker_url": "https://worker.example/",
            }
        )
        self.assertEqual(app.config["SESSION_COOKIE_SAMESITE"], "None")
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        client = app.test_client()
        body = client.get("/config.js")
        self.assertEqual(body.data, b'window.COACHME_WORKER="https://worker.example";\n')
        allowed = client.get("/health", headers={"Origin": "https://coachme.example"})
        self.assertEqual(allowed.headers["Access-Control-Allow-Origin"], "https://coachme.example")
        self.assertEqual(allowed.headers["Access-Control-Allow-Credentials"], "true")
        self.assertEqual(allowed.headers["Vary"], "Origin")
        blocked = client.get("/health", headers={"Origin": "https://evil.example"})
        self.assertNotIn("Access-Control-Allow-Origin", blocked.headers)
        preflight = client.open("/api/invite", method="OPTIONS", headers={"Origin": "https://coachme.example"})
        self.assertEqual(preflight.status_code, 204)
        self.assertEqual(preflight.headers["Access-Control-Allow-Origin"], "https://coachme.example")

    def test_supabase_copy_is_deleted_with_the_local_clip(self):
        remote = _RemoteLibrary()
        app = create_app(
            {
                "testing": True,
                "secret": "test-secret",
                "data_dir": self.data / "remote",
                "cache_path": self.data / "missing-cache.json",
                "upload_dir": self.data / "remote-uploads",
                "pipeline": self.pipeline,
                "inline_jobs": True,
                "index_on_startup": False,
                "supabase": remote,
            }
        )
        client = app.test_client()
        self.login(client)
        with open(self.short, "rb") as handle:
            saved = client.post(
                "/api/analyze",
                data={"focus": "jab", "clip": (handle, "short.mp4")},
            )
        self.assertEqual(saved.status_code, 202, saved.data)
        self.assertEqual(remote.uploads[0][0], "uploads")
        self.assertTrue(remote.uploads[0][1].endswith(".mp4"))
        self.assertEqual(remote.uploads[0][3], "video/mp4")
        self.assertEqual(remote.deleted, [("uploads", remote.uploads[0][1])])
        self.assertEqual(list(Path(app.config["UPLOAD_DIR"]).glob("*")), [])

        remote.fail_upload = True
        with open(self.short, "rb") as handle:
            rejected = client.post(
                "/api/analyze",
                data={"focus": "jab", "clip": (handle, "short.mp4")},
            )
        self.assertEqual(rejected.status_code, 502)
        self.assertEqual(client.get("/api/me").get_json()["remaining"], 1)
        self.assertEqual(len(self.pipeline.paths), 1)

    def test_startup_uses_the_supabase_library_when_the_json_file_is_missing(self):
        remote = _RemoteLibrary()
        app = create_app(
            {
                "testing": False,
                "index_on_startup": True,
                "secret": "test-secret",
                "data_dir": self.data / "remote-boot",
                "cache_path": self.data / "absent.json",
                "refs_dir": self.data / "no-local-refs",
                "environment": "development",
                "supabase": remote,
            }
        )
        deadline = time.time() + 5
        while time.time() < deadline and app.config["INDEX_STATUS"]["status"] == "starting":
            time.sleep(0.05)
        self.assertEqual(app.config["INDEX_STATUS"]["status"], "cached")
        self.assertEqual(app.config["INDEX_STATUS"]["count"], 1)
        health = app.test_client().get("/health")
        self.assertTrue(health.get_json()["ready"])
        self.assertEqual(health.get_json()["references"], 1)


class _RemoteLibrary:
    def __init__(self):
        self.uploads = []
        self.deleted = []
        self.fail_upload = False
        self.cache = {
            "sport": "boxing",
            "index_id": "idx",
            "references": [{"filename": "pro_jab.mp4", "sha256": "abc", "embedding": [1.0, 0.0]}],
        }

    def load_reference_cache(self):
        return self.cache

    def save_reference_cache(self, cache):
        self.cache = cache

    def upload_object(self, bucket, name, data, content_type="application/octet-stream"):
        if self.fail_upload:
            raise RuntimeError("storage down")
        self.uploads.append((bucket, name, data, content_type))

    def delete_object(self, bucket, name):
        self.deleted.append((bucket, name))

    def materialize_references(self, dest):
        return 0


if __name__ == "__main__":
    unittest.main()
