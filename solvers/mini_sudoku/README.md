# LinkedIn Mini Sudoku Solver

Solves any `6 × 6` LinkedIn Mini Sudoku puzzle.

## Rules

- `6 × 6` grid using digits `1` through `6`.
- Divided into six **`2 × 3` boxes** (**2 rows tall and 3 columns wide**).
- Every row, every column, and every `2 × 3` box must contain digits `1–6` exactly once.

## Usage

Run with a text file or via `stdin`:

```bash
python3 solvers/mini_sudoku/solver.py solvers/mini_sudoku/sample.txt
```

```bash
python3 solvers/mini_sudoku/solver.py << 'EOF'
...3..
.42..1
..6.2.
.2.5..
1..23.
..4...
EOF
```

## Input Format

- Compact rows using digits `1–6` and `.`, `0`, or `_` for blanks (e.g., `...3..`).
- Space- or comma-separated tokens (e.g., `. . . 3 . .` or `.,.,.,3,.,.`).
- Optional ASCII box-separator lines and characters (`|`, `-`, `+`) and blank lines are ignored.
- Clues must form a valid `6 × 6` grid with no duplicate digits in any row, column, or `2 × 3` box.

## Options

- `--format board` (default): prints the solved `6 × 6` board with `2 × 3` box borders.
- `--format plain`: prints 6 compact lines of digits.
- `--format json`: prints machine-readable JSON output (`size`, `box_shape`, `unique`, `solutions`).
- `--all`: find and print all solutions (up to 100) if a puzzle isn't unique.

When `--all` is not set and multiple solutions exist, a note is printed to `stderr`.

## Tests

```bash
python3 -m unittest solvers.mini_sudoku.test_solver -v
```
