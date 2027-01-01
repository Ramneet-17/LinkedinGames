#!/usr/bin/env python3
"""Solver for LinkedIn Queens puzzles.

Rules:
- N x N grid divided into N color regions.
- Place exactly one queen in each row, column, and region.
- No two queens may touch, orthogonally or diagonally.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

Grid = List[List[str]]
Solution = List[Tuple[int, int]]  # Sorted by row: (row, col), 0-indexed


def parse_grid(text: str) -> Grid:
    """Parse a Queens board from plain text.

    Accepts either:
    - Compact rows of single characters (e.g. "AAABB")
    - Whitespace- or comma-separated tokens (e.g. "R R B G G")
    """
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not raw_lines:
        raise ValueError("Input grid is empty.")

    grid: Grid = []
    for line in raw_lines:
        if "," in line:
            tokens = [tok.strip() for tok in line.split(",") if tok.strip()]
        elif any(ch.isspace() for ch in line):
            tokens = line.split()
        else:
            tokens = list(line)
        grid.append(tokens)

    validate_grid(grid)
    return grid


def validate_grid(grid: Grid) -> None:
    """Validate grid dimensions and region count."""
    n = len(grid)
    if n == 0:
        raise ValueError("Grid cannot be empty.")

    for r, row in enumerate(grid):
        if len(row) != n:
            raise ValueError(
                f"Grid must be square ({n}x{n}), but row {r + 1} has {len(row)} columns."
            )

    regions = {cell for row in grid for cell in row}
    if len(regions) != n:
        raise ValueError(
            f"Expected {n} distinct regions for a {n}x{n} grid, found {len(regions)}: "
            f"{sorted(regions)}"
        )


def _popcount(x: int) -> int:
    """Return number of set bits (compatible with Python 3.9+)."""
    return bin(x).count("1")


def _build_masks(
    grid: Grid,
) -> Tuple[int, List[int], List[int], List[int], List[int], List[int]]:
    """Precompute bitmasks for rows, columns, regions, and cell conflicts."""
    n = len(grid)
    total = n * n

    region_to_id: Dict[str, int] = {}
    cell_region: List[int] = [0] * total
    row_masks = [0] * n
    col_masks = [0] * n
    reg_masks = [0] * n

    for r in range(n):
        for c in range(n):
            idx = r * n + c
            bit = 1 << idx
            label = grid[r][c]
            if label not in region_to_id:
                region_to_id[label] = len(region_to_id)
            rid = region_to_id[label]
            cell_region[idx] = rid
            row_masks[r] |= bit
            col_masks[c] |= bit
            reg_masks[rid] |= bit

    conflict_masks = [0] * total
    for r in range(n):
        for c in range(n):
            idx = r * n + c
            rid = cell_region[idx]
            mask = row_masks[r] | col_masks[c] | reg_masks[rid]
            for dr in (-1, 0, 1):
                nr = r + dr
                if 0 <= nr < n:
                    for dc in (-1, 0, 1):
                        nc = c + dc
                        if 0 <= nc < n:
                            mask |= 1 << (nr * n + nc)
            conflict_masks[idx] = mask

    return n, cell_region, row_masks, col_masks, reg_masks, conflict_masks


def solve(grid: Grid, max_solutions: int = 2) -> List[Solution]:
    """Solve a LinkedIn Queens grid and return up to `max_solutions` solutions."""
    validate_grid(grid)
    n, cell_region, row_masks, col_masks, reg_masks, conflict_masks = _build_masks(grid)
    all_cells = (1 << (n * n)) - 1
    full_mask = (1 << n) - 1

    solutions: List[Solution] = []

    def place(
        idx: int,
        avail: int,
        rows_left: int,
        cols_left: int,
        regs_left: int,
        placed: List[int],
    ) -> Tuple[int, int, int, int]:
        r, c = divmod(idx, n)
        rid = cell_region[idx]
        placed.append(idx)
        avail &= ~conflict_masks[idx]
        rows_left &= ~(1 << r)
        cols_left &= ~(1 << c)
        regs_left &= ~(1 << rid)
        return avail, rows_left, cols_left, regs_left

    def propagate(
        avail: int,
        rows_left: int,
        cols_left: int,
        regs_left: int,
        placed: List[int],
    ) -> Optional[Tuple[int, int, int, int, int]]:
        """Apply single-candidate forced moves and pick the best MRV domain mask.

        Returns None on contradiction, or (avail, rows_left, cols_left, regs_left, branch_mask)
        where branch_mask == 0 means all queens have been placed.
        """
        while True:
            if rows_left == 0:
                return avail, rows_left, cols_left, regs_left, 0

            forced_cell = -1
            best_mask = 0
            best_count = n * n + 1

            for group_bits, masks in (
                (rows_left, row_masks),
                (cols_left, col_masks),
                (regs_left, reg_masks),
            ):
                bits = group_bits
                while bits:
                    lsb = bits & -bits
                    i = lsb.bit_length() - 1
                    bits ^= lsb

                    cand = avail & masks[i]
                    if cand == 0:
                        return None
                    if cand & (cand - 1) == 0:
                        forced_cell = cand.bit_length() - 1
                        break

                    count = _popcount(cand)
                    if count < best_count:
                        best_count = count
                        best_mask = cand
                if forced_cell != -1:
                    break

            if forced_cell != -1:
                avail, rows_left, cols_left, regs_left = place(
                    forced_cell, avail, rows_left, cols_left, regs_left, placed
                )
                continue

            return avail, rows_left, cols_left, regs_left, best_mask

    def backtrack(
        avail: int,
        rows_left: int,
        cols_left: int,
        regs_left: int,
        placed: List[int],
    ) -> None:
        if len(solutions) >= max_solutions:
            return

        checkpoint = len(placed)
        state = propagate(avail, rows_left, cols_left, regs_left, placed)
        if state is None:
            del placed[checkpoint:]
            return

        avail, rows_left, cols_left, regs_left, branch_mask = state
        if branch_mask == 0:
            coords = sorted(divmod(idx, n) for idx in placed)
            solutions.append(coords)
            del placed[checkpoint:]
            return

        bits = branch_mask
        while bits and len(solutions) < max_solutions:
            lsb = bits & -bits
            idx = lsb.bit_length() - 1
            bits ^= lsb

            branch_checkpoint = len(placed)
            na, nr, nc, nreg = place(idx, avail, rows_left, cols_left, regs_left, placed)
            backtrack(na, nr, nc, nreg, placed)
            del placed[branch_checkpoint:]

        del placed[checkpoint:]

    backtrack(all_cells, full_mask, full_mask, full_mask, [])
    return solutions


def verify_solution(grid: Grid, solution: Solution) -> bool:
    """Independently verify that a solution satisfies all LinkedIn Queens rules."""
    n = len(grid)
    if len(solution) != n:
        return False

    rows = set()
    cols = set()
    regions = set()
    for r, c in solution:
        if not (0 <= r < n and 0 <= c < n):
            return False
        if r in rows or c in cols:
            return False
        reg = grid[r][c]
        if reg in regions:
            return False
        rows.add(r)
        cols.add(c)
        regions.add(reg)

    for i in range(n):
        r1, c1 = solution[i]
        for j in range(i + 1, n):
            r2, c2 = solution[j]
            if max(abs(r1 - r2), abs(c1 - c2)) <= 1:
                return False

    return True


def format_board(grid: Grid, solution: Solution) -> str:
    """Render the solved board cleanly with Q for queens and . for empty cells."""
    n = len(grid)
    queens = set(solution)
    lines = []
    for r in range(n):
        lines.append(" ".join("Q" if (r, c) in queens else "." for c in range(n)))
    return "\n".join(lines)


def format_coords(solution: Sequence[Tuple[int, int]], one_indexed: bool = True) -> str:
    offset = 1 if one_indexed else 0
    return ", ".join(f"({r + offset}, {c + offset})" for r, c in solution)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Queens puzzle from a file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle text file. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--format",
        choices=("board", "coords", "json"),
        default="board",
        help="Output format (default: board).",
    )
    parser.add_argument(
        "--zero-indexed",
        action="store_true",
        help="Use 0-indexed coordinates instead of 1-indexed.",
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

    one_indexed = not args.zero_indexed
    offset = 1 if one_indexed else 0

    if args.format == "json":
        payload = {
            "size": len(grid),
            "unique": len(solutions) == 1,
            "solutions": [
                [[r + offset, c + offset] for r, c in sol] for sol in solutions
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    to_show = solutions if args.find_all else solutions[:1]
    for i, sol in enumerate(to_show, start=1):
        if len(to_show) > 1:
            print(f"--- Solution {i} ---")
        if args.format == "coords":
            print(format_coords(sol, one_indexed=one_indexed))
        else:
            print(format_board(grid, sol))
            label = "1-indexed" if one_indexed else "0-indexed"
            print(f"\nQueens (row, col) [{label}]: {format_coords(sol, one_indexed=one_indexed)}")

    if not args.find_all and len(solutions) > 1:
        print(
            "\nNote: Multiple valid solutions exist for this grid (run with --all to inspect).",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
