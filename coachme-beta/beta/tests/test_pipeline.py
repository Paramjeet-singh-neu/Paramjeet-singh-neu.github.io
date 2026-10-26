import os
import tempfile
import unittest
from pathlib import Path

from beta.pipeline import (
    analyze,
    cosine_similarity,
    ensure_reference_index,
    index_references,
    parse_coaching,
    _PegasusClient,
)

COACHING = """## Technique Score: 7.4/10

## What You're Doing Well
- [0:02] Hands return to the cheek after the jab.
- [0:05] Weight stays on the back foot.

## What Needs Work
- [0:07] Elbow flares on the extension. Keep it tucked.

## Drill Prescription
1. Mirror jab, 3 rounds of 20.
2. Slow extension against the wall.
3. Pad work on the snap back.
"""


class Bag:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class FakeClient:
    def __init__(self):
        self.uploads = []
        self.embeds = []
        self.prompts = []
        self.deleted = []
        self._index_id = None
        self.indexes = _Indexes(self)
        self.tasks = _Tasks(self)
        self.embed = Bag(tasks=_Embed(self))

    def analyze(self, video_id=None, prompt=None, **kwargs):
        text = prompt or kwargs.get("prompt") or ""
        self.prompts.append(text)
        lowered = text.lower()
        if "extract each specific factual" in lowered:
            return Bag(
                data=(
                    "CLAIM 1: The jab snaps back | TIMESTAMP: 0:04 | ABOUT: jab\n"
                    "CLAIM 2: The elbow flares on the extension | TIMESTAMP: 0:07 | ABOUT: elbow\n"
                )
            )
        if text.startswith("Look at this video"):
            if "elbow" in lowered:
                return Bag(data="ACCURATE: no\nWHAT I SEE: the elbow stays tucked\nCONFIDENCE: high\n")
            return Bag(data="ACCURATE: yes\nWHAT I SEE: the jab snaps back\nCONFIDENCE: high\n")
        return Bag(data=COACHING)


class _Indexes:
    def __init__(self, owner):
        self.owner = owner
        self.videos = self

    def list(self):
        if self.owner._index_id:
            return [Bag(index_name="coachme-index", id=self.owner._index_id)]
        return []

    def create(self, index_name, models):
        self.owner._index_id = "idx-boxing"
        self.owner.created_models = models
        return Bag(id=self.owner._index_id)

    def delete(self, index_id, video_id):
        self.owner.deleted.append((index_id, video_id))


class _Tasks:
    def __init__(self, owner):
        self.owner = owner

    def create(self, index_id, video_file):
        self.owner.uploads.append(os.path.basename(video_file.name))
        return Bag(id=f"task-{len(self.owner.uploads)}")

    def wait_for_done(self, task_id, callback=None):
        return Bag(video_id=f"vid-{task_id}", status="ready")


class _Embed:
    def __init__(self, owner):
        self.owner = owner

    def create(self, model_name, video_file, video_embedding_scope):
        self.owner.embeds.append(model_name)
        return Bag(id=f"emb-{len(self.owner.embeds)}")

    def wait_for_done(self, task_id):
        return None

    def retrieve(self, task_id, embedding_option="visual"):
        slot = int(task_id.rsplit("-", 1)[1])
        vector = [0.0] * 512
        vector[slot % 512] = 1.0
        if slot % 2 == 0:
            vector[(slot + 3) % 512] = 0.2
        segment = Bag(embedding_scope="video", float_=vector)
        clip = Bag(embedding_scope="clip", float_=[0.0] * 512)
        return Bag(video_embedding=Bag(segments=[clip, segment]))


