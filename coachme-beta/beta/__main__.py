"""Index the shared boxing library once: `python -m beta`."""

import json
import os

from beta.pipeline import ensure_reference_index

DATA_DIR = os.environ.get("COACHME_DATA_DIR", os.path.join("beta", "data"))
CACHE = os.path.join(DATA_DIR, "reference_cache.json")
REFS = os.environ.get("COACHME_REFS_DIR", os.path.join("demo-videos", "reference"))


def main() -> None:
    status = ensure_reference_index(REFS, CACHE)
    print(json.dumps(status))


if __name__ == "__main__":
    main()
