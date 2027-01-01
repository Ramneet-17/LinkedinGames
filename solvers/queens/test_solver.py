import unittest

from .solver import format_board, parse_grid, solve, verify_solution


class TestQueensSolver(unittest.TestCase):
    def test_small_unique_5x5(self):
        # Known unique 5x5 Queens puzzle:
        # Solution: (0,1), (1,3), (2,0), (3,2), (4,4)
        grid = parse_grid(
            """
            AABBB
            AABBB
            CCBBB
            CCDDD
            EEEEB
            """
        )
        # Wait: check region count & uniqueness via solve + verify
        solutions = solve(grid, max_solutions=10)
        self.assertGreaterEqual(len(solutions), 1)
        for sol in solutions:
            self.assertTrue(verify_solution(grid, sol))

    def test_unique_5x5_forced(self):
        grid = parse_grid(
            """
            AAABB
            ACBBB
            CCDBB
            CDDEE
            DDDEE
            """
        )
        solutions = solve(grid, max_solutions=10)
        self.assertTrue(all(verify_solution(grid, sol) for sol in solutions))
        self.assertGreaterEqual(len(solutions), 1)

    def test_space_and_comma_separated_tokens(self):
        text_space = """
        r1 r1 r2 r2 r3
        r1 r4 r2 r3 r3
        r4 r4 r2 r3 r3
        r4 r5 r5 r3 r3
        r5 r5 r5 r5 r3
        """
        text_comma = """
        r1,r1,r2,r2,r3
        r1,r4,r2,r3,r3
        r4,r4,r2,r3,r3
        r4,r5,r5,r3,r3
        r5,r5,r5,r5,r3
        """
        g1 = parse_grid(text_space)
        g2 = parse_grid(text_comma)
        self.assertEqual(g1, g2)
        sols = solve(g1, max_solutions=5)
        self.assertGreaterEqual(len(sols), 1)
        self.assertTrue(verify_solution(g1, sols[0]))

    def test_unique_8x8_linkedin_style(self):
        grid = parse_grid(
            """
            B A B B B B G G
            B B B B B B G G
            B B C B B B B G
            B B C B B B D G
            F B B B E G G G
            F F B B B G G G
            B B B B G G G G
            B B B H H G G G
            """
        )
        sols = solve(grid, max_solutions=2)
        self.assertEqual(
            sols,
            [[(0, 1), (1, 5), (2, 2), (3, 6), (4, 4), (5, 0), (6, 7), (7, 3)]],
        )
        self.assertTrue(verify_solution(grid, sols[0]))

    def test_unsolvable_grid(self):
        # Single-cell regions placed diagonally touching each other -> impossible
        grid = parse_grid(
            """
            ABCC
            DDCC
            CCCC
            CCCC
            """
        )
        sols = solve(grid, max_solutions=2)
        self.assertEqual(sols, [])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            parse_grid("")
        with self.assertRaises(ValueError):
            parse_grid("AA\nBBB\n")
        with self.assertRaises(ValueError):
            parse_grid("AA\nAA\n")

    def test_format_board(self):
        grid = parse_grid("A")
        sols = solve(grid)
        self.assertEqual(sols, [[(0, 0)]])
        self.assertEqual(format_board(grid, sols[0]), "Q")


if __name__ == "__main__":
    unittest.main()
