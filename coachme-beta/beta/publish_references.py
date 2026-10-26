"""Upload local reference clips, and an existing vector cache, to Supabase.

    SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set. Clips are read from
    COACHME_REFS_DIR. When COACHME_DATA_DIR already has reference_cache.json,
    those vectors are copied too so the worker can skip a second Twelve Labs index.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from beta.pipeline import load_cache
from beta.supabase_store import SupabaseStore


def main() -> None:
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
    refs_dir = os.environ.get("COACHME_REFS_DIR", os.path.join("demo-videos", "reference"))
    data_dir = os.environ.get("COACHME_DATA_DIR", os.path.join("beta", "data"))
    store = SupabaseStore(url, key)
    uploaded = store.publish_reference_files(refs_dir)
    cache_path = Path(data_dir) / "reference_cache.json"
    cached = 0
    if cache_path.is_file():
        cache = load_cache(cache_path)
        store.save_reference_cache(cache)
        cached = len(cache.get("references") or [])
    print(json.dumps({"uploaded": uploaded, "cached_vectors": cached}))


if __name__ == "__main__":
    main()