class PipelineTests(unittest.TestCase):
    def test_parse_coaching_sections(self):
        parsed = parse_coaching(COACHING)
        self.assertEqual(parsed["technique_score"], 7.4)
        self.assertEqual(len(parsed["strengths"]), 2)
        self.assertEqual(parsed["strengths"][0]["timestamp"], "0:02")
        self.assertEqual(len(parsed["fixes"]), 1)
        self.assertEqual(parsed["fixes"][0]["timestamp"], "0:07")
        self.assertEqual(len(parsed["drills"]), 3)

    def test_parse_coaching_keeps_raw_text_usable_when_format_drifts(self):
        parsed = parse_coaching("The jab looks late.")
        self.assertIsNone(parsed["technique_score"])
        self.assertEqual(parsed["strengths"], [])
        self.assertEqual(parsed["drills"], [])

    def test_cosine(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [1, 0]), 1.0)
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)

    def test_index_skips_cached_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "reference"
            refs.mkdir()
            (refs / "pro_jab.mp4").write_bytes(b"jab-clip")
            (refs / "pro_guard.mov").write_bytes(b"guard-clip")
            cache = Path(tmp) / "cache.json"
            client = FakeClient()
            first = index_references(refs, cache, client)
            self.assertEqual(len(first["references"]), 2)
            self.assertEqual(len(first["references"][0]["embedding"]), 512)
            self.assertEqual(len(client.uploads), 2)
            again = index_references(refs, cache, client)
            self.assertEqual(len(again["references"]), 2)
            self.assertEqual(len(client.uploads), 2)
            self.assertEqual(
                [model.model_name for model in client.created_models],
                ["marengo3.0"],
            )
            self.assertEqual(ensure_reference_index(refs, cache, lambda: client)["status"], "cached")

    def test_ensure_index_skips_when_the_library_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            called = {"n": 0}

            def factory():
                called["n"] += 1
                return FakeClient()

            status = ensure_reference_index(Path(tmp) / "missing", Path(tmp) / "cache.json", factory)
            self.assertEqual(status["status"], "skipped")
            self.assertEqual(called["n"], 0)

    def test_analyze_returns_scores_coaching_and_coachcheck(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "reference"
            refs.mkdir()
            (refs / "pro_jab.mp4").write_bytes(b"one")
            (refs / "pro_hook.mp4").write_bytes(b"two")
            cache = Path(tmp) / "cache.json"
            client = FakeClient()
            index_references(refs, cache, client)
            athlete = Path(tmp) / "my_jab.mp4"
            athlete.write_bytes(b"athlete")
            stages = []
            result = analyze(athlete, "jab", cache, client, on_stage=stages.append)
            report = result["report"]
            self.assertEqual(stages, ["indexing", "embedding", "coaching", "coachcheck"])
            self.assertEqual(report["sport"], "boxing")
            self.assertIn("average_similarity", report)
            self.assertEqual(len(report["references"]), 2)
            self.assertGreaterEqual(report["references"][0]["similarity_pct"], report["references"][1]["similarity_pct"])
            self.assertEqual(report["technique_score"], 7.4)
            self.assertEqual(len(report["strengths"]), 2)
            self.assertEqual(len(report["fixes"]), 1)
            self.assertEqual(len(report["drills"]), 3)
            self.assertEqual(report["coachcheck"]["grounding_score"], 50.0)
            self.assertEqual(report["coachcheck"]["hallucinations_flagged"], 1)
            self.assertEqual(len(report["coachcheck"]["claims"]), 2)
            self.assertEqual(report["coachcheck"]["corrections"][0]["correction"], "the elbow stays tucked")
            self.assertTrue(any("elite boxing coach" in prompt for prompt in client.prompts))
            self.assertTrue(any("Focus area: jab technique." in prompt for prompt in client.prompts))
            self.assertTrue(any("CLAIM 1:" in prompt for prompt in client.prompts))
            self.assertNotIn("video_id", report)

    def test_analyze_uses_an_explicit_cache_when_the_json_file_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            athlete = Path(tmp) / "my_jab.mp4"
            athlete.write_bytes(b"athlete")
            missing = Path(tmp) / "missing.json"
            cache = {
                "sport": "boxing",
                "index_id": "idx-boxing",
                "references": [
                    {
                        "filename": "pro_jab.mp4",
                        "sha256": "abc",
                        "embedding": [1.0] + [0.0] * 511,
                    }
                ],
            }
            result = analyze(athlete, "jab", missing, FakeClient(), cache=cache)
            self.assertFalse(missing.exists())
            self.assertEqual(result["report"]["references"][0]["filename"], "pro_jab.mp4")
            self.assertNotIn("video_id", result["report"])

    def test_newer_sdk_analyze_falls_back_to_the_clip_file(self):
        class NewerSDK:
            def analyze(self, *args, **kwargs):
                if "video_id" in kwargs:
                    raise TypeError("video_id was removed")
                self.kwargs = kwargs
                return Bag(data="from-file")

        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.mp4"
            clip.write_bytes(b"frames")
            client = NewerSDK()
            result = _PegasusClient(client, str(clip)).analyze(prompt="watch the jab", video_id="vid")
            self.assertEqual(result.data, "from-file")
            self.assertEqual(client.kwargs["model_name"], "pegasus1.5")
            self.assertEqual(client.kwargs["video"]["type"], "base64_string")

    def test_sunset_pegasus_falls_back_to_the_clip_file(self):
        class SunsetSDK:
            def analyze(self, *args, **kwargs):
                if "video_id" in kwargs:
                    raise RuntimeError("pegasus1.2 has been sunset")
                self.kwargs = kwargs
                return Bag(data="from-file")

        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.mp4"
            clip.write_bytes(b"frames")
            client = SunsetSDK()
            result = _PegasusClient(client, str(clip)).analyze(prompt="watch the jab", video_id="vid")
            self.assertEqual(result.data, "from-file")
            self.assertEqual(client.kwargs["model_name"], "pegasus1.5")


if __name__ == "__main__":
    unittest.main()
