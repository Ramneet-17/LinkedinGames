import json
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from fastapi.testclient import TestClient

import server


class _FakeResponse:
    def __init__(self, body: str, status: int = 200):
        self._body = body.encode("utf-8")
        self.status = status

    def read(self, _limit: int = -1) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class TestWebServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def fake_fetcher(game_id: str):
            return {
                "ok": False,
                "status": "requires_browser",
                "game": game_id,
                "url": server.GAMES[game_id]["url"],
                "message": "Fake: LinkedIn requires JS/browser.",
            }

        cls.client = TestClient(server.create_app(fetcher=fake_fetcher))

    def test_health_and_openapi_docs(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res.headers.get("cache-control", ""))
        self.assertEqual(res.json()["ok"], True)
        self.assertEqual(res.json()["storage"], "ram_only")
        self.assertEqual(res.json()["games"], 7)
        self.assertEqual(res.json()["total_games"], 9)

        docs = self.client.get("/openapi.json")
        self.assertEqual(docs.status_code, 200)
        self.assertIn("/api/solve/{game_id}", docs.json()["paths"])
        self.assertIn("/api/cache", docs.json()["paths"])

    def test_games_list_and_no_store_headers(self):
        res = self.client.get("/api/games")
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res.headers.get("cache-control", ""))
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["storage"], "ram_only")
        ids = [g["id"] for g in data["games"]]
        self.assertEqual(
            ids,
            [
                "queens",
                "zip",
                "mini-sudoku",
                "patches",
                "wend",
                "sumbreak",
                "tango",
                "pinpoint",
                "crossclimb",
            ],
        )
        coming_soon = [g["id"] for g in data["games"] if g.get("coming_soon")]
        self.assertEqual(coming_soon, ["pinpoint", "crossclimb"])

    def test_server_ram_cache_lifecycle_and_force_refetch(self):
        calls = {"count": 0}

        def counting_fetcher(game_id: str):
            calls["count"] += 1
            return {
                "ok": True,
                "source": "linkedin_live",
                "game": game_id,
                "url": server.GAMES[game_id]["url"],
                "puzzle_text": "AA\nBB",
                "result": {"game": game_id, "verified": True, "elapsed_ms": calls["count"]},
            }

        c = TestClient(server.create_app(fetcher=counting_fetcher))
        self.assertEqual(c.get("/api/cache").json()["entries"], {})
        self.assertEqual(c.get("/api/cache").json()["cache_bytes"], 0)

        # First fetch invokes fetcher and stores in RAM
        r1 = c.post("/api/fetch-and-solve/queens", json={})
        self.assertTrue(r1.json()["ok"])
        self.assertGreater(r1.json()["cache_bytes"], 0)
        self.assertEqual(calls["count"], 1)
        self.assertIn("queens", c.get("/api/cache").json()["entries"])

        # Second fetch without force reuses RAM cache
        r2 = c.post("/api/fetch-and-solve/queens", json={})
        self.assertTrue(r2.json().get("cached"))
        self.assertEqual(calls["count"], 1)

        # Force refetch bypasses cache and updates RAM
        r3 = c.post("/api/fetch-and-solve/queens?force=true", json={})
        self.assertTrue(r3.json()["ok"])
        self.assertEqual(calls["count"], 2)
        self.assertEqual(c.get("/api/cache").json()["entries"]["queens"]["result"]["elapsed_ms"], 2)

        # Clear endpoints flush RAM completely
        clr = c.delete("/api/cache")
        self.assertEqual(clr.status_code, 200)
        self.assertEqual(clr.json()["cleared"], 1)
        self.assertEqual(clr.json()["cache_bytes"], 0)
        self.assertEqual(c.get("/api/cache").json()["entries"], {})

        # Also support POST /api/cache/clear (for sendBeacon on hard refresh)
        c.post("/api/fetch-and-solve/queens", json={})
        self.assertEqual(calls["count"], 3)
        self.assertEqual(c.post("/api/cache/clear").json()["cleared"], 1)
        self.assertEqual(c.get("/api/cache").json()["entries"], {})

    def test_static_assets_served_no_store(self):
        routes = (
            "/",
            "/styles.css",
            "/favicon.svg",
            "/app.js",
            "/shared.js",
            "/calendar.js",
            "/renderers/queens.js",
            "/renderers/zip.js",
            "/renderers/mini_sudoku.js",
            "/renderers/patches.js",
            "/renderers/wend.js",
            "/renderers/sumbreak.js",
            "/renderers/tango.js",
        )
        for route in routes:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Failed route {route}")
            self.assertIn("no-store", res.headers.get("cache-control", ""))
            self.assertTrue(len(res.text) > 50)
        self.assertEqual(self.client.get("/renderers/..%2F..%2Fserver.py").status_code, 404)
        self.assertEqual(self.client.get("/renderers/missing.js").status_code, 404)

    def test_no_storage_apis_in_frontend(self):
        static_dir = Path(__file__).resolve().parent / "static"
        js_files = sorted(static_dir.rglob("*.js"))
        self.assertGreaterEqual(len(js_files), 8)
        for js_path in js_files:
            js = js_path.read_text(encoding="utf-8")
            code_lines = [
                line
                for line in js.splitlines()
                if not line.strip().startswith(("*", "/*", "//"))
            ]
            code = "\n".join(code_lines)
            for forbidden in ("localStorage", "sessionStorage", "document.cookie", "indexedDB"):
                self.assertNotIn(forbidden, code, f"{forbidden} found in {js_path.name}")

    def test_solve_all_playable_samples_verified(self):
        for gid in server.PLAYABLE_GAME_ORDER:
            res = self.client.post(f"/api/solve/{gid}", json={"sample": True})
            self.assertEqual(res.status_code, 200, f"Failed for {gid}: {res.text}")
            self.assertIn("no-store", res.headers.get("cache-control", ""))
            data = res.json()
            self.assertTrue(data["ok"])
            self.assertEqual(data["source"], "sample")
            self.assertTrue(data["result"]["verified"], f"Unverified solution for {gid}")
            if gid == "mini-sudoku":
                empties = sum(1 for row in data["result"]["puzzle"] for v in row if v == 0)
                self.assertEqual(len(data["result"]["steps"]), empties)
                self.assertTrue(all(step.get("reason") for step in data["result"]["steps"]))
            if gid == "queens":
                self.assertEqual(len(data["result"]["steps"]), data["result"]["size"])
                self.assertTrue(all(step.get("reason") for step in data["result"]["steps"]))
            if gid == "tango":
                empties = sum(1 for row in data["result"]["puzzle"] for v in row if v == ".")
                self.assertEqual(len(data["result"]["steps"]), empties)
                self.assertTrue(all(step.get("reason") for step in data["result"]["steps"]))

    def test_coming_soon_games_guarded(self):
        self.assertEqual(self.client.get("/api/sample/pinpoint").status_code, 501)
        self.assertEqual(
            self.client.post("/api/solve/crossclimb", json={"sample": True}).status_code, 501
        )
        self.assertEqual(
            self.client.post(
                "/api/ocr/pinpoint", json={"image": "data:image/png;base64,iVBORw0KGgo="}
            ).status_code,
            501,
        )
        res = self.client.post("/api/fetch-and-solve/pinpoint", json={})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["ok"])
        self.assertEqual(res.json()["status"], "coming_soon")

    def test_solve_custom_input_and_invalid_input(self):
        res = self.client.post(
            "/api/solve/queens", json={"input": "AAABB\nACBBB\nCCDBB\nCDDEE\nDDDEE"}
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["source"], "custom")
        self.assertTrue(res.json()["result"]["verified"])

        bad = self.client.post("/api/solve/queens", json={"input": "AA\nBBB"})
        self.assertEqual(bad.status_code, 400)
        self.assertFalse(bad.json()["ok"])

        empty = self.client.post("/api/solve/zip", json={"input": "   "})
        self.assertEqual(empty.status_code, 400)
        self.assertFalse(empty.json()["ok"])

    def test_sample_endpoint_returns_text(self):
        res = self.client.get("/api/sample/queens")
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res.headers.get("cache-control", ""))
        self.assertTrue(res.json()["ok"])
        self.assertIn("B", res.json()["input"])

    def test_fetch_and_solve_honest_fallback(self):
        res = self.client.post("/api/fetch-and-solve/queens", json={})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["ok"])
        self.assertEqual(res.json()["status"], "requires_browser")

    def test_fetch_classifier_handles_authwall_and_captcha(self):
        res_auth = server.classify_linkedin_html("<html>Please Sign in to LinkedIn</html>")
        self.assertEqual(res_auth["status"], "requires_browser")

        res_cap = server.classify_linkedin_html("<html>Security verification CAPTCHA</html>")
        self.assertEqual(res_cap["status"], "blocked")

        res_spa = server.classify_linkedin_html('<html><script src="app.js"></script></html>')
        self.assertEqual(res_spa["status"], "requires_browser")

        res_recaptcha_cfg = server.classify_linkedin_html(
            '<html><head><title>Queens | LinkedIn</title></head>'
            '<script>window.__como_rehydration__ = ["recaptchaV3Config:{recaptchaV3SiteKey:abc}"]</script>'
            "</html>"
        )
        self.assertEqual(res_recaptcha_cfg["status"], "requires_browser")

        res_iframe = server.classify_linkedin_html(
            '<html><div class="game-launch-page__iframe-container"></div></html>'
        )
        self.assertEqual(res_iframe["status"], "requires_browser")

    def test_fetch_linkedin_puzzle_handles_http_errors(self):
        def fake_403(_req, timeout=8.0):
            raise urllib.error.HTTPError(
                "https://www.linkedin.com/games/tango", 403, "Forbidden", {}, None
            )

        server.GAMES["_tmp_http"] = {
            "id": "_tmp_http",
            "name": "Tmp",
            "url": "https://www.linkedin.com/games/tango",
        }
        try:
            res = server.fetch_linkedin_puzzle("_tmp_http", opener=fake_403)
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "blocked")

            def fake_ok(_req, timeout=8.0):
                return _FakeResponse('<html><script src="bundle.js"></script></html>')

            res2 = server.fetch_linkedin_puzzle("_tmp_http", opener=fake_ok)
            self.assertFalse(res2["ok"])
            self.assertEqual(res2["status"], "requires_browser")
        finally:
            server.GAMES.pop("_tmp_http", None)

    def test_fetch_sends_no_credentials_or_cookies(self):
        captured = {}

        def capture_opener(req, timeout=8.0):
            captured["headers"] = {k.lower(): v for k, v in req.header_items()}
            return _FakeResponse('<html><script src="bundle.js"></script></html>')

        server.GAMES["_tmp_cred"] = {
            "id": "_tmp_cred",
            "name": "Tmp",
            "url": "https://www.linkedin.com/games/tango",
        }
        try:
            server.fetch_linkedin_puzzle("_tmp_cred", opener=capture_opener)
        finally:
            server.GAMES.pop("_tmp_cred", None)
        headers = captured["headers"]
        for forbidden in ("cookie", "authorization", "proxy-authorization"):
            self.assertNotIn(forbidden, headers)
        self.assertEqual(headers.get("cache-control"), "no-store")
        self.assertEqual(headers.get("pragma"), "no-cache")

        opener = urllib.request.build_opener()
        self.assertFalse(
            any(isinstance(h, urllib.request.HTTPCookieProcessor) for h in opener.handlers)
        )

    def test_sdui_patches_wend_sumbreak_converters_and_live_fetch(self):
        patches_payload = {
            "total": 49,
            "style": "--g1zlpo: 7; --g1zlpp: 7;",
            "clues": [
                {"idx": 12, "shape": "PatchesShapeConstraint_UNKNOWN", "text": "14", "aria": ""},
                {"idx": 15, "shape": "PatchesShapeConstraint_HORIZONTAL_RECT", "text": "", "aria": ""},
                {"idx": 18, "shape": "PatchesShapeConstraint_SQUARE", "text": "", "aria": ""},
                {"idx": 21, "shape": "PatchesShapeConstraint_UNKNOWN", "text": "2", "aria": ""},
                {"idx": 27, "shape": "PatchesShapeConstraint_VERTICAL_RECT", "text": "", "aria": ""},
                {"idx": 30, "shape": "PatchesShapeConstraint_UNKNOWN", "text": "3", "aria": ""},
                {"idx": 33, "shape": "PatchesShapeConstraint_UNKNOWN", "text": "12", "aria": ""},
                {"idx": 36, "shape": "PatchesShapeConstraint_HORIZONTAL_RECT", "text": "", "aria": ""},
            ],
        }
        p_res = server.fetch_linkedin_puzzle("patches", sdui_fetcher=lambda _g: patches_payload)
        self.assertTrue(p_res["ok"], p_res)
        self.assertEqual(p_res["source"], "linkedin_live")
        self.assertTrue(p_res["result"]["verified"])
        self.assertTrue(p_res["result"]["unique"])

        wend_letters = "#NEW##" "#YEAR#" "PMDEIP" "HMOSLP" "#RUSE#" "#ONE##"
        wend_payload = {
            "total": 36,
            "style": "--g1zlpo: 6; --g1zlpp: 6;",
            "items": [
                {"idx": i, "text": "" if ch == "#" else ch}
                for i, ch in enumerate(wend_letters)
            ],
            "lengths": [5, 6, 7, 8],
        }
        w_res = server.fetch_linkedin_puzzle("wend", sdui_fetcher=lambda _g: wend_payload)
        self.assertTrue(w_res["ok"], w_res)
        self.assertEqual(w_res["source"], "linkedin_live")
        self.assertTrue(w_res["result"]["verified"])
        self.assertTrue(w_res["result"]["unique"])

        sb_payload = {
            "items": [
                {"text": "2", "x": 100, "y": 100},
                {"text": "2", "x": 200, "y": 100},
                {"text": "4", "x": 100, "y": 200},
                {"text": "×2", "x": 200, "y": 200},
            ]
        }
        s_res = server.fetch_linkedin_puzzle("sumbreak", sdui_fetcher=lambda _g: sb_payload)
        self.assertTrue(s_res["ok"], s_res)
        self.assertEqual(s_res["source"], "linkedin_live")
        self.assertEqual(s_res["result"]["final_value"], 16)
        self.assertTrue(s_res["result"]["verified"])

    def test_parse_queens_dom_and_live_fetch(self):
        colors_5x5 = [
            0, 0, 0, 1, 1,
            0, 2, 1, 1, 1,
            2, 2, 3, 1, 1,
            2, 3, 3, 4, 4,
            3, 3, 3, 4, 4,
        ]
        divs = "\n".join(
            f'<div class="queens-cell-with-border cell-color-{cid}" data-cell-idx="{i}"></div>'
            for i, cid in enumerate(colors_5x5)
        )
        dom = f'<html><div style="--rows: 5; --cols: 5">{divs}</div></html>'
        res = server.fetch_linkedin_puzzle("queens", dom_fetcher=lambda _url: dom)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["source"], "linkedin_live")
        self.assertTrue(res["result"]["verified"])
        self.assertEqual(res["result"]["size"], 5)

    def test_parse_zip_dom_with_walls(self):
        cells = []
        for idx in range(4):
            content = ""
            extra = ""
            if idx == 0:
                content = '<div class="trail-cell-content">1</div>'
                extra = " trail-cell-wall--right"
            elif idx == 1:
                content = '<div class="trail-cell-content">2</div>'
            cells.append(
                f'<div class="trail-cell{extra}" data-cell-idx="{idx}">{content}</div>'
            )
        dom = f'<div class="trail-grid" style="--rows: 2; --cols: 2;">{"".join(cells)}</div>'
        parsed = json.loads(server.parse_zip_dom(dom))
        self.assertEqual(parsed["rows"], 2)
        self.assertEqual(parsed["cols"], 2)
        self.assertEqual(parsed["numbers"], {"1": [0, 0], "2": [0, 1]})
        self.assertEqual(parsed["walls"], [[[0, 0], [0, 1]]])

        res = server.fetch_linkedin_puzzle("zip", dom_fetcher=lambda _url: dom)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["source"], "linkedin_live")
        self.assertTrue(res["result"]["verified"])

    def test_parse_mini_sudoku_dom_and_live_fetch(self):
        clues = [
            0, 0, 1, 0, 3, 0,
            4, 0, 2, 0, 1, 0,
            1, 0, 0, 0, 0, 0,
            0, 0, 0, 0, 0, 1,
            0, 1, 0, 3, 0, 4,
            0, 6, 0, 1, 0, 0,
        ]
        cells = [
            f'<div class="sudoku-cell" data-cell-idx="{i}">'
            f'<div class="sudoku-cell-content">{v if v else ""}</div></div>'
            for i, v in enumerate(clues)
        ]
        dom = f'<div class="sudoku-grid">{"".join(cells)}</div>'
        res = server.fetch_linkedin_puzzle("mini-sudoku", dom_fetcher=lambda _url: dom)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["source"], "linkedin_live")
        self.assertTrue(res["result"]["verified"])
        self.assertTrue(res["result"]["unique"])

    def test_parse_tango_dom_and_live_fetch(self):
        board = [
            "SSM...",
            "SMM...",
            "M.....",
            "M.....",
            "......",
            "......",
        ]
        # Real unique 6x6 board edges (down edges)
        down_edges = {
            (2, 5): "Cross",
            (4, 3): "Cross",
            (4, 4): "Cross",
            (4, 5): "Equal",
        }
        cells = []
        for r in range(6):
            for c in range(6):
                idx = r * 6 + c
                ch = board[r][c]
                label = "Sun" if ch == "S" else ("Moon" if ch == "M" else "Empty")
                edge_html = ""
                if (r, c) in down_edges:
                    edge_html += (
                        f'<div class="lotka-cell-edge lotka-cell-edge--down">'
                        f'<svg aria-label="{down_edges[(r, c)]}"></svg></div>'
                    )
                cells.append(
                    f'<div class="lotka-cell" data-cell-idx="{idx}">'
                    f'<svg aria-label="{label}"></svg>{edge_html}</div>'
                )
        dom = f'<div class="lotka-grid">{"".join(cells)}</div>'
        parsed = json.loads(server.parse_tango_dom(dom))
        self.assertEqual(parsed["grid"], board)
        self.assertEqual(len(parsed["edges"]), 4)
        self.assertIn({"a": [2, 5], "b": [3, 5], "kind": "x"}, parsed["edges"])
        self.assertIn({"a": [4, 5], "b": [5, 5], "kind": "="}, parsed["edges"])

        res = server.fetch_linkedin_puzzle("tango", dom_fetcher=lambda _url: dom)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["source"], "linkedin_live")
        self.assertTrue(res["result"]["verified"])
        self.assertTrue(res["result"]["unique"])

        # Also verify horizontal (right) edge parsing
        r_cells = [
            f'<div class="lotka-cell" data-cell-idx="{i}"><svg aria-label="Empty"></svg>'
            + (
                '<div class="lotka-cell-edge lotka-cell-edge--right">'
                '<svg aria-label="Equal"></svg></div>'
                if i == 0
                else ""
            )
            + "</div>"
            for i in range(36)
        ]
        r_parsed = json.loads(server.parse_tango_dom("".join(r_cells)))
        self.assertEqual(r_parsed["edges"], [{"a": [0, 0], "b": [0, 1], "kind": "="}])

    def test_dom_parser_failure_returns_honest_error(self):
        res = server.fetch_linkedin_puzzle(
            "queens", dom_fetcher=lambda _url: "<html><title>LinkedIn</title></html>"
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], "requires_browser")

    def test_ocr_tokens_to_sumbreak_and_auto_solve(self):
        tokens = [
            {"text": "2", "x": 0.25, "y": 0.25, "w": 0.1, "h": 0.1, "confidence": 0.99},
            {"text": "2", "x": 0.75, "y": 0.25, "w": 0.1, "h": 0.1, "confidence": 0.99},
            {"text": "4", "x": 0.25, "y": 0.75, "w": 0.1, "h": 0.1, "confidence": 0.99},
            {"text": "×2", "x": 0.75, "y": 0.75, "w": 0.1, "h": 0.1, "confidence": 0.99},
        ]
        text, _ = server.ocr_mod.tokens_to_puzzle_text("sumbreak", tokens)
        self.assertEqual(text, "2 2\n4 x2")

        def fake_ocr(_game_id: str, _image: str):
            return {"extracted_text": text, "token_count": 4, "hint": "Review detected tiles."}

        ocr_client = TestClient(server.create_app(ocr_handler=fake_ocr))
        res = ocr_client.post(
            "/api/ocr/sumbreak", json={"image": "data:image/png;base64,iVBORw0KGgo="}
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res.headers.get("cache-control", ""))
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["auto_solved"])
        self.assertEqual(data["result"]["final_value"], 16)
        self.assertTrue(data["result"]["verified"])

    def test_ocr_tokens_to_patches_and_wend(self):
        patch_tokens = [
            {"text": "4", "x": 0.2, "y": 0.2, "w": 0.08, "h": 0.08, "confidence": 0.99},
            {"text": "2W", "x": 0.8, "y": 0.2, "w": 0.08, "h": 0.08, "confidence": 0.99},
            {"text": "6", "x": 0.5, "y": 0.8, "w": 0.08, "h": 0.08, "confidence": 0.99},
        ]
        p_text, _ = server.ocr_mod.tokens_to_puzzle_text("patches", patch_tokens)
        self.assertEqual(p_text, "4A . 2W\n. 6A .")

        wend_tokens = [
            {"text": "CAT", "x": 0.5, "y": 0.2, "w": 0.6, "h": 0.1, "confidence": 0.99},
            {"text": "D", "x": 0.3, "y": 0.5, "w": 0.2, "h": 0.1, "confidence": 0.99},
            {"text": "O", "x": 0.5, "y": 0.5, "w": 0.2, "h": 0.1, "confidence": 0.99},
            {"text": "G", "x": 0.7, "y": 0.5, "w": 0.2, "h": 0.1, "confidence": 0.99},
            {"text": "3", "x": 0.4, "y": 0.85, "w": 0.06, "h": 0.06, "confidence": 0.99},
            {"text": "3", "x": 0.6, "y": 0.85, "w": 0.06, "h": 0.06, "confidence": 0.99},
        ]
        w_text, _ = server.ocr_mod.tokens_to_puzzle_text("wend", wend_tokens)
        self.assertEqual(w_text, "C A T\nD O G\n\nlengths: 3 3")

    def test_ocr_decode_validation(self):
        with self.assertRaises(ValueError):
            server.ocr_mod.decode_data_url("")
        with self.assertRaises(ValueError):
            server.ocr_mod.decode_data_url("data:text/plain;base64,aGVsbG8=")
        raw, suffix = server.ocr_mod.decode_data_url("data:image/png;base64,aGVsbG8=")
        self.assertEqual(raw, b"hello")
        self.assertEqual(suffix, ".png")

    def test_ocr_preprocess_upscales_and_flattens_rgba(self):
        try:
            import io
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")

        img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        out_bytes, out_suffix = server.ocr_mod.preprocess_image_bytes(buf.getvalue(), ".png")
        self.assertEqual(out_suffix, ".png")
        with Image.open(io.BytesIO(out_bytes)) as result:
            self.assertEqual(result.mode, "RGB")
            self.assertEqual(result.size, (300, 300))
            self.assertEqual(result.getpixel((0, 0)), (255, 255, 255))

    def test_unknown_game_and_traversal_rejected(self):
        self.assertEqual(self.client.post("/api/solve/unknown", json={"sample": True}).status_code, 404)
        self.assertEqual(self.client.get("/../queens/solver.py").status_code, 404)

    def test_build_snapshot_partial_success_and_samples(self):
        import tempfile
        from datetime import date
        import build_snapshot
        import prune_history

        sample_snap = build_snapshot.build_snapshot(samples_only=True, date_str="2027-01-01")
        self.assertEqual(sample_snap["date"], "2027-01-01")
        self.assertEqual(len(sample_snap["entries"]), len(server.PLAYABLE_GAME_ORDER))
        self.assertNotIn("errors", sample_snap)
        self.assertNotIn("games", sample_snap)  # Games metadata lives once in index.json

        def partial_fetcher(game_id: str):
            if game_id == "queens":
                return {
                    "ok": True,
                    "source": "linkedin_live",
                    "puzzle_text": "AA\nBB",
                    "result": {"game": "queens", "verified": True, "elapsed_ms": 1.2},
                }
            return {"ok": False, "status": "blocked", "message": "Blocked on CI"}

        partial_snap = build_snapshot.build_snapshot(
            fetcher=partial_fetcher, date_str="2027-01-02"
        )
        self.assertEqual(list(partial_snap["entries"].keys()), ["queens"])
        self.assertEqual(partial_snap["errors"]["tango"]["status"], "blocked")
        self.assertNotIn("pinpoint", partial_snap["errors"])

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            # Write 9 daily snapshots (2026-12-25 through 2027-01-02)
            for day_num in range(25, 32):
                d = f"2026-12-{day_num:02d}"
                build_snapshot.write_snapshot_to_history(
                    data_dir, {**sample_snap, "date": d}
                )
            build_snapshot.write_snapshot_to_history(
                data_dir, {**sample_snap, "date": "2027-01-01"}
            )
            build_snapshot.write_snapshot_to_history(
                data_dir, {**partial_snap, "date": "2027-01-02"}
            )

            # Verify files are compact/minified (single line, no pretty indentation)
            raw_day = (data_dir / "history" / "2027-01-01.json").read_text(encoding="utf-8")
            self.assertNotIn("\n", raw_day)
            index_before = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(index_before["latest"], "2027-01-02")
            self.assertEqual(len(index_before["dates"]), 9)
            self.assertEqual(len(index_before["games"]), len(server.GAME_ORDER))

            # Prune keeping 7 days inclusive of 2027-01-02 (keeps 2026-12-27 .. 2027-01-02)
            removed = prune_history.prune_history(
                data_dir, keep_days=7, today=date(2027, 1, 2)
            )
            self.assertEqual(removed, ["2026-12-25", "2026-12-26"])
            index_after = json.loads((data_dir / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(len(index_after["dates"]), 7)
            self.assertEqual(index_after["dates"][0], "2027-01-02")
            # Also verify 365-day retention keeps exactly the latest 365 days inclusive
            from datetime import timedelta
            year_dir = data_dir / "year_test"
            today_ref = date(2027, 1, 1)
            for offset in (0, 100, 364, 365, 400):
                d = (today_ref - timedelta(days=offset)).strftime("%Y-%m-%d")
                build_snapshot.write_snapshot_to_history(
                    year_dir, {**sample_snap, "date": d}
                )
            year_removed = prune_history.prune_history(
                year_dir, keep_days=365, today=today_ref
            )
            self.assertEqual(
                year_removed,
                [
                    (today_ref - timedelta(days=400)).strftime("%Y-%m-%d"),
                    (today_ref - timedelta(days=365)).strftime("%Y-%m-%d"),
                ],
            )
            year_idx = json.loads((year_dir / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(len(year_idx["dates"]), 3)


if __name__ == "__main__":
    unittest.main()
