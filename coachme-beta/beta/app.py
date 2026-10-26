"""Invite-only boxing beta.

An athlete enters an invite code, uploads one short clip, and gets a Marengo
similarity score, a Pegasus coaching report, and CoachCheck. The Twelve Labs
key stays on the server. The clip is deleted after the report is saved.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session

from beta.clips import MAX_BYTES, ClipRejected, probe_duration, validate_upload
from beta.pipeline import FOCUSES, load_cache
from beta.supabase_store import SupabaseCache, SupabaseStore

log = logging.getLogger("coachme.beta")

DAILY_LIMIT = 2
ROOT = Path(__file__).resolve().parent
REQUIRED_PRODUCTION = (
    "TWELVELABS_API_KEY",
    "INVITE_CODES",
    "SESSION_SECRET",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    invite_code TEXT NOT NULL,
                    focus TEXT NOT NULL,
                    original_name TEXT,
                    status TEXT NOT NULL,
                    stage TEXT,
                    error TEXT,
                    report_json TEXT,
                    internal_json TEXT,
                    created_at TEXT NOT NULL,
                    finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    invite_code TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    comment TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def analyses_today(self, invite_code: str, moment: datetime | None = None) -> int:
        moment = moment or _now()
        start = moment.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM jobs WHERE invite_code = ? AND created_at >= ?",
                (invite_code, _iso(start)),
            ).fetchone()
        return int(row["n"])

    def create_job(self, invite_code: str, focus: str, original_name: str) -> str:
        job_id = uuid.uuid4().hex
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (id, invite_code, focus, original_name, status, stage, created_at)
                VALUES (?, ?, ?, ?, 'queued', 'queued', ?)
                """,
                (job_id, invite_code, focus, original_name, _iso(_now())),
            )
        return job_id

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        columns = ", ".join(f"{key} = ?" for key in fields)
        with self._lock, self._connect() as conn:
            conn.execute(
                f"UPDATE jobs SET {columns} WHERE id = ?",
                (*fields.values(), job_id),
            )

    def get_job(self, job_id: str):
        with self._lock, self._connect() as conn:
            return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

    def latest_job(self, invite_code: str):
        with self._lock, self._connect() as conn:
            return conn.execute(
                "SELECT * FROM jobs WHERE invite_code = ? ORDER BY created_at DESC LIMIT 1",
                (invite_code,),
            ).fetchone()

    def delete_job(self, job_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))

    def add_feedback(self, job_id: str, invite_code: str, rating: int, comment: str) -> None:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM feedback WHERE job_id = ? AND invite_code = ?",
                (job_id, invite_code),
            ).fetchone()
            if existing:
                raise ValueError("Feedback is already saved for this report.")
            conn.execute(
                """
                INSERT INTO feedback (job_id, invite_code, rating, comment, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (job_id, invite_code, rating, comment, _iso(_now())),
            )


def invite_codes() -> list[str]:
    return [part.strip() for part in os.environ.get("INVITE_CODES", "").split(",") if part.strip()]


def same_text(left: str, right: str) -> bool:
    if len(left) != len(right):
        return False
    return hmac.compare_digest(left, right)


def code_accepted(given: str) -> bool:
    given = (given or "").strip()
    allowed = invite_codes()
    if not given or not allowed:
        return False
    matched = False
    for code in allowed:
        if len(code) == len(given) and hmac.compare_digest(code, given):
            matched = True
    return matched


def public_error(exc: BaseException) -> str:
    text = str(exc).strip() or "The analysis failed."
    lowered = text.lower()
    if "api_key" in lowered or "twelvelabs_api_key" in lowered or "authorization" in lowered:
        return "The coaching service rejected the request."
    return text[:300]


def example_job() -> dict:
    payload = json.loads((ROOT / "sample_report.json").read_text())
    payload["example"] = True
    return payload


def _job_payload(row) -> dict:
    report = None
    raw = row["report_json"]
    if raw:
        report = json.loads(raw) if isinstance(raw, str) else raw
    return {
        "id": row["id"],
        "focus": row["focus"],
        "filename": row["original_name"],
        "status": row["status"],
        "stage": row["stage"],
        "error": row["error"],
        "report": report,
        "created_at": row["created_at"],
        "finished_at": row["finished_at"],
    }


def create_app(config: dict | None = None) -> Flask:
    config = dict(config or {})
    app = Flask(
        __name__,
        static_folder=str(ROOT / "static"),
        template_folder=str(ROOT / "templates"),
    )
    testing = bool(config.get("testing"))
    environment = config.get("environment", os.environ.get("APP_ENV", "development"))
    if environment == "production":
        missing = [name for name in REQUIRED_PRODUCTION if not os.environ.get(name)]
        if missing and not testing:
            raise RuntimeError("Missing production settings: " + ", ".join(missing))

    secret = config.get("secret") or os.environ.get("SESSION_SECRET")
    if not secret:
        if environment == "production" and not testing:
            raise RuntimeError("SESSION_SECRET is not set")
        secret = "dev-session-not-for-production"

    data_dir = Path(config.get("data_dir") or os.environ.get("COACHME_DATA_DIR") or ROOT / "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    refs_dir = config.get("refs_dir", os.environ.get("COACHME_REFS_DIR", "demo-videos/reference"))
    cache_path = str(config.get("cache_path") or data_dir / "reference_cache.json")
    upload_dir = Path(config.get("upload_dir") or data_dir / "uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)

    if "app_origin" in config:
        app_origin = config.get("app_origin") or ""
    else:
        app_origin = os.environ.get("APP_ORIGIN", "")
    app_origin = app_origin.rstrip("/")

    if "public_worker_url" in config:
        public_worker = config.get("public_worker_url") or ""
    else:
        public_worker = os.environ.get("PUBLIC_WORKER_URL", "")
    public_worker = public_worker.rstrip("/")

    supabase = config.get("supabase")
    store = config.get("store")
    if supabase is None and store is None and not testing:
        supabase_url = os.environ.get("SUPABASE_URL", "").strip()
        supabase_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if supabase_url and supabase_key:
            supabase = SupabaseStore(supabase_url, supabase_key)
            store = supabase
    if store is None:
        store = Store(str(data_dir / "beta.db"))

    same_site = "None" if app_origin else "Lax"
    secure_cookie = bool(app_origin) or environment == "production"
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_NAME="coachme_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE=same_site,
        SESSION_COOKIE_SECURE=secure_cookie,
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        MAX_CONTENT_LENGTH=int(config.get("max_bytes", MAX_BYTES)) + (1024 * 1024),
        JSON_SORT_KEYS=False,
    )
    app.config["STORE"] = store
    app.config["SUPABASE"] = supabase
    app.config["CACHE_BACKEND"] = SupabaseCache(supabase) if supabase is not None else None
    app.config["CACHE_PATH"] = cache_path
    app.config["REFS_DIR"] = refs_dir
    app.config["UPLOAD_DIR"] = str(upload_dir)
    app.config["MAX_BYTES"] = int(config.get("max_bytes", MAX_BYTES))
    app.config["PIPELINE"] = config.get("pipeline")
    app.config["CLIENT_FACTORY"] = config.get("client_factory")
    app.config["INLINE_JOBS"] = bool(config.get("inline_jobs", testing))
    app.config["INDEX_STATUS"] = {"status": "starting", "count": 0}
    app.config["ENVIRONMENT"] = environment
    app.config["APP_ORIGIN"] = app_origin
    app.config["PUBLIC_WORKER_URL"] = public_worker

    @app.before_request
    def cors_preflight():
        if request.method == "OPTIONS" and app.config["APP_ORIGIN"]:
            return app.response_class("", status=204)
        return None

    @app.after_request
    def cors_headers(response):
        allowed = app.config["APP_ORIGIN"]
        origin = request.headers.get("Origin")
        if allowed and origin == allowed:
            response.headers["Access-Control-Allow-Origin"] = allowed
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Vary"] = "Origin"
        return response

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="That clip is over 50 MB."), 413

    @app.get("/health")
    def health():
        status = app.config["INDEX_STATUS"]
        try:
            cache = _library_cache(app)
        except Exception:
            log.exception("Health could not read the reference library")
            return jsonify(
                status="ok",
                service="CoachMe Athlete Beta",
                references=0,
                index_status="error",
                ready=False,
                detail="The reference library could not be read. Run supabase/schema.sql and check the service role key.",
            )
        return jsonify(
            status="ok",
            service="CoachMe Athlete Beta",
            references=len(cache.get("references") or []),
            index_status=status.get("status"),
            ready=bool(cache.get("references")),
        )

    @app.get("/config.js")
    def config_script():
        body = "window.COACHME_WORKER=" + json.dumps(app.config["PUBLIC_WORKER_URL"]) + ";\n"
        response = app.response_class(body, mimetype="application/javascript")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return send_from_directory(app.template_folder, "index.html")

    @app.get("/api/example")
    def example():
        return jsonify(example_job())

    @app.get("/api/me")
    def me():
        code = session.get("invite")
        if not code or not code_accepted(code):
            return jsonify(authenticated=False, remaining=0)
        used = app.config["STORE"].analyses_today(code)
        return jsonify(authenticated=True, remaining=max(0, DAILY_LIMIT - used), limit=DAILY_LIMIT)

    @app.post("/api/invite")
    def accept_invite():
        payload = request.get_json(silent=True) or {}
        code = str(payload.get("code") or "").strip()
        if not code_accepted(code):
            return jsonify(error="That invite code is not on the list."), 401
        session.permanent = True
        session["invite"] = code
        used = app.config["STORE"].analyses_today(code)
        return jsonify(authenticated=True, remaining=max(0, DAILY_LIMIT - used), limit=DAILY_LIMIT)

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(authenticated=False)

    def require_invite():
        code = session.get("invite")
        if not code or not code_accepted(code):
            return None
        return code

    @app.post("/api/analyze")
    def analyze_upload():
        code = require_invite()
        if not code:
            return jsonify(error="Enter your invite code first."), 401
        focus = (request.form.get("focus") or "").strip().lower()
        if focus not in FOCUSES:
            return jsonify(error="Pick a focus: jab, guard, or footwork."), 400
        upload = request.files.get("clip")
        if upload is None or not upload.filename:
            return jsonify(error="Choose a clip to upload."), 400
        store = app.config["STORE"]
        if store.analyses_today(code) >= DAILY_LIMIT:
            return jsonify(error="This invite has used its 2 analyses for today."), 429

        filename = Path(upload.filename).name
        blob = upload.read()
        try:
            ext = validate_upload(filename, len(blob), app.config["MAX_BYTES"])
        except ClipRejected as exc:
            return jsonify(error=str(exc)), 400

        incoming = Path(app.config["UPLOAD_DIR"]) / f"incoming-{uuid.uuid4().hex}{ext}"
        incoming.write_bytes(blob)
        try:
            probe_duration(str(incoming))
        except ClipRejected as exc:
            incoming.unlink(missing_ok=True)
            return jsonify(error=str(exc)), 400

        cache = _library_cache(app)
        if not cache.get("references"):
            incoming.unlink(missing_ok=True)
            return jsonify(error="The boxing reference library is not indexed on this server yet."), 503

        job_id = store.create_job(code, focus, filename)
        destination = Path(app.config["UPLOAD_DIR"]) / f"{job_id}{ext}"
        incoming.rename(destination)
        remote_name = None
        supabase = app.config.get("SUPABASE")
        if supabase is not None:
            remote_name = f"{job_id}{ext}"
            content_type = "video/quicktime" if ext == ".mov" else "video/mp4"
            try:
                supabase.upload_object("uploads", remote_name, destination.read_bytes(), content_type)
            except Exception:
                log.exception("Could not store athlete clip for job %s", job_id)
                store.delete_job(job_id)
                destination.unlink(missing_ok=True)
                return jsonify(error="The clip could not be stored."), 502

        if app.config["INLINE_JOBS"]:
            _run_job(app, job_id, str(destination), remote_name)
        else:
            threading.Thread(
                target=_run_job,
                args=(app, job_id, str(destination), remote_name),
                daemon=True,
            ).start()
        row = store.get_job(job_id)
        return jsonify(_job_payload(row)), 202

    @app.get("/api/jobs/current")
    def current_job():
        code = require_invite()
        if not code:
            return jsonify(error="Enter your invite code first."), 401
        row = app.config["STORE"].latest_job(code)
        if row is None:
            return jsonify(job=None)
        return jsonify(job=_job_payload(row))

    @app.get("/api/jobs/<job_id>")
    def get_job(job_id: str):
        code = require_invite()
        if not code:
            return jsonify(error="Enter your invite code first."), 401
        row = app.config["STORE"].get_job(job_id)
        if row is None or not same_text(row["invite_code"], code):
            return jsonify(error="That report is not on this invite."), 404
        return jsonify(_job_payload(row))

    @app.post("/api/jobs/<job_id>/feedback")
    def save_feedback(job_id: str):
        code = require_invite()
        if not code:
            return jsonify(error="Enter your invite code first."), 401
        row = app.config["STORE"].get_job(job_id)
        if row is None or row["invite_code"] != code:
            return jsonify(error="That report is not on this invite."), 404
        if row["status"] != "done":
            return jsonify(error="The report is not ready for feedback yet."), 400
        payload = request.get_json(silent=True) or {}
        try:
            rating = int(payload.get("rating"))
        except (TypeError, ValueError):
            return jsonify(error="Pick a rating from 1 to 5."), 400
        if rating < 1 or rating > 5:
            return jsonify(error="Pick a rating from 1 to 5."), 400
        comment = str(payload.get("comment") or "").strip()
        if len(comment) > 2000:
            return jsonify(error="Keep the comment under 2000 characters."), 400
        try:
            app.config["STORE"].add_feedback(job_id, code, rating, comment)
        except ValueError as exc:
            return jsonify(error=str(exc)), 409
        return jsonify(saved=True)

    if config.get("index_on_startup", not testing):
        _start_index(app)

    return app


def _pipeline_for(app: Flask):
    pipeline = app.config["PIPELINE"]
    if pipeline is not None:
        return pipeline
    from beta import pipeline as real

    factory = app.config["CLIENT_FACTORY"] or real.make_client
    client = factory()

    class _Bound:
        def analyze(self, path, focus, on_stage=None):
            loaded = None
            backend = app.config.get("CACHE_BACKEND")
            if backend is not None:
                loaded = backend.load()
            return real.analyze(
                path,
                focus,
                app.config["CACHE_PATH"],
                client,
                on_stage=on_stage,
                cache=loaded,
            )

        def delete_remote(self, internal):
            real.delete_remote_video(client, internal)

    return _Bound()


def _library_cache(app: Flask) -> dict:
    backend = app.config.get("CACHE_BACKEND")
    if backend is not None:
        return backend.load()
    return load_cache(app.config["CACHE_PATH"])


def _run_job(app: Flask, job_id: str, path: str, remote_name: str | None = None) -> None:
    store = app.config["STORE"]
    internal = None
    pipeline = _pipeline_for(app)

    def on_stage(name: str) -> None:
        store.update_job(job_id, status="running", stage=name)

    try:
        on_stage("indexing")
        result = pipeline.analyze(path, store.get_job(job_id)["focus"], on_stage=on_stage)
        report = result["report"]
        original = store.get_job(job_id)["original_name"]
        report["athlete_filename"] = original or report.get("athlete_filename")
        report["label"] = "Your clip"
        internal = result.get("internal")
        store.update_job(
            job_id,
            status="done",
            stage="done",
            report_json=json.dumps(report),
            internal_json=None,
            error=None,
            finished_at=_iso(_now()),
        )
    except Exception as exc:
        log.exception("Job %s failed", job_id)
        store.update_job(
            job_id,
            status="error",
            stage="error",
            error=public_error(exc),
            finished_at=_iso(_now()),
        )
    finally:
        try:
            os_unlink(path)
        except OSError:
            log.exception("Could not delete local clip %s", path)
        supabase = app.config.get("SUPABASE")
        if supabase is not None and remote_name:
            try:
                supabase.delete_object("uploads", remote_name)
            except Exception:
                log.exception("Could not delete stored athlete clip for job %s", job_id)
        if internal:
            try:
                pipeline.delete_remote(internal)
            except Exception:
                log.exception("Could not delete remote athlete clip for job %s", job_id)


def os_unlink(path: str) -> None:
    Path(path).unlink(missing_ok=True)


def _start_index(app: Flask) -> None:
    if app.config.get("CACHE_BACKEND") is not None:
        threading.Thread(target=_index_remote_library, args=(app,), name="coachme-reference-index", daemon=True).start()
        return

    cache = load_cache(app.config["CACHE_PATH"])
    if cache.get("references"):
        app.config["INDEX_STATUS"] = {"status": "cached", "count": len(cache["references"])}
        return

    def run() -> None:
        from beta.pipeline import ensure_reference_index as index_library
        from beta.pipeline import make_client

        factory = app.config["CLIENT_FACTORY"] or make_client
        status = index_library(
            app.config["REFS_DIR"],
            app.config["CACHE_PATH"],
            client_factory=factory,
        )
        app.config["INDEX_STATUS"] = status
        log.info("Reference index %s", status)

    threading.Thread(target=run, name="coachme-reference-index", daemon=True).start()


def _index_remote_library(app: Flask) -> None:
    from beta.pipeline import file_sha256, index_references, list_reference_videos, make_client

    supabase = app.config["SUPABASE"]
    backend = app.config["CACHE_BACKEND"]
    dest = Path(app.config["REFS_DIR"])
    try:
        supabase.materialize_references(dest)
        cache = backend.load()
    except Exception as exc:
        log.exception("Reference library sync failed")
        app.config["INDEX_STATUS"] = {"status": "error", "reason": str(exc), "count": 0}
        return

    videos = list_reference_videos(dest)
    known = {item.get("sha256") for item in cache.get("references") or []}
    pending = [path for path in videos if file_sha256(path) not in known]
    if not cache.get("references") and not videos:
        app.config["INDEX_STATUS"] = {"status": "skipped", "reason": "no reference videos", "count": 0}
        return
    if not pending:
        app.config["INDEX_STATUS"] = {"status": "cached", "count": len(cache.get("references") or [])}
        return

    factory = app.config["CLIENT_FACTORY"] or make_client
    try:
        client = factory()
        updated = index_references(dest, app.config["CACHE_PATH"], client, cache_backend=backend)
    except Exception as exc:
        log.exception("Reference index failed")
        app.config["INDEX_STATUS"] = {"status": "error", "reason": str(exc), "count": 0}
        return
    app.config["INDEX_STATUS"] = {
        "status": "indexed",
        "count": len(updated.get("references") or []),
        "errors": updated.get("errors") or [],
    }


def feedback_count(store: Store, job_id: str) -> int:
    with store._lock, store._connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM feedback WHERE job_id = ?", (job_id,)).fetchone()
    return int(row["n"])
