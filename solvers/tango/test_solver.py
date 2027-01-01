import unittest

from .solver import format_board, parse_puzzle, solve, verify_solution


class TestTangoSolver(unittest.TestCase):
    def test_4x4_with_edges_unique(self):
        puzzle = parse_puzzle(
            """
            S . . .
            . . . .
            . . . .
            . . . M

            edges:
            1 1 1 2 x
            1 3 1 4 x
            2 2 3 2 x
            """
        )
        sols = solve(puzzle, max_solutions=5)
        self.assertGreaterEqual(len(sols), 1)
        for sol in sols:
            self.assertTrue(verify_solution(puzzle, sol))

    def test_6x6_linkedin_live_style_json(self):
        puzzle = parse_puzzle(
            """
            {
              "grid": [
                "SSM...",
                "SMM...",
                "M.....",
                "M.....",
                "......",
                "......"
              ],
              "edges": [
                {"a": [2, 5], "b": [3, 5], "kind": "x"},
                {"a": [4, 3], "b": [5, 3], "kind": "x"},
                {"a": [4, 4], "b": [5, 4], "kind": "x"},
                {"a": [4, 5], "b": [5, 5], "kind": "="}
              ]
            }
            """
        )
        sols = solve(puzzle, max_solutions=2)
        self.assertEqual(len(sols), 1)
        self.assertTrue(verify_solution(puzzle, sols[0]))

    def test_unsolvable_three_in_a_row(self):
        puzzle = parse_puzzle("S S S .\n. . . .\n. . . .\n. . . .\n")
        self.assertEqual(solve(puzzle), [])

    def test_unsolvable_conflicting_edge(self):
        puzzle = parse_puzzle(
            """
            S S . .
            . . . .
            . . . .
            . . . .

            edges:
            1 1 1 2 x
            """
        )
        self.assertEqual(solve(puzzle), [])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            parse_puzzle("")
        with self.assertRaises(ValueError):
            parse_puzzle("S M .\n. . .\n. . .\n")  # odd size
        with self.assertRaises(ValueError):
            parse_puzzle("S . . .\n. . . .\n. . . .\n. . . .\nedges:\n1 1 2 2 =\n")  # diagonal edge

    def test_verify_solution_catches_violations(self):
        puzzle = parse_puzzle("....\n....\n....\n....\n")
        sol = solve(puzzle)[0]
        self.assertTrue(verify_solution(puzzle, sol))
        bad = [row[:] for row in sol]
        bad[0][0] = "M" if bad[0][0] == "S" else "S"
        self.assertFalse(verify_solution(puzzle, bad))

    def test_format_board(self):
        puzzle = parse_puzzle("S M\nM S\n")
        sol = solve(puzzle)[0]
        self.assertEqual(format_board(sol), "S M\nM S")


if __name__ == "__main__":
    unittest.main()
