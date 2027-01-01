#!/usr/bin/env python3
"""Solver for LinkedIn Mini Sudoku puzzles.

Rules:
- 6 x 6 grid using digits 1 through 6.
- Six 2 x 3 boxes (2 rows tall and 3 columns wide).
- Every row, every column, and every 2 x 3 box must contain 1–6 exactly once.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

SIZE = 6
BOX_ROWS = 2
BOX_COLS = 3
NUM_CELLS = SIZE * SIZE
ALL_DIGITS_MASK = (1 << SIZE) - 1
TARGET_DIGITS = frozenset(range(1, SIZE + 1))

BLANK_CHARS = frozenset({".", "0", "_"})
VALID_DIGITS = frozenset("123456")
VALID_CELL_CHARS = BLANK_CHARS | VALID_DIGITS
SEPARATOR_LINE_RE = re.compile(r"^[\s|+\-=]+$")

Grid = List[List[int]]  # 6x6 matrix; 0 represents an empty cell, 1..6 digits

# Precomputed index mappings for 6x6 grid with 2x3 boxes (2 rows tall, 3 cols wide).
CELL_ROW: Tuple[int, ...] = tuple(idx // SIZE for idx in range(NUM_CELLS))
CELL_COL: Tuple[int, ...] = tuple(idx % SIZE for idx in range(NUM_CELLS))
CELL_BOX: Tuple[int, ...] = tuple(
    (CELL_ROW[idx] // BOX_ROWS) * (SIZE // BOX_COLS) + (CELL_COL[idx] // BOX_COLS)
    for idx in range(NUM_CELLS)
)

ROW_CELLS: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(r * SIZE + c for c in range(SIZE)) for r in range(SIZE)
)
COL_CELLS: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(r * SIZE + c for r in range(SIZE)) for c in range(SIZE)
)
BOX_CELLS: Tuple[Tuple[int, ...], ...] = tuple(
    tuple(
        (br * BOX_ROWS + dr) * SIZE + (bc * BOX_COLS + dc)
        for dr in range(BOX_ROWS)
        for dc in range(BOX_COLS)
    )
    for br in range(SIZE // BOX_ROWS)
    for bc in range(SIZE // BOX_COLS)
)
ALL_UNITS: Tuple[Tuple[Tuple[int, ...], str], ...] = (
    tuple((cells, "row") for cells in ROW_CELLS)
    + tuple((cells, "col") for cells in COL_CELLS)
    + tuple((cells, "box") for cells in BOX_CELLS)
)


def _popcount(x: int) -> int:
    """Return number of set bits (compatible with Python 3.9+)."""
    return bin(x).count("1")


def _parse_token(token: str, row_idx: int, col_idx: int) -> int:
    if len(token) != 1 or token not in VALID_CELL_CHARS:
        raise ValueError(
            f"Invalid symbol {token!r} at row {row_idx + 1}, col {col_idx + 1}. "
            "Expected digit 1-6 or blank ('.', '0', '_')."
        )
    if token in BLANK_CHARS:
        return 0
    return int(token)


def parse_grid(text: str) -> Grid:
    """Parse a 6x6 Mini Sudoku grid from plain text.

    Accepts:
    - Compact rows using digits 1-6 and '.', '0', or '_' for blanks (e.g. "1..4.6").
    - Space- or comma-separated tokens (e.g. "1 . . 4 . 6" or "1,.,.,4,.,6").
    - Optional ASCII box-separator lines and characters ('|', '-', '+').
    """
    raw_lines = text.splitlines()
    grid: Grid = []

    for line in raw_lines:
        stripped = line.strip()
        if not stripped:
            continue
        if SEPARATOR_LINE_RE.match(stripped):
            continue

        # Remove optional vertical/corner separator characters and standalone dashes.
        # Standalone dashes are ignored without altering tokens like "-1".
        cleaned_no_sep = re.sub(
            r"(?:^|(?<=\s))-+(?=\s|$)",
            "",
            stripped.replace("|", " ").replace("+", " "),
        )
        if not cleaned_no_sep.strip():
            continue

        if "," in stripped:
            parts = re.split(r"[,|+]+", stripped)
            tokens = [tok.strip() for tok in parts if tok.strip() and not SEPARATOR_LINE_RE.match(tok)]
        elif any(ch.isspace() for ch in stripped.replace("|", "").replace("+", "").strip()):
            tokens = cleaned_no_sep.split()
            if len(tokens) == 2 and all(len(t) == BOX_COLS for t in tokens):
                tokens = list(tokens[0] + tokens[1])
        else:
            tokens = list(stripped.replace("|", "").replace("+", ""))

        row_idx = len(grid)
        if len(tokens) != SIZE:
            raise ValueError(
                f"Expected {SIZE} columns in row {row_idx + 1}, found {len(tokens)}: {tokens!r}"
            )
        grid.append(
            [_parse_token(tok, row_idx, col_idx) for col_idx, tok in enumerate(tokens)]
        )

    if not grid:
        raise ValueError("Input grid is empty.")

    validate_grid(grid)
    return grid


def _is_valid_cell_int(value: object, allow_zero: bool) -> bool:
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    low = 0 if allow_zero else 1
    return low <= value <= SIZE


def validate_grid(grid: Grid) -> None:
    """Validate 6x6 dimensions, cell values, and absence of duplicate clues."""
    if len(grid) != SIZE:
        raise ValueError(f"Grid must have {SIZE} rows, found {len(grid)}.")

    for r, row in enumerate(grid):
        if len(row) != SIZE:
            raise ValueError(
                f"Grid must be {SIZE}x{SIZE}, but row {r + 1} has {len(row)} columns."
            )
        for c, val in enumerate(row):
            if not _is_valid_cell_int(val, allow_zero=True):
                raise ValueError(
                    f"Invalid value {val!r} at row {r + 1}, col {c + 1}. "
                    "Expected integer in 0..6."
                )

    row_masks = [0] * SIZE
    col_masks = [0] * SIZE
    box_masks = [0] * SIZE

    for r in range(SIZE):
        for c in range(SIZE):
            val = grid[r][c]
            if val == 0:
                continue
            bit = 1 << (val - 1)
            b = (r // BOX_ROWS) * (SIZE // BOX_COLS) + (c // BOX_COLS)
            if row_masks[r] & bit:
                raise ValueError(f"Duplicate clue {val} in row {r + 1}.")
            if col_masks[c] & bit:
                raise ValueError(f"Duplicate clue {val} in column {c + 1}.")
            if box_masks[b] & bit:
                raise ValueError(f"Duplicate clue {val} in 2x3 box {b + 1}.")
            row_masks[r] |= bit
            col_masks[c] |= bit
            box_masks[b] |= bit


def _to_grid(board: Sequence[int]) -> Grid:
    return [list(board[r * SIZE : (r + 1) * SIZE]) for r in range(SIZE)]


def solve(grid: Grid, max_solutions: int = 2) -> List[Grid]:
    """Solve a LinkedIn Mini Sudoku puzzle and return up to `max_solutions` solutions."""
    validate_grid(grid)
    if max_solutions <= 0:
        return []

    init_board = [0] * NUM_CELLS
    init_row = [0] * SIZE
    init_col = [0] * SIZE
    init_box = [0] * SIZE
    init_empty = 0

    for r in range(SIZE):
        for c in range(SIZE):
            idx = r * SIZE + c
            val = grid[r][c]
            if val == 0:
                init_empty |= 1 << idx
            else:
                bit = 1 << (val - 1)
                b = CELL_BOX[idx]
                init_board[idx] = val
                init_row[r] |= bit
                init_col[c] |= bit
                init_box[b] |= bit

    solutions: List[Grid] = []

    def place(
        idx: int,
        digit_bit: int,
        board: List[int],
        row_masks: List[int],
        col_masks: List[int],
        box_masks: List[int],
    ) -> bool:
        r = CELL_ROW[idx]
        c = CELL_COL[idx]
        b = CELL_BOX[idx]
        if (row_masks[r] | col_masks[c] | box_masks[b]) & digit_bit:
            return False
        board[idx] = digit_bit.bit_length()
        row_masks[r] |= digit_bit
        col_masks[c] |= digit_bit
        box_masks[b] |= digit_bit
        return True

    def propagate(
        board: List[int],
        row_masks: List[int],
        col_masks: List[int],
        box_masks: List[int],
        empty_mask: int,
    ) -> Optional[int]:
        """Apply naked-single and hidden-single propagation until fixed point.

        Returns the updated `empty_mask`, or None if a contradiction is found.
        """
        while empty_mask:
            progress = False

            # Naked singles: any empty cell with 0 candidates fails, 1 candidate is forced.
            bits = empty_mask
            while bits:
                lsb = bits & -bits
                idx = lsb.bit_length() - 1
                bits ^= lsb

                r = CELL_ROW[idx]
                c = CELL_COL[idx]
                b = CELL_BOX[idx]
                cand = ALL_DIGITS_MASK & ~(row_masks[r] | col_masks[c] | box_masks[b])
                if cand == 0:
                    return None
                if cand & (cand - 1) == 0:
                    if not place(idx, cand, board, row_masks, col_masks, box_masks):
                        return None
                    empty_mask ^= lsb
                    progress = True

            if progress:
                continue

            # Hidden singles: any missing digit in a row/col/box with 0 spots fails, 1 spot is forced.
            for cells, kind in ALL_UNITS:
                if kind == "row":
                    used = row_masks[CELL_ROW[cells[0]]]
                elif kind == "col":
                    used = col_masks[CELL_COL[cells[0]]]
                else:
                    used = box_masks[CELL_BOX[cells[0]]]

                missing = ALL_DIGITS_MASK & ~used
                if missing == 0:
                    continue

                seen_once = 0
                seen_twice = 0
                cell_cands: List[Tuple[int, int]] = []
                for idx in cells:
                    cell_bit = 1 << idx
                    if not (empty_mask & cell_bit):
                        continue
                    r = CELL_ROW[idx]
                    c = CELL_COL[idx]
                    b = CELL_BOX[idx]
                    cand = ALL_DIGITS_MASK & ~(row_masks[r] | col_masks[c] | box_masks[b])
                    if cand == 0:
                        return None
                    seen_twice |= seen_once & cand
                    seen_once |= cand
                    cell_cands.append((idx, cand))

                if (seen_once & missing) != missing:
                    return None

                unique_digits = seen_once & ~seen_twice & missing
                while unique_digits:
                    d_lsb = unique_digits & -unique_digits
                    unique_digits ^= d_lsb

                    placed_one = False
                    for idx, cand in cell_cands:
                        if cand & d_lsb:
                            cell_bit = 1 << idx
                            if empty_mask & cell_bit:
                                if not place(idx, d_lsb, board, row_masks, col_masks, box_masks):
                                    return None
                                empty_mask ^= cell_bit
                                progress = True
                            elif board[idx] != d_lsb.bit_length():
                                return None
                            placed_one = True
                            break
                    if not placed_one:
                        return None

                if progress:
                    break

            if not progress:
                break

        return empty_mask

    def backtrack(
        board: List[int],
        row_masks: List[int],
        col_masks: List[int],
        box_masks: List[int],
        empty_mask: int,
    ) -> None:
        if len(solutions) >= max_solutions:
            return

        updated_empty = propagate(board, row_masks, col_masks, box_masks, empty_mask)
        if updated_empty is None:
            return
        empty_mask = updated_empty

        if empty_mask == 0:
            solutions.append(_to_grid(board))
            return

        # Choose empty cell with Minimum Remaining Values (MRV).
        best_idx = -1
        best_cand = 0
        best_count = SIZE + 1

        bits = empty_mask
        while bits:
            lsb = bits & -bits
            idx = lsb.bit_length() - 1
            bits ^= lsb

            r = CELL_ROW[idx]
            c = CELL_COL[idx]
            b = CELL_BOX[idx]
            cand = ALL_DIGITS_MASK & ~(row_masks[r] | col_masks[c] | box_masks[b])
            count = _popcount(cand)
            if count < best_count:
                best_count = count
                best_idx = idx
                best_cand = cand
                if count == 2:
                    break

        best_bit = 1 << best_idx
        while best_cand and len(solutions) < max_solutions:
            d_lsb = best_cand & -best_cand
            best_cand ^= d_lsb

            nb = board[:]
            nr = row_masks[:]
            nc = col_masks[:]
            nbox = box_masks[:]
            place(best_idx, d_lsb, nb, nr, nc, nbox)
            backtrack(nb, nr, nc, nbox, empty_mask ^ best_bit)

    backtrack(init_board, init_row, init_col, init_box, init_empty)
    return solutions


def verify_solution(puzzle: Grid, solved: Grid) -> bool:
    """Independently verify clues are preserved and all rows/cols/2x3 boxes have 1-6."""
    if len(puzzle) != SIZE or len(solved) != SIZE:
        return False

    for r in range(SIZE):
        if len(puzzle[r]) != SIZE or len(solved[r]) != SIZE:
            return False
        for c in range(SIZE):
            p_val = puzzle[r][c]
            s_val = solved[r][c]
            if not _is_valid_cell_int(p_val, allow_zero=True):
                return False
            if not _is_valid_cell_int(s_val, allow_zero=False):
                return False
            if p_val != 0 and s_val != p_val:
                return False

    for r in range(SIZE):
        if frozenset(solved[r]) != TARGET_DIGITS:
            return False

    for c in range(SIZE):
        if frozenset(solved[r][c] for r in range(SIZE)) != TARGET_DIGITS:
            return False

    for br in range(0, SIZE, BOX_ROWS):
        for bc in range(0, SIZE, BOX_COLS):
            box_vals = {
                solved[r][c]
                for r in range(br, br + BOX_ROWS)
                for c in range(bc, bc + BOX_COLS)
            }
            if box_vals != TARGET_DIGITS:
                return False

    return True


def format_board(grid: Grid) -> str:
    """Render a 6x6 Mini Sudoku grid with 2x3 box borders."""
    border = "+-------+-------+"
    lines = [border]
    for r in range(SIZE):
        left = " ".join(str(v) if v else "." for v in grid[r][:BOX_COLS])
        right = " ".join(str(v) if v else "." for v in grid[r][BOX_COLS:])
        lines.append(f"| {left} | {right} |")
        if (r + 1) % BOX_ROWS == 0:
            lines.append(border)
    return "\n".join(lines)


def format_plain(grid: Grid) -> str:
    """Render a 6x6 Mini Sudoku grid as 6 compact lines of digits."""
    return "\n".join("".join(str(v) if v else "." for v in row) for row in grid)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Mini Sudoku (6x6, 2x3 boxes) puzzle from a file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle text file. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--format",
        choices=("board", "plain", "json"),
        default="board",
        help="Output format (default: board).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="find_all",
        help="Find and print all solutions (up to 100).",
    )
    args = parser.parse_args(argv)

    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    else:
        text = sys.stdin.read()

    try:
        grid = parse_grid(text)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    limit = 100 if args.find_all else 2
    solutions = solve(grid, max_solutions=limit)

    if not solutions:
        print("No solution found.", file=sys.stderr)
        return 1

    if args.format == "json":
        payload = {
            "size": SIZE,
            "box_shape": [BOX_ROWS, BOX_COLS],
            "unique": len(solutions) == 1,
            "solutions": solutions,
        }
        print(json.dumps(payload, indent=2))
        return 0

    to_show = solutions if args.find_all else solutions[:1]
    for i, sol in enumerate(to_show, start=1):
        if len(to_show) > 1:
            print(f"--- Solution {i} ---")
        if args.format == "plain":
            print(format_plain(sol))
        else:
            print(format_board(sol))

    if not args.find_all and len(solutions) > 1:
        print(
            "\nNote: Multiple valid solutions exist for this grid (run with --all to inspect).",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
