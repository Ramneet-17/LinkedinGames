# LinkedIn Tango Solver

Solves any even `N × N` (standard `6 × 6`) LinkedIn Tango puzzle:
- Each row and column has exactly `N/2` Suns (`S`) and `N/2` Moons (`M`).
- No three identical symbols consecutively (horizontally or vertically).
- Adjacent edge constraints: `=` (same) and `x` (opposite).

## Usage

```bash
python3 solvers/tango/solver.py solvers/tango/sample.json
```

## Options

- `--format board` (default): prints `S` / `M` grid.
- `--format plain`: compact lines without spaces.
- `--format json`: machine-readable JSON output.
- `--all`: print all solutions (up to 100).

## Tests

```bash
python3 -m unittest solvers.tango.test_solver -v
```
