"""Reject an athlete clip before it is sent to Twelve Labs."""

from __future__ import annotations

import os
import subprocess

MAX_BYTES = 50 * 1024 * 1024
MAX_SECONDS = 20.0
ALLOWED_EXTENSIONS = {".mp4", ".mov"}


class ClipRejected(ValueError):
    pass


def extension_of(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower()


def validate_upload(filename: str, size: int, max_bytes: int = MAX_BYTES) -> str:
    ext = extension_of(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise ClipRejected("Upload an mp4 or mov clip.")
    if size <= 0:
        raise ClipRejected("That clip is empty.")
    if size > max_bytes:
        raise ClipRejected("That clip is over 50 MB.")
    return ext


def probe_duration(path: str) -> float:
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        raise ClipRejected("That file is not a readable video.") from exc
    if result.returncode != 0:
        raise ClipRejected("That file is not a readable video.")
    text = result.stdout.decode().strip()
    try:
        duration = float(text)
    except ValueError as exc:
        raise ClipRejected("That file is not a readable video.") from exc
    if duration <= 0:
        raise ClipRejected("That file is not a readable video.")
    if duration > MAX_SECONDS:
        raise ClipRejected("Clips must be 20 seconds or shorter.")
    return duration
