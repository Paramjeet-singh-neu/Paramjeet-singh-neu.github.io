import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


class FrontendTests(unittest.TestCase):
    def test_vercel_page_matches_the_worker_page(self):
        pairs = [
            (ROOT / "beta" / "templates" / "index.html", FRONTEND / "index.html"),
            (ROOT / "beta" / "static" / "beta.js", FRONTEND / "static" / "beta.js"),
            (ROOT / "beta" / "static" / "beta.css", FRONTEND / "static" / "beta.css"),
        ]
        for source, copy in pairs:
            self.assertEqual(source.read_bytes(), copy.read_bytes(), copy)

    def test_vercel_config_points_the_browser_at_the_worker(self):
        vercel = json.loads((FRONTEND / "vercel.json").read_text())
        self.assertEqual(vercel["rewrites"][0]["source"], "/config.js")
        self.assertEqual(vercel["rewrites"][0]["destination"], "/api/config")
        source = (FRONTEND / "api" / "config.js").read_text()
        self.assertIn("WORKER_URL", source)
        self.assertNotIn("TWELVELABS_API_KEY", source)
        self.assertNotIn("SERVICE_ROLE", source)

    def test_browser_files_do_not_carry_server_secrets(self):
        blob = "\n".join(
            path.read_text()
            for path in [
                ROOT / "beta" / "static" / "beta.js",
                ROOT / "beta" / "templates" / "index.html",
                FRONTEND / "index.html",
                FRONTEND / "static" / "beta.js",
                FRONTEND / "api" / "config.js",
            ]
        )
        lowered = blob.lower()
        self.assertNotIn("twelvelabs_api_key", lowered)
        self.assertNotIn("service_role", lowered)
        self.assertNotIn("tlk_", lowered)


if __name__ == "__main__":
    unittest.main()
