# LinkedIn Queens Solver

Solves any `N × N` LinkedIn Queens puzzle (1 queen per row, column, and color region, with no two queens touching orthogonally or diagonally).

## Usage

Run with a text file or via `stdin`:

```bash
python3 solvers/queens/solver.py solvers/queens/sample.txt
```

```bash
python3 solvers/queens/solver.py << 'EOF'
AAABB
ABBBB
ACDCB
CCDCB
EEEEE
EOF
```

## Input Format

- Compact grid (one character per region) **or** space-/comma-separated tokens (for multi-character region labels like `R`, `B`, `G`, `P1`, etc.).
- Blank lines are ignored.
- Grid must be square (`N × N`) with exactly `N` distinct region labels.

## Options

- `--format board` (default): prints the solved board (`Q` / `.`) and queen coordinates.
- `--format coords`: prints only the `(row, col)` coordinates.
- `--format json`: prints machine-readable JSON output.
- `--zero-indexed`: output 0-indexed coordinates instead of 1-indexed.
- `--all`: print all solutions (up to 100) if a grid isn't unique.

## Tests

```bash
python3 -m unittest solvers.queens.test_solver -v
```
