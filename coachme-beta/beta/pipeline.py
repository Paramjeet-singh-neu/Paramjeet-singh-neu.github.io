"""Boxing analysis without the FiftyOne App.

`index_references` uploads each reference clip once and stores its Twelve Labs
video id plus the Marengo vector. `analyze` embeds only the athlete clip,
scores it against that cache, asks Pegasus for coaching, then runs CoachCheck.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
import os
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np

log = logging.getLogger("coachme.beta")

SPORT = "boxing"
INDEX_NAME = "coachme-index"
REFERENCE_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".webm")
FOCUSES = {
    "jab": "jab technique",
    "guard": "guard",
    "footwork": "footwork",
}

_COACH_CHECK_PATH = Path(__file__).resolve().parents[1] / "coachme" / "coach_check.py"


class LibraryNotReady(RuntimeError):
    """The shared boxing reference cache has no vectors yet."""


class PipelineError(RuntimeError):
    """Twelve Labs or the coaching step failed."""


def make_client():
    api_key = os.environ.get("TWELVELABS_API_KEY")
    if not api_key:
        raise PipelineError("TWELVELABS_API_KEY is not set")
    from twelvelabs import TwelveLabs

    return TwelveLabs(api_key=api_key)


def load_cache(cache_path: str | os.PathLike) -> dict:
    path = Path(cache_path)
    if not path.is_file():
        return {"sport": SPORT, "index_id": None, "references": []}
    with path.open() as handle:
        data = json.load(handle)
    data.setdefault("sport", SPORT)
    data.setdefault("index_id", None)
    data.setdefault("references", [])
    return data


def save_cache(cache_path: str | os.PathLike, cache: dict) -> None:
    path = Path(cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w") as handle:
        json.dump(cache, handle)
    temporary.replace(path)


class JsonCache:
    """Reference cache stored as one JSON file."""

    def __init__(self, path: str | os.PathLike):
        self.path = path

    def load(self) -> dict:
        return load_cache(self.path)

    def save(self, cache: dict) -> None:
        save_cache(self.path, cache)


def list_reference_videos(refs_dir: str | os.PathLike) -> list[str]:
    root = Path(refs_dir)
    if not root.is_dir():
        return []
    return sorted(
        str(path)
        for path in root.iterdir()
        if path.is_file()
        and path.suffix.lower() in REFERENCE_EXTENSIONS
        and not path.name.startswith(".")
    )


def file_sha256(path: str | os.PathLike) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cosine_similarity(vec_a, vec_b) -> float:
    a = np.array(vec_a, dtype=float)
    b = np.array(vec_b, dtype=float)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _text_result(result):
    data = getattr(result, "data", result)
    if not isinstance(data, str):
        data = "" if data is None else str(data)
    return SimpleNamespace(data=data)


class _PegasusClient:
    """Call Pegasus the way CoachCheck already does, on current and older SDKs.

    `coachme.coach_check.validate_coaching` calls `client.analyze(prompt, video_id)`
    and reads `.data` as text. SDK 1.2 accepts `video_id`. SDK 1.3 analyzes a
    video payload instead, so this wrapper falls back to the local file.
    """

    def __init__(self, client, video_path: str):
        self._client = client
        self._video_path = video_path

    def __getattr__(self, name):
        return getattr(self._client, name)

    def analyze(self, prompt=None, video_id=None, **kwargs):
        prompt = prompt if prompt is not None else kwargs.get("prompt")
        video_id = video_id if video_id is not None else kwargs.get("video_id")
        try:
            result = self._client.analyze(video_id=video_id, prompt=prompt)
        except TypeError:
            result = self._analyze_file(prompt)
        except Exception as exc:
            text = str(exc).lower()
            if "pegasus" in text or "sunset" in text:
                result = self._analyze_file(prompt)
            else:
                raise
        return _text_result(result)

    def _analyze_file(self, prompt: str):
        import base64

        encoded = base64.b64encode(Path(self._video_path).read_bytes()).decode("ascii")
        return self._client.analyze(
            model_name="pegasus1.5",
            video={"type": "base64_string", "base64_string": encoded},
            prompt=prompt,
        )


def _coach_check():
    if not _COACH_CHECK_PATH.is_file():
        raise PipelineError(f"CoachCheck module is missing at {_COACH_CHECK_PATH}")
    spec = importlib.util.spec_from_file_location("coachme_coach_check", _COACH_CHECK_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ensure_index(client) -> str:
    for index in client.indexes.list():
        if getattr(index, "index_name", None) == INDEX_NAME:
            return index.id
    from twelvelabs.indexes.types import IndexesCreateRequestModelsItem

    created = client.indexes.create(
        index_name=INDEX_NAME,
        models=[
            IndexesCreateRequestModelsItem(
                model_name="marengo3.0", model_options=["visual", "audio"]
            ),
        ],
    )
    return created.id


def _upload(client, index_id: str, path: str) -> str:
    with open(path, "rb") as handle:
        task = client.tasks.create(index_id=index_id, video_file=handle)
    result = client.tasks.wait_for_done(task.id)
    status = getattr(result, "status", "ready")
    if status not in (None, "ready"):
        raise PipelineError(f"Indexing failed for {os.path.basename(path)}: {status}")
    video_id = getattr(result, "video_id", None)
    if not video_id:
        raise PipelineError(f"Indexing returned no video id for {os.path.basename(path)}")
    return video_id


def _embed(client, path: str) -> list[float]:
    with open(path, "rb") as handle:
        task = client.embed.tasks.create(
            model_name="marengo3.0",
            video_file=handle,
            video_embedding_scope=["clip", "video"],
        )
    client.embed.tasks.wait_for_done(task.id)
    result = client.embed.tasks.retrieve(task.id, embedding_option="visual")
    segments = result.video_embedding.segments
    chosen = segments[0]
    for segment in segments:
        if getattr(segment, "embedding_scope", None) == "video":
            chosen = segment
            break
    vector = list(chosen.float_)
    if len(vector) != 512:
        log.warning("Marengo vector for %s has length %s, expected 512", os.path.basename(path), len(vector))
    return vector


def index_references(
    refs_dir: str | os.PathLike,
    cache_path: str | os.PathLike,
    client,
    *,
    cache_backend=None,
) -> dict:
    """Upload each reference once. Files already in the cache are skipped."""
    backend = cache_backend or JsonCache(cache_path)
    cache = backend.load()
    cache["sport"] = SPORT
    cache.setdefault("index_id", None)
    cache.setdefault("references", [])
    known = {item["sha256"] for item in cache["references"] if item.get("sha256")}
    videos = list_reference_videos(refs_dir)
    if not videos and not cache["references"]:
        raise LibraryNotReady(f"No reference videos in {refs_dir}")

    if any(file_sha256(path) not in known for path in videos):
        cache["index_id"] = cache.get("index_id") or _ensure_index(client)

    errors = []
    for path in videos:
        digest = file_sha256(path)
        filename = os.path.basename(path)
        if digest in known:
            log.info("Skipping cached reference %s", filename)
            continue
        try:
            video_id = _upload(client, cache["index_id"], path)
            embedding = _embed(client, path)
        except Exception as exc:
            errors.append(f"{filename}: {exc}")
            log.exception("Reference indexing failed for %s", filename)
            continue
        cache["references"] = [
            item for item in cache["references"] if item.get("filename") != filename
        ]
        cache["references"].append(
            {
                "filename": filename,
                "sha256": digest,
                "size": os.path.getsize(path),
                "tl_video_id": video_id,
                "embedding": embedding,
            }
        )
        known.add(digest)
        backend.save(cache)

    cache["errors"] = errors
    backend.save(cache)
    return cache


def ensure_reference_index(refs_dir: str | os.PathLike, cache_path: str | os.PathLike, client_factory=make_client) -> dict:
    """Index the library when the cache is empty. Skip work that is already cached."""
    cache = load_cache(cache_path)
    if cache.get("references"):
        return {"status": "cached", "count": len(cache["references"])}
    if not refs_dir or not Path(refs_dir).is_dir():
        return {"status": "skipped", "reason": "no reference directory", "count": 0}
    if not list_reference_videos(refs_dir):
        return {"status": "skipped", "reason": "no reference videos", "count": 0}
    try:
        client = client_factory()
    except Exception as exc:
        return {"status": "skipped", "reason": str(exc), "count": 0}
    try:
        updated = index_references(refs_dir, cache_path, client)
    except Exception as exc:
        log.exception("Reference index failed")
        return {"status": "error", "reason": str(exc), "count": 0}
    return {
        "status": "indexed",
        "count": len(updated.get("references", [])),
        "errors": updated.get("errors") or [],
    }


def coaching_prompt(focus: str) -> str:
    label = FOCUSES.get(focus, focus)
    return (
        f"You are an elite {SPORT} coach reviewing an athlete's technique video.\n"
        f"Focus area: {label}.\n\n"
        f"Provide your analysis in this exact format:\n\n"
        f"## Technique Score: [give a score out of 10]\n\n"
        f"## What You're Doing Well\n"
        f"- [timestamp] observation\n\n"
        f"## What Needs Work\n"
        f"- [timestamp] specific issue and how to fix it\n\n"
        f"## Drill Prescription\n"
        f"List 3 specific drills the athlete should do to improve.\n\n"
        f"Be direct, specific, and encouraging. Use timestamps like [0:04] throughout."
    )


_SCORE_RE = re.compile(
    r"technique score\s*:\s*\**\s*([0-9]+(?:\.[0-9]+)?)",
    re.IGNORECASE,
)
_NOTE_RE = re.compile(r"^[-*]\s*(?:\[([^\]]+)\])?\s*(.+)$")
_DRILL_RE = re.compile(r"^(?:[-*]|\d+[\.\)])\s*(.+)$")


def parse_coaching(text: str) -> dict:
    score = None
    match = _SCORE_RE.search(text or "")
    if match:
        value = float(match.group(1))
        if value > 10:
            value = value / 10.0
        score = round(value, 1)

    strengths: list[dict] = []
    fixes: list[dict] = []
    drills: list[str] = []
    section = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        lowered = line.lower().lstrip("#").strip()
        if "doing well" in lowered:
            section = "strengths"
            continue
        if "needs work" in lowered:
            section = "fixes"
            continue
        if "drill" in lowered and (line.startswith("#") or lowered.startswith("drill")):
            section = "drills"
            continue
        if not line or section is None:
            continue
        if section == "drills":
            drill = _DRILL_RE.match(line)
            if drill:
                drills.append(drill.group(1).strip())
            continue
        note = _NOTE_RE.match(line)
        if not note:
            continue
        item = {"timestamp": (note.group(1) or "").strip(), "text": note.group(2).strip()}
        if section == "strengths":
            strengths.append(item)
        else:
            fixes.append(item)
    return {
        "technique_score": score,
        "strengths": strengths,
        "fixes": fixes,
        "drills": drills,
    }


def _coachcheck_report(validation: dict) -> dict:
    claims = validation.get("claims") or []
    corrections = [
        {
            "timestamp": claim.get("timestamp"),
            "claim": claim.get("original_claim"),
            "correction": claim.get("verification_response"),
            "confidence": claim.get("confidence"),
        }
        for claim in claims
        if not claim.get("is_grounded")
    ]
    return {
        "grounding_score": validation.get("grounding_score", 0.0),
        "hallucinations_flagged": validation.get("hallucinations_flagged", 0),
        "claims": claims,
        "corrections": corrections,
    }


def analyze(
    athlete_path: str | os.PathLike,
    focus: str,
    cache_path: str | os.PathLike,
    client,
    on_stage=None,
    *,
    cache=None,
) -> dict:
    """Embed one athlete clip, coach it, and return a JSON report.

    The returned `report` is what the athlete sees. `internal` is only for
    deleting the uploaded clip after the report is stored. Pass `cache` to
    read the library from Supabase instead of the JSON file.
    """
    if focus not in FOCUSES:
        raise PipelineError("Focus must be jab, guard, or footwork")
    path = str(athlete_path)
    if not os.path.isfile(path):
        raise PipelineError("Athlete clip not found")

    if cache is None:
        cache = load_cache(cache_path)
    else:
        cache = {
            "sport": cache.get("sport", SPORT),
            "index_id": cache.get("index_id"),
            "references": list(cache.get("references") or []),
        }
    references = [item for item in cache.get("references", []) if item.get("embedding")]
    if not references:
        raise LibraryNotReady("The boxing reference library is not indexed yet")
    index_id = cache.get("index_id")
    if not index_id:
        raise LibraryNotReady("The boxing reference library has no Twelve Labs index")

    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    athlete_video_id = None
    try:
        stage("indexing")
        athlete_video_id = _upload(client, index_id, path)

        stage("embedding")
        athlete_vector = _embed(client, path)
        matches = []
        for ref in references:
            score = cosine_similarity(athlete_vector, ref["embedding"])
            matches.append(
                {
                    "filename": ref.get("filename") or "reference",
                    "similarity_pct": round(score * 100, 1),
                }
            )
        matches.sort(key=lambda item: item["similarity_pct"], reverse=True)
        average = (
            round(sum(item["similarity_pct"] for item in matches) / len(matches), 1)
            if matches
            else 0.0
        )

        stage("coaching")
        checker = _coach_check()
        pegasus = _PegasusClient(client, path)
        coaching_result = checker._analyze_with_retry(
            pegasus, coaching_prompt(focus), athlete_video_id
        )
        coaching_text = coaching_result.data
        parsed = parse_coaching(coaching_text)

        stage("coachcheck")
        validation = checker.validate_coaching(
            {"coaching_feedback": coaching_text, "tl_video_id": athlete_video_id},
            pegasus,
        )
    except LibraryNotReady:
        raise
    except Exception as exc:
        if athlete_video_id:
            try:
                delete_remote_video(client, {"index_id": index_id, "video_id": athlete_video_id})
            except Exception:
                log.exception("Could not delete athlete clip after a failed analysis")
        raise PipelineError(str(exc)) from exc

    report = {
        "sport": SPORT,
        "focus": focus,
        "focus_label": FOCUSES[focus],
        "athlete_filename": os.path.basename(path),
        "average_similarity": average,
        "references": matches,
        "technique_score": parsed["technique_score"],
        "strengths": parsed["strengths"],
        "fixes": parsed["fixes"],
        "drills": parsed["drills"],
        "coaching_text": coaching_text,
        "coachcheck": _coachcheck_report(validation),
    }
    return {
        "report": report,
        "internal": {"index_id": index_id, "video_id": athlete_video_id},
    }


def delete_remote_video(client, internal: dict | None) -> None:
    """Remove the athlete clip from Twelve Labs. Reference clips stay indexed."""
    if not internal:
        return
    index_id = internal.get("index_id")
    video_id = internal.get("video_id")
    if not index_id or not video_id:
        return
    client.indexes.videos.delete(index_id, video_id)
