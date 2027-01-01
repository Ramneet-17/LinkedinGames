import re
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend import main as server
from scripts.desk import create_static_app
from scripts.build_frontend import FRONTEND, build_pages, compile_profile
from tests.local_client import local_client


@unittest.skipUnless(
    shutil.which("npm") and (FRONTEND / "node_modules/vite/bin/vite.js").is_file(),
    "Run npm ci in frontend first",
)
class ProfileTests(unittest.TestCase):
    def check_assets(self, client, *, local):
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.text
        self.assertNotIn("{{", html)
        paths = re.findall(r'(?:src|href)="(\./assets/[^"]+)"', html)
        self.assertEqual({Path(path).suffix for path in paths}, {".js", ".css", ".svg"})
        for path in paths:
            asset = client.get(path)
            self.assertEqual(asset.status_code, 200, path)
            self.assertGreater(len(asset.content), 50)
            if local:
                self.assertIn("no-store", asset.headers["cache-control"])
            if path.endswith(".js"):
                self.assertEqual("/api/" in asset.text, local)
                self.assertEqual("./data/index.json" in asset.text, not local)
        return html

    def test_static_excludes_editor_and_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "pages"
            (root / "history").mkdir()
            (root / "index.json").write_text("{}")
            (root / "history/2027-01-01.json").write_text("{}")
            build_pages(root, output)
            client = TestClient(create_static_app(output))
            self.assertEqual(client.post("/api/solve/queens", json={}).status_code, 405)
            html = self.check_assets(client, local=False)
            for token in ("textarea", "ws-toggle-input-btn", "fetch-all-btn", "clear-cache-btn", "/docs"):
                self.assertNotIn(token, html)
            for path in ("/local.js", "/api/games", "/api/solve/queens", "/src/profiles/local/main.ts"):
                self.assertEqual(client.get(path).status_code, 404)
            for path in ("/robots.txt", "/sitemap.xml", "/data/index.json", "/data/history/2027-01-01.json"):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertTrue((output / ".nojekyll").exists())
            self.assertTrue(list(output.glob("google*.html")))

    def test_local_includes_editor_and_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "local"
            compile_profile("local", output)
            client = local_client(server.create_app(static_dir=output))
            html = self.check_assets(client, local=True)
            self.assertIn("textarea", html)
            self.assertNotIn('type="file"', html)
            for path in ("/snapshot.js", "/data/index.json", "/src/profiles/local/main.ts"):
                self.assertEqual(client.get(path).status_code, 404)
            sample = client.get("/api/sample/queens").json()["input"]
            self.assertTrue(client.post("/api/solve/queens", json={"input": sample}).json()["ok"])
