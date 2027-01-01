# LinkedIn Sumbreak Solver

Solves LinkedIn **Sumbreak** puzzles by finding an exact sequence of orthogonal merges that reduces the board to a single numbered tile with the **maximum achievable value** (or reaches a specified `--target`).

## Rules

- The grid contains numbered tiles, optional operator/wildcard tiles (`+k`, `xk`/`×k`/`*k`, `-k`), and optional empty cells (`.` or `_`).
- Valid orthogonal moves only (Up, Down, Left, Right; no diagonals, no merging across empty gaps, no sliding or gravity):
  - Drag a number tile `a` onto an adjacent equal number tile `a` → target becomes `a + a`, source becomes empty.
  - Drag a number tile `n` onto an adjacent operator tile:
    - `+k` → target becomes `n + k`, source becomes empty.
    - `xk` / `×k` / `*k` → target becomes `n * k`, source becomes empty.
    - `-k` → target becomes `n - k`, source becomes empty.
  - Operator tiles cannot initiate a move.
- Empty spaces remain empty.
- Goal: reduce the board until **1 numbered tile** remains, maximizing its value.

## Usage

Run with a text/JSON file or via `stdin`:

```bash
python3 solvers/sumbreak/solver.py solvers/sumbreak/sample.txt
```

```bash
python3 solvers/sumbreak/solver.py << 'EOF'
2 2 1
4 x2 1
8 4 2
EOF
```

## Input Format

- **Plain text**: space- or comma-separated rows containing:
  - integers (e.g. `1`, `2`, `4`, `8`)
  - operator tokens (`+2`, `x2`, `×2`, `*2`, `-1`)
  - empty cells (`.` or `_`)
- **JSON**: `{"grid": [[2, 2], ["+3", "x2"]]}` where integers (including negatives) are number tiles, `null`/`.`/`_` are empty cells, and strings like `"+2"`, `"x2"`, `"-1"` are operator tiles.
- Blank lines are ignored in plain text input. Grid must be rectangular, non-empty, and contain at least 1 tile.

## Options

- `--format steps` (default): prints initial board, step-by-step moves with intermediate boards, and final value/position.
- `--format moves`: prints compact move list and final value/position.
- `--format json`: prints machine-readable JSON output.
- `--zero-indexed`: output 0-indexed `(row, col)` coordinates instead of 1-indexed.
- `--target N`: stop early once a 1-tile solution with exact value `N` is found (exits with status `1` if unreachable).
- `--all-optimal`: list multiple optimal sequences (capped at 20).

## Tests

```bash
python3 -m unittest solvers.sumbreak.test_solver -v
```
