import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from .solver import (
    DEFAULT_DICT_PATH,
    format_board,
    load_dictionary,
    main,
    parse_puzzle,
    solve,
    verify_solution,
)


SAMPLE_PATH = Path(__file__).with_name("sample.txt")


class TestWendSolver(unittest.TestCase):
    def test_4x4_with_walls_exact_tiling(self):
        # 14 active cells: STONE (5), CARE (4), PLANT? Let's craft clean exact tiling:
        # C A # B
        # T R # E
        # S E E D
        # P A T H
        # Walls at (0,2), (1,2) -> 14 active cells
        # Words: CART (4), BEE (3), SEED (4), ... wait 4+3+4+4=15.
        # Put 2 walls: 14 active cells = 3 + 3 + 4 + 4:
        # CAT (3): (0,0)-(0,1)-(1,0)? No, C(0,0)-A(0,1)-T(1,1)
        # Better:
        # C A # D
        # S T # O
        # E E R G
        # # P A N
        # Walls: (0,2), (1,2), (3,0) -> 13 active: CAT(3), DOG(3), BEER? No:
        # CAT(3): (0,0)C-(0,1)A-(1,1)T
        # DOG(3): (0,3)D-(1,3)O-(2,3)G
        # SEE(3): (1,0)S-(2,0)E-(2,1)E
        # SPAN? (3,1)P-(3,2)A-(3,3)N-(2,2)R -> R, A, P, N? Let's spell PAN(3) + ...
        # Let's make 13 active: 3+3+3+4:
        # CAT(3), DOG(3), SEE(3), GEAR(4)
        # Wait let's trace:
        # C A # D   (0,0)C (0,1)A # (0,3)D
        # S T # O   (1,0)S (1,1)T # (1,3)O
        # E E A G   (2,0)E (2,1)E (2,2)A (2,3)G
        # # R # #   no wait, let's place GEAR = (2,3)? Then DOG shares G.
        # Simple clean layout (13 active, 3 walls):
        # C A T #
        # # E S S  <- wait C-A-T(3)
        # Let's just trace directly:
        # Word 1 (4): STAR -> (0,0)S (0,1)T (0,2)A (0,3)R
        # Word 2 (4): CODE -> (1,0)C (1,1)O (1,2)D (1,3)E
        # Word 3 (5): PLANT -> (2,0)P (2,1)L (2,2)A (3,2)N (3,3)T
        # Walls: (2,3), (3,0), (3,1) -> 13 active!
        grid, lengths = parse_puzzle(
            """
            STAR
            CODE
            PLA#
            ##NT

            lengths: 4 4 5
            """
        )
        words = ["STAR", "CODE", "PLANT", "ARTS", "DECO", "NODE"]
        sols = solve(grid, lengths, words, max_solutions=10)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(grid, lengths, sols[0], words))
        self.assertEqual(sorted(w for w, _ in sols[0]), ["CODE", "PLANT", "STAR"])

    def test_duplicate_lengths_no_permutation_duplicates(self):
        # 2x4 grid tiled by two length-4 words: FIRE (row 0) and WOOD (row 1)
        grid, lengths = parse_puzzle(
            """
            FIRE
            WOOD
            lengths: 4, 4
            """
        )
        words = ["FIRE", "WOOD"]
        sols = solve(grid, lengths, words, max_solutions=10)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(grid, lengths, sols[0], words))
        self.assertEqual(sorted(w for w, _ in sols[0]), ["FIRE", "WOOD"])

    def test_multiple_words_same_path_reversals(self):
        # Single row "LIVE" can be read as LIVE or EVIL
        grid, lengths = parse_puzzle("LIVE\nlengths: 4")
        words = ["LIVE", "EVIL"]
        sols = solve(grid, lengths, words, max_solutions=10)
        self.assertEqual(len(sols), 2)
        self.assertEqual(sorted(sol[0][0] for sol in sols), ["EVIL", "LIVE"])
        for sol in sols:
            self.assertTrue(verify_solution(grid, lengths, sol, words))

    def test_5x5_snaking_with_blocked_cells(self):
        grid, lengths = parse_puzzle(
            """
            C L O U G
            A . . D A
            P P L E R
            _ G E R D
            T I # N E
            lengths: 5 5 5 6
            """
        )
        words = ["CLOUD", "APPLE", "TIGER", "GARDEN", "DEAL", "READ"]
        sols = solve(grid, lengths, words, max_solutions=5)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(grid, lengths, sols[0], words))
        rendered = format_board(grid, sols[0])
        self.assertIn("CLOUD", rendered)
        self.assertIn("GARDEN", rendered)

    def test_unsolvable_puzzle(self):
        grid, lengths = parse_puzzle(
            """
            ABCD
            EFGH
            lengths: 4 4
            """
        )
        words = ["TREE", "BOOK", "CATS"]
        self.assertEqual(solve(grid, lengths, words, max_solutions=5), [])

    def test_isolated_component_pruning_unsolvable(self):
        # Active cells split into two 2-cell components, but lengths require a 4-letter word
        grid, lengths = parse_puzzle(
            """
            AB#CD
            lengths: 4
            """
        )
        self.assertEqual(solve(grid, lengths, ["ABCD"], max_solutions=2), [])

    def test_diagonal_rejection(self):
        # "CA" -> (0,0)C to (1,1)A is diagonal, must NOT be found or accepted
        grid, lengths = parse_puzzle(
            """
            C#
            #A
            lengths: 2
            """
        )
        self.assertEqual(solve(grid, lengths, ["CA"], max_solutions=2), [])
        bad_sol = [("CA", [(0, 0), (1, 1)])]
        self.assertFalse(verify_solution(grid, lengths, bad_sol, ["CA"]))

    def test_verify_solution_catches_invalid_cases(self):
        grid, lengths = parse_puzzle(
            """
            CA#
            TD#
            lengths: 2 2
            """
        )
        words = ["CA", "TD", "CT", "AD", "CD"]
        good = [("CA", [(0, 0), (0, 1)]), ("TD", [(1, 0), (1, 1)])]
        self.assertTrue(verify_solution(grid, lengths, good, words))

        # Word not in dictionary
        self.assertFalse(verify_solution(grid, lengths, good, ["CA"]))
        # Diagonal step
        diag = [("CD", [(0, 0), (1, 1)]), ("TD", [(1, 0), (1, 1)])]
        self.assertFalse(verify_solution(grid, lengths, diag, words))
        # Overlapping cell
        overlap = [("CA", [(0, 0), (0, 1)]), ("AD", [(0, 1), (1, 1)])]
        self.assertFalse(verify_solution(grid, lengths, overlap, words))
        # Reused cell within same word
        reuse = [("CC", [(0, 0), (0, 0)]), ("AD", [(0, 1), (1, 1)])]
        self.assertFalse(verify_solution(grid, lengths, reuse, words + ["CC"]))
        # Wrong length multiset
        self.assertFalse(verify_solution(grid, [3, 1], good, words))
        # Blocked cell used
        blocked = [("CA", [(0, 0), (0, 2)]), ("TD", [(1, 0), (1, 1)])]
        self.assertFalse(verify_solution(grid, lengths, blocked, words))

    def test_json_input_format(self):
        text_str_rows = json.dumps(
            {
                "grid": ["STAR", "CODE", "PLA#", "##NT"],
                "lengths": [4, 4, 5],
            }
        )
        g1, l1 = parse_puzzle(text_str_rows)

        text_list_rows = json.dumps(
            {
                "grid": [
                    ["S", "T", "A", "R"],
                    ["C", "O", "D", "E"],
                    ["P", "L", "A", "#"],
                    ["#", "#", "N", "T"],
                ],
                "lengths": [4, 4, 5],
            }
        )
        g2, l2 = parse_puzzle(text_list_rows)
        self.assertEqual(g1, g2)
        self.assertEqual(l1, l2)
        sols = solve(g1, l1, ["STAR", "CODE", "PLANT"], max_solutions=2)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(g1, l1, sols[0], ["STAR", "CODE", "PLANT"]))

    def test_length_sum_mismatch_and_invalid_inputs(self):
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nCD\nlengths: 3")
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nCD\nlengths: 2 3")
        with self.assertRaises(ValueError):
            parse_puzzle("")
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nCDE\nlengths: 5")
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nC1\nlengths: 4")
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nCD")
        with self.assertRaises(ValueError):
            parse_puzzle("AB\nCD\nlengths: 0 4")
        with self.assertRaises(ValueError):
            parse_puzzle('{"grid": ["AB", "CD"], "lengths": [3]}')

    def test_cli_json_and_zero_indexed(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = main(
                [
                    str(SAMPLE_PATH),
                    "--words",
                    "CLOUD,APPLE,TIGER,GARDEN",
                    "--format",
                    "json",
                    "--zero-indexed",
                ]
            )
        self.assertEqual(rc, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["rows"], 5)
        self.assertEqual(payload["cols"], 5)
        self.assertTrue(payload["unique"])
        self.assertEqual(len(payload["solutions"]), 1)
        words = sorted(entry["word"] for entry in payload["solutions"][0])
        self.assertEqual(words, ["APPLE", "CLOUD", "GARDEN", "TIGER"])
        # Verify zero-indexed coordinates are within 0..4
        for entry in payload["solutions"][0]:
            for r, c in entry["path"]:
                self.assertTrue(0 <= r < 5 and 0 <= c < 5)

    def test_cli_lengths_override(self):
        # Pass --lengths overriding lengths line
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = main(
                [
                    str(SAMPLE_PATH),
                    "--lengths",
                    "5,5,5,6",
                    "--words",
                    "CLOUD,APPLE,TIGER,GARDEN",
                    "--format",
                    "words",
                ]
            )
        self.assertEqual(rc, 0)
        out = stdout.getvalue()
        for w in ("CLOUD", "APPLE", "TIGER", "GARDEN"):
            self.assertIn(w, out)

    @unittest.skipUnless(
        Path(DEFAULT_DICT_PATH).is_file(),
        f"System dictionary {DEFAULT_DICT_PATH} not available.",
    )
    def test_sample_with_system_dictionary(self):
        grid, lengths = parse_puzzle(SAMPLE_PATH.read_text(encoding="utf-8"))
        dictionary = load_dictionary(lengths=set(lengths))
        sols = solve(grid, lengths, dictionary, max_solutions=5)
        self.assertGreaterEqual(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(grid, lengths, sol, dictionary))
        found_sets = [sorted(w for w, _ in sol) for sol in sols]
        self.assertIn(["APPLE", "CLOUD", "GARDEN", "TIGER"], found_sets)


if __name__ == "__main__":
    unittest.main()
