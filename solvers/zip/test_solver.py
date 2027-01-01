import contextlib
import io
import json
import unittest
from pathlib import Path

from .solver import (
    Puzzle,
    _canonical_wall,
    format_board,
    main,
    parse_json,
    parse_puzzle,
    parse_text,
    solve,
    verify_solution,
)

HERE = Path(__file__).resolve().parent

EXPECTED_SAMPLE_PATH = [
    (0, 0), (0, 1), (1, 1), (1, 0), (2, 0), (3, 0),
    (4, 0), (5, 0), (5, 1), (4, 1), (3, 1), (2, 1),
    (2, 2), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3),
    (3, 3), (3, 2), (4, 2), (5, 2), (5, 3), (4, 3),
    (4, 4), (5, 4), (5, 5), (4, 5), (3, 5), (3, 4),
    (2, 4), (2, 5), (1, 5), (1, 4), (0, 4), (0, 5),
]


class TestZipSolver(unittest.TestCase):
    def test_5x5_no_walls(self):
        # 5x5 serpentine path with no walls.
        puzzle = parse_text(
            """
            1 . . . 2
            . . . . .
            4 . . . 3
            . . . . .
            5 . . . 6
            """
        )
        sols = solve(puzzle, max_solutions=5)
        self.assertGreaterEqual(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(puzzle, sol))

    def test_6x6_with_walls_unique_json(self):
        text = (HERE / "sample.json").read_text(encoding="utf-8")
        puzzle = parse_puzzle(text)
        sols = solve(puzzle, max_solutions=2)
        self.assertEqual(len(sols), 1)
        self.assertEqual(sols[0], EXPECTED_SAMPLE_PATH)
        self.assertTrue(verify_solution(puzzle, sols[0]))

    def test_text_and_json_formats_match(self):
        json_puzzle = parse_puzzle((HERE / "sample.json").read_text(encoding="utf-8"))
        text_puzzle = parse_puzzle((HERE / "sample.txt").read_text(encoding="utf-8"))
        self.assertEqual(json_puzzle, text_puzzle)

    def test_json_one_indexed(self):
        payload = {
            "rows": 2,
            "cols": 2,
            "one_indexed": True,
            "numbers": {"1": [1, 1], "2": [2, 1]},
            "walls": [[[1, 1], [2, 1]]],
        }
        puzzle = parse_json(json.dumps(payload))
        self.assertEqual(puzzle.numbers, {1: (0, 0), 2: (1, 0)})
        self.assertEqual(puzzle.walls, frozenset([_canonical_wall((0, 0), (1, 0))]))
        sols = solve(puzzle, max_solutions=2)
        self.assertEqual(sols, [[(0, 0), (0, 1), (1, 1), (1, 0)]])
        self.assertTrue(verify_solution(puzzle, sols[0]))

    def test_rectangular_grid_and_zeros(self):
        puzzle = parse_text(
            """
            1 0 0 2
            0 0 3 0
            """
        )
        sols = solve(puzzle, max_solutions=5)
        self.assertEqual(len(sols), 1)
        self.assertEqual(
            sols[0],
            [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2), (0, 3), (1, 3), (1, 2)],
        )
        self.assertTrue(verify_solution(puzzle, sols[0]))

    def test_unsolvable_walled_off_cell(self):
        puzzle = parse_text(
            """
            1 . .
            . . 2

            walls:
            1 2 1 3
            1 3 2 3
            """
        )
        self.assertEqual(solve(puzzle, max_solutions=2), [])

    def test_unsolvable_impossible_parity(self):
        # 4x4 grid has 16 cells (odd number of steps = 15), so start and end
        # must have opposite checkerboard parity. (0,0) and (2,2) are both even.
        puzzle = Puzzle(
            rows=4,
            cols=4,
            numbers={1: (0, 0), 2: (2, 2)},
            walls=frozenset(),
        )
        self.assertEqual(solve(puzzle, max_solutions=2), [])

    def test_unsolvable_forced_wrong_waypoint_order(self):
        # On a 1x3 grid, path must go (0,0) -> (0,1) -> (0,2), so 1 -> 3 -> 2 fails.
        puzzle = parse_text("1 3 2")
        self.assertEqual(solve(puzzle, max_solutions=2), [])

    def test_multiple_solutions_detected(self):
        # 2x2 grid starting at (0,0) and ending at (1,0) without walls has 1 path,
        # while a 3x3 grid starting at (0,0) and ending at (2,2) has multiple paths.
        puzzle = parse_text(
            """
            1 . .
            . . .
            . . 2
            """
        )
        sols = solve(puzzle, max_solutions=10)
        self.assertGreater(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(puzzle, sol))

    def test_invalid_inputs(self):
        # Empty input
        with self.assertRaises(ValueError):
            parse_puzzle("")
        # Missing waypoint 1
        with self.assertRaises(ValueError):
            parse_text("2 . 3\n. . .\n")
        # Non-contiguous waypoints (missing 2)
        with self.assertRaises(ValueError):
            parse_text("1 . 3\n. . .\n")
        # Only one waypoint
        with self.assertRaises(ValueError):
            parse_text("1 . .\n. . .\n")
        # Duplicate waypoint
        with self.assertRaises(ValueError):
            parse_text("1 . 2\n. 1 .\n")
        # Non-rectangular grid
        with self.assertRaises(ValueError):
            parse_text("1 . .\n. 2\n")
        # Non-adjacent wall (diagonal)
        with self.assertRaises(ValueError):
            parse_json(
                json.dumps(
                    {
                        "rows": 3,
                        "cols": 3,
                        "numbers": {"1": [0, 0], "2": [2, 2]},
                        "walls": [[[0, 0], [1, 1]]],
                    }
                )
            )
        # Non-adjacent wall in text format
        with self.assertRaises(ValueError):
            parse_text(
                """
                1 . 2

                walls:
                1 1 1 3
                """
            )
        # Out-of-bounds wall
        with self.assertRaises(ValueError):
            parse_text(
                """
                1 . 2

                walls:
                1 3 1 4
                """
            )
        # Malformed wall line
        with self.assertRaises(ValueError):
            parse_text(
                """
                1 . 2

                walls:
                1 1 1
                """
            )
        # Duplicate waypoint cell in JSON
        with self.assertRaises(ValueError):
            parse_json(
                json.dumps(
                    {
                        "rows": 2,
                        "cols": 2,
                        "numbers": {"1": [0, 0], "2": [0, 0]},
                    }
                )
            )

    def test_verify_solution_catches_violations(self):
        puzzle = Puzzle(
            rows=2,
            cols=2,
            numbers={1: (0, 0), 2: (1, 1), 3: (1, 0)},
            walls=frozenset([_canonical_wall((0, 0), (1, 0))]),
        )
        valid = [(0, 0), (0, 1), (1, 1), (1, 0)]
        self.assertTrue(verify_solution(puzzle, valid))

        # Wrong length
        self.assertFalse(verify_solution(puzzle, valid[:-1]))
        # Wrong start
        self.assertFalse(verify_solution(puzzle, list(reversed(valid))))
        # Duplicate cell
        self.assertFalse(verify_solution(puzzle, [(0, 0), (0, 1), (0, 1), (1, 0)]))
        # Diagonal move
        self.assertFalse(verify_solution(puzzle, [(0, 0), (1, 1), (0, 1), (1, 0)]))
        # Wall crossing
        wall_puzzle = Puzzle(
            rows=2,
            cols=2,
            numbers={1: (0, 0), 2: (0, 1)},
            walls=frozenset([_canonical_wall((0, 0), (1, 0))]),
        )
        self.assertFalse(verify_solution(wall_puzzle, [(0, 0), (1, 0), (1, 1), (0, 1)]))
        # Out-of-order waypoints (hits 3 before 2 while still starting at 1 and ending at 4)
        order_puzzle = Puzzle(
            rows=2,
            cols=3,
            numbers={1: (0, 0), 2: (1, 1), 3: (0, 1), 4: (1, 2)},
            walls=frozenset(),
        )
        self.assertTrue(
            verify_solution(
                order_puzzle,
                [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2), (1, 2)],
            )
        )
        self.assertFalse(
            verify_solution(
                order_puzzle,
                [(0, 0), (0, 1), (1, 1), (1, 0), (1, 2)],
            )
        )
        # Complete Hamiltonian path visiting 1 -> 3 -> 2 -> 4 (wrong order)
        order_puzzle_4 = Puzzle(
            rows=2,
            cols=2,
            numbers={1: (0, 0), 2: (1, 1), 3: (0, 1), 4: (1, 0)},
            walls=frozenset(),
        )
        self.assertFalse(
            verify_solution(order_puzzle_4, [(0, 0), (0, 1), (1, 1), (1, 0)])
        )
        # Ends at 2 instead of 3 (even though all cells visited)
        order_puzzle_end = Puzzle(
            rows=2,
            cols=2,
            numbers={1: (0, 0), 2: (1, 1), 3: (0, 1)},
            walls=frozenset(),
        )
        self.assertTrue(
            verify_solution(order_puzzle_end, [(0, 0), (1, 0), (1, 1), (0, 1)])
        )
        self.assertFalse(
            verify_solution(order_puzzle_end, [(0, 0), (0, 1), (1, 1), (1, 0)])
        )

    def test_format_board_includes_arrows_and_walls(self):
        puzzle = Puzzle(
            rows=2,
            cols=2,
            numbers={1: (0, 0), 2: (1, 0)},
            walls=frozenset([_canonical_wall((0, 0), (1, 0))]),
        )
        rendered = format_board(puzzle, [(0, 0), (0, 1), (1, 1), (1, 0)])
        self.assertIn("→", rendered)
        self.assertIn("↓", rendered)
        self.assertIn("←", rendered)
        self.assertIn("━", rendered)

    def test_cli_smoke(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(HERE / "sample.json"), "--format", "json"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["rows"], 6)
        self.assertEqual(payload["cols"], 6)
        self.assertTrue(payload["unique"])
        self.assertEqual(len(payload["solutions"]), 1)

        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            self.assertEqual(main([str(HERE / "sample.txt"), "--format", "coords"]), 0)
        self.assertIn("(1, 1) -> (1, 2)", out2.getvalue())


if __name__ == "__main__":
    unittest.main()
