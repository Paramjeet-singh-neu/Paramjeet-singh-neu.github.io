"""Jobs, feedback, and the reference library in Supabase.

The worker uses the service-role key over PostgREST and the Storage API.
The anon key is never used. urllib keeps this off the supabase package.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from beta.pipeline import REFERENCE_EXTENSIONS, SPORT

log = logging.getLogger("coachme.beta")

_JOB_FIELDS = {
    "status",
    "stage",
    "error",
    "report_json",
    "finished_at",
    "focus",
    "original_name",
    "invite_code",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat()


def _encode_body(body):
    if body is None:
        return None
    if isinstance(body, bytes):
        return body
    return json.dumps(body).encode("utf-8")


def urllib_transport(method: str, url: str, headers: dict, body=None, raw: bool = False):
    request = urllib.request.Request(url, data=_encode_body(body), headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            status = response.status
            payload = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        payload = exc.read()
    if raw:
        return status, payload
    if not payload:
        return status, None
    text = payload.decode("utf-8", "replace")
    try:
        return status, json.loads(text)
    except json.JSONDecodeError:
        return status, None


class SupabaseCache:
    """load/save surface used by index_references."""

    def __init__(self, store: "SupabaseStore"):
        self.store = store

    def load(self) -> dict:
        return self.store.load_reference_cache()

    def save(self, cache: dict) -> None:
        self.store.save_reference_cache(cache)


class SupabaseStore:
    def __init__(self, url: str, service_role_key: str, transport=None):
        self.url = url.rstrip("/")
        self.key = service_role_key
        self.transport = transport or urllib_transport

    def _headers(self, content_type: str | None = "application/json", extra: dict | None = None) -> dict:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
        }
        if content_type:
            headers["Content-Type"] = content_type
        if extra:
            headers.update(extra)
        return headers

    def _check(self, status: int, table: str, method: str) -> None:
        if status < 400:
            return
        raise RuntimeError(f"Supabase {table} {method} failed ({status})")

    def _rest(self, method: str, table: str, query: str = "", body=None, prefer: str | None = None):
        url = f"{self.url}/rest/v1/{table}"
        if query:
            url = f"{url}?{query}"
        extra = {"Prefer": prefer} if prefer else None
        status, payload = self.transport(method, url, self._headers(extra=extra), body)
        if status == 409:
            raise ValueError("Feedback is already saved for this report.")
        self._check(status, table, method)
        return payload

    def analyses_today(self, invite_code: str, moment: datetime | None = None) -> int:
        moment = moment or _now()
        start = moment.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        query = "&".join(
            [
                _eq("invite_code", invite_code),
                _gte("created_at", _iso(start)),
                "select=id",
            ]
        )
        rows = self._rest("GET", "jobs", query) or []
        return len(rows)

    def create_job(self, invite_code: str, focus: str, original_name: str) -> str:
        job_id = uuid.uuid4().hex
        self._rest(
            "POST",
            "jobs",
            body={
                "id": job_id,
                "invite_code": invite_code,
                "focus": focus,
                "original_name": original_name,
                "status": "queued",
                "stage": "queued",
                "created_at": _iso(_now()),
            },
            prefer="return=minimal",
        )
        return job_id

    def update_job(self, job_id: str, **fields) -> None:
        body = {key: value for key, value in fields.items() if key in _JOB_FIELDS}
        if "report_json" in body and isinstance(body["report_json"], str):
            body["report_json"] = json.loads(body["report_json"])
        if not body:
            return
        self._rest("PATCH", "jobs", _eq("id", job_id), body, prefer="return=minimal")

    def get_job(self, job_id: str):
        rows = self._rest("GET", "jobs", f"{_eq('id', job_id)}&select=*") or []
        return rows[0] if rows else None

    def latest_job(self, invite_code: str):
        query = "&".join(
            [
                _eq("invite_code", invite_code),
                "order=created_at.desc",
                "limit=1",
                "select=*",
            ]
        )
        rows = self._rest("GET", "jobs", query) or []
        return rows[0] if rows else None

    def delete_job(self, job_id: str) -> None:
        self._rest("DELETE", "jobs", _eq("id", job_id), prefer="return=minimal")

    def add_feedback(self, job_id: str, invite_code: str, rating: int, comment: str) -> None:
        self._rest(
            "POST",
            "feedback",
            body={
                "job_id": job_id,
                "invite_code": invite_code,
                "rating": rating,
                "comment": comment,
                "created_at": _iso(_now()),
            },
            prefer="return=minimal",
        )

    def load_reference_cache(self) -> dict:
        rows = self._rest(
            "GET",
            "reference_embeddings",
            "select=sha256,filename,size,tl_video_id,index_id,embedding",
        ) or []
        index_id = next((row.get("index_id") for row in rows if row.get("index_id")), None)
        references = [
            {
                "filename": row.get("filename"),
                "sha256": row.get("sha256"),
                "size": row.get("size"),
                "tl_video_id": row.get("tl_video_id"),
                "embedding": row.get("embedding"),
            }
            for row in rows
            if row.get("sha256") and row.get("embedding")
        ]
        return {"sport": SPORT, "index_id": index_id, "references": references}

    def save_reference_cache(self, cache: dict) -> None:
        rows = []
        kept = []
        for item in cache.get("references") or []:
            digest = item.get("sha256")
            embedding = item.get("embedding")
            if not digest or not embedding:
                continue
            kept.append(digest)
            rows.append(
                {
                    "sha256": digest,
                    "filename": item.get("filename"),
                    "size": item.get("size"),
                    "tl_video_id": item.get("tl_video_id"),
                    "index_id": cache.get("index_id"),
                    "embedding": embedding,
                }
            )
        if rows:
            self._rest(
                "POST",
                "reference_embeddings",
                body=rows,
                prefer="resolution=merge-duplicates,return=minimal",
            )
            query = "sha256=not.in.(" + ",".join(kept) + ")"
        else:
            query = "sha256=not.is.null"
        self._rest("DELETE", "reference_embeddings", query, prefer="return=minimal")

    def upload_object(self, bucket: str, name: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        status, _payload = self.transport(
            "POST",
            self._object_url(bucket, name),
            self._headers(content_type, {"x-upsert": "true"}),
            data,
        )
        self._check(status, bucket, "upload")

    def delete_object(self, bucket: str, name: str) -> None:
        status, _payload = self.transport(
            "DELETE",
            self._object_url(bucket, name),
            self._headers(None),
        )
        if status == 404:
            return
        self._check(status, bucket, "delete")

    def list_objects(self, bucket: str) -> list:
        status, payload = self.transport(
            "POST",
            f"{self.url}/storage/v1/object/list/{quote(bucket, safe='')}",
            self._headers(),
            {"prefix": "", "limit": 1000, "offset": 0},
        )
        self._check(status, bucket, "list")
        return payload or []

    def download_object(self, bucket: str, name: str) -> bytes:
        status, payload = self.transport(
            "GET",
            self._object_url(bucket, name),
            self._headers(None),
            raw=True,
        )
        self._check(status, bucket, "download")
        if isinstance(payload, bytes):
            return payload
        return b""

    def publish_reference_files(self, refs_dir) -> list[str]:
        """Upload local reference clips into the private references bucket."""
        from beta.pipeline import list_reference_videos

        uploaded = []
        for path in list_reference_videos(refs_dir):
            file = Path(path)
            content_type = "video/quicktime" if file.suffix.lower() == ".mov" else "video/mp4"
            self.upload_object("references", file.name, file.read_bytes(), content_type)
            uploaded.append(file.name)
        return uploaded

    def materialize_references(self, dest) -> int:
        root = Path(dest)
        root.mkdir(parents=True, exist_ok=True)
        written = 0
        for item in self.list_objects("references"):
            name = str(item.get("name") or "")
            if not name or item.get("id") is None:
                continue
            if Path(name).suffix.lower() not in REFERENCE_EXTENSIONS:
                continue
            target = (root / name).resolve()
            if not target.is_relative_to(root.resolve()):
                log.warning("Skipping reference name outside the library folder")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.download_object("references", name))
            written += 1
        return written

    def _object_url(self, bucket: str, name: str) -> str:
        return f"{self.url}/storage/v1/object/{quote(bucket, safe='')}/{quote(name, safe='/')}"


def _eq(column: str, value: str) -> str:
    return f"{column}=eq.{quote(str(value), safe='')}"


def _gte(column: str, value: str) -> str:
    return f"{column}=gte.{quote(str(value), safe='')}"
