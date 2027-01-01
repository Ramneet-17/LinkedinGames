import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.staticfiles import StaticFiles

from backend import main as server
from scripts import build_static


class ProfileTests(unittest.TestCase):
    def test_static_excludes_editor_and_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "pages"
            (root / "history").mkdir()
            (root / "index.json").write_text("{}")
            (root / "history/2027-01-01.json").write_text("{}")
            build_static.build(root, output)
            app = Starlette()
            app.mount("/", StaticFiles(directory=output, html=True))
            client = TestClient(app)
            html = client.get("/").text
            self.assertIn("./snapshot.js", html)
            for token in ("textarea", "ws-toggle-input-btn", "fetch-all-btn", "clear-cache-btn", "/docs"):
                self.assertNotIn(token, html)
            for path in ("/local.js", "/api/games", "/api/solve/queens"):
                self.assertEqual(client.get(path).status_code, 404)
            for path in ("/snapshot.js", "/data/index.json", "/data/history/2027-01-01.json"):
                self.assertEqual(client.get(path).status_code, 200)
            for script in output.rglob("*.js"):
                self.assertNotIn("/api/", script.read_text(), script.name)

    def test_local_includes_editor_and_api(self):
        client = TestClient(server.create_app())
        html = client.get("/").text
        self.assertIn("./local.js", html)
        self.assertIn("textarea", html)
        self.assertEqual(client.get("/local.js").status_code, 200)
        self.assertEqual(client.get("/snapshot.js").status_code, 404)
        sample = client.get("/api/sample/queens").json()["input"]
        self.assertTrue(client.post("/api/solve/queens", json={"input": sample}).json()["ok"])
