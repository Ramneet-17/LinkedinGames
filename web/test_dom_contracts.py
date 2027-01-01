"""Contract tests for every LinkedIn DOM / SDUI shape Puzzle Desk scrapes.

If LinkedIn renames a class, attribute, or SDUI payload field, update the matching
fixture under web/fixtures/ and parser in web/fetchers.py together.
"""

import json
import sys
import unittest
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = WEB_DIR / "fixtures"
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))

import fetchers  # noqa: E402
import solver_bridge  # noqa: E402


class TestLinkedInDomContracts(unittest.TestCase):
    def _read_text(self, name: str) -> str:
        return (FIXTURES_DIR / name).read_text(encoding="utf-8")

    def _read_json(self, name: str) -> dict:
        return json.loads(self._read_text(name))

    def test_queens_dom_contract(self):
        dom = self._read_text("queens.html")
        text = fetchers.parse_queens_dom(dom)
        result = solver_bridge.solve_game("queens", text)
        self.assertTrue(result["verified"])
        self.assertEqual(result["size"], 5)

        broken = dom.replace("queens-cell-with-border", "renamed-cell")
        with self.assertRaises(ValueError):
            fetchers.parse_queens_dom(broken)

    def test_zip_dom_contract(self):
        dom = self._read_text("zip.html")
        text = fetchers.parse_zip_dom(dom)
        payload = json.loads(text)
        self.assertEqual(payload["rows"], 2)
        self.assertEqual(payload["cols"], 2)
        self.assertEqual(payload["walls"], [[[0, 0], [0, 1]]])
        result = solver_bridge.solve_game("zip", text)
        self.assertTrue(result["verified"])

        broken = dom.replace("trail-cell-content", "renamed-content")
        with self.assertRaises(ValueError):
            fetchers.parse_zip_dom(broken)

    def test_mini_sudoku_dom_contract(self):
        dom = self._read_text("mini-sudoku.html")
        text = fetchers.parse_mini_sudoku_dom(dom)
        result = solver_bridge.solve_game("mini-sudoku", text)
        self.assertTrue(result["verified"])
        self.assertTrue(result["unique"])

        broken = dom.replace("sudoku-cell", "renamed-cell")
        with self.assertRaises(ValueError):
            fetchers.parse_mini_sudoku_dom(broken)

    def test_tango_dom_contract(self):
        dom = self._read_text("tango.html")
        text = fetchers.parse_tango_dom(dom)
        payload = json.loads(text)
        self.assertEqual(len(payload["edges"]), 4)
        result = solver_bridge.solve_game("tango", text)
        self.assertTrue(result["verified"])
        self.assertTrue(result["unique"])

        broken = dom.replace("lotka-cell", "renamed-cell")
        with self.assertRaises(ValueError):
            fetchers.parse_tango_dom(broken)

    def test_patches_sdui_contract(self):
        payload = self._read_json("patches.json")
        text = fetchers.sdui_patches_to_text(payload)
        result = solver_bridge.solve_game("patches", text)
        self.assertTrue(result["verified"])
        self.assertTrue(result["unique"])

        with self.assertRaises(ValueError):
            fetchers.sdui_patches_to_text({"total": 49, "clues": []})

    def test_wend_sdui_contract(self):
        payload = self._read_json("wend.json")
        text = fetchers.sdui_wend_to_text(payload)
        result = solver_bridge.solve_game("wend", text)
        self.assertTrue(result["verified"])
        self.assertTrue(result["unique"])

        with self.assertRaises(ValueError):
            fetchers.sdui_wend_to_text({"total": 36, "items": [], "lengths": []})

    def test_sumbreak_sdui_contract(self):
        payload = self._read_json("sumbreak.json")
        text = fetchers.sdui_sumbreak_to_text(payload)
        result = solver_bridge.solve_game("sumbreak", text)
        self.assertTrue(result["verified"])
        self.assertEqual(result["final_value"], 16)

        with self.assertRaises(ValueError):
            fetchers.sdui_sumbreak_to_text({"items": []})


if __name__ == "__main__":
    unittest.main()
