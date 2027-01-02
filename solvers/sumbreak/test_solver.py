import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from .solver import (
    apply_move,
    format_moves,
    format_steps,
    main,
    parse_grid,
    replay_solution,
    solve,
    verify_solution,
)


def _greedy_max_result_solve(grid):
    """Run a naive greedy strategy: always take the legal move yielding the highest tile value."""
    from .solver import _build_adjacency, _iter_moves

    rows, cols = len(grid), len(grid[0])
    neighbors, _ = _build_adjacency(rows, cols)
    state = tuple(cell for row in grid for cell in row)
    occ = sum(1 << i for i, cell in enumerate(state) if cell is not None)
    count = bin(occ).count("1")

    while count > 1:
        moves = _iter_moves(state, occ, neighbors, rows, cols)
        if not moves:
            return None
        src_idx, _, _, next_state = max(moves, key=lambda m: m[2])
        state = next_state
        occ ^= 1 << src_idx
        count -= 1

    return state[occ.bit_length() - 1]


class TestSumbreakSolver(unittest.TestCase):
    def test_sample_3x3_with_wildcard(self):
        sample_path = Path(__file__).with_name("sample.txt")
        grid = parse_grid(sample_path.read_text(encoding="utf-8"))

        # Greedy max-value-first gets stuck on sample.txt
        self.assertIsNone(_greedy_max_result_solve(grid))

        # Exact solver finds the optimal single-tile solution
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 32)
        self.assertEqual(len(solutions), 1)
        self.assertEqual(len(solutions[0]), 8)
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=32))

        replayed_value, _ = replay_solution(grid, solutions[0])
        self.assertEqual(replayed_value, 32)

    def test_optimal_max_value_beats_suboptimal_and_greedy(self):
        grid = parse_grid(
            """
            2 2
            +3 x2
            """
        )
        # Naive greedy (picking 2 -> +3 = 5 first) gets stuck
        self.assertIsNone(_greedy_max_result_solve(grid))

        # A valid completing sequence exists that only reaches 11:
        # (0,0)->(0,1)=4, (0,1)->(1,1)=8, (1,1)->(1,0)=11
        suboptimal_moves = [((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0))]
        self.assertTrue(verify_solution(grid, suboptimal_moves, expected_value=11))

        # Optimal solver beats both greedy and suboptimal, reaching 14:
        # (0,1)->(0,0)=4, (0,0)->(1,0)=7, (1,0)->(1,1)=14
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 14)
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=14))

    def test_2x2_simple_merge(self):
        grid = parse_grid(
            """
            1 1
            2 4
            """
        )
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 8)
        self.assertEqual(len(solutions[0]), 3)
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=8))

    def test_direction_matters_for_equal_tiles(self):
        # 1 1 2: dragging (0,0)->(0,1) leaves ". 2 2" (connected -> solvable to 4),
        # while dragging (0,1)->(0,0) leaves "2 . 2" (disconnected -> stuck).
        grid = parse_grid("1 1 2")
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 4)
        self.assertEqual(solutions[0][0], ((0, 0), (0, 1)))
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=4))

        bad_first_move = [((0, 1), (0, 0))]
        self.assertFalse(verify_solution(grid, bad_first_move))

    def test_unsolvable_disconnected_and_mismatched(self):
        disconnected = parse_grid(
            """
            2 . 2
            . . .
            2 _ 2
            """
        )
        self.assertEqual(solve(disconnected), (None, []))

        mismatched = parse_grid(
            """
            2 3
            4 5
            """
        )
        self.assertEqual(solve(mismatched), (None, []))

        # Odd-part / power-of-2 mismatch
        non_pow2 = parse_grid(
            """
            2 4
            . 8
            """
        )
        self.assertEqual(solve(non_pow2), (None, []))

        # Single operator tile cannot end as a numbered tile
        only_op = parse_grid("x2")
        self.assertEqual(solve(only_op), (None, []))

    def test_operator_tokens_and_rules(self):
        for token, expected in (
            ("+2", 5),
            ("x2", 6),
            ("×2", 6),
            ("*2", 6),
            ("-1", 2),
        ):
            grid = parse_grid(f"3 {token}")
            final_value, solutions = solve(grid)
            self.assertEqual(final_value, expected, f"Failed for token {token}")
            self.assertEqual(solutions, [[((0, 0), (0, 1))]])
            self.assertTrue(verify_solution(grid, solutions[0], expected_value=expected))

        # Wildcard cannot merge onto another wildcard, but can drag onto a number tile.
        self.assertIsNone(apply_move(("*", 2), ("+", 3)))
        self.assertEqual(apply_move(("*", 2), 4), 8)
        self.assertEqual(apply_move(("+", 2), 6), 8)
        self.assertEqual(apply_move(("-", 1), 3), 2)

    def test_operator_dragged_onto_number_jan2_live_board(self):
        # 2027-01-02 live LinkedIn Sumbreak board: requires dragging +k onto numbers.
        grid = parse_grid(
            """
            1 1 +1
            +2 3 3
            2 2 +1
            +2 7 7
            """
        )
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 32)
        self.assertEqual(len(solutions[0]), 11)
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=32))

    def test_result_zero_and_negative_not_confused_with_empty(self):
        grid = parse_grid("1 -1 0")
        final_value, solutions = solve(grid)
        self.assertEqual(final_value, 0)
        self.assertTrue(verify_solution(grid, solutions[0], expected_value=0))

    def test_target_early_stop_and_unreachable(self):
        grid = parse_grid(
            """
            2 2
            +3 x2
            """
        )
        val, sols = solve(grid, target=11)
        self.assertEqual(val, 11)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(grid, sols[0], expected_value=11))

        self.assertEqual(solve(grid, target=99), (None, []))

    def test_all_optimal_returns_multiple_sequences(self):
        grid = parse_grid(
            """
            2 2
            2 2
            """
        )
        val, sols = solve(grid, max_solutions=10)
        self.assertEqual(val, 8)
        self.assertGreater(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(grid, sol, expected_value=8))

    def test_comma_and_json_input_with_negative_int(self):
        comma_grid = parse_grid("1,1,2\n2,x2,4\n.,.,.")
        space_grid = parse_grid("1 1 2\n2 x2 4\n_ _ _")
        self.assertEqual(comma_grid, space_grid)

        json_text = json.dumps(
            {
                "grid": [
                    [-2, -2],
                    ["x2", None],
                ]
            }
        )
        json_grid = parse_grid(json_text)
        # -2 + -2 = -4, -4 * 2 = -8
        self.assertEqual(json_grid[0][0], -2)
        self.assertEqual(json_grid[1][0], ("*", 2))
        self.assertIsNone(json_grid[1][1])
        val, sols = solve(json_grid)
        self.assertEqual(val, -8)
        self.assertTrue(verify_solution(json_grid, sols[0], expected_value=-8))

    def test_invalid_inputs(self):
        for bad in (
            "",
            "   \n\n  ",
            "1 2\n3",
            ". .\n. .",
            "1 foo\n2 3",
            '{"rows": [[1, 2]]}',
            '{"grid": []}',
            '{"grid": [[true, 1]]}',
            "{not valid json",
        ):
            with self.assertRaises(ValueError, msg=f"Should reject: {bad!r}"):
                parse_grid(bad)

    def test_verify_solution_rejects_illegal_moves(self):
        grid = parse_grid(
            """
            1 1
            2 4
            """
        )
        # Diagonal move
        self.assertFalse(verify_solution(grid, [((0, 0), (1, 1))]))
        # Unequal merge
        self.assertFalse(verify_solution(grid, [((0, 0), (1, 0))]))
        # Out of bounds
        self.assertFalse(verify_solution(grid, [((0, 0), (-1, 0))]))
        # Incomplete sequence (>1 tile remaining)
        self.assertFalse(verify_solution(grid, [((0, 0), (0, 1))]))
        # Wrong expected value
        self.assertFalse(
            verify_solution(
                grid,
                [((0, 0), (0, 1)), ((0, 1), (1, 0)), ((1, 0), (1, 1))],
                expected_value=99,
            )
        )
        # Moving into empty cell
        g_gap = parse_grid("2 . 2")
        self.assertFalse(verify_solution(g_gap, [((0, 0), (0, 1))]))

    def test_cli_formats(self):
        sample_path = str(Path(__file__).with_name("sample.txt"))

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([sample_path, "--format", "json", "--zero-indexed"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["final_value"], 32)
        self.assertFalse(payload["one_indexed"])
        self.assertEqual(len(payload["solutions"][0]["moves"]), 8)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([sample_path, "--format", "moves"])
        self.assertEqual(rc, 0)
        self.assertIn("Final value: 32", buf.getvalue())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([sample_path, "--format", "steps"])
        self.assertEqual(rc, 0)
        self.assertIn("Initial board:", buf.getvalue())
        self.assertIn("Final value: 32", buf.getvalue())

        # Unreachable target returns exit code 1
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main([sample_path, "--target", "999"])
        self.assertEqual(rc, 1)

        # Bad input via stdin returns exit code 2
        old_stdin = sys.stdin
        sys.stdin = io.StringIO("invalid token\n")
        err = io.StringIO()
        try:
            with redirect_stderr(err):
                rc = main([])
        finally:
            sys.stdin = old_stdin
        self.assertEqual(rc, 2)

    def test_format_helpers(self):
        grid = parse_grid("2 2")
        _, sols = solve(grid)
        self.assertIn("2 + 2 = 4", format_moves(grid, sols[0]))
        self.assertIn("Step 1.", format_steps(grid, sols[0]))


if __name__ == "__main__":
    unittest.main()
