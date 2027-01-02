import io
import json
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from backend import main as server
from backend.services import fetchers
from tests.local_client import local_client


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


class TestLocalAccess(unittest.TestCase):
    def test_loopback_bindings(self):
        for args, expected in [
            ([], "127.0.0.1"),
            (["--host", "localhost"], "127.0.0.1"),
            (["--host", "::1"], "::1"),
        ]:
            with self.subTest(args=args), patch.object(server.uvicorn, "run") as run:
                with redirect_stdout(io.StringIO()):
                    server.main(args)
                self.assertEqual(run.call_args.kwargs["host"], expected)
                self.assertFalse(run.call_args.kwargs["proxy_headers"])

    def test_reject_external_bindings(self):
        for host in ("0.0.0.0", "::", "192.168.1.2", "example.org", ""):
            with self.subTest(host=host), patch.object(server.uvicorn, "run") as run:
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    server.main(["--host", host])
                self.assertEqual(error.exception.code, 2)
                run.assert_not_called()

    def test_reject_remote_peer_even_with_local_headers(self):
        with local_client(server.app, peer="192.168.1.2") as client:
            response = client.get("/docs", headers={"X-Forwarded-For": "127.0.0.1"})
            self.assertEqual(response.status_code, 403)

    def test_local_host_headers(self):
        with local_client(server.app, peer="::1") as client:
            for host in ("localhost:8000", "[::1]:8000", "127.0.0.1"):
                self.assertEqual(client.get("/docs", headers={"Host": host}).status_code, 200)
            for host in ("localhost.example.org", "example.org", "127.0.0.1:80@other"):
                self.assertEqual(client.get("/docs", headers={"Host": host}).status_code, 403)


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

        cls.client = local_client(server.create_app(fetcher=fake_fetcher))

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

        c = local_client(server.create_app(fetcher=counting_fetcher))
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

    def test_asset_paths_are_restricted(self):
        for path in ("/assets/..%2F..%2Fmain.py", "/assets/missing.js", "/package.json"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_no_storage_apis_in_frontend(self):
        static_dir = Path(__file__).resolve().parents[2] / "frontend"
        js_files = sorted(
            path for path in static_dir.rglob("*")
            if path.suffix in {".js", ".ts"} and "node_modules" not in path.parts
        )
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
        res_auth = fetchers.classify_linkedin_html("<html>Please Sign in to LinkedIn</html>")
        self.assertEqual(res_auth["status"], "requires_browser")

        res_cap = fetchers.classify_linkedin_html("<html>Security verification CAPTCHA</html>")
        self.assertEqual(res_cap["status"], "blocked")

        res_spa = fetchers.classify_linkedin_html('<html><script src="app.js"></script></html>')
        self.assertEqual(res_spa["status"], "requires_browser")

        res_recaptcha_cfg = fetchers.classify_linkedin_html(
            '<html><head><title>Queens | LinkedIn</title></head>'
            '<script>window.__como_rehydration__ = ["recaptchaV3Config:{recaptchaV3SiteKey:abc}"]</script>'
            "</html>"
        )
        self.assertEqual(res_recaptcha_cfg["status"], "requires_browser")

        res_iframe = fetchers.classify_linkedin_html(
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
            res = fetchers.fetch_linkedin_puzzle("_tmp_http", opener=fake_403)
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "blocked")

            def fake_ok(_req, timeout=8.0):
                return _FakeResponse('<html><script src="bundle.js"></script></html>')

            res2 = fetchers.fetch_linkedin_puzzle("_tmp_http", opener=fake_ok)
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
            fetchers.fetch_linkedin_puzzle("_tmp_cred", opener=capture_opener)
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
        p_res = fetchers.fetch_linkedin_puzzle("patches", sdui_fetcher=lambda _g: patches_payload)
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
        w_res = fetchers.fetch_linkedin_puzzle("wend", sdui_fetcher=lambda _g: wend_payload)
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
        s_res = fetchers.fetch_linkedin_puzzle("sumbreak", sdui_fetcher=lambda _g: sb_payload)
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
        res = fetchers.fetch_linkedin_puzzle("queens", dom_fetcher=lambda _url: dom)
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
        parsed = json.loads(fetchers.parse_zip_dom(dom))
        self.assertEqual(parsed["rows"], 2)
        self.assertEqual(parsed["cols"], 2)
        self.assertEqual(parsed["numbers"], {"1": [0, 0], "2": [0, 1]})
        self.assertEqual(parsed["walls"], [[[0, 0], [0, 1]]])

        res = fetchers.fetch_linkedin_puzzle("zip", dom_fetcher=lambda _url: dom)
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
        res = fetchers.fetch_linkedin_puzzle("mini-sudoku", dom_fetcher=lambda _url: dom)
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
        parsed = json.loads(fetchers.parse_tango_dom(dom))
        self.assertEqual(parsed["grid"], board)
        self.assertEqual(len(parsed["edges"]), 4)
        self.assertIn({"a": [2, 5], "b": [3, 5], "kind": "x"}, parsed["edges"])
        self.assertIn({"a": [4, 5], "b": [5, 5], "kind": "="}, parsed["edges"])

        res = fetchers.fetch_linkedin_puzzle("tango", dom_fetcher=lambda _url: dom)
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
        r_parsed = json.loads(fetchers.parse_tango_dom("".join(r_cells)))
        self.assertEqual(r_parsed["edges"], [{"a": [0, 0], "b": [0, 1], "kind": "="}])

    def test_dom_parser_failure_returns_honest_error(self):
        res = fetchers.fetch_linkedin_puzzle(
            "queens", dom_fetcher=lambda _url: "<html><title>LinkedIn</title></html>"
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], "requires_browser")


    def test_image_upload_removed(self):
        self.assertEqual(self.client.post("/api/ocr/queens", json={"image": "test"}).status_code, 404)

    def test_unknown_game_and_traversal_rejected(self):
        self.assertEqual(self.client.post("/api/solve/unknown", json={"sample": True}).status_code, 404)
        self.assertEqual(self.client.get("/../queens/solver.py").status_code, 404)

    def test_build_snapshot_partial_success_and_samples(self):
        import tempfile
        from datetime import date
        from scripts import build_snapshot, prune_history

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

    def test_build_snapshot_retries_and_preserves_same_day_live_entries(self):
        import tempfile
        from scripts import build_snapshot

        calls = {}

        def flaky_fetcher(game_id: str):
            calls[game_id] = calls.get(game_id, 0) + 1
            if game_id == "mini-sudoku" and calls[game_id] == 1:
                return {
                    "ok": False,
                    "status": "requires_browser",
                    "message": "Expected 36 Mini Sudoku cells in rendered DOM, found 0.",
                }
            if game_id == "tango":
                # Blocked / anti-bot responses must never be retried.
                return {"ok": False, "status": "blocked", "message": "Verification required"}
            if game_id == "wend":
                return {"ok": False, "status": "network_error", "message": "Temporary timeout"}
            return {
                "ok": True,
                "source": "linkedin_live",
                "puzzle_text": "stub",
                "result": {"game": game_id, "verified": True, "elapsed_ms": 1.0},
            }

        snap = build_snapshot.build_snapshot(fetcher=flaky_fetcher, date_str="2027-01-01")
        self.assertEqual(calls["mini-sudoku"], 2)
        self.assertIn("mini-sudoku", snap["entries"])
        self.assertEqual(calls["tango"], 1)
        self.assertEqual(calls["wend"], 2)
        self.assertEqual(snap["errors"]["tango"]["status"], "blocked")
        self.assertEqual(snap["errors"]["wend"]["status"], "network_error")

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            day_path = data_dir / "history" / "2027-01-01.json"

            # Seed an earlier 2-entry live snapshot (one verified, one unverified).
            initial = {
                "date": "2027-01-01",
                "generated_at": "2027-01-01T10:00:00Z",
                "kind": "live",
                "entries": {
                    "mini-sudoku": {
                        "source": "linkedin_live",
                        "result": {"game": "mini-sudoku", "verified": True, "elapsed_ms": 0.5},
                    },
                    "wend": {
                        "source": "linkedin_live",
                        "result": {"game": "wend", "verified": False, "elapsed_ms": 1.0},
                    },
                },
            }
            build_snapshot.write_snapshot_to_history(data_dir, initial)

            # Subsequent live run loses mini-sudoku & wend; only verified mini-sudoku is kept.
            later = {
                "date": "2027-01-01",
                "generated_at": "2027-01-01T18:00:00Z",
                "kind": "live",
                "entries": {
                    "queens": {
                        "source": "linkedin_live",
                        "result": {"game": "queens", "verified": True, "elapsed_ms": 0.2},
                    },
                },
                "errors": {
                    "mini-sudoku": {"status": "requires_browser", "message": "found 0"},
                    "wend": {"status": "network_error", "message": "timeout"},
                },
            }
            build_snapshot.write_snapshot_to_history(data_dir, later)
            saved = json.loads(day_path.read_text(encoding="utf-8"))
            self.assertIn("queens", saved["entries"])
            self.assertIn("mini-sudoku", saved["entries"])
            self.assertNotIn("wend", saved["entries"])
            self.assertNotIn("mini-sudoku", saved.get("errors", {}))
            self.assertIn("wend", saved["errors"])

            # Sample snapshots must not be merged into live snapshots (or vice versa).
            sample_snap = build_snapshot.build_snapshot(samples_only=True, date_str="2027-01-01")
            build_snapshot.write_snapshot_to_history(data_dir, sample_snap)
            after_sample = json.loads(day_path.read_text(encoding="utf-8"))
            self.assertEqual(after_sample["kind"], "sample")
            build_snapshot.write_snapshot_to_history(data_dir, later)
            after_live = json.loads(day_path.read_text(encoding="utf-8"))
            self.assertNotIn("mini-sudoku", after_live["entries"])

    def test_pacific_date_edition_numbers_and_stale_rollover_guard(self):
        from datetime import datetime, timezone
        from scripts import build_snapshot

        # 07:07 UTC is still 23:07 PST on Jan 1; 08:05 UTC is 00:05 PST on Jan 2.
        self.assertEqual(
            build_snapshot.pacific_today(datetime(2027, 1, 2, 7, 7, tzinfo=timezone.utc)),
            "2027-01-01",
        )
        self.assertEqual(
            build_snapshot.pacific_today(datetime(2027, 1, 2, 8, 5, tzinfo=timezone.utc)),
            "2027-01-02",
        )
        self.assertEqual(build_snapshot.edition_number("mini-sudoku", "2027-01-01"), 508)
        self.assertEqual(build_snapshot.edition_number("mini-sudoku", "2027-01-02"), 509)
        self.assertEqual(build_snapshot.edition_number("queens", "2027-01-01"), 976)

        def static_fetcher(game_id: str):
            return {
                "ok": True,
                "source": "linkedin_live",
                "puzzle_text": f"board-{game_id}-v1",
                "result": {"game": game_id, "verified": True, "elapsed_ms": 1.0},
            }

        jan1 = build_snapshot.build_snapshot(fetcher=static_fetcher, date_str="2027-01-01")
        self.assertEqual(jan1["entries"]["mini-sudoku"]["number"], 508)
        jan2_stale = build_snapshot.build_snapshot(fetcher=static_fetcher, date_str="2027-01-02")
        self.assertEqual(jan2_stale["entries"]["mini-sudoku"]["number"], 509)
        self.assertTrue(build_snapshot.is_stale_rollover(jan2_stale, jan1))

        def fresh_fetcher(game_id: str):
            suffix = "v2" if game_id == "mini-sudoku" else "v1"
            return {
                "ok": True,
                "source": "linkedin_live",
                "puzzle_text": f"board-{game_id}-{suffix}",
                "result": {"game": game_id, "verified": True, "elapsed_ms": 1.0},
            }

        jan2_fresh = build_snapshot.build_snapshot(fetcher=fresh_fetcher, date_str="2027-01-02")
        self.assertFalse(build_snapshot.is_stale_rollover(jan2_fresh, jan1))

    def test_classic_games_use_cdp_ready_wait(self):
        expected_markers = {
            "queens": "queens-cell-with-border",
            "zip": "trail-cell-content",
            "mini-sudoku": "sudoku-cell-content",
            "tango": "lotka-cell",
        }
        for game_id, marker in expected_markers.items():
            captured = {}

            def fake_dump(url, timeout=30.0, *, ready_js=None):
                captured["url"] = url
                captured["ready_js"] = ready_js
                return ""

            with self.subTest(game_id=game_id), patch.object(
                fetchers, "dump_incognito_dom", side_effect=fake_dump
            ):
                fetchers.fetch_linkedin_puzzle(
                    game_id, dom_fetcher=fetchers.dump_incognito_dom
                )
            self.assertIn(game_id, captured["url"])
            self.assertIn(marker, captured["ready_js"])

    def test_build_snapshot_skips_already_verified_entries_unless_forced(self):
        from scripts import build_snapshot

        existing = {
            "date": "2027-01-02",
            "generated_at": "2027-01-02T08:14:00Z",
            "kind": "live",
            "entries": {
                gid: {
                    "source": "linkedin_live",
                    "number": build_snapshot.edition_number(gid, "2027-01-02"),
                    "inputText": f"cached-{gid}",
                    "result": {"game": gid, "verified": True, "elapsed_ms": 0.5},
                }
                for gid in server.PLAYABLE_GAME_ORDER
                if gid != "sumbreak"
            },
        }
        called = []

        def fake_fetcher(game_id: str):
            called.append(game_id)
            return {
                "ok": True,
                "source": "linkedin_live",
                "puzzle_text": f"fresh-{game_id}",
                "result": {"game": game_id, "verified": True, "elapsed_ms": 1.2},
            }

        snap = build_snapshot.build_snapshot(
            fetcher=fake_fetcher, date_str="2027-01-02", existing=existing
        )
        self.assertEqual(called, ["sumbreak"])
        self.assertEqual(len(snap["entries"]), len(server.PLAYABLE_GAME_ORDER))
        self.assertEqual(snap["entries"]["queens"]["inputText"], "cached-queens")
        self.assertEqual(snap["entries"]["sumbreak"]["inputText"], "fresh-sumbreak")

        called.clear()
        forced = build_snapshot.build_snapshot(
            fetcher=fake_fetcher, date_str="2027-01-02", existing=existing, force=True
        )
        self.assertEqual(called, list(server.PLAYABLE_GAME_ORDER))
        self.assertEqual(forced["entries"]["queens"]["inputText"], "fresh-queens")


if __name__ == "__main__":
    unittest.main()
