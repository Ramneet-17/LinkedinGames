# LinkedIn Patches Solver

Solves any `R × C` LinkedIn Patches puzzle (Shikaku variant with shape constraints).

## Rules

- Partition the entire grid into axis-aligned rectangles ("patches") with no gaps and no overlaps.
- Every rectangle contains exactly one clue cell.
- Each clue cell has a positive integer **area** (`height × width`) and a **shape constraint**:
  - `S` (`square`, `□`): `width == height`
  - `W` (`wide`, `▭`): `width > height`
  - `T` (`tall`, `▯`): `height > width`
  - `A` (`any` / free): any valid rectangle with `height × width == area`

## Usage

Run with a text/JSON file or via `stdin`:

```bash
python3 solvers/patches/solver.py solvers/patches/sample.txt
```

```bash
python3 solvers/patches/solver.py << 'EOF'
4S . . . 2W .
. . 4A . . 4S
. 4W . . . .
. . . . 4S .
6T . . 6T . .
. . . . . 2W
EOF
```

## Input Formats

### Plain-text grid

Space- or comma-separated tokens (blank lines ignored, case-insensitive):

- `.` or `0`: empty cell
- `<area><shape>`: clue cell (e.g. `4S`, `3W`, `4T`, `6A`)
- `<area>`: clue cell with unrestricted shape (equivalent to `<area>A`)

### JSON

Any input starting with `{` is parsed as JSON:

```json
{
  "rows": 3,
  "cols": 4,
  "clues": [
    {"row": 0, "col": 0, "area": 4, "shape": "square"},
    {"row": 0, "col": 2, "area": 2, "shape": "wide"},
    {"row": 1, "col": 2, "area": 2, "shape": "tall"},
    {"row": 1, "col": 3, "area": 2, "shape": "tall"},
    {"row": 2, "col": 0, "area": 2, "shape": "any"}
  ]
}
```

`"row"` and `"col"` are 0-indexed. `"shape"` is optional (defaults to `"any"`) and accepts `"square"`, `"wide"`, `"tall"`, `"any"` (or `"S"`, `"W"`, `"T"`, `"A"`).

## Options

- `--format board` (default): prints the solved grid with distinct patch IDs and the rectangle summary.
- `--format rects`: prints only the rectangle summary (`[id] clue @ (r, c) -> r:r0..r1, c:c0..c1 (HxW)`).
- `--format json`: prints machine-readable JSON output.
- `--zero-indexed`: output 0-indexed coordinates instead of 1-indexed.
- `--all`: print all solutions (up to 100) if a puzzle isn't unique.

## Tests

```bash
python3 -m unittest solvers.patches.test_solver -v
```
