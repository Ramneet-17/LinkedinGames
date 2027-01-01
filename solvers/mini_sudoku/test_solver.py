import json
import unittest
from pathlib import Path

from .solver import (
    format_board,
    format_plain,
    main,
    parse_grid,
    solve,
    verify_solution,
)

SAMPLE_PATH = Path(__file__).with_name("sample.txt")

EXPECTED_SAMPLE_SOLUTION = [
    [6, 5, 1, 3, 4, 2],
    [3, 4, 2, 6, 5, 1],
    [5, 1, 6, 4, 2, 3],
    [4, 2, 3, 5, 1, 6],
    [1, 6, 5, 2, 3, 4],
    [2, 3, 4, 1, 6, 5],
]


class TestMiniSudokuSolver(unittest.TestCase):
    def test_sample_unique_6x6(self):
        puzzle = parse_grid(SAMPLE_PATH.read_text(encoding="utf-8"))
        solutions = solve(puzzle, max_solutions=2)
        self.assertEqual(solutions, [EXPECTED_SAMPLE_SOLUTION])
        self.assertTrue(verify_solution(puzzle, solutions[0]))

    def test_input_format_variants(self):
        compact_dot = """
        ...3..
        .42..1
        ..6.2.
        .2.5..
        1..23.
        ..4...
        """
        compact_zero_underscore = """
        0003__
        0420_1
        __6020
        02_500
        10023_
        __4000
        """
        spaced = """
        . . . 3 . .
        . 4 2 . . 1
        . . 6 . 2 .
        . 2 . 5 . .
        1 . . 2 3 .
        . . 4 . . .
        """
        comma_separated = """
        .,.,.,3,.,.
        .,4,2,.,.,1
        .,.,6,.,2,.
        .,2,.,5,.,.
        1,.,.,2,3,.
        .,.,4,.,.,.
        """
        ascii_boxes = """
        +-------+-------+
        | . . . | 3 . . |
        | . 4 2 | . . 1 |
        +-------+-------+
        | . . 6 | . 2 . |
        | . 2 . | 5 . . |
        +-------+-------+
        | 1 . . | 2 3 . |
        | . . 4 | . . . |
        +-------+-------+
        """
        compact_with_pipes = """
        |...|3..|
        |.42|..1|
        |---|---|
        |..6|.2.|
        |.2.|5..|
        |---+---|
        |1..|23.|
        |..4|...|
        """
        expected = parse_grid(compact_dot)
        for text in (
            compact_zero_underscore,
            spaced,
            comma_separated,
            ascii_boxes,
            compact_with_pipes,
        ):
            self.assertEqual(parse_grid(text), expected)

        # Also accept standalone dash separators without allowing negative digits.
        spaced_with_dash = """
        . . . - 3 . .
        . 4 2 - . . 1
        ------+------
        . . 6 - . 2 .
        . 2 . - 5 . .
        ------+------
        1 . . - 2 3 .
        . . 4 - . . .
        """
        self.assertEqual(parse_grid(spaced_with_dash), expected)

    def test_unsolvable_valid_clue_puzzle(self):
        # No direct row/col/2x3-box clue conflict, yet cell (0,0)=5 contradicts
        # the unique solution (which requires (0,0)=6).
        puzzle = parse_grid(
            """
            +-------+-------+
            | 5 . . | 3 . . |
            | . 4 2 | . . 1 |
            +-------+-------+
            | . . 6 | . 2 . |
            | . 2 . | 5 . . |
            +-------+-------+
            | 1 . . | 2 3 . |
            | . . 4 | . . . |
            +-------+-------+
            """
        )
        self.assertEqual(solve(puzzle, max_solutions=2), [])

    def test_conflicting_clue_validation(self):
        # Duplicate in row
        with self.assertRaisesRegex(ValueError, "row 1"):
            parse_grid(
                """
                1 1 . . . .
                . . . . . .
                . . . . . .
                . . . . . .
                . . . . . .
                . . . . . .
                """
            )

        # Duplicate in column
        with self.assertRaisesRegex(ValueError, "column 3"):
            parse_grid(
                """
                . . 4 . . .
                . . . . . .
                . . . . . .
                . . 4 . . .
                . . . . . .
                . . . . . .
                """
            )

        # Duplicate in 2x3 box (different row and column, same 2x3 box!)
        with self.assertRaisesRegex(ValueError, "2x3 box 1"):
            parse_grid(
                """
                6 . . . . .
                . . 6 . . .
                . . . . . .
                . . . . . .
                . . . . . .
                . . . . . .
                """
            )

        # Verify 2x3 (not 3x2) box boundaries: (0,2) and (2,0) are NOT in same 2x3 box.
        valid_2x3 = parse_grid(
            """
            . . 6 . . .
            . . . . . .
            6 . . . . .
            . . . . . .
            . . . . . .
            . . . . . .
            """
        )
        self.assertEqual(valid_2x3[0][2], 6)
        self.assertEqual(valid_2x3[2][0], 6)

    def test_wrong_dimensions_and_invalid_symbols(self):
        with self.assertRaises(ValueError):
            parse_grid("")
        # Only 5 rows
        with self.assertRaises(ValueError):
            parse_grid("......\n" * 5)
        # 7 rows
        with self.assertRaises(ValueError):
            parse_grid("......\n" * 7)
        # Wrong column count
        with self.assertRaises(ValueError):
            parse_grid(".....\n" + "......\n" * 5)
        # Invalid digit 7
        with self.assertRaises(ValueError):
            parse_grid("123457\n" + "......\n" * 5)
        # Negative digit token
        with self.assertRaises(ValueError):
            parse_grid("1 2 3 4 5 -1\n" + ". . . . . .\n" * 5)
        # Letter token
        with self.assertRaises(ValueError):
            parse_grid("12345a\n" + "......\n" * 5)

    def test_multiple_solutions_detection(self):
        # Removing one clue from the sample or using a nearly empty board yields multiple solutions.
        puzzle = parse_grid(
            """
            1 2 3 4 5 6
            . . . . . .
            . . . . . .
            . . . . . .
            . . . . . .
            . . . . . .
            """
        )
        sols_two = solve(puzzle, max_solutions=2)
        self.assertEqual(len(sols_two), 2)
        self.assertNotEqual(sols_two[0], sols_two[1])
        for sol in sols_two:
            self.assertTrue(verify_solution(puzzle, sol))

        sols_many = solve(puzzle, max_solutions=10)
        self.assertEqual(len(sols_many), 10)
        for sol in sols_many:
            self.assertTrue(verify_solution(puzzle, sol))

    def test_verify_solution_checks(self):
        puzzle = parse_grid(SAMPLE_PATH.read_text(encoding="utf-8"))
        self.assertTrue(verify_solution(puzzle, EXPECTED_SAMPLE_SOLUTION))

        # Altered clue fails
        altered_clue = [row[:] for row in EXPECTED_SAMPLE_SOLUTION]
        altered_clue[0][3] = 4
        self.assertFalse(verify_solution(puzzle, altered_clue))

        # Valid rows/cols but invalid 2x3 boxes must fail!
        # Cyclic Latin square: each row & col has 1-6, but 2x3 boxes contain duplicates.
        latin_not_sudoku = [
            [1, 2, 3, 4, 5, 6],
            [2, 3, 4, 5, 6, 1],
            [3, 4, 5, 6, 1, 2],
            [4, 5, 6, 1, 2, 3],
            [5, 6, 1, 2, 3, 4],
            [6, 1, 2, 3, 4, 5],
        ]
        empty = [[0] * 6 for _ in range(6)]
        self.assertFalse(verify_solution(empty, latin_not_sudoku))

        # Missing digit (contains 0) fails
        incomplete = [row[:] for row in EXPECTED_SAMPLE_SOLUTION]
        incomplete[5][5] = 0
        self.assertFalse(verify_solution(empty, incomplete))

        # Wrong dimensions fails
        self.assertFalse(verify_solution(empty, EXPECTED_SAMPLE_SOLUTION[:5]))

    def test_formatters(self):
        expected_board = "\n".join(
            [
                "+-------+-------+",
                "| 6 5 1 | 3 4 2 |",
                "| 3 4 2 | 6 5 1 |",
                "+-------+-------+",
                "| 5 1 6 | 4 2 3 |",
                "| 4 2 3 | 5 1 6 |",
                "+-------+-------+",
                "| 1 6 5 | 2 3 4 |",
                "| 2 3 4 | 1 6 5 |",
                "+-------+-------+",
            ]
        )
        self.assertEqual(format_board(EXPECTED_SAMPLE_SOLUTION), expected_board)
        self.assertEqual(
            format_plain(EXPECTED_SAMPLE_SOLUTION),
            "651342\n342651\n516423\n423516\n165234\n234165",
        )

    def test_cli_json_output(self):
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main([str(SAMPLE_PATH), "--format", "json"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["size"], 6)
        self.assertEqual(payload["box_shape"], [2, 3])
        self.assertTrue(payload["unique"])
        self.assertEqual(payload["solutions"], [EXPECTED_SAMPLE_SOLUTION])


if __name__ == "__main__":
    unittest.main()
