# LinkedIn Wend Solver

Solves any `R × C` LinkedIn Wend puzzle (exact tiling of all active letter cells into orthogonally snaking words matching the given target lengths).

## Rules

- Grid of letters (`R × C`) with optional blocked/wall cells (`#`, `.`, or `_`).
- Target word lengths (e.g. `5 5 5 6`) whose sum equals the number of active letter cells.
- Each word is formed by a simple path of orthogonally adjacent letter cells (up/down/left/right only; no diagonals; no reusing a tile within a word; no passing through blocked cells).
- **Exact tiling**: every active letter tile belongs to exactly one word (no leftovers, no overlaps).

## Usage

Run with a text/JSON file or via `stdin`:

```bash
python3 solvers/wend/solver.py solvers/wend/sample.txt
```

```bash
python3 solvers/wend/solver.py << 'EOF'
CLOUG
A##DA
PPLER
#GERD
TI#NE

lengths: 5 5 5 6
EOF
```

JSON input is also accepted:

```bash
python3 solvers/wend/solver.py --words CLOUD,APPLE,TIGER,GARDEN << 'EOF'
{"grid": ["CLOUG", "A##DA", "PPLER", "#GERD", "TI#NE"], "lengths": [5, 5, 5, 6]}
EOF
```

## Input Format

- **Plain text**:
  - Compact rows (e.g. `CLOUG`) **or** space-/comma-separated tokens (e.g. `C L O U G`).
  - Use `#`, `.`, or `_` for blocked/wall cells.
  - Blank lines are ignored.
  - Specify target lengths with `lengths: 5 5 5 6` (or `lengths: 5, 5, 5, 6`), or pass `--lengths 5,5,5,6` on the CLI.
- **JSON** (when input starts with `{`):
  - `{"grid": [...], "lengths": [...]}` where `grid` is a list of row strings or a list of character lists.
  - `lengths` may be omitted if `--lengths` is passed on the CLI.

## Dictionary Options

- Default fallback: `/usr/share/dict/words` (keeps only pure ASCII `a-z` words, uppercased and filtered to the target word lengths).
- `--dict PATH`: use a custom word list file (one word per line). Recommended if the system dictionary produces extra obscure-word tilings.
- `--words w1,w2,...`: provide an explicit comma-separated candidate word list (overrides `--dict`; handy for testing or custom word banks).

## Options

- `--lengths LENGTHS`: target word lengths (comma- or space-separated, overrides input file).
- `--dict PATH`: path to a word list file (default: `/usr/share/dict/words`).
- `--words WORDS`: comma-separated candidate words (overrides `--dict`).
- `--format board` (default): prints the solved board labeled with word index + letter and the word path list.
- `--format words`: prints only the words with their path coordinates.
- `--format json`: prints machine-readable JSON output.
- `--zero-indexed`: output 0-indexed coordinates instead of 1-indexed.
- `--max-solutions N`: find and print up to `N` solutions (default: 1, with a note on stderr if more exist).
- `--all`: find and print multiple solutions (up to 20).

## Tests

```bash
python3 -m unittest solvers.wend.test_solver -v
```
