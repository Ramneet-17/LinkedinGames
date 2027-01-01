#!/usr/bin/env python3
"""Solver for LinkedIn Patches puzzles (Shikaku variant with shape constraints).

Rules:
- Partition the R x C grid into axis-aligned rectangles ("patches") with no gaps
  and no overlaps.
- Every rectangle contains exactly one clue cell.
- Each clue specifies a positive integer area (height * width) and a shape:
  - square (S): width == height
  - wide   (W): width > height
  - tall   (T): height > width
  - any    (A): any valid rectangle with height * width == area
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SHAPE_ALIASES: Dict[str, str] = {
    "S": "square",
    "SQUARE": "square",
    "W": "wide",
    "WIDE": "wide",
    "T": "tall",
    "TALL": "tall",
    "A": "any",
    "ANY": "any",
    "F": "any",
    "FREE": "any",
}

SHAPE_CODES: Dict[str, str] = {
    "square": "S",
    "wide": "W",
    "tall": "T",
    "any": "A",
}

_TOKEN_RE = re.compile(r"^([+-]?\d+|\?)?([A-Za-z]*)$")


@dataclass(frozen=True)
class Clue:
    row: int
    col: int
    area: Optional[int] = None
    shape: str = "any"


@dataclass(frozen=True)
class Puzzle:
    rows: int
    cols: int
    clues: Tuple[Clue, ...]


@dataclass(frozen=True)
class Rect:
    clue_index: int
    r0: int
    c0: int
    r1: int  # inclusive
    c1: int  # inclusive

    @property
    def height(self) -> int:
        return self.r1 - self.r0 + 1

    @property
    def width(self) -> int:
        return self.c1 - self.c0 + 1

    @property
    def area(self) -> int:
        return self.height * self.width


Solution = List[Rect]


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_shape(raw_shape: object, context: str = "") -> str:
    if not isinstance(raw_shape, str):
        prefix = f"{context}: " if context else ""
        raise ValueError(f"{prefix}Invalid shape {raw_shape!r}; expected one of S, W, T, A.")
    key = raw_shape.strip().upper()
    if key not in SHAPE_ALIASES:
        prefix = f"{context}: " if context else ""
        raise ValueError(
            f"{prefix}Unknown shape {raw_shape!r}; expected one of "
            "square/S, wide/W, tall/T, any/A."
        )
    return SHAPE_ALIASES[key]


def _matches_shape(height: int, width: int, shape: str) -> bool:
    if shape == "square":
        return width == height
    if shape == "wide":
        return width > height
    if shape == "tall":
        return height > width
    if shape == "any":
        return True
    raise ValueError(f"Unknown shape {shape!r}.")


def _valid_dimensions(area: int, shape: str) -> List[Tuple[int, int]]:
    """Return all (height, width) positive integer factor pairs matching `shape`."""
    dims: List[Tuple[int, int]] = []
    h = 1
    while h * h <= area:
        if area % h == 0:
            w = area // h
            if _matches_shape(h, w, shape):
                dims.append((h, w))
            if w != h and _matches_shape(w, h, shape):
                dims.append((w, h))
        h += 1
    return dims


def parse_token(token: str, row: int, col: int) -> Optional[Clue]:
    """Parse a single plain-text grid cell token into a Clue or None (empty)."""
    cleaned = token.strip()
    if cleaned in (".", "0"):
        return None

    match = _TOKEN_RE.match(cleaned)
    if not match or (match.group(1) is None and not match.group(2)):
        raise ValueError(
            f"Invalid token {cleaned!r} at ({row + 1}, {col + 1}). "
            "Expected '.', '0', '<area>', '<area><S|W|T|A>', or '<S|W|T|A>'."
        )

    raw_area = match.group(1)
    suffix = match.group(2)
    if raw_area is None or raw_area == "?":
        area: Optional[int] = None
    else:
        area = int(raw_area)
        if area <= 0:
            raise ValueError(
                f"Clue area must be a positive integer at ({row + 1}, {col + 1}), got {cleaned!r}."
            )

    shape = "any" if not suffix else _normalize_shape(suffix, f"Cell ({row + 1}, {col + 1})")
    return Clue(row=row, col=col, area=area, shape=shape)


def _parse_json(text: str) -> Puzzle:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON input: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON input must be an object with 'rows', 'cols', and 'clues'.")

    for field in ("rows", "cols", "clues"):
        if field not in data:
            raise ValueError(f"JSON input missing required field '{field}'.")

    rows = data["rows"]
    cols = data["cols"]
    raw_clues = data["clues"]

    if not _is_int(rows) or not _is_int(cols) or rows <= 0 or cols <= 0:
        raise ValueError("'rows' and 'cols' must be positive integers.")
    if not isinstance(raw_clues, list):
        raise ValueError("'clues' must be a list of clue objects.")

    clues: List[Clue] = []
    for idx, item in enumerate(raw_clues):
        if not isinstance(item, dict):
            raise ValueError(f"Clue #{idx + 1} must be an object.")
        for field in ("row", "col"):
            if field not in item:
                raise ValueError(f"Clue #{idx + 1} missing required field '{field}'.")

        r = item["row"]
        c = item["col"]
        area = item.get("area", None)
        if not _is_int(r) or not _is_int(c):
            raise ValueError(f"Clue #{idx + 1} 'row' and 'col' must be integers.")
        if area is not None and (not _is_int(area) or area <= 0):
            raise ValueError(f"Clue #{idx + 1} 'area' must be a positive integer or null.")

        shape = _normalize_shape(item.get("shape", "any"), f"Clue #{idx + 1}")
        clues.append(Clue(row=r, col=c, area=area, shape=shape))

    clues.sort(key=lambda cl: (cl.row, cl.col))
    puzzle = Puzzle(rows=rows, cols=cols, clues=tuple(clues))
    validate_puzzle(puzzle)
    return puzzle


def _parse_grid(text: str) -> Puzzle:
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not raw_lines:
        raise ValueError("Input puzzle is empty.")

    rows_tokens: List[List[str]] = []
    for r, line in enumerate(raw_lines):
        if "," in line:
            tokens = [tok.strip() for tok in line.split(",")]
            if any(not tok for tok in tokens):
                raise ValueError(f"Row {r + 1} contains an empty comma-separated cell.")
        else:
            tokens = line.split()
        rows_tokens.append(tokens)

    cols = len(rows_tokens[0])
    if cols == 0:
        raise ValueError("Input grid has empty rows.")

    for r, tokens in enumerate(rows_tokens):
        if len(tokens) != cols:
            raise ValueError(
                f"Grid must be rectangular ({len(rows_tokens)}x{cols}), "
                f"but row {r + 1} has {len(tokens)} columns."
            )

    clues: List[Clue] = []
    for r, tokens in enumerate(rows_tokens):
        for c, tok in enumerate(tokens):
            clue = parse_token(tok, r, c)
            if clue is not None:
                clues.append(clue)

    clues.sort(key=lambda cl: (cl.row, cl.col))
    puzzle = Puzzle(rows=len(rows_tokens), cols=cols, clues=tuple(clues))
    validate_puzzle(puzzle)
    return puzzle


def parse_puzzle(text: str) -> Puzzle:
    """Parse a LinkedIn Patches puzzle from plain-text grid or JSON."""
    stripped = text.lstrip()
    if not stripped:
        raise ValueError("Input puzzle is empty.")
    if stripped.startswith("{"):
        return _parse_json(stripped)
    return _parse_grid(text)


def validate_puzzle(puzzle: Puzzle) -> None:
    """Validate grid dimensions, clue uniqueness, area sum, and shape feasibility."""
    rows, cols = puzzle.rows, puzzle.cols
    if not _is_int(rows) or not _is_int(cols) or rows <= 0 or cols <= 0:
        raise ValueError("Grid dimensions must be positive integers.")

    if not puzzle.clues:
        raise ValueError("Puzzle must contain at least one clue.")

    seen_positions = set()
    total_area = 0
    unknown_count = 0
    min_unknown_area = 0
    for clue in puzzle.clues:
        if not _is_int(clue.row) or not _is_int(clue.col):
            raise ValueError(f"Clue coordinates must be integers, got ({clue.row!r}, {clue.col!r}).")
        if not (0 <= clue.row < rows and 0 <= clue.col < cols):
            raise ValueError(
                f"Clue position ({clue.row}, {clue.col}) is out of bounds "
                f"for a {rows}x{cols} grid."
            )
        if (clue.row, clue.col) in seen_positions:
            raise ValueError(
                f"Duplicate clue at cell ({clue.row + 1}, {clue.col + 1})."
            )
        seen_positions.add((clue.row, clue.col))

        shape = _normalize_shape(clue.shape, f"Clue at ({clue.row + 1}, {clue.col + 1})")
        if clue.area is None:
            unknown_count += 1
            min_unknown_area += 2 if shape in ("wide", "tall") else 1
            if shape == "wide" and cols < 2:
                raise ValueError(
                    f"Wide clue at ({clue.row + 1}, {clue.col + 1}) cannot fit in {rows}x{cols} grid."
                )
            if shape == "tall" and rows < 2:
                raise ValueError(
                    f"Tall clue at ({clue.row + 1}, {clue.col + 1}) cannot fit in {rows}x{cols} grid."
                )
            continue

        if not _is_int(clue.area) or clue.area <= 0:
            raise ValueError(
                f"Clue at ({clue.row + 1}, {clue.col + 1}) must have a positive integer area, "
                f"got {clue.area!r}."
            )

        dims = _valid_dimensions(clue.area, shape)
        if not dims:
            raise ValueError(
                f"Clue at ({clue.row + 1}, {clue.col + 1}) with area {clue.area} and "
                f"shape '{shape}' is infeasible: no {shape} rectangle has area {clue.area}."
            )
        if not any(h <= rows and w <= cols for h, w in dims):
            raise ValueError(
                f"Clue at ({clue.row + 1}, {clue.col + 1}) with area {clue.area} and "
                f"shape '{shape}' cannot fit in a {rows}x{cols} grid."
            )

        total_area += clue.area

    grid_area = rows * cols
    if unknown_count == 0:
        if total_area != grid_area:
            raise ValueError(
                f"Sum of clue areas ({total_area}) does not equal grid area "
                f"({rows}x{cols} = {grid_area})."
            )
    elif total_area + min_unknown_area > grid_area:
        raise ValueError(
            f"Minimum total clue area ({total_area + min_unknown_area}) exceeds grid area "
            f"({rows}x{cols} = {grid_area})."
        )


def _rect_mask(r0: int, c0: int, r1: int, c1: int, cols: int) -> int:
    row_bits = ((1 << (c1 - c0 + 1)) - 1) << c0
    mask = 0
    for r in range(r0, r1 + 1):
        mask |= row_bits << (r * cols)
    return mask


def _build_exact_cover(
    puzzle: Puzzle,
) -> Tuple[List[Tuple[int, int, Rect]], List[List[int]], List[List[int]]]:
    """Precompute valid rectangle placements for each clue and cell."""
    rows, cols = puzzle.rows, puzzle.cols
    total_cells = rows * cols
    num_clues = len(puzzle.clues)

    clue_cells_mask = 0
    for clue in puzzle.clues:
        clue_cells_mask |= 1 << (clue.row * cols + clue.col)

    options: List[Tuple[int, int, Rect]] = []  # (clue_idx, mask, rect)
    clue_opts: List[List[int]] = [[] for _ in range(num_clues)]
    cell_opts: List[List[int]] = [[] for _ in range(total_cells)]

    known_area = sum(cl.area for cl in puzzle.clues if cl.area is not None)
    unknown_min_total = sum(
        (2 if _normalize_shape(cl.shape) in ("wide", "tall") else 1)
        for cl in puzzle.clues
        if cl.area is None
    )

    for ci, clue in enumerate(puzzle.clues):
        own_bit = 1 << (clue.row * cols + clue.col)
        shape = _normalize_shape(clue.shape)
        if clue.area is not None:
            dims = _valid_dimensions(clue.area, shape)
        else:
            own_min = 2 if shape in ("wide", "tall") else 1
            max_area = total_cells - known_area - (unknown_min_total - own_min)
            dims = [
                (h, w)
                for h in range(1, rows + 1)
                for w in range(1, cols + 1)
                if h * w <= max_area and _matches_shape(h, w, shape)
            ]

        for h, w in dims:
            if h > rows or w > cols:
                continue
            r0_min = max(0, clue.row - h + 1)
            r0_max = min(clue.row, rows - h)
            c0_min = max(0, clue.col - w + 1)
            c0_max = min(clue.col, cols - w)

            for r0 in range(r0_min, r0_max + 1):
                r1 = r0 + h - 1
                for c0 in range(c0_min, c0_max + 1):
                    c1 = c0 + w - 1
                    mask = _rect_mask(r0, c0, r1, c1, cols)
                    if (mask & clue_cells_mask) != own_bit:
                        continue

                    opt_idx = len(options)
                    rect = Rect(clue_index=ci, r0=r0, c0=c0, r1=r1, c1=c1)
                    options.append((ci, mask, rect))
                    clue_opts[ci].append(opt_idx)

                    bits = mask
                    while bits:
                        lsb = bits & -bits
                        cell_idx = lsb.bit_length() - 1
                        bits ^= lsb
                        cell_opts[cell_idx].append(opt_idx)

    return options, clue_opts, cell_opts


def solve(puzzle: Puzzle, max_solutions: int = 2) -> List[Solution]:
    """Solve a LinkedIn Patches puzzle and return up to `max_solutions` solutions."""
    validate_puzzle(puzzle)
    if max_solutions <= 0:
        return []

    rows, cols = puzzle.rows, puzzle.cols
    total_cells = rows * cols
    num_clues = len(puzzle.clues)

    options, clue_opts, cell_opts = _build_exact_cover(puzzle)
    all_cells = (1 << total_cells) - 1
    all_clues = (1 << num_clues) - 1

    solutions: List[Solution] = []

    def propagate(
        uncovered: int, active_clues: int, chosen: List[int]
    ) -> Optional[Tuple[int, int, List[int]]]:
        """Apply forced moves (singleton clues / uncovered cells) and pick MRV domain.

        Returns None on contradiction, or (uncovered, active_clues, branch_opts).
        An empty branch_opts means all cells and clues are satisfied.
        """
        while True:
            if active_clues == 0:
                if uncovered == 0:
                    return uncovered, active_clues, []
                return None

            forced_opt = -1
            best_opts: Optional[List[int]] = None
            best_count = len(options) + 1

            # Check active clues.
            bits = active_clues
            while bits:
                lsb = bits & -bits
                ci = lsb.bit_length() - 1
                bits ^= lsb

                valid: List[int] = []
                for oi in clue_opts[ci]:
                    if (options[oi][1] & uncovered) == options[oi][1]:
                        valid.append(oi)
                count = len(valid)
                if count == 0:
                    return None
                if count == 1:
                    forced_opt = valid[0]
                    break
                if count < best_count:
                    best_count = count
                    best_opts = valid

            if forced_opt != -1:
                ci, mask, _ = options[forced_opt]
                chosen.append(forced_opt)
                uncovered ^= mask
                active_clues ^= 1 << ci
                continue

            # Check uncovered cells.
            bits = uncovered
            while bits:
                lsb = bits & -bits
                cell_idx = lsb.bit_length() - 1
                bits ^= lsb

                valid = []
                for oi in cell_opts[cell_idx]:
                    ci, mask, _ = options[oi]
                    if (active_clues & (1 << ci)) and (mask & uncovered) == mask:
                        valid.append(oi)
                count = len(valid)
                if count == 0:
                    return None
                if count == 1:
                    forced_opt = valid[0]
                    break
                if count < best_count:
                    best_count = count
                    best_opts = valid

            if forced_opt != -1:
                ci, mask, _ = options[forced_opt]
                chosen.append(forced_opt)
                uncovered ^= mask
                active_clues ^= 1 << ci
                continue

            assert best_opts is not None
            return uncovered, active_clues, best_opts

    def backtrack(uncovered: int, active_clues: int, chosen: List[int]) -> None:
        if len(solutions) >= max_solutions:
            return

        checkpoint = len(chosen)
        state = propagate(uncovered, active_clues, chosen)
        if state is None:
            del chosen[checkpoint:]
            return

        uncovered, active_clues, branch_opts = state
        if not branch_opts:
            sol = sorted((options[oi][2] for oi in chosen), key=lambda r: (r.r0, r.c0))
            solutions.append(sol)
            del chosen[checkpoint:]
            return

        for oi in branch_opts:
            if len(solutions) >= max_solutions:
                break
            ci, mask, _ = options[oi]
            branch_checkpoint = len(chosen)
            chosen.append(oi)
            backtrack(uncovered ^ mask, active_clues ^ (1 << ci), chosen)
            del chosen[branch_checkpoint:]

        del chosen[checkpoint:]

    backtrack(all_cells, all_clues, [])
    return solutions


def verify_solution(puzzle: Puzzle, solution: Sequence[Rect]) -> bool:
    """Independently verify that a solution satisfies all LinkedIn Patches rules."""
    rows, cols = puzzle.rows, puzzle.cols
    if len(solution) != len(puzzle.clues):
        return False

    covered: Dict[Tuple[int, int], int] = {}
    used_clues = set()

    for idx, rect in enumerate(solution):
        if not (0 <= rect.r0 <= rect.r1 < rows and 0 <= rect.c0 <= rect.c1 < cols):
            return False

        # Verify full cell coverage with no overlaps.
        for r in range(rect.r0, rect.r1 + 1):
            for c in range(rect.c0, rect.c1 + 1):
                if (r, c) in covered:
                    return False
                covered[(r, c)] = idx

        # Verify exactly one clue lies inside this rectangle.
        inside = [
            (ci, cl)
            for ci, cl in enumerate(puzzle.clues)
            if rect.r0 <= cl.row <= rect.r1 and rect.c0 <= cl.col <= rect.c1
        ]
        if len(inside) != 1:
            return False

        ci, clue = inside[0]
        if ci in used_clues:
            return False
        if rect.clue_index != ci:
            return False
        used_clues.add(ci)

        # Verify exact area (when specified) and shape constraint.
        h = rect.r1 - rect.r0 + 1
        w = rect.c1 - rect.c0 + 1
        if clue.area is not None and h * w != clue.area:
            return False
        try:
            shape = _normalize_shape(clue.shape)
        except ValueError:
            return False
        if not _matches_shape(h, w, shape):
            return False

    return len(covered) == rows * cols and len(used_clues) == len(puzzle.clues)


def _patch_labels(count: int) -> List[str]:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    if count <= len(alphabet):
        return list(alphabet[:count])
    return [str(i + 1) for i in range(count)]


def _format_clue_label(clue: Clue) -> str:
    area_str = str(clue.area) if clue.area is not None else "?"
    return f"{area_str}{SHAPE_CODES[clue.shape]}"


def format_rects(
    puzzle: Puzzle, solution: Sequence[Rect], one_indexed: bool = True
) -> str:
    """Format the rectangle summary list."""
    labels = _patch_labels(len(solution))
    offset = 1 if one_indexed else 0
    lines = []
    for label, rect in zip(labels, solution):
        clue = puzzle.clues[rect.clue_index]
        clue_str = _format_clue_label(clue)
        lines.append(
            f"[{label}] {clue_str} @ ({clue.row + offset}, {clue.col + offset}) -> "
            f"r:{rect.r0 + offset}..{rect.r1 + offset}, "
            f"c:{rect.c0 + offset}..{rect.c1 + offset} "
            f"({rect.height}x{rect.width})"
        )
    return "\n".join(lines)


def format_board(
    puzzle: Puzzle, solution: Sequence[Rect], one_indexed: bool = True
) -> str:
    """Render the solved board with distinct patch IDs and rectangle summary."""
    rows, cols = puzzle.rows, puzzle.cols
    labels = _patch_labels(len(solution))
    width = max(len(lbl) for lbl in labels)

    board = [["" for _ in range(cols)] for _ in range(rows)]
    for label, rect in zip(labels, solution):
        for r in range(rect.r0, rect.r1 + 1):
            for c in range(rect.c0, rect.c1 + 1):
                board[r][c] = label.rjust(width)

    grid_lines = [" ".join(row) for row in board]
    coord_mode = "1-indexed" if one_indexed else "0-indexed"
    summary = format_rects(puzzle, solution, one_indexed=one_indexed)
    return "\n".join(grid_lines) + f"\n\nPatches [{coord_mode}]:\n{summary}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Solve a LinkedIn Patches puzzle from a file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to a puzzle text or JSON file. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--format",
        choices=("board", "rects", "json"),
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
        puzzle = parse_puzzle(text)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    limit = 100 if args.find_all else 2
    solutions = solve(puzzle, max_solutions=limit)

    if not solutions:
        print("No solution found.", file=sys.stderr)
        return 1

    one_indexed = not args.zero_indexed
    offset = 1 if one_indexed else 0

    if args.format == "json":
        payload = {
            "rows": puzzle.rows,
            "cols": puzzle.cols,
            "unique": len(solutions) == 1,
            "solutions": [
                [
                    {
                        "clue": {
                            "row": puzzle.clues[rect.clue_index].row + offset,
                            "col": puzzle.clues[rect.clue_index].col + offset,
                            "area": puzzle.clues[rect.clue_index].area,
                            "shape": puzzle.clues[rect.clue_index].shape,
                        },
                        "r0": rect.r0 + offset,
                        "c0": rect.c0 + offset,
                        "r1": rect.r1 + offset,
                        "c1": rect.c1 + offset,
                        "height": rect.height,
                        "width": rect.width,
                    }
                    for rect in sol
                ]
                for sol in solutions
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    to_show = solutions if args.find_all else solutions[:1]
    for i, sol in enumerate(to_show, start=1):
        if len(to_show) > 1:
            print(f"--- Solution {i} ---")
        if args.format == "rects":
            print(format_rects(puzzle, sol, one_indexed=one_indexed))
        else:
            print(format_board(puzzle, sol, one_indexed=one_indexed))

    if not args.find_all and len(solutions) > 1:
        print(
            "\nNote: Multiple valid solutions exist for this puzzle (run with --all to inspect).",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
