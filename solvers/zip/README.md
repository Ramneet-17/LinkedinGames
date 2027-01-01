# LinkedIn Zip Solver

Solves any `R × C` LinkedIn Zip puzzle: start at waypoint `1`, move orthogonally through every cell on the grid exactly once (Hamiltonian path), pass through waypoints in strict ascending order `1 -> 2 -> ... -> K`, end at `K`, and never cross optional walls between adjacent cells.

## Usage

Run with a JSON file, a plain text file, or via `stdin`:

```bash
python3 solvers/zip/solver.py solvers/zip/sample.json
python3 solvers/zip/solver.py solvers/zip/sample.txt
```

```bash
python3 solvers/zip/solver.py << 'EOF'
1 . . . 2
. . . . .
4 . . . 3
. . . . .
5 . . . 6
EOF
```

## Input Formats

The solver auto-detects JSON vs. plain text format.

### JSON Format

Coordinates are **0-indexed** by default. Set `"one_indexed": true` to supply 1-indexed coordinates.

```json
{
  "rows": 6,
  "cols": 6,
  "numbers": {
    "1": [0, 0],
    "2": [3, 0],
    "3": [2, 1],
    "4": [1, 3],
    "5": [5, 2],
    "6": [5, 5],
    "7": [2, 4],
    "8": [0, 5]
  },
  "walls": [
    [[1, 1], [1, 2]],
    [[1, 3], [1, 4]]
  ]
}
```

### Plain Text Format

Space-separated rows (`.` or `0` for empty cells, positive integers for waypoints `1..K`), optionally followed by a `walls:` section listing **1-indexed** orthogonally adjacent cell pairs as `r1 c1 r2 c2`:

```text
1 . . . . 8
. . . 4 . .
. 3 . . 7 .
2 . . . . .
. . . . . .
. . 5 . . 6

walls:
2 2 2 3
2 4 2 5
3 3 3 4
3 4 3 5
4 1 4 2
```

## Options

- `--format board` (default): draws the solved grid with step numbers, directional arrows, and walls, plus the step-by-step coordinate path.
- `--format coords`: prints only the ordered `(row, col)` path.
- `--format json`: prints machine-readable JSON output.
- `--zero-indexed`: output 0-indexed coordinates instead of 1-indexed.
- `--all`: find and print all solutions (up to 100) if a puzzle isn't unique.

## Tests

```bash
python3 -m unittest solvers.zip.test_solver -v
```
