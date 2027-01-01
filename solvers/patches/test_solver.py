import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from .solver import (
    Clue,
    Puzzle,
    Rect,
    format_board,
    format_rects,
    main,
    parse_puzzle,
    solve,
    verify_solution,
)


SAMPLE_6X6 = """
4S . . . 2W .
. . 4A . . 4S
. 4W . . . .
. . . . 4S .
6T . . 6T . .
. . . . . 2W
"""


class TestPatchesSolver(unittest.TestCase):
    def test_unique_6x6_all_shapes(self):
        puzzle = parse_puzzle(SAMPLE_6X6)
        self.assertEqual((puzzle.rows, puzzle.cols), (6, 6))
        self.assertEqual(
            {cl.shape for cl in puzzle.clues},
            {"square", "wide", "tall", "any"},
        )

        sols = solve(puzzle, max_solutions=5)
        self.assertEqual(len(sols), 1)
        sol = sols[0]
        self.assertTrue(verify_solution(puzzle, sol))

        # Without shape constraints, the same numbers have multiple solutions.
        unconstrained = parse_puzzle(
            SAMPLE_6X6.replace("S", "").replace("W", "").replace("T", "").replace("A", "")
        )
        self.assertGreater(len(solve(unconstrained, max_solutions=5)), 1)

    def test_case_insensitive_comma_separated_and_plain_numbers(self):
        text = """
        4s,0,0,0,2w,0
        0,0,4,0,0,4S
        0,4W,0,0,0,0
        0,0,0,0,4S,0
        6t,0,0,6T,0,0
        0,0,0,0,0,2W
        """
        puzzle = parse_puzzle(text)
        expected = parse_puzzle(SAMPLE_6X6)
        self.assertEqual(puzzle, expected)
        sols = solve(puzzle, max_solutions=2)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(puzzle, sols[0]))

    def test_json_input_format(self):
        payload = {
            "rows": 3,
            "cols": 4,
            "clues": [
                {"row": 0, "col": 0, "area": 4, "shape": "square"},
                {"row": 0, "col": 2, "area": 2, "shape": "wide"},
                {"row": 1, "col": 2, "area": 2, "shape": "tall"},
                {"row": 1, "col": 3, "area": 2, "shape": "tall"},
                {"row": 2, "col": 0, "area": 2, "shape": "any"},
            ],
        }
        puzzle = parse_puzzle(json.dumps(payload))
        self.assertEqual((puzzle.rows, puzzle.cols), (3, 4))
        sols = solve(puzzle, max_solutions=5)
        self.assertGreaterEqual(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(puzzle, sol))

        # JSON clue without shape defaults to "any".
        minimal = json.dumps({"rows": 1, "cols": 2, "clues": [{"row": 0, "col": 0, "area": 2}]})
        p_min = parse_puzzle(minimal)
        self.assertEqual(p_min.clues[0].shape, "any")
        self.assertEqual(len(solve(p_min, max_solutions=2)), 1)

    def test_shape_constraints_enforcement(self):
        # 2x2 grid with two area-2 clues at (0,0) and (1,1).
        # With W: forced horizontal (1x2 rows).
        p_wide = parse_puzzle("2W .\n. 2W\n")
        sols_w = solve(p_wide, max_solutions=5)
        self.assertEqual(len(sols_w), 1)
        self.assertTrue(all(r.width > r.height for r in sols_w[0]))

        # With T: forced vertical (2x1 cols).
        p_tall = parse_puzzle("2T .\n. 2T\n")
        sols_t = solve(p_tall, max_solutions=5)
        self.assertEqual(len(sols_t), 1)
        self.assertTrue(all(r.height > r.width for r in sols_t[0]))

        # With A (or plain 2): both horizontal and vertical partitions are valid.
        p_any = parse_puzzle("2A .\n. 2\n")
        sols_a = solve(p_any, max_solutions=5)
        self.assertEqual(len(sols_a), 2)
        for sol in sols_a:
            self.assertTrue(verify_solution(p_any, sol))

        # Square constraint: 4S on 2x2 only allows 2x2.
        p_sq = parse_puzzle("4S .\n. .\n")
        sols_s = solve(p_sq, max_solutions=5)
        self.assertEqual(len(sols_s), 1)
        self.assertEqual((sols_s[0][0].height, sols_s[0][0].width), (2, 2))

        # 4W on 2x2 cannot fit even though 1x4 is a valid wide rectangle.
        with self.assertRaisesRegex(ValueError, "cannot fit"):
            parse_puzzle("4W .\n. .\n")

    def test_area_sum_mismatch_error(self):
        with self.assertRaisesRegex(ValueError, "Sum of clue areas"):
            parse_puzzle("4S .\n. 2W\n")

    def test_infeasible_shape_errors(self):
        with self.assertRaisesRegex(ValueError, "infeasible"):
            parse_puzzle("3S . .\n")
        with self.assertRaisesRegex(ValueError, "infeasible"):
            parse_puzzle("1W")
        with self.assertRaisesRegex(ValueError, "infeasible"):
            parse_puzzle("1T")

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            parse_puzzle("")
        with self.assertRaises(ValueError):
            parse_puzzle("2W .\n. . .\n")
        with self.assertRaises(ValueError):
            parse_puzzle("0S .")
        with self.assertRaises(ValueError):
            parse_puzzle("-2W .")
        with self.assertRaises(ValueError):
            parse_puzzle("2X .")
        with self.assertRaises(ValueError):
            parse_puzzle("., ,2W")
        with self.assertRaises(ValueError):
            parse_puzzle(
                json.dumps(
                    {
                        "rows": 2,
                        "cols": 2,
                        "clues": [
                            {"row": 0, "col": 0, "area": 2, "shape": "wide"},
                            {"row": 0, "col": 0, "area": 2, "shape": "wide"},
                        ],
                    }
                )
            )
        with self.assertRaises(ValueError):
            parse_puzzle(
                json.dumps(
                    {
                        "rows": 2,
                        "cols": 2,
                        "clues": [{"row": 2, "col": 0, "area": 4, "shape": "square"}],
                    }
                )
            )
        with self.assertRaises(ValueError):
            parse_puzzle("{not valid json")
        with self.assertRaises(ValueError):
            parse_puzzle(". .\n. .\n")

    def test_unsolvable_puzzle(self):
        # On a 1x4 grid, 2W at col 0 must cover (0,0)-(0,1), and 2W at col 3
        # must cover (0,2)-(0,3). Wait: move clues to force collision!
        # Two 2W clues at (0,0) and (0,1) cannot both fit in a 1x4? Wait: (0,0)-(0,1) hits (0,1)!
        puzzle = parse_puzzle("2W 2W . .")
        self.assertEqual(solve(puzzle, max_solutions=2), [])

        # Also test rectangular 2x2 with conflicting shape constraints:
        # 2W at (0,0) blocks (0,1), 2T at (1,1) needs (0,1) -> 2W must be (0,0)-(0,1),
        # so 2W + 2T on 2x2 has no solution.
        puzzle2 = parse_puzzle("2W .\n. 2T\n")
        self.assertEqual(solve(puzzle2, max_solutions=2), [])

    def test_multiple_solutions_detection(self):
        puzzle = parse_puzzle("2 .\n. 2\n")
        sols = solve(puzzle, max_solutions=10)
        self.assertEqual(len(sols), 2)
        for sol in sols:
            self.assertTrue(verify_solution(puzzle, sol))

        # CLI should report multiple solutions note on stderr when --all is omitted.
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("2 .\n. 2\n")):
            with redirect_stdout(buf_out), redirect_stderr(buf_err):
                code = main(["--format", "rects"])
        self.assertEqual(code, 0)
        self.assertIn("Multiple valid solutions exist", buf_err.getvalue())

        # JSON format reports unique=False.
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("2 .\n. 2\n")):
            with redirect_stdout(buf_out), redirect_stderr(buf_err):
                code = main(["--format", "json", "--zero-indexed"])
        self.assertEqual(code, 0)
        data = json.loads(buf_out.getvalue())
        self.assertFalse(data["unique"])
        self.assertEqual(len(data["solutions"]), 2)

    def test_verify_solution_catches_violations(self):
        puzzle = Puzzle(
            rows=2,
            cols=2,
            clues=(
                Clue(row=0, col=0, area=2, shape="wide"),
                Clue(row=1, col=1, area=2, shape="wide"),
            ),
        )
        valid = [Rect(0, 0, 0, 0, 1), Rect(1, 1, 0, 1, 1)]
        self.assertTrue(verify_solution(puzzle, valid))

        # Wrong shape (tall instead of wide).
        wrong_shape = [Rect(0, 0, 0, 1, 0), Rect(1, 0, 1, 1, 1)]
        self.assertFalse(verify_solution(puzzle, wrong_shape))

        # Overlapping rectangles.
        overlap = [Rect(0, 0, 0, 0, 1), Rect(1, 0, 1, 1, 1)]
        self.assertFalse(verify_solution(puzzle, overlap))

        # Missing cell / gap.
        gap = [Rect(0, 0, 0, 0, 0), Rect(1, 1, 0, 1, 1)]
        self.assertFalse(verify_solution(puzzle, gap))

        # Two clues in one rectangle.
        two_clues = [Rect(0, 0, 0, 1, 1), Rect(1, 1, 1, 1, 1)]
        self.assertFalse(verify_solution(puzzle, two_clues))

        # Mismatched clue_index.
        wrong_idx = [Rect(1, 0, 0, 0, 1), Rect(0, 1, 0, 1, 1)]
        self.assertFalse(verify_solution(puzzle, wrong_idx))

        # Wrong area.
        p_wrong_area = Puzzle(
            rows=2,
            cols=2,
            clues=(
                Clue(row=0, col=0, area=3, shape="any"),
                Clue(row=1, col=1, area=1, shape="any"),
            ),
        )
        self.assertFalse(verify_solution(p_wrong_area, valid))

    def test_format_helpers(self):
        puzzle = parse_puzzle("2W .\n. 2W\n")
        sol = solve(puzzle)[0]
        board = format_board(puzzle, sol)
        self.assertIn("A A\nB B", board)
        self.assertIn("[A] 2W @ (1, 1) -> r:1..1, c:1..2 (1x2)", board)
        rects_zero = format_rects(puzzle, sol, one_indexed=False)
        self.assertIn("[A] 2W @ (0, 0) -> r:0..0, c:0..1 (1x2)", rects_zero)

    def test_unnumbered_shape_clues_live_7x7(self):
        puzzle = parse_puzzle(
            """
            . . . . . . .
            . . . . . 14A .
            . W . . S . .
            2A . . . . . T
            . . 3A . . 12A .
            . W . . . . .
            . . . . . . .
            """
        )
        sols = solve(puzzle, max_solutions=2)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(puzzle, sols[0]))
        self.assertIn("?W", format_rects(puzzle, sols[0]))

        json_puzzle = parse_puzzle(
            """
            {
              "rows": 2,
              "cols": 3,
              "clues": [
                {"row": 0, "col": 0, "area": null, "shape": "wide"},
                {"row": 1, "col": 2, "area": 3, "shape": "wide"}
              ]
            }
            """
        )
        j_sols = solve(json_puzzle, max_solutions=2)
        self.assertEqual(len(j_sols), 1)
        self.assertTrue(verify_solution(json_puzzle, j_sols[0]))


if __name__ == "__main__":
    unittest.main()
